"""C1-B serve-ui: embedded read-only portal over the same REGISTRY as stdio.

Covers BLP-007 AC-1..AC-9: single listener (owner lock), MCP==HTTP
equivalence, no mutations (403), isolation, lifecycle, bootstrap token.
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from arqux.serve_ui import READ_ALLOWLIST, ServeLock, _workspace_token, run_ui_server


def _workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / ".arqux").mkdir(parents=True)
    (tmp_path / ".arqux" / "meta-brain.cortex").write_text("$0\n", encoding="utf-8")
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "index.html").write_text("<h1>UI</h1>", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _serve_in_thread(ws: Path, token: str = "tok"):
    result: dict = {}

    def run():
        result["code"] = run_ui_server(path=str(ws), static=str(ws / "dist"), port=0, token=token)

    t = threading.Thread(target=run, daemon=True)
    t.start()
    # Wait for the lock to expose the ephemeral port. The file is created
    # empty by the O_EXCL claim before its JSON body lands — exists() can
    # win over the write, so tolerate a momentary empty/partial file.
    port = None
    for _ in range(100):
        lock_file = ws / ".arqux" / "serve.lock"
        if lock_file.exists():
            try:
                port = json.loads(lock_file.read_text())["port"]
                break
            except (json.JSONDecodeError, KeyError):
                pass
        time.sleep(0.05)
    assert port, "serve.lock/port not published"
    return t, port, result


def _get(port: int, route: str, token: str | None = "tok"):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{route}")
    if token is not None:
        req.add_header("X-Arqux-Token", token)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read() or b"{}") if "api" in route else resp.read()
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def test_portal_bind_does_not_require_fqdn(tmp_path, monkeypatch):
    """Loopback bind must not block on reverse DNS (HTTPServer.getfqdn)."""
    import socket

    ws = _workspace(tmp_path, monkeypatch)
    monkeypatch.setattr(
        socket, "getfqdn",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("getfqdn must not run on bind")),
    )
    _t, port, _ = _serve_in_thread(ws)
    assert port


def test_static_index_served(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    t, port, _ = _serve_in_thread(ws)
    req = urllib.request.Request(f"http://127.0.0.1:{port}/")
    with urllib.request.urlopen(req, timeout=5) as r:
        assert r.status == 200
        assert b"<h1>UI</h1>" in r.read()
        assert "connect-src 'self'" in r.headers.get("Content-Security-Policy", "")


def test_api_requires_token(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    code, body = _get(port, "/api/workspace_status", token=None)
    assert code == 401
    assert body["error"] == "unauthorized"


def test_mcp_stdio_equivalence(tmp_path, monkeypatch):
    """AC-2: /api/<tool> returns the same fields as the stdio REGISTRY path."""
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)

    code, body = _get(port, "/api/workspace_status")
    assert code == 200 and body["ok"] is True
    http_fields = body["data"]

    from arqux.cli import _out_fields
    from arqux.handlers import REGISTRY
    from arqux.permissions import PermissionContext

    ctx = PermissionContext.from_env()
    spec = REGISTRY["workspace.status"]
    stdio_fields = _out_fields(spec.fn(path=str(ws), ctx=ctx))

    for key in ("workspace", "manifest", "meta_brain", "projects_index"):
        assert http_fields.get(key) == stdio_fields.get(key)


def test_writes_and_unknown_get_403(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    # read handler not in allowlist
    code, _ = _get(port, "/api/cortex_checkpoint")
    assert code == 403
    # a mutating handler
    code, _ = _get(port, "/api/blueprint_create")
    assert code == 403
    # A timelog correction is a mutation even when invoked through GET.
    code, _ = _get(port, "/api/timelog_review?block_id=x&authorization_ref=x&changes=%7B%7D&reason=x")
    assert code == 403
    # non-GET always 403
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/workspace_status", data=b"{}", method="POST"
    )
    req.add_header("X-Arqux-Token", "tok")
    with pytest.raises(urllib.error.HTTPError) as ei:
        urllib.request.urlopen(req, timeout=5)
    assert ei.value.code == 403


def test_allowlist_covers_all_spaces(tmp_path, monkeypatch):
    needed = {
        "workspace_status", "project_status", "cycle_list", "handler_list",
        "cortex_read", "blueprint_list", "task_list", "timelog_query",
        "identity_get", "session_status", "loop_list", "identity_contract", "identity_relations",
        "cortex_learn",
    }
    assert needed <= set(READ_ALLOWLIST)


def test_handler_list_dispatch_returns_registry_categories():
    """The portal health page calls /api/handler_list — no path kwarg, raw dict."""
    from arqux.permissions import ROLE_GOVERNOR, PermissionContext
    from arqux.serve_ui import _dispatch

    ctx = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    data = _dispatch("handler_list", {"tier": "FULL"}, "/tmp", ctx)
    assert data.get("_total", 0) > 0
    assert "blueprint" in data  # a module category with count+handlers
    assert isinstance(data["blueprint"], dict) and data["blueprint"]["count"] > 0


def test_allowlist_excludes_mutating_handlers():
    from arqux.permissions import CONDITIONAL_MUTATING, MUTATING_HANDLERS

    exposed = set(READ_ALLOWLIST.values())
    assert exposed.isdisjoint(MUTATING_HANDLERS)
    assert exposed.isdisjoint(CONDITIONAL_MUTATING)


def test_blueprint_absence_http_includes_exact_identity(tmp_path, monkeypatch):
    from arqux.handlers.blueprint import _read

    ws = _workspace(tmp_path, monkeypatch)
    project = ws / "sample"
    gov = project / ".arqux"
    (gov / "cycles" / "CYCLE-01" / "blueprints").mkdir(parents=True)
    monkeypatch.setattr(_read, "_resolve_root", lambda path: gov)
    _t, port, _ = _serve_in_thread(ws)
    code, body = _get(port, "/api/blueprint_read?path=sample&cycle=CYCLE-01&bp_id=BLP-999")
    assert code == 200 and body["ok"] is True
    assert body["data"]["absence_confirmed"] is True
    assert body["data"]["project_scope"] == "sample"
    assert "project_root" not in body["data"]
    assert body["data"]["cycle"] == "CYCLE-01"
    assert body["data"]["blueprint_id"] == "BLP-999"
    code, body = _get(port, "/api/blueprint_read?path=sample&cycle=CYCLE-02&bp_id=BLP-999")
    assert code == 200 and not body["data"].get("absence_confirmed")


def test_lock_refusal_and_release(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    lock = ServeLock(ws, stale_after=3600)
    lock.acquire(40001)
    # Fresh ServeLock sees a live lock (same pid alive) -> refuses.
    from arqux.serve_ui import _LockError
    with pytest.raises(_LockError):
        ServeLock(ws, stale_after=3600).acquire(40002)
    lock.release()
    assert not (ws / ".arqux" / "serve.lock").exists()


def test_stale_lock_reclaimed(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    lock_file = ws / ".arqux" / "serve.lock"
    lock_file.write_text(json.dumps({"pid": 99999999, "port": 1, "hb": time.time() - 999}))
    lock = ServeLock(ws, stale_after=5)
    lock.acquire(40003)
    info = json.loads(lock_file.read_text())
    assert info["pid"] == __import__("os").getpid()
    lock.release()


# -- C1-B BLP-008: workspace anchoring (H-01), lazy scope drill, artifact reads --


def _nested_project(ws: Path, name: str, parent: str = "") -> Path:
    proj = (ws / parent / name) if parent else (ws / name)
    (proj / ".arqux").mkdir(parents=True)
    return proj


def test_path_param_anchored_to_workspace(tmp_path, monkeypatch):
    """H-01: a query-supplied path= that escapes the workspace is refused 403."""
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    for bad in ("/etc/passwd", "../outside", "../../root/.arqux", "/"):
        code, body = _get(port, "/api/cortex_render?path=" + bad.replace("/", "%2F"))
        assert code == 403, bad
        assert body["error"] == "not-exposed"
        assert "escapes" in body["detail"] or "boundary" in body["detail"]


def test_path_param_in_workspace_allowed(tmp_path, monkeypatch):
    """An in-workspace path resolves and reaches the handler (not 403)."""
    ws = _workspace(tmp_path, monkeypatch)
    f = ws / ".arqux" / "note.cortex"
    f.write_text("$0\n", encoding="utf-8")
    _t, port, _ = _serve_in_thread(ws)
    code, body = _get(port, "/api/cortex_render?path=" + str(f).replace("/", "%2F"))
    # may render or RENDER_ERROR, but must NOT be a boundary 403
    assert code in (200, 500)
    if code == 200:
        assert body["ok"] is True


def test_scope_valid_returns_drill_payload(tmp_path, monkeypatch):
    """scope=<relpath> hydrates one governed project: {scope,project,cycles,blps,tasks}."""
    ws = _workspace(tmp_path, monkeypatch)
    _nested_project(ws, "Conquistadores")
    _t, port, _ = _serve_in_thread(ws)
    code, body = _get(port, "/api/snapshot?scope=Conquistadores")
    assert code == 200 and body["ok"] is True
    d = body["data"]
    assert d["scope"] == "Conquistadores"
    assert d["live"] is True
    for key in ("project", "cycles", "blps", "tasks"):
        assert key in d
    assert d["project"]["id"] == "Conquistadores"


def test_two_projects_same_ids_are_isolated_by_scope(tmp_path, monkeypatch):
    """AC-10: the same local identifiers resolve to distinct project scopes."""
    ws = _workspace(tmp_path, monkeypatch)
    _nested_project(ws, "Alpha")
    _nested_project(ws, "Beta", parent="Alpha")
    _t, port, _ = _serve_in_thread(ws)
    seen = {}
    for scope in ("Alpha", "Alpha/Beta"):
        code, body = _get(port, "/api/snapshot?scope=" + scope.replace("/", "%2F"))
        assert code == 200 and body["ok"] is True
        data = body["data"]
        assert data["scope"] == scope
        assert data["project"]["id"] == scope.split("/")[-1]
        seen[scope] = data["project"]["id"]
    assert seen["Alpha"] != seen["Alpha/Beta"]


def test_scope_not_found_and_escape_refused(tmp_path, monkeypatch):
    """scope must be a governed root inside the workspace; else 403 (not silent)."""
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    # nonexistent governed root
    code, body = _get(port, "/api/snapshot?scope=NOEXISTE")
    assert code == 403 and body["error"] == "not-exposed"
    assert "not-found" in body["detail"] or "not a governed" in body["detail"]
    # escape via ..
    code, body = _get(port, "/api/snapshot?scope=..%2F..%2Fetc")
    assert code == 403 and body["error"] == "not-exposed"


def test_artifact_read_handlers_reachable(tmp_path, monkeypatch):
    """BLP-008 artifact viewers hit real read handlers via the envelope."""
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    # every artifact-read handler the UI uses is allowlisted + envelope-shaped
    for tool in ("blueprint_read", "issue_read", "issue_list", "task_read",
                 "cortex_render", "cortex_entry_list", "cortex_corpus_list",
                 "cortex_corpus_query", "timelog_query", "identity_get"):
        route = (
            f"/api/{tool}?path=ARQUX%2F.arqux%2Fdoc.cortex"
            if tool == "cortex_render"
            else f"/api/{tool}?path=ARQUX%2F.arqux"
        )
        code, body = _get(port, route)
        assert code in (200, 500), f"{tool} -> {code} {body}"
        if code == 200:
            assert body["ok"] is True and "data" in body


def test_post_and_write_never_allowed_on_reads(tmp_path, monkeypatch):
    """No mutation surface: POST and write verbs are always 403."""
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    for tool in ("blueprint_task", "cycle_open", "issue_resolve", "cortex_write"):
        code, _ = _get(port, f"/api/{tool}")
        assert code == 403, tool
    # POST to a read surface is still refused even with a valid credential.
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/snapshot", data=b"{}", method="POST"
    )
    req.add_header("X-Arqux-Token", "tok")
    with pytest.raises(urllib.error.HTTPError) as ei:
        urllib.request.urlopen(req, timeout=5)
    assert ei.value.code == 403


def test_portal_state_round_trip(tmp_path, monkeypatch):
    """/api/portal-state is the single write surface: per-workspace UI state."""
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    state_file = ws / ".arqux" / "portal-state.json"
    # empty -> no state
    code, body = _get(port, "/api/portal-state")
    assert code == 200 and body["state"] is None
    # write then read back
    payload = {"favorites": ["p:ARQUX"], "tabs": [{"id": 1, "stack": [], "pos": 0}]}
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/portal-state",
        data=json.dumps(payload).encode(),
        method="PUT",
    )
    req.add_header("X-Arqux-Token", "tok")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=5) as resp:
        assert resp.status == 200
    code, body = _get(port, "/api/portal-state")
    expected = {**payload, "schema_version": 1}
    assert code == 200 and body["state"] == expected
    assert json.loads(state_file.read_text()) == expected
    # requires auth
    code, _ = _get(port, "/api/portal-state", token=None)
    assert code == 401
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/portal-state", data=b"{}", method="PUT"
    )
    with pytest.raises(urllib.error.HTTPError) as ei:
        urllib.request.urlopen(req, timeout=5)
    assert ei.value.code == 401
    # DELETE on the surface is still refused
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/portal-state", method="DELETE"
    )
    req.add_header("X-Arqux-Token", "tok")
    with pytest.raises(urllib.error.HTTPError) as ei:
        urllib.request.urlopen(req, timeout=5)
    assert ei.value.code == 403


def test_bootstrap_token_stable_across_restart(tmp_path, monkeypatch):
    """The ?token= credential is persisted per workspace (0600) so URLs and
    bookmarks survive restarts; it is never committed (.gitignore)."""
    ws = _workspace(tmp_path, monkeypatch)
    t1 = _workspace_token(ws)
    token_file = ws / ".arqux" / "serve.token"
    assert token_file.is_file()
    # owner-only perms
    if os.name == "posix":
        assert oct(token_file.stat().st_mode & 0o777) == "0o600"
    # second call reuses the same credential
    assert _workspace_token(ws) == t1
    assert len(t1) >= 24
    # a weak/clobbered token is regenerated, never trusted
    token_file.write_text("weak", encoding="utf-8")
    t2 = _workspace_token(ws)
    assert t2 != "weak" and len(t2) >= 24


# --- cycle_manifest (portal content card for MANIFEST.md) -------------------


_MANIFEST_SAMPLE = """---
# comment line
cycle_id: "CYCLE-01"
name: "Test cycle"
status: "active"
closed_at: ""
quality_gates@: {
  has_clear_purpose: true,
  aligns_with_project: false,
}
_template_ref: "CYCLE_MANIFEST_TEMPLATE.md"
---


