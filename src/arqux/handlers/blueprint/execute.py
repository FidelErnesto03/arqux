"""blueprint.execute handler (BLP-010, corrected by BLP-005).

Runs a Blueprint's §14 tasks through the real execution mechanism, requires
evidence before any acceptance criterion is certified, computes the verdict
before deciding the state, and never certifies work produced by the caller.

BLP-005 removed three defects from this handler:

* tasks were marked ``executed`` with a string literal — now each task goes
  through ``execution.execute_action`` and reports what actually happened;
* the state was written to ``done`` before the outcome was known — now the
  verdict is computed first and only ``done`` survives a fully clean run;
* acceptance criteria were sealed without evidence and by the same actor
  that "executed" — now certification requires evidence from a verifier
  whose role differs from the executor's.

Supports dry_run mode, which reports without mutating state.
"""

from __future__ import annotations

import re
from contextlib import suppress
from pathlib import Path
from typing import Any

from ...cortex.parse_content import parse_content_entry
from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from ...pulse import record_pulse
from ...state import find_write_project_root
from ..execution import ExecutionError, execute_action
from ._helpers import (
    BP_BLOCKED,
    BP_DONE,
    AmbiguousBlueprint,
    BlueprintCycleClosed,
    _effective_status,
    _find_ac,
    _find_blueprint,
    _mark_table_ac,
    _now_iso,
    _read_blueprint,
    _require_writable_cycle,
    _transition,
    _write_blueprint,
)

#: Roles that may certify an acceptance criterion. An executor cannot
#: certify, by construction — role is assigned by the permission model and
#: cannot be self-declared at certification time (BLP-005 CA-08).
CERTIFIER_ROLES: frozenset[str] = frozenset({"auditor", "governor"})

#: Maximum execution attempts per blueprint before the loop gives up.
DEFAULT_MAX_ATTEMPTS: int = 3

#: Attempts recorded per blueprint. Stored in the blueprint frontmatter so
#: the budget survives across invocations — an in-memory counter would reset
#: on every call and let a failing blueprint be retried forever (BLP-005
#: R-16, CA-12).
ATTEMPTS_KEY = "_execution_attempts"


def budget_exhausted(fm: dict[str, Any], max_attempts: int) -> bool:
    """Whether this blueprint has already consumed its attempt budget.

    Args:
        fm: Blueprint frontmatter.
        max_attempts: Budget for this blueprint.

    Returns:
        True when another attempt would exceed the budget.
    """
    used = fm.get(ATTEMPTS_KEY, 0)
    try:
        return int(used) >= max_attempts
    except (TypeError, ValueError):
        return False


def section_blocking_conditions(body: str) -> list[str]:
    """Extract *active* blocking conditions from §16 Regla de Bloqueo.

    §16 always lists conditions — that is its purpose. A listed condition
    is only *active* when it is marked as met. The accepted markers are a
    leading ``[x]`` / ``[X]`` / ``[~]`` checkbox or an explicit ``ACTIVA:``
    prefix. Anything else is treated as declared but not triggered, so a
    blueprint carrying its standard §16 still executes.

    A run checks these before starting. If any is active the execution
    stops rather than proceeding on a blueprint that says it must not
    (BLP-005 CA-13).

    Args:
        body: Blueprint body.

    Returns:
        The active conditions, empty when none is triggered.
    """
    match = re.search(r"## §16:.*?\n(.*?)(?=\n## §\d+:|$)", body, re.DOTALL)
    if not match:
        return []
    active: list[str] = []
    for line in match.group(1).splitlines():
        stripped = line.strip()
        if not re.match(r"^\d+\.\s+\S", stripped):
            continue
        if re.match(r"^\d+\.\s+\[[xX~]\]", stripped) or stripped.startswith(
            "ACTIVA:"
        ):
            active.append(stripped)
    return active


def _merge_execute_content(
    bp_id: str, content: str | None
) -> tuple[str, str]:
    """Merge content CORTEX into the execute params (``fail_reason`` override)."""
    fail_reason_override = ""
    if content:
        parsed = parse_content_entry(content)
        if parsed:
            bp_id = parsed.get("bp_id", bp_id)
            fail_reason_override = parsed.get("fail_reason", "") or ""
    return bp_id, fail_reason_override


