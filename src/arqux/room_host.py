"""Governed ROOM host (BLP-024): launch/supervise/stop room workers.

The host executes under authority, it never creates it: pre-validation is
minimal (identity + RUN requested|active + lease), deep enforcement stays in
the live worker (``_ensure_run``) and the server. The child process gets an
isolated environment (``ARQUX_AGENT_ID``/``ARQUX_AGENT_ROLE`` of the delegate,
fresh ``ARQUX_EXECUTION_KEY``) — never the governor's identity, role or
context pointer (F-01).
"""

from __future__ import annotations

import calendar
import contextlib
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from . import config as runtime_config
from . import coordination_store
from .delegation import render_envelope
from .execution import mint_execution_key
from .permissions import (
    PermissionContext,
    apply_active_identity_role,
    resolve_effective_identity,
    role_for_identity,
)
from .state import find_project_root

# Terminal and non-terminal assignment statuses per coordination_store.
_NON_TERMINAL_ASSIGNMENT = ("requested", "open", "active", "blocked")
# Grace window for a persisted "starting" host before it is reported degraded.
STATES = ("requested", "starting", "active", "paused", "degraded", "stopping", "stopped")

# Closed handler list a ROOM worker may declare (no forbidden handlers).
_WORKER_AUTHORITY: tuple[str, ...] = (
    "room.read",
    "room.message_list",
    "room.message_send",
    "run.activate",
    "run.heartbeat",
    "run.pause",
    "run.resume",
    "indicators.coordination",
    "identity.get",
    "session.status",
)


class HostError(Exception):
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
    raise HostError(code, message)


def _actor_context(root: Path, identity: str, ctx: PermissionContext | None) -> PermissionContext:
    if ctx is None:
        ctx = PermissionContext.from_env(project_root=root)
        ctx = resolve_effective_identity(ctx, handler="room.read", path=str(root))
        apply_active_identity_role(ctx, handler="room.read", path=str(root))
    if not str(ctx.agent_id or "").strip() or str(ctx.agent_id).casefold() != identity.casefold():
        raise HostError("IDENTITY_MISMATCH", "--identity does not match the authenticated actor")
    if ctx.unverified and not ctx.is_verified_identity:
        raise HostError("ACTOR_UNVERIFIED", "host requires a verified agent identity context")
    return ctx


def _states_dir(root: Path) -> Path:
    directory = Path(root) / "room-hosts"
    directory.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        os.chmod(directory, 0o700)
    return directory


def _state_path(root: Path, identity: str, room: str) -> Path:
    safe_identity = identity.replace("/", "_").replace("\\", "_")
    safe_room = room.replace("/", "_").replace("\\", "_")
    return _states_dir(root) / f"{safe_identity}.{safe_room}.state"


