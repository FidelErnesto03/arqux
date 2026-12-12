"""Legacy v1 -> typed v2 migration (BLP-010 T-1.3)."""

from __future__ import annotations

from pathlib import Path

import pytest

from arqux import vault


@pytest.fixture
def env(arqux_env, monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    vault.init_vault(arqux_env.proj_root)
    return arqux_env


def _write_legacy(root: Path) -> None:
    data = {
        "version": 1,
        "project": root.name,
        "entries": {
            "OLD_TOKEN": {
                "value": "legacy-value",
                "created": "2026-01-01T00:00:00Z",
                "updated": "2026-01-02T00:00:00Z",
                "note": "legacy note",
                "tags": ["legacy"],
                "rotation_days": 30,
                "expires_at": "",
                "disabled": False,
            }
        },
    }
    vault._secure_write(
        vault.vault_path(root),
        vault._seal(data, vault._load_key(), root.name),
    )


def test_migrate_legacy_entry_is_idempotent(env) -> None:
    root = env.proj_root
    _write_legacy(root)

    first = vault.migrate_vault(root)
    assert first["migrated"] == 1
    assert first["index_schema"] == 2
    assert first["backup"]

    entry = vault.load_vault(root)["entries"]["OLD_TOKEN"]
    assert entry["kind"] == "token"
    assert entry["fields"] == {"token": "leg" + "acy-value"}
    assert entry["version"] == 2
    assert entry["tags"] == ["legacy"]
    assert entry["note"] == "legacy note"

    index = vault.read_index(root)
    assert index["schema_version"] == 2
    assert index["entries"][0]["kind"] == "token"
    assert "legacy-value" not in str(index)

    second = vault.migrate_vault(root)
    assert second["migrated"] == 0


def test_migrate_requires_initialized_vault(env, tmp_path: Path) -> None:
    other = tmp_path / "other"
    (other / ".arqux").mkdir(parents=True)
    with pytest.raises(vault.VaultError) as exc:
        vault.migrate_vault(other)
    assert exc.value.code == "VAULT_SECRET_NOT_FOUND"
