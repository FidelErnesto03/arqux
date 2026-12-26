"""Issue 2026-12-26: `arqux serve` ignored the identity bound by `connect --bind`.

Documented precedence (onboarding kit, AGENTS.md): process env >
`.arqux/onboarding.identity.json` > NO_IDENTITY. The MCP stdio server runs
without an env block on many harnesses, so before this fix every governed
mutation failed with "no resolved identity" even though the workspace had a
valid runtime identity artifact.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from arqux.connect import bind_identity
from arqux.constants import ROLE_AUDITOR, ROLE_GOVERNOR
from arqux.handlers.project import init_project
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext, PermissionDenied

_IDENTITY = """$0

$1: IDENTITY

IDN:{name}{{name:"{display}", status:"current"}}
"""


def _write_identity(ws: Path, name: str, display: str) -> None:
    ident_dir = ws / ".arqux" / "identities"
    ident_dir.mkdir(parents=True, exist_ok=True)
    (ident_dir / f"{name}.cortex").write_text(
        _IDENTITY.format(name=name, display=display), encoding="utf-8"
    )


def _bootstrap(tmp_path: Path) -> tuple[Path, Path]:
    ws = tmp_path / "ws"
    ws.mkdir()
    proj = ws / "proj"
    proj.mkdir()
    gov = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    init_workspace(path=str(ws), ctx=gov)
    init_project(name="proj", path=str(proj), ctx=gov)
    _write_identity(ws, "alfred", "Alfred")
    return ws, proj


def _bind(ws: Path, agent_id: str, role: str = ROLE_GOVERNOR) -> None:
    result = bind_identity(agent_id=agent_id, role=role, path=str(ws))
    assert result["status"] in ("bound", "unchanged"), result


def _clear_identity_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ARQUX_AGENT_ID", raising=False)
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)


def test_runtime_identity_resolves_actor_without_env(tmp_path, monkeypatch):
    ws, proj = _bootstrap(tmp_path)
    _bind(ws, "alfred", ROLE_GOVERNOR)
    monkeypatch.chdir(ws)
    _clear_identity_env(monkeypatch)

    ctx = PermissionContext.from_env()
    assert ctx.agent_id.casefold() == "alfred"
    assert ctx.role == ROLE_GOVERNOR
    assert ctx.is_verified_identity
    assert ctx.identity_source == "runtime_file"
    ctx.check("issue.update")  # governed mutation allowed


def test_env_takes_precedence_over_runtime_file(tmp_path, monkeypatch):
    ws, proj = _bootstrap(tmp_path)
    _bind(ws, "alfred", ROLE_GOVERNOR)
    monkeypatch.chdir(ws)
    monkeypatch.setenv("ARQUX_AGENT_ID", "heimdall")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "auditor")

    ctx = PermissionContext.from_env()
    assert ctx.agent_id.casefold() == "heimdall"
    assert ctx.role == ROLE_AUDITOR
    assert ctx.identity_source == "env"


def test_runtime_identity_must_resolve_to_real_artifact(tmp_path, monkeypatch):
    ws, proj = _bootstrap(tmp_path)
    _bind(ws, "invented", ROLE_GOVERNOR)
    monkeypatch.chdir(ws)
    _clear_identity_env(monkeypatch)

    ctx = PermissionContext.from_env(project_root=ws)
    assert ctx.agent_id == "invented"
    assert not ctx.is_verified_identity
    assert ctx.identity_source == "runtime_file"
    with pytest.raises(PermissionDenied) as exc:
        ctx.check("issue.update")
    assert "identity does not resolve" in str(exc.value)
    ctx.check("issue.list")  # reads stay open


def test_anonymous_env_sentinel_falls_back_to_runtime_file(tmp_path, monkeypatch):
    ws, proj = _bootstrap(tmp_path)
    _bind(ws, "alfred", ROLE_GOVERNOR)
    monkeypatch.chdir(ws)
    monkeypatch.setenv("ARQUX_AGENT_ID", "Anonymous")
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)

    ctx = PermissionContext.from_env()
    assert ctx.agent_id.casefold() == "alfred"
    assert ctx.identity_source == "runtime_file"


def test_missing_runtime_file_stays_anonymous(tmp_path, monkeypatch):
    ws, proj = _bootstrap(tmp_path)
    monkeypatch.chdir(ws)
    _clear_identity_env(monkeypatch)

    ctx = PermissionContext.from_env()
    assert ctx.agent_id == "anonymous"
    assert not ctx.can("issue.update")


def test_uppercase_env_role_is_normalized(tmp_path, monkeypatch):
    monkeypatch.setenv("ARQUX_AGENT_ID", "governor")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "GOVERNOR")
    ctx = PermissionContext.from_env(project_root=tmp_path)
    assert ctx.role == ROLE_GOVERNOR


def test_mcp_wrapper_allows_mutation_with_runtime_identity(tmp_path, monkeypatch):
    from arqux.cortex_out import CortexOUT
    from arqux.server import _wrap_handler

    ws, proj = _bootstrap(tmp_path)
    _bind(ws, "alfred", ROLE_GOVERNOR)
    monkeypatch.chdir(ws)
    _clear_identity_env(monkeypatch)

    def fake_handler(path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
        assert ctx is not None
        assert ctx.agent_id.casefold() == "alfred"
        assert ctx.identity_source == "runtime_file"
        return CortexOUT.work("fake ok", agent=ctx.agent_id)

    wrapped = _wrap_handler("issue.update", fake_handler)
    result = asyncio.run(wrapped(path=str(proj)))
    assert "OUT-WORK" in result, result


def test_denial_message_names_remediation(tmp_path, monkeypatch):
    ws, proj = _bootstrap(tmp_path)
    monkeypatch.chdir(ws)
    _clear_identity_env(monkeypatch)

    ctx = PermissionContext.from_env()
    with pytest.raises(PermissionDenied) as exc:
        ctx.check("issue.update")
    reason = str(exc.value)
    assert "no resolved identity" in reason
    assert "ARQUX_AGENT_ID" in reason
    assert "connect --bind" in reason
    assert "session.context.set" in reason


def test_runtime_identity_file_schema_roundtrip(tmp_path, monkeypatch):
    # The file written by `bind_identity` is exactly what `from_env` reads.
    ws, proj = _bootstrap(tmp_path)
    _bind(ws, "alfred", ROLE_GOVERNOR)
    payload = json.loads((ws / ".arqux" / "onboarding.identity.json").read_text())
    assert payload["agent_id"] == "alfred"
    assert payload["role"] == ROLE_GOVERNOR
