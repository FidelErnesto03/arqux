"""Vault tests (BLP-009): crypto, policy, usage, requests, handlers and portal."""

from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path

import pytest

from arqux import vault
from arqux.handlers import vault as vault_handlers


@pytest.fixture
def vpath(tmp_path: Path) -> Path:
    return tmp_path / "vault.key"


@pytest.fixture
def env(arqux_env, monkeypatch, vpath: Path):
    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", str(vpath))
    monkeypatch.setattr(vault, "_is_tty", lambda: True)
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


def _allow_exec(root: Path, binary: str, *, max_per_day: str = "10") -> None:
    _policy(
        root,
        f'POL:exec_test{{name:"exec_test", agent:"test-executor", project:"{root.name}", '
        f'allow:"exec,request", keys:"TEST_*", binaries:"{binary}", '
        f'max_per_day:"{max_per_day}", status:"current"}}\n',
    )


def test_init_creates_key_vault_index_policy(env, vpath: Path) -> None:
    root = env.proj_root
    result = vault.init_vault(root)
    assert result["entries"] == 0
    assert vpath.is_file()
    if os.name == "posix":
        assert stat.S_IMODE(vpath.stat().st_mode) == 0o600
    assert vault.vault_path(root).is_file()
    assert vault.index_path(root).is_file()
    assert vault.policy_path(root).is_file()
    verified = vault.verify_vault(root)
    assert verified["ok"] is True, verified
    assert verified["entries"] == 0
    # key is reused, never regenerated
    before = vpath.read_bytes()
    vault.init_vault(root)
    assert vpath.read_bytes() == before


def test_init_refuses_non_empty_without_reinit(env) -> None:
    root = env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one")
    with pytest.raises(vault.VaultError) as exc:
        vault.init_vault(root)
    assert exc.value.code == "VAULT_ALREADY_INITIALIZED"


def test_set_list_verify_roundtrip(env) -> None:
    root = env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one", note="system", tags=["test"])
    index = vault.read_index(root)
    row = index["entries"][0]
    assert row["name"] == "TEST_A"
    assert "value" not in row
    assert "one" not in json.dumps(index)
    assert vault.get_secret(root, "TEST_A") == "one"
    assert vault.verify_vault(root)["ok"] is True


def test_aad_prevents_cross_project(env, tmp_path: Path) -> None:
    from arqux.handlers.project import init_project

    root = env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one")
    other = tmp_path / "other-proj"
    other.mkdir()
    init_project(name="other-proj", path=str(other), ctx=env.gov_ctx)
    target = vault.vault_path(other)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(vault.vault_path(root).read_bytes())
    target.chmod(0o600)
    with pytest.raises(vault.VaultError) as exc:
        vault.load_vault(other)
    assert exc.value.code in {"VAULT_PROJECT_MISMATCH", "VAULT_CORRUPT"}


def test_import_parses_and_never_echoes_values(env, tmp_path: Path) -> None:
    root = env.proj_root
    vault.init_vault(root)
    source = tmp_path / "credentials"
    source.write_text(
        "# comment\n"
        "TEST_A=one\n"
        "  - TEST_B=two\n"
        "export TEST_C=a=b\n"
        "TEST_D\n"
        "bad-name=value\n",
        encoding="utf-8",
    )
    result = vault.import_dotenv(root, source)
    assert result["imported"] == ["TEST_A", "TEST_B", "TEST_C"]
    assert result["problems"] and result["problems"][0]["line"] == 5
    assert not source.exists()
    assert vault.get_secret(root, "TEST_C") == "a=b"
    archive = Path(result["archive"])
    assert archive.is_file()
    if os.name == "posix":
        assert stat.S_IMODE(archive.stat().st_mode) == 0o600


def test_policy_deny_default(env) -> None:
    root = env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one")
    _policy(root, "POL:default{name:\"default\", effect:\"deny\", status:\"current\"}\n")
    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "test-executor", "TEST_A", "exec", binary=sys.executable)
    assert exc.value.code == "VAULT_POLICY_DENIED"


