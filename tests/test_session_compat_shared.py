from __future__ import annotations

from pathlib import Path

from arqux.config_schema import spec_for
from arqux.handlers.coordination import session_participant_add, session_participant_list
from arqux.handlers.cortex.maintenance import archive_handler
from arqux.handlers.project import init_project
from arqux.handlers.session_context import context_set
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext
from arqux.session_identity import list_sessions
from arqux.session_shared import ses_size_bytes, timelog_reference

MAX_SES_BYTES = spec_for("session.max_ses_bytes").default


def _setup(tmp_path: Path):
    gov = PermissionContext(agent_id="alfred", role="governor")
    init_workspace(path=str(tmp_path), ctx=gov)
    proj = tmp_path / "proj"
    proj.mkdir()
    init_project(name="proj", path=str(proj), ctx=gov)
    context_set(project="proj", scope="CYCLE-X", intent="new", path=str(tmp_path), ctx=gov)
    d = proj / ".arqux" / "identities"
    d.mkdir(parents=True, exist_ok=True)
    (d / "jarvis.cortex").write_text("stub", encoding="utf-8")
    return proj, gov


def test_solo_session_reads_default_and_shared_metadata_under_budget(tmp_path: Path) -> None:
    proj, gov = _setup(tmp_path)
    ses = list_sessions(proj)[-1]["session_id"]
    listed = session_participant_list(ses, path=str(proj), ctx=gov)
    assert listed.profile == "OUT-WORK"
    assert listed.fields["kind"] == "solo"
    assert listed.fields["participants"] == []
    r = session_participant_add(ses, "jarvis", "member", path=str(proj), ctx=gov)
    assert r.profile == "OUT-WORK"
    updated = list_sessions(proj)[-1]
    assert updated.get("kind") == "shared"
    assert ses_size_bytes(updated) <= MAX_SES_BYTES
    # reference is canonical and derived for legacy missing field
    name, err = timelog_reference(updated)
    assert err is None and name.startswith(ses + "_") and name.endswith(".cortex")
    name2, err2 = timelog_reference({**updated, "timelog": ""})
    assert err2 is None and name2 == name
    # corrupt reference is rejected without rewriting
    bad, bad_err = timelog_reference({**updated, "timelog": "/tmp/escape.cortex"})
    assert bad == "" and bad_err == "SESSION_TIMELOG_REF_INVALID"
    from arqux.session_shared import update_session_fields
    update_session_fields(proj, ses, {"timelog": "/tmp/escape.cortex"})
    corrupt = session_participant_list(ses, path=str(proj), ctx=gov)
    assert corrupt.profile == "OUT-ERROR" and corrupt.fields["code"] == "SESSION_TIMELOG_REF_INVALID"
    update_session_fields(proj, ses, {"timelog": name})
    # timelog survives shared mutation
    assert any(p.name == name for p in (proj / ".arqux" / "timelog").iterdir())
    # manual archive preserves SES attrs and never deletes the timelog
    preview = archive_handler(str(proj), names=f"SES:{ses}", dry_run=True)
    assert preview.profile == "OUT-WORK", preview
    applied = archive_handler(
        str(proj), names=f"SES:{ses}", dry_run=False,
        confirm_hash=preview.fields["preview_hash"],
    )
    assert applied.profile == "OUT-WORK", applied
    archive_path = Path(applied.fields["archive_to"])
    archived_text = archive_path.read_text(encoding="utf-8")
    assert f"SES:{ses}" in archived_text
    assert f'timelog:"{name}"' in archived_text
    assert any(p.name == name for p in (proj / ".arqux" / "timelog").iterdir())


def test_metadata_budget_rejects_with_actionable_error(tmp_path: Path) -> None:
    proj, gov = _setup(tmp_path)
    ses = list_sessions(proj)[-1]["session_id"]
    d = proj / ".arqux" / "identities"
    seen_error = None
    for i in range(40):
        agent = "longagent" + ("x" * 50) + str(i)
        (d / f"{agent}.cortex").write_text("stub", encoding="utf-8")
        r = session_participant_add(ses, agent, "member", path=str(proj), ctx=gov)
        if r.profile == "OUT-ERROR":
            seen_error = r.fields.get("code")
            break
    assert seen_error in ("SESSION_METADATA_TOO_LARGE", "SESSION_PARTICIPANT_LIMIT")
