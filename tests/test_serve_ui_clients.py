"""Supervised UI portal: stdio client registry, heartbeat and shutdown grace."""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from pathlib import Path

import pytest

from arqux import serve_ui
from arqux.constants import ARQUX_VERSION


def _workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch | None = None) -> Path:
    (tmp_path / ".arqux").mkdir(parents=True)
    (tmp_path / ".arqux" / "meta-brain.cortex").write_text("$0\n", encoding="utf-8")
    if monkeypatch is not None:
        monkeypatch.chdir(tmp_path)
    return tmp_path


def test_packaged_ui_v07_is_resolved(tmp_path, monkeypatch):
    """The Workbench UI ships with the wheel and is the default static root."""
    monkeypatch.delenv("ARQUX_UI_STATIC", raising=False)

    root = serve_ui._resolve_static(tmp_path, None)

    assert (root / "index.html").is_file()
    metadata = json.loads((root / "UI-VERSION.json").read_text(encoding="utf-8"))
    # BLP-008: packaged UI is 0.9.0 (V9). Assert the manifest shape and the
    # real package version — never a hardcoded literal that goes stale.
    assert metadata["ui_version"].startswith("0.")
    assert metadata["framework_version"] == ARQUX_VERSION


def test_workspace_dist_is_not_served_by_default(tmp_path, monkeypatch):
    """A project dist/ must not receive the portal cookie/token."""
    monkeypatch.delenv("ARQUX_UI_STATIC", raising=False)
    foreign = tmp_path / "dist"
    foreign.mkdir()
    (foreign / "index.html").write_text("FOREIGN DIST", encoding="utf-8")

    root = serve_ui._resolve_static(tmp_path, None)

    assert root != foreign
    assert "FOREIGN DIST" not in (root / "index.html").read_text(encoding="utf-8")


def test_rotate_workspace_token_changes_value(tmp_path, monkeypatch):
    monkeypatch.delenv("ARQUX_UI_STATIC", raising=False)
    (tmp_path / ".arqux").mkdir()
    first = serve_ui._workspace_token(tmp_path)
    second = serve_ui.rotate_workspace_token(tmp_path)
    assert first != second
    if os.name == "posix":
        assert (tmp_path / ".arqux" / "serve.token").stat().st_mode & 0o777 == 0o600


def test_client_lease_registers_heartbeat_and_unregisters(tmp_path):
    ws = _workspace(tmp_path)
    lease = serve_ui.ClientLease(ws, heartbeat=0.05).start()
    try:
        files = list(serve_ui._clients_dir(ws).glob("*.json"))
        assert len(files) == 1
        live = serve_ui.live_clients(ws)
        assert [int(item["pid"]) for item in live] == [os.getpid()]
        first = (serve_ui._clients_dir(ws) / f"{os.getpid()}.json").read_text()
        time.sleep(0.12)
        second = (serve_ui._clients_dir(ws) / f"{os.getpid()}.json").read_text()
        assert json.loads(second)["hb"] >= json.loads(first)["hb"]
    finally:
        lease.stop()
    time.sleep(0.07)
    assert serve_ui.live_clients(ws) == []


def test_stale_and_dead_clients_are_ignored_and_pruned(tmp_path):
    ws = _workspace(tmp_path)
    directory = serve_ui._clients_dir(ws)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "stale.json").write_text(
        json.dumps({"pid": os.getpid(), "hb": time.time() - 999}), encoding="utf-8"
    )
    (directory / "dead.json").write_text(
        json.dumps({"pid": 999_999, "hb": time.time()}), encoding="utf-8"
    )
    assert serve_ui.live_clients(ws) == []
    assert serve_ui.live_clients(ws, prune=True) == []
    assert list(directory.glob("*.json")) == []


