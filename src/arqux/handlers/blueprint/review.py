"""Blueprint review/completion handlers.

complete, ac, re_delegate, block_for_architect, fail, cancel
"""

from __future__ import annotations

import re

from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from ...sync import _read_gate_table, reconcile_cycle, sync_brain
from ._helpers import (
    BP_BLOCKED,
    BP_CANCELLED,
    BP_DONE,
    BP_DRAFT,
    BP_IN_PROGRESS,
    BP_READY,
    QUALITY_GATES,
    TERMINAL_STATES,
    AmbiguousBlueprint,
    BlueprintCycleClosed,
    _cross_agent_notice,
    _effective_status,
    _find_ac,
    _find_blueprint,
    _mark_table_ac,
    _now_iso,
    _read_blueprint,
    _record_bp_evidence,
    _record_to_brain,
    _require_writable_cycle,
    _resolve_root,
    _section,
    _transition,
    _validate_execution_complete,
    _validate_item_id,
    _write_blueprint,
    inline_item_text_problem,
    section_conformance,
)

#: Roles permitted to certify an acceptance criterion. An executor is
#: excluded by construction (BLP-005 CA-08, R-15).
CERTIFIER_ROLES: frozenset[str] = frozenset({"auditor", "governor"})


def _guard_terminal(fm: dict, action: str) -> CortexOUT | None:
    """Reject state overrides from terminal states (BLP-004 D-06)."""
    if _effective_status(fm) in TERMINAL_STATES:
        return CortexOUT.error(
            f"cannot {action} from terminal state {fm.get('status')}",
            code="INVALID_STATE",
        )
    return None

# ---------------------------------------------------------------------------
# blueprint.complete
# ---------------------------------------------------------------------------


