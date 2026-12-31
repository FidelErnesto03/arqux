"""Session context pointer: the execution -> project/scope/session binding.

Owns ``session.context.get`` / ``session.context.set`` and the machinery behind
them:

* the per-execution context document (``.arqux/contexts/<slug>.cortex``) and
  the legacy workspace slot ``.arqux/context.cortex``;
* project resolution from the workspace meta-brain — the workspace root is a
  container, never a governed project;
* ``WRK:last_touch`` in the workspace meta-brain — the shared pointer,
  last-write-wins telemetry only (GRADIENT-12 retired ``context.cortex``;
  the ``WRK:current`` name survives as a read fallback);
* ``register_context_getter``, so permissions can read the pointer without
  importing the handler package.

``context_set`` is where a session becomes real: it opens or re-attaches the
session identity bound to this execution (CYCLE-14 / BLP-001).
"""

from __future__ import annotations

import logging
import re
from contextlib import suppress
from pathlib import Path
from typing import Any

from ..constants import ARQUX_DIR, BRAIN_CORTEX, META_BRAIN_CORTEX, ROLE_GOVERNOR
from ..cortex_out import CortexOUT
from ..execution import authoritative_execution_key
from ..loops import dispatch_pending_loops
from ..permissions import (
    PermissionContext,
    PermissionDenied,
    register_context_getter,
    role_for_identity,
)
from ..pulse import record_pulse
from ..session_identity import (
    SessionOwnedByOther,
    list_sessions,
    open_session,
    open_sessions,
    timelog_path,
)
from ..state import find_workspace_root
from .session_facade import facade_attr
from .session_ses import _escape_ses_value

logger = logging.getLogger(__name__)


def _authoritative_execution(ctx: PermissionContext | None) -> str | None:
    """The execution key of *ctx*, but only when the transport supplied one.

    ``PermissionContext.execution_key`` already carries only authoritative keys
    (an implicit process key never populates it), so this is a straight read; it
    stays a function so the rule has one place to live.
    """
    if ctx is not None and ctx.execution_key:
        return ctx.execution_key
    return authoritative_execution_key()


def _is_project_root(path: Path) -> bool:
    return (path / ARQUX_DIR / BRAIN_CORTEX).is_file()


def _resolve_project_from_meta_brain(ws_root: Path, project_name: str) -> Path | None:
    """Resolve a project root from workspace meta-brain or filesystem.

    Distinguishes workspace container (``ws_root``) from project roots
    (subdirs with ``.arqux/brain.cortex``). Never returns the workspace root
    as a project.
    """
    meta_brain_path = ws_root / "meta-brain.cortex"
    workspace_base = ws_root.parent
    wanted = project_name.casefold()

    # 1) Meta-brain DOM entries (authoritative registry), but only if they
    # point to an actual project root.
    if meta_brain_path.exists():
        try:
            raw = meta_brain_path.read_text(encoding="utf-8")
            dom_re = re.compile(r'DOM:\w+\s*\{([^}]*)\}', re.IGNORECASE)
            for dm in dom_re.finditer(raw):
                body = dm.group(1)
                name_m = re.search(r'name:"([^"]*)"', body)
                path_m = re.search(r'path:"([^"]*)"', body)
                if not name_m or not path_m:
                    continue
                if name_m.group(1).casefold() != wanted:
                    continue
                rel_path = path_m.group(1).strip()
                if not rel_path:
                    continue
                resolved = (workspace_base / rel_path).resolve()
                # Common misconfiguration: path "." points at workspace base.
                if resolved == workspace_base and _is_project_root(workspace_base / project_name):
                    return (workspace_base / project_name).resolve()
                if _is_project_root(resolved):
                    return resolved
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "project resolution from meta-brain failed for %s: %s",
                project_name, exc,
            )

    # 2) Direct subdirectory by exact/common names.
    for candidate_name in (project_name, project_name.upper(), project_name.lower()):
        candidate = (workspace_base / candidate_name).resolve()
        if _is_project_root(candidate):
            return candidate

    # 3) Case-insensitive directory scan (ergonomic fallback).
    try:
        for child in workspace_base.iterdir():
            if not child.is_dir():
                continue
            if child.name.casefold() == wanted and _is_project_root(child):
                return child.resolve()
    except OSError:
        pass
    return None


CONTEXT_CORTEX = "context.cortex"

CONTEXTS_DIR = "contexts"

