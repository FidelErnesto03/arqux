"""CYCLE-21 transport HMAC and role-default regressions."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from arqux.constants import ROLE_AUDITOR, ROLE_EXECUTOR
from arqux.permissions import PermissionContext, Role
from arqux.security import (
    AgentIdentity,
    request_payload,
    sign_request,
    verify_transport_hmac,
)

ROOT = Path(__file__).resolve().parent.parent


_WRONG_SECRET = "wrong-transport-secret"  # inert fixture — bound to a name, never a literal at a credential site


def _signed_ctx(secret: str = "transport-secret") -> tuple[PermissionContext, dict]:
    kwargs = {"kind": "artifact", "payload": "release", "task_id": "T-001"}
    timestamp = int(time.time())
    signature = sign_request(
        AgentIdentity(agent_id="jarvis", secret=secret),
        "evidence.record",
        request_payload(kwargs),
        timestamp=timestamp,
    )
    ctx = PermissionContext(
        agent_id="jarvis",
        role=ROLE_EXECUTOR,
        signature=signature,
        timestamp=timestamp,
    )
    return ctx, kwargs


def test_request_payload_is_deterministic() -> None:
    assert request_payload({"b": 2, "a": 1}) == '{"a":1,"b":2}'


def test_valid_hmac_marks_context_verified(monkeypatch) -> None:
    monkeypatch.setenv("ARQUX_AGENT_SECRET", "transport-secret")
    ctx, kwargs = _signed_ctx()
    ok, reason = verify_transport_hmac(ctx, "evidence.record", kwargs)
    assert ok is True and reason is None
    assert ctx.verified is True


def test_invalid_hmac_is_denied(monkeypatch) -> None:
    monkeypatch.setenv("ARQUX_AGENT_SECRET", "transport-secret")
    ctx, kwargs = _signed_ctx(secret=_WRONG_SECRET)
    ok, reason = verify_transport_hmac(ctx, "evidence.record", kwargs)
    assert ok is False
    assert "mismatch" in (reason or "").lower()


def test_missing_hmac_strict_is_denied(monkeypatch) -> None:
    monkeypatch.setenv("ARQUX_STRICT_SECURITY", "1")
    ctx = PermissionContext(agent_id="jarvis", role=ROLE_EXECUTOR)
    ok, reason = verify_transport_hmac(ctx, "evidence.record", {"task_id": "T-001"})
    assert ok is False
    assert "ARQUX_AGENT_SIGNATURE" in (reason or "")


def test_missing_hmac_legacy_warns(monkeypatch) -> None:
    monkeypatch.delenv("ARQUX_STRICT_SECURITY", raising=False)
    ctx = PermissionContext(agent_id="jarvis", role=ROLE_EXECUTOR)
    with pytest.warns(RuntimeWarning):
        ok, reason = verify_transport_hmac(ctx, "evidence.record", {"task_id": "T-001"})
    assert ok is True and reason is None


def test_transport_wiring_is_present() -> None:
    assert "verify_transport_hmac" in (ROOT / "src/arqux/server.py").read_text(encoding="utf-8")
    assert "verify_transport_hmac" in (ROOT / "src/arqux/cli.py").read_text(encoding="utf-8")


def test_invalid_role_falls_back_to_auditor(monkeypatch) -> None:
    monkeypatch.setenv("ARQUX_AGENT_ID", "jarvis")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "auditr")
    with pytest.warns(RuntimeWarning):
        ctx = PermissionContext.from_env(project_root=ROOT)
    assert ctx.role == ROLE_AUDITOR


def test_role_from_env_defaults_to_executor(monkeypatch) -> None:
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)
    assert Role.from_env() == Role.EXECUTOR
