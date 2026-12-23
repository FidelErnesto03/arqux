"""Skill resolution: project skills first, workspace skills as fallback."""

from __future__ import annotations

from pathlib import Path

from arqux.handlers.skill import edit_skill, get_skill, list_skills
from arqux.permissions import ROLE_GOVERNOR, PermissionContext


def _ws_and_project(tmp_path: Path) -> tuple[Path, Path]:
    ws = tmp_path / "ws"
    (ws / ".arqux" / "skills").mkdir(parents=True)
    (ws / ".arqux" / "meta-brain.cortex").write_text("$1: CORE\n", encoding="utf-8")
    (ws / ".arqux" / "skills" / "arqux.skill.md").write_text(
        "$0:format{cortex:1.0}\nworkspace content\n", encoding="utf-8"
    )
    proj = ws / "proj"
    (proj / ".arqux").mkdir(parents=True)
    (proj / ".arqux" / "brain.cortex").write_text("$1: CORE\n", encoding="utf-8")
    return ws, proj


def test_list_falls_back_to_workspace_skills(tmp_path: Path) -> None:
    ws, proj = _ws_and_project(tmp_path)
    out = list_skills(path=str(proj))
    assert out.profile == "OUT-WORK"
    assert [s["name"] for s in out.fields["skills"]] == ["arqux"]


def test_get_falls_back_to_workspace_skills(tmp_path: Path) -> None:
    ws, proj = _ws_and_project(tmp_path)
    out = get_skill(name="arqux", path=str(proj))
    assert out.profile == "OUT-WORK"
    assert "workspace content" in out.fields["content"]
    assert out.fields["relative_path"] == "arqux.skill.md"


def test_project_skill_overrides_workspace(tmp_path: Path) -> None:
    ws, proj = _ws_and_project(tmp_path)
    (proj / ".arqux" / "skills").mkdir()
    (proj / ".arqux" / "skills" / "arqux.skill.md").write_text(
        "$0:format{cortex:1.0}\nproject content\n", encoding="utf-8"
    )
    out = get_skill(name="arqux", path=str(proj))
    assert "project content" in out.fields["content"]
    listed = list_skills(path=str(proj))
    assert len(listed.fields["skills"]) == 1
    assert listed.fields["skills"][0]["size"] == len(
        "$0:format{cortex:1.0}\nproject content\n"
    )


def test_edit_edits_existing_workspace_skill_without_copying(tmp_path: Path) -> None:
    ws, proj = _ws_and_project(tmp_path)
    ctx = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    out = edit_skill(name="arqux", content="$0:format{cortex:1.0}\nupdated\n", path=str(proj), ctx=ctx)
    assert out.profile == "OUT-WORK"
    assert "updated" in (ws / ".arqux" / "skills" / "arqux.skill.md").read_text(encoding="utf-8")
    assert not (proj / ".arqux" / "skills" / "arqux.skill.md").exists()