#: $0 glossary declaring the CTX sigil so context.cortex is machine-readable
#: for CODEC-CORTEX (verify, gc, render). Previously written with an empty
#: glossary and a non-canonical ``CTX:agent key="val"`` line that the codec
#: could not parse (issue 2026-10-18-higiene-workspace-t-032-arqux-context-cortex-pun).
_CONTEXT_GLOSSARY = (
    "$0\n"
    "$0:format{cortex:1.0, encoding:UTF-8}\n\n"
    "# -- $0: SESSION CONTEXT GLOSSARY --\n"
    "# Sigil | Name    | Type  | Risk | Cognitive Layer | Description\n"
    "# CTX   | context | attrs | B    | Working         | "
    "Session context pointer (execution->project/scope/session binding)\n"
    "# ARQX  | artifact | attrs | B   | Semantic        | "
    "ArqUX artifact metadata\n"
    "CTX:ctx_contract{type:\"attrs\", weight:\"M\", focus:\"value\", "
    "fields:\"value:any?\", desc:\"ArqUX CTX entry\", open:true}\n"
    "ARQX:arqx_contract{type:\"attrs\", weight:\"M\", focus:\"value\", "
    "fields:\"value:any?\", desc:\"ArqUX ARQX entry\", open:true}\n"
)


def _context_document(
    *,
    agent: str,
    project: str,
    scope: str,
    blp: str = "",
    ses: str = "",
    project_root: str = "",
) -> str:
    """Build a canonical context.cortex document: declared CTX sigil + attrs entry."""
    fields = [
        ("name", "context"),
        ("project", project),
        ("scope", scope),
    ]
    if blp:
        fields.append(("blp", blp))
    fields.append(("agent", agent))
    if ses:
        fields.append(("ses", ses))
    fields.append(("project_root", project_root))
    attrs = ",".join(f'{k}:"{_escape_ses_value(v)}"' for k, v in fields)
    return (
        f"{_CONTEXT_GLOSSARY}\n$1: CURRENT\nCTX:{agent}{{{attrs}}}\n\n"
        "$19: ARQUX METADATA\n\n"
        'ARQX:artifact{level:0, name:"context", usage:"state", kind:"native"}\n'
    )


def _resolve_context_identity(
    ctx: PermissionContext | None, ws_root: Path
) -> tuple[str, str | None]:
    """Resolve the agent + execution bound to this call.

    BLP-fix (T-004 / Heimdall audit): never silently fall back to the
    default governor identity (alfred) when an explicit context agent is
    available. Respect the contextual identity (``ctx.effective_agent``:
    active session identity with the transport actor as fallback); only fall
    back to ``from_env`` when no context is supplied, and surface the chosen
    identity instead of masking it.
    """
    if ctx is not None:
        return ctx.effective_agent, _authoritative_execution(ctx)
    ctx_env = PermissionContext.from_env(project_root=ws_root)
    return ctx_env.effective_agent, authoritative_execution_key()


