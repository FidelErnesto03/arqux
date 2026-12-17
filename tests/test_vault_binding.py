"""Credential bindings, inline specs and use_plan (T-3.2)."""

from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path

import pytest

from arqux import vault
from arqux.handlers import vault as vault_handlers

JIRA_CRED = "TEST_JIRA"
GIT_CRED = "TEST_GIT"
JIRA_PASS_ENV = "JIRA_PASS"
ARQUX_AGENT_ENV = "ARQUX_AGENT_ID"
GIT_TOKEN_ENV = "GIT_TOKEN"


@pytest.fixture
def env(arqux_env, monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    root = arqux_env.proj_root
    vault.init_vault(root)
    vault.set_secret(
        root, "TEST_JIRA", kind="user_password",
        fields={"username": "alice", "password": "pw1"},
    )
    vault.set_secret(root, "TEST_GIT", "git-token")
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


def _allow(root: Path, *, agent: str = "test-executor", read_metadata: bool = False) -> None:
    meta = ', read_metadata:"true"' if read_metadata else ""
    _policy(
        root,
        f'POL:bind{{name:"bind", agent:"{agent}", project:"{root.name}", '
        f'allow:"exec,request", keys:"TEST_*", '
        f'binaries:"{os.path.realpath(sys.executable)}", max_per_day:"10"'
        f'{meta}, status:"current"}}\n',
    )


def _agent_env(root: Path, monkeypatch) -> None:
    _context(root, "test-executor", "exec-test")
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-test")


def test_parse_bind_spec_forms_and_validation() -> None:
    assert vault.parse_bind_spec("TEST_JIRA") == {
        "credential": JIRA_CRED, "fields": None, "source": "bind",
    }
    parsed = vault.parse_bind_spec("TEST_JIRA:username=U,password=P")
    assert parsed["credential"] == "TEST_JIRA"
    assert parsed["fields"] == {"username": "U", "password": "P"}
    with pytest.raises(vault.VaultError) as exc:
        vault.parse_bind_spec("TEST_JIRA:username")
    assert exc.value.code == "VAULT_BINDING_INVALID"
    with pytest.raises(vault.VaultError) as exc:
        vault.parse_bind_spec("TEST_JIRA:password=PATH")
    assert exc.value.code == "VAULT_ENV_FORBIDDEN"


def test_binding_profile_crud_and_env_validation(env) -> None:
    root = env.proj_root
    record = vault.set_binding(
        root, "JIRA_DEPLOY",
        [{"credential": JIRA_CRED, "fields": {"username": "JIRA_USER", "password": JIRA_PASS_ENV}}],
    )
    assert record["id"] == "JIRA_DEPLOY"
    assert vault.list_bindings(root)[0]["credentials"][0]["credential"] == "TEST_JIRA"
    path = vault.bindings_path(root)
    assert path.is_file()
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    content = path.read_text(encoding="utf-8")
    assert "alice" not in content and "pw1" not in content

    with pytest.raises(vault.VaultError) as exc:
        vault.set_binding(
            root, "BAD",
            [{"credential": JIRA_CRED, "fields": {"password": ARQUX_AGENT_ENV}}],
        )
    assert exc.value.code == "VAULT_ENV_FORBIDDEN"
    with pytest.raises(vault.VaultError) as exc:
        vault.set_binding(
            root, "BAD2",
            [{"credential": JIRA_CRED, "fields": {"password": "SAME"}},
             {"credential": GIT_CRED, "fields": {"token": "SAME"}}],
        )
    assert exc.value.code == "VAULT_ENV_COLLISION"
    with pytest.raises(vault.VaultError) as exc:
        vault.set_binding(
            root, "BAD3",
            [{"credential": JIRA_CRED, "fields": {"not_a_field": "X"}}],
        )
    assert exc.value.code == "VAULT_BINDING_INVALID"

    removed = vault.remove_binding(root, "JIRA_DEPLOY")
    assert removed["removed"] is True
    assert vault.list_bindings(root) == []


def test_exec_with_binding_profile_inline_and_kind_driven(env, monkeypatch) -> None:
    root = env.proj_root
    _allow(root)
    _agent_env(root, monkeypatch)
    vault.set_binding(
        root, "JIRA_DEPLOY",
        [{"credential": JIRA_CRED, "fields": {"username": "JU", "password": "JP"}}],
    )
    code = vault.exec_with_secrets(
        root, None,
        [sys.executable, "-c",
         "import os,sys; sys.exit(0 if os.environ.get('JU')=='alice' "
         "and os.environ.get('JP')=='pw1' else 2)"],
        binding="JIRA_DEPLOY",
    )
    assert code == 0
    code = vault.exec_with_secrets(
        root, ["TEST_JIRA"],
        [sys.executable, "-c",
         "import os,sys; sys.exit(0 if os.environ.get('TEST_JIRA_USER')=='alice' "
         "and os.environ.get('TEST_JIRA_PASS')=='pw1' else 2)"],
    )
    assert code == 0
    code = vault.exec_with_secrets(
        root, None,
        [sys.executable, "-c",
         "import os,sys; sys.exit(0 if os.environ.get('CU')=='alice' "
         "and os.environ.get('CP')=='pw1' else 2)"],
        bind_specs=["TEST_JIRA:username=CU,password=CP"],
    )
    assert code == 0


def test_explain_execution_has_no_values_and_does_not_decrypt(env, monkeypatch) -> None:
    root = env.proj_root
    vault.set_secret(root, "OTHER_TOKEN", "not-allowed")
    _allow(root)
    monkeypatch.setattr(
        vault, "load_vault",
        lambda _root: (_ for _ in ()).throw(AssertionError("unexpected decrypt")),
    )
    plan = vault.explain_execution(
        root, [sys.executable, "-c", "pass"],
        keys=["TEST_JIRA"], actor="test-executor",
    )
    assert plan["decision"] == "allowed"
    dumped = json.dumps(plan)
    assert "alice" not in dumped and "pw1" not in dumped
    assert plan["credentials"][0]["variables"] == {
        "TEST_JIRA_USER": "username", "TEST_JIRA_PASS": "password",
    }
    denied = vault.explain_execution(
        root, [sys.executable, "-c", "pass"],
        keys=["OTHER_TOKEN"], actor="test-executor",
    )
    assert denied["decision"] == "denied"
    assert denied["missing_step"]
    assert "arqux vault grant add" in denied["next_command"]


def test_missing_binding_credential_is_reported(env) -> None:
    root = env.proj_root
    _allow(root)
    vault.set_binding(
        root, "GHOST_PROFILE",
        [{"credential": GIT_CRED, "fields": {"token": GIT_TOKEN_ENV}}],
    )
    vault.remove_secret(root, "TEST_GIT")
    plan = vault.explain_execution(
        root, [sys.executable, "-c", "pass"],
        binding="GHOST_PROFILE", actor="test-executor",
    )
    assert plan["decision"] == "denied"
    assert plan["credentials"][0]["error"]["code"] == "VAULT_BINDING_CREDENTIAL_MISSING"


def test_secret_use_plan_handler_and_exec_env(env) -> None:
    from arqux.constants import ROLE_EXECUTOR, ROLE_GOVERNOR
    from arqux.permissions import PermissionContext

    root = env.proj_root
    _allow(root, read_metadata=True)
    _context(root, "test-executor", "exec-test")
    ctx = PermissionContext(
        agent_id="test-executor", role=ROLE_EXECUTOR, execution_key="exec-test"
    )
    out = vault_handlers.secret_use_plan(
        path=str(root), credential=JIRA_CRED,
        command=[sys.executable, "-c", "pass"], ctx=ctx,
    )
    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields["decision"] == "allowed"
    assert "alice" not in json.dumps(out.fields)

    gov = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    env_out = vault_handlers.exec_env(path=str(root), ctx=PermissionContext(
        agent_id="test-executor", role=ROLE_EXECUTOR, execution_key="exec-test"
    ))
    assert env_out.profile != "OUT-ERROR"
    assert "ready_invocation" in env_out.fields
    assert "arqux vault exec" in env_out.fields["ready_invocation"]
    assert "alice" not in json.dumps(env_out.fields)

    denied = vault_handlers.secret_use_plan(
        path=str(root), credential=JIRA_CRED,
        command=[sys.executable, "-c", "pass"], ctx=gov,
    )
    assert denied.profile == "OUT-WORK"
    assert "alice" not in json.dumps(denied.fields)
