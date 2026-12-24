"""`indicators` module — centralized, MCP-served indicator readings.

Family superior: ``indicators``. Inside it we expose the levels ArqUX has
(workspace first, then project/cycle/blueprint/task/session as they are built).

Handlers:
    indicators.workspace — workspace-level indicators (health, projects,
        cycles, blueprints, tasks, attention, drift). The SAME computation the
        read-only portal renders, so an agent and the portal see identical
        numbers.
    indicators.project — project-level indicators (cycles, blueprints, tasks,
        attention, knowledge, subprojects, health, drift). The same
        computation the portal's lazy project drill runs.
    indicators.cycle — cycle-level indicators (status, blueprints, tasks,
        closing gate, attention). A slice of collect_project — the same
        computation the portal's cycle view renders.
    indicators.blueprint — blueprint-level indicators (contract gates,
        §14 execution, identity, evidence). The blueprint's own question is
        'what did this contract promise and where does it stand'.
    indicators.task — task-level indicators (work order: objective,
        steps, acceptance criteria, evidence). The task's own question is
        'what am I asked to do, who owns it, and how is done proven'.
        Governed T-NNN only — contract T-N.N items live in the blueprint.

The Architect directive (CYCLE-18): every number the portal draws must come
from the MCP. This handler is that single source; ``serve_ui`` reuses the same
``collect_workspace`` / ``collect_project`` computation so the portal cannot
diverge.
"""

from __future__ import annotations

from typing import Any

from ..cortex_out import CortexOUT
from ..indicators import (
    collect_blueprint,
    collect_cycle,
    collect_project,
    collect_task,
    collect_workspace,
)
from ..permissions import PermissionContext
from ..state import find_project_root, find_workspace_root


