"""Extensible credential kinds, catalog and env denylist (BLP-001 CYCLE-24)."""

from __future__ import annotations

from pathlib import Path

import pytest

from arqux import vault

ARQUX_AGENT_ENV = "ARQUX_AGENT_ID"


@pytest.fixture
def env(arqux_env, monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    vault.init_vault(arqux_env.proj_root)
    return arqux_env


def test_secret_kinds_handler_is_metadata_only(env) -> None:
    from arqux.constants import ROLE_GOVERNOR
    from arqux.handlers import vault as vault_handlers
    from arqux.permissions import PermissionContext

    out = vault_handlers.secret_kinds(
        path=str(env.proj_root),
        ctx=PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR),
    )
    assert out.profile != "OUT-ERROR", out.to_text()
    assert out.fields["schema_version"] == 1
    ids = {kind["id"] for kind in out.fields["kinds"]}
    assert {"token", "user_password", "certificate"} <= ids
    assert "fields" in out.fields["kinds"][0]


def test_catalog_contains_minimum_kinds() -> None:
    catalog = vault.kind_catalog()
    assert catalog["schema_version"] == 1
    kinds = {item["id"]: item for item in catalog["kinds"]}
    assert {
        "token", "user_password", "client_secret",
        "private_key", "certificate", "connection_string",
    } <= set(kinds)
    cert = {f["name"]: f for f in kinds["certificate"]["fields"]}
    assert cert["certificate"] == {
        "name": "certificate", "required": True, "secret": True, "multiline": True,
    }
    assert cert["chain"] == {
        "name": "chain", "required": False, "secret": False, "multiline": True,
    }
    assert kinds["certificate"]["env_map_default"]["certificate"] == "{name}_CERT"


def test_register_kind_is_extensible_and_persistent(env) -> None:
    root = env.proj_root
    try:
        info = vault.register_kind(
            "jwt_bundle",
            fields=[
                {"name": "issuer", "required": True, "secret": False},
                {"name": "signing_key", "required": True, "secret": True, "multiline": True},
            ],
            env_map_default={"issuer": "{name}_ISSUER", "signing_key": "{name}_KEY"},
            description="JWT issuer + signing key",
        )
        assert info["id"] == "jwt_bundle"
        assert [f["name"] for f in info["fields"]] == ["issuer", "signing_key"]
        catalog_ids = {k["id"] for k in vault.kind_catalog()["kinds"]}
        assert "jwt_bundle" in catalog_ids
        vault.set_secret(
            root, "JWT", kind="jwt_bundle",
            fields={"issuer": "acme", "signing_key": "line1\r\nline2"},
        )
        entry = vault.load_vault(root)["entries"]["JWT"]
        assert entry["kind"] == "jwt_bundle"
        assert entry["fields"]["signing_key"] == "line1\nline2"
        assert vault._entry_env("JWT", entry) == {
            "JWT_ISSUER": "acme", "JWT_KEY": "line1\nline2",
        }
        with pytest.raises(vault.VaultError) as exc:
            vault.register_kind("jwt_bundle", fields=[{"name": "x"}])
        assert exc.value.code == "VAULT_KIND_INVALID"
    finally:
        vault.CREDENTIAL_KINDS.pop("jwt_bundle", None)


def test_register_kind_rejects_forbidden_env_and_bad_fields() -> None:
    with pytest.raises(vault.VaultError) as exc:
        vault.register_kind(
            "bad_kind", fields=[{"name": "token"}],
            env_map_default={"token": ARQUX_AGENT_ENV},
        )
    assert exc.value.code == "VAULT_ENV_FORBIDDEN"
    assert "bad_kind" not in vault.CREDENTIAL_KINDS
    with pytest.raises(vault.VaultError) as exc:
        vault.register_kind("bad_kind2", fields=[{"name": "BadField"}])
    assert exc.value.code == "VAULT_KIND_INVALID"


def test_env_map_denylist_collision_and_invalid(env) -> None:
    root = env.proj_root
    with pytest.raises(vault.VaultError) as exc:
        vault.set_secret(
            root, "JIRA", kind="user_password",
            fields={"username": "u", "password": "p"},
            env_map={"username": "ARQUX_AGENT_ID", "password": "P"},
        )
    assert exc.value.code == "VAULT_ENV_FORBIDDEN"
    with pytest.raises(vault.VaultError) as exc:
        vault.set_secret(
            root, "JIRA", kind="user_password",
            fields={"username": "u", "password": "p"},
            env_map={"username": "SAME", "password": "SAME"},
        )
    assert exc.value.code == "VAULT_ENV_COLLISION"
    with pytest.raises(vault.VaultError) as exc:
        vault.set_secret(
            root, "JIRA", kind="user_password",
            fields={"username": "u", "password": "p"},
            env_map={"username": "lower_case", "password": "P"},
        )
    assert exc.value.code == "VAULT_ENV_INVALID"
    for reserved in ("PATH", "LD_PRELOAD", "DYLD_FALLBACK_LIBRARY_PATH"):
        with pytest.raises(vault.VaultError) as exc:
            vault.validate_env_name(reserved)
        assert exc.value.code == "VAULT_ENV_FORBIDDEN"