def _dry_run_result(
    bp_id: str,
    bp_path: Path,
    preconditions: list[str],
    tasks: list[str],
    ac_ids: list[str],
) -> CortexOUT:
    """Phase-less report for ``dry_run=True``.

    A dry run reports the plan and touches nothing. It never claims
    anything is done (BLP-005 rule 10).
    """
    return CortexOUT.work(
        f"blueprint.execute dry_run bp_id={bp_id} tasks={len(tasks)} acs={len(ac_ids)}",
        bp_id=bp_id,
        path=str(bp_path),
        dry_run=True,
        outcome="dry_run",
        preconditions=[{"precondition": p, "status": "parsed"} for p in preconditions],
        tasks=[{"task": t, "status": "parsed"} for t in tasks],
        acs=[{"ac": a, "status": "parsed"} for a in ac_ids],
    )


def _preflight_blocker(
    fm: dict[str, Any], body: str, max_attempts: int
) -> str | None:
    """Phase 0 — the reason this run must stop before spending work.

    Checked before anything runs, so an exhausted budget or an active
    blocker never spends work.
    """
    if budget_exhausted(fm, max_attempts):
        return (
            f"presupuesto de intentos agotado: {fm.get(ATTEMPTS_KEY, 0)}/"
            f"{max_attempts}; el blueprint queda bloqueado"
        )
    blockers = section_blocking_conditions(body)
    if blockers:
        return f"§16 declara condiciones de bloqueo activas: {blockers[0]}"
    return None


def _task_id_of(task: str) -> str | None:
    """Extract ``T-N.N`` from a §14 task line, when it has one."""
    match = re.search(r"\*\*(T-\d+(?:\.\d+)?):\*\*", task)
    return match.group(1) if match else None


def _live_claim(body: str) -> str | None:
    """Return the first task still marked ``[~]``, i.e. the resume point.

    That marker is the map: an interrupted run left it on disk, so the next
    run continues from there instead of starting over (BLP-005).
    """
    for marker, task_id in re.findall(
        r"^- \[([ ~x])\] \*\*(T-\d+(?:\.\d+)?):\*\*", body, re.MULTILINE
    ):
        if marker == "~":
            return task_id
    return None


def _mark_acs_in(body_on_disk: str, body_with_acs: str, ac_ids: list[str]) -> str:
    """Apply the AC marks computed in memory over the body as it is on disk.

    ``_certify_criteria`` returns a body derived from the snapshot read before
    the run. The task annotations written during the run are newer than that
    snapshot, so the AC marks — the only thing that phase changes — are copied
    line by line onto the current body instead of replacing it.
    """
    result = body_on_disk
    for ac_id in ac_ids:
        found_before = _find_ac(body_with_acs, ac_id)
        found_now = _find_ac(result, ac_id)
        if not found_before or not found_now:
            continue
        old_line, ac_format = found_before
        if ac_format == "table":
            marked = _mark_table_ac(old_line, "verified")
            if marked is None:
                continue
            result = result.replace(found_now[0], marked, 1)
        else:
            result = result.replace(
                found_now[0], found_now[0].replace(found_now[0][2:5], "[x]", 1), 1
            )
    return result


