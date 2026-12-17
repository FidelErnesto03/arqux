"""LifecycleGuard: typed edits, clear_fields, rotation, import and fulfill."""

from __future__ import annotations

import getpass
from pathlib import Path

import pytest

from arqux import vault

JIRA_PASS_ENV = "JIRA_PASS"


@pytest.fixture
def env(arqux_env, monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(tmp_path / "vault.key"))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
    vault.init_vault(arqux_env.proj_root)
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


def test_portal_merge_preserves_kind_fields_and_env_map(env) -> None:
    root = env.proj_root
    vault.set_secret(
        root, "JIRA", kind="user_password",
        fields={"username": "alice", "password": "p1"},
    )
    vault.set_secret_from_portal(root, "JIRA", None, fields={"password": "p2"})
    entry = vault.load_vault(root)["entries"]["JIRA"]
    assert entry["kind"] == "user_password"
    assert entry["fields"] == {"username": "alice", "password": "p2"}
    assert entry["env_map"] == {"username": "JIRA_USER", "password": JIRA_PASS_ENV}
    assert entry["version"] == 3

    vault.set_secret_from_portal(root, "JIRA", None)
    assert vault.load_vault(root)["entries"]["JIRA"]["fields"]["username"] == "alice"


def test_kind_change_is_immutable(env) -> None:
    root = env.proj_root
    vault.set_secret(
        root, "JIRA", kind="user_password",
        fields={"username": "alice", "password": "p1"},
    )
    with pytest.raises(vault.VaultError) as exc:
        vault.set_secret_from_portal(
            root, "JIRA", None, kind="token", fields={"token": "x"}
        )
    assert exc.value.code == "VAULT_KIND_IMMUTABLE"
    with pytest.raises(vault.VaultError) as exc:
        vault.set_secret(root, "JIRA", "x", kind="token")
    assert exc.value.code == "VAULT_KIND_IMMUTABLE"
    assert vault.load_vault(root)["entries"]["JIRA"]["kind"] == "user_password"


def test_clear_fields_only_optional_fields(env) -> None:
    root = env.proj_root
    vault.set_secret(
        root, "DEPLOY_KEY", kind="private_key",
        fields={"private_key": "PEM", "passphrase": "secret"},
    )
    vault.set_secret_from_portal(
        root, "DEPLOY_KEY", None,
        fields={"private_key": "PEM2"}, clear_fields=["passphrase"],
    )
    entry = vault.load_vault(root)["entries"]["DEPLOY_KEY"]
    assert entry["fields"] == {"private_key": "PEM2"}
    assert "passphrase" not in entry["env_map"]
    with pytest.raises(vault.VaultError) as exc:
        vault.set_secret_from_portal(
            root, "DEPLOY_KEY", None, clear_fields=["private_key"]
        )
    assert exc.value.code == "VAULT_FIELD_INVALID"


def test_rotate_typed_preserves_nonsecret_and_rejects_nonsecret(env) -> None:
    root = env.proj_root
    vault.set_secret(
        root, "JIRA", kind="user_password",
        fields={"username": "alice", "password": "old"},
    )
    vault.rotate_secret(root, "JIRA", fields={"password": "new"})
    entry = vault.load_vault(root)["entries"]["JIRA"]
    assert entry["kind"] == "user_password"
    assert entry["fields"] == {"username": "alice", "password": "new"}
    with pytest.raises(vault.VaultError) as exc:
        vault.rotate_secret(root, "JIRA", fields={"username": "other"})
    assert exc.value.code == "VAULT_KIND_INVALID"
    with pytest.raises(vault.VaultError) as exc:
        vault.rotate_secret(root, "JIRA")
    assert exc.value.code == "VAULT_FIELD_MISSING"


def test_rotate_token_generates_value(env) -> None:
    root = env.proj_root
    vault.set_secret(root, "API", "old")
    new_value = vault.rotate_secret(root, "API")
    assert new_value and new_value != "old"
    assert vault.get_secret(root, "API") == new_value


def test_import_dotenv_does_not_degrade_or_multi_field(env, tmp_path: Path) -> None:
    root = env.proj_root
    vault.set_secret(
        root, "JIRA", kind="user_password",
        fields={"username": "alice", "password": "p1"},
    )
    source = tmp_path / "plain.env"
    source.write_text("JIRA=flat-value\nNEW_TOKEN=abc\n", encoding="utf-8")
    with pytest.raises(vault.VaultError) as exc:
        vault.import_dotenv(root, source, overwrite=True)
    assert exc.value.code == "VAULT_KIND_IMMUTABLE"
    assert source.exists()
    with pytest.raises(vault.VaultError) as exc:
        vault.import_dotenv(root, source, kind="user_password")
    assert exc.value.code == "VAULT_KIND_INVALID"
    assert vault.load_vault(root)["entries"]["JIRA"]["kind"] == "user_password"


def test_fulfill_typed_request_prompts_fields(env, monkeypatch) -> None:
    root = env.proj_root
    _policy(
        root,
        f'POL:req{{name:"req", agent:"test-executor", project:"{root.name}", '
        f'allow:"request", keys:"JIRA_*", status:"current"}}\n',
    )
    vault.set_secret(
        root, "JIRA_LOGIN", kind="user_password",
        fields={"username": "old", "password": "old"},
    )
    _context(root, "test-executor", "exec-test")
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-test")
    request = vault.request_secret(root, "JIRA_LOGIN", reason="test")
    answers = iter(["alice", "pw"])
    monkeypatch.setattr(getpass, "getpass", lambda prompt="": next(answers))
    result = vault.fulfill_request(root, request["id"])
    assert result["state"] == "used"
    entry = vault.load_vault(root)["entries"]["JIRA_LOGIN"]
    assert entry["kind"] == "user_password"
    assert entry["fields"] == {"username": "alice", "password": "pw"}
