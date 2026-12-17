"""CLI v3: typed rotate, binding group and exec --explain (T-4.1)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
from click.testing import CliRunner

from arqux import vault

NEW_PW = "new-" + "pw"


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
    return arqux_env


def _policy(root: Path) -> None:
    path = vault.policy_path(root)
    path.write_text(
        "$0:format{cortex:1.0, encoding:UTF-8}\n\n"
        f'POL:bind{{name:"bind", agent:"test-executor", project:"{root.name}", '
        f'allow:"exec,request", keys:"TEST_*", '
        f'binaries:"{os.path.realpath(sys.executable)}", max_per_day:"10", status:"current"}}\n',
        encoding="utf-8",
    )
    path.chmod(0o600)


def _context(root: Path) -> None:
    path = root / ".arqux" / "contexts" / "exec-cli-test-a.cortex"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f'CTX:x{{agent:"test-executor", project:"{root.name}", ses:"SES-TEST"}}\n',
        encoding="utf-8",
    )


def test_cli_rotate_typed_stdin_json(env) -> None:
    from arqux.cli import main

    root = env.proj_root
    result = CliRunner().invoke(
        main,
        ["vault", "rotate", "TEST_JIRA", "--path", str(root), "--stdin-json"],
        input=json.dumps({"password": NEW_PW}) + "\n",
    )
    assert result.exit_code == 0, result.output
    entry = vault.load_vault(root)["entries"]["TEST_JIRA"]
    assert entry["fields"] == {"username": "alice", "password": NEW_PW}


def test_cli_binding_group_and_exec_explain(env, monkeypatch) -> None:
    from arqux.cli import main

    root = env.proj_root
    runner = CliRunner()
    added = runner.invoke(
        main,
        ["vault", "binding", "add", "LOGIN", "--path", str(root),
         "--credential", "TEST_JIRA=username:JU,password:JP"],
    )
    assert added.exit_code == 0, added.output
    listed = runner.invoke(main, ["vault", "binding", "list", "--path", str(root)])
    assert listed.exit_code == 0, listed.output
    data = json.loads(listed.output)
    assert data[0]["id"] == "LOGIN"
    assert "pw1" not in listed.output and "alice" not in listed.output

    _policy(root)
    _context(root)
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "cli-test")
    explained = runner.invoke(
        main,
        ["vault", "exec", "--path", str(root), "--explain",
         "--binding", "LOGIN", "--", sys.executable, "-c", "pass"],
    )
    assert explained.exit_code == 0, explained.output
    plan = json.loads(explained.output)
    assert plan["decision"] == "allowed"
    assert "pw1" not in explained.output and "alice" not in explained.output

    removed = runner.invoke(
        main, ["vault", "binding", "remove", "LOGIN", "--path", str(root)]
    )
    assert removed.exit_code == 0, removed.output
    assert vault.list_bindings(root) == []