def test_exec_injects_env_and_denies_shells(env, monkeypatch) -> None:
    root = env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one")
    _allow_exec(root, os.path.realpath(sys.executable))
    _context(root, "test-executor", "exec-test")
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-test")
    code = vault.exec_with_secrets(
        root, ["TEST_A"], [sys.executable, "-c", "import os,sys; sys.exit(0 if os.environ.get('TEST_A') else 2)"]
    )
    assert code == 0

    _policy(
        root,
        f'POL:exec_test{{name:"exec_test", agent:"test-executor", project:"{root.name}", '
        f'allow:"exec", keys:"TEST_*", binaries:"/bin/sh", max_per_day:"10", status:"current"}}\n',
    )
    with pytest.raises(vault.VaultError) as exc:
        vault.exec_with_secrets(root, ["TEST_A"], ["/bin/sh", "-c", "true"])
    assert exc.value.code == "VAULT_BINARY_UNSAFE"


def test_quota_expiry_and_disable(env, monkeypatch) -> None:
    root = env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one")
    _allow_exec(root, os.path.realpath(sys.executable), max_per_day="1")
    _context(root, "test-executor", "exec-test")
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-test")
    cmd = [sys.executable, "-c", "import os; raise SystemExit(0 if os.environ.get('TEST_A') else 1)"]
    assert vault.exec_with_secrets(root, ["TEST_A"], cmd) == 0
    with pytest.raises(vault.VaultError) as exc:
        vault.exec_with_secrets(root, ["TEST_A"], cmd)
    assert exc.value.code == "VAULT_QUOTA_EXCEEDED"

    vault.set_secret(root, "TEST_B", "two", expires_at="2000-01-01")
    with pytest.raises(vault.VaultError) as exc:
        vault.exec_with_secrets(root, ["TEST_B"], cmd)
    assert exc.value.code == "VAULT_EXPIRED"

    vault.disable_secret(root, "TEST_A", True)
    with pytest.raises(vault.VaultError) as exc:
        vault.exec_with_secrets(root, ["TEST_A"], cmd)
    assert exc.value.code == "VAULT_KEY_DISABLED"


def test_request_fulfill_single_use(env, monkeypatch) -> None:
    root = env.proj_root
    vault.init_vault(root)
    _policy(
        root,
        f'POL:req{{name:"req", agent:"test-executor", project:"{root.name}", '
        f'allow:"request", keys:"TEST_*", status:"current"}}\n',
    )
    _context(root, "test-executor", "exec-test")
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-test")
    request = vault.request_secret(root, "TEST_A", reason="test")
    raw = vault._vrq_path(root, request["id"]).read_text(encoding="utf-8")
    assert "value" not in raw
    monkeypatch.setattr("getpass.getpass", lambda prompt="": "secret-value")
    result = vault.fulfill_request(root, request["id"])
    assert result["state"] == "used"
    assert vault.get_secret(root, "TEST_A") == "secret-value"
    with pytest.raises(vault.VaultError) as exc:
        vault.fulfill_request(root, request["id"])
    assert exc.value.code == "VAULT_REQUEST_USED"


def test_write_gate_without_tty(env, monkeypatch) -> None:
    root = env.proj_root
    vault.init_vault(root)
    monkeypatch.setattr(vault, "_is_tty", lambda: False)
    with pytest.raises(vault.VaultError) as exc:
        vault.set_secret(root, "TEST_A", "one")
    assert exc.value.code == "VAULT_WRITE_DENIED"


def test_metadata_secret_rejected(env) -> None:
    root = env.proj_root
    vault.init_vault(root)
    with pytest.raises(vault.VaultError) as exc:
        vault.set_secret(root, "TEST_A", "one", note="token=abcdefghijklmnopqrstuvwx")
    assert exc.value.code == "VAULT_METADATA_SECRET"


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission and symlink semantics")
def test_fs_symlink_and_permissions(env, vpath: Path, tmp_path: Path) -> None:
    root = env.proj_root
    vault.init_vault(root)
    vpath.chmod(0o644)
    with pytest.raises(vault.VaultError) as exc:
        vault.load_vault(root)
    assert exc.value.code == "VAULT_KEY_PERMISSIONS"

    vpath.unlink()
    target = tmp_path / "real.key"
    target.write_bytes(b"x")
    vpath.symlink_to(target)
    with pytest.raises(vault.VaultError) as exc:
        vault.ensure_master_key()
    assert exc.value.code == "VAULT_KEY_SYMLINK"


