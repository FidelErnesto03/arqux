"""Typed credentials and v2 index (BLP-010 T-1.1 / T-1.2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from arqux import vault


@pytest.fixture
def env(arqux_env, monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    vault.init_vault(arqux_env.proj_root)
    return arqux_env


def test_user_password_bundle_roundtrip(env) -> None:
    root = env.proj_root
    vault.set_secret(
        root,
        "JIRA",
        kind="user_password",
        fields={"username": "alfred", "password": "s3" + "cr3t"},
    )
    entry = vault.load_vault(root)["entries"]["JIRA"]
    assert entry["kind"] == "user_password"
    assert entry["fields"] == {"username": "alfred", "password": "s3" + "cr3t"}
    assert vault.get_secret(root, "JIRA") == "s3cr3t"

    index = vault.read_index(root)
    row = index["entries"][0]
    assert row["kind"] == "user_password"
    assert row["fields"] == ["password", "username"]
    dumped = json.dumps(index)
    assert "s3cr3t" not in dumped and "alfred" not in dumped


def test_client_secret_and_connection_string(env) -> None:
    root = env.proj_root
    vault.set_secret(root, "OAUTH", kind="client_secret",
                     fields={"client_id": "id", "client_secret": "cs"})
    vault.set_secret(root, "DB", kind="connection_string",
                     fields={"dsn": "postgres://u:p@host/db"})
    index = {row["name"]: row for row in vault.read_index(root)["entries"]}
    assert index["OAUTH"]["kind"] == "client_secret"
    assert index["OAUTH"]["fields"] == ["client_id", "client_secret"]
    assert index["DB"]["kind"] == "connection_string"


def test_missing_or_unknown_fields_rejected(env) -> None:
    root = env.proj_root
    with pytest.raises(vault.VaultError) as exc:
        vault.set_secret(root, "JIRA", kind="user_password", fields={"username": "only"})
    assert exc.value.code == "VAULT_FIELD_MISSING"
    with pytest.raises(vault.VaultError) as exc:
        vault.set_secret(root, "JIRA", kind="user_password",
                         fields={"username": "u", "password": "p", "extra": "x"})
    assert exc.value.code == "VAULT_KIND_INVALID"
    with pytest.raises(vault.VaultError) as exc:
        vault.set_secret(root, "JIRA", kind="nope", fields={"token": "x"})
    assert exc.value.code == "VAULT_KIND_INVALID"


def test_legacy_value_normalizes_to_token() -> None:
    entry = vault._normalize_entry("OLD", {"value": "legacy"})
    assert entry["kind"] == "token"
    assert entry["fields"] == {"token": "leg" + "acy"}
    assert entry["version"] == 3


def test_env_map_defaults_and_primary_value(env) -> None:
    root = env.proj_root
    vault.set_secret(root, "JIRA", kind="user_password",
                     fields={"username": "u", "password": "p"})
    entry = vault.load_vault(root)["entries"]["JIRA"]
    env_map = vault._entry_env("JIRA", entry)
    assert env_map == {"JIRA_USER": "u", "JIRA_PASS": "p"}
    assert vault._primary_value("JIRA", entry) == "p"


def test_cli_set_typed_from_stdin_json(env) -> None:
    from click.testing import CliRunner

    from arqux.cli import main

    result = CliRunner().invoke(
        main,
        ["vault", "set", "JIRA", "--path", str(env.proj_root),
         "--kind", "user_password", "--stdin-json"],
        input='{"username": "cli-user", "password": "' + "cli" + "-pass" + '"}',
    )
    assert result.exit_code == 0, result.output
    entry = vault.load_vault(env.proj_root)["entries"]["JIRA"]
    assert entry["fields"] == {"username": "cli-user", "password": "cli" + "-pass"}