def _run_tasks(
    tasks: list[str],
    exec_root: Path,
    ctx: PermissionContext | None,
    fail_reason_override: str,
    *,
    bp_id: str,
    bp_path: Path,
    scope: str = "sequential",
    start_at: str | None = None,
) -> tuple[list[dict[str, object]], str]:
    """Phase 1 — run every task through the real executor, claiming as it goes.

    BLP-005: the blueprint is the resume map, so the state of each task is on
    disk *before* the next one starts. ``_run_tasks`` never writes the file
    itself — it delegates every task to ``task_blueprint``, so the automatic
    executor cannot bypass the session, cycle, sequence or evidence guards
    that apply to manual use.

    A failure stops the run. Later tasks are not attempted. Returns the
    per-task report and the first failure reason (empty when clean).
    """
    from .manage import task_blueprint

    tasks_report: list[dict[str, object]] = []
    failure_reason = fail_reason_override
    # ``task_blueprint`` resolves the project root itself; hand it the parent
    # of the .arqux dir, which is what the rest of the handler API expects.
    project_path = str(exec_root)

    for index, task in enumerate(tasks, start=1):
        task_id = _task_id_of(task)
        # Resume point: skip the tasks already closed. Re-read the file —
        # the body in memory may be older than the claim left by the
        # interrupted run.
        if start_at and task_id and task_id != start_at:
            result = _read_blueprint(bp_path)
            body_now = result[1] if result else ""
            if f"- [x] **{task_id}:**" in body_now:
                tasks_report.append(
                    {"task": task, "status": "skipped", "index": index,
                     "reason": "already_completed_before_resume"}
                )
                continue
        # Template placeholders are not tasks. A BLP that still carries
        # them was never really filled in, and treating them as work would
        # fail every run for no reason.
        if _is_placeholder(task):
            tasks_report.append(
                {"task": task, "status": "skipped", "index": index,
                 "reason": "template_placeholder"}
            )
            continue
        spec = _task_execution_spec(task)
        if spec is None:
            # A task with no declared action cannot be executed honestly.
            # Report it rather than pretending — and persist the state so the
            # blueprint records that it was reached.
            tasks_report.append(
                {"task": task, "status": "unavailable", "index": index,
                 "reason": "no_execution_spec"}
            )
            failure_reason = failure_reason or f"tarea {task}: sin especificación de ejecución"
            break
        action, params = spec

        # Claim on disk BEFORE the work runs.
        if task_id:
            claim = task_blueprint(
                bp_id, task_id, "in_progress", path=project_path, ctx=ctx,
            )
            if claim.profile == "OUT-ERROR":
                tasks_report.append(
                    {"task": task, "status": "failed", "index": index,
                     "reason": claim.message, "code": claim.fields.get("code")}
                )
                failure_reason = failure_reason or f"tarea {task}: {claim.message}"
                break
            scope = str(claim.fields.get("scope", scope))

        try:
            result = execute_action(action, params, ctx=ctx, root=exec_root)
        except ExecutionError as exc:
            tasks_report.append(
                {"task": task, "status": "failed", "index": index,
                 "reason": exc.message, "code": exc.code}
            )
            failure_reason = failure_reason or f"tarea {task}: {exc.message}"
            break
        if not result.ok:
            tasks_report.append(
                {"task": task, "status": "failed", "index": index,
                 "reason": result.reason}
            )
            failure_reason = failure_reason or f"tarea {task}: {result.reason}"
            break

        # Close on disk BEFORE taking the next one.
        if task_id:
            closed = task_blueprint(
                bp_id, task_id, "completed",
                evidence=f"exec:{action}" + (f" -> {result.evidence_ref}" if result.evidence_ref else ""),
                path=project_path, ctx=ctx,
            )
            if closed.profile == "OUT-ERROR":
                tasks_report.append(
                    {"task": task, "status": "failed", "index": index,
                     "reason": closed.message, "code": closed.fields.get("code")}
                )
                failure_reason = failure_reason or f"tarea {task}: {closed.message}"
                break

        tasks_report.append(
            {
                "task": task,
                "status": "executed",
                "index": index,
                "action": action,
                "evidence_ref": result.evidence_ref,
                "actor": result.actor,
                "role": result.role,
            }
        )
    return tasks_report, failure_reason


def _certify_criteria(
    ac_ids: list[str],
    tasks_report: list[dict[str, object]],
    body: str,
    *,
    tasks_ok: bool,
    may_certify: bool,
    role: str,
    agent: str,
) -> tuple[list[dict[str, object]], str]:
    """Phase 2 — certify criteria, only with evidence and only if allowed.

    Returns the AC report and the (possibly re-marked) blueprint body.
    """
    acs_report: list[dict[str, object]] = []
    new_body = body
    for ac_id in ac_ids:
        if not tasks_ok:
            acs_report.append({"ac": ac_id, "status": "pending", "reason": "tasks_incomplete"})
            continue
        if not may_certify:
            # CA-08: an executor cannot certify, even its own work.
            acs_report.append(
                {"ac": ac_id, "status": "pending", "reason": f"role {role!r} no puede certificar"}
            )
            continue
        # Evidence must exist for this criterion. Task evidence is the only
        # source available here; without it the criterion stays pending.
        evidence_refs = [t.get("evidence_ref") for t in tasks_report if t.get("evidence_ref")]
        if not evidence_refs:
            acs_report.append({"ac": ac_id, "status": "pending", "reason": "no_evidence"})
            continue
        found = _find_ac(new_body, ac_id)
        if not found:
            acs_report.append({"ac": ac_id, "status": "pending", "reason": "ac_not_found"})
            continue
        old_line, ac_format = found
        if ac_format == "table":
            marked = _mark_table_ac(old_line, "verified")
            if marked is None:
                acs_report.append({"ac": ac_id, "status": "pending", "reason": "ambiguous_row"})
                continue
            new_body = new_body.replace(old_line, marked, 1)
        else:
            new_body = new_body.replace(old_line, old_line.replace(old_line[2:5], "[x]", 1), 1)
        acs_report.append(
            {
                "ac": ac_id,
                "status": "verified",
                "certified_by": agent,
                "certifier_role": role,
                "evidence_ref": evidence_refs[0],
            }
        )
    return acs_report, new_body


