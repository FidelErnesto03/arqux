"""user.get handler (BLP-023).

Returns the user profile artifact ``.arqux/users/<os_user>.cortex``:
contract view (descriptor + bounded guidance summary) or reflection
view (situation recall + pending hypotheses), parallel to identity.get.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from ...state import find_workspace_root
from ..identity.behavior import summary
from .profile import Invalid, _check, _validate_user, resolve


def get_handler(
    user: str | None = None,
    *,
    path: str | None = None,
    view: str = "contract",
    situation: str = "",
    interpretation: str = "",
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Return user profile data.

    Resolution order for the artifact: ``<workspace>/.arqux/users/
    <subject>.cortex`` only — user profiles are workspace-level, never
    project-level and never packaged.
    """
    try:
        subject = resolve(user)
    except Invalid as exc:
        return CortexOUT.error(str(exc), code=exc.code)

    start = Path(path or os.getcwd()).resolve()
    ws = find_workspace_root(start=start)
    _check(ws and not ws.is_symlink(), "WORKSPACE_REQUIRED", "No local workspace")
    target = ws / "users" / f"{subject}.cortex"

    if view == "reflection":
        try:
            _check(
                target.is_file()
                and not target.is_symlink()
                and not target.parent.is_symlink()
                and target.resolve().parent == ws.resolve() / "users",
                "USER_NOT_LOCAL",
                "Expected local user profile",
            )
            content = target.read_text(encoding="utf8")
            from ..identity.behavior import seal_cortex_text
            from ..identity.reflection import reflect

            _check(
                content == seal_cortex_text(content),
                "INVALID_INTEGRITY",
                "Check integrity before reflection",
            )
            _check(
                not _validate_user(content, path=str(ws)),
                "INVALID_USER_PROFILE",
                "Check integrity before reflection",
            )
            return CortexOUT.work(
                "Reflect before changing user guidance",
                user=subject,
                **reflect(
                    target,
                    subject,
                    content,
                    situation,
                    interpretation,
                    prefix="user",
                    owner_key="subject",
                    path=str(ws),
                ),
            )
        except Invalid as exc:
            return CortexOUT.error(str(exc), code=exc.code)
        except (OSError, ValueError, KeyError, TypeError):
            return CortexOUT.error(
                "Review local evidence and integrity", code="REFLECTION_UNAVAILABLE"
            )
    if view != "contract" or situation or interpretation:
        return CortexOUT.error("Use view=reflection for situational recall", code="INVALID_ARGS")

    if not target.is_file():
        return CortexOUT.error(
            f"user profile not found for user={subject!r}",
            code="NOT_FOUND",
            user=subject,
            searched=[str(target)],
        )
    try:
        content = target.read_text(encoding="utf-8")
    except OSError as exc:
        return CortexOUT.error(str(exc), code="READ_ERROR")

    guidance = summary(content, limit=3, path=str(ws))
    if guidance.get("behavior_error"):
        return CortexOUT.error(
            "Unable to validate user guidance", code=guidance["behavior_error"]
        )
    descriptor: dict[str, str] = {}
    usr = re.search(r"USR:[A-Za-z0-9_.-]+\{([^}]*)\}", content)
    if usr:
        descriptor = dict(re.findall(r"(\w+):\"([^\"]*)\"", usr.group(1)))
    return CortexOUT.work(
        f"user.get ok user={subject}",
        user=subject,
        path=str(target),
        source="workspace",
        content=content,
        size_bytes=len(content),
        descriptor=descriptor,
        **guidance,
    )
