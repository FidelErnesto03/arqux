from __future__ import annotations

from pathlib import Path

from arqux.coordination_store import coordination_path, list_assignments
from arqux.handlers.coordination import (
    assignment_accept,
    assignment_cancel,
    assignment_complete,
    assignment_create,
    assignment_list,
    assignment_read,
    assignment_reject,
    assignment_transfer,
    session_participant_add,
    session_participant_list,
    session_participant_remove,
)
from arqux.handlers.project import init_project
from arqux.handlers.session_context import context_set
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext
from arqux.session_identity import list_sessions
from arqux.session_shared import timelog_reference
from arqux.timelog_store import list_timelogs, open_block, parse_document


def _setup(tmp_path: Path):
    ctx = PermissionContext(agent_id="alfred", role="governor")
    ws = tmp_path
    init_workspace(path=str(ws), ctx=ctx)
    proj = ws / "proj"
    proj.mkdir()
    init_project(name="proj", path=str(proj), ctx=ctx)
    res = context_set(project="proj", scope="CYCLE-X", intent="new", path=str(ws), ctx=ctx)
    assert res.profile == "OUT-WORK"
    sessions = list_sessions(proj)
    return ws, proj, sessions[-1]["session_id"], ctx


def _add_identity(proj: Path, name: str) -> None:
    d = proj / ".arqux" / "identities"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.cortex").write_text("stub", encoding="utf-8")


def test_shared_session_participants_and_timelog_reference(tmp_path: Path) -> None:
    _, proj, ses, ctx = _setup(tmp_path)
    _add_identity(proj, "jarvis")
    r = session_participant_add(ses, "jarvis", "member", path=str(proj), ctx=ctx)
    assert r.profile == "OUT-WORK", r
    assert r.fields["kind"] == "shared"
    assert r.fields["active_count"] == 1
    listed = session_participant_list(ses, path=str(proj), ctx=ctx)
    assert listed.fields["timelog_ref"].startswith(ses)
    assert listed.fields["timelog_ref_valid"] is True
    r2 = session_participant_remove(ses, "jarvis", "done", path=str(proj), ctx=ctx)
    assert r2.profile == "OUT-WORK"
    assert r2.fields["participants"][0]["status"] == "left"
    assert r2.fields["participants"][0]["left_at"]
    # left is retained and active count returns to zero
    assert r2.fields["active_count"] == 0


def test_participant_limit_and_reference_validation(tmp_path: Path) -> None:
    _, proj, ses, ctx = _setup(tmp_path)
    _add_identity(proj, "jarvis")
    for i in range(32):
        name = f"agent{i}"
        _add_identity(proj, name)
        r = session_participant_add(ses, name, "member", path=str(proj), ctx=ctx)
        assert r.profile == "OUT-WORK", (i, r)
    r = session_participant_add(ses, "jarvis", "member", path=str(proj), ctx=ctx)
    assert r.profile == "OUT-ERROR"
    assert r.fields.get("code") == "SESSION_PARTICIPANT_LIMIT"
    # corrupt timelog ref is reported, not silently rewritten
    session = list_sessions(proj)[-1]
    name, err = timelog_reference({**session, "timelog": "../escape.cortex"})
    assert name == "" and err == "SESSION_TIMELOG_REF_INVALID"
    # legacy missing timelog derives from session_id + date
    name2, err2 = timelog_reference({**session, "timelog": ""})
    assert name2.startswith(ses) and err2 is None
    # no automatic pruning: session close/update leaves timelog in place
    assert any(p.name.startswith(ses) for p in (proj / ".arqux" / "timelog").iterdir())


def test_timelog_activity_attribution_optional_roundtrip(tmp_path: Path) -> None:
    _, proj, ses, _ = _setup(tmp_path)
    res = open_block(proj, ses, operation_ref="work-1", agent="jarvis", run_id="RUN001")
    assert res.get("applied") is True
    doc = parse_document((proj / ".arqux" / "timelog" / f"{_timelog_name(proj, ses)}").read_text())
    block = doc["blocks"]["work_1"]
    assert block["agent"] == "jarvis"
    assert block["run_id"] == "RUN001"