# Manifiesto: {name}

Cuerpo del ciclo.
"""


def _dispatch_ctx():
    from arqux.permissions import PermissionContext

    return PermissionContext(agent_id="portal", role="governor")


def test_identity_relations_project_participation_is_source_backed(tmp_path, monkeypatch):
    """UX-04/05: projects come from SES entries, never from notes or names."""
    from arqux.serve_ui import _dispatch

    ws = _workspace(tmp_path, monkeypatch)
    source = Path(__file__).resolve().parents[1] / "src" / "arqux" / "identities" / "alfred.cortex"
    identities = ws / ".arqux" / "identities"
    identities.mkdir(parents=True)
    (identities / "alfred.cortex").write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    session_rows = {
        "P1": [("SES001", "Alfred", "open")],
        "P2": [("SES002", "alfred", "closed"), ("SES003", "heimdall", "open")],
    }
    for project, rows in session_rows.items():
        gov = ws / project / ".arqux"
        gov.mkdir(parents=True, exist_ok=True)
        entries = "\n".join(
            f'SES:{ses}{{date:"2026-12-04T10:00:00Z",state:"{state}",'
            f'agent:"{agent}",project:"{project}",scope:"C1",timelog:"{ses}.cortex"}}'
            for ses, agent, state in rows
        )
        (gov / "brain.cortex").write_text(
            f'$0\n$1: SESSION\n{entries}\n', encoding="utf-8"
        )

    data = _dispatch("identity_relations", {"agent_id": "alfred"}, str(ws), _dispatch_ctx())
    assert {p["id"] for p in data["projects"]} == {"P1", "P2"}
    assert {s["id"] for s in data["sessions"]} == {"SES001", "SES002"}
    assert len(data["edges"]) >= 4
    assert all(e["source"] in {"brain.cortex SES", "identity_contract"} for e in data["edges"])


def test_identity_entry_update_is_confirmed_verified_and_audited(tmp_path, monkeypatch):
    """UX-03: narrow write, hash guard, post-write verification and audit."""
    from dataclasses import replace

    from arqux.cortex_out import CortexOUT
    from arqux.handlers import REGISTRY
    from arqux.serve_ui import (
        _identity_contract_payload,
        _identity_entry_update_payload,
        _LockError,
    )

    ws = _workspace(tmp_path, monkeypatch)
    source = Path(__file__).resolve().parents[1] / "src" / "arqux" / "identities" / "alfred.cortex"
    identities = ws / ".arqux" / "identities"
    identities.mkdir(parents=True)
    (identities / "alfred.cortex").write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    ctx = _dispatch_ctx()
    before = _identity_contract_payload(ws, {"agent_id": "alfred"}, ctx)
    entry = next(e for e in before["entries"] if e["sigil"] == "AXM")
    old = entry["attrs"]["body"]
    monkeypatch.setitem(
        REGISTRY,
        "evidence.record",
        replace(REGISTRY["evidence.record"], fn=lambda **kw: CortexOUT.work("stub", event_id="E-TEST")),
    )

    with pytest.raises(_LockError):
        _identity_entry_update_payload(ws, {
            "agent_id": "alfred", "sigil": "AXM", "name": entry["name"],
            "text": old + " changed", "expected_sha256": before["sha256"],
        }, ctx)
    with pytest.raises(_LockError):
        _identity_entry_update_payload(ws, {
            "agent_id": "alfred", "sigil": "AXM", "name": entry["name"],
            "text": old + " changed", "expected_sha256": "0" * 64, "confirm": True,
        }, ctx)

    # BLP-015: identity structure/AXM editing moved to /api/identity_edit;
    # the legacy entry route is disabled and must reject the write.
    with pytest.raises(_LockError):
        _identity_entry_update_payload(ws, {
            "agent_id": "alfred", "sigil": "AXM", "name": entry["name"],
            "text": old + " changed", "expected_sha256": before["sha256"], "confirm": True,
        }, ctx)
    with pytest.raises(_LockError):
        _identity_entry_update_payload(ws, {
            "agent_id": "alfred", "sigil": "ARQX", "name": "artifact",
            "text": "x", "expected_sha256": "0" * 64, "confirm": True,
        }, ctx)


def test_identity_update_post_route_is_token_guarded(tmp_path, monkeypatch):
    """UX-03: only the exact identity-update route is writable, with token."""
    import arqux.serve_ui as ui

    ws = _workspace(tmp_path, monkeypatch)
    monkeypatch.setattr(
        ui,
        "_identity_entry_update_payload",
        lambda workspace, data, ctx: {"agent_id": data.get("agent_id"), "event_id": "E-TEST"},
    )
    _t, port, _ = _serve_in_thread(ws)

    body = json.dumps({"agent_id": "alfred", "confirm": True}).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/identity_entry_update", data=body, method="POST"
    )
    req.add_header("Content-Type", "application/json")
    with pytest.raises(urllib.error.HTTPError) as ei:
        urllib.request.urlopen(req, timeout=5)
    assert ei.value.code == 401

    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/identity_entry_update", data=body, method="POST"
    )
    req.add_header("Content-Type", "application/json")
    req.add_header("X-Arqux-Token", "tok")
    with urllib.request.urlopen(req, timeout=5) as resp:
        payload = json.loads(resp.read())
    assert resp.status == 200 and payload["ok"] is True
    assert payload["data"]["event_id"] == "E-TEST"


def test_secret_write_payload_adds_edits_and_removes(tmp_path, monkeypatch):
    import arqux.serve_ui as ui
    from arqux import vault

    ws = _workspace(tmp_path, monkeypatch)
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    root = ws / "P"
    root.mkdir()
    (root / ".arqux").mkdir()
    (root / ".arqux" / "brain.cortex").write_text("$0\n", encoding="utf-8")
    vault.init_vault(root)

    result = ui._secret_write_payload(
        ws,
        {"project": "P", "name": "TEST_A", "value": "one", "tags": ["deploy"]},
        "set",
    )
    assert result == {"project": "P", "name": "TEST_A", "action": "set"}
    assert "one" not in json.dumps(result)
    assert vault.load_vault(root)["entries"]["TEST_A"]["value"] == "one"

    ui._secret_write_payload(
        ws, {"project": "P", "name": "TEST_A", "value": "", "note": "edited"}, "set"
    )
    entry = vault.load_vault(root)["entries"]["TEST_A"]
    assert entry["value"] == "one"
    assert entry["note"] == "edited"

    with pytest.raises(ui._LockError):
        ui._secret_write_payload(ws, {"project": "P", "name": "TEST_A"}, "remove")
    ui._secret_write_payload(
        ws, {"project": "P", "name": "TEST_A", "confirm": True}, "remove"
    )
    assert "TEST_A" not in vault.load_vault(root)["entries"]


def test_secret_grant_payload_open_requires_confirmation_and_revokes(tmp_path, monkeypatch):
    import arqux.serve_ui as ui
    from arqux import vault

    ws = _workspace(tmp_path, monkeypatch)
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    root = ws / "P"
    root.mkdir()
    (root / ".arqux").mkdir()
    (root / ".arqux" / "brain.cortex").write_text("$0\n", encoding="utf-8")
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "value-a")

    with pytest.raises(ui._LockError):
        ui._secret_grant_payload(
            ws, {"project": "P", "credential": "TEST" + "_A", "agent": "alfred",
                 "purpose": "open", "binary": "*"},
        )
    with pytest.raises(ui._LockError):
        ui._secret_grant_payload(
            ws, {"project": "P", "credential": "TEST" + "_A", "agent": "alfred",
                 "purpose": "open", "binary": " * "},
        )

    created = ui._secret_grant_payload(
        ws, {"project": "P", "credential": "TEST" + "_A", "agent": "alfred",
             "purpose": "open", "binary": " * ", "confirm_open": True, "ttl_minutes": 15},
    )
    assert created["binary"] == "*"
    assert created["id"].startswith("GRT-")
    grants = vault.load_grants(root)
    assert grants[0]["binary"] == "*" and grants[0]["granted_by"] == "portal"

    with pytest.raises(ui._LockError):
        ui._secret_grant_revoke_payload(ws, {"project": "P", "grant_id": created["id"]})
    revoked = ui._secret_grant_revoke_payload(
        ws, {"project": "P", "grant_id": created["id"], "confirm": True}
    )
    assert revoked == {"project": "P", "grant_id": created["id"], "status": "revoked"}
    with pytest.raises(ui._LockError):
        ui._secret_grant_revoke_payload(
            ws, {"project": "P", "grant_id": created["id"], "confirm": True}
        )

    specific = ui._secret_grant_payload(
        ws, {"project": "P", "credential": "TEST" + "_A", "agent": "alfred",
             "purpose": "specific", "binary": "/bin/echo"},
    )
    assert specific["binary"] == vault._binary_real("/bin/echo")


def test_secret_grant_list_handler_is_metadata_only(tmp_path, monkeypatch):
    from arqux import vault
    from arqux.constants import ROLE_GOVERNOR
    from arqux.handlers.vault import secret_grant_list
    from arqux.permissions import PermissionContext

    ws = _workspace(tmp_path, monkeypatch)
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    root = ws / "P"
    root.mkdir()
    (root / ".arqux").mkdir()
    (root / ".arqux" / "brain.cortex").write_text("$0\n", encoding="utf-8")
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "value-a")
    grant = vault.add_grant(
        root, "TEST_A", "alfred", purpose="open", binary="*",
        execution="exec-deadbeefcafe1234",
    )
    ctx = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    out = secret_grant_list(path=str(root), ctx=ctx)
    data = out.fields
    assert data["count"] == 1
    row = data["grants"][0]
    assert row["binary"] == "*"
    assert row["status_effective"] == "active"
    assert row["has_execution"] is True
    assert row["execution_masked"] != "exec-deadbeefcafe1234"
    assert row["execution_masked"].startswith("exec-") and row["execution_masked"].endswith("1234")
    assert "execution" not in row
    assert "value-a" not in json.dumps(data)

    vault.revoke_grant(root, grant["id"])
    out2 = secret_grant_list(path=str(root), ctx=ctx)
    assert out2.fields["count"] == 0
    out3 = secret_grant_list(path=str(root), include_revoked=True, ctx=ctx)
    assert out3.fields["count"] == 1
    assert out3.fields["grants"][0]["status_effective"] == "revoked"


def test_secret_grant_routes_are_token_and_samesite_guarded(tmp_path, monkeypatch):
    from arqux import vault

    ws = _workspace(tmp_path, monkeypatch)
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    root = ws / "P"
    root.mkdir()
    (root / ".arqux").mkdir()
    (root / ".arqux" / "brain.cortex").write_text("$0\n", encoding="utf-8")
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "value-a")

    _t, port, _ = _serve_in_thread(ws)
    body = json.dumps(
        {"project": "P", "credential": "TEST" + "_A", "agent": "alfred",
         "purpose": "open", "binary": "*", "confirm_open": True}
    ).encode()

    code, _ = _request(port, "/api/secret_grant", method="POST", token=None, data=body)
    assert code == 401
    code, _ = _request(
        port, "/api/secret_grant", method="POST", token="tok", data=body,
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert code == 403
    code, payload = _request(
        port, "/api/secret_grant", method="POST", token="tok", data=body,
        headers={"Sec-Fetch-Site": "same-origin"},
    )
    assert code == 200 and payload["ok"] is True
    assert payload["data"]["binary"] == "*"
    grant_id = payload["data"]["id"]

    code, listing = _request(
        port, "/api/secret_grant_list?path=P", method="GET", token="tok",
    )
    assert code == 200 and listing["ok"] is True
    assert listing["data"]["count"] == 1
    assert "value-a" not in json.dumps(listing)

    code, _ = _request(
        port, "/api/secret_grant_revoke", method="POST", token="tok",
        data=json.dumps({"project": "P", "grant_id": grant_id}).encode(),
    )
    assert code == 400
    code, revoked = _request(
        port, "/api/secret_grant_revoke", method="POST", token="tok",
        data=json.dumps({"project": "P", "grant_id": grant_id, "confirm": True}).encode(),
        headers={"Sec-Fetch-Site": "same-origin"},
    )
    assert code == 200 and revoked["data"]["status"] == "revoked"

    code, listing2 = _request(
        port, "/api/secret_grant_list?path=P&include_revoked=true", method="GET", token="tok",
    )
    assert code == 200 and listing2["data"]["count"] == 1
    assert listing2["data"]["grants"][0]["status_effective"] == "revoked"


def test_secret_write_route_is_token_guarded(tmp_path, monkeypatch):
    import arqux.serve_ui as ui

    ws = _workspace(tmp_path, monkeypatch)
    monkeypatch.setattr(
        ui,
        "_secret_write_payload",
        lambda workspace, data, action: {"name": data.get("name"), "action": action},
    )
    _t, port, _ = _serve_in_thread(ws)
    body = json.dumps({"project": "P", "name": "TEST_A", "value": "x"}).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/secret_set", data=body, method="POST"
    )
    req.add_header("Content-Type", "application/json")
    with pytest.raises(urllib.error.HTTPError) as ei:
        urllib.request.urlopen(req, timeout=5)
    assert ei.value.code == 401

    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/secret_set", data=body, method="POST"
    )
    req.add_header("Content-Type", "application/json")
    req.add_header("X-Arqux-Token", "tok")
    with urllib.request.urlopen(req, timeout=5) as resp:
        payload = json.loads(resp.read())
    assert resp.status == 200 and payload["ok"] is True
    assert payload["data"] == {"name": "TEST_A", "action": "set"}

    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/secret_set", data=body, method="POST"
    )
    req.add_header("Content-Type", "application/json")
    req.add_header("X-Arqux-Token", "tok")
    req.add_header("Sec-Fetch-Site", "cross-site")
    with pytest.raises(urllib.error.HTTPError) as ei:
        urllib.request.urlopen(req, timeout=5)
    assert ei.value.code == 403


def test_identity_contract_is_scoped_and_projects_the_contract(tmp_path, monkeypatch):
    """BLP-003: curated contract, agent_id only, omissions declared, G-12 intact."""
    from arqux.serve_ui import _dispatch, _LockError

    ws = _workspace(tmp_path, monkeypatch)
    source = Path(__file__).resolve().parents[1] / "src" / "arqux" / "identities" / "alfred.cortex"
    identities = ws / ".arqux" / "identities"
    identities.mkdir(parents=True)
    (identities / "alfred.cortex").write_text(source.read_text(encoding="utf-8"), encoding="utf-8")

    data = _dispatch("identity_contract", {"agent_id": "alfred"}, str(ws), _dispatch_ctx())
    assert data["agent_id"] == "alfred"
    assert len(data["sections"]) == 8
    assert len(data["entries"]) >= 18
    assert {"ARQX", "IDN", "AXM", "LIM", "DESC", "KNW", "SKL", "PRF"} <= {
        entry["sigil"] for entry in data["entries"]
    }
    assert data["glossary"]["AXM"]["risk"] == "H"
    assert data["glossary"]["AXM"]["layer"] == "Prefrontal"
    assert data["hcortex"] and data["content"]
    assert ("ARQX", "P5") in {
        (row["sigil"], row["plevel"]) for row in data["omissions"]
    }

    with pytest.raises(_LockError):
        _dispatch("identity_contract", {"agent_id": "alfred", "path": "x"}, str(ws), _dispatch_ctx())
    with pytest.raises(_LockError):
        _dispatch("identity_contract", {"agent_id": "../escape"}, str(ws), _dispatch_ctx())
    with pytest.raises(_LockError):
        _dispatch(
            "cortex_read",
            {"path": str(identities / "alfred.cortex")},
            str(ws),
            _dispatch_ctx(),
        )


def test_cycle_manifest_parses_frontmatter_and_body(tmp_path, monkeypatch):
    """Frontmatter becomes a clean dict (no gate junk); body excludes YAML."""
    ws = _workspace(tmp_path, monkeypatch)
    cdir = ws / "proj" / ".arqux" / "cycles" / "CYCLE-01"
    cdir.mkdir(parents=True)
    (cdir / "MANIFEST.md").write_text(_MANIFEST_SAMPLE, encoding="utf-8")

    from arqux.serve_ui import _dispatch

    data = _dispatch("cycle_manifest", {"path": "proj", "cycle": "CYCLE-01"}, str(ws), _dispatch_ctx())
    assert data["present"] is True
    fm = data["frontmatter"]
    assert fm["cycle_id"] == "CYCLE-01"
    assert fm["name"] == "Test cycle"
    assert fm["status"] == "active"
    assert fm["_template_ref"] == "CYCLE_MANIFEST_TEMPLATE.md"
    # the multi-line gates block must not leak as fake keys
    assert not [k for k in fm if k.startswith("has_") or k == "}"]
    assert data["body"].lstrip().startswith("# Manifiesto:")
    assert "cycle_id:" not in data["body"]
    assert data["content"].startswith("---")
    assert data["gates_source"] == "frontmatter"
    assert data["gates"]["has_clear_purpose"] is True
    assert data["gates"]["aligns_with_project"] is False


def test_cycle_manifest_prefers_section9_gates(tmp_path, monkeypatch):
    """G-03: §9 is the single preferred source when it declares the table."""
    ws = _workspace(tmp_path, monkeypatch)
    cdir = ws / "proj" / ".arqux" / "cycles" / "CYCLE-01"
    cdir.mkdir(parents=True)
    (cdir / "MANIFEST.md").write_text(
        """---
