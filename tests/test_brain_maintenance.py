"""Maintenance and assisted-learning handlers (EXPERTA issues 2026-12-09).

Covers the acceptance criteria of:
  * "Brain sin mantenimiento seguro" — archive, session compaction, stats.
  * "Motor de aprendizaje: consolidacion LNG->KNW" — inventory, coverage,
    atomic consolidation, placeholder filtering, user_validated candidates.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from arqux.constants import OUT_ERROR, OUT_WORK
from arqux.core.learning.algorithms import detect_candidates
from arqux.core.learning.document import from_cortex_dict
from arqux.cortex.reader import cortex_to_dict
from arqux.handlers.cortex.checkpoint import checkpoint_handler
from arqux.handlers.cortex.entries import (
    entry_delete_handler,
    entry_get_handler,
    entry_list_handler,
    file_validate_handler,
)
from arqux.handlers.cortex.maintenance import (
    archive_handler,
    brain_stats_handler,
    compact_sessions_handler,
    consolidate_handler,
    coverage_handler,
    inventory_handler,
)

BRAIN = """$0

$1: FOCUS
FCS:current{what:"tests", status:"current"}

$7: ACTIVE_CONTEXT
AUD:E_0001{kind:"session", date:"2026-01-01", event:"E-0001", result:"alpha"}
AUD:E_0002{kind:"note", date:"2026-01-02", event:"E-0002", result:"beta"}
AUD:E_0003{kind:"note", date:"2026-01-03", event:"E-0003", result:"gamma"}

$8: LESSONS
LNG:lab311_cfg{type:"process", cause:"LAB-311 setup", lesson:"La config de LAB-311 vive en el handler deploy_config y usa INFRA-77", prevention:"verificar LAB-311 antes de desplegar", date:"2026-01-01", status:"current"}
LNG:lab311_env{type:"process", cause:"LAB-311 env", lesson:"El entorno LAB-311 requiere la ruta /opt/lab311/config", prevention:"usar LAB-311", date:"2026-01-02", status:"current"}
LNG:lab311_docs{type:"rule", cause:"LAB-311 docs", lesson:"Los documentos de LAB-311 siguen el formato 2026-01-02", prevention:"revisar LAB-311", date:"2026-01-03", status:"current"}

$10: KNOWLEDGE
KNW:existing{topic:"existing", content:"already here", status:"current"}

$11: PULSE
AUD:E_0900{event:"E-0900", kind:"note", task:"-", agent:"alfred", result:"pulse", evidence:"pulse", date:"2026-01-04"}

