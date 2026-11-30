"""Immutable arqux:// entry point and portable portal shortcuts."""

from __future__ import annotations

from pathlib import Path

from arqux import portal_link


def _linux(monkeypatch, tmp_path):
    monkeypatch.setattr(portal_link.platform, "system", lambda: "Linux")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.delenv("ARQUX_UI_LAUNCHER", raising=False)
    monkeypatch.setattr(portal_link.shutil, "which", lambda name: None)
    monkeypatch.setattr(portal_link, "_LAUNCHER", None)
    monkeypatch.setattr(
        portal_link.subprocess,
        "run",
        lambda *a, **k: type("P", (), {"returncode": 0})(),
    )


def test_linux_scheme_registration_and_uninstall(monkeypatch, tmp_path):
    _linux(monkeypatch, tmp_path)
    result = portal_link.install_scheme(home=tmp_path / "home")
    handler = Path(result["handler"])
    assert result["ok"] and result["registered"]
    body = handler.read_text()
    assert "MimeType=x-scheme-handler/arqux;" in body
    assert "ui --open %u" in body
    removed = portal_link.uninstall_scheme(home=tmp_path / "home")
    assert removed["ok"] and not handler.exists()


def test_portable_shortcuts_never_hardcode_ip_or_port(monkeypatch, tmp_path):
    _linux(monkeypatch, tmp_path)
    ws = tmp_path / "ws"
    ws.mkdir()
    files = portal_link.write_shortcuts(ws, "http://127.0.0.1:43100/", home=tmp_path / "home")
    names = {Path(item).name for item in files}
    assert "Portal ArqUX.html" in names
    assert "Portal ArqUX.desktop" in names
    landing = (ws / "Portal ArqUX.html").read_text()
    assert "arqux://portal" in landing
    assert "http://127.0.0.1:43100/" in landing
    desktop = (ws / "Portal ArqUX.desktop").read_text()
    assert "ui --open %u" in desktop
    assert "43100" not in desktop


def test_cli_ui_prints_resolved_url(monkeypatch, tmp_path):
    from click.testing import CliRunner

    from arqux import serve_ui
    from arqux.cli import main

    ws = tmp_path / "ws"
    (ws / ".arqux").mkdir(parents=True)
    (ws / ".arqux" / "meta-brain.cortex").write_text("$0\n", encoding="utf-8")
    monkeypatch.setattr(serve_ui, "ensure_ui_portal", lambda **kwargs: {"started": False, "reason": "already-running"})
    monkeypatch.setattr(serve_ui, "wait_portal_url", lambda workspace: "http://127.0.0.1:43100/")
    result = CliRunner().invoke(main, ["ui", "--path", str(ws), "--print-only"])
    assert result.exit_code == 0, result.output
    assert "http://127.0.0.1:43100/" in result.output
