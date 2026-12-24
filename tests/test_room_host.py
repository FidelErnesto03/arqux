from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import pytest
from test_coordination_runs import setup

from arqux import room_host
from arqux.delegation import (
    ENVELOPE_FIELDS,
    DelegationError,
    default_envelope_fields,
    load_envelope_template,
    render_envelope,
)
from arqux.handlers.coordination import room_create, run_create
from arqux.permissions import PermissionContext
from arqux.room_host import HostError

# --------------------------------------------------------------------------
# helpers


def _room(proj: Path, ses: str, gov: PermissionContext, **kwargs) -> str:
    created = room_create(ses, topic="host", path=str(proj), ctx=gov, **kwargs)
    assert created.profile == "OUT-WORK", created
    return created.fields["room_id"]


def _requested_run(proj: Path, ses: str, gov: PermissionContext, owner: str, room_id: str) -> str:
    created = run_create(ses, owner, room_id=room_id, scope="scope", path=str(proj), ctx=gov)
    assert created.profile == "OUT-WORK", created
    return created.fields["run_id"]


def _fake_worker(tmp_path: Path, body: str | None = None) -> list[str]:
    """Worker stub: script that imitates a worker process (not the harness)."""
    script = tmp_path / "fake_worker.py"
    script.write_text(
        body
        or "import json, os, sys, time\n"
        "marker = os.environ.get('FAKE_MARKER', '')\n"
        "payload = {k: os.environ.get(k) for k in (\n"
        "    'ARQUX_AGENT_ID', 'ARQUX_AGENT_ROLE', 'ARQUX_EXECUTION_KEY',\n"
        "    'ARQUX_ROOM_REF', 'ARQUX_RUN_ID', 'ARQUX_SESSION_REF',\n"
        "    'ARQUX_ENVELOPE_PATH', 'ARQUX_ENVELOPE_SHA256')}\n"
        "if marker:\n"
        "    open(marker, 'w').write(json.dumps(payload))\n"
        "time.sleep(60)\n",
        encoding="utf-8",
    )
    return [sys.executable, str(script)]


def _envelope(identity: str, ses: str, room: str, run_id: str, **overrides) -> dict:
    fields = default_envelope_fields(
        identity,
        issued_by="alfred",
        session=ses,
        room=room,
        run_id=run_id,
        task_ref="BLP-024 test",
        context_hygiene="switch resolved in delegate context",
        handler_discovery=list(room_host._WORKER_AUTHORITY),
        scope={"paths_read": ["."], "paths_write": [], "read_only": False, "cotas": "test"},
        output_contract="OUT-WORK",
        closure="checkpoint before exit",
        brain_ref="WRK:current + decisions",
    )
    fields.update(overrides)
    return fields