def test_policy_tamper_detected(env) -> None:
    root = env.proj_root
    vault.init_vault(root)
    path = vault.policy_path(root)
    path.write_text(path.read_text(encoding="utf-8") + "\n# tamper\n", encoding="utf-8")
    path.chmod(0o600)
    result = vault.verify_vault(root)
    assert result["ok"] is False
    assert result["error"] == "VAULT_POLICY_TAMPERED"


def test_handlers_metadata_only_and_no_key(env, monkeypatch) -> None:
    root = env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one")
    out = vault_handlers.secret_list(path=str(root), ctx=env.gov_ctx)
    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields["schema_version"] == 3
    assert out.fields["entries"][0]["name"] == "TEST_A"
    assert "value" not in json.dumps(out.fields)
    assert "one" not in json.dumps(out.fields)

    monkeypatch.setenv("ARQUX_VAULT_KEY_FILE", "/nonexistent/vault.key")
    verified = vault_handlers.secret_verify(path=str(root), ctx=env.gov_ctx)
    assert verified.profile == "OUT-WORK"
    assert verified.fields["crypto_verified"] is False
    assert verified.fields["requires_cli"] is True


def test_portal_allowlist_exposes_only_read_handlers() -> None:
    from arqux.serve_ui import READ_ALLOWLIST

    assert READ_ALLOWLIST["secret_list"] == "secret.list"
    assert READ_ALLOWLIST["secret_verify"] == "secret.verify"


def test_audit_events_are_recorded(env) -> None:
    root = env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one")
    text = (root / ".arqux" / "brain.cortex").read_text(encoding="utf-8")
    assert "vault_init" in text
    assert "vault_write" in text
    assert "one" not in text


def test_doctor_sees_plaintext_and_vault(env) -> None:
    from arqux.doctor import check_vault

    root = env.proj_root
    plain = root / ".config" / "credentials"
    plain.parent.mkdir(parents=True, exist_ok=True)
    plain.write_text("TEST_A=one\n", encoding="utf-8")
    warn = check_vault(root / ".arqux")
    assert warn.status == "warn"
    plain.unlink()
    vault.init_vault(root)
    ok = check_vault(root / ".arqux")
    assert ok.status == "pass", ok.message


def test_identity_binding_requires_execution(env, monkeypatch) -> None:
    root = env.proj_root
    vault.init_vault(root)
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    _context(root, "other-agent", "exec-test")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-test")
    with pytest.raises(vault.VaultError) as exc:
        vault.resolve_exec_actor(root)
    assert exc.value.code == "VAULT_IDENTITY_MISMATCH"
    monkeypatch.delenv("ARQUX_EXECUTION_KEY")
    with pytest.raises(vault.VaultError) as exc:
        vault.resolve_exec_actor(root)
    assert exc.value.code == "VAULT_IDENTITY_REQUIRED"


def test_usage_tamper_detected(env) -> None:
    root = env.proj_root
    vault.init_vault(root)
    path = vault.usage_path(root)
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("counts", {})["x"] = {"TEST_A": 99}
    path.write_text(json.dumps(data), encoding="utf-8")
    path.chmod(0o600)
    result = vault.verify_vault(root)
    assert result["ok"] is False
    assert result["error"] == "VAULT_USAGE_TAMPERED"


def test_strict_security_verifies_agent_hmac(env, monkeypatch) -> None:
    import time

    from arqux.security import AgentIdentity, sign_request

    root = env.proj_root
    vault.init_vault(root)
    _context(root, "test-executor", "exec-test")
    secrets = root / ".arqux" / "secrets"
    secrets.mkdir(parents=True, exist_ok=True)
    key_file = secrets / "test-executor.key"
    key_file.write_text("agent-secret", encoding="utf-8")
    key_file.chmod(0o600)
    signature = sign_request(AgentIdentity("test-executor", "agent-secret"), "vault.exec", b"")
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-test")
    monkeypatch.setenv("ARQUX_STRICT_SECURITY", "1")
    monkeypatch.setenv("ARQUX_AGENT_SIGNATURE", signature)
    monkeypatch.setenv("ARQUX_AGENT_TIMESTAMP", str(int(time.time())))
    assert vault.resolve_exec_actor(root) == ("test-executor", False)
    monkeypatch.setenv("ARQUX_AGENT_SIGNATURE", "deadbeef")
    with pytest.raises(vault.VaultError) as exc:
        vault.resolve_exec_actor(root)
    assert exc.value.code == "VAULT_IDENTITY_UNVERIFIED"


