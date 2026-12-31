"""Regression tests: coordination handlers honour the contextual identity.

Issue 2026-12-28 (Mesa_de_entrada_AI): with the active session identity switched
to jarvis, the coordination handlers resolved the caller from
``PermissionContext.agent_id`` (the authenticated transport actor, alfred)
instead of ``ctx.active_agent`` — ``assignment.read``, ``assignment.accept`` and
``session.participant.list`` denied the owner its own assignment, and
``session.context.set`` reverted the active identity to the transport actor.

AXM:contextual_identity: every operation resolves the identity from the session
context; the transport identity is only a fallback.
"""

from __future__ import annotations

from pathlib import Path

from arqux.handlers.coordination import (
    assignment_accept,
    assignment_create,
    assignment_read,
    session_participant_add,
    session_participant_list,
)
from arqux.handlers.project import init_project
from arqux.handlers.session_context import context_set
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext, apply_active_identity_role
from arqux.session_identity import get_session, list_sessions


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
    (d / "jarvis.cortex").write_text("stub", encoding="utf-8")
    return proj, ses, gov


def _switched(transport_agent: str, active_agent: str, role: str) -> PermissionContext:
    """Emulate the context the MCP wrapper hands to a handler after a switch."""
    return PermissionContext(
        agent_id=transport_agent, role=role, active_agent=active_agent,
    )


def test_switched_identity_reads_accepts_and_lists_own_assignment(tmp_path: Path) -> None:
    proj, ses, gov = _setup(tmp_path)
    assert session_participant_add(ses, "jarvis", "member", path=str(proj), ctx=gov).profile == "OUT-WORK"
    created = assignment_create(
        ses, "T", "O", "jarvis", work_kind="mutate", path=str(proj), ctx=gov,
    )
    aid = created.fields["assignment_id"]

    # Active identity is jarvis; the transport actor remains alfred (server env).
    jarvis_active = _switched("alfred", "jarvis", "executor")
    read = assignment_read(aid, path=str(proj), ctx=jarvis_active)
    assert read.profile == "OUT-WORK", read.to_text()
    listed = session_participant_list(ses, path=str(proj), ctx=jarvis_active)
    assert listed.profile == "OUT-WORK", listed.to_text()
    accepted = assignment_accept(aid, path=str(proj), ctx=jarvis_active)
    assert accepted.profile == "OUT-WORK", accepted.to_text()
    assert accepted.fields["assignment"]["status"] == "open"


def test_context_set_keeps_active_identity(tmp_path: Path) -> None:
    proj, ses, _gov = _setup(tmp_path)
    jarvis_active = _switched("alfred", "jarvis", "executor")
    out = context_set(
        project="proj", scope="CYCLE-X", intent="resumed",
        session_ref=ses, path=str(tmp_path), ctx=jarvis_active,
    )
    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields["header"].startswith("⬡ jarvis")
    session = get_session(proj, ses)
    assert session is not None and session.get("agent") == "jarvis"


def test_wrapper_pointer_drives_coordination_caller(tmp_path: Path) -> None:
    proj, ses, gov = _setup(tmp_path)
    assert session_participant_add(ses, "jarvis", "member", path=str(proj), ctx=gov).profile == "OUT-WORK"
    created = assignment_create(
        ses, "T", "O", "jarvis", work_kind="mutate", path=str(proj), ctx=gov,
    )
    aid = created.fields["assignment_id"]

    # context.set with the active identity writes the pointer naming jarvis.
    context_set(
        project="proj", scope="CYCLE-X", intent="resumed",
        session_ref=ses, path=str(tmp_path),
        ctx=_switched("alfred", "jarvis", "executor"),
    )
    # A fresh server-side context: transport actor alfred, governor env role.
    ctx = PermissionContext(agent_id="alfred", role="governor")
    apply_active_identity_role(ctx, handler="assignment.accept", path=str(proj))
    assert ctx.active_agent == "jarvis"
    assert ctx.role == "executor"
    ctx.check("assignment.accept")
    accepted = assignment_accept(aid, path=str(proj), ctx=ctx)
    assert accepted.profile == "OUT-WORK", accepted.to_text()
    assert accepted.fields["assignment"]["status"] == "open"
