"""`indicators` module — centralized, MCP-served indicator readings.

Family superior: ``indicators``. Inside it we expose the levels ArqUX has
(workspace first, then project/cycle/blueprint/task/session as they are built).

Handlers:
    indicators.workspace — workspace-level indicators (health, projects,
        cycles, blueprints, tasks, attention, drift). The SAME computation the
        read-only portal renders, so an agent and the portal see identical
        numbers.

The Architect directive (CYCLE-18): every number the portal draws must come
from the MCP. This handler is that single source; ``serve_ui`` reuses the same
``collect_workspace`` computation so the portal cannot diverge.
"""

from __future__ import annotations

from ..cortex_out import CortexOUT
from ..indicators import collect_workspace
from ..permissions import PermissionContext
from ..state import find_workspace_root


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
]
