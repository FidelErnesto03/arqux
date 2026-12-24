"""Live end-to-end pilot of the governed RoomHost (BLP-025).

Unlike tests/test_room_host.py (worker_argv stubs), this suite launches the
REAL worker binary — ``python -m arqux room-worker`` — through the real CLI
``arqux room-host``, against real ROOM/RUN state in a throwaway project.

Two honest modes (BLP-025 §8.1 decision):
  - resident: host forwards --cycles/--poll-interval so the worker stays
    alive long enough to exercise status/collect/stop over a live process;
  - monocycle: trigger seeded before start; the --once worker answers in
    its single iteration and exits on its own -> honest ``degraded``.

Note: the pilot intentionally couples to internal surfaces
(room_host._WORKER_AUTHORITY, coordination_store.get_run) for direct state
inspection; acceptable for an internal pilot, brittle under refactor (DSG-03).
"""

from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from test_coordination_runs import setup

from arqux import room_host
from arqux.delegation import default_envelope_fields
from arqux.handlers.coordination import room_create, room_message_send, run_create
from arqux.handlers.indicators import coordination
from arqux.permissions import PermissionContext

HARNESS = Path(__file__).resolve().parent / "room_echo_harness.py"
ARQUX = [sys.executable, "-m", "arqux"]
HARNESS_CMD = f"{sys.executable} {HARNESS}"
POLL_WAIT = 35.0


# --------------------------------------------------------------------------
# helpers


def _host_cli(proj: Path, env: dict[str, str], *args: str) -> dict:
    """Run the real `arqux room-host` CLI; parse JSON or surface the error."""
    completed = subprocess.run(
        [*ARQUX, "room-host", *args],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    if completed.returncode != 0:
        return {
            "ok": False,
            "returncode": completed.returncode,
            "stderr": completed.stderr.strip()[:500],
            "stdout": completed.stdout.strip()[:500],
        }
    return json.loads(completed.stdout)


def _wait_for(predicate, timeout: float = POLL_WAIT) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.2)
    return False


def _room(proj: Path, ses: str, gov: PermissionContext) -> str:
    created = room_create(ses, topic="pilot", path=str(proj), ctx=gov)
    assert created.profile == "OUT-WORK", created
    return created.fields["room_id"]


def _run(proj: Path, ses: str, gov: PermissionContext, room: str) -> str:
    created = run_create(ses, "jarvis", room_id=room, scope="pilot", path=str(proj), ctx=gov)
    assert created.profile == "OUT-WORK", created
    return created.fields["run_id"]


def _envelope_file(tmp: Path, ses: str, room: str, run_id: str) -> Path:
    fields = default_envelope_fields(
        "jarvis",
        issued_by="alfred",
        session=ses,
        room=room,
        run_id=run_id,
        task_ref="BLP-025 live pilot",
        context_hygiene="switch resolved in delegate context",
        handler_discovery=list(room_host._WORKER_AUTHORITY),
        scope={"paths_read": ["."], "paths_write": [], "read_only": False, "cotas": "pilot"},
        output_contract="OUT-WORK",
        closure="checkpoint before exit",
        brain_ref="WRK:current + decisions",
    )
    target = tmp / "envelope.json"
    target.write_text(json.dumps(fields), encoding="utf-8")
    return target


def _state_file(proj: Path, room: str) -> Path:
    return proj / ".arqux" / "room-hosts" / f"jarvis.{room}.state"


def _worker_pid(proj: Path, room: str) -> int | None:
    try:
        data = json.loads(_state_file(proj, room).read_text(encoding="utf-8"))
        return int(data.get("pid") or 0) or None
    except (OSError, ValueError):
        return None


def _pid_gone(pid: int | None) -> bool:
    if not pid:
        return True
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, OSError):
        return True
    return False


def _cleanup(proj: Path, env: dict[str, str], room: str, run_id: str) -> None:
    """Best-effort teardown: host stop + direct kill of any residual pid."""
    with contextlib.suppress(Exception):  # cleanup must never fail the test
        _host_cli(
            proj, env,
            "stop", "--room", room, "--identity", "jarvis",
            "--run-id", run_id, "--project", str(proj),
        )
    pid = _worker_pid(proj, room)
    if pid and not _pid_gone(pid):
        with contextlib.suppress(OSError):
            os.kill(pid, 9)