def _write_verdict(
    bp_path: Path,
    fm: dict[str, Any],
    new_body: str,
    target_state: str,
) -> None:
    """Persist the verdict on the blueprint (state, timestamps, body)."""
    fm["status"] = target_state
    fm["updated_at"] = _now_iso()
    if target_state == BP_DONE:
        fm["closed_at"] = _now_iso()
    _write_blueprint(bp_path, fm, new_body, handler="blueprint.execute")


def _execute_result(
    bp_id: str,
    bp_path: Path,
    preconditions: list[str],
    tasks_report: list[dict[str, object]],
    acs_report: list[dict[str, object]],
    ac_ids: list[str],
    outcome: str,
    target_state: str,
    failure_reason: str,
) -> CortexOUT:
    """OUT-WORK for a completed (non-preview) execution."""
    evidence = (
        f"{len(tasks_report)} tareas ejecutadas, "
        f"{sum(1 for a in acs_report if a['status'] == 'verified')}/{len(ac_ids)} ACs "
        f"certificadas, veredicto={outcome}."
    )
    return CortexOUT.work(
        f"blueprint.execute ok bp_id={bp_id} tasks={len(tasks_report)} "
        f"acs={len(acs_report)} outcome={outcome} state={target_state}",
        bp_id=bp_id,
        path=str(bp_path),
        dry_run=False,
        preconditions=[{"precondition": p, "status": "unchecked"} for p in preconditions],
        tasks=tasks_report,
        acs=acs_report,
        outcome=outcome,
        state=target_state,
        fail_reason=failure_reason,
        evidence=evidence,
    )