def _now_z() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _epoch(ts: str) -> float:
    try:
        return float(calendar.timegm(time.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return 0.0


def _write_state(path: Path, state: dict[str, Any], *, exclusive: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True)
    if exclusive:
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        return
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(payload, encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def _read_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise HostError("ROOM_HOST_NOT_FOUND", f"no host state at {path.name}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HostError("ROOM_HOST_STATE_CORRUPT", f"host state is not valid JSON: {path.name}") from exc
    if not isinstance(data, dict):
        raise HostError("ROOM_HOST_STATE_CORRUPT", f"host state is not a mapping: {path.name}")
    return data


def _pid_alive(pid: Any) -> bool:
    try:
        value = int(pid)
    except (TypeError, ValueError):
        return False
    if value <= 0:
        return False
    try:
        os.kill(value, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    # A zombie still answers os.kill(pid, 0): reap it if it is our child and
    # treat it as dead regardless (worker death between start and status).
    try:
        done, _status = os.waitpid(value, os.WNOHANG)
        if done == value:
            return False
    except ChildProcessError:
        pass
    except OSError:
        return False
    try:
        stat = Path(f"/proc/{value}/stat").read_text(encoding="utf-8", errors="replace")
        if stat.rpartition(")")[2].strip().startswith("Z"):
            return False
    except OSError:
        pass
    return True


def _lease_expired(state: dict[str, Any]) -> bool:
    until = _epoch(str(state.get("lease_until") or ""))
    return bool(until) and time.time() > until


def _derived_status(state: dict[str, Any], path: str | None = None) -> str:
    declared = str(state.get("state") or "requested")
    if declared in ("stopped", "stopping"):
        return declared
    if declared == "starting":
        started = _epoch(str(state.get("started_at") or ""))
        starting_grace = float(runtime_config.get("rooms.starting_grace_s", path=path))
        if not _pid_alive(state.get("pid")) and (not started or time.time() - started > starting_grace):
            return "degraded"
        return "starting"
    if declared in ("active", "paused"):
        if not _pid_alive(state.get("pid")):
            return "degraded"
        if _lease_expired(state):
            return "degraded"
        return declared
    if declared == "degraded" and _pid_alive(state.get("pid")) and not _lease_expired(state):
        return "active"
    return declared


def _public_state(state: dict[str, Any], path: str | None = None) -> dict[str, Any]:
    """Host state without PIDs, paths or secrets (honesty rule)."""
    return {
        "room_id": state.get("room_id"),
        "identity": state.get("identity"),
        "run_id": state.get("run_id"),
        "session_id": state.get("session_id"),
        "state": _derived_status(state, path=path),
        "declared_state": state.get("state"),
        "lease_until": state.get("lease_until"),
        "cursor_seq": state.get("cursor"),
        "last_error": state.get("last_error"),
        "started_at": state.get("started_at"),
        "stopped_at": state.get("stopped_at"),
    }


def _find_run(root: Path, identity: str, room: str, run_id: str) -> dict[str, Any]:
    if run_id:
        run = coordination_store.get_run(root, run_id)
        if run is None:
            raise HostError("RUN_NOT_FOUND", f"run {run_id!r} not found")
        return run
    candidates = [
        item
        for item in coordination_store.list_runs(root)
        if str(item.get("identity_id") or "").casefold() == identity.casefold()
        and str(item.get("room_id") or "") == room
        and item.get("status") in ("requested", "active", "paused")
    ]
    if not candidates:
        raise HostError("RUN_REQUIRED", "a preexisting requested|active RUN is required")
    active = [item for item in candidates if item.get("status") in ("active", "paused")]
    if len(active) > 1:
        raise HostError("RUN_IDENTITY_BUSY", "identity has multiple active/paused RUNs in this ROOM")
    if active and len([item for item in candidates if item.get("status") == "requested"]) > 0:
        raise HostError("RUN_IDENTITY_BUSY", "identity has an active RUN and another requested RUN")
    return active[0] if active else candidates[0]


def _prevalidate(
    root: Path,
    identity: str,
    room: str,
    run_id: str,
    session: str,
    lease_seconds: int,
    harness_timeout: float,
) -> dict[str, Any]:
    """Minimal pre-validation; deep enforcement stays in the live worker."""
    if lease_seconds <= 0 or harness_timeout <= 0:
        raise HostError("INVALID_ARGS", "lease_seconds and harness_timeout must be positive")
    if lease_seconds < harness_timeout * 2:
        raise HostError("INVALID_ARGS", "lease_seconds must be at least 2 * harness_timeout")
    run = _find_run(root, identity, room, run_id)
    if str(run.get("identity_id") or "").casefold() != identity.casefold():
        raise HostError("NOT_AUTHORIZED", "RUN identity does not match worker identity")
    if str(run.get("room_id") or "") != room:
        raise HostError("RUN_ROOM_MISMATCH", "RUN room does not match --room")
    status = str(run.get("status") or "")
    if status not in ("requested", "active", "paused"):
        raise HostError("RUN_INVALID_TRANSITION", f"RUN status {status!r} cannot host a worker")
    if session and str(run.get("session_id") or "") != session:
        raise HostError("SESSION_MISMATCH", "--session does not match run.session_id")
    return run


def _worker_environ(
    root: Path,
    identity: str,
    room: str,
    session: str,
    run_id: str,
    envelope_path: Path,
    envelope_sha256: str,
) -> dict[str, str]:
    """Isolated child environment (F-01): delegate identity/role, fresh
    execution key — never the governor's identity, role or context pointer.
    The rendered envelope is delivered as a file payload, never inline."""
    env = os.environ.copy()
    env["ARQUX_AGENT_ID"] = identity
    env["ARQUX_AGENT_ROLE"] = role_for_identity(identity) or "executor"
    env["ARQUX_EXECUTION_KEY"] = mint_execution_key()
    env["ARQUX_ROOM_REF"] = room
    env["ARQUX_IDENTITY"] = identity
    env["ARQUX_RUN_ID"] = run_id
    env["ARQUX_SESSION_REF"] = session
    env["ARQUX_PROJECT_ROOT"] = str(Path(root).parent)
    env["ARQUX_ENVELOPE_PATH"] = str(envelope_path)
    env["ARQUX_ENVELOPE_SHA256"] = envelope_sha256
    return env


def _log_path(root: Path, identity: str, room: str) -> Path:
    safe_identity = identity.replace("/", "_").replace("\\", "_")
    safe_room = room.replace("/", "_").replace("\\", "_")
    return _states_dir(root) / f"{safe_identity}.{safe_room}.log"


def _envelope_path(root: Path, identity: str, room: str) -> Path:
    safe_identity = identity.replace("/", "_").replace("\\", "_")
    safe_room = room.replace("/", "_").replace("\\", "_")
    return _states_dir(root) / f"{safe_identity}.{safe_room}.envelope"


def start(
    room: str,
    identity: str,
    harness_cmd: str,
    *,
    run_id: str = "",
    session: str = "",
    envelope_fields: dict[str, Any] | None = None,
    worker_argv: list[str] | None = None,
    lease_seconds: int = 900,
    harness_timeout: float = 120.0,
    stop_grace: float | None = None,
    cycles: int = 1,
    once: bool = False,
    poll_interval: float = 1.0,
    backoff_max: float = 5.0,
    context_window: int = 30,
    project: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> dict[str, Any]:
    if not str(room or "").strip() or not str(identity or "").strip():
        raise HostError("INVALID_ARGS", "room and identity are required")
    root = find_project_root(start=project or path or os.getcwd())
    if root is None:
        raise HostError("NOT_FOUND", "no project initialized")
    if stop_grace is None:
        stop_grace = float(runtime_config.get("rooms.stop_grace_s", path=str(root)))
    _actor_context(root, identity, ctx)
    run = _prevalidate(root, identity, room, run_id, session, lease_seconds, harness_timeout)
    selected_run = str(run.get("run_id") or "")
    selected_session = str(run.get("session_id") or session)
    if not selected_session:
        raise HostError("INVALID_ARGS", "RUN has no session_id; pass --session")
    lease_until = time.strftime(
        "%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + lease_seconds)
    )

    state_file = _state_path(root, identity, room)
    if state_file.exists():
        existing = _read_state(state_file)
        declared = str(existing.get("state") or "")
        if declared in ("active", "paused", "starting") and _pid_alive(existing.get("pid")):
            out = _public_state(existing, path=str(root))
            out["already_active"] = True
            return out
        if declared in ("active", "paused", "stopping"):
            raise HostError(
                "INVALID_STATE",
                f"host state {declared!r} with dead worker requires stop/collect first",
            )

    envelope = render_envelope(envelope_fields, path=root)

    argv = worker_argv if worker_argv is not None else [
        sys.executable,
        "-m",
        "arqux",
        "room-worker",
        "--room",
        room,
        "--identity",
        identity,
        "--session",
        selected_session,
        "--run-id",
        selected_run,
        "--harness-cmd",
        harness_cmd,
        "--lease-seconds",
        str(lease_seconds),
        "--harness-timeout",
        str(harness_timeout),
        "--cycles",
        str(cycles),
        "--poll-interval",
        str(poll_interval),
        "--backoff-max",
        str(backoff_max),
        "--context-window",
        str(context_window),
    ]
    if once:
        argv.append("--once")
    state: dict[str, Any] = {
        "room_id": room,
        "identity": identity,
        "run_id": selected_run,
        "session_id": selected_session,
        "state": "starting",
        "lease_seconds": lease_seconds,
        "lease_until": lease_until,
        "harness_timeout": harness_timeout,
        "stop_grace": stop_grace,
        "harness_cmd_hash": hashlib.sha256(str(harness_cmd).encode("utf-8")).hexdigest()[:16],
        "cursor": 0,
        "started_at": _now_z(),
        "pid": None,
        "last_error": None,
    }
    try:
        # O_EXCL closes the two-starts race: the loser re-reads state below.
        _write_state(state_file, state, exclusive=True)
    except FileExistsError:
        existing = _read_state(state_file)
        declared = str(existing.get("state") or "")
        if declared in ("active", "paused", "starting") and _pid_alive(existing.get("pid")):
            out = _public_state(existing, path=str(root))
            out["already_active"] = True
            return out
        if declared in ("active", "paused", "stopping"):
            raise HostError(
                "INVALID_STATE",
                f"host state {declared!r} with dead worker requires stop/collect first",
            ) from None
        # stale/starting-with-dead-pid/stopped state: take over the slot.
        _write_state(state_file, state)
    log_file = _log_path(root, identity, room)
    envelope_file = _envelope_path(root, identity, room)
    envelope_file.write_text(envelope, encoding="utf-8")
    os.chmod(envelope_file, 0o600)
    envelope_sha = hashlib.sha256(envelope.encode("utf-8")).hexdigest()
    try:
        # Popen dups the fd; the parent may close its copy right after spawn.
        # stdin=DEVNULL: the envelope travels as a file payload
        # (ARQUX_ENVELOPE_PATH), not through a pipe the worker does not read.
        with open(log_file, "ab", buffering=0) as log_handle:
            os.chmod(log_file, 0o600)
            process = subprocess.Popen(
                argv,
                stdin=subprocess.DEVNULL,
                stdout=log_handle,
                stderr=log_handle,
                env=_worker_environ(
                    root, identity, room, selected_session, selected_run,
                    envelope_file, envelope_sha,
                ),
                cwd=str(Path(root).parent),
                shell=False,
            )
    except OSError as exc:
        state["state"] = "degraded"
        state["last_error"] = f"spawn_failed:{exc.errno}"
        _write_state(state_file, state)
        raise HostError("RUN_INVALID_TRANSITION", f"worker spawn failed: {exc}") from exc
    state["pid"] = process.pid
    state["state"] = "active"
    state["envelope_sha256"] = envelope_sha[:16]
    _write_state(state_file, state)
    return _public_state(state, path=str(root))


def status(
    room: str,
    identity: str,
    *,
    project: str | None = None,
    path: str | None = None,
) -> dict[str, Any]:
    root = find_project_root(start=project or path or os.getcwd())
    if root is None:
        raise HostError("NOT_FOUND", "no project initialized")
    state = _read_state(_state_path(root, identity, room))
    return _public_state(state, path=str(root))


def stop(
    room: str,
    identity: str,
    *,
    run_id: str = "",
    force: bool = False,
    project: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> dict[str, Any]:
    root = find_project_root(start=project or path or os.getcwd())
    if root is None:
        raise HostError("NOT_FOUND", "no project initialized")
    state_file = _state_path(root, identity, room)
    state = _read_state(state_file)
    if run_id and str(state.get("run_id") or "") != run_id:
        raise HostError("RUN_ROOM_MISMATCH", "--run-id does not match host state")
    blockers = [
        item.get("assignment_id")
        for item in coordination_store.list_assignments(root)
        if str(item.get("room_id") or "") == room
        and str(item.get("identity_id") or "").casefold() == identity.casefold()
        and item.get("status") in _NON_TERMINAL_ASSIGNMENT
    ]
    if blockers and not force:
        raise HostError(
            "INVALID_STATE",
            "non-terminal assignments block stop: " + ", ".join(str(b) for b in blockers),
        )
    state["state"] = "stopping"
    _write_state(state_file, state)
    pid = state.get("pid")
    stop_grace = float(state.get("stop_grace") or runtime_config.get("rooms.stop_grace_s", path=str(root)))
    terminated = "not_running"
    if _pid_alive(pid):
        try:
            os.kill(int(pid), signal.SIGTERM)
            deadline = time.time() + max(0.0, stop_grace)
            while time.time() < deadline and _pid_alive(pid):
                time.sleep(0.05)
            if _pid_alive(pid):
                os.kill(int(pid), signal.SIGKILL)
                terminated = "killed"
            else:
                terminated = "terminated"
        except OSError as exc:
            # H-04: signal failed — never declare the worker stopped while it
            # may still be alive; degrade honestly instead.
            terminated = "unknown"
            state["state"] = "degraded"
            state["last_error"] = f"stop_signal_failed:{exc.errno or exc}"
            _write_state(state_file, state)
            out = _public_state(state)
            out["terminated"] = terminated
            return out
    state["state"] = "stopped"
    state["stopped_at"] = _now_z()
    _write_state(state_file, state)
    out = _public_state(state)
    out["terminated"] = terminated
    run = coordination_store.get_run(root, str(state.get("run_id") or "")) if state.get("run_id") else None
    if run:
        out["run_residual"] = {
            "run_id": run.get("run_id"),
            "status": run.get("status"),
            "lease_until": run.get("lease_until"),
        }
    if blockers:
        out["blocked_assignments_overridden"] = blockers
    return out


def collect(
    room: str,
    identity: str,
    *,
    project: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> dict[str, Any]:
    root = find_project_root(start=project or path or os.getcwd())
    if root is None:
        raise HostError("NOT_FOUND", "no project initialized")
    actor = _actor_context(root, identity, ctx)
    state_file = _state_path(root, identity, room)
    if not state_file.exists():
        raise HostError("ROOM_HOST_NOT_FOUND", f"no host for {identity} in {room}")
    state = _read_state(state_file)
    cursor_file = Path(root) / "room-workers" / (
        identity.replace("/", "_").replace("\\", "_")
        + "."
        + room.replace("/", "_").replace("\\", "_")
        + ".cursor"
    )
    cursor = 0
    try:
        cursor = max(0, int(cursor_file.read_text(encoding="utf-8").strip() or "0"))
    except (OSError, ValueError):
        cursor = 0
    messages: list[dict[str, Any]] = []
    from .handlers.coordination import room_message_list

    fetch_cursor = 0
    for _ in range(20):
        data = _require_work(
            room_message_list(room, since_seq=fetch_cursor, limit=100, path=str(root), ctx=actor),
            "room.message_list",
        )
        messages.extend(list(data.get("messages") or []))
        if not data.get("has_more"):
            break
        fetch_cursor = int(data.get("next_cursor") or fetch_cursor)
    by_identity: dict[str, int] = {}
    for message in messages:
        sender = str(message.get("identity_id") or "unknown")
        by_identity[sender] = by_identity.get(sender, 0) + 1
    anchors = [m for m in messages if str(m.get("kind") or "") == "note"]
    return {
        "room_id": room,
        "identity": identity,
        "state": _derived_status(state),
        "cursor_seq": cursor,
        "messages_total": len(messages),
        "messages_by_identity": by_identity,
        "last_seq": max((int(m.get("seq") or 0) for m in messages), default=0),
        "anchors": len(anchors),
    }


def list_hosts(root: Path) -> list[dict[str, Any]]:
    """Sanitized host states for indicators (no PIDs, paths or commands)."""
    directory = Path(root) / "room-hosts"
    if not directory.is_dir():
        return []
    hosts: list[dict[str, Any]] = []
    for entry in sorted(directory.glob("*.state")):
        try:
            state = _read_state(entry)
        except HostError:
            hosts.append({"state_file": entry.name, "state": "corrupt"})
            continue
        hosts.append(_public_state(state))
    return hosts
