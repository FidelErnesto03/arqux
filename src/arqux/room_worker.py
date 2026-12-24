"""Harness-agnostic ROOM worker (BLP-021)."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import time
from pathlib import Path
from typing import Any

from . import coordination_store
from .handlers.coordination import (
    room_message_list,
    room_message_send,
    room_read,
    run_activate,
    run_heartbeat,
)
from .permissions import (
    PermissionContext,
    apply_active_identity_role,
    resolve_effective_identity,
)
from .state import find_project_root


class WorkerError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


def _fields(out: Any) -> dict[str, Any]:
    return dict(getattr(out, "fields", {}) or {})


def _require_work(out: Any, operation: str) -> dict[str, Any]:
    if getattr(out, "profile", "") == "OUT-WORK":
        return _fields(out)
    fields = _fields(out)
    code = str(fields.get("code") or "ERROR")
    message = str(getattr(out, "message", "") or fields.get("message") or operation)
    raise WorkerError(code, message)


def _worker_context(root: Path, identity: str, ctx: PermissionContext | None) -> PermissionContext:
    if ctx is None:
        ctx = PermissionContext.from_env(project_root=root)
        ctx = resolve_effective_identity(ctx, handler="room.message_list", path=str(root))
        apply_active_identity_role(ctx, handler="room.message_list", path=str(root))
    if not str(ctx.agent_id or "").strip() or str(ctx.agent_id).casefold() != identity.casefold():
        raise WorkerError("ACTOR_MISMATCH", "--identity does not match the authenticated actor")
    if ctx.unverified and not ctx.is_verified_identity:
        raise WorkerError("ACTOR_UNVERIFIED", "worker requires a verified agent identity context")
    return ctx


def _cursor_path(root: Path, identity: str, room: str, cursor_file: str | None) -> Path:
    if cursor_file:
        return Path(cursor_file)
    safe_identity = identity.replace("/", "_").replace("\\", "_")
    safe_room = room.replace("/", "_").replace("\\", "_")
    return root / "room-workers" / f"{safe_identity}.{safe_room}.cursor"


def _read_cursor(path: Path) -> int:
    try:
        return max(0, int(path.read_text(encoding="utf-8").strip() or "0"))
    except (OSError, ValueError):
        return 0


def _write_cursor(path: Path, value: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(str(int(value)), encoding="utf-8")
    os.replace(tmp, path)


def _ensure_run(root: Path, identity: str, session: str, room: str, run_id: str, ctx: PermissionContext, lease_seconds: int) -> dict[str, Any]:
    runs = coordination_store.list_runs(root)
    candidates = [
        item for item in runs
        if str(item.get("identity_id") or "").casefold() == identity.casefold()
        and str(item.get("session_id") or "") == session
        and str(item.get("room_id") or "") == room
        and item.get("status") in ("requested", "active", "paused")
    ]
    if run_id:
        run = coordination_store.get_run(root, run_id)
        if run is None:
            raise WorkerError("RUN_NOT_FOUND", f"run {run_id!r} not found")
        if str(run.get("identity_id") or "").casefold() != identity.casefold():
            raise WorkerError("NOT_AUTHORIZED", "RUN identity does not match worker identity")
        if str(run.get("session_id") or "") != session or str(run.get("room_id") or "") != room:
            raise WorkerError("RUN_ROOM_MISMATCH", "RUN session/ROOM does not match worker")
        selected = run
    else:
        if not candidates:
            raise WorkerError("RUN_REQUIRED", "a preexisting requested/active RUN is required")
        active = [item for item in candidates if item.get("status") in ("active", "paused")]
        if len(active) > 1:
            raise WorkerError("RUN_IDENTITY_BUSY", "identity has multiple active/paused RUNs in this ROOM")
        if active and len([item for item in candidates if item.get("status") == "requested"]) > 0:
            raise WorkerError("RUN_IDENTITY_BUSY", "identity has an active RUN and another requested RUN")
        selected = active[0] if active else candidates[0]
    status = str(selected.get("status") or "")
    if status == "requested":
        _require_work(run_activate(str(selected["run_id"]), lease_seconds=lease_seconds, path=str(root), ctx=ctx), "run.activate")
    elif status == "active":
        _require_work(run_heartbeat(str(selected["run_id"]), lease_seconds=lease_seconds, path=str(root), ctx=ctx), "run.heartbeat")
    else:
        raise WorkerError("RUN_INVALID_TRANSITION", f"RUN status {status} cannot be used by worker")
    return _require_work(room_read(room, path=str(root), ctx=ctx), "room.read")


def _fetch_messages(root: Path, room: str, ctx: PermissionContext) -> list[dict[str, Any]]:
    cursor = 0
    collected: list[dict[str, Any]] = []
    for _ in range(20):
        data = _require_work(
            room_message_list(room, since_seq=cursor, limit=100, path=str(root), ctx=ctx),
            "room.message_list",
        )
        collected.extend(list(data.get("messages") or []))
        if not data.get("has_more"):
            break
        cursor = int(data.get("next_cursor") or cursor)
    return sorted(collected, key=lambda item: int(item.get("seq") or 0))


def _eligible_trigger(
    messages: list[dict[str, Any]],
    cursor: int,
    identity: str,
    room_mode: str,
) -> tuple[dict[str, Any] | None, int]:
    by_seq = {int(item.get("seq") or 0): item for item in messages}
    new_messages = [item for item in messages if int(item.get("seq") or 0) > cursor]
    if room_mode == "mediated":
        if not messages:
            return None, cursor
        last = messages[-1]
        last_seq = int(last.get("seq") or 0)
        mentions = [str(m).casefold() for m in list(last.get("mentions") or [])]
        if (
            last_seq > cursor
            and str(last.get("kind") or "") == "handoff"
            and str(last.get("identity_id") or "").casefold() != identity.casefold()
            and identity.casefold() in mentions
        ):
            return last, cursor
        return None, max(cursor, max((int(item.get("seq") or 0) for item in new_messages), default=cursor))
    for message in new_messages:
        sender = str(message.get("identity_id") or "")
        if sender.casefold() == identity.casefold():
            continue
        mentions = [str(m).casefold() for m in list(message.get("mentions") or [])]
        addressed = identity.casefold() in mentions
        parent = by_seq.get(int(message.get("reply_to") or 0)) if message.get("reply_to") else None
        replies_to_own = bool(parent) and str(parent.get("identity_id") or "").casefold() == identity.casefold()
        if addressed or replies_to_own:
            return message, cursor
    return None, max(cursor, max((int(item.get("seq") or 0) for item in new_messages), default=cursor))


def _harness_environ(root: Path, identity: str, room: str, session: str, run_id: str, cursor: int) -> dict[str, str]:
    env = os.environ.copy()
    env.update({
        "ARQUX_ROOM_REF": room,
        "ARQUX_IDENTITY": identity,
        "ARQUX_RUN_ID": run_id,
        "ARQUX_SESSION_REF": session,
        "ARQUX_CURSOR": str(cursor),
        "ARQUX_PROJECT_ROOT": str(root),
    })
    return env


def _invoke_harness(
    harness_cmd: str,
    payload: dict[str, Any],
    env: dict[str, str],
    timeout: float,
) -> tuple[str | None, str | None]:
    argv = shlex.split(str(harness_cmd or ""))
    if not argv:
        raise WorkerError("INVALID_ARGS", "harness_cmd is required")
    try:
        completed = subprocess.run(
            argv,
            input=json.dumps(payload, ensure_ascii=False),
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return None, "harness timeout"
    except OSError as exc:
        return None, f"harness error: {exc}"
    if completed.returncode != 0:
        detail = (completed.stderr or "").strip()[:300]
        return None, f"harness exit {completed.returncode}: {detail}"
    return str(completed.stdout or "").strip(), None


def run_worker(
    room: str,
    identity: str,
    session: str,
    harness_cmd: str,
    *,
    run_id: str = "",
    project: str | None = None,
    path: str | None = None,
    cursor_file: str | None = None,
    once: bool = False,
    cycles: int = 1,
    poll_interval: float = 1.0,
    backoff_max: float = 5.0,
    harness_timeout: float = 120.0,
    lease_seconds: int = 900,
    context_window: int = 30,
    ctx: PermissionContext | None = None,
) -> dict[str, Any]:
    if not str(room or "").strip() or not str(identity or "").strip() or not str(session or "").strip():
        raise WorkerError("INVALID_ARGS", "room, identity and session are required")
    if harness_timeout <= 0 or lease_seconds <= 0:
        raise WorkerError("INVALID_ARGS", "harness_timeout and lease_seconds must be positive")
    if lease_seconds < harness_timeout * 2:
        raise WorkerError("INVALID_ARGS", "lease_seconds must be at least 2 * harness_timeout")
    root = find_project_root(start=project or path or os.getcwd())
    if root is None:
        raise WorkerError("NOT_FOUND", "no project initialized")
    actor = _worker_context(root, identity, ctx)
    room_data = _ensure_run(root, identity, session, room, run_id, actor, lease_seconds)
    room_info = dict(room_data.get("room") or {})
    selected_run_id = str(
        run_id
        or next(
            (
                item.get("run_id")
                for item in coordination_store.list_runs(root)
                if str(item.get("identity_id") or "").casefold() == identity.casefold()
                and str(item.get("session_id") or "") == session
                and str(item.get("room_id") or "") == room
                and item.get("status") == "active"
            ),
            "",
        )
    )
    if not selected_run_id:
        raise WorkerError("RUN_REQUIRED", "no active RUN available after activation")
    cursor_path = _cursor_path(root, identity, room, cursor_file)
    cursor = _read_cursor(cursor_path)
    result: dict[str, Any] = {
        "ok": True,
        "room_id": room,
        "identity": identity,
        "session_ref": session,
        "run_id": selected_run_id,
        "cursor": cursor,
        "processed": 0,
        "published": 0,
        "skipped": 0,
        "errors": [],
    }
    iterations = 1 if once else max(1, int(cycles))
    for iteration in range(iterations):
        messages = _fetch_messages(root, room, actor)
        trigger, next_cursor = _eligible_trigger(
            messages, cursor, identity, str(room_info.get("conversation_mode") or "collaborative")
        )
        if trigger is None:
            if next_cursor != cursor:
                cursor = next_cursor
                _write_cursor(cursor_path, cursor)
                result["cursor"] = cursor
            if iteration + 1 < iterations:
                delay = min(max(0.0, poll_interval), max(0.0, backoff_max))
                if delay:
                    time.sleep(delay)
            continue
        trigger_seq = int(trigger.get("seq") or 0)
        window = messages[max(0, len(messages) - max(1, context_window)):]
        payload = {
            "identity": identity,
            "room_id": room,
            "session_ref": session,
            "run_id": selected_run_id,
            "rules": room_info.get("rules", {}),
            "cursor": cursor,
            "messages": window,
            "trigger": trigger,
        }
        _require_work(run_heartbeat(selected_run_id, lease_seconds=lease_seconds, path=str(root), ctx=actor), "run.heartbeat")
        stdout, harness_error = _invoke_harness(
            harness_cmd,
            payload,
            _harness_environ(root, identity, room, session, selected_run_id, cursor),
            float(harness_timeout),
        )
        result["processed"] += 1
        if harness_error is not None:
            result["errors"].append(harness_error)
        elif stdout:
            try:
                _require_work(run_heartbeat(selected_run_id, lease_seconds=lease_seconds, path=str(root), ctx=actor), "run.heartbeat")
            except WorkerError as exc:
                result["errors"].append(exc.code)
                stdout = ""
            if stdout:
                published = room_message_send(
                    room,
                    stdout,
                    client_msg_id=f"worker:{identity}:{room}:{trigger_seq}",
                    reply_to=trigger_seq,
                    mentions="",
                    kind="message",
                    run_id=selected_run_id,
                    path=str(root),
                    ctx=actor,
                )
                if getattr(published, "profile", "") == "OUT-WORK":
                    result["published"] += 1
                else:
                    fields = _fields(published)
                    result["errors"].append(str(fields.get("code") or "PUBLISH_ERROR"))
        else:
            result["skipped"] += 1
        cursor = max(cursor, trigger_seq)
        _write_cursor(cursor_path, cursor)
        result["cursor"] = cursor
        if once:
            break
        if iteration + 1 < iterations:
            delay = min(max(0.0, poll_interval), max(0.0, backoff_max))
            if delay:
                time.sleep(delay)
    result["ok"] = not bool(result["errors"])
    return result
