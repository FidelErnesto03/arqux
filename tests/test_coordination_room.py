from __future__ import annotations

from pathlib import Path

from test_coordination_runs import setup

from arqux.handlers.coordination import (
    room_close,
    room_create,
    room_list,
    room_read,
    room_set_mode,
    session_participant_add,
    session_participant_remove,
)
from arqux.permissions import PermissionContext


def test_room_live_membership_privacy_modes_and_close(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    heimdall = PermissionContext(agent_id="heimdall", role="auditor")
    outsider = PermissionContext(agent_id="outsider", role="executor")
    assert room_create(ses, ctx=jarvis, path=str(proj)).fields["code"] == "NOT_AUTHORIZED"
    created = room_create(ses, topic="coord", mediator="jarvis", channel_ref="chan-opaque", path=str(proj), ctx=gov)
    assert created.profile == "OUT-WORK", created
    rid = created.fields["room_id"]
    assert created.fields["room"]["conversation_mode"] == "collaborative"
    # member and auditor read; non-member denied
    assert room_read(rid, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    assert room_read(rid, path=str(proj), ctx=heimdall).profile == "OUT-WORK"
    assert room_read(rid, path=str(proj), ctx=outsider).fields["code"] == "NOT_AUTHORIZED"
    # live membership: add outsider => access; remove => denied
    (proj / ".arqux" / "identities" / "outsider.cortex").write_text("stub", encoding="utf-8")
    assert session_participant_add(ses, "outsider", "member", path=str(proj), ctx=gov).profile == "OUT-WORK"
    read_after_add = room_read(rid, path=str(proj), ctx=outsider)
    assert read_after_add.profile == "OUT-WORK"
    assert any(p["agent"] == "outsider" for p in read_after_add.fields["room"]["participants"])
    assert session_participant_remove(ses, "outsider", "left", path=str(proj), ctx=gov).profile == "OUT-WORK"
    assert room_read(rid, path=str(proj), ctx=outsider).fields["code"] == "NOT_AUTHORIZED"
    # mode/mediator only governor/Architect
    assert room_set_mode(rid, "mediated", mediator="jarvis", reason="focus", path=str(proj), ctx=jarvis).fields["code"] == "NOT_AUTHORIZED"
    changed = room_set_mode(rid, "mediated", mediator="jarvis", reason="focus", path=str(proj), ctx=gov)
    assert changed.profile == "OUT-WORK", changed
    assert changed.fields["room"]["conversation_mode"] == "mediated"
    assert changed.fields["room"]["mediator"] == "jarvis"
    assert room_list(session_ref=ses, mode="mediated", path=str(proj), ctx=gov).fields["count"] == 1
    closed = room_close(rid, "done", path=str(proj), ctx=gov)
    assert closed.profile == "OUT-WORK" and closed.fields["room"]["state"] == "closed"
    assert room_read(rid, path=str(proj), ctx=heimdall).fields["room"]["state"] == "closed"
