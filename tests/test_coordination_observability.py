from __future__ import annotations

from pathlib import Path

from test_coordination_runs import setup

from arqux.coordination_store import coordination_path
from arqux.handlers.coordination import (
    assignment_create,
    room_create,
    run_activate,
    run_create,
)
from arqux.handlers.indicators import coordination as indicators_coordination
from arqux.permissions import PermissionContext


def test_coordination_indicators_readonly_counts_and_attention(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    room = room_create(ses, conversation_mode="mediated", path=str(proj), ctx=gov)
    assert room.profile == "OUT-WORK"
    room_id = room.fields["room_id"]
    assert assignment_create(ses, "T", "O", "jarvis", path=str(proj), ctx=gov).profile == "OUT-WORK"
    # requested assignment creates attention
    before = coordination_path(proj).read_text(encoding="utf-8")
    out = indicators_coordination(path=str(proj), ctx=gov)
    after = coordination_path(proj).read_text(encoding="utf-8")
    assert out.profile == "OUT-WORK", out
    assert before == after
    assert out.fields["assignments"]["total"] >= 1
    assert out.fields["assignments"]["counts"].get("requested", 0) >= 1
    assert out.fields["rooms"]["open"] >= 1
    assert out.fields["adapters"]["restricted"] == ["handoff"]
    reasons = {(a["kind"], a["reason"]) for a in out.fields["attention"]}
    assert ("assignment", "non_terminal") in reasons
    assert ("room", "mediated_without_mediator") in reasons
    assert ("adapter", "restricted") in reasons
    # add active run as well; no writes by indicator
    rid = run_create(ses, "jarvis", room_id=room_id, path=str(proj), ctx=gov).fields["run_id"]
    assert run_activate(rid, lease_seconds=60, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    out2 = indicators_coordination(path=str(proj), ctx=gov)
    assert out2.fields["runs"]["total"] >= 1
    assert out2.fields["runs"]["counts"].get("active", 0) >= 1
