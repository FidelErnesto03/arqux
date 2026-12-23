"""run_secret_proxy: localhost secret broker (env-injected ergonomic consumer)."""

from __future__ import annotations

import contextlib
import http.client
import http.server
import json
import socket
import threading
import urllib.request
from pathlib import Path

import pytest

from arqux import vault


@pytest.fixture
def env(arqux_env, monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    monkeypatch.delenv("ARQUX_AGENT_ID", raising=False)
    monkeypatch.delenv("ARQUX_EXECUTION_KEY", raising=False)
    vault.init_vault(arqux_env.proj_root)
    vault.set_secret(arqux_env.proj_root, "TEST_A", "secret-value-a")
    return arqux_env


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class _Upstream(http.server.BaseHTTPRequestHandler):
    """Echo upstream: records the request for assertions, replies JSON."""

    seen: list[dict] = []

    def log_message(self, *args):
        return

    def _echo(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        type(self).seen.append({
            "method": self.command,
            "path": self.path,
            "headers": dict(self.headers.items()),
            "body": body,
        })
        payload = json.dumps({"ok": True, "path": self.path}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = _echo  # noqa: N815


@pytest.fixture
def upstream():
    _Upstream.seen = []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Upstream)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server.server_address[1]
    server.shutdown()
    server.server_close()


def _get(port: int, path: str, headers: dict | None = None) -> tuple[int, dict]:
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", headers=headers or {}
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def _post(port: int, path: str) -> tuple[int, dict]:
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=b"", method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def _start_proxy(root: Path, up_port: int, **kwargs) -> tuple[int, threading.Thread]:
    proxy_port = _free_port()
    kwargs.setdefault("port", proxy_port)
    kwargs.setdefault("scheme", "http")
    thread = threading.Thread(
        target=vault.run_secret_proxy,
        args=(root, "TEST_A"),
        kwargs={"allow_host": f"127.0.0.1:{up_port}", **kwargs},
        daemon=True,
    )
    thread.start()
    for _ in range(100):
        try:
            status, _ = _get(proxy_port, "/__vault_proxy/health")
            if status == 200:
                return proxy_port, thread
        except OSError:
            pass
        thread.join(0.05)
        if not thread.is_alive():
            break
    raise AssertionError("proxy did not start")


def _stop_proxy(port: int, thread: threading.Thread) -> None:
    with contextlib.suppress(OSError):
        _post(port, "/__vault_proxy/shutdown")
    thread.join(5)


def test_proxy_forwards_with_injected_header(env, upstream) -> None:
    root = env.proj_root
    vault.add_grant(root, "TEST_A", "architect", purpose="api", binary="*")
    port, thread = _start_proxy(root, upstream)
    try:
        status, body = _get(port, "/v1/owners?limit=1", {"X-Trace": "t1"})
        assert status == 200 and body["ok"]
        sent = _Upstream.seen[-1]
        assert sent["path"] == "/v1/owners?limit=1"
        assert sent["headers"].get("Authorization") == "Bearer secret-value-a"
        assert sent["headers"].get("X-Trace") == "t1"
        assert sent["headers"].get("Host", "").startswith("127.0.0.1")
    finally:
        _stop_proxy(port, thread)
    assert not thread.is_alive()


def test_proxy_denied_without_grant(env, upstream) -> None:
    with pytest.raises(vault.VaultError) as exc:
        vault.run_secret_proxy(
            env.proj_root,
            "TEST_A",
            allow_host=f"127.0.0.1:{upstream}",
            port=_free_port(),
            scheme="http",
        )
    assert exc.value.code == "VAULT_POLICY_DENIED"
    assert "vault grant add" in (exc.value.next_command or "")


def test_proxy_revocation_takes_effect(env, upstream) -> None:
    root = env.proj_root
    grant = vault.add_grant(root, "TEST_A", "architect", purpose="api", binary="*")
    port, thread = _start_proxy(root, upstream)
    try:
        assert _get(port, "/a")[0] == 200
        vault.revoke_grant(root, grant["id"])
        status, body = _get(port, "/a")
        assert status == 403
        assert body["error"] == "VAULT_POLICY_DENIED"
    finally:
        _stop_proxy(port, thread)


def test_proxy_client_cannot_spoof_injected_header(env, upstream) -> None:
    root = env.proj_root
    vault.add_grant(root, "TEST_A", "architect", purpose="api", binary="*")
    port, thread = _start_proxy(root, upstream)
    try:
        status, _ = _get(port, "/spoof", {"Authorization": "Bearer forged"})
        assert status == 200
        assert _Upstream.seen[-1]["headers"].get("Authorization") == "Bearer secret-value-a"
    finally:
        _stop_proxy(port, thread)


def test_proxy_custom_header_and_field(env, upstream) -> None:
    root = env.proj_root
    vault.set_secret(root, "TEST_B", "key-abc")
    vault.add_grant(root, "TEST_B", "architect", purpose="api", binary="*")
    proxy_port = _free_port()
    thread = threading.Thread(
        target=vault.run_secret_proxy,
        args=(root, "TEST_B"),
        kwargs={
            "allow_host": f"127.0.0.1:{upstream}",
            "header_templates": ["X-Api-Key: {SECRET}", "X-Static: plain"],
            "port": proxy_port,
            "scheme": "http",
        },
        daemon=True,
    )
    thread.start()
    try:
        for _ in range(100):
            try:
                if _get(proxy_port, "/__vault_proxy/health")[0] == 200:
                    break
            except OSError:
                pass
            thread.join(0.05)
        status, _ = _get(proxy_port, "/data")
        assert status == 200
        sent = _Upstream.seen[-1]
        assert sent["headers"].get("X-Api-Key") == "key-abc"
        assert sent["headers"].get("X-Static") == "plain"
        assert "Authorization" not in sent["headers"]
    finally:
        _stop_proxy(proxy_port, thread)


def test_proxy_validates_inputs(env, upstream) -> None:
    root = env.proj_root
    vault.add_grant(root, "TEST_A", "architect", purpose="api", binary="*")
    with pytest.raises(vault.VaultError) as exc:
        vault.run_secret_proxy(root, "TEST_A", allow_host="bad host/name")
    assert exc.value.code == "VAULT_PROXY_INVALID"
    with pytest.raises(vault.VaultError) as exc:
        vault.run_secret_proxy(
            root, "TEST_A", allow_host="example.com",
            header_templates=["X-A: no-secret-here"],
        )
    assert exc.value.code == "VAULT_PROXY_INVALID"
    with pytest.raises(vault.VaultError) as exc:
        vault.run_secret_proxy(
            root, "TEST_A", allow_host="example.com",
            header_templates=["X-A {SECRET}"],
        )
    assert exc.value.code == "VAULT_PROXY_INVALID"