def test_init_does_not_change_arqux_permissions(env) -> None:
    root = env.proj_root
    before = stat.S_IMODE((root / ".arqux").stat().st_mode)
    vault.init_vault(root)
    after = stat.S_IMODE((root / ".arqux").stat().st_mode)
    assert after == before


def test_vault_dir_is_not_orphan(env) -> None:
    from arqux.doctor import check_orphan_dirs

    root = env.proj_root
    vault.init_vault(root)
    result = check_orphan_dirs(root / ".arqux", "project")
    assert result.status == "pass", result.message


def test_version_downgrade_rejected(env) -> None:
    root = env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one")
    path = vault.vault_path(root)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["version"] = 0
    path.write_text(json.dumps(payload), encoding="utf-8")
    path.chmod(0o600)
    with pytest.raises(vault.VaultError) as exc:
        vault.load_vault(root)
    assert exc.value.code == "VAULT_VERSION_DOWNGRADE"


def test_exec_propagates_nonzero_exit(env, monkeypatch) -> None:
    root = env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one")
    _allow_exec(root, os.path.realpath(sys.executable))
    _context(root, "test-executor", "exec-test")
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-test")
    code = vault.exec_with_secrets(root, ["TEST_A"], [sys.executable, "-c", "raise SystemExit(3)"])
    assert code == 3


def test_request_expiry_and_limit(env, monkeypatch) -> None:
    root = env.proj_root
    vault.init_vault(root)
    _policy(
        root,
        f'POL:req{{name:"req", agent:"test-executor", project:"{root.name}", '
        f'allow:"request", keys:"TEST_*", status:"current"}}\n',
    )
    _context(root, "test-executor", "exec-test")
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-test")
    requests = [vault.request_secret(root, "TEST_A") for _ in range(3)]
    with pytest.raises(vault.VaultError) as exc:
        vault.request_secret(root, "TEST_A")
    assert exc.value.code == "VAULT_REQUEST_LIMIT"
    path = vault._vrq_path(root, requests[0]["id"])
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["expires"] = "2000-01-01T00:00:00Z"
    path.write_text(json.dumps(payload), encoding="utf-8")
    path.chmod(0o600)
    with pytest.raises(vault.VaultError) as exc:
        vault.fulfill_request(root, requests[0]["id"])
    assert exc.value.code == "VAULT_REQUEST_EXPIRED"


def test_reveal_human_only(env, monkeypatch) -> None:
    root = env.proj_root
    monkeypatch.delenv("ARQUX_AGENT_ID", raising=False)
    monkeypatch.delenv("ARQUX_EXECUTION_KEY", raising=False)
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one")
    _policy(
        root,
        f'POL:human{{name:"human", agent:"architect", project:"{root.name}", '
        f'allow:"reveal", keys:"TEST_*", human_only:"true", status:"current"}}\n',
    )
    assert vault.reveal_secret(root, "TEST_A") == "one"
    _context(root, "test-executor", "exec-test")
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-test")
    with pytest.raises(vault.VaultError) as exc:
        vault.reveal_secret(root, "TEST_A")
    assert exc.value.code == "VAULT_REVEAL_DENIED"


def test_index_tamper_does_not_reenable(env) -> None:
    root = env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one")
    vault.disable_secret(root, "TEST_A", True)
    path = vault.index_path(root)
    index = json.loads(path.read_text(encoding="utf-8"))
    index["entries"][0]["disabled"] = False
    path.write_text(json.dumps(index), encoding="utf-8")
    path.chmod(0o600)
    with pytest.raises(vault.VaultError) as exc:
        vault.get_secret(root, "TEST_A")
    assert exc.value.code == "VAULT_KEY_DISABLED"


def test_import_error_never_echoes_sentinel(env, tmp_path: Path) -> None:
    root = env.proj_root
    vault.init_vault(root)
    source = tmp_path / "credentials"
    sentinel = "SENTINEL_VALUE_THAT_MUST_NOT_ECHO"
    source.write_text(f"TEST_A=one\n{sentinel}\n", encoding="utf-8")
    result = vault.import_dotenv(root, source)
    assert sentinel not in json.dumps(result)