def _open_or_attach_session(
    project_root: Path,
    *,
    agent: str,
    project: str,
    execution: str,
    scope: str,
    blp: str | None,
    intent: str,
    session_ref: str | None,
    takeover: bool = False,
    ctx: PermissionContext | None = None,
) -> tuple[dict[str, Any] | None, CortexOUT | None]:
    """Phase 4 — open or re-attach the real session for this execution.

    Returns ``(session, None)`` on success, ``(None, error)`` when the
    lifecycle refuses. Without an unambiguous execution binding the newest
    global session is never borrowed: the caller rejects that case first
    (AC-03).

    ``ctx`` is the authenticated actor context (BLP-020 / R3): the domain
    ``open_session`` enforces its own takeover gate from ``ctx.agent_id``.
    """
    # ``open_session`` is read back from the public facade so a patch applied to
    # ``arqux.handlers.session.open_session`` reaches this call site.
    try:
        session = facade_attr("open_session", open_session)(
            project_root,
            agent=agent,
            project=project,
            execution=execution,
            scope=scope,
            blp=blp or "",
            intent=intent,
            session_ref=session_ref,
            takeover=takeover,
            ctx=ctx,
        )
    except PermissionDenied as exc:
        return None, CortexOUT.error(
            f"takeover denied by the domain gate: {exc}",
            code="PERMISSION_DENIED",
            actor=exc.agent_id,
            missing_step="governor_authorization",
            next_command=(
                f"session.context_set(project='{project}', scope='{scope}', "
                "intent='new')"
            ),
            manual_ref="handler.how_to(topic='sesion')",
        )
    except PermissionError as exc:
        return None, CortexOUT.error(str(exc), code="SESSION_IN_USE")
    except SessionOwnedByOther as exc:
        owner = exc.session.get("agent", "?")
        sid = exc.session.get("session_id", "?")
        return None, CortexOUT.error(
            f"SESSION_OWNED_BY_OTHER: {sid} is open under identity {owner}; "
            f"caller {agent} cannot reattach it without explicit consent. "
            "Re-attach with takeover=true (explicit Architect authorization) "
            "or work in your own session.",
            code="SESSION_OWNED_BY_OTHER",
            session_ref=sid,
            owner=owner,
            caller=agent,
            missing_step="takeover",
            next_command=(
                f"session.context_set(project='{project}', scope='{scope}', "
                f"intent='resumed', session_ref='{sid}', takeover=true)"
            ),
            manual_ref="handler.how_to(topic='sesion')",
        )
    except ValueError as exc:
        code = str(exc)
        message = {
            "SESSION_SELECTION_REQUIRED": (
                "intent='resumed' requires an explicit session_ref (SESxxx); the "
                "latest session of the project is never selected implicitly"
            ),
            "SESSION_NOT_FOUND": f"session {session_ref!r} not found in this project",
            "SESSION_TIMELOG_REOPEN_FAILED": (
                f"session {session_ref!r} could not be reopened coherently: the "
                "timelog block did not reopen, so the brain entry was rolled "
                "back to closed"
            ),
        }.get(code, code)
        return None, CortexOUT.error(
            message,
            code=code,
            missing_step="session_ref",
            next_command="session.status(session_ref='SESNNN')",
            manual_ref="handler.how_to(topic='sesion')",
        )
    return session, None


def _write_context_state(
    ws_root: Path,
    execution: str,
    *,
    agent: str,
    project: str,
    scope: str,
    blp: str | None,
    session_id: str,
    project_root: Path,
) -> None:
    """Phase 5 — write the per-execution context and the workspace pointer.

    The per-execution file is the real record — two executions of the same
    agent in one workspace must not overwrite each other. The single
    workspace slot is kept for callers that predate it.
    """
    document = _context_document(
        agent=agent,
        project=project,
        scope=scope,
        blp=blp or "",
        ses=session_id,
        project_root=str(project_root),
    )
    _write_context(ws_root, execution, document)
    # Canon (GRADIENT-12): the workspace context pointer lives in meta-brain
    # ACTIVE_CONTEXT — context.cortex is retired. The per-execution file above
    # remains the multi-execution record.
    # ISSUE wrk-current-slot: the shared slot is last-write-wins TELEMETRY —
    # WRK:last_touch — never an "active context" to resume from. With parallel
    # executions it only records which project/session was touched last; the
    # legacy WRK:current name is retired here (removed on write) and kept only
    # as a read fallback for workspaces that predate the rename.
    try:
        from ..core.state._crud import (
            crud_delete,
            crud_replace_attrs,
            crud_section_id_for_title,
        )
        from ..state import _now_iso, crud_add, crud_read
        meta_brain = ws_root / META_BRAIN_CORTEX
        if meta_brain.exists():
            ac = crud_section_id_for_title(meta_brain, "ACTIVE_CONTEXT", fallback="$7")
            wrk_attrs = {
                "name": "workspace", "agent": agent, "project": project,
                "scope": scope, "blp": blp or "", "ses": session_id,
                "project_root": str(project_root), "updated": _now_iso(),
            }
            if crud_read(str(meta_brain), f"{ac}/WRK:last_touch").get("entries"):
                crud_replace_attrs(str(meta_brain), f"{ac}/WRK:last_touch", wrk_attrs, force=True)
            else:
                crud_add(str(meta_brain), ac, "WRK", "last_touch", wrk_attrs,
                         create_section=True, force=True)
            crud_delete(str(meta_brain), f"{ac}/WRK:current", force=True)
    except Exception:
        pass


def _build_context_header(agent: str, project: str, scope: str, blp: str | None) -> str:
    """HCORTEX header for a freshly bound context."""
    header = f"⬡ {agent} | {project} | {scope}"
    if blp:
        header += f" | {blp}"
    return header


