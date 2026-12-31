"""Blueprint lifecycle handlers.

Simplified lifecycle: create → ready → claim → complete (BLP-004)
"""

from __future__ import annotations

import re
from pathlib import Path

from ... import template_store
from ...constants import (
    CYCLE_CLOSED,
    CYCLES_DIR,
    OUT_ERROR,
    PERMISSION_DENIED,
    ROLE_GOVERNOR,
)
from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from ...sync import reconcile_cycle, sync_brain
from ._helpers import (
    BLUEPRINT_TEMPLATE,
    BP_DRAFT,
    BP_IN_PROGRESS,
    BP_READY,
    QUALITY_GATES,
    AmbiguousBlueprint,
    BlueprintCycleClosed,
    _atomic_persist,
    _blueprints_dir,
    _find_blueprint,
    _is_blank,
    _now_iso,
    _prefill_from_context,
    _read_blueprint,
    _read_quality_gates,
    _require_writable_cycle,
    _resolve_root,
    _section,
    _transition,
    _write_blueprint,
    next_blueprint_id_safe,
    scan_markers,
    section_conformance,
)


def _sync_session_blp(root: Path, bp_id: str, fm: dict,
                      ctx: PermissionContext | None) -> dict:
    """Keep this execution's context pointer aligned with the BLP just
    activated (E-2076).

    ``session.context.set`` binds a BLP once; a later ``blueprint.ready``/
    ``blueprint.claim`` changed the active blueprint but left the pointer
    behind, so subsequent work was attributed to a stale scope. The fix
    updates the per-execution context file — never another execution's —
    and reports whether the previous pointer was stale.
    """
    from ...core.state import find_workspace_root
    from ...execution import authoritative_execution_key
    from ..session import _context_document, _write_context, context_get

    out = context_get(path=str(root), ctx=ctx)
    if out.profile == OUT_ERROR:
        return {"context_blp_synced": False}
    current = out.fields
    prev_blp = current.get("blp", "")
    prev_scope = current.get("scope", "")
    new_scope = fm.get("cycle", "") or prev_scope
    if prev_blp == bp_id and prev_scope == new_scope:
        return {"context_blp_synced": False, "stale_scope": False}

    ws_root = find_workspace_root(start=root)
    if ws_root is None:
        return {"context_blp_synced": False}
    execution = (ctx.execution_key if ctx else None) or authoritative_execution_key()
    document = _context_document(
        agent=current.get("agent", ""),
        project=current.get("project", ""),
        scope=new_scope,
        blp=bp_id,
        ses=current.get("ses", ""),
        project_root=current.get("project_root", ""),
    )
    _write_context(ws_root, execution, document)
    stale = bool(prev_blp and prev_blp != bp_id) or bool(
        prev_scope and prev_scope != new_scope
    )
    return {
        "context_blp_synced": True,
        "stale_scope": stale,
        "previous_blp": prev_blp,
    }


# ---------------------------------------------------------------------------
# blueprint.create
# ---------------------------------------------------------------------------