def test_index_symlink_rejected(env, tmp_path: Path) -> None:
    root = env.proj_root
    vault.init_vault(root)
    index = vault.index_path(root)
    index.unlink()
    target = tmp_path / "index.json"
    target.write_text("{}", encoding="utf-8")
    index.symlink_to(target)
    with pytest.raises(vault.VaultError) as exc:
        vault.read_index(root)
    assert exc.value.code in {"VAULT_KEY_SYMLINK", "VAULT_INDEX_MISSING"}


def test_metadata_read_requires_role_or_rule(env) -> None:
    from arqux.constants import ROLE_EXECUTOR
    from arqux.permissions import PermissionContext

    root = env.proj_root
    vault.init_vault(root)
    ctx = PermissionContext(agent_id="test-executor", role=ROLE_EXECUTOR)
    out = vault_handlers.secret_list(path=str(root), ctx=ctx)
    assert out.profile == "OUT-ERROR"
    assert out.fields["code"] == "VAULT_METADATA_DENIED"


def test_metadata_read_allowed_by_explicit_rule(env) -> None:
    from arqux.constants import ROLE_EXECUTOR
    from arqux.permissions import PermissionContext

    root = env.proj_root
    vault.init_vault(root)
    _policy(
        root,
        'POL:policy_contract{name:"policy_contract", type:"attrs", status:"current"}\n'
        'POL:default{name:"default", effect:"deny", status:"current"}\n'
        'POL:metadata_reader{name:"metadata_reader", agent:"*", project:"*", '
        'read_metadata:"true", status:"current"}\n',
    )
    ctx = PermissionContext(agent_id="test-executor", role=ROLE_EXECUTOR)
    out = vault_handlers.secret_list(path=str(root), ctx=ctx)
    assert out.profile != "OUT-ERROR"
    assert out.fields["schema_version"] == 3


def test_exec_env_returns_binding(env) -> None:
    from arqux.constants import ROLE_EXECUTOR
    from arqux.permissions import PermissionContext

    root = env.proj_root
    vault.init_vault(root)
    execution = "exec-test-key"
    _context(root, "test-executor", execution)
    ctx = PermissionContext(
        agent_id="test-executor", role=ROLE_EXECUTOR, execution_key=execution
    )
    out = vault_handlers.exec_env(path=str(root), ctx=ctx)
    assert out.profile != "OUT-ERROR", out.fields
    assert out.fields["agent"] == "test-executor"
    assert out.fields["project"] == root.name
    assert out.fields["execution"] == execution
    assert "ARQUX_AGENT_ID" in out.fields["shell"]
    assert "ARQUX_EXECUTION_KEY" in out.fields["shell"]
    assert "value" not in json.dumps(out.fields)


def test_exec_env_rejects_agent_mismatch(env) -> None:
    from arqux.constants import ROLE_EXECUTOR
    from arqux.permissions import PermissionContext

    root = env.proj_root
    vault.init_vault(root)
    execution = "exec-test-key"
    _context(root, "test-executor", execution)
    ctx = PermissionContext(
        agent_id="other-agent", role=ROLE_EXECUTOR, execution_key=execution
    )
    out = vault_handlers.exec_env(path=str(root), ctx=ctx)
    assert out.profile == "OUT-ERROR"
    assert out.fields["code"] == "VAULT_IDENTITY_MISMATCH"


def test_ctx_attrs_reads_agent_entry_not_glossary(env) -> None:
    root = env.proj_root
    execution = "exec-abc123"
    path = root / ".arqux" / "contexts" / "exec-abc123-deadbeef.cortex"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "$0:format{cortex:1.0, encoding:UTF-8}\n\n"
        'CTX:ctx_contract{type:"attrs", weight:"M", focus:"value"}\n\n'
        f'$1: CURRENT\nCTX:test-executor{{name:"context",project:"{root.name}",'
        'scope:"CYCLE-01",agent:"test-executor",ses:"SES-TEST"}\n',
        encoding="utf-8",
    )
    attrs = vault.execution_binding(root, execution)
    assert attrs is not None
    assert attrs["agent"] == "test-executor"
    assert attrs["project"] == root.name
    assert attrs["scope"] == "CYCLE-01"


