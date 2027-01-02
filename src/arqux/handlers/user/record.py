"""user.record handler entry point (BLP-023).

Mirrors the ``destination=identity`` branch of ``identity.record``:
permission check, optional transport HMAC, then the non-writing preview.
The human review itself runs in ``server.py`` via ``profile.review``.
"""

from __future__ import annotations

import os

from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from .profile import preview


def record_handler(
    user: str | None = None,
    lesson: str = "",
    name: str | None = None,
    action: str = "add",
    revision: str | None = None,
    when: str | None = None,
    exception: str | None = None,
    cause: str | None = None,
    sources: dict | None = None,
    outcome: str | None = None,
    changes: list | None = None,
    retain_days: int | None = None,
    pending: str | None = None,
    review: bool = False,
    path: str | None = None,
    agent_id: str | None = None,
    kind: str | None = None,
    prevention: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Return a non-writing user-guidance preview (review runs in server)."""
    agent_ctx = ctx or PermissionContext.from_env()
    agent_ctx.check("user.record")
    if os.environ.get("ARQUX_STRICT_SECURITY") == "1":
        agent_ctx.require_verified("user.record")
    return preview(
        agent_ctx,
        {
            "user": user,
            "lesson": lesson,
            "name": name,
            "action": action,
            "revision": revision,
            "when": when,
            "exception": exception,
            "cause": cause,
            "sources": sources,
            "outcome": outcome,
            "changes": changes,
            "retain_days": retain_days,
            "pending": pending,
            "path": path,
            "agent_id": agent_id,
            "kind": kind,
            "prevention": prevention,
        },
    )