def complete_blueprint(
    bp_id: str,
    evidence: str | None = None,
    path: str | None = None,
    cycle: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Declare execution complete. State → done (completado + aprobado implicitamente)."""
    root = _resolve_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    bp_path, fm, body = _find_blueprint(root, bp_id, cycle=cycle)
    if bp_path is None:
        return CortexOUT.error(f"blueprint {bp_id} not found", code="NOT_FOUND")

    # BLP-005 H-01: a closed cycle is immutable.
    try:
        _require_writable_cycle(root, str(fm.get("cycle", "") or cycle or ""))
    except BlueprintCycleClosed as exc:
        return CortexOUT.error(str(exc), code="CYCLE_CLOSED", cycle=exc.cycle)

    # BLP-022 invariante A: reject before mutating when this project has session
    # identity but none is bound to this execution (E-1805).
    from ...timelog_capture import require_bound_session

    rejection = require_bound_session(root, ctx, action="blueprint.complete")
    if rejection:
        return CortexOUT.error(
            rejection["message"], code=rejection["code"],
            remediation=rejection["remediation"],
            missing_step=rejection.get("missing_step"),
            next_command=rejection.get("next_command"),
            manual_ref=rejection.get("manual_ref"),
        )

    manual_ref = "handler.how_to(topic='blueprint')"
    err = _transition(bp_id, fm.get("status", BP_DRAFT), BP_DONE)
    if err:
        from ...core.protocol import instructive_error

        return instructive_error(
            "INVALID_STATE",
            err,
            missing_step="claim",
            next_command=f"blueprint.claim(bp_id='{bp_id}')",
            manual_ref=manual_ref,
        )

    execution_errors = _validate_execution_complete(body, evidence)
    if execution_errors:
        from ...core.protocol import instructive_error

        return instructive_error(
            "EXECUTION_INCOMPLETE",
            "Cannot complete: Blueprint execution evidence is incomplete.",
            missing_step="tasks_and_acs",
            next_command=f"blueprint.task(bp_id='{bp_id}', task_id='T-N.N', status='completed')",
            manual_ref=manual_ref,
            **execution_errors,
        )

    conformance = section_conformance(body)
    if conformance:
        from ...core.protocol import instructive_error

        return instructive_error(
            "VALIDATION",
            f"Cannot complete: Blueprint {bp_id} does not satisfy section conformance: "
            + "; ".join(conformance),
            missing_step="section_conformance",
            next_command=f"blueprint.update(bp_id='{bp_id}', section=N)",
            manual_ref=manual_ref,
            missing=conformance,
        )

    fm["status"] = BP_DONE
    fm["closed_at"] = _now_iso()
    fm["updated_at"] = _now_iso()
    fm["evidence"] = evidence or ""

    # BLP-003: never persist `anonymous` governor/executor on completion, and
    # keep quality_gates@ in sync with §18.
    caller = (ctx or PermissionContext.from_env(project_root=root)).effective_agent
    for role in ("governor", "executor"):
        current = str(fm.get(role, "")).strip()
        if not current or current.lower() == "anonymous":
            fm[role] = caller
    for gate_key, gate_val in _read_gate_table(_section(body, 18), QUALITY_GATES).items():
        fm[gate_key] = gate_val
    fm.pop("quality_gates", None)
    fm.pop("quality_gates@", None)

    _write_blueprint(bp_path, fm, body, handler="blueprint.complete")

    # Record completion in brain
    _record_to_brain(root, bp_id, "done", evidence or "")

    # Record evidence in brain PULSE — surfaced so a lost event is visible
    # in the handler output (audit B-09), not just in a log.
    evidence_event = _record_bp_evidence(root, bp_id, "blueprint.complete",
                        f"BLP {bp_id} completed — {evidence or 'execution done'}",
                        ctx=ctx)

    from ...timelog_capture import observe, unbound_warning

    lifecycle = observe(root, ctx, event="close",
                        operation_ref=f"blueprint:{bp_id}",
                        activity=f"blueprint:{bp_id}")

    # Auto-sync brain context
    sync_brain(
        root,
        "blueprint.complete",
        focus="Próximo BLP o cierre de ciclo",
        metrics={"blueprints_done": 1},
        detail=f"BLP {bp_id} completed and approved",
    )

    cycle_id = fm.get("cycle", "")
    if cycle_id:
        reconcile_cycle(root, cycle_id)

    return CortexOUT.work(
        f"blueprint.complete ok id={bp_id}",
        blueprint_id=bp_id,
        status=BP_DONE,
        evidence=evidence or "",
        evidence_event=evidence_event or "UNRECORDED",
        lifecycle=lifecycle,
        warnings=[w for w in (unbound_warning(lifecycle, action="blueprint.complete"),) if w],
        instruction="Blueprint completed and approved. Check if cycle can be closed.",
    )


# ---------------------------------------------------------------------------
# blueprint.fail
# ---------------------------------------------------------------------------


def fail_blueprint(
    bp_id: str,
    reason: str,
    path: str | None = None,
    cycle: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Blueprint hit an obstacle. State → blocked."""
    root = _resolve_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    bp_path, fm, body = _find_blueprint(root, bp_id, cycle=cycle)
    if bp_path is None:
        return CortexOUT.error(f"blueprint {bp_id} not found", code="NOT_FOUND")

    guard = _guard_terminal(fm, "fail")
    if guard:
        return guard

    fm["prior_status"] = fm.get("status", "")
    fm["status"] = BP_BLOCKED
    fm["blocked_reason"] = reason
    fm["updated_at"] = _now_iso()
    _write_blueprint(bp_path, fm, body, handler="blueprint.fail")

    cycle_id = fm.get("cycle", "")
    if cycle_id:
        reconcile_cycle(root, cycle_id)

    return CortexOUT.work(
        f"blueprint.fail ok id={bp_id} reason={reason!r}",
        blueprint_id=bp_id,
        status=BP_BLOCKED,
        reason=reason,
        instruction="Governor evaluates: re-plan or cancel.",
    )


# ---------------------------------------------------------------------------
# blueprint.cancel
# ---------------------------------------------------------------------------


def cancel_blueprint(
    bp_id: str,
    reason: str | None = None,
    path: str | None = None,
    cycle: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Cancel a Blueprint. State → cancelled. Works from any non-terminal state."""
    root = _resolve_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")
    bp_path, fm, body = _find_blueprint(root, bp_id, cycle=cycle)
    if bp_path is None:
        return CortexOUT.error(f"blueprint {bp_id} not found", code="NOT_FOUND")

    guard = _guard_terminal(fm, "cancel")
    if guard:
        return guard

    fm["prior_status"] = fm.get("status", "")
    fm["status"] = BP_CANCELLED
    fm["cancelled_reason"] = reason or "cancelled"
    fm["closed_at"] = _now_iso()
    fm["updated_at"] = _now_iso()
    _write_blueprint(bp_path, fm, body, handler="blueprint.cancel")
    outcome_event = _record_to_brain(root, bp_id, "cancelled", reason or "")

    # Auto-sync brain context
    sync_brain(
        root,
        "blueprint.cancel",
        metrics={"blueprints_cancelled": 1},
        detail=f"{bp_id} cancelled: {reason or ''}",
    )

    cycle_id = fm.get("cycle", "")
    if cycle_id:
        reconcile_cycle(root, cycle_id)

    return CortexOUT.work(
        f"blueprint.cancel ok id={bp_id}",
        blueprint_id=bp_id, status=BP_CANCELLED, reason=reason,
        evidence_event=outcome_event or "UNRECORDED",
    )


# ---------------------------------------------------------------------------
# blueprint.re_delegate
# ---------------------------------------------------------------------------


def re_delegate_blueprint(
    bp_id: str,
    path: str | None = None,
    cycle: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Re-delegate after verification failure. Re-opens a done/blocked blueprint."""
    root = _resolve_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    bp_path, fm, body = _find_blueprint(root, bp_id, cycle=cycle)
    if bp_path is None:
        return CortexOUT.error(f"blueprint {bp_id} not found", code="NOT_FOUND")

    valid_from = _effective_status(fm)
    if valid_from not in (BP_DONE, BP_BLOCKED):
        return CortexOUT.error(
            f"Blueprint is {valid_from} — must be done or blocked to re-delegate",
            code="INVALID_STATE",
        )

    fm["status"] = BP_IN_PROGRESS
    fm["updated_at"] = _now_iso()
    _write_blueprint(bp_path, fm, body, handler="blueprint.re_delegate")

    cycle_id = fm.get("cycle", "")
    if cycle_id:
        reconcile_cycle(root, cycle_id)

    return CortexOUT.work(
        f"blueprint.re_delegate ok id={bp_id}",
        blueprint_id=bp_id,
        status=BP_IN_PROGRESS,
        instruction="Executor retries. Re-open from done/blocked back to in_progress.",
    )


# ---------------------------------------------------------------------------
# blueprint.block_for_architect
# ---------------------------------------------------------------------------


def block_for_architect(
    bp_id: str,
    path: str | None = None,
    cycle: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Mark Blueprint for Architect manual review (3rd fail)."""
    root = _resolve_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    bp_path, fm, body = _find_blueprint(root, bp_id, cycle=cycle)
    if bp_path is None:
        return CortexOUT.error(f"blueprint {bp_id} not found", code="NOT_FOUND")

    guard = _guard_terminal(fm, "block_for_architect")
    if guard:
        return guard

    fm["prior_status"] = fm.get("status", "")
    fm["status"] = BP_BLOCKED
    fm["blocked_reason"] = "Architect manual review required"
    fm["updated_at"] = _now_iso()
    _write_blueprint(bp_path, fm, body, handler="blueprint.block_for_architect")

    cycle_id = fm.get("cycle", "")
    if cycle_id:
        reconcile_cycle(root, cycle_id)

    return CortexOUT.work(
        f"blueprint.block_for_architect ok id={bp_id}",
        blueprint_id=bp_id,
        status=BP_BLOCKED,
        instruction="Present to Architect: 'Blueprint failed verification 3 times. Your decision?'",
    )


# ---------------------------------------------------------------------------
# blueprint.ac
# ---------------------------------------------------------------------------


def certify_criterion(
    bp_id: str,
    ac_id: str,
    evidence: str,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Certify one acceptance criterion, enforcing role separation.

    BLP-005 CA-08. This wraps :func:`ac_blueprint` with two rules that the
    original handler lacked:

    1. **Role gate.** Only ``auditor`` and ``governor`` may certify. An
       ``executor`` is refused, even when its ``agent_id`` differs from the
       one that produced the evidence — the role is assigned by the
       permission model and cannot be self-declared at call time.
    2. **Evidence required.** A criterion cannot be verified without a
       non-empty evidence reference. Absence of evidence is not a pass.

    Args:
        bp_id: Blueprint ID.
        ac_id: Acceptance criterion ID, e.g. ``"CA-01"``.
        evidence: Verifiable reference to what proves the criterion.
        path: Project root. Defaults to cwd.
        ctx: Permission context. Its role decides whether certification
            is allowed.

    Returns:
        ``CortexOUT``. ``OUT-ERROR`` when the role may not certify or no
        evidence was supplied.
    """
    context = ctx or PermissionContext.from_env()
    role = getattr(context, "role", "")
    if role not in CERTIFIER_ROLES:
        return CortexOUT.error(
            f"role {role!r} may not certify acceptance criteria; "
            f"allowed: {sorted(CERTIFIER_ROLES)}",
            code="PERMISSION_DENIED",
        )
    if not evidence or not evidence.strip():
        return CortexOUT.error(
            "evidence is required: absence of evidence is not certification",
            code="INVALID_ARGS",
        )
    return ac_blueprint(
        bp_id=bp_id,
        ac_id=ac_id,
        status="verified",
        evidence=evidence,
        path=path,
        ctx=context,
    )


_NOTE_LINE_RE = re.compile(r"^\s*>")

# Any marker-like opener (`<!-- BLP:`, `<!--- /BLP:`, …). Evidence and reason
# are written verbatim into the body, so a literal citation of a marker would
# unbalance the BLP structure and block every later blueprint.update.
_MARKER_LIKE_RE = re.compile(r"<!(?=-+\s*/?\s*BLP\s*:)", re.IGNORECASE)


def _neutralize_markers(text: str | None) -> str | None:
    """Escape marker-like sequences so a citation cannot alter BLP structure."""
    if not text:
        return text
    return _MARKER_LIKE_RE.sub("&lt;!", text)


def _supersede_fail_notes(body: str, ac_line: str, ts: str) -> str:
    """Stamp the FAIL notes under an AC line as superseded (E-2074).

    The history is kept verbatim — every ``> [ts] FAIL:`` note stays on
    disk — but a later verification marks each one ``(superseded —
    verified at <ts>)`` so a reader no longer sees a live failure under
    a certified criterion.
    """
    lines = body.split("\n")
    first = ac_line.split("\n", 1)[0]
    try:
        i = lines.index(first)
    except ValueError:
        return body
    changed = False
    j = i + 1
    while j < len(lines) and _NOTE_LINE_RE.match(lines[j]):
        if "FAIL:" in lines[j] and "superseded" not in lines[j]:
            lines[j] = f"{lines[j]} (superseded — verified at {ts})"
            changed = True
        j += 1
    return "\n".join(lines) if changed else body


def _ac_state_from_line(line: str, ac_format: str) -> str:
    """State of one AC line: verified/failed (table) or verified/pending (checkbox)."""
    if ac_format == "table":
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        return cells[-1].strip().lower() if cells else "pending"
    m = re.match(r"^- \[([ ~x])\]", line)
    return "verified" if m and m.group(1) == "x" else "pending"


def _ac_notes_under(body: str, line: str) -> list[str]:
    lines = body.splitlines()
    try:
        i = lines.index(line)
    except ValueError:
        return []
    notes: list[str] = []
    j = i + 1
    while j < len(lines) and lines[j].lstrip().startswith(">"):
        notes.append(lines[j].strip())
        j += 1
    return notes


# ---------------------------------------------------------------------------
# §12 AC section format (BLP-014): an AC is written in the section's format.
# ---------------------------------------------------------------------------

_SECTION_12_OPEN = "<!-- BLP:12 -->"
_SECTION_12_CLOSE = "<!-- /BLP:12 -->"
# Same shapes ``_find_ac`` recognises: canonical checkbox and legacy table row.
_AC_CHECKBOX_LINE_RE = re.compile(
    r"^- \[[ ~x]\] \*\*(?:AC|CA)-\d+(?:\s*\([^)]*\))?:\*\* .+$", re.MULTILINE
)
_AC_TABLE_ROW_RE = re.compile(r"^\|\s*(?:AC|CA)-\d+\s*\|[^\n]+$", re.MULTILINE)
#: Pending status literal of the legacy AC table (fixtures use "pending";
#: ``_ac_state_from_line`` reports it and remove treats exactly this value as
#: "no verification state yet").
_TABLE_AC_PENDING = "pending"


def _section_12_text(body: str) -> str | None:
    """§12 body between its marker pair, or None when the pair is absent."""
    start = body.find(_SECTION_12_OPEN)
    if start == -1:
        return None
    start += len(_SECTION_12_OPEN)
    end = body.find(_SECTION_12_CLOSE, start)
    if end == -1:
        return None
    return body[start:end]


def _ac_section_format(section: str) -> tuple[str, int, int]:
    """§12 format as ``(kind, checkbox_lines, table_rows)``.

    ``kind`` is ``"mixed"`` when both formats coexist (no write is safe),
    ``"table"`` when legacy table rows carry the ACs and ``"checkbox"``
    otherwise (including an empty section).
    """
    checkbox = len(_AC_CHECKBOX_LINE_RE.findall(section))
    table = len(_AC_TABLE_ROW_RE.findall(section))
    if checkbox and table:
        return "mixed", checkbox, table
    if table:
        return "table", checkbox, table
    return "checkbox", checkbox, table


def _mixed_ac_section_error(
    bp_id: str, ac_id: str, checkbox: int, table: int
) -> CortexOUT:
    """Refuse to write into a §12 that carries both AC formats (BLP-014)."""
    return CortexOUT.error(
        f"§12 mixes {checkbox} checkbox AC line(s) and {table} legacy table AC "
        f"row(s); normalize §12 to one format before {ac_id} can be written",
        code="INVALID_STATE",
        reason="mixed_section_12_format",
        checkbox_count=checkbox,
        table_count=table,
        hint=(
            f"blueprint.update(bp_id='{bp_id}', section='12', content=...) "
            "to normalize every AC to one format"
        ),
    )


def _table_ac_row(section: str, ac_id: str, title: str) -> str:
    """A new legacy-table AC row matching the column count of the table."""
    widths = [
        len(line.strip().strip("|").split("|"))
        for line in _AC_TABLE_ROW_RE.findall(section)
    ]
    columns = max([3, *widths])
    cells = [ac_id, title, *([""] * (columns - 3)), _TABLE_AC_PENDING]
    return "| " + " | ".join(cells) + " |"


def _insert_table_ac_row(section: str, row: str) -> str:
    """Insert *row* directly after the last legacy table AC row of §12."""
    lines = section.splitlines(keepends=True)
    insert_at: int | None = None
    for i, line in enumerate(lines):
        if _AC_TABLE_ROW_RE.match(line.rstrip("\n")):
            insert_at = i
    if insert_at is None:
        return section
    if not lines[insert_at].endswith("\n"):
        lines[insert_at] += "\n"
    lines.insert(insert_at + 1, row + "\n")
    return "".join(lines)


def ac_blueprint(
    bp_id: str,
    ac_id: str,
    status: str | None = None,
    evidence: str | None = None,
    reason: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
    cycle: str | None = None,
    op: str | None = None,
    title: str | None = None,
) -> CortexOUT:
    """Verify one AC in §12. Fail triggers auto re-delegate (max 3).

    ``op`` adds, edits or removes ONE acceptance criterion atomically
    (issue 2026-12-11) without touching any other item, its state or notes.
    """
    evidence = _neutralize_markers(evidence)
    reason = _neutralize_markers(reason)
    root = _resolve_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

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

    if op is not None:
        if op not in ("add", "edit", "remove"):
            return CortexOUT.error("op must be one of add|edit|remove", code="INVALID_ARGS")
        if _effective_status(fm) not in (BP_DRAFT, BP_READY, BP_IN_PROGRESS):
            return CortexOUT.error(
                f"blueprint is {fm.get('status')} — item ops require draft/ready/in_progress",
                code="INVALID_STATE",
            )
        ts = _now_iso()
        op_caller = (ctx or PermissionContext.from_env(project_root=root)).effective_agent
        op_cross_agent, op_cross_warnings = _cross_agent_notice(fm, ctx, bp_id, root)
        ac_format, checkbox_count, table_count = _ac_section_format(
            _section_12_text(body) or _section(body, 12)
        )
        if ac_format == "mixed":
            return _mixed_ac_section_error(
                bp_id, ac_id, checkbox_count, table_count
            )
        if op == "add":
            invalid_id = _validate_item_id("ac_id", ac_id)
            if invalid_id:
                return invalid_id
            if not (title or "").strip():
                return CortexOUT.error("op=add requires title", code="INVALID_ARGS")
            problem = inline_item_text_problem(title, field="title")
            if problem:
                return CortexOUT.error(problem, code="INVALID_ARGS")
            if _find_ac(body, ac_id):
                return CortexOUT.error(f"ac {ac_id} already exists", code="ALREADY_EXISTS")
            close_idx = body.find(_SECTION_12_CLOSE)
            if close_idx == -1 or _section_12_text(body) is None:
                return CortexOUT.error("section 12 not found via marker pair", code="NOT_FOUND")
            if ac_format == "table":
                sec_start = body.find(_SECTION_12_OPEN) + len(_SECTION_12_OPEN)
                section = body[sec_start:close_idx]
                new_section = _insert_table_ac_row(
                    section, _table_ac_row(section, ac_id, title.strip())
                )
                body = body[:sec_start] + new_section + body[sec_start + len(section):]
            else:
                prefix = body[:close_idx]
                sep = "" if prefix.endswith("\n") else "\n"
                body = prefix + sep + f"- [ ] **{ac_id}:** {title.strip()}\n" + body[close_idx:]
        else:
            found = _find_ac(body, ac_id)
            if not found:
                return CortexOUT.error(
                    f"ac {ac_id} not found (searched checkbox and table formats)",
                    code="NOT_FOUND",
                )
            old_line, ac_format = found
            if op == "edit":
                if not (title or "").strip():
                    return CortexOUT.error("op=edit requires title", code="INVALID_ARGS")
                problem = inline_item_text_problem(title, field="title")
                if problem:
                    return CortexOUT.error(problem, code="INVALID_ARGS")
                if ac_format == "checkbox":
                    head = re.match(
                        r"^(- \[[ ~x]\] \*\*" + re.escape(ac_id)
                        + r"(?:\s*\([^)]*\))?:\*\* )(.*)$",
                        old_line,
                    )
                    if not head:
                        return CortexOUT.error(
                            f"ac {ac_id} checkbox line shape is not editable",
                            code="INVALID_STATE",
                        )
                    body = body.replace(old_line, head.group(1) + title.strip(), 1)
                else:
                    cells = [c.strip() for c in old_line.strip().strip("|").split("|")]
                    if len(cells) < 3:
                        return CortexOUT.error(
                            f"ac {ac_id} table row has <3 cells", code="INVALID_STATE"
                        )
                    cells[1] = title.strip()
                    body = body.replace(old_line, "| " + " | ".join(cells) + " |", 1)
            else:  # remove
                state = _ac_state_from_line(old_line, ac_format)
                notes = _ac_notes_under(body, old_line)
                if state != "pending" or notes:
                    return CortexOUT.error(
                        f"ac {ac_id} has verification state/notes; removing it would "
                        "erase them (ITEM_STATE_WOULD_BE_LOST)",
                        code="ITEM_STATE_WOULD_BE_LOST",
                        lost=[{"kind": "ac_state", "item": ac_id, "detail": state}]
                        + [{"kind": "note", "detail": n[:160]} for n in notes],
                    )
                lines = body.splitlines(keepends=True)
                for i, ln in enumerate(lines):
                    if ln.rstrip("\n") == old_line:
                        j = i + 1
                        while j < len(lines) and lines[j].lstrip().startswith(">"):
                            j += 1
                        del lines[i:j]
                        break
                body = "".join(lines)

        fm["updated_at"] = ts
        _write_blueprint(bp_path, fm, body, handler="blueprint.ac")
        reread = _read_blueprint(bp_path)
        if reread is None:
            return CortexOUT.error(
                "write verification failed: the blueprint could not be re-read",
                code="WRITE_NOT_VERIFIED", ac_id=ac_id,
            )
        _, verify_body = reread
        verify_found = _find_ac(verify_body, ac_id)
        if op in ("add", "edit"):
            if not verify_found or title.strip() not in verify_found[0]:
                return CortexOUT.error(
                    f"write verification failed: ac {ac_id} text not on disk",
                    code="WRITE_NOT_VERIFIED", ac_id=ac_id, cycle=resolved_cycle,
                )
        elif verify_found:
            return CortexOUT.error(
                f"write verification failed: ac {ac_id} still on disk after remove",
                code="WRITE_NOT_VERIFIED", ac_id=ac_id, cycle=resolved_cycle,
            )

        evidence_event = _record_bp_evidence(
            root, bp_id, "blueprint.ac",
            f"AC {ac_id} {op}" + (f" — {title.strip()}" if title else ""),
            ctx=ctx,
        )
        if op_cross_agent:
            _record_bp_evidence(
                root, bp_id, "blueprint.ac",
                f"cross-agent edit by {op_caller} (op={op})",
                ctx=ctx,
            )
        from ...timelog_capture import observe, unbound_warning

        lifecycle = observe(root, ctx, event="update",
                            operation_ref=f"blueprint:{bp_id}:ac:{ac_id}",
                            activity=f"blueprint:{bp_id}:ac:{ac_id}")
        op_fields = {
            "blueprint_id": bp_id,
            "ac_id": ac_id,
            "op": op,
            "status": "item_op",
            "evidence_event": evidence_event or "UNRECORDED",
            "lifecycle": lifecycle,
            "warnings": [w for w in (unbound_warning(lifecycle, action="blueprint.ac"),) if w]
            + op_cross_warnings,
        }
        if op_cross_agent:
            op_fields["cross_agent_edit"] = True
        return CortexOUT.work(
            f"blueprint.ac ok id={bp_id} ac={ac_id} op={op}",
            **op_fields,
        )

    if _effective_status(fm) != BP_IN_PROGRESS:
        return CortexOUT.error(
            f"blueprint is {fm.get('status')} — must be in_progress",
            code="INVALID_STATE",
        )

    if status not in ("verified", "failed"):
        return CortexOUT.error("status must be 'verified' or 'failed'", code="INVALID_ARGS")

    found = _find_ac(body, ac_id)
    if not found:
        return CortexOUT.error(
            f"ac {ac_id} not found (searched checkbox and table formats)",
            code="NOT_FOUND",
        )

    old_line, ac_format = found
    ts = _now_iso()

    if ac_format == "table":
        marked = _mark_table_ac(old_line, status)
        if marked is None:
            return CortexOUT.error(
                f"ac {ac_id} table row has <3 cells — cannot identify status column",
                code="INVALID_STATE",
            )
        new_line = marked
        if status == "verified":
            new_line += f"\n  > [{ts}] Verified: {evidence}" if evidence else f"\n  > [{ts}] Verified"
        else:
            reason_text = reason or "AC verification failed"
            new_line += f"\n  > [{ts}] FAIL: {reason_text}" + (f" — {evidence}" if evidence else "")
        body = body.replace(old_line, new_line, 1)
    elif status == "verified":
        new_line = old_line.replace(old_line[2:5], "[x]", 1)
        if evidence:
            new_line += f"\n  > [{ts}] Verified: {evidence}"
        body = body.replace(old_line, new_line, 1)
    else:
        new_line = old_line  # keep unchecked
        reason_text = reason or "AC verification failed"
        if evidence:
            new_line += f"\n  > [{ts}] FAIL: {reason_text} — {evidence}"
        else:
            new_line += f"\n  > [{ts}] FAIL: {reason_text}"
        body = body.replace(old_line, new_line, 1)

    # E-2074: a verified AC must not keep live FAIL notes beneath it —
    # they are kept in history but stamped as superseded.
    if status == "verified":
        body = _supersede_fail_notes(body, new_line, ts)

    fm["updated_at"] = ts
    _write_blueprint(bp_path, fm, body, handler="blueprint.ac")

    # Record evidence in brain PULSE — surfaced (audit B-09).
    evidence_event = _record_bp_evidence(root, bp_id, "blueprint.ac",
                        f"AC {ac_id} {status}{' — ' + (evidence or reason or '') if status == 'failed' else ' — ' + (evidence or '')}",
                        ctx=ctx)

    from ...timelog_capture import observe, unbound_warning

    lifecycle = observe(root, ctx, event="update",
                        operation_ref=f"blueprint:{bp_id}:ac:{ac_id}",
                        activity=f"blueprint:{bp_id}:ac:{ac_id}")

    fields = {
        "blueprint_id": bp_id,
        "ac_id": ac_id,
        "status": status,
        "evidence_event": evidence_event or "UNRECORDED",
        "lifecycle": lifecycle,
        "warnings": [w for w in (unbound_warning(lifecycle, action="blueprint.ac"),) if w],
    }
    if status == "failed":
        fields["instruction"] = "AC failed. Re-open via blueprint.re_delegate() if needed."
    return CortexOUT.work(
        f"blueprint.ac ok id={bp_id} ac={ac_id} status={status}",
        **fields,
    )