def test_resolve_exec_actor_rejects_project_mismatch(env, monkeypatch) -> None:
    root = env.proj_root
    execution = "exec-test-key"
    _context(root, "test-executor", execution)
    path = root / ".arqux" / "contexts" / f"exec-{execution}-test.cortex"
    path.write_text(
        'CTX:x{agent:"test-executor", project:"OTHER", ses:"SES-TEST"}\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", execution)
    with pytest.raises(vault.VaultError) as exc:
        vault.resolve_exec_actor(root)
    assert exc.value.code == "VAULT_IDENTITY_MISMATCH"


def test_policy_agent_match_is_case_insensitive(env) -> None:
    root = env.proj_root
    vault.init_vault(root)
    _policy(
        root,
        f'POL:exec_test{{name:"exec_test", agent:"alfred", project:"{root.name}", '
        f'allow:"exec", keys:"TEST_*", binaries:"/bin/echo", status:"current"}}\n',
    )
    rule = vault.authorize(root, "Alfred", "TEST_A", "exec", binary="/bin/echo")
    assert rule["name"] == "exec_test"
    assert vault.read_metadata_allowed(root, "Alfred") is False


def test_explain_authorization_reports_denial_reason(env) -> None:
    root = env.proj_root
    vault.init_vault(root)
    _policy(
        root,
        f'POL:exec_test{{name:"exec_test", agent:"alfred", project:"{root.name}", '
        f'allow:"exec", keys:"JENKINS_*", binaries:"/bin/echo", status:"current"}}\n',
    )
    denied = vault.explain_authorization(
        root, "Alfred", "PROMPTS_KEY", "exec", binary="/bin/echo"
    )
    assert denied["decision"] == "deny"
    assert any("key 'PROMPTS_KEY'" in item["reason"] for item in denied["reasons"])
    allowed = vault.explain_authorization(
        root, "Alfred", "JENKINS_USER", "exec", binary="/bin/echo"
    )
    assert allowed["decision"] == "allow"
    assert allowed["rule"]["name"] == "exec_test"


def test_secret_policy_handler_explains_without_values(env) -> None:
    from arqux.constants import ROLE_AUDITOR
    from arqux.permissions import PermissionContext

    root = env.proj_root
    vault.init_vault(root)
    _policy(
        root,
        f'POL:exec_test{{name:"exec_test", agent:"alfred", project:"{root.name}", '
        f'allow:"exec", keys:"JENKINS_*", binaries:"/bin/echo", status:"current"}}\n',
    )
    ctx = PermissionContext(agent_id="auditor", role=ROLE_AUDITOR)
    out = vault_handlers.secret_policy(
        path=str(root),
        agent="Alfred",
        action="exec",
        key="PROMPTS_KEY",
        binary="/bin/echo",
        ctx=ctx,
    )
    assert out.profile != "OUT-ERROR", out.fields
    assert out.fields["decision"] == "deny"
    assert out.fields["rules"][0]["name"] == "exec_test"
    assert any("key 'PROMPTS_KEY'" in item["reason"] for item in out.fields["reasons"])
    assert "value" not in json.dumps(out.fields)


def test_portal_set_edit_remove_preserves_value(env) -> None:
    root = env.proj_root
    vault.init_vault(root)
    vault.set_secret_from_portal(
        root, "TEST_A", "one", note="first", tags=["deploy"], rotation_days=30
    )
    data = vault.load_vault(root)
    assert data["entries"]["TEST_A"]["value"] == "one"
    index = vault.read_index(root)
    row = next(item for item in index["entries"] if item["name"] == "TEST_A")
    assert row["rotation_days"] == 30
    assert row["tags"] == ["deploy"]

    vault.set_secret_from_portal(root, "TEST_A", "", note="second")
    data = vault.load_vault(root)
    assert data["entries"]["TEST_A"]["value"] == "one"
    assert data["entries"]["TEST_A"]["note"] == "second"

    vault.remove_secret_from_portal(root, "TEST_A")
    assert "TEST_A" not in vault.load_vault(root)["entries"]


def test_portal_set_requires_value_for_new_and_reports_missing_remove(env) -> None:
    root = env.proj_root
    vault.init_vault(root)
    with pytest.raises(vault.VaultError) as exc:
        vault.set_secret_from_portal(root, "TEST_A", "")
    assert exc.value.code == "VAULT_VALUE_EMPTY"
    with pytest.raises(vault.VaultError) as exc:
        vault.remove_secret_from_portal(root, "TEST_A")
    assert exc.value.code == "VAULT_SECRET_NOT_FOUND"


def test_cli_policy_add_writes_rule(env) -> None:
    from click.testing import CliRunner

    from arqux.cli import main

    root = env.proj_root
    vault.init_vault(root)
    result = CliRunner().invoke(
        main,
        [
            "vault", "policy", "add",
            "--path", str(root),
            "--name", "exec_test",
            "--agent", "alfred",
            "--allow", "exec",
            "--keys", "TEST_*",
            "--binaries", "/bin/echo",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "rule=exec_test" in result.output
    assert vault.authorize(root, "Alfred", "TEST_A", "exec", binary="/bin/echo")["name"] == "exec_test"


def test_policy_add_requires_tty(env, monkeypatch) -> None:
    root = env.proj_root
    vault.init_vault(root)
    monkeypatch.setattr(vault, "_is_tty", lambda: False)
    with pytest.raises(vault.VaultError) as exc:
        vault.add_policy_rule(
            root, name="exec_test", agent="alfred", allow="exec", binaries="/bin/echo"
        )
    assert exc.value.code == "VAULT_WRITE_DENIED"


def test_policy_add_replaces_rule_and_validates_binaries(env) -> None:
    root = env.proj_root
    vault.init_vault(root)
    first = vault.add_policy_rule(
        root,
        name="exec_test",
        agent="alfred",
        allow="exec",
        keys="TEST_*",
        binaries="/bin/echo",
    )
    assert first["rules"] == 1
    assert vault.authorize(root, "Alfred", "TEST_A", "exec", binary="/bin/echo")["name"] == "exec_test"
    second = vault.add_policy_rule(
        root,
        name="exec_test",
        agent="alfred",
        allow="exec",
        keys="OTHER_*",
        binaries="/bin/echo",
    )
    assert second["rules"] == 1
    with pytest.raises(vault.VaultError) as exc:
        vault.authorize(root, "Alfred", "TEST_A", "exec", binary="/bin/echo")
    assert exc.value.code == "VAULT_POLICY_DENIED"
    with pytest.raises(vault.VaultError) as exc:
        vault.add_policy_rule(
            root, name="bad", agent="alfred", allow="exec", binaries="/usr/bin/sh"
        )
    assert exc.value.code == "VAULT_BINARY_UNSAFE"


def test_request_policy_denies_key_outside_allowlist(env, monkeypatch) -> None:
    root = env.proj_root
    vault.init_vault(root)
    _policy(
        root,
        f'POL:req{{name:"req", agent:"test-executor", project:"{root.name}", '
        f'allow:"request", keys:"TEST_*", status:"current"}}\n',
    )
    _context(root, "test-executor", "exec-test")
    monkeypatch.setenv("ARQUX_AGENT_ID", "test-executor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "exec-test")
    with pytest.raises(vault.VaultError) as exc:
        vault.request_secret(root, "OTHER_KEY")
    assert exc.value.code == "VAULT_POLICY_DENIED"


def test_portal_bridge_metadata_reads_as_auditor(env) -> None:
    """The human portal reads names/status even without an MCP read_metadata rule."""
    from arqux.constants import ROLE_EXECUTOR
    from arqux.permissions import PermissionContext
    from arqux.serve_ui import _dispatch

    root = env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one")
    ctx = PermissionContext(agent_id="portal", role=ROLE_EXECUTOR)
    fields = _dispatch("secret_list", {"path": root.name}, str(env.ws_root), ctx)
    assert fields["total"] == 1
    assert "value" not in json.dumps(fields)


def test_portal_bridge_dispatches_secret_list(env) -> None:
    from arqux.serve_ui import _dispatch

    root = env.proj_root
    vault.init_vault(root)
    vault.set_secret(root, "TEST_A", "one")
    fields = _dispatch("secret_list", {"path": root.name}, str(env.ws_root), env.gov_ctx)
    assert fields["schema_version"] == 3
    assert fields["project"] == root.name
    assert fields["entries"][0]["name"] == "TEST_A"
    assert "value" not in json.dumps(fields)