def _governor_handoff_recorded(project_root: Path, actor: str, active: str) -> bool:
    """True when identity.switch/handoff recorded *actor* -> *active*.

    BLP-008: two identity names that both map to GOVERNOR may diverge only
    through a registered handoff (pending ``HND:<active>`` entry or its
    ``identity_switch`` pulse). Without that record a context pointer naming
    another identity contradicts the authenticated actor.
    """
    actor_cf = actor.strip().casefold()
    active_cf = active.strip().casefold()
    if not actor_cf or not active_cf:
        return False
    try:
        from ..core.state._crud import crud_section_id_for_title
        from ..state import crud_read

        brain = project_root / ARQUX_DIR / BRAIN_CORTEX
        ac = crud_section_id_for_title(brain, "ACTIVE_CONTEXT", fallback="$7")
        entries = crud_read(str(brain), f"{ac}/HND:{active}").get("entries", [])
        for entry in entries:
            value = entry.get("value") or {}
            if not isinstance(value, dict):
                continue
            source = str(value.get("from", "") or "").strip().casefold()
            target = str(value.get("to", "") or active).strip().casefold()
            if source == actor_cf and target == active_cf:
                return True
    except Exception:  # noqa: BLE001 — a broken handoff read never authorizes
        pass
    try:
        from ..pulse import read_pulse_from_brain

        for event in read_pulse_from_brain(project_root, limit=None):
            if event.get("kind") != "identity_switch":
                continue
            payload = str(event.get("payload", "") or "").casefold()
            if f"from={actor_cf}" in payload and f"to={active_cf}" in payload:
                return True
    except Exception:  # noqa: BLE001 — pulse history is optional evidence
        pass
    return False


def _takeover_gate(
    actor_ctx: PermissionContext,
    *,
    project: str,
    scope: str,
    project_root: Path,
) -> CortexOUT | None:
    """BLP-008: authorize takeover from the AUTHENTICATED actor, never the pointer.

    The actor role comes from ``role_for_identity(agent_id)`` — the transport
    identity, not the execution context pointer that a reused key could carry.
    The pointer's ``active_agent`` must agree with the actor: absent, the same
    identity, or a registered governor-to-governor identity.switch handoff.
    """
    actor = str(actor_ctx.agent_id or "").strip()
    active = str(actor_ctx.active_agent or "").strip()
    if role_for_identity(actor) != ROLE_GOVERNOR:
        return CortexOUT.error(
            "takeover requires role=governor for the authenticated actor: taking "
            "over a session owned by another identity needs explicit "
            "governor/Architect authorization; open your own session with "
            "intent='new' instead",
            code="PERMISSION_DENIED",
            actor=actor,
            active_agent=active,
            missing_step="governor_authorization",
            next_command=(
                f"session.context_set(project='{project}', scope='{scope}', "
                "intent='new')"
            ),
            manual_ref="handler.how_to(topic='sesion')",
        )
    if active and active.casefold() != actor.casefold():
        allowed_handoff = (
            role_for_identity(active) == ROLE_GOVERNOR
            and _governor_handoff_recorded(project_root, actor, active)
        )
        if not allowed_handoff:
            return CortexOUT.error(
                "takeover denied: the active session identity "
                f"{active!r} differs from the authenticated actor {actor!r} "
                "without a registered governor identity.switch handoff",
                code="PERMISSION_DENIED",
                actor=actor,
                active_agent=active,
                missing_step="identity_coherence",
                next_command=(
                    f"identity.switch(agent_id='{actor}') or "
                    f"session.context_set(project='{project}', scope='{scope}', "
                    "intent='new')"
                ),
                manual_ref="handler.how_to(topic='sesion')",
            )
    return None


def _hygiene_exclusions(
    project_root: Path, execution: str | None, session_ref: str | None = None,
) -> set[str]:
    """Session refs the hygiene gate must ignore for THIS execution (BLP-007).

    Only sessions belonging to the current execution (its open sessions) and
    the explicitly targeted ``session_ref`` (e.g. ``intent='resumed'``) are
    excluded; another execution's open/stale block always keeps blocking.
    """
    excluded: set[str] = set()
    if execution:
        # An unreadable session table excludes nothing (gate still runs).
        with suppress(Exception):
            excluded.update(
                s["session_id"] for s in open_sessions(project_root, execution)
            )
    target = str(session_ref or "").strip()
    if target:
        excluded.add(target)
    return excluded