@pytest.fixture()
def live(tmp_path: Path, monkeypatch):
    proj, ses, gov = setup(tmp_path)
    room = _room(proj, ses, gov)
    run_id = _run(proj, ses, gov, room)
    marker = tmp_path / "child_env.json"
    # The host CLI subprocess resolves the actor from env: ARQUX_AGENT_ID is
    # the identity the host operates for (_actor_context requires it to match
    # --identity). ARQUX_PILOT_MARKER flows host->worker->harness env dump.
    env = dict(os.environ)
    env["ARQUX_AGENT_ID"] = "jarvis"
    env["ARQUX_PILOT_MARKER"] = str(marker)
    envelope = _envelope_file(tmp_path, ses, room, run_id)
    return {
        "proj": proj,
        "ses": ses,
        "gov": gov,
        "room": room,
        "run_id": run_id,
        "marker": marker,
        "env": env,
        "envelope": envelope,
    }


def _messages(proj: Path, room: str, gov: PermissionContext) -> list[dict]:
    from arqux.handlers.coordination import room_message_list

    out = room_message_list(room, since_seq=0, limit=100, path=str(proj), ctx=gov)
    assert out.profile == "OUT-WORK", out
    return list(out.fields.get("messages") or [])


# --------------------------------------------------------------------------
# pilot — resident mode (forwarded cycles keep the worker alive)


def test_pilot_resident_end_to_end(live) -> None:
    proj, gov = live["proj"], live["gov"]
    room, run_id, env = live["room"], live["run_id"], live["env"]
    started = _host_cli(
        proj, env,
        "start", "--room", room, "--identity", "jarvis",
        "--run-id", run_id, "--harness-cmd", HARNESS_CMD,
        "--cycles", "90", "--poll-interval", "0.2",
        "--envelope", f"@{live['envelope']}",
        "--project", str(proj),
    )
    assert started.get("state") == "active", started
    try:
        # trigger as governor; the resident worker polls and answers
        trigger = room_message_send(
            room, "hola jarvis, responde", client_msg_id="pilot-1",
            mentions="jarvis", path=str(proj), ctx=gov,
        )
        assert trigger.profile == "OUT-WORK", trigger
        trigger_seq = int(trigger.fields["seq"])

        def _reply():
            for msg in _messages(proj, room, gov):
                if (
                    str(msg.get("identity_id") or "").casefold() == "jarvis"
                    and int(msg.get("reply_to") or 0) == trigger_seq
                ):
                    return msg
            return None

        assert _wait_for(_reply), "worker real no respondió en la ventana"
        reply = _reply()
        assert str(reply.get("run_id") or "") == run_id
        assert int(reply.get("seq") or 0) > trigger_seq
        assert "ack" in str(reply.get("body") or "")

        # status over a LIVE process -> active
        st = _host_cli(proj, env, "status", "--room", room, "--identity", "jarvis", "--project", str(proj))
        assert st.get("state") == "active", st
        assert "pid" not in json.dumps(st) and str(proj) not in json.dumps(st)

        # collect summary
        col = _host_cli(proj, env, "collect", "--room", room, "--identity", "jarvis", "--project", str(proj))
        assert col.get("messages_total", 0) >= 2
        assert int(col.get("cursor_seq") or 0) >= trigger_seq

        # isolated env verified inside the real worker via harness marker
        assert _wait_for(live["marker"].exists, 10.0)
        env_dump = json.loads(live["marker"].read_text(encoding="utf-8"))
        assert env_dump["ARQUX_AGENT_ID"] == "jarvis"
        assert env_dump["ARQUX_AGENT_ROLE"] == "executor"
        assert env_dump["ARQUX_EXECUTION_KEY"]
        assert env_dump["ARQUX_ROOM_REF"] == room
        assert env_dump["ARQUX_RUN_ID"] == run_id
        env_file = Path(env_dump["ARQUX_ENVELOPE_PATH"])
        assert env_file.exists() and oct(env_file.stat().st_mode)[-3:] == "600"
        assert "jarvis" in env_file.read_text(encoding="utf-8")

        # indicators expose the sanitized host
        ind = dict(getattr(coordination(path=str(proj)), "fields", {}) or {})
        hosts = (ind.get("room_hosts") or {}).get("hosts") or []
        assert any(h.get("identity") == "jarvis" and h.get("room_id") == room for h in hosts)
        assert "pid" not in json.dumps(hosts)

        # idempotent second start over the live host
        again = _host_cli(
            proj, env,
            "start", "--room", room, "--identity", "jarvis",
            "--run-id", run_id, "--harness-cmd", HARNESS_CMD,
            "--cycles", "90", "--poll-interval", "0.2",
            "--envelope", f"@{live['envelope']}",
            "--project", str(proj),
        )
        assert again.get("already_active") is True
        assert len(list((proj / ".arqux" / "room-hosts").glob("*.state"))) == 1
    finally:
        _cleanup(proj, env, room, run_id)

    # governed stop over the (already stopped by cleanup) host is honest
    final = json.loads(_state_file(proj, room).read_text(encoding="utf-8"))
    assert final.get("state") == "stopped"
    assert _pid_gone(final.get("pid")), "worker real residual tras stop"


