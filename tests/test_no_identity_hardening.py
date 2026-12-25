"""Endurecimiento del default sin identidad (hallazgo de Heimdall, BLP-005).

Antes: un contexto sin identidad heredaba ROLE_GOVERNOR, así que un proceso
mal configurado era un gobernador anónimo que podía mutar gobierno sin actor.
Ahora: la ausencia de identidad es ausencia de autorización para mutar — la
lectura sigue abierta para no romper diagnósticos.
"""

from __future__ import annotations

import pytest

from arqux.constants import ROLE_AUDITOR, ROLE_EXECUTOR, ROLE_GOVERNOR
from arqux.permissions import (
    MUTATING_HANDLERS,
    PermissionContext,
    PermissionDenied,
)


def _ctx(agent_id: str, role: str = ROLE_GOVERNOR) -> PermissionContext:
    return PermissionContext(agent_id=agent_id, role=role)


@pytest.mark.parametrize("handler", sorted(MUTATING_HANDLERS)[:12])
def test_anonymous_cannot_mutate_any_handler(handler):
    ctx = _ctx("anonymous")
    with pytest.raises(PermissionDenied) as exc:
        ctx.check(handler)
    assert "no resolved identity" in str(exc.value)


def test_empty_identity_is_treated_as_anonymous():
    for bad in ("", "  ", "ANONYMOUS", "Anonymous"):
        with pytest.raises(PermissionDenied):
            _ctx(bad).check("issue.update")


def test_anonymous_keeps_read_access():
    ctx = _ctx("anonymous")
    for read in ("evidence.list", "evidence.read", "workspace.status", "project.status"):
        ctx.check(read)  # no debe lanzar


def test_named_actor_keeps_its_role():
    assert _ctx("alfred").can("issue.update")
    # BLP-010: heimdall's canon grant includes issue.* — plan mutations
    # stay denied; the pure auditor identity keeps zero grants.
    assert _ctx("heimdall", ROLE_AUDITOR).can("issue.update")
    assert not _ctx("heimdall", ROLE_AUDITOR).can("blueprint.update")
    assert not _ctx("auditor", ROLE_AUDITOR).can("issue.update")
    assert _ctx("robot", ROLE_EXECUTOR).can("task.create")


def test_missing_role_defaults_to_executor_not_governor(monkeypatch):
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)
    monkeypatch.setenv("ARQUX_AGENT_ID", "robot")
    ctx = PermissionContext.from_env()
    assert ctx.role == ROLE_EXECUTOR, (
        "el rol privilegiado debe pedirse explícitamente, no heredarse"
    )


def test_anonymous_never_gets_governor_by_absence(monkeypatch):
    monkeypatch.delenv("ARQUX_AGENT_ROLE", raising=False)
    monkeypatch.delenv("ARQUX_AGENT_ID", raising=False)
    ctx = PermissionContext.from_env()
    assert ctx.role != ROLE_GOVERNOR
    assert not ctx.can("issue.update")
