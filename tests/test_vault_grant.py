"""GrantStore: explicit Architect grants (BLP-010 T-2.2)."""

from __future__ import annotations

from pathlib import Path

import pytest

from arqux import vault


@pytest.fixture
def env(arqux_env, monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    vault.init_vault(arqux_env.proj_root)
    vault.set_secret(arqux_env.proj_root, "TEST_A", "value-a")
    return arqux_env


def test_add_list_find_revoke(env) -> None:
    root = env.proj_root
    grant = vault.add_grant(root, "TEST_A", "alfred", purpose="hour logging",
                            ttl_minutes=30, binary="/bin/echo")
    assert grant["id"].startswith("GRT-")
    assert grant["binary"] == vault._binary_real("/bin/echo")
    assert vault.grants_path(root).is_file()

    grants = vault.load_grants(root)
    assert len(grants) == 1
    assert grants[0]["credential"] == "TEST_A"

    found = vault.find_grant(root, "alfred", "TEST_A", binary="/bin/echo")
    assert found and found["id"] == grant["id"]
    assert vault.find_grant(root, "other", "TEST_A") is None
    assert vault.find_grant(root, "alfred", "OTHER") is None

    revoked = vault.revoke_grant(root, grant["id"])
    assert revoked["status"] == "revoked"
    assert vault.list_grants(root) == []


def test_shell_grant_rejected(env) -> None:
    with pytest.raises(vault.VaultError) as exc:
        vault.add_grant(env.proj_root, "TEST_A", "alfred", purpose="x", binary="/bin/sh")
    assert exc.value.code == "VAULT_GRANT_SHELL_DENIED"


def test_grant_requires_existing_credential_and_purpose(env) -> None:
    with pytest.raises(vault.VaultError) as exc:
        vault.add_grant(env.proj_root, "NOPE", "alfred", purpose="x")
    assert exc.value.code == "VAULT_SECRET_NOT_FOUND"
    with pytest.raises(vault.VaultError) as exc:
        vault.add_grant(env.proj_root, "TEST_A", "alfred", purpose=" ")
    assert exc.value.code == "VAULT_GRANT_INVALID"


def test_expired_grant_is_not_found(env, monkeypatch) -> None:
    root = env.proj_root
    grant = vault.add_grant(root, "TEST_A", "alfred", purpose="x", ttl_minutes=1)
    monkeypatch.setattr(vault, "_now", lambda: "2099-01-01T00:00:00Z")
    assert vault.find_grant(root, "alfred", "TEST_A") is None
    assert all(g["id"] != grant["id"] for g in vault.list_grants(root))


def test_grant_write_refreshes_integrity(env) -> None:
    from arqux.integrity import check_integrity

    root = env.proj_root
    vault.add_grant(root, "TEST_A", "alfred", purpose="x")
    check = check_integrity(root)
    assert "vault/grants.cortex" not in [str(x) for x in check.get("changed", [])]


def test_portal_grant_payload_is_human_same_site(env) -> None:
    from arqux.serve_ui import _secret_grant_payload

    result = _secret_grant_payload(
        env.ws_root,
        {
            "project": "test-proj",
            "credential": "TEST" + "_A",
            "agent": "alfred",
            "purpose": "portal grant",
            "ttl_minutes": 5,
        },
    )
    assert result["credential"] == "TEST_A"
    assert result["agent"] == "alfred"
    assert result["id"].startswith("GRT-")


def _write_timelog_session(root: Path, ses: str, state: str) -> None:
    """Minimal timelog record carrying the session state vault evaluates."""
    tl = root / ".arqux" / "timelog"
    tl.mkdir(parents=True, exist_ok=True)
    (tl / f"{ses}_20260101_000000.cortex").write_text(
        f'ACT:session_{ses}{{start:"2026-01-01T00:00:00Z",end:"",state:"{state}"}}\n',
        encoding="utf-8",
    )


def test_session_grant_requires_open_explicit_session(env) -> None:
    """until=session_end + explicit ref: closed/unknown sessions are refused."""
    root = env.proj_root
    _write_timelog_session(root, "SES002", "closed")
    with pytest.raises(vault.VaultError) as exc:
        vault.add_grant(root, "TEST_A", "alfred", purpose="x",
                        until="session_end", session_ref="SES002")
    assert exc.value.code == "VAULT_GRANT_INVALID"
    assert "SES002" in exc.value.message
    with pytest.raises(vault.VaultError) as exc:
        vault.add_grant(root, "TEST_A", "alfred", purpose="x",
                        until="session_end", session_ref="SES999")
    assert exc.value.code == "VAULT_GRANT_INVALID"


def test_session_grant_auto_and_open_ref(env) -> None:
    """until=session_end resolves the open session, explicit or auto."""
    root = env.proj_root
    _write_timelog_session(root, "SES005", "open")
    grant = vault.add_grant(root, "TEST_A", "alfred", purpose="x",
                            until="session_end", session_ref="SES005")
    assert grant["session_ref"] == "SES005"
    assert "expires_at" not in grant
    auto = vault.add_grant(root, "TEST_A", "alfred", purpose="y",
                           until="session_end")
    assert auto["session_ref"] == "SES005"


def test_portal_grant_payload_session_scope(env) -> None:
    """Session-scoped grant via the portal payload (no expires_at key)."""
    from arqux.serve_ui import _secret_grant_payload

    _write_timelog_session(env.proj_root, "SES007", "open")
    result = _secret_grant_payload(
        env.ws_root,
        {
            "project": "test-proj",
            "credential": "TEST" + "_A",
            "agent": "alfred",
            "purpose": "session-scoped",
            "until": "session_end",
            "session_ref": "SES007",
        },
    )
    assert result["session_ref"] == "SES007"
    assert result["until"] == "session_end"
    assert result["expires_at"] is None
    _write_timelog_session(env.proj_root, "SES008", "closed")
    with pytest.raises(Exception) as exc:
        _secret_grant_payload(
            env.ws_root,
            {
                "project": "test-proj",
                "credential": "TEST" + "_A",
                "agent": "alfred",
                "purpose": "dead session",
                "until": "session_end",
                "session_ref": "SES008",
            },
        )
    assert "VAULT_GRANT_INVALID" in str(exc.value)


def test_project_sessions_payload_lists_only_open(env) -> None:
    """The dropdown source: open sessions by timelog, not brain state."""
    from arqux.serve_ui import _project_sessions_payload

    _write_timelog_session(env.proj_root, "SES001", "open")
    _write_timelog_session(env.proj_root, "SES002", "closed")
    result = _project_sessions_payload(env.ws_root, {"project": "test-proj"})
    ids = [s["id"] for s in result["sessions"]]
    assert "SES001" in ids
    assert "SES002" not in ids