def _timelog_name(proj: Path, ses: str) -> str:
    # iterdir() has no ordering guarantee and the session's .cortex.lock
    # sidecar (empty, persistent by design) also matches the prefix; when the
    # filesystem yielded the lock first the test parsed an empty file and
    # failed with KeyError (flaky on CI). list_timelogs only returns
    # canonical .cortex names, sorted oldest-first.
    return next(n for n in list_timelogs(proj) if n.startswith(ses + "_"))


def test_assignment_lifecycle_and_permissions(tmp_path: Path) -> None:
    _, proj, ses, gov = _setup(tmp_path)
    _add_identity(proj, "jarvis")
    _add_identity(proj, "heimdall")
    assert session_participant_add(ses, "jarvis", "member", path=str(proj), ctx=gov).profile == "OUT-WORK"
    assert session_participant_add(ses, "heimdall", "auditor", path=str(proj), ctx=gov).profile == "OUT-WORK"
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    heimdall = PermissionContext(agent_id="heimdall", role="auditor")
    created = assignment_create(ses, "Titulo", "Objetivo", "jarvis", work_kind="mutate", path=str(proj), ctx=gov)
    assert created.profile == "OUT-WORK", created
    aid = created.fields["assignment_id"]
    assert created.fields["assignment"]["status"] == "requested"
    # wrong owner cannot accept
    wrong = assignment_accept(aid, path=str(proj), ctx=gov)
    assert wrong.profile == "OUT-ERROR" and wrong.fields.get("code") == "NOT_AUTHORIZED"
    # auditor cannot accept mutating work; its own read work is acceptable
    aud_mut = assignment_create(ses, "Mut", "Objetivo", "heimdall", work_kind="mutate", path=str(proj), ctx=gov)
    assert aud_mut.profile == "OUT-ERROR" and aud_mut.fields.get("code") == "ROLE_READ_ONLY"
    aud_created = assignment_create(ses, "Read", "Objetivo", "heimdall", work_kind="read", path=str(proj), ctx=gov)
    assert aud_created.profile == "OUT-WORK"
    acc_aud = assignment_accept(aud_created.fields["assignment_id"], path=str(proj), ctx=heimdall)
    assert acc_aud.profile == "OUT-WORK" and acc_aud.fields["assignment"]["status"] == "open"
    # owner accepts, participant remove blocked, complete
    acc = assignment_accept(aid, path=str(proj), ctx=jarvis)
    assert acc.profile == "OUT-WORK", acc
    assert acc.fields["assignment"]["status"] == "open"
    busy = session_participant_remove(ses, "jarvis", path=str(proj), ctx=gov)
    assert busy.profile == "OUT-ERROR" and busy.fields.get("code") == "PARTICIPANT_BUSY"
    comp = assignment_complete(aid, "evidence-1", path=str(proj), ctx=jarvis)
    assert comp.profile == "OUT-WORK", comp
    assert comp.fields["assignment"]["status"] == "done"
    assert "evidence-1" in comp.fields["assignment"]["evidence_refs"]
    # reject / transfer / cancel
    c2 = assignment_create(ses, "T2", "Obj2", "jarvis", path=str(proj), ctx=gov)
    aid2 = c2.fields["assignment_id"]
    rej = assignment_reject(aid2, "no", path=str(proj), ctx=jarvis)
    assert rej.profile == "OUT-WORK" and rej.fields["assignment"]["status"] == "cancelled"
    c3 = assignment_create(ses, "T3", "Obj3", "jarvis", work_kind="read", path=str(proj), ctx=gov)
    aid3 = c3.fields["assignment_id"]
    tr = assignment_transfer(aid3, "heimdall", path=str(proj), ctx=gov)
    assert tr.profile == "OUT-WORK"
    assert tr.fields["assignment"]["owner_agent"] == "heimdall"
    assert tr.fields["assignment"]["status"] == "requested"
    c3c = assignment_cancel(aid3, "stop", path=str(proj), ctx=gov)
    assert c3c.profile == "OUT-WORK" and c3c.fields["assignment"]["status"] == "cancelled"
    assert assignment_read(aid, path=str(proj), ctx=gov).profile == "OUT-WORK"
    assert assignment_list(session_ref=ses, path=str(proj), ctx=gov).fields["count"] == 4
    assert coordination_path(proj).exists()
    assert len(list_assignments(proj)) == 4