def create_blueprint(
    obj: str,
    cycle: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
    objective: str | None = None,
) -> CortexOUT:
    """Create a new Blueprint from BLP_TEMPLATE.md.

    T-025: ``objective`` (``CYC-OBJ-N``) is the cycle objective this
    blueprint serves — one blueprint is directed by exactly one objective.
    """
    if objective is not None and objective != "" and not re.fullmatch(r"CYC-OBJ-\d+", objective):
        return CortexOUT.error(
            f"invalid objective {objective!r}; expected CYC-OBJ-N", code="INVALID_ARGS"
        )
    root = _resolve_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    # Find cycle
    cycles_base = root / CYCLES_DIR
    if not cycles_base.exists():
        return CortexOUT.error("no cycles — call cycle.create first", code="NOT_FOUND")

    if cycle:
        cycle_id = cycle
    else:
        from ...timelog_capture import cycle_is_closed

        open_cycles = sorted(
            d.name
            for d in cycles_base.iterdir()
            if d.is_dir() and (d / "MANIFEST.md").exists()
        )
        if not open_cycles:
            open_cycles = sorted(d.name for d in cycles_base.iterdir() if d.is_dir())
        if not open_cycles:
            return CortexOUT.error("no cycles — call cycle.create first", code="NOT_FOUND")
        live = [name for name in open_cycles if not cycle_is_closed(root, name)]
        # BLP-005 H-07: picking "the last open cycle" is a guess. A guess is
        # how a blueprint ends up in a cycle nobody asked for. Only a single
        # candidate is unambiguous enough to be chosen silently.
        if len(live) > 1:
            return CortexOUT.error(
                f"cycle is ambiguous: {len(live)} open cycles "
                f"({', '.join(live)}). Pass cycle= explicitly.",
                code="AMBIGUOUS_CYCLE",
                candidates=live,
            )
        cycle_id = live[0] if live else open_cycles[-1]

    # Check cycle is in draft (not closed) and validate no placeholders in manifest
    cycle_mf = cycles_base / cycle_id / "MANIFEST.md"
    if cycle_mf.exists():
        mf_text = cycle_mf.read_text(encoding="utf-8")
        mf_fm, _ = _read_blueprint(cycle_mf)
        cycle_status = mf_fm.get("status", "") if mf_fm else ""
        if cycle_status == CYCLE_CLOSED:
            return CortexOUT.error(
                f"cycle {cycle_id} is closed. Cannot create blueprints in a closed cycle.",
                code="INVALID_STATE",
            )
        # BLP-003 / BLP-019: validate no placeholders in cycle manifest using
        # the same root the consumer resolved (never cwd).
        from ..cycle import _manifest_body_has_placeholders
        placeholders = _manifest_body_has_placeholders(mf_text, root=root)
        if placeholders:
            return CortexOUT.error(
                f"cycle {cycle_id} MANIFEST.md still has template placeholders. "
                f"Complete the conversational design first via cycle.synthesize(). "
                f"Found: {placeholders}",
                code="INVALID_STATE",
            )

    bp_dir = _blueprints_dir(root, cycle_id)
    bp_dir.mkdir(parents=True, exist_ok=True)
    bp_id = next_blueprint_id_safe(bp_dir)

    # Resolve the effective BLP template through the single template store.
    try:
        template_res = template_store.resolve("blp", root=root)
    except template_store.TemplateStoreError as exc:
        return CortexOUT.error(
            f"template {BLUEPRINT_TEMPLATE} not found: {exc.message}. "
            "Inspect with template.get(kind='blp') and preview materialization "
            "with template.refresh(dry_run=true).",
            code=exc.code,
            hint="template.get(kind='blp', path=<project>)",
            next_command=f"template.get(kind='blp', path='{root}')",
        )

    template_text = template_res.content
    # Replace placeholders
    _ctx = ctx or PermissionContext.from_env(project_root=root)
    gov = _ctx.effective_agent
    body = template_text.replace('blueprint_id: ""', f'blueprint_id: "{bp_id}"')
    body = body.replace('title: ""', f'title: "{obj}"')
    body = body.replace('cycle: ""', f'cycle: "{cycle_id}"')
    if objective:
        body = body.replace('objective: ""', f'objective: "{objective}"')
    body = body.replace('governor: ""', f'governor: "{gov}"')
    body = body.replace('created_at: ""', f'created_at: "{_now_iso()}"')
    body = body.replace("# BLP-NNN: Título", f"# {bp_id}: {obj}")

    # Pre-fill context from brain.cortex and cycle manifest
    body = _prefill_from_context(body, root, cycle_id)

    # Scan markers and store map in frontmatter
    markers = scan_markers(body)
    if markers:
        # HD-04 (audit 2026-11-13): the previous form embedded unescaped
        # double quotes inside a quoted scalar — invalid YAML that external
        # parsers reject and the lenient internal reader silently tolerated.
        # A plain comma-separated string is valid YAML and is what
        # blueprint.update parses (strip("[]"), split(","), strip quotes).
        markers_csv = ", ".join(markers)
        body = body.replace(
            "_template_ref:",
            f'blp_markers@: "{markers_csv}"\n_template_ref:',
            1,
        )

    bp_path = bp_dir / f"{bp_id}.md"
    _atomic_persist(bp_path, body)

    # Auto-sync brain context
    sync_brain(
        root,
        "blueprint.create",
        focus=f"Definir {bp_id}",
        detail=f"{bp_id} created in {cycle_id}",
    )

    reconcile_cycle(root, cycle_id)

    return CortexOUT.work(
        f"blueprint.create ok id={bp_id} cycle={cycle_id}",
        blueprint_id=bp_id,
        cycle=cycle_id,
        status=BP_DRAFT,
        path=str(bp_path),
        markers=markers,
        instruction=(
            f"Blueprint {bp_id} created with {len(markers)} markers. "
            "Use blueprint.update(section=N, content=...) to fill sections."
        ),
    )


# ---------------------------------------------------------------------------
# blueprint.ready
# ---------------------------------------------------------------------------


