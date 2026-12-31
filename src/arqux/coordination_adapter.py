"""Harness-agnostic coordination adapter contract and HandoffAdapter (BLP-019)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import coordination_store
from .permissions import PermissionContext
from .pulse import record_pulse
from .session_identity import get_session
from .session_shared import parse_participants
from .state import find_project_root


@dataclass(frozen=True)
class AdapterCapabilities:
    adapter: str
    channel_read_members: bool
    channel_read_audit: bool
    channel_retention: str = "harness"

    @property
    def restricted(self) -> bool:
        return not (self.channel_read_members and self.channel_read_audit)

    def as_dict(self) -> dict[str, Any]:
        return {
            "adapter": self.adapter,
            "channel_read_members": self.channel_read_members,
            "channel_read_audit": self.channel_read_audit,
            "channel_retention": self.channel_retention,
            "restricted": self.restricted,
        }


def _now_header(agent_id: str, project: str, scope: str) -> str:
    return f"⬡ {agent_id} | {project} | {scope}"


def parse_header(header: str) -> dict[str, str] | None:
    raw = str(header or "").strip()
    if not raw.startswith("⬡"):
        return None
    parts = [p.strip() for p in raw[1:].split("|")]
    if len(parts) != 3 or not all(parts):
        return None
    return {"agent_id": parts[0], "project": parts[1], "scope": parts[2]}


def _is_gov(ctx: PermissionContext) -> bool:
    return ctx.role == "governor"


def _ok(msg: str, **fields: Any) -> dict[str, Any]:
    return {"ok": True, "message": msg, **fields}


def _err(code: str, msg: str, **fields: Any) -> dict[str, Any]:
    return {"ok": False, "code": code, "message": msg, **fields}


class HandoffAdapter:
    """Reference adapter over the existing handoff/session/evidence channel."""

    name = "handoff"

    def __init__(
        self,
        *,
        channel_read_members: bool = True,
        channel_read_audit: bool = False,
        channel_retention: str = "harness",
        capabilities: AdapterCapabilities | None = None,
    ) -> None:
        self.capabilities = capabilities or AdapterCapabilities(
            adapter=self.name,
            channel_read_members=channel_read_members,
            channel_read_audit=channel_read_audit,
            channel_retention=channel_retention,
        )

    def _root(self, path: str | None) -> Path | None:
        return find_project_root(start=path)

    def _ctx(self, root: Path, ctx: PermissionContext | None) -> PermissionContext:
        return ctx or PermissionContext.from_env(project_root=root)

    def _anchor(self, root: Path, session_ref: str, actor: str, payload: str) -> str:
        try:
            return record_pulse(
                root, task_id="-", kind="adapter", agent=actor,
                payload=payload, ses_ref=session_ref or None,
            )
        except Exception:
            return ""

    def _room_for_run(self, root: Path, run: dict[str, Any], room_id: str = "") -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        rid = room_id or str(run.get("room_id") or "")
        if not rid:
            return None, _err("ROOM_NOT_FOUND", "RUN is not associated with a ROOM")
        room = coordination_store.get_room(root, rid)
        if room is None:
            return None, _err("ROOM_NOT_FOUND", f"room {rid!r} not found")
        if room.get("state") != "open":
            return None, _err("ROOM_INVALID_TRANSITION", f"room {rid!r} is {room.get('state')}")
        if room.get("session_id") != run.get("session_id"):
            return None, _err("ROOM_NOT_FOUND", "ROOM and RUN must share session")
        return room, None

    def _member_ids(self, root: Path, room: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
        session = get_session(root, str(room.get("session_id") or ""))
        if session is None:
            return [], _err("SESSION_NOT_FOUND", "ROOM session not found")
        members = [p for p in parse_participants(session) if p.get("status") == "active"]
        return members, None

    def convoke(
        self,
        run_id: str,
        session_ref: str,
        room_id: str,
        brief: str = "",
        path: str | None = None,
        ctx: PermissionContext | None = None,
    ) -> dict[str, Any]:
        root = self._root(path)
        if root is None:
            return _err("NOT_FOUND", "no project initialized")
        ctx = self._ctx(root, ctx)
        if ctx.role == "auditor":
            return _err("ROLE_READ_ONLY", "auditor is read-only")
        run = coordination_store.get_run(root, run_id)
        if run is None:
            return _err("RUN_NOT_FOUND", f"run {run_id!r} not found")
        if not (_is_gov(ctx) or ctx.effective_agent.casefold() == str(run.get("identity_id") or "").casefold()):
            return _err("NOT_AUTHORIZED", "not allowed to convoke RUN")
        if run.get("status") != "active":
            return _err("RUN_INVALID_TRANSITION", f"RUN status {run.get('status')} is not active")
        if str(run.get("session_id") or "") != session_ref:
            return _err("SESSION_NOT_SHARED", "RUN and session mismatch")
        room, err = self._room_for_run(root, run, room_id)
        if err:
            return err
        if room is None:
            return _err("ROOM_NOT_FOUND", "ROOM not found")
        members, err = self._member_ids(root, room)
        if err:
            return err
        if not any(str(m.get("agent") or "").casefold() == str(run.get("identity_id") or "").casefold() for m in members):
            return _err("PARTICIPANT_NOT_FOUND", "RUN identity is not an active ROOM member")
        session = get_session(root, session_ref) or {}
        project = str(session.get("project") or "")
        scope = str(run.get("scope") or session.get("scope") or "")
        header = _now_header(str(run.get("identity_id") or ""), project, scope)
        anchor = self._anchor(root, session_ref, ctx.effective_agent, f"adapter.convoke run={run_id} room={room.get('room_id')} brief={brief[:120]}")
        return _ok(
            "convene ok", run_id=run_id, session_ref=session_ref, room_id=room.get("room_id"),
            identity=run.get("identity_id"), header=header, brief=brief, anchor=anchor,
            capabilities=self.capabilities.as_dict(),
        )

    def activate(self, run_id: str, lease_seconds: int = 900, path: str | None = None, ctx: PermissionContext | None = None) -> dict[str, Any]:
        from .handlers.coordination import run_activate

        root = self._root(path)
        if root is None:
            return _err("NOT_FOUND", "no project initialized")
        out = run_activate(run_id, lease_seconds=lease_seconds, path=path, ctx=ctx)
        return _from_out(out, "activate")

    def heartbeat(self, run_id: str, lease_seconds: int = 900, path: str | None = None, ctx: PermissionContext | None = None) -> dict[str, Any]:
        from .handlers.coordination import run_heartbeat

        root = self._root(path)
        if root is None:
            return _err("NOT_FOUND", "no project initialized")
        out = run_heartbeat(run_id, lease_seconds=lease_seconds, path=path, ctx=ctx)
        return _from_out(out, "heartbeat")

    def deliver(
        self,
        run_id: str,
        message: str,
        path: str | None = None,
        ctx: PermissionContext | None = None,
    ) -> dict[str, Any]:
        root = self._root(path)
        if root is None:
            return _err("NOT_FOUND", "no project initialized")
        ctx = self._ctx(root, ctx)
        if ctx.role == "auditor":
            return _err("ROLE_READ_ONLY", "auditor is read-only")
        if not str(message or "").strip():
            return _err("INVALID_ARGS", "message is required")
        run = coordination_store.get_run(root, run_id)
        if run is None:
            return _err("RUN_NOT_FOUND", f"run {run_id!r} not found")
        room, err = self._room_for_run(root, run)
        if err:
            return err
        if room is None:
            return _err("ROOM_NOT_FOUND", "ROOM not found")
        session = get_session(root, str(room.get("session_id") or ""))
        if session is None:
            return _err("SESSION_NOT_FOUND", "ROOM session not found")
        members, err = self._member_ids(root, room)
        if err:
            return err
        sender_active = any(str(m.get("agent") or "").casefold() == ctx.effective_agent.casefold() for m in members)
        if not (_is_gov(ctx) or sender_active):
            return _err("NOT_AUTHORIZED", "only active members or governor may deliver")
        if room.get("conversation_mode") == "mediated":
            mediator = str(room.get("mediator") or "").strip()
            if _is_gov(ctx) or mediator and mediator.casefold() == ctx.effective_agent.casefold():
                pass
            else:
                return _err("NOT_AUTHORIZED", "mediated ROOM only allows Architect/mediator to deliver turns")
        anchor = self._anchor(root, str(room.get("session_id")), ctx.effective_agent, f"adapter.deliver run={run_id} room={room.get('room_id')} msg={message[:120]}")
        return _ok(
            "deliver ok", run_id=run_id, room_id=room.get("room_id"), to=run.get("identity_id"),
            message=message, anchor=anchor, mode=room.get("conversation_mode"),
            restricted=self.capabilities.restricted,
        )

    def publish(
        self,
        run_id: str,
        text: str,
        header: str = "",
        path: str | None = None,
        ctx: PermissionContext | None = None,
    ) -> dict[str, Any]:
        root = self._root(path)
        if root is None:
            return _err("NOT_FOUND", "no project initialized")
        ctx = self._ctx(root, ctx)
        if ctx.role == "auditor":
            return _err("ROLE_READ_ONLY", "auditor is read-only")
        run = coordination_store.get_run(root, run_id)
        if run is None:
            return _err("RUN_NOT_FOUND", f"run {run_id!r} not found")
        if run.get("status") not in ("active", "paused"):
            return _err("RUN_INVALID_TRANSITION", f"cannot publish from {run.get('status')}")
        identity = str(run.get("identity_id") or "")
        session = get_session(root, str(run.get("session_id") or ""))
        if session is None:
            return _err("SESSION_NOT_FOUND", "RUN session not found")
        # Architect principal may publish without header; agents must bind header to RUN.
        is_architect = ctx.effective_agent.casefold() == "arquitecto"
        if not header.strip():
            if not is_architect:
                return _err("ADAPTER_HEADER_REQUIRED", "agent publish requires contextual header")
        else:
            parsed = parse_header(header)
            if parsed is None:
                return _err("ADAPTER_HEADER_MISMATCH", "header must be ⬡ agent | project | scope")
            if parsed["agent_id"].casefold() != identity.casefold():
                return _err("ADAPTER_HEADER_MISMATCH", "header agent does not match RUN identity")
            project = str(session.get("project") or "")
            scope = str(run.get("scope") or session.get("scope") or "")
            if parsed["project"] != project or parsed["scope"] != scope:
                return _err("ADAPTER_HEADER_MISMATCH", "header project/scope does not match RUN/session")
        if not (_is_gov(ctx) or ctx.effective_agent.casefold() == identity.casefold() or is_architect):
            return _err("NOT_AUTHORIZED", "not allowed to publish for this RUN")
        if not self.capabilities.channel_read_audit and self.capabilities.restricted and not self.capabilities.channel_read_members:
            return _err("ADAPTER_CAPABILITY_RESTRICTED", "adapter lacks channel read capabilities")
        anchor = self._anchor(root, str(run.get("session_id")), ctx.effective_agent, f"adapter.publish run={run_id} header={header or 'Arquitecto'} text={str(text)[:120]}")
        return _ok(
            "publish ok", run_id=run_id, identity=identity, header=header or None,
            anchor=anchor, restricted=self.capabilities.restricted,
        )

    def report(
        self,
        run_id: str,
        result: str,
        evidence_anchors: list[str] | str | None = None,
        handoff: str | None = None,
        path: str | None = None,
        ctx: PermissionContext | None = None,
    ) -> dict[str, Any]:
        root = self._root(path)
        if root is None:
            return _err("NOT_FOUND", "no project initialized")
        ctx = self._ctx(root, ctx)
        if ctx.role == "auditor":
            return _err("ROLE_READ_ONLY", "auditor is read-only")
        run = coordination_store.get_run(root, run_id)
        if run is None:
            return _err("RUN_NOT_FOUND", f"run {run_id!r} not found")
        if not (_is_gov(ctx) or ctx.effective_agent.casefold() == str(run.get("identity_id") or "").casefold()):
            return _err("NOT_AUTHORIZED", "not allowed to report for this RUN")
        anchors = evidence_anchors if isinstance(evidence_anchors, list) else [a.strip() for a in str(evidence_anchors or "").split(",") if a.strip()]
        anchor = self._anchor(root, str(run.get("session_id")), ctx.effective_agent, f"adapter.report run={run_id} result={str(result)[:120]}")
        return _ok("report ok", run_id=run_id, result=result, evidence_anchors=anchors, anchor=anchor, handoff=handoff, restricted=self.capabilities.restricted)

    def close(self, run_id: str, outcome: str = "closed", path: str | None = None, ctx: PermissionContext | None = None) -> dict[str, Any]:
        from .handlers.coordination import run_close, run_release

        root = self._root(path)
        if root is None:
            return _err("NOT_FOUND", "no project initialized")
        if outcome not in ("closed", "released"):
            return _err("INVALID_ARGS", "outcome must be closed or released")
        out = run_release(run_id, path=path, ctx=ctx) if outcome == "released" else run_close(run_id, path=path, ctx=ctx)
        return _from_out(out, "close")


def _from_out(out: Any, op: str) -> dict[str, Any]:
    if getattr(out, "profile", "") == "OUT-WORK":
        return _ok(f"{op} ok", **dict(getattr(out, "fields", {}) or {}))
    fields = dict(getattr(out, "fields", {}) or {})
    code = fields.get("code") or "ERROR"
    return _err(str(code), str(getattr(out, "message", code)), **{k: v for k, v in fields.items() if k != "code"})


def list_adapters() -> list[dict[str, Any]]:
    return [HandoffAdapter().capabilities.as_dict()]


def get_adapter(name: str = "handoff") -> HandoffAdapter | None:
    return HandoffAdapter() if str(name or "").casefold() == "handoff" else None