def workspace(path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
    """Workspace-level indicators — the same numbers the portal draws.

    Resolves the workspace the same way ``workspace.status`` does: ``path``
    (default cwd) is walked up to the directory containing
    ``.arqux/meta-brain.cortex``; that directory's parent is the workspace root.
    """
    gov = find_workspace_root(start=path)
    if gov is None:
        return CortexOUT.error("workspace not initialized", code="NOT_FOUND")
    ws_root = gov.parent  # find_workspace_root returns <ws>/.arqux
    if ctx is None:
        ctx = PermissionContext.from_env()
    data = collect_workspace(ws_root, ctx)["indicators"]
    return CortexOUT.work("workspace indicators", **data)


def project(path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
    """Project-level indicators — the same numbers the portal's project view draws.

    Resolves the project the same way ``project.status`` does: ``path``
    (default cwd) is walked up to the directory containing
    ``.arqux/brain.cortex``. Pass ``path`` to target any governed project in
    the workspace (the portal passes its canonical relpath, anchored to the
    workspace by ``serve_ui`` before it ever reaches here).
    """
    gov = find_project_root(start=path)
    if gov is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")
    # find_project_root returns <project>/.arqux — collect the root itself.
    ws_gov = find_workspace_root(start=path)
    if ctx is None:
        ctx = PermissionContext.from_env()
    data = collect_project(gov.parent, ctx, ws_root=ws_gov.parent if ws_gov else None)["indicators"]
    return CortexOUT.work("project indicators", **data)


def cycle(
    path: str | None = None,
    cycle: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Cycle-level indicators — the same numbers the portal's cycle view draws.

    Resolves the project like ``indicators.project``; ``cycle`` targets the
    cycle. With no ``cycle`` the single open cycle is chosen — zero or several
    open cycles mean the caller MUST pass the id (honest ambiguity). A cycle
    absent from the project returns CYCLE_NOT_FOUND.
    """
    gov = find_project_root(start=path)
    if gov is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")
    ws_gov = find_workspace_root(start=path)
    if ctx is None:
        ctx = PermissionContext.from_env()
    data = collect_cycle(
        gov.parent, cycle, ctx,
        ws_root=ws_gov.parent if ws_gov else None,
    )
    if data is None:
        return CortexOUT.error(
            "cycle not found or ambiguous — pass the cycle id",
            code="CYCLE_NOT_FOUND",
        )
    return CortexOUT.work("cycle indicators", **data)


def blueprint(
    path: str | None = None,
    blueprint: str | None = None,
    cycle: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Blueprint-level indicators — the same numbers the portal's blueprint
    view draws.

    ``blueprint`` is required (the id exists across cycles, so ``cycle``
    disambiguates); absent or ambiguous ids return NOT_FOUND — we never
    guess which contract the caller meant.
    """
    if not blueprint:
        return CortexOUT.error(
            "blueprint id required — e.g. blueprint=BLP-003",
            code="INVALID_ARGS",
        )
    gov = find_project_root(start=path)
    if gov is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")
    ws_gov = find_workspace_root(start=path)
    if ctx is None:
        ctx = PermissionContext.from_env()
    data = collect_blueprint(
        gov.parent, blueprint, ctx,
        ws_root=ws_gov.parent if ws_gov else None,
        cycle=cycle,
    )
    if data is None:
        return CortexOUT.error(
            "blueprint not found or ambiguous — pass cycle to disambiguate",
            code="NOT_FOUND",
        )
    return CortexOUT.work("blueprint indicators", **data)


def task(
    path: str | None = None,
    task: str | None = None,
    cycle: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Task-level indicators — the same numbers the portal's task view draws.

    ``task`` is required (the governed ``T-NNN`` id — a contract ``T-N.N``
    item belongs to ``indicators.blueprint``, not here); ``cycle``
    disambiguates across cycles. Absent/ambiguous -> NOT_FOUND.
    """
    if not task:
        return CortexOUT.error(
            "task id required — e.g. task=T-003",
            code="INVALID_ARGS",
        )
    gov = find_project_root(start=path)
    if gov is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")
    ws_gov = find_workspace_root(start=path)
    if ctx is None:
        ctx = PermissionContext.from_env()
    data = collect_task(
        gov.parent, task, ctx,
        ws_root=ws_gov.parent if ws_gov else None,
        cycle=cycle,
    )
    if data is None:
        return CortexOUT.error(
            "task not found or ambiguous — pass cycle to disambiguate",
            code="NOT_FOUND",
        )
    return CortexOUT.work("task indicators", **data)


def coordination(path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
    """Read-only coordination indicators: assignments/runs/rooms/adapters/attention."""
    import calendar
    import time

    from ..coordination_adapter import list_adapters
    from ..coordination_store import list_assignments, list_rooms, list_runs
    from ..session_identity import list_sessions

    gov = find_project_root(start=path)
    if gov is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")
    root = gov

    def _expired(run: dict[str, Any]) -> bool:
        if run.get("status") != "active":
            return False
        try:
            until = calendar.timegm(time.strptime(str(run.get("lease_until") or ""), "%Y-%m-%dT%H:%M:%SZ"))
        except (TypeError, ValueError):
            return True
        return time.time() > until

    assignments = list_assignments(root)
    runs = list_runs(root)
    rooms = list_rooms(root)
    sessions = list_sessions(root)
    adapters = list_adapters()
    a_counts: dict[str, int] = {}
    r_counts: dict[str, int] = {}
    for a in assignments:
        s = str(a.get("status") or "unknown")
        a_counts[s] = a_counts.get(s, 0) + 1
    for r in runs:
        s = str(r.get("status") or "unknown")
        r_counts[s] = r_counts.get(s, 0) + 1
    attention: list[dict[str, Any]] = []
    for a in assignments:
        if a.get("status") in ("requested", "open", "active", "blocked"):
            attention.append({"kind": "assignment", "id": a.get("assignment_id"), "reason": "non_terminal", "status": a.get("status")})
    expired_runs: list[str] = []
    for r in runs:
        if r.get("status") in ("stale", "lost") or _expired(r):
            if _expired(r):
                expired_runs.append(str(r.get("run_id")))
            attention.append({"kind": "run", "id": r.get("run_id"), "reason": "stale_or_lease_expired", "effective_status": "stale" if _expired(r) else r.get("status")})
    for room in rooms:
        if room.get("state") == "open" and room.get("conversation_mode") == "mediated" and not str(room.get("mediator") or "").strip():
            attention.append({"kind": "room", "id": room.get("room_id"), "reason": "mediated_without_mediator"})
    restricted = [a.get("adapter") for a in adapters if a.get("restricted")]
    for name in restricted:
        attention.append({"kind": "adapter", "id": name, "reason": "restricted"})
    open_rooms = sum(1 for r in rooms if r.get("state") == "open")
    closed_rooms = sum(1 for r in rooms if r.get("state") == "closed")
    by_mode = {}
    for r in rooms:
        m = str(r.get("conversation_mode") or "collaborative")
        by_mode[m] = by_mode.get(m, 0) + 1
    room_hosts: list[dict[str, Any]] = []
    try:
        from ..room_host import list_hosts

        room_hosts = list_hosts(root)
    except Exception:  # noqa: BLE001 — host module unavailable/corrupt: degrade, never break indicators
        room_hosts = []
    data = {
        "assignments": {"total": len(assignments), "counts": a_counts},
        "runs": {"total": len(runs), "counts": r_counts, "lease_expired": expired_runs},
        "rooms": {"total": len(rooms), "open": open_rooms, "closed": closed_rooms, "by_mode": by_mode},
        "adapters": {"total": len(adapters), "adapters": adapters, "restricted": restricted},
        "sessions": {"total": len(sessions), "shared": sum(1 for s in sessions if s.get("kind") == "shared")},
        "room_hosts": {"total": len(room_hosts), "hosts": room_hosts},
        "attention": attention,
    }
    return CortexOUT.work("coordination indicators", **data)


handler_schemas = [
    {
        "name": "indicators.workspace",
        "fn": workspace,
        "description": "Workspace-level indicators (health, projects, cycles, blueprints, tasks, attention, drift) — the same computation the portal renders.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path inside the workspace. Defaults to cwd."},
            },
        },
    },
    {
        "name": "indicators.project",
        "fn": project,
        "description": "Project-level indicators (cycles, blueprints, tasks, attention, knowledge, subprojects, health, drift) — the same computation the portal's project view renders.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path inside the project. Defaults to cwd."},
            },
        },
    },
    {
        "name": "indicators.cycle",
        "fn": cycle,
        "description": "Cycle-level indicators (status, blueprints, tasks, closing gate, attention) — a slice of collect_project, the same computation the portal's cycle view renders.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path inside the project. Defaults to cwd."},
                "cycle": {"type": "string", "description": "Cycle id (e.g. CYCLE-18). Defaults to the single open cycle when unambiguous."},
            },
        },
    },
    {
        "name": "indicators.blueprint",
        "fn": blueprint,
        "description": "Blueprint-level indicators (contract gates, §14 execution, identity, evidence) — the same computation the portal's blueprint view renders.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path inside the project. Defaults to cwd."},
                "blueprint": {"type": "string", "description": "Blueprint id (e.g. BLP-003). Required."},
                "cycle": {"type": "string", "description": "Cycle id to disambiguate when the blueprint exists in several cycles."},
            },
            "required": ["blueprint"],
        },
    },
    {
        "name": "indicators.coordination",
        "fn": coordination,
        "description": "Read-only coordination indicators: assignments, RUN/leases, ROOMs, adapters/restricted, shared sessions and deterministic attention.",
        "input_schema": {"type": "object", "properties": {"path": {"type": "string", "description": "Path inside the project. Defaults to cwd."}}},
    },
    {
        "name": "indicators.task",
        "fn": task,
        "description": "Task-level indicators (work order: objective, steps, acceptance criteria, identity, evidence) — the same computation the portal's task view renders. Governed T-NNN only.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path inside the project. Defaults to cwd."},
                "task": {"type": "string", "description": "Governed task id (e.g. T-003). Required."},
                "cycle": {"type": "string", "description": "Cycle id to disambiguate when the task exists in several cycles."},
            },
            "required": ["task"],
        },
    },
]
