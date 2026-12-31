"""BLP-011: workspace.lessons completo desde el meta-brain."""
from __future__ import annotations

from pathlib import Path

from arqux.constants import ROLE_GOVERNOR
from arqux.handlers.project import init_project
from arqux.handlers.workspace import init_workspace, lessons
from arqux.permissions import PermissionContext
from arqux.state import crud_add


def _ws(tmp_path: Path):
    ws = tmp_path / "ws"
    ws.mkdir()
    proj = ws / "proj"
    proj.mkdir()
    gov = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    init_workspace(path=str(ws), ctx=gov)
    init_project(name="proj", path=str(proj), ctx=gov)
    return ws, proj, gov


def _add_lesson(meta: Path, name: str, project: str, lesson: str, **extra):
    attrs = {
        "lesson": lesson,
        "source_project": project,
        "type": "process",
        "date": "2026-12-20",
        "status": "current",
        "scope": "workspace",
        "cause": "fixture cause",
        "prevention": "fixture prevention",
        **extra,
    }
    out = crud_add(
        str(meta), "$8", "LNG", name, attrs,
        create_section=True, section_title="LESSONS", force=True,
    )
    assert "error" not in out, out


def test_lessons_are_listed_with_metadata_filter_and_pagination(tmp_path: Path):
    ws, _, _ = _ws(tmp_path)
    meta = ws / ".arqux" / "meta-brain.cortex"
    _add_lesson(
        meta, "lesson_pc",
        "PERSONAL-CORE",
        "Siempre verificar el contrato de sesión antes de escribir el resumen.",
    )
    _add_lesson(
        meta, "lesson_bm",
        "BENCHMARK",
        "Una corrida debe incluir scorecard, traza y evidencia verificable.",
        topic="benchmark",
    )
    _add_lesson(meta, "stub", "PERSONAL-CORE", "corto")

    out = lessons(path=str(ws))
    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields["count"] == 2
    assert out.fields["total"] == 2
    assert out.fields["returned"] == 2
    assert out.fields["filter_project"] == "*"
    entries = out.fields["entries"]
    by_name = {e["name"]: e for e in entries}
    assert set(by_name) == {"lesson_pc", "lesson_bm"}
    pc = by_name["lesson_pc"]
    assert pc["source"] == "workspace"
    assert pc["source_project"] == "PERSONAL-CORE"
    assert pc["type"] == "process"
    assert pc["lesson"].startswith("Siempre verificar")
    assert pc["cause"] == "fixture cause"

    filtered = lessons(project="personal-core", path=str(ws))
    assert filtered.fields["count"] == 1
    assert filtered.fields["entries"][0]["name"] == "lesson_pc"
    assert filtered.fields["filter_project"] == "personal-core"

    page = lessons(limit=1, offset=1, path=str(ws))
    assert page.fields["count"] == 2
    assert page.fields["returned"] == 1
    assert len(page.fields["entries"]) == 1


def test_empty_or_missing_meta_brain_is_honest(tmp_path: Path):
    ws, _, _ = _ws(tmp_path)
    out = lessons(path=str(ws))
    assert out.profile == "OUT-WORK"
    assert out.fields["count"] == 0
    assert out.fields["entries"] == []
    assert out.fields["returned"] == 0
    (ws / ".arqux" / "meta-brain.cortex").unlink()
    missing = lessons(path=str(ws))
    assert missing.profile == "OUT-ERROR"
    assert missing.fields.get("code") == "NOT_FOUND"


def test_invalid_pagination_is_rejected(tmp_path: Path):
    ws, _, _ = _ws(tmp_path)
    assert lessons(limit=-1, path=str(ws)).fields.get("code") == "INVALID_ARGS"
    assert lessons(offset=-2, path=str(ws)).fields.get("code") == "INVALID_ARGS"


def test_knw_elevated_with_provenance_is_listed_and_filterable(tmp_path: Path):
    ws, _, _, = _ws(tmp_path)
    meta = ws / ".arqux" / "meta-brain.cortex"
    attrs = {
        "content": "Knowledge elevated from a project lesson with full provenance.",
        "topic": "learning",
        "status": "active",
        "source_project": "my-proj",
        "source_lesson": "LNG:lesson_a",
        "evidence_ref": "cand_lng_test",
    }
    out = crud_add(
        str(meta), "$3", "KNW", "my_proj_lesson_a", attrs,
        create_section=True, section_title="KNOWLEDGE", force=True,
    )
    assert "error" not in out, out

    listed = lessons(path=str(ws))
    assert listed.profile == "OUT-WORK", listed.to_text()
    by_name = {e["name"]: e for e in listed.fields["entries"]}
    # KNW entries without provenance (template workspace_access) stay out.
    assert set(by_name) == {"my_proj_lesson_a"}
    item = by_name["my_proj_lesson_a"]
    assert item["sigil"] == "KNW"
    assert item["source"] == "workspace"
    assert item["source_project"] == "my-proj"
    assert item["source_lesson"] == "LNG:lesson_a"
    assert item["evidence_ref"] == "cand_lng_test"
    assert item["lesson"].startswith("Knowledge elevated")

    filtered = lessons(project="my-proj", path=str(ws))
    assert filtered.fields["count"] == 1
    other = lessons(project="other-project", path=str(ws))
    assert other.fields["count"] == 0
