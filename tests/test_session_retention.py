from __future__ import annotations

from pathlib import Path

from arqux.handlers.coordination import assignment_create, session_participant_add
from arqux.handlers.project import init_project
from arqux.handlers.session import close as session_close
from arqux.handlers.session import resume as session_resume
from arqux.handlers.session import status as session_status
from arqux.handlers.session_context import context_set
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext
from arqux.session_identity import list_sessions, next_session_id
from arqux.session_retention import index_path, retention


def _closed_session(tmp_path: Path):
    gov = PermissionContext(agent_id="alfred", role="governor")
    init_workspace(path=str(tmp_path), ctx=gov)
    proj = tmp_path / "proj"
    proj.mkdir()
    init_project(name="proj", path=str(proj), ctx=gov)
    context_set(project="proj", scope="CYCLE-X", intent="new", path=str(tmp_path), ctx=gov)
    ses = list_sessions(proj)[-1]["session_id"]
    closed = session_close(summary="closed for retention", ctx=gov, path=str(proj))
    assert closed.profile == "OUT-WORK", closed
    return proj, ses, gov


def test_retention_preview_apply_monotonic_lookup_and_timelog(tmp_path: Path) -> None:
    proj, ses, gov = _closed_session(tmp_path)
    timelog_dir = proj / ".arqux" / "timelog"
    before_files = sorted(p.name for p in timelog_dir.iterdir())
    p1 = retention(dry_run=True, older_than_days=0, path=str(proj), ctx=gov)
    p2 = retention(dry_run=True, older_than_days=0, path=str(proj), ctx=gov)
    assert p1.profile == "OUT-WORK", p1
    assert p1.fields["confirm_hash"] == p2.fields["confirm_hash"]
    assert ses in p1.fields["selected"]
    assert p1.fields["timelog_refs"]
    # preview required / mismatch / authorization
    assert retention(dry_run=False, older_than_days=0, path=str(proj), ctx=gov).fields["code"] == "SESSION_RETENTION_PREVIEW_REQUIRED"
    assert retention(dry_run=False, older_than_days=0, confirm_hash="nope", authorization_ref="a", path=str(proj), ctx=gov).fields["code"] == "SESSION_RETENTION_CONFIRM_MISMATCH"
    applied = retention(
        dry_run=False, older_than_days=0, confirm_hash=p1.fields["confirm_hash"],
        authorization_ref="msg-1", path=str(proj), ctx=gov,
    )
    assert applied.profile == "OUT-WORK", applied
    archive_file = Path(applied.fields["archive_to"])
    assert archive_file.exists()
    assert Path(applied.fields["backup_to"]).exists()
    assert ses in archive_file.read_text(encoding="utf-8")
    from arqux.handlers.cortex.read_write import verify_handler

    assert verify_handler(str(archive_file)).fields["valid"] is True
    assert ses not in [s["session_id"] for s in list_sessions(proj)]
    # timelog untouched
    assert sorted(p.name for p in timelog_dir.iterdir()) == before_files
    assert any(p.name.startswith(ses + "_") for p in timelog_dir.iterdir())
    # archived lookup and monotonic next id
    st = session_status(session_ref=ses, path=str(proj), ctx=gov)
    assert st.profile == "OUT-WORK" and st.fields.get("archived") is True
    rs = session_resume(session_ref=ses, path=str(proj), ctx=gov)
    assert rs.profile == "OUT-ERROR" and rs.fields.get("code") == "SESSION_ARCHIVED"
    assert next_session_id(proj) != ses
    # index high-water present
    assert index_path(proj).exists()
    assert "high_water" in index_path(proj).read_text(encoding="utf-8")


def test_retention_rejects_open_and_coordination_refs_and_roles(tmp_path: Path) -> None:
    gov = PermissionContext(agent_id="alfred", role="governor")
    init_workspace(path=str(tmp_path), ctx=gov)
    proj = tmp_path / "proj"
    proj.mkdir()
    init_project(name="proj", path=str(proj), ctx=gov)
    context_set(project="proj", scope="CYCLE-X", intent="new", path=str(tmp_path), ctx=gov)
    ses = list_sessions(proj)[-1]["session_id"]
    # open session rejected
    out = retention(dry_run=True, session_refs=ses, path=str(proj), ctx=gov)
    assert out.fields["code"] == "SESSION_NOT_CLOSED"
    # create coordination refs then close session
    (proj / ".arqux" / "identities").mkdir(parents=True, exist_ok=True)
    (proj / ".arqux" / "identities" / "jarvis.cortex").write_text("stub", encoding="utf-8")
    assert session_participant_add(ses, "jarvis", "member", path=str(proj), ctx=gov).profile == "OUT-WORK"
    aid = assignment_create(ses, "T", "O", "jarvis", path=str(proj), ctx=gov).fields["assignment_id"]
    assert aid
    assert session_close(summary="with refs", ctx=gov, path=str(proj)).profile == "OUT-WORK"
    blocked = retention(dry_run=True, session_refs=ses, path=str(proj), ctx=gov)
    assert blocked.profile == "OUT-ERROR" and blocked.fields["code"] == "SESSION_HAS_COORDINATION_REFS"
    # roles
    auditor = PermissionContext(agent_id="heimdall", role="auditor")
    executor = PermissionContext(agent_id="jarvis", role="executor")
    assert retention(dry_run=True, session_refs=ses, path=str(proj), ctx=auditor).fields["code"] == "ROLE_READ_ONLY"
    assert retention(dry_run=True, session_refs=ses, path=str(proj), ctx=executor).fields["code"] == "NOT_AUTHORIZED"
