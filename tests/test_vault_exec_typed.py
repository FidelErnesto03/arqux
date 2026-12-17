"""Typed exec consumption, authorization completeness and invariants (T-3.1)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

from arqux import vault
from arqux.handlers import vault as vault_handlers


@pytest.fixture
def env(arqux_env, monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    root = arqux_env.proj_root
    vault.init_vault(root)
    return arqux_env


def _policy(root: Path, body: str) -> None:
    path = vault.policy_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("$0:format{cortex:1.0, encoding:UTF-8}\n\n" + body, encoding="utf-8")
    path.chmod(0o600)


def _context(root: Path, agent: str, execution: str) -> None:
    path = root / ".arqux" / "contexts" / f"exec-{execution}-test.cortex"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f'CTX:x{{agent:"{agent}", project:"{root.name}", ses:"SES-TEST"}}\n',
        encoding="utf-8",
    )


def _exec_rule(root: Path, *, keys: str = "TEST_*", binary: str | None = None) -> str:
    real = binary or os.path.realpath(sys.executable)
    return (
        f'POL:exec_test{{name:"exec_test", agent:"test-executor", '
        f'project:"{root.name}", allow:"exec,request", keys:"{keys}", '
        f'binaries:"{real}", max_per_day:"10", status:"current"}}\n'
    )


def _agent_env(root: Path, monkeypatch):
    _context(root, "test-executor", "exec-test")
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-test")


def test_exec_injects_all_fields_by_kind(env, monkeypatch) -> None:
    root = env.proj_root
    vault.set_secret(
        root, "TEST_LOGIN", kind="user_password",
        fields={"username": "alice", "password": "pw1"},
    )
    _policy(root, _exec_rule(root))
    _agent_env(root, monkeypatch)
    code = vault.exec_with_secrets(
        root, ["TEST_LOGIN"],
        [sys.executable, "-c",
         "import os,sys; sys.exit(0 if os.environ.get('TEST_LOGIN_USER')=='alice' "
         "and os.environ.get('TEST_LOGIN_PASS')=='pw1' else 2)"],
    )
    assert code == 0


def test_exec_uses_custom_env_map(env, monkeypatch) -> None:
    root = env.proj_root
    vault.set_secret(
        root, "TEST_LOGIN", kind="user_password",
        fields={"username": "u", "password": "p"},
        env_map={"username": "APP_USER", "password": "APP_" + "PASS"},
    )
    _policy(root, _exec_rule(root))
    _agent_env(root, monkeypatch)
    code = vault.exec_with_secrets(
        root, ["TEST_LOGIN"],
        [sys.executable, "-c",
         "import os,sys; sys.exit(0 if os.environ.get('APP_USER')=='u' "
         "and os.environ.get('APP_PASS')=='p' else 2)"],
    )
    assert code == 0


def test_exec_denies_before_decrypt(env, monkeypatch) -> None:
    root = env.proj_root
    vault.set_secret(root, "TEST_A", "one")
    _agent_env(root, monkeypatch)
    called = {"decrypt": False}

    def _boom(_root):
        called["decrypt"] = True
        raise AssertionError("vault decrypted before authorization")

    monkeypatch.setattr(vault, "load_vault", _boom)
    with pytest.raises(vault.VaultError) as exc:
        vault.exec_with_secrets(root, ["TEST_A"], [sys.executable, "-c", "pass"])
    assert exc.value.code == "VAULT_POLICY_DENIED"
    assert called["decrypt"] is False


def test_expand_selection_uses_index_no_decrypt(env, monkeypatch) -> None:
    root = env.proj_root
    vault.set_secret(root, "TEST_A", "one")
    monkeypatch.setattr(
        vault, "load_vault",
        lambda _root: (_ for _ in ()).throw(AssertionError("unexpected decrypt")),
    )
    assert vault.expand_key_selection(root, only=None, keys="TEST_A") == ["TEST_A"]


def test_authorize_evaluates_all_rules_without_early_binary_deny(env) -> None:
    root = env.proj_root
    _policy(
        root,
        f'POL:first{{name:"first", agent:"test-executor", project:"{root.name}", '
        f'allow:"exec", keys:"TEST_*", binaries:"/bin/false", status:"current"}}\n'
        + _exec_rule(root),
    )
    rule = vault.authorize(root, "test-executor", "TEST_A", "exec", binary=sys.executable)
    assert rule["name"] == "exec_test"


def test_policy_expires_at_is_effective(env) -> None:
    root = env.proj_root
    _policy(
        root,
        f'POL:expired{{name:"expired", agent:"test-executor", project:"{root.name}", '
        f'allow:"exec", keys:"TEST_*", binaries:"{os.path.realpath(sys.executable)}", '
        f'expires_at:"2000-01-01", status:"current"}}\n',
    )
    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "test-executor", "TEST_A", "exec", binary=sys.executable)
    assert exc.value.code == "VAULT_POLICY_DENIED"
    explained = vault.explain_authorization(
        root, "test-executor", "TEST_A", "exec", binary=sys.executable
    )
    assert explained["decision"] == "deny"
    assert any("expired" in item["reason"] for item in explained["reasons"])


def test_grant_is_execution_bound_and_explainable(env, monkeypatch) -> None:
    root = env.proj_root
    vault.set_secret(root, "TEST_A", "x")
    _policy(
        root,
        f'POL:other{{name:"other", agent:"someone-else", project:"{root.name}", '
        f'allow:"exec,request", keys:"OTHER_*", '
        f'binaries:"{os.path.realpath(sys.executable)}", status:"current"}}\n',
    )
    grant = vault.add_grant(
        root, "TEST_A", "test-executor", purpose="run",
        binary=sys.executable, execution="exec-one",
    )
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-one")
    rule = vault.authorize(root, "test-executor", "TEST_A", "exec", binary=sys.executable)
    assert rule["grant_id"] == grant["id"]
    explained = vault.explain_authorization(
        root, "test-executor", "TEST_A", "exec", binary=sys.executable
    )
    assert explained["decision"] == "allow"
    assert explained["grant_id"] == grant["id"]
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-two")
    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "test-executor", "TEST_A", "exec", binary=sys.executable)
    assert exc.value.code == "VAULT_POLICY_DENIED"


def test_forged_identity_env_fails_closed(env, monkeypatch) -> None:
    root = env.proj_root
    _context(root, "other-agent", "exec-other")
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-other")
    with pytest.raises(vault.VaultError) as exc:
        vault.resolve_exec_actor(root)
    assert exc.value.code == "VAULT_IDENTITY_MISMATCH"
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-missing")
    with pytest.raises(vault.VaultError) as exc:
        vault.resolve_exec_actor(root)
    assert exc.value.code == "VAULT_IDENTITY_REQUIRED"


def test_secret_list_actions_reflect_real_authorization(env) -> None:
    from arqux.constants import ROLE_GOVERNOR
    from arqux.permissions import PermissionContext

    root = env.proj_root
    vault.set_secret(root, "TEST_ALLOWED", "one")
    vault.set_secret(root, "TEST_DENIED", "two")
    _policy(
        root,
        f'POL:gov{{name:"gov", agent:"test-governor", project:"{root.name}", '
        f'allow:"exec,request", keys:"TEST_ALLOWED", '
        f'binaries:"{os.path.realpath(sys.executable)}", status:"current"}}\n',
    )
    ctx = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    out = vault_handlers.secret_list(path=str(root), ctx=ctx)
    rows = {row["name"]: row for row in out.fields["entries"]}
    assert {"exec", "request"} <= set(rows["TEST_ALLOWED"]["actions"])
    assert rows["TEST_DENIED"]["actions"] == ["needs_grant"]

    vault.disable_secret(root, "TEST_ALLOWED", True)
    out = vault_handlers.secret_list(path=str(root), ctx=ctx)
    rows = {row["name"]: row for row in out.fields["entries"]}
    assert rows["TEST_ALLOWED"]["actions"] == ["disabled"]
    assert "one" not in json.dumps(out.fields)