def _wait(predicate, timeout: float = 3.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return False


@pytest.fixture()
def env(tmp_path: Path):
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    room = _room(proj, ses, gov)
    run_id = _requested_run(proj, ses, gov, "jarvis", room)
    marker = tmp_path / "worker_env.json"
    return {
        "proj": proj,
        "ses": ses,
        "gov": gov,
        "jarvis": jarvis,
        "room": room,
        "run_id": run_id,
        "marker": marker,
        "argv": _fake_worker(tmp_path),
    }


# --------------------------------------------------------------------------
# envelope render (sobre)


def test_template_loads_from_package() -> None:
    text = load_envelope_template()
    for name in ENVELOPE_FIELDS:
        assert "{{" + name + "}}" in text


def test_render_envelope_requires_all_fields(tmp_path: Path) -> None:
    with pytest.raises(DelegationError) as exc:
        render_envelope({"agent_id": "jarvis"}, path=tmp_path)
    assert exc.value.code == "DELEGATION_ENVELOPE_INCOMPLETE"
    full = _envelope("jarvis", "SES1", "ROOM1", "RUN1")
    rendered = render_envelope(full, path=tmp_path)
    assert "{{" not in rendered
    assert "jarvis" in rendered


def test_render_envelope_rejects_widening(tmp_path: Path) -> None:
    # forbidden handler declared -> NOT_AUTHORIZED (never partially applied)
    bad = _envelope("jarvis", "SES1", "ROOM1", "RUN1", handler_discovery=["run.create"])
    with pytest.raises(DelegationError) as exc:
        render_envelope(bad, path=tmp_path)
    assert exc.value.code == "NOT_AUTHORIZED"
    # outside authority_set -> NOT_AUTHORIZED
    bad2 = _envelope("jarvis", "SES1", "ROOM1", "RUN1", handler_discovery=["cortex.write"])
    with pytest.raises(DelegationError) as exc2:
        render_envelope(bad2, authority_set=["room.read"], path=tmp_path)
    assert exc2.value.code == "NOT_AUTHORIZED"
    # read_only scope with mutator -> NOT_AUTHORIZED
    bad3 = _envelope(
        "jarvis",
        "SES1",
        "ROOM1",
        "RUN1",
        handler_discovery=["room.message_send"],
        scope={"read_only": True},
    )
    with pytest.raises(DelegationError) as exc3:
        render_envelope(bad3, path=tmp_path)
    assert exc3.value.code == "NOT_AUTHORIZED"
    # unknown scope key -> INCOMPLETE
    bad4 = _envelope("jarvis", "SES1", "ROOM1", "RUN1", scope={"everything": True})
    with pytest.raises(DelegationError) as exc4:
        render_envelope(bad4, path=tmp_path)
    assert exc4.value.code == "DELEGATION_ENVELOPE_INCOMPLETE"


# --------------------------------------------------------------------------
# host-propio (pre-validation, persistence, honesty)


def test_start_requires_run_and_matching_identity(env) -> None:
    proj, room, ses = env["proj"], env["room"], env["ses"]
    argv = env["argv"]
    fields = _envelope("jarvis", ses, room, env["run_id"])
    # unknown RUN -> RUN_NOT_FOUND
    with pytest.raises(HostError) as exc:
        room_host.start(room, "jarvis", "x", run_id="RUN999",
                        envelope_fields=fields, worker_argv=argv, path=str(proj), ctx=env["jarvis"])
    assert exc.value.code == "RUN_NOT_FOUND"
    # no run at all for identity in another room -> RUN_REQUIRED
    other = _room(proj, ses, env["gov"])
    with pytest.raises(HostError) as exc2:
        room_host.start(other, "jarvis", "x",
                        envelope_fields=fields, worker_argv=argv, path=str(proj), ctx=env["jarvis"])
    assert exc2.value.code == "RUN_REQUIRED"
    # session mismatch -> SESSION_MISMATCH
    with pytest.raises(HostError) as exc3:
        room_host.start(room, "jarvis", "x", run_id=env["run_id"], session="SES999",
                        envelope_fields=fields, worker_argv=argv, path=str(proj), ctx=env["jarvis"])
    assert exc3.value.code == "SESSION_MISMATCH"
    # lease < 2x timeout -> INVALID_ARGS
    with pytest.raises(HostError) as exc4:
        room_host.start(room, "jarvis", "x", run_id=env["run_id"],
                        envelope_fields=fields, worker_argv=argv, path=str(proj),
                        ctx=env["jarvis"], lease_seconds=10, harness_timeout=20)
    assert exc4.value.code == "INVALID_ARGS"
    # actor mismatch -> IDENTITY_MISMATCH
    seshat = PermissionContext(agent_id="seshat", role="executor")
    with pytest.raises(HostError) as exc5:
        room_host.start(room, "jarvis", "x", run_id=env["run_id"],
                        envelope_fields=fields, worker_argv=argv, path=str(proj), ctx=seshat)
    assert exc5.value.code == "IDENTITY_MISMATCH"


def test_start_spawns_worker_with_isolated_env(env, monkeypatch) -> None:
    proj, room, ses = env["proj"], env["room"], env["ses"]
    marker = env["marker"]
    monkeypatch.setenv("FAKE_MARKER", str(marker))
    out = room_host.start(
        room, "jarvis", "stub-harness",
        run_id=env["run_id"],
        envelope_fields=_envelope("jarvis", ses, room, env["run_id"]),
        worker_argv=env["argv"],
        path=str(proj), ctx=env["jarvis"],
        lease_seconds=600, harness_timeout=30,
    )
    try:
        assert out["state"] == "active"
        assert "pid" not in out and "worker_pid" not in out
        assert _wait(marker.exists, 4.0), "worker stub did not write env marker"
        env_payload = json.loads(marker.read_text(encoding="utf-8"))
        # F-01: delegate identity/role, fresh execution key — never governor's
        assert env_payload["ARQUX_AGENT_ID"].casefold() == "jarvis"
        assert env_payload["ARQUX_AGENT_ROLE"] == "executor"
        assert env_payload["ARQUX_EXECUTION_KEY"]
        assert env_payload["ARQUX_EXECUTION_KEY"] != os.environ.get("ARQUX_EXECUTION_KEY")
        assert env_payload["ARQUX_ROOM_REF"] == room
        assert env_payload["ARQUX_RUN_ID"] == env["run_id"]
        assert env_payload["ARQUX_SESSION_REF"] == ses
        # envelope delivered as file payload (never inline): readable, 0600
        env_file = Path(env_payload["ARQUX_ENVELOPE_PATH"])
        assert env_file.exists() and "jarvis" in env_file.read_text(encoding="utf-8")
        assert oct(env_file.stat().st_mode)[-3:] == "600"
        import hashlib
        assert hashlib.sha256(env_file.read_bytes()).hexdigest() == env_payload["ARQUX_ENVELOPE_SHA256"]
        # permissions: dir 0700, state/log 0600
        state_dir = proj / ".arqux" / "room-hosts"
        assert oct(state_dir.stat().st_mode)[-3:] == "700"
        state_file = state_dir / f"jarvis.{room}.state"
        assert oct(state_file.stat().st_mode)[-3:] == "600"
    finally:
        room_host.stop(room, "jarvis", run_id=env["run_id"], path=str(proj), ctx=env["jarvis"])


def test_start_incomplete_envelope_rejected(env) -> None:
    with pytest.raises(DelegationError) as exc:
        room_host.start(
            env["room"], "jarvis", "x", run_id=env["run_id"],
            envelope_fields={"agent_id": "jarvis"}, worker_argv=env["argv"],
            path=str(env["proj"]), ctx=env["jarvis"],
        )
    assert exc.value.code == "DELEGATION_ENVELOPE_INCOMPLETE"
    assert not (env["proj"] / ".arqux" / "room-hosts" / f"jarvis.{env['room']}.state").exists()


def test_status_never_exposes_pid_or_paths(env, monkeypatch) -> None:
    monkeypatch.setenv("FAKE_MARKER", str(env["marker"]))
    room_host.start(
        env["room"], "jarvis", "stub", run_id=env["run_id"],
        envelope_fields=_envelope("jarvis", env["ses"], env["room"], env["run_id"]),
        worker_argv=env["argv"], path=str(env["proj"]), ctx=env["jarvis"],
        lease_seconds=600, harness_timeout=30,
    )
    try:
        out = room_host.status(env["room"], "jarvis", path=str(env["proj"]))
        blob = json.dumps(out)
        assert "pid" not in blob
        assert str(env["proj"]) not in blob
        assert out["state"] in ("active", "starting")
    finally:
        room_host.stop(env["room"], "jarvis", run_id=env["run_id"], path=str(env["proj"]), ctx=env["jarvis"])


def test_stop_terminates_and_reports_residual(env, monkeypatch) -> None:
    from arqux.handlers.coordination import run_activate

    # a real worker activates its RUN on start; the stub does not — activate it
    # so the residual report exercises the live-lease path.
    activated = run_activate(env["run_id"], lease_seconds=600, path=str(env["proj"]), ctx=env["jarvis"])
    assert activated.profile == "OUT-WORK", activated
    monkeypatch.setenv("FAKE_MARKER", str(env["marker"]))
    room_host.start(
        env["room"], "jarvis", "stub", run_id=env["run_id"],
        envelope_fields=_envelope("jarvis", env["ses"], env["room"], env["run_id"]),
        worker_argv=env["argv"], path=str(env["proj"]), ctx=env["jarvis"],
        lease_seconds=600, harness_timeout=30,
    )
    out = room_host.stop(env["room"], "jarvis", run_id=env["run_id"], path=str(env["proj"]), ctx=env["jarvis"])
    assert out["state"] == "stopped"
    assert out["terminated"] in ("terminated", "killed", "not_running")
    residual = out.get("run_residual") or {}
    assert residual.get("run_id") == env["run_id"]
    assert residual.get("lease_until")
    # state persists honestly after stop
    st = room_host.status(env["room"], "jarvis", path=str(env["proj"]))
    assert st["state"] == "stopped"


# --------------------------------------------------------------------------
# worker-en-vivo (codes produced by the worker, surfaced via host state)


def test_dead_worker_surfaces_degraded(env, monkeypatch) -> None:
    """Worker stub that exits immediately -> status degrades (worker death
    between start and status is detected by liveness)."""
    quick = env["proj"] / "dead_worker.py"
    quick.write_text("import sys; sys.exit(2)\n", encoding="utf-8")
    monkeypatch.setenv("FAKE_MARKER", str(env["marker"]))
    room_host.start(
        env["room"], "jarvis", "stub", run_id=env["run_id"],
        envelope_fields=_envelope("jarvis", env["ses"], env["room"], env["run_id"]),
        worker_argv=[sys.executable, str(quick)],
        path=str(env["proj"]), ctx=env["jarvis"],
        lease_seconds=600, harness_timeout=30,
    )
    assert _wait(lambda: room_host.status(env["room"], "jarvis", path=str(env["proj"]))["state"] == "degraded", 4.0)
    room_host.stop(env["room"], "jarvis", run_id=env["run_id"], path=str(env["proj"]), ctx=env["jarvis"])


# --------------------------------------------------------------------------
# ciclo de vida


def test_start_is_idempotent_on_active(env, monkeypatch) -> None:
    monkeypatch.setenv("FAKE_MARKER", str(env["marker"]))
    room_host.start(
        env["room"], "jarvis", "stub", run_id=env["run_id"],
        envelope_fields=_envelope("jarvis", env["ses"], env["room"], env["run_id"]),
        worker_argv=env["argv"], path=str(env["proj"]), ctx=env["jarvis"],
        lease_seconds=600, harness_timeout=30,
    )
    try:
        second = room_host.start(
            env["room"], "jarvis", "stub", run_id=env["run_id"],
            envelope_fields=_envelope("jarvis", env["ses"], env["room"], env["run_id"]),
            worker_argv=env["argv"], path=str(env["proj"]), ctx=env["jarvis"],
            lease_seconds=600, harness_timeout=30,
        )
        assert second.get("already_active") is True
        # exactly one state file, one live pid recorded internally
        states = list((env["proj"] / ".arqux" / "room-hosts").glob("*.state"))
        assert len(states) == 1
    finally:
        room_host.stop(env["room"], "jarvis", run_id=env["run_id"], path=str(env["proj"]), ctx=env["jarvis"])


def test_orphaned_starting_state_degrades_cleanly(env) -> None:
    state_dir = env["proj"] / ".arqux" / "room-hosts"
    state_dir.mkdir(parents=True, exist_ok=True)
    stale = state_dir / f"jarvis.{env['room']}.state"
    stale.write_text(
        json.dumps(
            {
                "room_id": env["room"],
                "identity": "jarvis",
                "run_id": env["run_id"],
                "session_id": env["ses"],
                "state": "starting",
                "started_at": "2000-01-01T00:00:00Z",
                "pid": 999999999,
            }
        ),
        encoding="utf-8",
    )
    out = room_host.status(env["room"], "jarvis", path=str(env["proj"]))
    assert out["state"] == "degraded"


def test_corrupt_state_and_missing_host(env) -> None:
    with pytest.raises(HostError) as exc:
        room_host.status(env["room"], "jarvis", path=str(env["proj"]))
    assert exc.value.code == "ROOM_HOST_NOT_FOUND"
    state_dir = env["proj"] / ".arqux" / "room-hosts"
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / f"jarvis.{env['room']}.state").write_text("{not-json", encoding="utf-8")
    with pytest.raises(HostError) as exc2:
        room_host.status(env["room"], "jarvis", path=str(env["proj"]))
    assert exc2.value.code == "ROOM_HOST_STATE_CORRUPT"
    with pytest.raises(HostError) as exc3:
        room_host.collect("ROOMZZZ", "jarvis", path=str(env["proj"]), ctx=env["jarvis"])
    assert exc3.value.code == "ROOM_HOST_NOT_FOUND"


