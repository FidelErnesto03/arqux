"""Open vault grants (BLP-012): wildcard '*' exec authorization and invariants."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest
from click.testing import CliRunner

from arqux import vault


@pytest.fixture
def env(arqux_env, monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    root = arqux_env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "value-a")
    return arqux_env


def test_open_grant_allows_any_non_shell_without_policy(env) -> None:
    root = env.proj_root
    grant = vault.add_grant(root, "TEST_A", "alfred", purpose="open", binary="*")
    assert grant["binary"] == "*"

    rule = vault.authorize(root, "alfred", "TEST_A", "exec", binary="/bin/echo")
    assert rule["name"].startswith("grant:")
    assert rule["grant_id"] == grant["id"]

    python = vault.authorize(root, "alfred", "TEST_A", "exec", binary=sys.executable)
    assert python["grant_id"] == grant["id"]

    explained = vault.explain_authorization(
        root, "alfred", "TEST_A", "exec", binary="/bin/echo"
    )
    assert explained["decision"] == "allow"
    assert explained["grant_id"] == grant["id"]


def test_open_grant_still_blocks_shells_missing_binary_and_no_binary(env) -> None:
    root = env.proj_root
    vault.add_grant(root, "TEST_A", "alfred", purpose="open", binary="*")

    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "alfred", "TEST_A", "exec", binary="/bin/sh")
    assert exc.value.code == "VAULT_GRANT_SHELL_DENIED"

    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "alfred", "TEST_A", "exec", binary="no-such-binary-blp012")
    assert exc.value.code == "VAULT_BINARY_DENIED"

    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "alfred", "TEST_A", "exec", binary=None)
    assert exc.value.code == "VAULT_POLICY_DENIED"
    assert "exec requires a binary" in exc.value.message

    explained = vault.explain_authorization(
        root, "alfred", "TEST_A", "exec", binary="/bin/sh"
    )
    assert explained["decision"] == "deny"
    assert any("shell" in item["reason"] for item in explained["reasons"])


def test_open_grant_respects_agent_execution_and_revocation(env, monkeypatch) -> None:
    root = env.proj_root
    grant = vault.add_grant(
        root, "TEST_A", "alfred", purpose="open", binary="*", execution="exec-one"
    )
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-one")
    assert vault.authorize(root, "alfred", "TEST_A", "exec", binary="/bin/echo")["grant_id"] == grant["id"]

    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-two")
    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "alfred", "TEST_A", "exec", binary="/bin/echo")
    assert exc.value.code == "VAULT_POLICY_DENIED"

    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-one")
    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "other", "TEST_A", "exec", binary="/bin/echo")
    assert exc.value.code == "VAULT_POLICY_DENIED"

    vault.revoke_grant(root, grant["id"])
    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "alfred", "TEST_A", "exec", binary="/bin/echo")
    assert exc.value.code == "VAULT_POLICY_DENIED"


def test_open_grant_respects_expiry_and_disabled_credential(env, monkeypatch) -> None:
    root = env.proj_root
    grant = vault.add_grant(root, "TEST_A", "alfred", purpose="open", binary="*")
    assert vault.grant_status(grant) == "active"

    with monkeypatch.context() as m:
        m.setattr(vault, "_now", lambda: "2099-01-01T00:00:00Z")
        assert vault.grant_status(grant) == "expired"
        with pytest.raises(vault.VaultError) as exc:
            vault.authorize(root, "alfred", "TEST_A", "exec", binary="/bin/echo")
        assert exc.value.code == "VAULT_POLICY_DENIED"

    vault.add_grant(root, "TEST_A", "alfred", purpose="open", binary="*")
    vault.disable_secret(root, "TEST_A", True)
    plan = vault._build_exec_plan(
        root, actor="alfred", command_binary="/bin/echo", keys=["TEST_A"]
    )
    assert plan[0]["decision"] == "denied"
    assert plan[0]["error"]["code"] == "VAULT_KEY_DISABLED"


def test_specific_and_empty_grants_keep_policy_allowlist(env) -> None:
    root = env.proj_root
    vault.add_grant(root, "TEST_A", "alfred", purpose="specific", binary="/bin/echo")
    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "alfred", "TEST_A", "exec", binary="/bin/echo")
    assert exc.value.code == "VAULT_BINARY_DENIED"

    vault.add_grant(root, "TEST_A", "alfred", purpose="empty", binary="")
    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "alfred", "TEST_A", "exec", binary="/bin/echo")
    assert exc.value.code == "VAULT_BINARY_DENIED"

    spaced = vault.add_grant(root, "TEST_A", "alfred", purpose="spaces", binary=" * ")
    assert spaced["binary"] == "*"


def test_cli_grant_add_accepts_wildcard_with_warning_and_audit(env) -> None:
    from arqux.cli import main

    root = env.proj_root
    result = CliRunner().invoke(
        main,
        ["vault", "grant", "add", "TEST_A", "--path", str(root),
         "--agent", "alfred", "--purpose", "open", "--binary", "*"],
    )
    assert result.exit_code == 0, result.output
    combined = (result.output or "") + (getattr(result, "stderr", "") or "")
    assert "Warning: open grant" in combined
    match = re.search(r"\{[\s\S]*\}", result.output or "")
    assert match is not None
    data = json.loads(match.group(0))
    assert data["binary"] == "*"

    brain = (root / ".arqux" / "brain.cortex").read_text(encoding="utf-8")
    assert "binary=*" in brain
