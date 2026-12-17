"""Policy read handlers and governed edits (BLP-010 T-2.4 / T-2.5)."""

from __future__ import annotations

from pathlib import Path

import pytest

from arqux import vault
from arqux.constants import OUT_ERROR, ROLE_AUDITOR, ROLE_EXECUTOR
from arqux.handlers.vault import secret_policy_get, secret_policy_list
from arqux.permissions import PermissionContext

POLICY = """$0:format{cortex:1.0, encoding:UTF-8}

# VAULT POLICY
POL:default{name:"default", effect:"deny", status:"current"}
POL:allow_alfred{name:"allow_alfred", agent:"alfred", project:"test-proj", allow:"exec,request", keys:"TEST_*", binaries:"/bin/echo", status:"current"}
"""


@pytest.fixture
def env(arqux_env, monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    vault.init_vault(arqux_env.proj_root)
    return arqux_env


def test_update_policy_validates_and_advances_revision(env) -> None:
    root = env.proj_root
    before = vault.policy_revision(root)
    result = vault.update_policy(root, POLICY, expected_revision=before, require_tty=False)
    assert result["revision"] != before
    rules = vault.load_policy(root)
    assert any(r.get("name") == "allow_alfred" for r in rules)
    assert vault.policy_revision(root) == result["revision"]


def test_update_policy_rejects_invalid_and_stale(env) -> None:
    root = env.proj_root
    with pytest.raises(vault.VaultError) as exc:
        vault.update_policy(root, "not a policy", require_tty=False)
    assert exc.value.code == "VAULT_POLICY_INVALID"

    before = vault.policy_revision(root)
    with pytest.raises(vault.VaultError) as exc:
        vault.update_policy(root, POLICY, expected_revision="deadbeef", require_tty=False)
    assert exc.value.code == "VAULT_POLICY_CONFLICT"
    assert vault.policy_revision(root) == before


def test_policy_handlers_are_metadata_only(env) -> None:
    root = env.proj_root
    auditor = PermissionContext(agent_id="heimdall", role=ROLE_AUDITOR)
    got = secret_policy_get(path=str(root), ctx=auditor)
    assert got.profile != OUT_ERROR, got.to_text()
    assert got.fields["schema_version"] == 1
    assert got.fields["revision"]
    assert isinstance(got.fields["rules"], list)

    listed = secret_policy_list(path=str(root), ctx=auditor)
    assert listed.profile != OUT_ERROR, listed.to_text()
    assert listed.fields["count"] == len(listed.fields["rules"])

    executor = PermissionContext(agent_id="no-metadata", role=ROLE_EXECUTOR)
    denied = secret_policy_get(path=str(root), ctx=executor)
    assert denied.profile == OUT_ERROR
    assert denied.fields.get("code") == "VAULT_METADATA_DENIED"


def test_update_policy_refreshes_integrity(env) -> None:
    from arqux.integrity import check_integrity

    root = env.proj_root
    vault.update_policy(root, POLICY, expected_revision=vault.policy_revision(root),
                        require_tty=False)
    check = check_integrity(root)
    assert "vault-policy.cortex" not in [str(x) for x in check.get("changed", [])]


def test_secret_list_schema_v2_compatible(env) -> None:
    from arqux.handlers.vault import secret_list

    vault.set_secret(env.proj_root, "TEST_A", "value-a")
    auditor = PermissionContext(agent_id="heimdall", role=ROLE_AUDITOR)
    out = secret_list(path=str(env.proj_root), ctx=auditor)
    assert out.profile != OUT_ERROR, out.to_text()
    assert out.fields["schema_version"] == 3
    assert 1 in out.fields["compatible_schema_versions"]
    assert 2 in out.fields["compatible_schema_versions"]
    assert 3 in out.fields["compatible_schema_versions"]
    row = out.fields["entries"][0]
    assert row["kind"] == "token"
    assert row["fields"] == ["token"]
    assert "value-a" not in str(out.fields)


def test_portal_policy_update_payload(env) -> None:
    from arqux.serve_ui import _secret_policy_update_payload

    before = vault.policy_revision(env.proj_root)
    result = _secret_policy_update_payload(
        env.ws_root,
        {"project": "test-proj", "content": POLICY, "expected_revision": before},
    )
    assert result["project"] == "test-proj"
    assert result["revision"] != before
    assert result["rules"] >= 1
    assert isinstance(result["diff"], list) and result["diff"]

    with pytest.raises(Exception) as exc:
        _secret_policy_update_payload(
            env.ws_root,
            {"project": "test-proj", "content": POLICY, "expected_revision": "stale"},
        )
    assert "VAULT_POLICY_CONFLICT" in str(exc.value)
