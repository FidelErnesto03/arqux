"""Runtime reload + freshness handlers (CYCLE-26 / BLP-001).

Covers the handler contract & permissions (T-1.1) and grows with the
reload engine/state tests (T-2.x / T-3.1).
"""

from __future__ import annotations

import pytest

from arqux.handlers import REGISTRY
from arqux.handlers.handler import _tier_of
from arqux.permissions import (
    GOVERNOR_ONLY,
    MUTATING_HANDLERS,
    ROLE_AUDITOR,
    ROLE_EXECUTOR,
    ROLE_GOVERNOR,
    PermissionContext,
    PermissionDenied,
)


def test_runtime_handlers_registered() -> None:
    assert "server.info" in REGISTRY
    assert "server.reload" in REGISTRY
    assert REGISTRY["server.info"].fn.__name__ == "server_info"
    assert REGISTRY["server.reload"].fn.__name__ == "server_reload"


def test_runtime_handler_tiers() -> None:
    assert _tier_of("server.info") == "NANO"
    assert _tier_of("server.reload") == "LITE"


def test_server_reload_is_governor_only_and_mutating() -> None:
    assert "server.reload" in GOVERNOR_ONLY
    assert "server.reload" in MUTATING_HANDLERS

    for role in (ROLE_EXECUTOR, ROLE_AUDITOR):
        ctx = PermissionContext(agent_id="probe", role=role)
        with pytest.raises(PermissionDenied):
            ctx.check("server.reload")

    PermissionContext(agent_id="alfred", role=ROLE_GOVERNOR).check("server.reload")


def test_server_info_is_read_only_for_every_role() -> None:
    assert "server.info" not in MUTATING_HANDLERS
    assert "server.info" not in GOVERNOR_ONLY
    for role in (ROLE_GOVERNOR, ROLE_EXECUTOR, ROLE_AUDITOR):
        PermissionContext(agent_id="probe", role=role).check("server.info")


def test_build_server_dispatch_is_rebindable_in_place() -> None:
    from arqux.server import _LIVE_DISPATCH, build_server, rebind_dispatch

    build_server()
    handlers = _LIVE_DISPATCH["handlers"]
    safe_to_dotted = _LIVE_DISPATCH["safe_to_dotted"]
    tools = _LIVE_DISPATCH["tools"]
    out = rebind_dispatch()
    assert out["handlers"] == len(REGISTRY)
    assert out["tools"] == len(REGISTRY)
    assert _LIVE_DISPATCH["handlers"] is handlers
    assert _LIVE_DISPATCH["safe_to_dotted"] is safe_to_dotted
    assert _LIVE_DISPATCH["tools"] is tools
    assert len(tools) == len(REGISTRY)
    assert handlers["server_info"] is handlers["server.info"]


def test_runtime_state_snapshot_tracks_source_changes(tmp_path) -> None:
    from arqux import runtime_state

    root = tmp_path / "pkg"
    root.mkdir()
    (root / "a.py").write_text("A = 1\n", encoding="utf-8")
    snap1 = runtime_state.snapshot(root)
    (root / "b.py").write_text("B = 2\n", encoding="utf-8")
    snap2 = runtime_state.snapshot(root)
    assert snap1["files"] == 1
    assert snap2["files"] == 2
    assert snap1["fingerprint"] != snap2["fingerprint"]
    (root / "a.py").write_text("A = 12345  # changed body\n", encoding="utf-8")
    snap3 = runtime_state.snapshot(root)
    assert snap3["fingerprint"] != snap2["fingerprint"]
    assert snap3["source"] == str(root.resolve())


def test_reload_package_reimports_changed_source(tmp_path, monkeypatch) -> None:
    import importlib
    import sys

    name = "arqux_synth_reload_pkg"
    pkg = tmp_path / name
    pkg.mkdir()
    (pkg / "__init__.py").write_text("from . import mod\n", encoding="utf-8")
    mod = pkg / "mod.py"
    mod.write_text("VALUE = 1\n", encoding="utf-8")
    for key in [k for k in sys.modules if k == name or k.startswith(name + ".")]:
        sys.modules.pop(key, None)
    monkeypatch.syspath_prepend(str(tmp_path))
    try:
        first = importlib.import_module(f"{name}.mod")
        assert first.VALUE == 1
        from arqux.runtime_reload import reload_package

        count = reload_package(name)
        assert count >= 2
        fresh = importlib.import_module(f"{name}.mod")
        assert fresh is not first
        assert fresh.VALUE == 1
        mod.write_text("VALUE = 2  # changed body, longer text\n", encoding="utf-8")
        reload_package(name)
        changed = importlib.import_module(f"{name}.mod")
        assert changed is not fresh
        assert changed.VALUE == 2
    finally:
        for key in [k for k in sys.modules if k == name or k.startswith(name + ".")]:
            sys.modules.pop(key, None)


