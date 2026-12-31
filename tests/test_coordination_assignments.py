from __future__ import annotations

from pathlib import Path

from arqux.coordination_store import coordination_path
from arqux.handlers.coordination import (
    assignment_accept,
    assignment_cancel,
    assignment_create,
    assignment_read,
    assignment_transfer,
    session_participant_add,
    session_participant_remove,
)
from arqux.handlers.cortex.read_write import verify_handler
from arqux.handlers.project import init_project
from arqux.handlers.session_context import context_set
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext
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
    for name in ("jarvis", "heimdall", "seshat"):
        (d / f"{name}.cortex").write_text("stub", encoding="utf-8")
    return proj, ses, gov


def test_assignment_idempotence_transitions_and_verify(tmp_path: Path) -> None:
    proj, ses, gov = _setup(tmp_path)
    assert session_participant_add(ses, "jarvis", "member", path=str(proj), ctx=gov).profile == "OUT-WORK"
    assert session_participant_add(ses, "heimdall", "auditor", path=str(proj), ctx=gov).profile == "OUT-WORK"
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    heimdall = PermissionContext(agent_id="heimdall", role="auditor")
    r1 = assignment_create(ses, "T", "O", "jarvis", work_kind="mutate", operation_ref="op-1", path=str(proj), ctx=gov)
    r2 = assignment_create(ses, "T", "O", "jarvis", work_kind="mutate", operation_ref="op-1", path=str(proj), ctx=gov)
    assert r1.profile == "OUT-WORK" and r2.profile == "OUT-WORK"
    assert r1.fields["assignment_id"] == r2.fields["assignment_id"]
    assert r2.fields["applied"] is False
    aid = r1.fields["assignment_id"]
    # remove owner with requested assignment is blocked
    busy = session_participant_remove(ses, "jarvis", path=str(proj), ctx=gov)
    assert busy.profile == "OUT-ERROR" and busy.fields["code"] == "PARTICIPANT_BUSY"
    # auditor cannot mutate; mutating work cannot be assigned to an auditor
    assert assignment_create(ses, "X", "X", "jarvis", path=str(proj), ctx=heimdall).fields["code"] == "ROLE_READ_ONLY"
    aud_mut = assignment_create(ses, "M", "M", "heimdall", work_kind="mutate", path=str(proj), ctx=gov)
    assert aud_mut.profile == "OUT-ERROR" and aud_mut.fields["code"] == "ROLE_READ_ONLY"
    # read work assigned to an auditor may be accepted by its owner
    aud_read = assignment_create(ses, "R", "R", "heimdall", work_kind="read", path=str(proj), ctx=gov)
    assert aud_read.profile == "OUT-WORK"
    assert assignment_accept(aud_read.fields["assignment_id"], path=str(proj), ctx=heimdall).profile == "OUT-WORK"
    # accept twice is invalid
    assert assignment_accept(aid, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    assert assignment_accept(aid, path=str(proj), ctx=jarvis).fields["code"] == "ASSIGNMENT_INVALID_TRANSITION"
    # transfer to active participant; inactive/nonmember rejected
    r3 = assignment_create(ses, "T2", "O2", "jarvis", work_kind="read", path=str(proj), ctx=gov)
    aid3 = r3.fields["assignment_id"]
    assert assignment_transfer(aid3, "seshat", path=str(proj), ctx=gov).fields["code"] == "PARTICIPANT_NOT_FOUND"
    tr = assignment_transfer(aid3, "heimdall", path=str(proj), ctx=gov)
    assert tr.profile == "OUT-WORK" and tr.fields["assignment"]["status"] == "requested"
    # cancel and read
    assert assignment_cancel(aid3, "stop", path=str(proj), ctx=gov).profile == "OUT-WORK"
    assert assignment_read(aid3, path=str(proj), ctx=gov).profile == "OUT-WORK"
    # CORTEX artifact is verifiable
    ver = verify_handler(str(coordination_path(proj)))
    assert ver.profile == "OK" and ver.fields["valid"] is True


def test_machinery_descriptions_declare_preconditions_and_order() -> None:
    from arqux.handlers import REGISTRY

    desc = {name: REGISTRY[name].description for name in (
        "assignment.create",
        "assignment.accept",
        "run.create",
        "run.activate",
        "run.heartbeat",
        "blueprint.claim",
        "blueprint.task",
    )}
    assert "assignment.accept" in desc["assignment.create"]
    assert "requested->open" in desc["assignment.accept"]
    assert "open" in desc["run.create"] and "run.activate" in desc["run.create"]
    assert "without ASN" in desc["run.activate"]
    assert "run.activate" in desc["run.heartbeat"]
    assert "in_progress" in desc["blueprint.claim"] and "blueprint.task" in desc["blueprint.claim"]
    assert "blueprint.claim" in desc["blueprint.task"] and "claimed" in desc["blueprint.task"]