def test_pilot_stop_reports_terminated_over_live_process(live) -> None:
    proj = live["proj"]
    room, run_id, env = live["room"], live["run_id"], live["env"]
    _host_cli(
        proj, env,
        "start", "--room", room, "--identity", "jarvis",
        "--run-id", run_id, "--harness-cmd", HARNESS_CMD,
        "--cycles", "60", "--poll-interval", "0.5",
        "--envelope", f"@{live['envelope']}",
        "--project", str(proj),
    )
    try:
        # the real worker activates its RUN on boot; wait for the live lease
        # so the residual report exercises the active path.
        from arqux import coordination_store

        def _activated():
            run = coordination_store.get_run(proj / ".arqux", run_id) or {}
            return str(run.get("status") or "") == "active"

        assert _wait_for(_activated, 15.0), "worker real no activó su RUN"
        out = _host_cli(
            proj, env,
            "stop", "--room", room, "--identity", "jarvis",
            "--run-id", run_id, "--project", str(proj),
        )
        assert out.get("state") == "stopped", out
        assert out.get("terminated") in ("terminated", "killed"), out
        residual = out.get("run_residual") or {}
        assert residual.get("run_id") == run_id
        assert residual.get("lease_until"), "lease residual honesto"
    finally:
        _cleanup(proj, env, room, run_id)
    assert _pid_gone(_worker_pid(proj, room))


# --------------------------------------------------------------------------
# pilot — monocycle mode (worker exits on its own; honest degradation)


def test_pilot_monocycle_honest_degradation(live) -> None:
    proj, gov = live["proj"], live["gov"]
    room, run_id, env = live["room"], live["run_id"], live["env"]
    # seed the trigger BEFORE start: the --once worker sees it in its
    # single polling iteration (exercises the forwarded flag e2e, DSG-02).
    trigger = room_message_send(
        room, "pregunta previa", client_msg_id="mono-1",
        mentions="jarvis", path=str(proj), ctx=gov,
    )
    assert trigger.profile == "OUT-WORK", trigger
    trigger_seq = int(trigger.fields["seq"])

    started = _host_cli(
        proj, env,
        "start", "--room", room, "--identity", "jarvis",
        "--run-id", run_id, "--harness-cmd", HARNESS_CMD,
        "--once",
        "--envelope", f"@{live['envelope']}",
        "--project", str(proj),
    )
    assert started.get("state") == "active", started
    try:

        def _answered():
            return any(
                str(m.get("identity_id") or "").casefold() == "jarvis"
                and int(m.get("reply_to") or 0) == trigger_seq
                for m in _messages(proj, room, gov)
            )

        assert _wait_for(_answered), "worker monociclo no respondió"

        def _degraded():
            st = _host_cli(proj, env, "status", "--room", room, "--identity", "jarvis", "--project", str(proj))
            return st.get("state") == "degraded"

        # the worker exited on its own after its single iteration -> honest
        assert _wait_for(_degraded, 15.0), "host no reportó degraded tras salida natural"
        out = _host_cli(
            proj, env,
            "stop", "--room", room, "--identity", "jarvis",
            "--run-id", run_id, "--project", str(proj),
        )
        assert out.get("terminated") == "not_running", out
        assert out.get("state") == "stopped"
    finally:
        _cleanup(proj, env, room, run_id)
    assert _pid_gone(_worker_pid(proj, room))