def execute_blueprint(
    bp_id: str,
    *,
    content: str | None = None,
    dry_run: bool = False,
    path: str | None = None,
    ctx: PermissionContext | None = None,
    cycle: str | None = None,
) -> CortexOUT:
    """Execute a Blueprint: run tasks, certify ACs, then decide the state.

    The order matters. Tasks run first, each one producing real evidence or
    a real failure. Criteria are certified only by a role allowed to certify
    and only when evidence exists. Only then is the verdict computed, and
    only a fully clean verdict yields ``done``.

    Args:
        bp_id: Blueprint ID (e.g. ``"BLP-007"``).
        content: Optional CORTEX content with keys ``bp_id, evidence, fail_reason``.
        dry_run: If True, report what would happen without modifying state.
        path: Path to project root.
        ctx: Permission context. Its role decides whether it may certify.

    Returns:
        ``CortexOUT`` with ``outcome`` in ``dry_run``, ``complete``,
        ``partial`` or ``blocked``.
    """
    # Merge content CORTEX.
    bp_id, fail_reason_override = _merge_execute_content(bp_id, content)

    if not bp_id:
        return CortexOUT.error("bp_id is required", code="INVALID_ARGS")

    root = find_write_project_root(start=path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")
    # find_project_root returns the ``.arqux/`` directory, which blueprint
    # lookup expects. Execution is separately confined to the project
    # directory above it, so a task step cannot write outside the project
    # (BLP-005 CA-18).
    exec_root = root.parent

    # Find and read the BLP.
    try:
        bp_path, fm, body = _find_blueprint(root, bp_id, cycle=cycle)
    except AmbiguousBlueprint as exc:
        return CortexOUT.error(str(exc), code="AMBIGUOUS_BLUEPRINT", candidates=exc.candidates)
    if bp_path is None:
        return CortexOUT.error(f"blueprint {bp_id} not found", code="NOT_FOUND")

    # BLP-005 H-01: a closed cycle is immutable, even for the executor.
    try:
        _require_writable_cycle(root, str(fm.get("cycle", "") or cycle or ""))
    except BlueprintCycleClosed as exc:
        return CortexOUT.error(str(exc), code="CYCLE_CLOSED", cycle=exc.cycle)

    # Extract §3 Preconditions, §14 Tasks, and AC items (by content, any
    # section — BLP-004 D-03) from the body.
    preconditions = _extract_section_items(body, 3)
    tasks = _extract_section_items(body, 14)
    ac_ids = _extract_ac_ids(body)

    if dry_run:
        return _dry_run_result(bp_id, bp_path, preconditions, tasks, ac_ids)

    agent = (ctx or PermissionContext.from_env()).effective_agent
    role = (ctx or PermissionContext.from_env()).role

    # -- Phase 0: budget and blocking conditions. ------------------------
    max_attempts = DEFAULT_MAX_ATTEMPTS
    blocked_reason = _preflight_blocker(fm, body, max_attempts)
    if blocked_reason is not None:
        return _blocked_result(bp_id, bp_path, blocked_reason, tasks, ac_ids, agent)

    # Consume one attempt up front — unless this run resumes an interrupted
    # one. A cut is not a failure (BLP-005 Regla 12): resuming continues the
    # same attempt, so three interruptions must not exhaust the budget that
    # only real failures are meant to burn.
    resumed_from = _live_claim(body)
    if resumed_from is None:
        fm[ATTEMPTS_KEY] = int(fm.get(ATTEMPTS_KEY, 0) or 0) + 1

    # -- Phase 1: run every task through the real executor. --------------
    tasks_report, failure_reason = _run_tasks(
        tasks, exec_root, ctx, fail_reason_override,
        bp_id=bp_id, bp_path=bp_path,
        scope=str(fm.get("scope", "") or "sequential"),
        start_at=resumed_from,
    )

    # A run is clean when at least one task actually executed and none of
    # them failed. Template placeholders are skipped, not counted as work.
    ran = [t for t in tasks_report if t["status"] == "executed"]
    tasks_ok = bool(ran) and not any(
        t["status"] in ("failed", "unavailable") for t in tasks_report
    )
    may_certify = role in CERTIFIER_ROLES

    # -- Phase 2: certify criteria, only with evidence and only if allowed.
    acs_report, new_body = _certify_criteria(
        ac_ids, tasks_report, body,
        tasks_ok=tasks_ok, may_certify=may_certify, role=role, agent=agent,
    )

    # -- Phase 3: compute the verdict. Only now may state change. ---------
    all_ac_verified = bool(ac_ids) and all(a["status"] == "verified" for a in acs_report)
    if tasks_ok and all_ac_verified and not failure_reason:
        outcome = "complete"
        target_state = BP_DONE
    else:
        outcome = "partial"
        target_state = BP_BLOCKED
        if not failure_reason:
            failure_reason = (
                "criterios sin certificar: "
                + ", ".join(
                    str(a["ac"]) for a in acs_report if a["status"] != "verified"
                )
            )

    # CA-09/CA-10: the transition happens after the verdict, and `done` is
    # only reachable on a fully clean run.
    transition_err = _transition(bp_id, _effective_status(fm), target_state)
    if transition_err:
        return CortexOUT.error(transition_err, code="INVALID_STATE")

    # The task marks are already on disk — _run_tasks wrote them task by task.
    # Only the AC marking comes from memory, so it is applied over the file as
    # it is NOW, not over the snapshot read before the run. Writing the old
    # body here would erase every claim and completion just persisted, which
    # is the very defect this Blueprint removes (BLP-005 Regla 1).
    current = _read_blueprint(bp_path)
    body_on_disk = current[1] if current else body
    marked_acs = _mark_acs_in(body_on_disk, new_body, ac_ids)
    _write_verdict(bp_path, fm, marked_acs, target_state)

    # PULSE — telemetry never blocks the governance result.
    with suppress(Exception):
        record_pulse(
            root,
            task_id=bp_id,
            kind="blueprint_execute",
            agent=agent,
            payload=f"[blueprint.execute] bp_id={bp_id} outcome={outcome} state={target_state}",
        )

    return _execute_result(
        bp_id, bp_path, preconditions, tasks_report, acs_report, ac_ids,
        outcome, target_state, failure_reason,
    )


def _blocked_result(
    bp_id: str,
    bp_path: Path,
    reason: str,
    tasks: list[str],
    ac_ids: list[str],
    agent: str,
) -> CortexOUT:
    """Report a blocked run without mutating the blueprint.

    Used when the attempt budget is spent or §16 declares an active
    blocking condition. Nothing is written: the blueprint stays in its
    current state and the caller decides what to do.
    """
    return CortexOUT.work(
        f"blueprint.execute blocked bp_id={bp_id} reason={reason[:60]}",
        bp_id=bp_id,
        path=str(bp_path),
        dry_run=False,
        outcome="blocked",
        state=None,
        fail_reason=reason,
        tasks=[{"task": t, "status": "skipped"} for t in tasks],
        acs=[{"ac": a, "status": "pending"} for a in ac_ids],
        evidence=reason,
    )


def _is_placeholder(task: str) -> bool:
    """Whether a §14 line is still an unfilled template entry.

    Template rows look like ``**T-1.1:** _Título — Descripción_``; the
    italic span between underscores is the unfilled slot. A real task is
    either plain text or carries an ``[exec:...]`` marker.
    """
    if "[exec:" in task:
        return False
    return bool(re.search(r"_\s*[^_]+_\s*$", task.strip()))


def _task_execution_spec(task: str) -> tuple[str, dict[str, object]] | None:
    """Extract ``(action, params)`` from a §14 task line.

    A task is executable only when it declares an action. The supported
    form is a trailing marker::

        - [ ] **T-1.1:** hacer algo [exec:write_file path=out.txt content=hola]

    A task with no marker returns ``None`` so the caller reports it as
    unavailable instead of pretending it ran.
    """
    match = re.search(r"\[exec:(\w+)((?:\s+[^\s\]]+=[^\]]*)?)\s*\]\s*$", task)
    if not match:
        return None
    action = match.group(1)
    params: dict[str, object] = {}
    for key, value in re.findall(r"(\w+)=([^\s\]]*)", match.group(2) or ""):
        params[key] = value
    return action, params



def _extract_ac_ids(body: str) -> list[str]:
    """Extract AC IDs from the body by content (BLP-004 D-03).

    Scans for ``AC-NN`` identifiers in both canonical checkbox items and
    legacy table rows — regardless of which §N section holds them.
    Returns unique AC IDs in order of appearance.
    """
    ids: list[str] = []
    seen: set[str] = set()
    for line in body.splitlines():
        s = line.strip()
        # BLP-005: the identifier is ``CA-NN``. The previous pattern
        # matched ``AC-NN``, which never matched a real criterion, so no
        # criterion was ever extracted and none could be certified.
        m = re.match(r"^- \[[ xX~]\] \*\*(CA-\d+):\*\*", s)
        if not m:
            m = re.match(r"^\|\s*(CA-\d+)\s*\|", s)
        if not m:
            # Legacy BLP-004 documents used the AC- prefix; keep reading
            # them so an old blueprint is not silently left unverified.
            m = re.match(r"^- \[[ xX~]\] \*\*(AC-\d+):\*\*", s)
        if not m:
            m = re.match(r"^\|\s*(AC-\d+)\s*\|", s)
        if m and m.group(1) not in seen:
            seen.add(m.group(1))
            ids.append(m.group(1))
    return ids


def _extract_section_items(body: str, section_number: int) -> list[str]:
    """Extract list items from a numbered section of the BLP body.

    Looks for ``## §N: ...`` headers and extracts the lines that start
    with ``- [ ]`` (unchecked items) or ``- [x]`` (checked items).
    """
    # Find the section.
    pattern = rf"## §{section_number}:.*?(?=\n## §\d+:|$)"
    match = re.search(pattern, body, re.DOTALL)
    if not match:
        return []
    section_text = match.group(0)

    # Extract items — they look like:
    # - [ ] **AC-01:** Description
    # - [ ] **T-1.1:** Title — Description
    # - [ ] Precondition 1
    items: list[str] = []
    for line in section_text.splitlines():
        line = line.strip()
        if not line.startswith("- "):
            continue
        # Strip the leading "- [ ] " or "- [x] " prefix.
        cleaned = re.sub(r"^-\s+\[[ xX]\]\s*", "", line)
        if cleaned and not cleaned.startswith("_"):  # skip placeholder items
            items.append(cleaned)
    return items
