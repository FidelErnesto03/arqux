"""Grant precedence and invariants (BLP-010 T-2.3)."""

from __future__ import annotations

from pathlib import Path

import pytest

from arqux import vault


@pytest.fixture
def env(arqux_env, monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    root = arqux_env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "value-a")
    # A non-matching rule keeps /bin/echo in the binary allowlist. It does not
    # authorize alfred/TEST_A, so only a grant can allow the exec.
    vault.add_policy_rule(
        root,
        name="bin_only",
        agent="someone-else",
        allow="exec,request",
        keys="OTHER_*",
        binaries="/bin/echo",
    )
    return arqux_env


def test_grant_prevails_over_agent_key_allowlist(env) -> None:
    root = env.proj_root
    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "alfred", "TEST_A", "exec", binary="/bin/echo")
    assert exc.value.code == "VAULT_POLICY_DENIED"

    vault.add_grant(root, "TEST_A", "alfred", purpose="run", binary="/bin/echo")
    rule = vault.authorize(root, "alfred", "TEST_A", "exec", binary="/bin/echo")
    assert rule["name"].startswith("grant:")


def test_grant_never_authorizes_a_shell(env) -> None:
    root = env.proj_root
    vault.add_grant(root, "TEST_A", "alfred", purpose="run")
    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "alfred", "TEST_A", "exec", binary="/bin/sh")
    assert exc.value.code == "VAULT_GRANT_SHELL_DENIED"


def test_grant_cannot_escape_binary_allowlist(env) -> None:
    root = env.proj_root
    vault.add_grant(root, "TEST_A", "alfred", purpose="run", binary="/bin/cat")
    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "alfred", "TEST_A", "exec", binary="/bin/cat")
    assert exc.value.code == "VAULT_BINARY_DENIED"


def test_revoked_or_mismatched_grant_denies(env) -> None:
    root = env.proj_root
    grant = vault.add_grant(root, "TEST_A", "alfred", purpose="run", binary="/bin/echo")
    vault.revoke_grant(root, grant["id"])
    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "alfred", "TEST_A", "exec", binary="/bin/echo")
    assert exc.value.code == "VAULT_POLICY_DENIED"

    vault.add_grant(root, "TEST_A", "alfred", purpose="run", binary="/bin/echo")
    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "other", "TEST_A", "exec", binary="/bin/echo")
    assert exc.value.code == "VAULT_POLICY_DENIED"


def test_disabled_credential_is_invariant(env) -> None:
    root = env.proj_root
    vault.add_grant(root, "TEST_A", "alfred", purpose="run", binary="/bin/echo")
    vault.disable_secret(root, "TEST_A")
    with pytest.raises(vault.VaultError) as exc:
        vault.get_secret(root, "TEST_A")
    assert exc.value.code == "VAULT_KEY_DISABLED"
