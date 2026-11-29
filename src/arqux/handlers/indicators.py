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

The Architect directive (CYCLE-18): every number the portal draws must come
from the MCP. This handler is that single source; ``serve_ui`` reuses the same
``collect_workspace`` / ``collect_project`` computation so the portal cannot
diverge.
"""

from __future__ import annotations

from ..cortex_out import CortexOUT
from ..indicators import collect_cycle, collect_project, collect_workspace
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
]
