"""Regression tests: a read-only owner accepts and completes its READ work.

Issue 2026-12-28 (Mesa_de_entrada_AI): ``assignment.create`` assigned a
``work_kind=read`` assignment to hypatia (auditor profile) but
``assignment.accept`` was rejected as a mutating handler, leaving the
delegation stuck in ``requested``. Canon (coordinacion-canon §6): only
mutation-requiring assignments are blocked by role; the owner's own read
lifecycle transitions are coordination bookkeeping.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from arqux import coordination_store
from arqux.handlers.coordination import (
    assignment_accept,
    assignment_complete,
    assignment_create,
    session_participant_add,
)
from arqux.handlers.project import init_project
from arqux.handlers.session_context import context_set
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext, PermissionDenied
from arqux.session_identity import list_sessions


def _setup(tmp_path: Path):
    gov = PermissionContext(agent_id="alfred", role="governor")
    init_workspace(path=str(tmp_path), ctx=gov)
    proj = tmp_path / "proj"
    proj.mkdir()
    init_project(name="proj", path=str(proj), ctx=gov)
    context_set(project="proj", scope="CYCLE-X", intent="new", path=str(tmp_path), ctx=gov)
    ses = list_sessions(proj)[-1]["session_id"]
    d = proj / ".arqux" / "identities"
    d.mkdir(parents=True, exist_ok=True)
    for name in ("hypatia", "jarvis"):
        (d / f"{name}.cortex").write_text("stub", encoding="utf-8")
    return proj, ses, gov


def _hypatia_active() -> PermissionContext:
    """Contextual identity hypatia (active) over the governor transport actor."""
    return PermissionContext(
        agent_id="alfred", role="auditor", active_agent="hypatia",
    )


def test_auditor_owner_accepts_and_completes_read_assignment(tmp_path: Path) -> None:
    proj, ses, gov = _setup(tmp_path)
    assert session_participant_add(ses, "hypatia", "member", path=str(proj), ctx=gov).profile == "OUT-WORK"
    created = assignment_create(
        ses, "Revision", "Informe critico", "hypatia", work_kind="read",
        path=str(proj), ctx=gov,
    )
    assert created.profile == "OUT-WORK", created.to_text()
    aid = created.fields["assignment_id"]

    hypatia = _hypatia_active()
    hypatia.check("assignment.accept")
    accepted = assignment_accept(aid, path=str(proj), ctx=hypatia)
    assert accepted.profile == "OUT-WORK", accepted.to_text()
    assert accepted.fields["assignment"]["status"] == "open"

    hypatia.check("assignment.complete")
    done = assignment_complete(aid, "informe-adjunto", path=str(proj), ctx=hypatia)
    assert done.profile == "OUT-WORK", done.to_text()
    assert done.fields["assignment"]["status"] == "done"


def test_auditor_cannot_receive_mutating_work(tmp_path: Path) -> None:
    proj, ses, gov = _setup(tmp_path)
    assert session_participant_add(ses, "hypatia", "member", path=str(proj), ctx=gov).profile == "OUT-WORK"
    out = assignment_create(
        ses, "T", "O", "hypatia", work_kind="mutate", path=str(proj), ctx=gov,
    )
    assert out.profile == "OUT-ERROR"
    assert out.fields["code"] == "ROLE_READ_ONLY"


def test_auditor_cannot_accept_legacy_mutating_assignment(tmp_path: Path) -> None:
    proj, ses, gov = _setup(tmp_path)
    assert session_participant_add(ses, "hypatia", "member", path=str(proj), ctx=gov).profile == "OUT-WORK"
    item, _ = coordination_store.create_assignment(
        proj, session_id=ses, title="T", objective="O", scope="",
        owner_agent="hypatia", requested_by="alfred", work_kind="mutate",
    )
    hypatia = _hypatia_active()
    out = assignment_accept(item["assignment_id"], path=str(proj), ctx=hypatia)
    assert out.profile == "OUT-ERROR"
    assert out.fields["code"] == "ROLE_READ_ONLY"


def test_pure_auditor_identity_stays_sealed(tmp_path: Path) -> None:
    _proj, _ses, _gov = _setup(tmp_path)
    pure = PermissionContext(agent_id="alfred", role="auditor", active_agent="auditor")
    with pytest.raises(PermissionDenied):
        pure.check("assignment.accept")