def timelog_hygiene_gate(
    project_root: Path,
    *,
    exclude_session_refs: set[str] | None = None,
) -> CortexOUT | None:
    """On-demand session-start gate: block if uncontrolled timelog blocks exist.

    Event-driven, no daemons. Returns a CortexOUT error when remediation is
    required, or None when the project is clean / scan fails safely.
    """
    try:
        from ..timelog_control import hygiene_scan
        report = hygiene_scan(project_root, exclude_session_refs=exclude_session_refs)
    except Exception as exc:  # noqa: BLE001 — gate must not crash session start
        logger.warning("timelog hygiene scan failed for %s: %s", project_root, exc)
        return None
    if report.get("status") != "uncontrolled_blocks":
        return None

    findings = report.get("findings", [])
    lines = [
        "TIMELOG_HYGIENE_BLOCKED: uncontrolled open/unterminated timelog block(s) "
        "detected in this project. Remediate before continuing normal session work.",
        "",
        "Findings:",
    ]
    for f in findings:
        lines.append(
            f"- {f.get('session_ref')} / {f.get('block_id')} "
            f"state={f.get('state')} start={f.get('start')} "
            f"last_activity={f.get('last_activity') or '-'} "
            f"elapsed_s={f.get('elapsed_seconds')} reasons={','.join(f.get('reasons', []))} "
            f"revision={f.get('revision')}"
        )
    lines.extend([
        "",
        "Remediation (authorized, audited, no direct edit):",
        "  timelog.review(block_id, changes={...}, reason='...', "
        "authorization_ref='...', expected_revision='<revision>', session_ref='SESxxx')",
        "Then retry the session start.",
    ])
    return CortexOUT.error(
        "\n".join(lines),
        code="TIMELOG_HYGIENE_BLOCKED",
        findings=findings,
        count=report.get("count", len(findings)),
        thresholds=report.get("thresholds", {}),
        policy=report.get("policy", ""),
    )


def _context_set_result(
    *,
    header: str,
    project: str,
    scope: str,
    blp: str | None,
    agent: str,
    session: dict[str, Any],
    session_id: str,
    project_root: Path,
    execution: str,
    lifecycle: dict[str, Any],
    project_brain: Path,
    ctx: PermissionContext | None,
) -> CortexOUT:
    """OUT-WORK for a bound context (session opened or re-attached)."""
    from ..timelog_capture import pending_warning, unbound_warning

    warnings = [
        w for w in (
            unbound_warning(lifecycle, action="session.context_set"),
            pending_warning(lifecycle, action="session.context_set"),
        ) if w
    ]
    previous_execution = session.get("previous_execution", "")
    execution_rebound = bool(previous_execution) and previous_execution != execution
    if execution_rebound:
        # Re-attaching after a restart moves the session's execution binding.
        # Report it instead of letting the previous execution discover it from
        # a timelog block that never appeared (issue 2026-12-01).
        warnings.append(
            f"SESSION_EXECUTION_REBOUND: {session_id} estaba ligada a "
            f"{previous_execution}; ahora queda ligada a {execution}. "
            "La execution anterior ya no registra en esta sesión."
        )
    # Warn if same execution has other open sessions in other projects (issue 2026-12-01).
    try:
        ws_root = find_workspace_root(start=project_root)
        if ws_root and execution:
            others = []
            for tl in ws_root.rglob(".arqux/timelog/*.cortex"):
                try:
                    txt = tl.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue
                if f'execution: "{execution}"' not in txt and f"execution: {execution}" not in txt:
                    continue
                if 'state: "open"' not in txt and "state: open" not in txt:
                    continue
                # identify session and project
                sm = re.search(r'^session_id:\s*"?([^"\n]+)"?', txt, re.M)
                pm = re.search(r'^project:\s*"?([^"\n]+)"?', txt, re.M)
                sid = sm.group(1).strip() if sm else tl.stem
                proj = pm.group(1).strip() if pm else "?"
                if sid == session_id and proj == project:
                    continue
                others.append(f"{sid} ({proj})")
            if others:
                warnings.append(
                    "Otra sesión abierta en esta misma execution: " + ", ".join(sorted(set(others)))
                    + ". Considerá pausarla/cerrarla para evitar timelogs paralelos."
                )
    except Exception:
        pass

    # Concurrent sessions (issue 2026-12-11): surface the same identity's other
    # open sessions (other executions) with the exact resume command, instead
    # of silently stacking a new session after a harness restart.
    try:
        others_same_agent = [
            s for s in list_sessions(project_root)
            if s.get("state") == "open"
            and s.get("session_id") != session_id
            and str(s.get("agent", "") or "").casefold() == str(agent or "").casefold()
        ]
        if others_same_agent:
            ids = sorted(s["session_id"] for s in others_same_agent)
            warnings.append(
                f"Otras sesiones abiertas de esta identidad en otra execution: "
                f"{', '.join(ids)}. Para retomar una: session.context_set(project="
                f"'{project}', scope='{scope}', intent='resumed', session_ref="
                f"'{ids[-1]}'); cerra las que ya no uses."
            )
    except Exception:
        pass

    return CortexOUT.work(
        "session.context.set ok",
        header=header,
        project=project,
        scope=scope,
        blp=blp or "",
        agent=agent,
        session_ref=session_id,
        opened_at=session.get("date", ""),
        timelog=session.get("timelog", ""),
        timelog_path=str(timelog_path(project_root, session_id, session.get("date", ""))),
        execution=execution,
        previous_execution=previous_execution,
        execution_rebound=execution_rebound,
        lifecycle=lifecycle,
        pending_loop=dispatch_pending_loops(project_brain, claimant=execution),
        warnings=warnings,
    )


