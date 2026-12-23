"""Shared-session helpers and bounded SES metadata (BLP-017)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .brain_paths import brain_lock, brain_path, timelog_name
from .permissions import PermissionContext
from .session_identity import _session_section, get_session
from .state import crud_update

MAX_ACTIVE_PARTICIPANTS = 32
MAX_SES_BYTES = 4096
PARTICIPANT_ROLES = ("orchestrator", "member", "auditor", "observer")
PARTICIPANT_STATUSES = ("active", "left")
CANONICAL_TIMELOG_RE = re.compile(r"^SES\d{3,}_\d{8}_\d{6}\.cortex$")
AGENT_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


def ctx_for(root: Path | str, ctx: PermissionContext | None) -> PermissionContext:
    return ctx or PermissionContext.from_env(project_root=root)


def parse_participants(session: dict[str, Any]) -> list[dict[str, Any]]:
    raw = session.get("participants")
    if isinstance(raw, list):
        return [dict(p) for p in raw if isinstance(p, dict)]
    if isinstance(raw, str) and raw.strip():
        try:
            value = json.loads(raw)
        except (TypeError, ValueError):
            return []
        if isinstance(value, list):
            return [dict(p) for p in value if isinstance(p, dict)]
    return []


def serialize_participants(participants: list[dict[str, Any]]) -> str:
    compact: list[dict[str, Any]] = []
    for p in participants:
        item = {
            "agent": str(p.get("agent") or ""),
            "role": str(p.get("role") or "member"),
            "status": str(p.get("status") or "active"),
            "joined_at": str(p.get("joined_at") or ""),
        }
        if p.get("left_at"):
            item["left_at"] = str(p["left_at"])
        if p.get("context_ref"):
            item["context_ref"] = str(p["context_ref"])
        compact.append(item)
    return json.dumps(compact, ensure_ascii=False, separators=(",", ":"))


def find_participant(participants: list[dict[str, Any]], agent: str) -> dict[str, Any] | None:
    target = (agent or "").casefold()
    for p in participants:
        if str(p.get("agent") or "").casefold() == target:
            return p
    return None


def session_kind(session: dict[str, Any]) -> str:
    return str(session.get("kind") or "solo")


def participant_status(session: dict[str, Any], agent: str) -> dict[str, Any] | None:
    target = (agent or "").casefold()
    for p in parse_participants(session):
        if str(p.get("agent") or "").casefold() == target:
            return p
    return None


def is_active_participant(session: dict[str, Any], agent: str) -> bool:
    p = participant_status(session, agent)
    return bool(p and p.get("status") == "active")


def active_count(participants: list[dict[str, Any]]) -> int:
    return sum(1 for p in participants if p.get("status") == "active")


def derive_roles(participants: list[dict[str, Any]]) -> str:
    return ",".join(sorted({str(p.get("role") or "member") for p in participants}))


def ses_size_bytes(session: dict[str, Any]) -> int:
    stored = {k: v for k, v in session.items() if k != "session_id"}
    return len(json.dumps(stored, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8"))


def timelog_reference(session: dict[str, Any]) -> tuple[str, str | None]:
    """Return ``(canonical_name, error_code)`` for a SES entry."""
    session_id = str(session.get("session_id") or "")
    name = str(session.get("timelog") or "")
    if name:
        if not CANONICAL_TIMELOG_RE.match(name) or (session_id and not name.startswith(f"{session_id}_")):
            return "", "SESSION_TIMELOG_REF_INVALID"
        return name, None
    # Legacy entry without the field: derive in read-only mode when possible.
    opened = str(session.get("date") or "")
    if session_id and opened:
        try:
            derived = timelog_name(session_id, opened)
        except Exception:
            derived = ""
        if CANONICAL_TIMELOG_RE.match(derived):
            return derived, None
    return "", "SESSION_TIMELOG_REF_INVALID"


def agent_exists(root: Path | str, agent: str) -> bool:
    if not agent or not AGENT_RE.match(agent):
        return False
    name = agent.casefold()
    base = Path(root)
    candidates: list[Path] = []
    if base.name == ".arqux":
        candidates.append(base / "identities" / f"{name}.cortex")
    else:
        candidates.append(base / ".arqux" / "identities" / f"{name}.cortex")
    for parent in [base, *base.parents]:
        candidates.append(parent / ".arqux" / "identities" / f"{name}.cortex")
    candidates.append(Path(__file__).resolve().parent / "identities" / f"{name}.cortex")
    return any(p.is_file() for p in candidates)


def can_manage_participants(ctx: PermissionContext) -> bool:
    return ctx.role == "governor" or str(ctx.agent_id or "").casefold() in ("alfred", "arquitecto")


def update_session_fields(
    root: Path | str,
    session_ref: str,
    changes: dict[str, Any],
) -> dict[str, Any]:
    with brain_lock(root):
        session = get_session(root, session_ref)
        if session is None:
            raise ValueError("SESSION_NOT_FOUND")
        candidate = {**session, **changes}
        if ses_size_bytes(candidate) > MAX_SES_BYTES:
            raise ValueError("SESSION_METADATA_TOO_LARGE")
        bp = brain_path(root)
        sec = _session_section(bp)
        result = crud_update(bp, f"{sec}/SES:{session_ref}", set_=changes, force=True)
        if isinstance(result, dict) and result.get("error"):
            raise RuntimeError(str(result["error"]))
        updated = get_session(root, session_ref)
        if updated is None:
            raise RuntimeError("SESSION_NOT_FOUND")
        return updated