def test_ensure_registers_client_and_skips_spawn_when_portal_is_live(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    (ws / ".arqux" / "serve.lock").write_text(
        json.dumps({"pid": os.getpid(), "port": 43100, "hb": time.time()}),
        encoding="utf-8",
    )
    spawned: list[object] = []

    def fake_popen(*args, **kwargs):  # pragma: no cover - must not be called
        spawned.append((args, kwargs))
        raise AssertionError("must not spawn a second portal")

    monkeypatch.setattr("subprocess.Popen", fake_popen)
    result = serve_ui.ensure_ui_portal(path=str(ws))
    try:
        assert result["started"] is False
        assert result["reason"] == "already-running"
        assert result["lease"] is not None
        assert spawned == []
    finally:
        result["lease"].stop()


def test_ensure_spawns_detached_supervised_portal(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    static = ws / "dist"
    static.mkdir(parents=True)
    (static / "index.html").write_text("<h1>UI</h1>", encoding="utf-8")
    captured: dict = {}

    class FakeProc:
        pid = 4242

    def fake_popen(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["kwargs"] = kwargs
        return FakeProc()

    monkeypatch.setattr("subprocess.Popen", fake_popen)
    result = serve_ui.ensure_ui_portal(path=str(ws))
    try:
        assert result["started"] is True
        assert result["pid"] == 4242
        assert "--watch-clients" in captured["cmd"]
        if os.name == "nt":
            assert captured["kwargs"]["creationflags"] & getattr(subprocess, "DETACHED_PROCESS", 0)
        else:
            assert captured["kwargs"]["start_new_session"] is True
        assert captured["kwargs"]["stdin"] is not None
        assert serve_ui.live_clients(ws), "client must be registered before spawn"
    finally:
        result["lease"].stop()


def test_supervised_portal_exits_after_grace_without_clients(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    static = ws / "dist"
    static.mkdir()
    (static / "index.html").write_text("<h1>UI</h1>", encoding="utf-8")
    outcome: dict = {}

    def run() -> None:
        outcome["code"] = serve_ui.run_ui_server(
            path=str(ws),
            static=str(static),
            port=0,
            token="tok",
            watch_clients=True,
            client_grace=0.2,
        )

    worker = threading.Thread(target=run, daemon=True)
    started = time.time()
    worker.start()
    worker.join(timeout=8)
    assert not worker.is_alive(), "watchdog did not stop the portal"
    assert outcome.get("code") == 0
    assert time.time() - started < 8
    assert not (ws / ".arqux" / "serve.lock").exists()


def test_mcp_autostart_opt_out_and_delegation(monkeypatch):
    from arqux import server

    calls: list[dict] = []
    monkeypatch.setattr(serve_ui, "ensure_ui_portal", lambda **kwargs: calls.append(kwargs) or {})
    monkeypatch.setenv("ARQUX_UI_AUTOSTART", "0")
    server._maybe_start_ui_portal()
    assert calls == []
    monkeypatch.setenv("ARQUX_UI_AUTOSTART", "1")
    server._maybe_start_ui_portal()
    assert calls == [{}]


def test_ensure_unsupervised_omits_watch_clients(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    static = ws / "dist"
    static.mkdir(parents=True)
    (static / "index.html").write_text("<h1>UI</h1>", encoding="utf-8")
    captured: dict = {}

    class FakeProc:
        pid = 5151

    def fake_popen(cmd, **kwargs):
        captured["cmd"] = cmd
        return FakeProc()

    monkeypatch.setattr("subprocess.Popen", fake_popen)
    result = serve_ui.ensure_ui_portal(path=str(ws), supervised=False)
    try:
        assert result["started"] is True
        assert "--watch-clients" not in captured["cmd"]
    finally:
        result["lease"].stop()


def test_serve_url_is_published_and_resolved(tmp_path):
    ws = _workspace(tmp_path)
    (ws / ".arqux" / "serve.lock").write_text(
        json.dumps({"pid": os.getpid(), "port": 45321, "hb": time.time()}), encoding="utf-8"
    )
    assert serve_ui.write_serve_url(ws, 45321) == "http://127.0.0.1:45321/"
    assert serve_ui.serve_url_path(ws).read_text().strip() == "http://127.0.0.1:45321/"
    assert serve_ui.portal_url(ws) == "http://127.0.0.1:45321/"
    landing = ws / "Portal ArqUX.html"
    landing.write_text("<html>old</html>", encoding="utf-8")
    serve_ui.write_serve_url(ws, 45454)
    assert "45454" in landing.read_text()
    serve_ui.serve_url_path(ws).unlink()
    assert serve_ui.portal_url(ws) == "http://127.0.0.1:45321/"