def context_set(
    project: str,
    scope: str,
    blp: str | None = None,
    intent: str = "new",
    session_ref: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
    takeover: bool = False,
) -> CortexOUT:
    """Set the current session context pointer and open/attach the real session.

    This is the natural mutating binding action, so it is where a session
    becomes real (CYCLE-14 / BLP-001). It locates the workspace from *path*
    (or CWD), resolves the target project from meta-brain.cortex, validates it
    has a brain.cortex, opens or re-attaches the session identity bound to this
    execution, writes the per-execution context document, and refreshes
    ``WRK:last_touch`` in the workspace meta-brain.

    The legacy ``.arqux/context.cortex`` slot is retired (GRADIENT-12) and is
    not written here: it was shared by every client and never proved which
    execution was working.

    Args:
        intent: ``new`` (default) opens or recovers this execution's session;
            ``resumed`` re-attaches ``session_ref`` without changing its id or
            its original start.
        session_ref: explicit ``SESxxx`` reference, required by ``resumed``.
        takeover: explicit governor/Architect authorization to re-attach or
            reopen a session owned by another identity (SESSION_OWNED_BY_OTHER
            otherwise). Restricted to role=governor and recorded as a
            session_takeover pulse.
    """
    # Phase 1: locate workspace (from path or CWD)
    ws_root = find_workspace_root(start=path)
    if ws_root is None:
        return CortexOUT.error("no workspace root found", code="NOT_FOUND")

    agent, execution = _resolve_context_identity(ctx, ws_root)

    # Phase 2: resolve target project (workspace container != project root).
    project_root = _resolve_project_from_meta_brain(ws_root, project)
    if project_root is None:
        project_root_hint = (ws_root.parent / project).resolve()
        return CortexOUT.error(
            f"project {project!r} not found from workspace {ws_root.parent} "
            f"(expected a project root with {ARQUX_DIR}/{BRAIN_CORTEX}, e.g. {project_root_hint}; "
            "workspace root is a container, not a governed project). "
            "Register the project in meta-brain/projects registry or pass the workspace root as path.",
            code="NOT_FOUND",
        )

    # Phase 3: validate target project has a brain.cortex
    project_brain = project_root / ARQUX_DIR / BRAIN_CORTEX
    if not project_brain.exists():
        return CortexOUT.error(
            f"project {project!r} resolved to {project_root} but has no {ARQUX_DIR}/{BRAIN_CORTEX} "
            "(governed project root required; workspace container is not valid here)",
            code="NOT_FOUND",
        )

    # BLP-008: takeover authorization uses the authenticated actor + coherence
    # with the context pointer before any session state is touched.
    actor_ctx: PermissionContext | None = None
    if takeover:
        actor_ctx = ctx or PermissionContext.from_env(project_root=ws_root)
        takeover_error = _takeover_gate(
            actor_ctx, project=project, scope=scope, project_root=project_root,
        )
        if takeover_error is not None:
            return takeover_error

    # Phase 3.5: session-start timelog hygiene gate (T-017, on-demand, no daemons).
    # Any uncontrolled open/unterminated block in the target project must be
    # remediated before normal session work continues. BLP-007: this
    # execution's own sessions and the target session never self-block.
    hygiene_blocked = timelog_hygiene_gate(
        project_root,
        exclude_session_refs=_hygiene_exclusions(
            project_root, execution, session_ref
        ),
    )
    if hygiene_blocked is not None:
        return hygiene_blocked

    # Phase 4: open or re-attach the real session for this execution.
    # Without an unambiguous execution binding the newest global session is
    # never borrowed: the call is rejected instead (AC-03).
    if not execution:
        return CortexOUT.error(
            "no execution binding available for session identity — start the MCP "
            "transport (or set ARQUX_EXECUTION_KEY) so the session can be tied to "
            "this execution instead of the workspace's latest session",
            code="SESSION_BINDING_REQUIRED",
        )
    session, session_error = _open_or_attach_session(
        project_root,
        agent=agent,
        project=project,
        execution=execution,
        scope=scope,
        blp=blp,
        intent=intent,
        session_ref=session_ref,
        takeover=takeover,
        # BLP-020 / R3: the domain gate authorizes the takeover from the same
        # authenticated actor context the handler gate validated (env-bound
        # when the transport supplied no explicit ctx).
        ctx=actor_ctx if takeover else ctx,
    )
    if session_error is not None:
        return session_error

    session_id = session["session_id"]

    # Takeover of another identity's session leaves an audit trail attributed
    # to the AUTHENTICATED actor, never to the context pointer (BLP-008).
    if takeover:
        pulse_actor = str(
            (actor_ctx.agent_id if actor_ctx is not None else None) or agent or ""
        )
        taken_from = str(session.get("previous_agent") or "")
        if taken_from and pulse_actor and taken_from.casefold() != pulse_actor.casefold():
            with suppress(Exception):
                record_pulse(
                    project_root,
                    task_id="-",
                    kind="session_takeover",
                    agent=pulse_actor,
                    payload=(
                        f"session takeover {session_id} from {taken_from} to "
                        f"{pulse_actor} (actor={pulse_actor}, "
                        f"taken_from={taken_from}, session_ref={session_id})"
                    ),
                    ses_ref=session_id or None,
                )

    # Phase 5: write the context.
    _write_context_state(
        ws_root, execution,
        agent=agent, project=project, scope=scope, blp=blp,
        session_id=session_id, project_root=project_root,
    )

    header = _build_context_header(agent, project, scope, blp)

    # CYCLE-14 / BLP-003: binding to a project opens the session block.
    from ..timelog_capture import observe

    lifecycle = observe(project_root, ctx, event="open",
                        operation_ref=f"session:{session_id}", activity="session")

    return _context_set_result(
        header=header,
        project=project,
        scope=scope,
        blp=blp,
        agent=agent,
        session=session,
        session_id=session_id,
        project_root=project_root,
        execution=execution,
        lifecycle=lifecycle,
        project_brain=project_brain,
        ctx=ctx,
    )


