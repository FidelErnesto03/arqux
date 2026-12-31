from __future__ import annotations

from pathlib import Path

from arqux.handlers.coordination import (
    assignment_accept,
    assignment_create,
    run_activate,
    run_close,
    run_create,
    run_list,
    run_pause,
    run_read,
    run_resume,
    session_participant_add,
)
from arqux.handlers.project import init_project
from arqux.handlers.session_context import context_set
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext
from arqux.session_identity import list_sessions


def setup(tmp_path: Path):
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
    for name, role in (("jarvis", "member"), ("heimdall", "auditor"), ("seshat", "member")):
        assert session_participant_add(ses, name, role, path=str(proj), ctx=gov).profile == "OUT-WORK"
    return proj, ses, gov


def test_run_create_activate_binding_uniqueness_and_room(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    assert run_create(ses, "jarvis", path=str(proj), ctx=jarvis).fields["code"] == "NOT_AUTHORIZED"
    assert run_create(ses, "jarvis", room_id="ROOM001", path=str(proj), ctx=gov).fields["code"] == "ROOM_NOT_FOUND"
    aid = assignment_create(ses, "T", "O", "jarvis", work_kind="mutate", path=str(proj), ctx=gov).fields["assignment_id"]
    assert assignment_accept(aid, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    run = run_create(ses, "jarvis", assignment_id=aid, path=str(proj), ctx=gov)
    assert run.profile == "OUT-WORK", run
    rid = run.fields["run_id"]
    assert run.fields["run"]["status"] == "requested"
    # titular cannot authorize allow_parallel
    assert run_activate(rid, allow_parallel=True, reason="x", path=str(proj), ctx=jarvis).fields["code"] == "NOT_AUTHORIZED"
    act = run_activate(rid, lease_seconds=60, path=str(proj), ctx=jarvis)
    assert act.profile == "OUT-WORK", act
    assert act.fields["run"]["status"] == "active"
    assert act.fields["run"]["lease_until"]
    from arqux.coordination_store import get_assignment
    a = get_assignment(proj, aid)
    assert a["status"] == "active" and a["owner_run"] == rid and a["lease_until"]
    # uniqueness active/paused
    r2 = run_create(ses, "jarvis", path=str(proj), ctx=gov).fields["run_id"]
    assert run_activate(r2, path=str(proj), ctx=jarvis).fields["code"] == "RUN_IDENTITY_BUSY"
    par = run_activate(r2, allow_parallel=True, reason="parallel review", path=str(proj), ctx=gov)
    assert par.profile == "OUT-WORK", par
    assert par.fields["run"]["allow_parallel"] == "true"
    assert run_close(r2, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    # list/read computed view
    assert run_read(rid, path=str(proj), ctx=gov).fields["run"]["status"] == "active"
    assert run_list(session_ref=ses, path=str(proj), ctx=gov).fields["count"] >= 1


def test_run_pause_resume_clears_and_rebinds_lease_and_assignment(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    aid = assignment_create(ses, "T", "O", "jarvis", path=str(proj), ctx=gov).fields["assignment_id"]
    assert assignment_accept(aid, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    rid = run_create(ses, "jarvis", assignment_id=aid, path=str(proj), ctx=gov).fields["run_id"]
    assert run_activate(rid, lease_seconds=30, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    pause = run_pause(rid, reason="break", path=str(proj), ctx=jarvis)
    assert pause.profile == "OUT-WORK", pause
    assert pause.fields["run"]["status"] == "paused"
    assert pause.fields["run"]["lease_until"] == ""
    from arqux.coordination_store import get_assignment
    a = get_assignment(proj, aid)
    assert a["status"] == "open" and a["owner_run"] == "" and a["lease_until"] == ""
    assert run_activate(rid, path=str(proj), ctx=jarvis).fields["code"] == "RUN_INVALID_TRANSITION"
    assert run_resume(rid, lease_seconds=45, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    a2 = get_assignment(proj, aid)
    assert a2["status"] == "active" and a2["owner_run"] == rid
    assert run_list(status="active", session_ref=ses, path=str(proj), ctx=gov).fields["count"] == 1


def test_asn_not_open_errors_include_missing_step_and_next_command(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    jarvis = PermissionContext(agent_id="jarvis", role="executor")
    aid = assignment_create(ses, "T", "O", "jarvis", path=str(proj), ctx=gov).fields["assignment_id"]
    # run.create with a requested (not accepted) assignment -> ASN_NOT_OPEN
    bad = run_create(ses, "jarvis", assignment_id=aid, path=str(proj), ctx=gov)
    assert bad.profile == "OUT-ERROR"
    assert bad.fields["code"] == "ASN_NOT_OPEN"
    assert bad.fields["missing_step"] == "assignment.accept"
    assert f"assignment.accept(assignment_ref='{aid}')" in bad.fields["next_command"]

    # accept -> create RUN -> cancel assignment before activate -> ASN_NOT_OPEN
    assert assignment_accept(aid, path=str(proj), ctx=jarvis).profile == "OUT-WORK"
    rid = run_create(ses, "jarvis", assignment_id=aid, path=str(proj), ctx=gov).fields["run_id"]
    from arqux.handlers.coordination import assignment_cancel

    assert assignment_cancel(aid, "cancelado", path=str(proj), ctx=gov).profile == "OUT-WORK"
    bad2 = run_activate(rid, path=str(proj), ctx=jarvis)
    assert bad2.fields["code"] == "ASN_NOT_OPEN"
    assert bad2.fields["missing_step"] == "assignment.accept"
    assert f"assignment.accept(assignment_ref='{aid}')" in bad2.fields["next_command"]


def test_every_asn_not_open_call_exposes_missing_step_and_next_command() -> None:
    import ast
    from pathlib import Path

    src = Path(__file__).resolve().parent.parent / "src/arqux/handlers/coordination.py"
    tree = ast.parse(src.read_text(encoding="utf-8"))
    found = 0
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "_error"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and node.args[0].value == "ASN_NOT_OPEN"
        ):
            found += 1
            keywords = {kw.arg: kw.value for kw in node.keywords}
            assert "missing_step" in keywords, f"line {node.lineno}: missing_step absent"
            assert "next_command" in keywords, f"line {node.lineno}: next_command absent"
            for key in ("missing_step", "next_command"):
                value = keywords[key]
                if isinstance(value, ast.Constant):
                    assert str(value.value).strip(), f"line {node.lineno}: {key} empty"
    assert found >= 8, f"expected >=8 ASN_NOT_OPEN call sites, found {found}"