$12: SESSIONS
SES:SES016{state:"closed", closed:"2026-01-01T10:00:00Z", blps:"BLP-001", decisions:"dec-a", gaps:"gap-a", timelog:"SES016.cortex"}
SES:SES017{state:"closed", closed:"2026-01-02T10:00:00Z", blp:"BLP-004", blps:"BLP-002", decisions:"dec-b", gaps:"gap-b", timelog:"SES017.cortex"}
SES:SES018{state:"closed", closed:"2026-01-03T10:00:00Z", blps:"BLP-003", decisions:"dec-c", gaps:"gap-c", timelog:"SES018.cortex"}
SES:SES040{state:"open", blps:"BLP-009", timelog:"SES040.cortex"}
"""


@pytest.fixture
def project(tmp_path: Path) -> Path:
    arqux = tmp_path / ".arqux"
    arqux.mkdir()
    (arqux / "brain.cortex").write_text(BRAIN, encoding="utf-8")
    return tmp_path


def _brain(project: Path) -> Path:
    return project / ".arqux" / "brain.cortex"


def _names(project: Path, sigil: str) -> list[str]:
    doc = cortex_to_dict(_brain(project).read_text(encoding="utf-8"))
    return [
        str(entry.get("name"))
        for _sid, _sec, entry in (
            (section.get("id"), section, entry)
            for section in doc.get("sections", [])
            for entry in section.get("entries") or []
        )
        if str(entry.get("sigil", "")).upper() == sigil
    ]


def _aud_kinds(project: Path) -> list[str]:
    doc = cortex_to_dict(_brain(project).read_text(encoding="utf-8"))
    return [
        str(entry["attrs"].get("kind"))
        for section in doc.get("sections", [])
        for entry in section.get("entries") or []
        if entry.get("sigil") == "AUD" and isinstance(entry.get("attrs"), dict)
    ]


def _audit_section(project: Path, kind: str) -> str:
    doc = cortex_to_dict(_brain(project).read_text(encoding="utf-8"))
    for section in doc.get("sections", []):
        for entry in section.get("entries") or []:
            attrs = entry.get("attrs")
            if entry.get("sigil") == "AUD" and isinstance(attrs, dict) and attrs.get("kind") == kind:
                return str(section.get("title") or "")
    return ""


class TestArchive:
    def test_dry_run_apply_and_integrity(self, project: Path) -> None:
        preview = archive_handler(str(project), sigil="AUD", date_to="2026-01-02")
        assert preview.profile == OUT_WORK, preview.to_text()
        assert preview.fields["count"] == 2
        hashes = {item["sha256"] for item in preview.fields["entries"]}
        assert len(hashes) == 2

        # The approval hash must not depend on the clock.
        again = archive_handler(str(project), sigil="AUD", date_to="2026-01-02")
        assert again.fields["preview_hash"] == preview.fields["preview_hash"]

        applied = archive_handler(
            str(project), sigil="AUD", date_to="2026-01-02",
            dry_run=False, confirm_hash=preview.fields["preview_hash"],
        )
        assert applied.profile == OUT_WORK, applied.to_text()
        assert "E_0001" not in _names(project, "AUD")
        assert "E_0002" not in _names(project, "AUD")
        assert "E_0003" in _names(project, "AUD")
        assert "archive" in _aud_kinds(project)
        assert _audit_section(project, "archive") == "PULSE"

        archive_path = Path(applied.fields["archive_to"])
        archived = cortex_to_dict(archive_path.read_text(encoding="utf-8"))
        archived_names = [
            entry.get("name")
            for section in archived.get("sections", [])
            for entry in section.get("entries") or []
            if entry.get("sigil") == "AUD"
        ]
        assert {"E_0001", "E_0002"} <= set(archived_names)

        assert file_validate_handler(str(archive_path)).fields["total_duplicates"] == 0
        assert file_validate_handler(str(_brain(project))).fields["total_duplicates"] == 0

    def test_entry_get_points_to_history(self, project: Path) -> None:
        preview = archive_handler(str(project), names="AUD:E_0001")
        archive_handler(
            str(project), names="AUD:E_0001",
            dry_run=False, confirm_hash=preview.fields["preview_hash"],
        )
        out = entry_get_handler(str(_brain(project)), "AUD:E_0001")
        assert out.profile == OUT_ERROR
        assert out.fields["code"] == "NOT_FOUND"
        pointer = out.fields["archived"]
        assert pointer["name"] == "E_0001"
        assert Path(pointer["path"]).is_file()

    def test_failure_between_copy_and_removal_leaves_brain_intact(
        self, project: Path, monkeypatch,
    ) -> None:
        import arqux.handlers.cortex.maintenance as maintenance

        before = _brain(project).read_text(encoding="utf-8")
        preview = archive_handler(str(project), sigil="AUD")
        real = maintenance.atomic_write_text
        calls = {"n": 0}

        def flaky(text, path, **kwargs):
            calls["n"] += 1
            if calls["n"] >= 2:  # archive copy is call 1; brain write is call 2
                raise OSError("injected failure")
            return real(text, path, **kwargs)

        monkeypatch.setattr(maintenance, "atomic_write_text", flaky)
        out = archive_handler(
            str(project), sigil="AUD",
            dry_run=False, confirm_hash=preview.fields["preview_hash"],
        )
        assert out.profile == OUT_ERROR
        assert _brain(project).read_text(encoding="utf-8") == before

    def test_requires_a_filter(self, project: Path) -> None:
        out = archive_handler(str(project))
        assert out.profile == OUT_ERROR
        assert out.fields["code"] == "INVALID_ARGS"

    def test_archive_to_brain_is_rejected(self, project: Path) -> None:
        out = archive_handler(
            str(project), names="AUD:E_0001", archive_to=str(_brain(project)),
        )
        assert out.profile == OUT_ERROR
        assert out.fields["code"] == "INVALID_ARGS"
        assert "E_0001" in _names(project, "AUD")

    def test_rollback_failure_is_reported_not_raised(self, project: Path) -> None:
        import arqux.handlers.cortex.maintenance as maintenance

        brain = _brain(project)
        before = brain.read_text(encoding="utf-8")
        doc = cortex_to_dict(before)
        real = maintenance.atomic_write_text
        calls = {"n": 0, "rollback_backup": None}

        def flaky(text, path, **kwargs):
            calls["n"] += 1
            if calls["n"] >= 2:
                calls["rollback_backup"] = kwargs.get("keep_backup")
                raise OSError("injected rollback failure")
            return real(text, path, **kwargs)

        monkeypatch_target = maintenance.atomic_write_text
        try:
            maintenance.atomic_write_text = flaky
            result, error = maintenance._write_brain_verified(
                brain, before, doc,
                allowed_sections={str(s.get("id")) for s in doc.get("sections", [])},
                verify=lambda _post: "forced verification failure",
            )
        finally:
            maintenance.atomic_write_text = monkeypatch_target
        assert result is None
        assert "ROLLBACK FAILED" in error
        assert calls["rollback_backup"] is False


class TestBrainStats:
    def test_counts_and_candidates(self, project: Path) -> None:
        out = brain_stats_handler(str(project), age_days=1, max_entries=2)
        assert out.profile == OUT_WORK, out.to_text()
        assert out.fields["by_sigil"]["AUD"] == 4
        assert out.fields["by_sigil"]["LNG"] == 3
        assert out.fields["total_entries"] >= 10
        reasons = {item["reason"] for item in out.fields["archive_candidates"]}
        assert any("older than" in reason for reason in reasons)
        assert any("exceeds" in reason for reason in reasons)


class TestInventory:
    def test_pagination_budget_and_full_names(self, project: Path) -> None:
        seen: list[str] = []
        cursor: int | None = None
        for _ in range(10):
            out = inventory_handler(
                str(project), page=1, page_size=2, max_chars=1200, offset=cursor,
            )
            assert out.profile == OUT_WORK, out.to_text()
            assert out.fields["chars"] <= 1200
            names = [item["name"] for item in out.fields["entries"]]
            assert all(":" not in name for name in names)
            seen.extend(names)
            cursor = out.fields["next_offset"]
            if cursor is None:
                break
        assert sorted(seen) == ["lab311_cfg", "lab311_docs", "lab311_env"]

    def test_page_mode_does_not_skip_entries(self, project: Path) -> None:
        seen: list[str] = []
        for page in (1, 2, 3):
            out = inventory_handler(
                str(project), page=page, page_size=1, max_chars=1200,
            )
            seen.extend(item["name"] for item in out.fields["entries"])
        assert len(seen) == len(set(seen)) == 3

    def test_tiny_budget_is_rejected_not_ignored(self, project: Path) -> None:
        out = inventory_handler(str(project), max_chars=10)
        assert out.profile == OUT_ERROR
        assert out.fields["code"] == "INVALID_ARGS"

    def test_budget_does_not_skip_entries(self, tmp_path: Path) -> None:
        arqux = tmp_path / ".arqux"
        arqux.mkdir()
        entries = "\n".join(
            f'LNG:lesson_{i:03d}{{type:"process", cause:"same cause", '
            f'lesson:"repeated lesson with overlapping distinctive words and LAB-311 references", '
            f'prevention:"same prevention", date:"2026-01-01", status:"current"}}'
            for i in range(40)
        )
        brain = arqux / "brain.cortex"
        brain.write_text("$0\n\n$8: LESSONS\n" + entries + "\n", encoding="utf-8")

        seen: list[str] = []
        cursor: int | None = None
        for _ in range(50):
            out = inventory_handler(
                str(brain), page_size=30, max_chars=6000, offset=cursor,
                overlap_threshold=0.9,
            )
            assert out.profile == OUT_WORK, out.to_text()
            assert out.fields["chars"] <= 6000
            seen.extend(item["name"] for item in out.fields["entries"])
            cursor = out.fields["next_offset"]
            if cursor is None:
                break
        assert sorted(seen) == sorted(f"lesson_{i:03d}" for i in range(40))

    def test_offset_payload_respects_budget_exactly(self, tmp_path: Path) -> None:
        arqux = tmp_path / ".arqux"
        arqux.mkdir()
        entries = "\n".join(
            f'LNG:lesson_{i:02d}{{type:"process", cause:"same cause", '
            f'lesson:"same repeated lesson text for overlap detection", '
            f'prevention:"same prevention", date:"2026-01-01", status:"current"}}'
            for i in range(20)
        )
        brain = arqux / "brain.cortex"
        brain.write_text("$0\n\n$8: LESSONS\n" + entries + "\n", encoding="utf-8")

        out = inventory_handler(
            str(brain), offset=9, max_chars=800, overlap_threshold=0.05,
        )
        assert out.profile == OUT_WORK, out.to_text()
        keys = [
            "sigil", "page", "page_size", "total", "returned", "next_offset",
            "next_page", "chars", "max_chars", "entries", "overlaps", "hints",
        ]
        payload = {key: out.fields[key] for key in keys}
        assert out.fields["chars"] == len(json.dumps(payload))
        assert out.fields["chars"] <= 800

    def test_non_ascii_budget_is_strict_under_default_serialization(self, tmp_path: Path) -> None:
        arqux = tmp_path / ".arqux"
        arqux.mkdir()
        text = "lección repetida con acentuación y símbolos → ñ á é í ó ú"
        entries = "\n".join(
            f'LNG:leccion_{i:02d}{{type:"process", cause:"{text}", '
            f'lesson:"{text}", prevention:"{text}", date:"2026-01-01", status:"current"}}'
            for i in range(10)
        )
        brain = arqux / "brain.cortex"
        brain.write_text("$0\n\n$8: LESSONS\n" + entries + "\n", encoding="utf-8")

        out = inventory_handler(
            str(brain), offset=5, max_chars=800, overlap_threshold=0.05,
        )
        assert out.profile == OUT_WORK, out.to_text()
        keys = [
            "sigil", "page", "page_size", "total", "returned", "next_offset",
            "next_page", "chars", "max_chars", "entries", "overlaps", "hints",
        ]
        payload = {key: out.fields[key] for key in keys}
        assert out.fields["chars"] == len(json.dumps(payload))
        assert len(json.dumps(payload)) <= 800
        assert len(json.dumps(payload, ensure_ascii=False)) <= out.fields["chars"]

    def test_page_mode_budget_error_is_governed(self, tmp_path: Path) -> None:
        arqux = tmp_path / ".arqux"
        arqux.mkdir()
        brain = arqux / "brain.cortex"
        long_name = "x" * 1400
        brain.write_text(
            "$0\n\n$8: LESSONS\n"
            f'LNG:{long_name}{{type:"process", cause:"c", lesson:"l", prevention:"p"}}\n',
            encoding="utf-8",
        )
        for page in (2, 3):
            out = inventory_handler(
                str(brain), page=page, page_size=10, max_chars=800,
            )
            assert out.profile == OUT_ERROR, out.to_text()
            assert out.fields["code"] == "INVALID_ARGS"


class TestCoverage:
    def test_reports_omitted_identifiers(self, project: Path) -> None:
        out = coverage_handler(
            str(project),
            content="La config vive en deploy_config.",
            source_lng="lab311_cfg",
        )
        assert out.profile == OUT_WORK, out.to_text()
        missing = out.fields["coverage"][0]["missing"]
        assert "LAB-311" in missing.get("tickets", [])
        assert "INFRA-77" in missing.get("tickets", [])


class TestConsolidate:
    def test_atomic_consolidation(self, project: Path) -> None:
        preview = consolidate_handler(
            str(project),
            name="lab311_full",
            content="LAB-311 usa deploy_config, INFRA-77 y /opt/lab311/config; formato 2026-01-02.",
            source_lng="lab311_cfg,lab311_env,lab311_docs",
        )
        assert preview.profile == OUT_WORK, preview.to_text()
        assert preview.fields["coverage"]

        applied = consolidate_handler(
            str(project),
            name="lab311_full",
            content="LAB-311 usa deploy_config, INFRA-77 y /opt/lab311/config; formato 2026-01-02.",
            source_lng="lab311_cfg,lab311_env,lab311_docs",
            apply=True, confirm_hash=preview.fields["preview_hash"],
        )
        assert applied.profile == OUT_WORK, applied.to_text()
        assert "lab311_full" in _names(project, "KNW")
        for gone in ("lab311_cfg", "lab311_env", "lab311_docs"):
            assert gone not in _names(project, "LNG")
        assert file_validate_handler(str(_brain(project))).fields["total_duplicates"] == 0

    def test_duplicate_sources_are_rejected(self, project: Path) -> None:
        out = consolidate_handler(
            str(project), name="lab311_full", content="texto",
            source_lng="lab311_cfg,lab311_cfg",
        )
        assert out.profile == OUT_ERROR
        assert out.fields["code"] == "INVALID_ARGS"
        assert "lab311_cfg" in out.to_text()

    def test_archive_to_brain_is_rejected(self, project: Path) -> None:
        out = consolidate_handler(
            str(project), name="lab311_full", content="texto",
            source_lng="lab311_cfg,lab311_env",
            archive_to=str(_brain(project)),
        )
        assert out.profile == OUT_ERROR
        assert out.fields["code"] == "INVALID_ARGS"
        assert "lab311_cfg" in _names(project, "LNG")

    def test_missing_knowledge_section_is_not_guessed(self, tmp_path: Path) -> None:
        arqux = tmp_path / ".arqux"
        arqux.mkdir()
        brain = arqux / "brain.cortex"
        brain.write_text(
            "$0\n\n$8: LESSONS\n"
            'LNG:a{type:"process", cause:"c", lesson:"l", prevention:"p", status:"current"}\n\n'
            "$10: SESSIONS\nSES:SES001{state:\"closed\", closed:\"2026-01-01\"}\n",
            encoding="utf-8",
        )
        out = consolidate_handler(
            str(brain), name="knw_x", content="contenido", source_lng="a",
        )
        assert out.profile == OUT_ERROR
        assert out.fields["code"] == "NOT_FOUND"
        text = brain.read_text(encoding="utf-8")
        assert "KNW:knw_x" not in text
        assert "$10: SESSIONS" in text

    def test_failure_leaves_brain_identical(self, project: Path, monkeypatch) -> None:
        import arqux.handlers.cortex.maintenance as maintenance

        before = _brain(project).read_text(encoding="utf-8")
        preview = consolidate_handler(
            str(project), name="lab311_full", content="texto",
            source_lng="lab311_cfg,lab311_env",
        )

        def boom(text, path, **kwargs):
            raise OSError("injected failure")

        monkeypatch.setattr(maintenance, "atomic_write_text", boom)
        out = consolidate_handler(
            str(project), name="lab311_full", content="texto",
            source_lng="lab311_cfg,lab311_env",
            apply=True, confirm_hash=preview.fields["preview_hash"],
        )
        assert out.profile == OUT_ERROR
        assert _brain(project).read_text(encoding="utf-8") == before


class TestLearningFiltering:
    def test_lifecycle_outcomes_do_not_create_candidates(self) -> None:
        brain = _brain_with_sessions(
            'SES:first{outcome:"closed", state:"closed"}',
            'SES:second{outcome:"open", state:"open"}',
            'SES:third{outcome:"closed", state:"closed"}',
        )
        doc = from_cortex_dict(cortex_to_dict(brain))
        candidates = detect_candidates(doc)
        assert not [c for c in candidates if c.target == "LNG"]

    def test_user_validated_lesson_is_a_candidate(self) -> None:
        brain = _brain_with_sessions(
            'LNG:validated{type:"process", lesson:"real lesson", cause:"real", prevention:"real", user_validated:true, status:"current"}',
        )
        doc = from_cortex_dict(cortex_to_dict(brain))
        candidates = detect_candidates(doc)
        assert any(c.target == "KNW" for c in candidates)

    def test_string_false_is_not_validation(self) -> None:
        brain = _brain_with_sessions(
            'LNG:not_validated{type:"process", lesson:"real lesson", cause:"real", prevention:"real", user_validated:"false", status:"current"}',
        )
        doc = from_cortex_dict(cortex_to_dict(brain))
        assert not [c for c in detect_candidates(doc) if c.target == "KNW"]


def _brain_with_sessions(*entries: str) -> str:
    return "$0\n\n$8: LESSONS\n" + "\n".join(entries) + "\n"


class TestSessionCompact:
    def test_compacts_closed_range_preserving_fields(self, project: Path) -> None:
        preview = compact_sessions_handler(
            str(project), from_session="SES016", to_session="SES018",
        )
        assert preview.profile == OUT_WORK, preview.to_text()
        assert preview.fields["count"] == 3

        applied = compact_sessions_handler(
            str(project), from_session="SES016", to_session="SES018",
            summary="Tres sesiones de arranque compactadas.",
            apply=True, confirm_hash=preview.fields["preview_hash"],
        )
        assert applied.profile == OUT_WORK, applied.to_text()
        names = _names(project, "SES")
        assert "SES016_018" in names
        assert not ({"SES016", "SES017", "SES018"} & set(names))

        doc = cortex_to_dict(_brain(project).read_text(encoding="utf-8"))
        stage = next(
            entry for section in doc.get("sections", [])
            for entry in section.get("entries") or []
            if entry.get("name") == "SES016_018"
        )
        value = stage["attrs"]
        assert "BLP-001" in value["blps"] and "BLP-003" in value["blps"]
        assert "BLP-004" in value["blps"]  # singular "blp" preserved
        assert "dec-a" in value["decisions"] and "dec-c" in value["decisions"]
        assert "gap-a" in value["gaps"] and "gap-c" in value["gaps"]
        assert "SES016.cortex" in value["timelogs"]

    def test_rejects_open_session_in_range(self, project: Path) -> None:
        out = compact_sessions_handler(
            str(project), from_session="SES018", to_session="SES040",
        )
        assert out.profile == OUT_ERROR
        assert out.fields["code"] == "VALIDATION"
        assert "SES040" in out.fields["open_sessions"]


class TestCheckpointGuard:
    def test_prose_is_rejected_and_brain_untouched(self, project: Path) -> None:
        before = _brain(project).read_text(encoding="utf-8")
        out = checkpoint_handler(
            "Evaluacion del estado actual: suite roja, deuda pendiente.",
            path=str(project),
        )
        assert out.profile == OUT_ERROR
        assert out.fields["code"] == "INVALID_ARGS"
        assert _brain(project).read_text(encoding="utf-8") == before


class TestEntryFilters:
    def test_list_filters_by_date_range(self, project: Path) -> None:
        out = entry_list_handler(
            str(_brain(project)), sigil="LNG",
            date_from="2026-01-02", date_to="2026-01-02",
        )
        assert out.profile == OUT_WORK, out.to_text()
        assert [e["name"] for e in out.fields["entries"]] == ["lab311_env"]

    def test_listed_long_name_is_deletable(self, tmp_path: Path) -> None:
        arqux = tmp_path / ".arqux"
        arqux.mkdir()
        long_name = "separate_job_state_and_execution_context_rules"
        brain = arqux / "brain.cortex"
        brain.write_text(
            "$0\n\n$8: LESSONS\n"
            f'LNG:{long_name}{{type:"process", cause:"c", lesson:"l", prevention:"p"}}\n',
            encoding="utf-8",
        )
        listed = entry_list_handler(str(brain), sigil="LNG")
        assert [e["name"] for e in listed.fields["entries"]] == [long_name]

        deleted = entry_delete_handler(str(brain), f"LNG:{long_name}", force=True)
        assert deleted.profile == OUT_WORK, deleted.to_text()
        assert entry_list_handler(str(brain), sigil="LNG").fields["total"] == 0
