from __future__ import annotations

from pathlib import Path

from test_coordination_runs import setup

from arqux.coordination_adapter import HandoffAdapter
from arqux.handlers.coordination import (
    adapter_list,
    assignment_accept,
    assignment_create,
    room_create,
    room_set_mode,
    run_activate,
    run_create,
    session_participant_add,
)
from arqux.permissions import PermissionContext


def _ready_run(proj: Path, ses: str, gov: PermissionContext, identity: str = "jarvis"):
    room = room_create(ses, topic="t", path=str(proj), ctx=gov).fields["room_id"]
    aid = assignment_create(ses, "T", "O", identity, work_kind="read", path=str(proj), ctx=gov).fields["assignment_id"]
    owner = PermissionContext(agent_id=identity, role="executor")
    assert assignment_accept(aid, path=str(proj), ctx=owner).profile == "OUT-WORK"
    run = run_create(ses, identity, assignment_id=aid, room_id=room, scope="scope1", path=str(proj), ctx=gov)
    assert run.profile == "OUT-WORK", run
    rid = run.fields["run_id"]
    assert run_activate(rid, path=str(proj), ctx=owner).profile == "OUT-WORK"
    return room, rid, owner


def test_adapter_capabilities_restricted_and_list(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    h = HandoffAdapter()
    assert h.capabilities.channel_read_members is True
    assert h.capabilities.channel_read_audit is False
    assert h.capabilities.restricted is True
    full = HandoffAdapter(channel_read_audit=True)
    assert full.capabilities.restricted is False
    listed = adapter_list(path=str(proj), ctx=gov)
    assert listed.profile == "OUT-WORK"
    assert listed.fields["count"] == 1
    assert listed.fields["adapters"][0]["restricted"] is True


def test_adapter_convoke_deliver_publish_header_binding_and_mediation(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    heimdall = PermissionContext(agent_id="heimdall", role="auditor")
    room_id, rid, _ = _ready_run(proj, ses, gov)
    h = HandoffAdapter()
    conv = h.convoke(rid, ses, room_id, "brief", path=str(proj), ctx=gov)
    assert conv["ok"] is True
    assert conv["header"].startswith("⬡ jarvis | proj | scope1")
    assert conv["anchor"]
    # collaborative deliver by member allowed
    assert h.deliver(rid, "hola", path=str(proj), ctx=PermissionContext(agent_id="seshat", role="executor"))["ok"] is True
    # auditor cannot deliver
    assert h.deliver(rid, "no", path=str(proj), ctx=heimdall)["code"] == "ROLE_READ_ONLY"
    # publish header required and bound
    assert h.publish(rid, "text", "", path=str(proj), ctx=jarvis)["code"] == "ADAPTER_HEADER_REQUIRED"
    assert h.publish(rid, "text", "⬡ seshat | proj | scope1", path=str(proj), ctx=jarvis)["code"] == "ADAPTER_HEADER_MISMATCH"
    assert h.publish(rid, "text", "⬡ jarvis | proj | other", path=str(proj), ctx=jarvis)["code"] == "ADAPTER_HEADER_MISMATCH"
    assert h.publish(rid, "text", "", path=str(proj), ctx=PermissionContext(agent_id="arquitecto", role="governor"))["ok"] is True
    pub = h.publish(rid, "text", "⬡ jarvis | proj | scope1", path=str(proj), ctx=jarvis)
    assert pub["ok"] is True and pub["anchor"] and pub["restricted"] is True
    rep = h.report(rid, "result", "E-1,E-2", path=str(proj), ctx=jarvis)
    assert rep["ok"] is True and rep["evidence_anchors"] == ["E-1", "E-2"]
    # mediated: only mediator/Architect/Governor may deliver
    assert room_set_mode(room_id, "mediated", mediator="jarvis", reason="mode", path=str(proj), ctx=gov).profile == "OUT-WORK"
    assert h.deliver(rid, "again", path=str(proj), ctx=PermissionContext(agent_id="seshat", role="executor"))["code"] == "NOT_AUTHORIZED"
    assert h.deliver(rid, "again", path=str(proj), ctx=jarvis)["ok"] is True


def test_custom_identity_fixture_works_without_name_hardcoding(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    custom = "researcher_x"
    (proj / ".arqux" / "identities" / f"{custom}.cortex").write_text("stub", encoding="utf-8")
    assert session_participant_add(ses, custom, "member", path=str(proj), ctx=gov).profile == "OUT-WORK"
    room_id, rid, owner = _ready_run(proj, ses, gov, identity=custom)
    assert room_id and rid
    h = HandoffAdapter()
    pub = h.publish(rid, "result", f"⬡ {custom} | proj | scope1", path=str(proj), ctx=owner)
    assert pub["ok"] is True
    # read-only role identity cannot mutate even with custom name
    auditor_custom = PermissionContext(agent_id=custom, role="auditor")
    assert h.publish(rid, "no", f"⬡ {custom} | proj | scope1", path=str(proj), ctx=auditor_custom)["code"] in ("ROLE_READ_ONLY", "NOT_AUTHORIZED")
