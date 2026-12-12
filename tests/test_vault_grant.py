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