def _pending_autonomous_loop(brain_path: Path) -> dict[str, str] | None:
    """Surface an unfinished autonomous loop declared in ``WRK:current``.

    Kept for backward compatibility (BLP-020 tests); the live dispatcher is
    :func:`arqux.loops.dispatch_pending_loops` (BLP-023).
    """
    from ..loops import _legacy_pending_loop

    found = _legacy_pending_loop(Path(brain_path))
    if not found:
        return None
    return {"loop": found["loop"], "phase": found["phase"],
            "next": found.get("next", "")}


def _execution_slug(execution: str | None) -> str:
    """Filesystem-safe, collision-free name for an execution key.

    The key comes from the environment or the transport. Sanitising alone is not
    enough: ``a/b`` and ``a_b`` would both become ``a_b`` and two different
    executions would share one context file. A short digest of the *full* key
    disambiguates them, and truncation can no longer merge two long keys.
    """
    if not execution:
        return ""
    import hashlib

    readable = re.sub(r"[^A-Za-z0-9._-]", "_", execution).strip("._")[:64] or "exec"
    digest = hashlib.sha256(execution.encode("utf-8")).hexdigest()[:12]
    return f"{readable}-{digest}"


def _context_file(ws_root: Path, execution: str | None) -> Path:
    """This execution's context file.

    The workspace slot is a fallback only for workspaces that predate
    per-execution contexts. Once any execution has its own file, reading
    another execution's slot would hand it that execution's scope and session.
    """
    slug = _execution_slug(execution)
    if slug:
        scoped = ws_root / CONTEXTS_DIR / f"{slug}.cortex"
        if scoped.exists():
            return scoped
    contexts = ws_root / CONTEXTS_DIR
    if slug and contexts.exists() and any(contexts.glob("*.cortex")):
        return ws_root / CONTEXTS_DIR / f"{slug}.cortex"  # absent: no context yet
    return ws_root / CONTEXT_CORTEX


