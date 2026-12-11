"""Governance integrity handlers (issue 2026-12-09 C2)."""

from __future__ import annotations

from pathlib import Path

from ..constants import ARQUX_DIR, BRAIN_CORTEX, META_BRAIN_CORTEX
from ..cortex_out import CortexOUT
from ..integrity import check_integrity
from ..permissions import PermissionContext
from ..state import find_project_root


def _resolve_governance_root(path: str | None) -> Path | None:
    """Resolve a project root or a workspace .arqux (meta-brain, no brain).

    ``find_project_root`` requires ``brain.cortex`` and therefore rejects the
    workspace level. The integrity registry is meaningful there too
    (identities, skills, meta-brain, context, templates), so resolve it
    explicitly before falling back to the project detector.
    """
    import os

    raw = Path(path or os.getcwd()).expanduser().resolve()
    if raw.name == ARQUX_DIR and (raw / META_BRAIN_CORTEX).is_file():
        return raw
    if (
        (raw / ARQUX_DIR / META_BRAIN_CORTEX).is_file()
        and not (raw / ARQUX_DIR / BRAIN_CORTEX).is_file()
    ):
        return raw
    return find_project_root(start=str(raw))


def integrity_check_handler(
    path: str | None = None,
    baseline: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Compare governance files with the integrity registry.

    ``baseline=true`` (re)builds the registry from the current files; after
    that every governed write refreshes its entry automatically. A normal
    check reports files changed, missing or created outside the handlers.
    """
    root = _resolve_governance_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")
    result = check_integrity(root, baseline=baseline)
    if result.get("error"):
        return CortexOUT.error(str(result["error"]), code=result.get("code", "INTEGRITY_ERROR"))
    return CortexOUT.work(
        f"governance.integrity.check ok mode={result['mode']} "
        f"checked={result.get('checked', result.get('tracked', 0))}",
        **result,
    )


handler_schemas = [
    {
        "name": "governance.integrity.check",
        "fn": integrity_check_handler,
        "description": (
            "Compare governance files (.arqux cycles, blueprints, manifests, "
            "identities, skills, issues, brain) with the integrity registry and "
            "report files changed, missing or created outside the handlers. "
            "baseline=true (re)builds the registry; after that every governed "
            "write refreshes its entry automatically. Channel-agnostic: it "
            "detects native edits by any agent or tool."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root or .arqux directory."},
                "baseline": {
                    "type": "boolean",
                    "default": False,
                    "description": "Build/refresh the registry from current files (mutating).",
                },
            },
        },
    },
]
