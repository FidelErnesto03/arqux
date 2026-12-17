"""Multiline LF canonicalization and v3 envelope/AAD stability (T-1.4)."""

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


def test_multiline_crlf_is_canonicalized_to_lf_and_index_has_no_values(env) -> None:
    root = env.proj_root
    pem = "-----BEGIN KEY-----\r\nLINE1\r\nLINE2\r\n-----END KEY-----"
    vault.set_secret(
        root, "SSH_DEPLOY", kind="private_key",
        fields={"private_key": pem, "passphrase": "pp"},
    )
    entry = vault.load_vault(root)["entries"]["SSH_DEPLOY"]
    assert "\r" not in entry["fields"]["private_key"]
    assert entry["fields"]["private_key"].splitlines() == [
        "-----BEGIN KEY-----", "LINE1", "LINE2", "-----END KEY-----",
    ]
    index = vault.read_index(root)
    assert index["schema_version"] == 3
    assert "BEGIN KEY" not in json.dumps(index)
    assert "pp" not in json.dumps(index)
    assert index["entries"][0]["env_map"] == {
        "private_key": "SSH_DEPLOY_PRIVATE_KEY",
        "passphrase": "SSH_DEPLOY_PASSPHRASE",
    }


def test_certificate_chain_multiline_fields(env) -> None:
    root = env.proj_root
    vault.set_secret(
        root, "TLS", kind="certificate",
        fields={"certificate": "CERT\r\nL2", "chain": "CHAIN\r\nL2"},
    )
    entry = vault.load_vault(root)["entries"]["TLS"]
    assert entry["kind"] == "certificate"
    assert entry["fields"]["certificate"] == "CERT\nL2"
    assert entry["fields"]["chain"] == "CHAIN\nL2"
    env_map = vault._entry_env("TLS", entry)
    assert env_map == {"TLS_CERT": "CERT\nL2", "TLS_CHAIN": "CHAIN\nL2"}


def test_envelope_and_aad_remain_v1_across_migration(env) -> None:
    root = env.proj_root
    vault.set_secret(root, "TEST_A", "one")
    assert vault.VAULT_VERSION == 1
    assert vault._aad("test-proj") == b"project:test-proj|v:1"
    envelope = json.loads(vault.vault_path(root).read_text(encoding="utf-8"))
    assert envelope["version"] == 1
    result = vault.migrate_vault(root)
    assert result["migrated"] == 0
    assert result["index_schema"] == 3
    envelope_after = json.loads(vault.vault_path(root).read_text(encoding="utf-8"))
    assert envelope_after["version"] == 1
    assert vault.get_secret(root, "TEST_A") == "one"