def _write_context(ws_root: Path, execution: str | None, document: str) -> Path | None:
    """Persist *document* under this execution's own context file.

    GRADIENT-12: without an execution slug there is no file to write — the
    retired shared ``context.cortex`` slot is no longer recreated; the
    meta-brain ``WRK:last_touch`` update the caller performs right after is
    the canonical shared pointer. Returns the written path or ``None``.
    """
    slug = _execution_slug(execution)
    if not slug:
        return None
    target = ws_root / CONTEXTS_DIR / f"{slug}.cortex"
    target.parent.mkdir(parents=True, exist_ok=True)
    from ..cortex.atomic import atomic_write_text

    atomic_write_text(document, str(target), keep_backup=False)
    return target


def context_get(
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Read the current context pointer.

    Prefers this execution's own context file and falls back to the workspace
    slot written by callers that predate it. Read-only.
    """
    ws_root = find_workspace_root(start=path)
    if ws_root is None:
        return CortexOUT.error("no workspace root found", code="NOT_FOUND")

    execution = (ctx.execution_key if ctx else None) or authoritative_execution_key()
    context_path = _context_file(ws_root, execution)

    raw = ""
    result: dict[str, str] = {}
    if context_path.exists():
        raw = context_path.read_text(encoding="utf-8")
    elif context_path == ws_root / CONTEXT_CORTEX:
        # Canon (GRADIENT-12): the retired global slot's replacement is
        # meta-brain ACTIVE_CONTEXT (WRK:last_touch). It applies ONLY when the
        # resolution actually chose the global slot — when per-execution
        # contexts exist, a missing scoped file must NOT leak another
        # execution's pointer (N-06).
        meta_brain = ws_root / META_BRAIN_CORTEX
        if meta_brain.exists():
            try:
                from ..core.state._crud import crud_section_id_for_title
                from ..state import crud_read
                ac = crud_section_id_for_title(meta_brain, "ACTIVE_CONTEXT", fallback="$7")
                ents = crud_read(str(meta_brain), f"{ac}/WRK:last_touch").get("entries", [])
                if not ents:
                    # Legacy name — workspaces written before the rename.
                    ents = crud_read(str(meta_brain), f"{ac}/WRK:current").get("entries", [])
                if ents:
                    val = ents[0].get("value") or {}
                    if isinstance(val, dict):
                        result = {k: str(v) for k, v in val.items() if v is not None}
            except Exception:
                result = {}
        if not result:
            return CortexOUT.error("no context set", code="NOT_FOUND")
    else:
        return CortexOUT.error("no context set", code="NOT_FOUND")

    # Canonical CTX:{agent_id}{k:"v"} entry; fall back to the pre-canonical
    # CTX:{agent_id} k="v" line still found in older context files.
    # The $0 glossary declares ``CTX:ctx_contract{...}`` — a *_contract
    # sigil is a declaration, never the live entry, so it is skipped.
    #
    # The agent id may contain spaces: the writer emits ``CTX:{agent}{...}``
    # with the resolved display name (e.g. "Governor Role", "Executor Role"),
    # so the reader must accept everything up to the opening brace instead of
    # stopping at the first space. A space-free pattern silently dropped the
    # whole entry and returned only ``agent``, losing scope/project/session.
    entry_match = None
    for m in re.finditer(r"CTX:([^{\n]+?)\{([^}]*)\}", raw):
        if m.group(1).endswith("_contract"):
            continue
        entry_match = m
        break
    if entry_match is not None:
        m = entry_match
        result["agent"] = m.group(1)
        for key, val in re.findall(r'(\w+):"([^"]*)"', m.group(2)):
            result[key] = val
    else:
        for m in re.finditer(r"CTX:(\S+)\s+(.+)", raw):
            agent_name = m.group(1)
            if "{" in agent_name or agent_name.endswith("_contract"):
                continue
            result["agent"] = agent_name
            pairs = m.group(2)
            for pair in re.findall(r'(\w+)="([^"]*)"', pairs):
                result[pair[0]] = pair[1]
            break

    if not result:
        return CortexOUT.error("invalid context format", code="PARSE_ERROR")

    header = (
        f"⬡ {result.get('agent', '?')}"
        f" | {result.get('project', '?')}"
        f" | {result.get('scope', '?')}"
    )
    if result.get("blp"):
        header += f" | {result['blp']}"

    return CortexOUT.work(
        "session.context.get ok",
        header=header,
        **result,
    )


register_context_getter(context_get)
