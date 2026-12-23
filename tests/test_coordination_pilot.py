from __future__ import annotations

from pathlib import Path

from test_coordination_runs import setup

from arqux.coordination_adapter import HandoffAdapter
from arqux.coordination_store import coordination_path
from arqux.handlers.coordination import (
    assignment_accept,
    assignment_complete,
    assignment_create,
    room_close,
    room_create,
    room_read,
    run_activate,
    run_create,
    run_release,
    session_participant_add,
)
from arqux.handlers.cortex.read_write import verify_handler
from arqux.permissions import PermissionContext


def test_pilot_end_to_end_with_custom_identity_and_restricted_adapter(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    custom = "hypatia_fixture"
    (proj / ".arqux" / "identities" / f"{custom}.cortex").write_text("stub", encoding="utf-8")
    assert session_participant_add(ses, custom, "member", path=str(proj), ctx=gov).profile == "OUT-WORK"
    owner = PermissionContext(agent_id=custom, role="executor")
    room = room_create(ses, topic="pilot", path=str(proj), ctx=gov)
    assert room.profile == "OUT-WORK"
    room_id = room.fields["room_id"]
    aid = assignment_create(ses, "Pilot", "End to end", custom, work_kind="read", scope="pilot-scope", path=str(proj), ctx=gov).fields["assignment_id"]
    assert assignment_accept(aid, path=str(proj), ctx=owner).profile == "OUT-WORK"
    run = run_create(ses, custom, assignment_id=aid, room_id=room_id, scope="pilot-scope", path=str(proj), ctx=gov)
    assert run.profile == "OUT-WORK", run
    rid = run.fields["run_id"]
    assert run_activate(rid, lease_seconds=60, path=str(proj), ctx=owner).profile == "OUT-WORK"
    adapter = HandoffAdapter()
    assert adapter.capabilities.restricted is True
    conv = adapter.convoke(rid, ses, room_id, "brief for pilot", path=str(proj), ctx=gov)
    assert conv["ok"] is True, conv
    assert f"⬡ {custom} | proj | pilot-scope" == conv["header"]
    assert adapter.deliver(rid, "please execute", path=str(proj), ctx=gov)["ok"] is True
    pub = adapter.publish(rid, "done work", conv["header"], path=str(proj), ctx=owner)
    assert pub["ok"] is True, pub
    rep = adapter.report(rid, "pilot result", evidence_anchors=[pub["anchor"]], path=str(proj), ctx=owner)
    assert rep["ok"] is True
    assert assignment_complete(aid, "pilot-evidence", path=str(proj), ctx=owner).profile == "OUT-WORK"
    closed_run = adapter.close(rid, "released", path=str(proj), ctx=gov)
    assert closed_run["ok"] is True, closed_run
    assert room_close(room_id, "pilot done", path=str(proj), ctx=gov).profile == "OUT-WORK"
    assert room_read(room_id, path=str(proj), ctx=gov).fields["room"]["state"] == "closed"
    assert verify_handler(str(coordination_path(proj))).fields["valid"] is True
    # participant remains saved as left after release; identity not deleted
    from arqux.handlers.coordination import session_participant_list
    listed = session_participant_list(ses, path=str(proj), ctx=gov)
    assert any(p["agent"] == custom and p["status"] == "left" for p in listed.fields["participants"])
    assert run_release(rid, path=str(proj), ctx=gov).fields.get("already_closed") is True
