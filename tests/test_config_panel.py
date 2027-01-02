"""BLP-024 T-5.1 — runtime configuration panel (serve-ui).

Reads go through the /api/config_list allowlist; writes through the explicit
/api/config_set route (token + same-site + config.set server-side). Locked
parameters never take this surface.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

from arqux.serve_ui import READ_ALLOWLIST

from .test_c1b_serve_ui import _get, _serve_in_thread, _workspace


def _post(port: int, route: str, body: dict, token: str | None = "tok"):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{route}",
        data=json.dumps(body).encode(),
        method="POST",
    )
    req.add_header("Content-Type", "application/json")
    if token is not None:
        req.add_header("X-Arqux-Token", token)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def test_config_list_is_exposed_read_only(tmp_path, monkeypatch):
    assert READ_ALLOWLIST["config_list"] == "config.list"
    assert READ_ALLOWLIST["config_get"] == "config.get"
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    code, body = _get(port, "/api/config_list")
    assert code == 200 and body["ok"] is True
    data = body["data"]
    assert data["count"] == len(data["params"])
    names = {row["name"] for row in data["params"]}
    assert "identity.max_bytes" in names
    assert "security.max_clock_skew_s" in names
    locked = next(row for row in data["params"] if row["name"] == "security.max_clock_skew_s")
    assert locked["locked"] is True and locked["editable"] is False


def test_standalone_config_page_is_retired(tmp_path, monkeypatch):
    """T-6.1: the panel lives inside Ajustes; the standalone page is gone."""
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    code, _body = _get(port, "/config.html")
    assert code == 404


def test_config_set_requires_token(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    code, body = _post(port, "/api/config_set", {"name": "identity.max_bytes", "value": 20000}, token=None)
    assert code == 401


def test_config_set_writes_editable_parameter(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    code, body = _post(port, "/api/config_set", {"name": "identity.max_bytes", "value": 20000})
    assert code == 200 and body["ok"] is True
    live = ws / ".arqux" / "config.cortex"
    assert live.is_file()
    assert 'value:20000' in live.read_text(encoding="utf-8")
    # The read surface reflects the override immediately (hot reload).
    code, body = _get(port, "/api/config_get?name=identity.max_bytes")
    assert code == 200
    assert body["data"]["value"] == 20000
    assert body["data"]["origin"] == "file"


def test_config_set_reset_clears_override(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    code, _ = _post(port, "/api/config_set", {"name": "identity.max_bytes", "value": 20000})
    assert code == 200
    code, body = _post(port, "/api/config_set", {"name": "identity.max_bytes", "reset": True})
    assert code == 200 and body["ok"] is True
    code, body = _get(port, "/api/config_get?name=identity.max_bytes")
    assert code == 200
    assert body["data"]["value"] == 12288
    assert body["data"]["origin"] == "default"


def test_config_set_rejects_locked_parameter(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    code, body = _post(port, "/api/config_set", {"name": "security.max_clock_skew_s", "value": 600})
    assert code == 400
    assert "locked" in body["detail"]


def test_config_set_rejects_unknown_and_invalid_values(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    code, body = _post(port, "/api/config_set", {"name": "identity.nope", "value": 1})
    assert code == 400 and "unknown" in body["detail"]
    # Below the schema minimum -> handler rejects the write.
    code, body = _post(port, "/api/config_set", {"name": "identity.max_bytes", "value": 10})
    assert code == 400
    assert not (ws / ".arqux" / "config.cortex").exists()


def test_config_set_requires_value_or_reset(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    code, body = _post(port, "/api/config_set", {"name": "identity.max_bytes"})
    assert code == 400 and "value" in body["detail"]

def test_locked_rows_render_a_copyable_next_step():
    """BLP-025 T-2.1/T-6.1: locked parameters expose the exact approval command."""
    app = (Path(__file__).resolve().parents[1] / "src" / "arqux" / "ui" / "static" / "src" / "v5" / "app.mjs").read_text(encoding="utf-8")
    assert "function configCommand(row)" in app
    assert 'config.set(name="' in app
    assert "review=true" in app
    assert "data-cfg-copy=" in app
    assert "handler.how_to(topic='configuracion')" in app
    assert "navigator.clipboard.writeText" in app
    # The locked branch renders the copy hint, never a save button.
    start = app.index("const editor=editable")
    end = app.index("return `<div class=\"cfg-detail\">", start)
    branch = app[start:end]
    locked_branch = branch.split(":", 1)[1]
    assert "data-cfg-copy" in locked_branch
    assert "data-cfg-save" not in locked_branch


def test_config_panel_uses_master_detail():
    """BLP-025 T-7.1: search + domain filter + overrides toggle + list/detail."""
    app = (Path(__file__).resolve().parents[1] / "src" / "arqux" / "ui" / "static" / "src" / "v5" / "app.mjs").read_text(encoding="utf-8")
    start = app.index("function configSettings(){")
    end = app.index("function ajustes(){", start)
    section = app[start:end]
    assert "knowledge-explorer" in section
    assert 'id="cfgQ"' in section
    assert "data-cfg-domain" in section
    assert "data-cfg-only" in section
    assert "data-cfg-sel=" in section
    assert "cur().cfgOverrides" in section
    # The list never renders the editor inline: editing lives in the detail pane.
    assert "cfgInput(p)" in app
    assert "cfgDetail(" in app