def test_reload_runtime_real_process_preserves_shell_key_and_rolls_back() -> None:
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    script = r"""
import arqux.handlers as h
import arqux.server as shell
from arqux import execution
from arqux import runtime_reload as rr

srv = shell.build_server()
key = execution.authoritative_execution_key()
tools_before = shell._LIVE_DISPATCH["tools"]
n_before = len(tools_before)
res = rr.reload_runtime()
import arqux.handlers as h2
import arqux.execution as e2
assert h2.REGISTRY is not h.REGISTRY
assert shell._LIVE_DISPATCH["tools"] is tools_before
assert len(tools_before) == n_before
assert e2.authoritative_execution_key() == key
assert res["modules_reloaded"] > 0
assert res["changed"] is False

orig = shell.rebind_dispatch
calls = {"n": 0}
def boom():
    calls["n"] += 1
    if calls["n"] == 1:
        raise RuntimeError("injected rebind failure")
    return orig()
shell.rebind_dispatch = boom
try:
    rr.reload_runtime()
    raise AssertionError("expected ReloadError")
except rr.ReloadError as exc:
    assert exc.rollback_ok is True
shell.rebind_dispatch = orig
import arqux.handlers as h3
assert h3.REGISTRY is h2.REGISTRY
assert len(shell._LIVE_DISPATCH["tools"]) == n_before
assert "server_info" in shell._LIVE_DISPATCH["handlers"]
assert "server.reload" in shell._LIVE_DISPATCH["handlers"]
out = h3.REGISTRY["server.info"].fn()
assert out.to_text().startswith("OUT-WORK")
print("RELOAD_OK")
"""
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=root,
        text=True,
        capture_output=True,
        timeout=90,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "RELOAD_OK" in proc.stdout


def _fake_reload_result() -> dict:
    return {
        "version": "9.9.9",
        "source": "/tmp/fake/arqux",
        "fingerprint_before": "a" * 64,
        "fingerprint_after": "b" * 64,
        "modules_reloaded": 3,
        "changed": True,
        "rebind": {"handlers": 181, "tools": 181},
    }


def test_server_info_reports_code_stale_when_disk_differs() -> None:
    from arqux import runtime_state
    from arqux.handlers.runtime import server_info

    real = runtime_state.snapshot()
    stale_loaded = dict(real)
    stale_loaded["fingerprint"] = "0" * 64
    try:
        runtime_state.set_loaded(stale_loaded)
        out = server_info()
        assert out.fields["primed"] is True
        assert out.fields["stale"] is True
        assert out.fields["fingerprint_loaded"] == "0" * 64
        assert out.fields["fingerprint_disk"] == real["fingerprint"]
        assert any("CODE_STALE" in w for w in out.fields["warnings"])

        runtime_state.set_loaded(real)
        fresh = server_info()
        assert fresh.fields["primed"] is True
        assert fresh.fields["stale"] is False
        assert fresh.fields["warnings"] == []
    finally:
        runtime_state.set_loaded(real)


def test_server_info_unprimed_does_not_report_fresh() -> None:
    """BLP-010: without a loaded snapshot the state is unknown, not fresh."""
    from arqux import runtime_state
    from arqux.handlers.runtime import server_info

    saved = runtime_state.loaded_snapshot()
    try:
        runtime_state.set_loaded({})
        out = server_info()
        assert out.fields["primed"] is False
        assert out.fields["stale"] is None
        assert any("CODE_STATE_UNPRIMED" in w for w in out.fields["warnings"])
        assert not any("CODE_STALE" in w for w in out.fields["warnings"])
        # Read-only: reporting the unknown state never primes the snapshot.
        assert runtime_state.loaded_snapshot() == {}
    finally:
        runtime_state.set_loaded(saved)


