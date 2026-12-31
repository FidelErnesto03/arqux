"""`evidence` module — append-only trace inside the project brain.

Handlers:
    evidence.record  — append an evidence entry to the brain's PULSE section
    evidence.list    — query the evidence trail (reads from brain PULSE)
    evidence.read    — read a single evidence event by ID

Per the architecture decision (gap 1+6 fix), pulse entries NO LONGER live
in a separate `pulse.jsonl` file. They live inside the project brain's
PULSE section. This keeps the project mind in one place and makes the
brain the single source of truth for every agent working concurrently.
"""

from __future__ import annotations

from ..cortex_out import CortexOUT
from ..execution import authoritative_execution_key
from ..permissions import PermissionContext
from ..pulse import read_pulse_from_brain, record_pulse
from ..session_identity import current_session_ref
from ..state import find_project_root


def record_evidence(
    task_id: str,
    kind: str,
    payload: str,
    path: str | None = None,
    cycle: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Append an evidence entry to the brain's PULSE section.

    Cycle attribution is deterministic (BLP-002): explicit ``cycle`` must
    exist and contain the task; otherwise the current cycle wins only when it
    contains the task, then a unique containing cycle, else TASK_AMBIGUOUS.
    """
    root = find_project_root(start=path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    # Reuse the deterministic task resolver (BLP-006 / BLP-002 F1).
    from .task import _current_cycle_id, _resolve_task_file

    current_cycle = _current_cycle_id(root, str(root))
    chosen, matches = _resolve_task_file(
        root, task_id, cycle=cycle, current_cycle_id=current_cycle
    )
    if chosen is None:
        if cycle:
            return CortexOUT.error(
                f"task {task_id} not found in cycle {cycle}",
                code="NOT_FOUND",
                task_id=task_id,
                cycle=cycle,
                hint="Verifica task_id/cycle con task.list(cycle=...)",
            )
        candidates = sorted(
            {m.parent.parent.name for m in matches if m.parent.parent.name}
        )
        if len(candidates) > 1:
            return CortexOUT.error(
                f"task {task_id} exists in multiple cycles: {', '.join(candidates)}; pass cycle=",
                code="TASK_AMBIGUOUS",
                task_id=task_id,
                candidates=candidates,
                hint=f"evidence.record(task_id='{task_id}', cycle='<CICLO>', ...)",
            )
        return CortexOUT.error(f"task {task_id} not found in any cycle", code="NOT_FOUND")

    cycle_id = chosen.parent.parent.name

    agent = (ctx or PermissionContext.from_env()).effective_agent
    ses_ref = current_session_ref(root, (ctx.execution_key if ctx else None) or authoritative_execution_key())
    event_id = record_pulse(
        root,
        task_id=task_id,
        kind=kind,
        agent=agent,
        payload=payload,
        cycle=cycle_id,
        ses_ref=ses_ref or None,
    )

    return CortexOUT.work(
        f"evidence.record ok task={task_id} kind={kind} (in brain PULSE)",
        event_id=event_id,
        task_id=task_id,
        cycle=cycle_id,
        ses_ref=ses_ref,
        storage="brain.pulse",
    )


def list_evidence(
    task_id: str | None = None,
    cycle: str | None = None,
    since: str | None = None,
    limit: int | None = 100,
    path: str | None = None,
    ctx: PermissionContext | None = None,
    offset: int = 0,
) -> CortexOUT:
    """Query the evidence trail (reads from the brain's PULSE section).

    Paginated: fields total, returned, offset and next_offset report
    the pagination state.
    """
    root = find_project_root(start=path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    try:
        limit_i = 100 if limit is None else int(limit)
        offset_i = int(offset)
    except (TypeError, ValueError):
        return CortexOUT.error("limit and offset must be integers", code="INVALID_ARGS")
    if limit_i < 1 or offset_i < 0:
        return CortexOUT.error("limit must be >= 1 and offset must be >= 0", code="INVALID_ARGS")

    events = read_pulse_from_brain(
        root,
        task_id=task_id,
        cycle=cycle,
        since=since,
        limit=None,
    )
    total = len(events)
    page = events[offset_i : offset_i + limit_i]
    next_offset = offset_i + limit_i if offset_i + limit_i < total else None

    rows = [_pulse_row(e) for e in page]
    return CortexOUT.work(
        f"events={len(page)} (from brain PULSE)",
        events=[e.get("id", "?") for e in page],
        rows=rows,
        total=total,
        returned=len(page),
        offset=offset_i,
        next_offset=next_offset,
        storage="brain.pulse",
    )


def _pulse_row(event: dict[str, str], detail_limit: int = 200) -> dict[str, str]:
    """Compact event row for the portal snapshot (detail is truncated, never fabricated)."""
    payload = " ".join(str(event.get("payload") or "").split())
    detail = payload if len(payload) <= detail_limit else payload[: detail_limit - 1] + "…"
    return {
        "id": event.get("id", "?"),
        "kind": event.get("kind", ""),
        "actor": event.get("agent", ""),
        "detail": detail,
        "ts": event.get("ts", ""),
        "task": event.get("task", ""),
        "cycle": event.get("cycle", ""),
        "ses_ref": event.get("ses_ref", ""),
    }


def read_evidence(
    event_id: str,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Read a single evidence event by ID (from the brain's PULSE section)."""
    root = find_project_root(start=path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    events = read_pulse_from_brain(root, limit=10_000)
    for event in events:
        if event.get("id") == event_id:
            return CortexOUT.work(
                f"event={event_id} (from brain PULSE)",
                event=event,
                storage="brain.pulse",
            )
    return CortexOUT.error(f"event {event_id} not found", code="NOT_FOUND")


handler_schemas = [
    {"name": "evidence.record", "fn": record_evidence, "description": "Append an evidence entry to the brain's PULSE section. Cycle attribution is deterministic: explicit cycle must contain the task (else NOT_FOUND); without cycle the current cycle wins if it contains the task, then a unique containing cycle, else TASK_AMBIGUOUS with candidates.", "input_schema": {"type": "object", "properties": {"task_id": {"type": "string"}, "kind": {"type": "string", "enum": ["note", "artifact", "decision", "metric", "blocker"]}, "payload": {"type": "string"}, "path": {"type": "string", "description": "Path to project root. Defaults to cwd."}, "cycle": {"type": "string", "description": "Explicit owning cycle ID (e.g. CYCLE-26). Must contain task_id; if omitted, the current cycle wins when it contains the task, then a unique cycle, else TASK_AMBIGUOUS."}}, "required": ["task_id", "kind", "payload"]}},
    {"name": "evidence.list", "fn": list_evidence, "description": "Query the evidence trail. Paginated: limit (default 100) + offset; fields total, returned, offset, next_offset report the pagination state.", "input_schema": {"type": "object", "properties": {"task_id": {"type": "string"}, "cycle": {"type": "string"}, "since": {"type": "string"}, "limit": {"type": "integer", "default": 100, "description": "Max events per page."}, "offset": {"type": "integer", "default": 0, "description": "Events to skip before the page."}, "path": {"type": "string", "description": "Path to project root. Defaults to cwd."}}}},
    {"name": "evidence.read", "fn": read_evidence, "description": "Read a single evidence event by ID.", "input_schema": {"type": "object", "properties": {"event_id": {"type": "string"}, "path": {"type": "string", "description": "Path to project root. Defaults to cwd."}}, "required": ["event_id"]}},
]
