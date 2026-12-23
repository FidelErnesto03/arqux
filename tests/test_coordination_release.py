from __future__ import annotations

from pathlib import Path

from test_coordination_runs import setup

from arqux.handlers.coordination import (
    assignment_accept,
    assignment_cancel,
    assignment_create,
    run_activate,
    run_close,
    run_create,
    run_pause,
    run_release,
)
from arqux.permissions import PermissionContext


def test_release_blocked_by_other_run_and_close_does_not_mark_left(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    rid = run_create(ses, "jarvis", path=str(proj), ctx=gov).fields["run_id"]
    assert run_activate(rid, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    # second run parallel, then paused => release must conflict
    rid2 = run_create(ses, "jarvis", path=str(proj), ctx=gov).fields["run_id"]
    assert run_activate(rid2, allow_parallel=True, reason="parallel", path=str(proj), ctx=gov).profile == "OUT-WORK"
    assert run_pause(rid2, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    rel = run_release(rid, path=str(proj), ctx=gov)
    assert rel.profile == "OUT-ERROR" and rel.fields["code"] == "RUN_IDENTITY_BUSY"
    assert run_close(rid2, path=str(proj), ctx=gov).profile == "OUT-WORK"
    # close does NOT mark participant left
    assert run_close(rid, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    from arqux.handlers.coordination import session_participant_list
    listed = session_participant_list(ses, path=str(proj), ctx=gov)
    assert any(p["agent"] == "jarvis" and p["status"] == "active" for p in listed.fields["participants"])


def test_release_only_governor_and_cancel_active_assignment(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    heimdall = PermissionContext(agent_id="heimdall", role="auditor")
    aid = assignment_create(ses, "T", "O", "jarvis", path=str(proj), ctx=gov).fields["assignment_id"]
    assert assignment_accept(aid, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    rid = run_create(ses, "jarvis", assignment_id=aid, path=str(proj), ctx=gov).fields["run_id"]
    assert run_activate(rid, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    # auditor and titular cannot release
    assert run_release(rid, path=str(proj), ctx=heimdall).fields["code"] == "ROLE_READ_ONLY"
    assert run_release(rid, path=str(proj), ctx=jarvis).fields["code"] == "NOT_AUTHORIZED"
    assert run_activate(rid, path=str(proj), ctx=heimdall).fields["code"] == "ROLE_READ_ONLY"
    # cancel active assignment clears lease and allows release
    can = assignment_cancel(aid, "stop", path=str(proj), ctx=gov)
    assert can.profile == "OUT-WORK", can
    assert can.fields["assignment"]["status"] == "cancelled"
    assert can.fields["assignment"]["owner_run"] == ""
    assert run_release(rid, evidence="cancelled", path=str(proj), ctx=gov).profile == "OUT-WORK"