def test_server_reload_records_runtime_reload_pulse(tmp_path, monkeypatch) -> None:
    import arqux.pulse as pulse
    import arqux.runtime_reload as reload_mod
    from arqux.handlers import runtime as runtime_handlers
    from arqux.permissions import ROLE_GOVERNOR, PermissionContext

    project = tmp_path / "PROJ"
    (project / ".arqux").mkdir(parents=True)
    (project / ".arqux" / "brain.cortex").write_text("", encoding="utf-8")
    monkeypatch.setattr(reload_mod, "reload_runtime", lambda path=None, ctx=None: _fake_reload_result())
    captured: dict = {}

    def fake_pulse(project_root, **kwargs):
        captured["root"] = project_root
        captured.update(kwargs)
        return "E-999"

    monkeypatch.setattr(pulse, "record_pulse", fake_pulse)
    ctx = PermissionContext(agent_id="alfred", role=ROLE_GOVERNOR)
    out = runtime_handlers.server_reload(path=str(project), ctx=ctx)
    assert out.profile == "OUT-WORK"
    assert out.fields["pulse_event"] == "E-999"
    assert out.fields["warnings"] == []
    assert captured["root"] == project
    assert captured["kind"] == "runtime_reload"
    assert captured["task_id"] == "-"
    assert captured["agent"] == "alfred"
    assert "fingerprint" in captured["payload"]


def test_server_reload_warns_when_pulse_project_unresolvable(tmp_path, monkeypatch) -> None:
    import arqux.pulse as pulse
    import arqux.runtime_reload as reload_mod
    from arqux.cortex_out import CortexOUT
    from arqux.handlers import runtime as runtime_handlers
    from arqux.handlers import session_context
    from arqux.permissions import ROLE_GOVERNOR, PermissionContext

    monkeypatch.setattr(reload_mod, "reload_runtime", lambda path=None, ctx=None: _fake_reload_result())
    monkeypatch.setattr(
        session_context,
        "context_get",
        lambda path=None, ctx=None: CortexOUT.error("no context set", code="NOT_FOUND"),
    )
    monkeypatch.setattr(pulse, "record_pulse", lambda *a, **k: "unexpected")
    ctx = PermissionContext(agent_id="alfred", role=ROLE_GOVERNOR)
    out = runtime_handlers.server_reload(path=str(tmp_path), ctx=ctx)
    assert out.profile == "OUT-WORK"
    assert out.fields["pulse_event"] == ""
    assert any("PULSE_NOT_RECORDED" in w for w in out.fields["warnings"])


def test_server_reload_reports_reload_failed_after_rollback(tmp_path, monkeypatch) -> None:
    import arqux.runtime_reload as reload_mod
    from arqux.handlers import runtime as runtime_handlers
    from arqux.permissions import ROLE_GOVERNOR, PermissionContext

    def explode(path=None, ctx=None):
        raise reload_mod.ReloadError("boom", before_fingerprint="f" * 64, rollback_ok=True)

    monkeypatch.setattr(reload_mod, "reload_runtime", explode)
    ctx = PermissionContext(agent_id="alfred", role=ROLE_GOVERNOR)
    out = runtime_handlers.server_reload(path=str(tmp_path), ctx=ctx)
    assert out.profile == "OUT-ERROR"
    assert out.fields["code"] == "RELOAD_FAILED"
    assert out.fields["rollback"] is True


def test_reload_preserves_execution_binding_for_sibling_asyncio_tasks() -> None:
    """The reloaded runtime must keep the execution ContextVar for later requests."""
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    script = r"""
import asyncio
import importlib

import arqux.server as shell
from arqux import execution
from arqux import runtime_reload as rr


async def _reload():
    rr.reload_runtime()


async def _sibling_request_key():
    fresh = importlib.import_module("arqux.execution")
    return fresh.authoritative_execution_key()


async def main():
    shell.build_server()
    key = execution.authoritative_execution_key()
    assert key, "build_server must bind an execution key"
    await asyncio.create_task(_reload())
    got = await asyncio.create_task(_sibling_request_key())
    assert got == key, f"execution key lost after reload: {got!r} != {key!r}"
    print("OK sibling execution key preserved")


asyncio.run(main())
"""
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(root),
        capture_output=True,
        text=True,
        timeout=90,
    )
    assert proc.returncode == 0, proc.stderr
    assert "OK sibling execution key preserved" in proc.stdout