def _pending_placeholders(bp_path: Path, root: Path | None = None) -> list[str]:
    """Template placeholder markers still present in *bp_path*.

    Discovery is template-driven: any ``_…_`` marker present in the
    effective ``BLP_TEMPLATE.md`` (workspace template first, then the
    package fallback — same resolution as ``create_blueprint``) that
    remains in the BLP body counts as unfilled (BLP-009 / BUG-004 P3).
    §18 is excluded — its ``☐``/``✅`` cells are quality-gate state, not
    placeholders. The regex (``MARKER_PATTERN``) uses word boundaries, so
    it cannot match fragments inside identifiers.
    """
    from ..cycle import MARKER_PATTERN  # deferred: cycle imports blueprint pkg

    try:
        resolved = template_store.resolve("blp", root=root)
    except template_store.TemplateStoreError:
        return []
    markers = {
        f"_{m.group(1)}_"
        for m in MARKER_PATTERN.finditer(resolved.content)
    }
    if not markers:
        return []

    body = bp_path.read_text(encoding="utf-8")
    parts = body.split("---", 2)
    body = parts[2] if len(parts) >= 3 else body
    sec18 = _section(body, 18)
    if sec18:
        body = body.replace(sec18, "")
    return sorted(m for m in markers if m in body)


def ready_blueprint(
    bp_id: str,
    path: str | None = None,
    cycle: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Architect declares Blueprint ready for execution. State → ready (draft→ready directly)."""
    root = _resolve_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    bp_path, fm, body = _find_blueprint(root, bp_id, cycle=cycle)
    if bp_path is None:
        return CortexOUT.error(f"blueprint {bp_id} not found", code="NOT_FOUND")

    # BLP-009 / BUG-004 P3: refuse `ready` while template placeholders remain.
    # §18 ☐/✅ cells are quality-gate state and are excluded from the scan.
    pending = _pending_placeholders(bp_path, root)
    if pending:
        return CortexOUT.error(
            f"blueprint {bp_id} has {len(pending)} unfilled template placeholders: "
            + "; ".join(p[:60] for p in pending[:5]),
            code="VALIDATION",
            pending=pending,
            hint="template.get(kind='blp') returns the full mold; fill each section via blueprint.update.",
            next_command="template.get(kind='blp')",
            template_ref="template.get(kind='blp')",
        )

    # BLP-003: refuse `ready` with an orphan frontmatter (empty title/cycle).
    missing = [key for key in ("title", "cycle") if _is_blank(fm.get(key))]
    if missing:
        return CortexOUT.error(
            f"blueprint {bp_id} has empty frontmatter field(s): {', '.join(missing)}. "
            "Populate title/cycle before declaring ready.",
            code="VALIDATION",
            missing=missing,
        )

    gates = _read_quality_gates(fm)
    manual_ref = "handler.how_to(topic='blueprint')"
    if gates is None:
        from ...core.protocol import instructive_error

        return instructive_error(
            "VALIDATION",
            f"blueprint {bp_id} has missing or invalid quality_gates; all gates must be true before ready",
            missing_step="quality_gates",
            next_command=f"blueprint.frontmatter.update(bp_id='{bp_id}', quality_gates={{...}}, gate_evidence={{...}})",
            manual_ref=manual_ref,
            required_gates=list(QUALITY_GATES),
        )
    pending_gates = [k for k, v in gates.items() if not v]
    if pending_gates:
        from ...core.protocol import instructive_error

        return instructive_error(
            "VALIDATION",
            f"blueprint {bp_id} has quality gates not satisfied: {', '.join(pending_gates)}",
            missing_step="quality_gates",
            next_command=f"blueprint.frontmatter.update(bp_id='{bp_id}', quality_gates={{...}}, gate_evidence={{...}})",
            manual_ref=manual_ref,
            pending_gates=pending_gates,
            required_gates=list(QUALITY_GATES),
        )

    # §18 markdown table must be consistent with frontmatter gates (no drift/bypass).
    from ._helpers import _read_quality_gates_section
    section_gates = _read_quality_gates_section(body)
    if section_gates is None:
        return CortexOUT.error(
            f"blueprint {bp_id} §18 quality gate table is missing or invalid; use blueprint.frontmatter.update(quality_gates=...) to set gates atomically",
            code="VALIDATION",
            required_gates=list(QUALITY_GATES),
            missing=["§18 quality gate table is missing or invalid"],
        )
    pending_section = [k for k, v in section_gates.items() if not v]
    if pending_section:
        return CortexOUT.error(
            f"blueprint {bp_id} §18 has pending quality gates: {', '.join(pending_section)}",
            code="VALIDATION",
            pending_gates=pending_section,
            required_gates=list(QUALITY_GATES),
            missing=["§18 quality gate table has pending gates"],
        )
    mismatched = [k for k in QUALITY_GATES if bool(gates.get(k)) != bool(section_gates.get(k))]
    if mismatched:
        return CortexOUT.error(
            f"blueprint {bp_id} quality gates desynced between frontmatter and §18: {', '.join(mismatched)}",
            code="VALIDATION",
            mismatched_gates=mismatched,
            required_gates=list(QUALITY_GATES),
            missing=["§18 quality gate table is out of sync"],
        )

    conformance = section_conformance(body)
    if conformance:
        return CortexOUT.error(
            f"blueprint {bp_id} does not satisfy section conformance: "
            + "; ".join(conformance),
            code="VALIDATION",
            missing=conformance,
        )

    err = _transition(bp_id, fm.get("status", BP_DRAFT), BP_READY)
    if err:
        return CortexOUT.error(err, code="INVALID_STATE")

    fm["status"] = BP_READY
    fm["updated_at"] = _now_iso()
    _write_blueprint(bp_path, fm, body, handler="blueprint.ready")

    # Auto-sync brain context. The cycle travels with it: writing a focus that
    # names this blueprint while leaving FCS.cycle stale is what produced the
    # contradictory entry this Blueprint documents as H-02.
    sync_brain(
        root,
        "blueprint.ready",
        focus=f"Blueprint {bp_id} listo para ejecutar",
        detail=f"{bp_id} {BP_READY}",
        cycle=fm.get("cycle", "") or cycle,
    )

    cycle_id = fm.get("cycle", "")
    if cycle_id:
        reconcile_cycle(root, cycle_id)

    scope_sync = _sync_session_blp(root, bp_id, fm, ctx)

    return CortexOUT.work(
        f"blueprint.ready ok id={bp_id}",
        blueprint_id=bp_id,
        status=BP_READY,
        instruction="Blueprint is ready for execution. Call blueprint.claim() to start.",
        **scope_sync,
    )


# ---------------------------------------------------------------------------
# blueprint.claim
# ---------------------------------------------------------------------------


def _active_context_agent(root: Path) -> str:
    """Return the active identity from the session context pointer (or "").

    ``identity.switch``/``session.context.set`` write the active agent to the
    workspace ``context.cortex``. Claim composition reads that pointer so the
    recorded executor reflects the identity actually operating — not the
    statically authenticated server agent (issue 2026-10-02).
    """
    from ..session import context_get

    try:
        out = context_get(path=str(root))
    except Exception:  # noqa: BLE001
        return ""
    if out.profile == OUT_ERROR:
        return ""
    return out.fields.get("agent", "")


def claim_blueprint(
    bp_id: str,
    path: str | None = None,
    cycle: str | None = None,
    agent_id: str | None = None,
    ctx: PermissionContext | None = None,
    scope: str = "sequential",
) -> CortexOUT:
    """Executor claims the Blueprint. State → in_progress. Assigns executor implicitly.

    ``scope`` declares how the blueprint will be worked (BLP-005):

    * ``sequential`` (default) — the whole blueprint, one live claim at a time.
      Taking a second task while another is claimed is refused.
    * ``task:T-N.N`` — only that task. Several tasks may be claimed in
      parallel by different agents; the same task may not be claimed twice.

    Executor resolution precedence (issue 2026-10-02):
    1. ``agent_id`` param — explicit assignment, governor-only.
    2. Declared executor in the blueprint frontmatter, when the caller is
       the governor recorded there.
    3. Active identity from the session context pointer (identity.switch).
    4. Authenticated agent from the environment (fallback).
    """
    root = _resolve_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    normalized = (scope or "sequential").strip()
    if normalized != "sequential" and not re.match(r"^task:T-\d+(?:\.\d+)?$", normalized):
        return CortexOUT.error(
            "scope must be 'sequential' or 'task:T-N.N'",
            code="INVALID_ARGS",
            scope=normalized,
        )

    try:
        bp_path, fm, body = _find_blueprint(root, bp_id, cycle=cycle)
    except AmbiguousBlueprint as exc:
        return CortexOUT.error(str(exc), code="AMBIGUOUS_BLUEPRINT", candidates=exc.candidates)
    if bp_path is None:
        return CortexOUT.error(f"blueprint {bp_id} not found", code="NOT_FOUND")

    resolved_cycle = str(fm.get("cycle", "") or cycle or "")
    try:
        _require_writable_cycle(root, resolved_cycle)
    except BlueprintCycleClosed as exc:
        return CortexOUT.error(str(exc), code="CYCLE_CLOSED", cycle=exc.cycle)

    # BLP-022 invariante A: reject before mutating when this project has session
    # identity but none is bound to this execution (E-1805).
    from ...timelog_capture import require_bound_session

    rejection = require_bound_session(root, ctx, action="blueprint.claim")
    if rejection:
        return CortexOUT.error(
            rejection["message"], code=rejection["code"],
            remediation=rejection["remediation"],
            missing_step=rejection.get("missing_step"),
            next_command=rejection.get("next_command"),
            manual_ref=rejection.get("manual_ref"),
        )

    manual_ref = "handler.how_to(topic='blueprint')"
    err = _transition(bp_id, fm.get("status", BP_DRAFT), BP_IN_PROGRESS)
    if err:
        from ...core.protocol import instructive_error

        return instructive_error(
            "PROTOCOL_STEP_MISSING",
            err,
            missing_step="ready",
            next_command=f"blueprint.ready(bp_id='{bp_id}')",
            manual_ref=manual_ref,
        )

    gates = _read_quality_gates(fm)
    if gates is None:
        from ...core.protocol import instructive_error

        return instructive_error(
            "VALIDATION",
            f"blueprint {bp_id} has missing or invalid quality_gates; all gates must be true before claim",
            missing_step="quality_gates",
            next_command=f"blueprint.frontmatter.update(bp_id='{bp_id}', quality_gates={{...}})",
            manual_ref=manual_ref,
            required_gates=list(QUALITY_GATES),
        )
    pending_gates = [k for k, v in gates.items() if not v]
    if pending_gates:
        from ...core.protocol import instructive_error

        return instructive_error(
            "VALIDATION",
            f"blueprint {bp_id} has quality gates not satisfied: {', '.join(pending_gates)}",
            missing_step="quality_gates",
            next_command=f"blueprint.frontmatter.update(bp_id='{bp_id}', quality_gates={{...}})",
            manual_ref=manual_ref,
            pending_gates=pending_gates,
            required_gates=list(QUALITY_GATES),
        )

    conformance = section_conformance(body)
    if conformance:
        from ...core.protocol import instructive_error

        return instructive_error(
            "VALIDATION",
            f"blueprint {bp_id} does not satisfy section conformance: "
            + "; ".join(conformance),
            missing_step="section_conformance",
            next_command=f"blueprint.update(bp_id='{bp_id}', section=N)",
            manual_ref=manual_ref,
            missing=conformance,
        )


    env_ctx = ctx or PermissionContext.from_env(project_root=root)
    caller = env_ctx.effective_agent
    declared = fm.get("executor", "").strip()
    # If blueprint declares an executor and caller is the governor, respect the declaration
    if declared and declared != caller:
        gov = fm.get("governor", "").strip().lower()
        if gov == caller.lower():
            caller = declared
    # Explicit agent_id assignment is a governor decision
    if agent_id and agent_id.strip() and agent_id.strip() != caller:
        if env_ctx.role != ROLE_GOVERNOR:
            return CortexOUT.error(
                f"agent_id assignment requires role={ROLE_GOVERNOR}",
                code=PERMISSION_DENIED,
            )
        caller = agent_id.strip()
    # Active session identity wins over the static env agent
    if caller == env_ctx.agent_id:
        active = _active_context_agent(root)
        if active:
            caller = active
    fm["status"] = BP_IN_PROGRESS
    fm["executor"] = caller
    fm["scope"] = normalized
    fm["updated_at"] = _now_iso()
    _write_blueprint(bp_path, fm, body, handler="blueprint.claim")

    cycle_id = fm.get("cycle", "")
    if cycle_id:
        reconcile_cycle(root, cycle_id)

    scope_sync = _sync_session_blp(root, bp_id, fm, ctx)

    from ...timelog_capture import observe, unbound_warning

    lifecycle = observe(root, ctx, event="open",
                        operation_ref=f"blueprint:{bp_id}",
                        activity=f"blueprint:{bp_id}")

    return CortexOUT.work(
        f"blueprint.claim ok id={bp_id} executor={caller} scope={normalized}",
        blueprint_id=bp_id,
        status=BP_IN_PROGRESS,
        executor=caller,
        scope=normalized,
        cycle=resolved_cycle,
        path=str(bp_path),
        lifecycle=lifecycle,
        warnings=[w for w in (unbound_warning(lifecycle, action="blueprint.claim"),) if w],
        **scope_sync,
    )