cycle_id: "CYCLE-01"
name: "Test"
status: "active"
quality_gates@: {
  has_clear_purpose: false,
}
---

# Manifiesto

## §9: Contrato de Calidad
| Compuerta | Estado |
|---|---|
| has_clear_purpose | ✅ |
| aligns_with_project | ☐ |
""",
        encoding="utf-8",
    )
    from arqux.serve_ui import _dispatch

    data = _dispatch("cycle_manifest", {"path": "proj", "cycle": "CYCLE-01"}, str(ws), _dispatch_ctx())
    assert data["gates_source"] == "§9"
    assert data["gates"]["has_clear_purpose"] is True
    assert data["gates"]["aligns_with_project"] is False


def test_relations_projection_emits_only_verified_edges(tmp_path, monkeypatch):
    """G-02: relations are derived from governed readers, never inferred."""
    ws = _workspace(tmp_path, monkeypatch)
    import arqux.serve_ui as ui

    monkeypatch.setattr(
        ui,
        "_drill_payload",
        lambda workspace, scope, ctx: {
            "scope": "P",
            "cycles": [{"id": "CYCLE-01"}],
            "blps": [{"id": "BLP-001", "cycle": "CYCLE-01"}],
            "tasks": [{"id": "T-001", "cycle": "CYCLE-01"}],
        },
    )
    data = ui._dispatch("relations", {"scope": "P"}, str(ws), _dispatch_ctx())
    assert data["scope"] == "P"
    got = {
        (e["from"]["kind"], e["from"]["id"], e["type"], e["to"]["kind"], e["to"]["id"], e["source"])
        for e in data["edges"]
    }
    assert got == {
        ("project", "P", "contains", "cycle", "CYCLE-01", "cycle.list"),
        ("cycle", "CYCLE-01", "contains", "blueprint", "BLP-001", "blueprint.list"),
        ("cycle", "CYCLE-01", "contains", "task", "T-001", "task.list"),
    }
    assert all(e["source"] in data["sources"] for e in data["edges"])


def test_issue_list_accepts_scope_alias(tmp_path, monkeypatch):
    """G-01: the deep link carries scope; issue.list maps it to project/.arqux."""
    ws = _workspace(tmp_path, monkeypatch)
    gov = ws / "proj" / ".arqux"
    gov.mkdir(parents=True)
    (gov / "brain.cortex").write_text("$0\n", encoding="utf-8")
    from arqux.serve_ui import _dispatch

    data = _dispatch("issue_list", {"scope": "proj"}, str(ws), _dispatch_ctx())
    assert data["issues"] == []
    assert data["total"] == 0


def test_cycle_manifest_absent_reports_present_false(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    from arqux.serve_ui import _dispatch

    data = _dispatch("cycle_manifest", {"path": "missing", "cycle": "CYCLE-09"}, str(ws), _dispatch_ctx())
    assert data == {"cycle": "CYCLE-09", "present": False}


def test_cycle_manifest_rejects_traversal(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    from arqux.serve_ui import _dispatch, _LockError

    with pytest.raises(_LockError):
        _dispatch("cycle_manifest", {"path": "proj", "cycle": "../etc"}, str(ws), _dispatch_ctx())
    with pytest.raises(_LockError):
        _dispatch("cycle_manifest", {"path": "../outside", "cycle": "CYCLE-01"}, str(ws), _dispatch_ctx())


def test_revision_changes_with_blueprint(tmp_path, monkeypatch):
    """T-003: /api/rev detects external BLP/MANIFEST changes cheaply."""
    ws = _workspace(tmp_path, monkeypatch)
    bp_dir = ws / "proj" / ".arqux" / "cycles" / "CYCLE-01" / "blueprints"
    bp_dir.mkdir(parents=True)
    bp = bp_dir / "BLP-001.md"
    bp.write_text("# BLP-001\n", encoding="utf-8")
    from arqux.serve_ui import _dispatch

    first = _dispatch("rev", {}, str(ws), _dispatch_ctx())
    bp.write_text("# BLP-001\n\ncontenido nuevo\n", encoding="utf-8")
    second = _dispatch("rev", {}, str(ws), _dispatch_ctx())
    assert set(first) == {"rev", "files"}
    assert first["rev"] != second["rev"]
    assert second["files"] >= 1


def test_revision_tracks_identity_skill_and_nested_project(tmp_path, monkeypatch):
    """Natural refresh: /api/rev watches the whole governed .arqux tree."""
    from arqux.serve_ui import _dispatch

    ws = _workspace(tmp_path, monkeypatch)
    ident = ws / ".arqux" / "identities"
    ident.mkdir(parents=True)
    ident_file = ident / "demo.cortex"
    ident_file.write_text("$0\n", encoding="utf-8")
    first = _dispatch("rev", {}, str(ws), _dispatch_ctx())
    ident_file.write_text("$0\n\n$1: IDENTITY\n", encoding="utf-8")
    second = _dispatch("rev", {}, str(ws), _dispatch_ctx())
    assert first["rev"] != second["rev"]

    skills = ws / ".arqux" / "skills"
    skills.mkdir(parents=True)
    skill_file = skills / "demo.skill.md"
    skill_file.write_text("$0\n", encoding="utf-8")
    third = _dispatch("rev", {}, str(ws), _dispatch_ctx())
    assert second["rev"] != third["rev"]

    nested = ws / "ARQUX" / "subproyectos" / "P1" / ".arqux" / "cycles" / "CYCLE-01"
    nested.mkdir(parents=True)
    (nested / "MANIFEST.md").write_text("# Cycle\n", encoding="utf-8")
    fourth = _dispatch("rev", {}, str(ws), _dispatch_ctx())
    assert third["rev"] != fourth["rev"]
    assert fourth["files"] >= 3


def test_revision_ignores_volatile_client_heartbeats(tmp_path, monkeypatch):
    """serve-clients heartbeats must not keep the UI refresh banner stuck."""
    from arqux.serve_ui import _dispatch

    ws = _workspace(tmp_path, monkeypatch)
    clients = ws / ".arqux" / "serve-clients"
    clients.mkdir(parents=True)
    hb = clients / "123.json"
    hb.write_text('{"pid":1,"hb":1}', encoding="utf-8")
    state = ws / ".arqux" / "portal-state.json"
    state.write_text('{"tabs":[]}', encoding="utf-8")
    first = _dispatch("rev", {}, str(ws), _dispatch_ctx())
    hb.write_text('{"pid":1,"hb":2}', encoding="utf-8")
    state.write_text('{"tabs":[1]}', encoding="utf-8")
    second = _dispatch("rev", {}, str(ws), _dispatch_ctx())
    assert first["rev"] == second["rev"]


def test_rev_is_allowlisted():
    from arqux.serve_ui import READ_ALLOWLIST

    assert READ_ALLOWLIST.get("rev") == "__rev__"


def test_cycle_read_is_allowlisted():
    """T-024: cycle.read is exposed read-only through the portal allowlist."""
    from arqux.serve_ui import READ_ALLOWLIST

    assert READ_ALLOWLIST.get("cycle_read") == "cycle.read"
    assert READ_ALLOWLIST.get("cycle_manifest") == "__manifest__"


def _request(port: int, route: str, *, method="GET", token="tok", headers=None, data=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{route}", data=data, method=method)
    if token is not None:
        req.add_header("X-Arqux-Token", token)
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")


def test_api_rejects_token_in_query_string(tmp_path, monkeypatch):
    """G-12: ?token= on /api/* leaks through history/logs and is refused."""
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    code, body = _request(port, "/api/workspace_status?token=tok", token=None)
    assert code == 401
    assert body["error"] == "unauthorized"


def test_cortex_read_rejects_non_governed_files(tmp_path, monkeypatch):
    """G-12: cortex.read cannot be used to read the portal credential."""
    ws = _workspace(tmp_path, monkeypatch)
    (ws / ".arqux" / "serve.token").write_text("secret-token", encoding="utf-8")
    _t, port, _ = _serve_in_thread(ws)
    code, body = _request(port, "/api/cortex_read?path=.arqux%2Fserve.token")
    assert code == 403
    assert body["error"] == "not-exposed"


def test_cortex_read_rejects_extensionless_file(tmp_path, monkeypatch):
    """A file without a governed suffix must not be readable."""
    ws = _workspace(tmp_path, monkeypatch)
    (ws / ".env").write_text("SECRET=1", encoding="utf-8")
    _t, port, _ = _serve_in_thread(ws)
    code, body = _request(port, "/api/cortex_read?path=.env")
    assert code == 403
    assert body["error"] == "not-exposed"


def test_portal_cookie_is_httponly_and_samesite(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
        cookie = resp.headers.get("Set-Cookie", "")
    assert "arqux_ui=" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=Strict" in cookie


def test_cortex_read_rejects_sensitive_subtrees(tmp_path, monkeypatch):
    """G-12 (Option 2 reinforced): identities/timelog/handoffs/issues are not
    reachable through the generic cortex readers."""
    ws = _workspace(tmp_path, monkeypatch)
    for sub in ("identities", "timelog", "handoffs", "issues"):
        target = ws / ".arqux" / sub
        target.mkdir()
        (target / "artifact.cortex").write_text("$0\n", encoding="utf-8")
    _t, port, _ = _serve_in_thread(ws)
    for sub in ("identities", "timelog", "handoffs", "issues"):
        code, body = _request(
            port, f"/api/cortex_read?path=.arqux%2F{sub}%2Fartifact.cortex"
        )
        assert code == 403, (sub, body)
        assert body["error"] == "not-exposed"


def test_portal_state_write_rejects_cross_site(tmp_path, monkeypatch):
    """G-10/G-12: UI-state writes require a same-site request."""
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    code, body = _request(
        port,
        "/api/portal-state",
        method="PUT",
        headers={"Content-Type": "application/json", "Sec-Fetch-Site": "cross-site"},
        data=b'{"favorites": []}',
    )
    assert code == 403
    assert body["error"] == "forbidden"
    assert not (ws / ".arqux" / "portal-state.json").exists()


def test_portal_state_file_is_owner_only(tmp_path, monkeypatch):
    """G-10: the UI-state file is written 0600 with a unique temp file."""
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    code, _ = _request(
        port,
        "/api/portal-state",
        method="PUT",
        headers={"Content-Type": "application/json"},
        data=b'{"favorites": ["p:ARQUX"]}',
    )
    assert code == 200
    state_file = ws / ".arqux" / "portal-state.json"
    if os.name == "posix":
        assert state_file.stat().st_mode & 0o777 == 0o600


def test_portal_state_accepts_real_payload_size(tmp_path, monkeypatch):
    """G-10 regression: the portal's own state (~72 KB) must not be rejected."""
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    payload = {"prefs": {"note": "x" * 80000}}
    code, body = _request(
        port,
        "/api/portal-state",
        method="PUT",
        headers={"Content-Type": "application/json"},
        data=json.dumps(payload).encode(),
    )
    assert code == 200, body
    stored = json.loads((ws / ".arqux" / "portal-state.json").read_text())
    assert stored["prefs"]["note"].startswith("x" * 100)


def test_portal_state_rejects_oversized_payload(tmp_path, monkeypatch):
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    code, body = _request(
        port,
        "/api/portal-state",
        method="PUT",
        headers={"Content-Type": "application/json"},
        data=b'{"prefs": {"note": "' + b"x" * 270000 + b'"}}',
    )
    assert code == 413 and body["error"] == "state too large or empty"


def test_portal_state_rejects_unknown_schema(tmp_path, monkeypatch):
    """G-10: the UI-state surface has a closed, versioned schema."""
    ws = _workspace(tmp_path, monkeypatch)
    _t, port, _ = _serve_in_thread(ws)
    code, body = _request(
        port,
        "/api/portal-state",
        method="PUT",
        headers={"Content-Type": "application/json"},
        data=b'{"unexpected": true}',
    )
    assert code == 400 and body["error"] == "unknown state keys"
    code, body = _request(
        port,
        "/api/portal-state",
        method="PUT",
        headers={"Content-Type": "application/json"},
        data=b'{"schema_version": 2}',
    )
    assert code == 400 and body["error"] == "unsupported schema_version"
