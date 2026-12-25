"""BLP-006: identidad contextual verificada en el transporte MCP."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from arqux.constants import ROLE_AUDITOR, ROLE_GOVERNOR
from arqux.execution import bind_execution_key, reset_execution_key
from arqux.handlers.project import init_project
from arqux.handlers.session_context import context_set
from arqux.handlers.workspace import init_workspace
from arqux.permissions import (
    PermissionContext,
    resolve_effective_identity,
)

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


def _bootstrap(tmp_path: Path, *, agent: str = "alfred", with_context: bool = True):
    ws = tmp_path / "ws"
    ws.mkdir()
    proj = ws / "proj"
    proj.mkdir()
    gov = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    init_workspace(path=str(ws), ctx=gov)
    init_project(name="proj", path=str(proj), ctx=gov)
    _write_identity(ws, "alfred", "Alfred")
    _write_identity(ws, "heimdall", "Heimdall")
    if with_context:
        ctx_actor = PermissionContext(agent_id=agent, role=ROLE_GOVERNOR)
        out = context_set(
            project="proj",
            scope="CYCLE-TEST",
            blp="BLP-006",
            intent="new",
            path=str(ws),
            ctx=ctx_actor,
        )
        assert out.profile == "OUT-WORK", out.to_text()
    return ws, proj


def _external_ctx(monkeypatch: pytest.MonkeyPatch) -> PermissionContext:
    monkeypatch.delenv("ARQUX_AGENT_ID", raising=False)
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)
    monkeypatch.delenv("ARQUX_EXECUTION_KEY", raising=False)
    ctx = PermissionContext.from_env()
    assert ctx.agent_id == "anonymous"
    assert not ctx.is_verified_identity
    return ctx


def test_env_verified_identity_keeps_precedence(tmp_path: Path, monkeypatch):
    ws, proj = _bootstrap(tmp_path, with_context=False)
    monkeypatch.chdir(proj)
    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "governor")
    ctx = PermissionContext.from_env()
    resolved = resolve_effective_identity(ctx, handler="issue.update", path=str(proj))
    assert resolved is ctx
    assert resolved.identity_source == "env"
    assert resolved.is_verified_identity
    assert resolved.can("issue.update")


def test_context_pointer_resolves_verified_actor_without_env(tmp_path: Path, monkeypatch):
    ws, proj = _bootstrap(tmp_path, agent="alfred")
    ctx = _external_ctx(monkeypatch)
    resolved = resolve_effective_identity(
        ctx, handler="issue.update", path=str(proj)
    )
    assert resolved.agent_id.casefold() == "alfred"
    assert resolved.identity_source == "session_context"
    assert resolved.is_verified_identity
    assert not resolved.unverified
    assert resolved.role == ROLE_GOVERNOR
    assert resolved.can("issue.update")


def test_context_pointer_without_env_resolves_without_execution_key(tmp_path: Path, monkeypatch):
    ws, proj = _bootstrap(tmp_path, agent="alfred")
    # Simulate a harness that has no per-execution binding: the shared
    # workspace pointer in meta-brain ACTIVE_CONTEXT is the fallback.
    token = bind_execution_key(None)
    try:
        ctx = _external_ctx(monkeypatch)
        resolved = resolve_effective_identity(ctx, handler="issue.update", path=str(proj))
    finally:
        reset_execution_key(token)
    assert resolved.agent_id.casefold() == "alfred"
    assert resolved.identity_source == "session_context"
    assert resolved.can("issue.update")


def test_anonymous_without_context_remains_blocked(tmp_path: Path, monkeypatch):
    ws, proj = _bootstrap(tmp_path, with_context=False)
    ctx = _external_ctx(monkeypatch)
    resolved = resolve_effective_identity(ctx, handler="issue.update", path=str(proj))
    assert resolved.agent_id == "anonymous"
    assert not resolved.can("issue.update")
    assert resolved.can("issue.list")


def test_invented_context_agent_does_not_resolve(tmp_path: Path, monkeypatch):
    ws, proj = _bootstrap(tmp_path, agent="robot", with_context=True)
    ctx = _external_ctx(monkeypatch)
    resolved = resolve_effective_identity(ctx, handler="issue.update", path=str(proj))
    assert resolved.agent_id == "anonymous"
    assert not resolved.is_verified_identity
    assert not resolved.can("issue.update")


def test_context_from_another_project_is_not_borrowed(tmp_path: Path, monkeypatch):
    ws, proj = _bootstrap(tmp_path, agent="alfred")
    proj2 = ws / "proj2"
    proj2.mkdir()
    gov = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    init_project(name="proj2", path=str(proj2), ctx=gov)
    ctx = _external_ctx(monkeypatch)
    resolved = resolve_effective_identity(ctx, handler="issue.update", path=str(proj2))
    assert resolved.agent_id == "anonymous"
    assert not resolved.can("issue.update")


def test_auditor_role_is_derived_from_active_identity(tmp_path: Path, monkeypatch):
    ws, proj = _bootstrap(tmp_path, agent="heimdall")
    ctx = _external_ctx(monkeypatch)
    resolved = resolve_effective_identity(ctx, handler="blueprint.update", path=str(proj))
    assert resolved.agent_id.casefold() == "heimdall"
    assert resolved.role == ROLE_AUDITOR
    # BLP-010: heimdall keeps canon grants (issue.update incl.) but the
    # derived auditor role still blocks plan mutations.
    assert not resolved.can("blueprint.update")
    assert resolved.can("issue.update")
    assert resolved.can("issue.list")


def test_mcp_wrapper_resolves_context_identity_before_permission_check(tmp_path: Path, monkeypatch):
    from arqux.cortex_out import CortexOUT
    from arqux.server import _wrap_handler

    ws, proj = _bootstrap(tmp_path, agent="alfred")
    _external_ctx(monkeypatch)

    def fake_handler(path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
        assert ctx is not None
        assert ctx.agent_id.casefold() == "alfred"
        assert ctx.identity_source == "session_context"
        return CortexOUT.work("fake, ok", agent=ctx.agent_id)

    wrapped = _wrap_handler("issue.update", fake_handler)
    result = asyncio.run(wrapped(path=str(proj)))
    assert "OUT-WORK" in result, result
    assert "agent=Alfred" in result or "agent=alfred" in result


def test_mcp_wrapper_rejects_anonymous_mutation_without_context(tmp_path: Path, monkeypatch):
    from arqux.cortex_out import CortexOUT
    from arqux.server import _wrap_handler

    ws, proj = _bootstrap(tmp_path, with_context=False)
    _external_ctx(monkeypatch)

    def fake_handler(path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
        raise AssertionError("must not run")

    wrapped = _wrap_handler("issue.update", fake_handler)
    import inspect

    if inspect.iscoroutinefunction(wrapped):
        result = asyncio.run(wrapped(path=str(proj)))
    else:
        result = wrapped(path=str(proj))
    assert "OUT-ERROR" in result
    assert "PERMISSION_DENIED" in result