def test_collect_summarizes_room(env, monkeypatch) -> None:
    monkeypatch.setenv("FAKE_MARKER", str(env["marker"]))
    room_host.start(
        env["room"], "jarvis", "stub", run_id=env["run_id"],
        envelope_fields=_envelope("jarvis", env["ses"], env["room"], env["run_id"]),
        worker_argv=env["argv"], path=str(env["proj"]), ctx=env["jarvis"],
        lease_seconds=600, harness_timeout=30,
    )
    try:
        out = room_host.collect(env["room"], "jarvis", path=str(env["proj"]), ctx=env["jarvis"])
        assert out["room_id"] == env["room"]
        assert "messages_total" in out and "cursor_seq" in out
        assert "pid" not in json.dumps(out)
    finally:
        room_host.stop(env["room"], "jarvis", run_id=env["run_id"], path=str(env["proj"]), ctx=env["jarvis"])


# --------------------------------------------------------------------------
# static search (case 14): no forbidden calls in the host module


def test_host_has_no_forbidden_calls() -> None:
    source = (Path(__file__).resolve().parent.parent / "src" / "arqux" / "room_host.py").read_text(encoding="utf-8")
    for forbidden in ("shell=True", "run_create(", "room_create(", "room_set_mode(", "run_recover(", "room_close(", "run_release(", "identity_switch("):
        assert forbidden not in source, f"forbidden call found: {forbidden}"
    assert "--role" not in source


def test_indicators_reports_room_hosts(env, monkeypatch) -> None:
    from arqux.handlers.indicators import coordination

    monkeypatch.setenv("FAKE_MARKER", str(env["marker"]))
    room_host.start(
        env["room"], "jarvis", "stub", run_id=env["run_id"],
        envelope_fields=_envelope("jarvis", env["ses"], env["room"], env["run_id"]),
        worker_argv=env["argv"], path=str(env["proj"]), ctx=env["jarvis"],
        lease_seconds=600, harness_timeout=30,
    )
    try:
        out = coordination(path=str(env["proj"]))
        fields = dict(getattr(out, "fields", {}) or {})
        assert "room_hosts" in fields
        hosts = fields["room_hosts"]["hosts"]
        assert any(h.get("identity") == "jarvis" and h.get("room_id") == env["room"] for h in hosts)
        assert "pid" not in json.dumps(hosts)
        # existing keys intact
        for key in ("assignments", "runs", "rooms", "adapters", "sessions", "attention"):
            assert key in fields
    finally:
        room_host.stop(env["room"], "jarvis", run_id=env["run_id"], path=str(env["proj"]), ctx=env["jarvis"])
