from __future__ import annotations

from pathlib import Path

from test_coordination_runs import setup

import arqux.handlers.coordination as coord
from arqux.coordination_store import coordination_path, get_run, list_runs
from arqux.handlers.coordination import (
    assignment_accept,
    assignment_create,
    run_activate,
    run_create,
    run_heartbeat,
    run_read,
    run_recover,
)
from arqux.handlers.cortex.read_write import verify_handler
from arqux.permissions import PermissionContext


def test_heartbeat_expiry_stale_read_only_and_recovery(tmp_path: Path, monkeypatch) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    monkeypatch.setattr(coord, "_now_ts", lambda: 1_700_000_000.0)
    aid = assignment_create(ses, "T", "O", "jarvis", path=str(proj), ctx=gov).fields["assignment_id"]
    picking = assignment_accept(aid, path=str(proj), ctx=jarvis)
    assert picking.profile == "OUT-WORK"
    rid = run_create(ses, "jarvis", assignment_id=aid, path=str(proj), ctx=gov).fields["run_id"]
    assert run_activate(rid, lease_seconds=10, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    # renew before expiry
    monkeypatch.setattr(coord, "_now_ts", lambda: 1_700_000_005.0)
    hb = run_heartbeat(rid, lease_seconds=10, path=str(proj), ctx=jarvis)
    assert hb.profile == "OUT-WORK"
    # read after expiry reports effective stale without mutating stored status
    monkeypatch.setattr(coord, "_now_ts", lambda: 1_700_000_020.0)
    read = run_read(rid, path=str(proj), ctx=gov)
    assert read.fields["run"]["lease_expired"] is True
    assert read.fields["run"]["effective_status"] == "stale"
    assert get_run(proj, rid)["status"] == "active"
    # heartbeat on expired marks stale and rejects
    expired = run_heartbeat(rid, path=str(proj), ctx=jarvis)
    assert expired.profile == "OUT-ERROR" and expired.fields["code"] == "RUN_LEASE_EXPIRED"
    assert get_run(proj, rid)["status"] == "stale"
    # only governor/Architect recovers
    assert run_recover(rid, outcome="active", reason="x", path=str(proj), ctx=jarvis).fields["code"] == "NOT_AUTHORIZED"
    rec = run_recover(rid, outcome="active", reason="renew", lease_seconds=30, path=str(proj), ctx=gov)
    assert rec.profile == "OUT-WORK", rec
    assert rec.fields["run"]["status"] == "active"
    # invalid transition when not stale
    assert run_recover(rid, outcome="lost", reason="x", path=str(proj), ctx=gov).fields["code"] == "RUN_INVALID_TRANSITION"
    # expire again and mark lost
    monkeypatch.setattr(coord, "_now_ts", lambda: 1_700_000_100.0)
    lost = run_recover(rid, outcome="lost", reason="gone", path=str(proj), ctx=gov)
    assert lost.profile == "OUT-WORK", lost
    assert lost.fields["run"]["status"] == "lost"
    assert get_run(proj, rid)["lease_until"] == ""
    from arqux.coordination_store import get_assignment
    assert get_assignment(proj, aid)["status"] == "open"
    assert verify_handler(str(coordination_path(proj))).fields["valid"] is True


def test_assignment_complete_active_and_run_close_release_guards(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    aid = assignment_create(ses, "T", "O", "jarvis", path=str(proj), ctx=gov).fields["assignment_id"]
    assert assignment_accept(aid, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    rid = run_create(ses, "jarvis", assignment_id=aid, path=str(proj), ctx=gov).fields["run_id"]
    assert run_activate(rid, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    # close/release blocked while assignment active
    from arqux.handlers.coordination import assignment_complete, run_close, run_release
    assert run_close(rid, path=str(proj), ctx=jarvis).fields["code"] == "RUN_HAS_ACTIVE_ASSIGNMENT"
    assert run_release(rid, path=str(proj), ctx=gov).fields["code"] == "RUN_HAS_ACTIVE_ASSIGNMENT"
    comp = assignment_complete(aid, "evidence", path=str(proj), ctx=jarvis)
    assert comp.profile == "OUT-WORK" and comp.fields["assignment"]["status"] == "done"
    assert comp.fields["assignment"]["owner_run"] == ""
    # now release succeeds, participant left, idempotent
    rel = run_release(rid, evidence="done", path=str(proj), ctx=gov)
    assert rel.profile == "OUT-WORK", rel
    assert rel.fields["run"]["status"] == "closed"
    assert rel.fields["participant"] == "left"
    rel2 = run_release(rid, path=str(proj), ctx=gov)
    assert rel2.profile == "OUT-WORK" and rel2.fields["already_closed"] is True
    from arqux.handlers.coordination import session_participant_list
    listed = session_participant_list(ses, path=str(proj), ctx=gov)
    assert any(p["agent"] == "jarvis" and p["status"] == "left" for p in listed.fields["participants"])
    assert list_runs(proj)[0]["status"] == "closed"
