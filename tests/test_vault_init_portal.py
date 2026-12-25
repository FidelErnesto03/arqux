"""Portal vault init fail-closed and human same-site payload (T-2.1)."""

from __future__ import annotations

from pathlib import Path

import pytest

from arqux import vault

P_PASS_ENV = "P_PASS"
ARQUX_AGENT_ENV = "ARQUX_AGENT_ID"
PORTAL_LOGIN = "PORTAL_LOGIN"


def test_init_without_tty_is_available_for_portal(arqux_env, monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: False)
    result = vault.init_vault(arqux_env.proj_root, require_tty=False, actor="portal")
    assert result["entries"] == 0
    assert result["schema_version"] == 3
    assert result["key_created"] is True
    assert Path(result["vault"]).is_file()
    assert Path(result["index"]).is_file()
    assert Path(result["policy"]).is_file()


def test_init_fails_closed_when_vault_exists_without_key(
    arqux_env, monkeypatch, tmp_path: Path
) -> None:
    key_path = tmp_path / "vault.key"
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(key_path))
    monkeypatch.setattr(vault, "_is_tty", lambda: False)
    vault.init_vault(arqux_env.proj_root, require_tty=False)
    key_before = key_path.read_bytes()
    key_path.unlink()
    with pytest.raises(vault.VaultError) as exc:
        vault.init_vault(arqux_env.proj_root, require_tty=False)
    assert exc.value.code == "VAULT_KEY_MISSING"
    assert not key_path.exists()
    assert key_before  # original key was not silently regenerated


def test_init_refuses_existing_entries_and_preserves_policy(
    arqux_env, monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    root = arqux_env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one")
    policy_before = vault.policy_path(root).read_bytes()
    with pytest.raises(vault.VaultError) as exc:
        vault.init_vault(root, require_tty=False)
    assert exc.value.code == "VAULT_ALREADY_INITIALIZED"
    assert vault.policy_path(root).read_bytes() == policy_before


def test_portal_typed_set_bindings_and_kinds_dispatch(
    arqux_env, monkeypatch, tmp_path: Path
) -> None:
    from arqux.constants import ROLE_GOVERNOR
    from arqux.permissions import PermissionContext
    from arqux.serve_ui import (
        _dispatch,
        _secret_bindings_payload,
        _secret_write_payload,
    )

    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: False)
    _vault_init_payload = __import__(
        "arqux.serve_ui", fromlist=["_vault_init_payload"]
    )._vault_init_payload
    _vault_init_payload(arqux_env.ws_root, {"project": "test-proj", "confirm": True})

    out = _secret_write_payload(
        arqux_env.ws_root,
        {
            "project": "test-proj",
            "name": "PORTAL_LOGIN",
            "kind": "user_password",
            "fields": {"username": "alice", "password": "pw1"},
            "env_map": {"username": "P_USER", "password": P_PASS_ENV},
        },
        "set",
    )
    assert out["name"] == "PORTAL_LOGIN"
    entry = vault.load_vault(arqux_env.proj_root)["entries"]["PORTAL_LOGIN"]
    assert entry["kind"] == "user_password"
    assert entry["env_map"] == {"username": "P_USER", "password": P_PASS_ENV}
    with pytest.raises(Exception) as exc:
        _secret_write_payload(
            arqux_env.ws_root,
            {
                "project": "test-proj", "name": "PORTAL_LOGIN", "kind": "token",
                "fields": {"token": "x"},
            },
            "set",
        )
    assert "VAULT_KIND_IMMUTABLE" in str(exc.value)
    with pytest.raises(Exception) as exc:
        _secret_write_payload(
            arqux_env.ws_root,
            {
                "project": "test-proj", "name": "PORTAL_BAD", "kind": "token",
                "fields": {"token": "x"}, "env_map": {"token": ARQUX_AGENT_ENV},
            },
            "set",
        )
    assert "VAULT_ENV_FORBIDDEN" in str(exc.value)

    binding = _secret_bindings_payload(
        arqux_env.ws_root,
        {
            "project": "test-proj", "id": "LOGIN_DEPLOY",
            "credentials": [
                {"credential": PORTAL_LOGIN,
                 "fields": {"username": "P_USER", "password": P_PASS_ENV}}
            ],
        },
    )
    assert binding["id"] == "LOGIN_DEPLOY"
    assert binding["credentials"] == ["PORTAL_LOGIN"]

    fields = _dispatch(
        "secret_kinds", {"path": "test-proj"}, str(arqux_env.ws_root),
        PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR),
    )
    assert fields["schema_version"] == 1 and fields["kinds"]


def test_portal_init_payload_requires_confirmation(arqux_env, monkeypatch, tmp_path: Path) -> None:
    from arqux.serve_ui import READ_ALLOWLIST, _vault_init_payload

    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: False)
    with pytest.raises(Exception) as exc:
        _vault_init_payload(arqux_env.ws_root, {"project": "test-proj"})
    assert "confirmation" in str(exc.value)
    out = _vault_init_payload(arqux_env.ws_root, {"project": "test-proj", "confirm": True})
    assert out["initialized"] is True
    assert out["project"] == "test-proj"
    assert "key" not in out
    assert READ_ALLOWLIST["secret_kinds"] == "secret.kinds"
    assert all(value != "secret.use_plan" for value in READ_ALLOWLIST.values())


def test_portal_ui_exposes_typed_credential_surface() -> None:
    from pathlib import Path

    ui = Path(__file__).resolve().parent.parent / (
        "src/arqux/ui/static/src/v5/app.mjs"
    )
    text = ui.read_text(encoding="utf-8")
    for marker in (
        "secret_kinds",
        "data-vault-init",
        "data-cred-field",
        "data-cred-envmap",
        "data-cred-clear-field",
        "data-cred-rotate",
        "data-cred-edit-kind",
        "data-cred-kind",
        "credentialKindOf",
        "clear_fields",
    ):
        assert marker in text, f"missing UI credential surface marker: {marker}"


def test_portal_ui_exposes_grant_surface() -> None:
    from pathlib import Path

    base = Path(__file__).resolve().parent.parent / "src/arqux/ui/static/src/v5"
    text = (base / "app.mjs").read_text(encoding="utf-8")
    for marker in (
        "tabsFor",
        "['grants'",
        "projectGrants",
        "grantFormHtml",
        "saveGrant",
        "revokeGrant",
        "secret_grant_list",
        "secret_grant_revoke",
        "secret_policy_list",
        "include_revoked:true",
        "confirm_open",
        "data-grant-new",
        "data-grant-save",
        "data-grant-cancel",
        "data-grant-revoke",
        "data-grant-revoke-confirm",
        "data-grant-cancel-revoke",
        "VAULT_METADATA_DENIED",
        "grantAgentList",
        "grantOpenConfirm",
        "grantBinaryMode",
        "Uso abierto",
    ):
        assert marker in text, f"missing UI grant surface marker: {marker}"
    # BLP-009: dictionaries moved from locale.mjs to the per-language packs.
    locale = (base / "i18n" / "en.mjs").read_text(encoding="utf-8")
    assert '"Autorizaciones": "Authorizations"' in locale
    assert "Open use (any non-shell binary)" in locale
