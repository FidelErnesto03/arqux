"""Governance controls: one-call lint (C1) and integrity registry (C2).

Issue 2026-12-09: a written rule did not stop native reads/writes of
governance files. C1 removes the motive for shell reads (one handler call
answers sections/markers/placeholders/gates/tasks/PUML); C2 records every
governed write and detects native edits for any agent or channel.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from arqux.cortex.atomic import atomic_write_text
from arqux.handlers.blueprint._lint import _markers_ordered, _section_flex
from arqux.handlers.blueprint._read import read_blueprint
from arqux.handlers.blueprint.manage import update_blueprint
from arqux.handlers.governance import integrity_check_handler
from arqux.integrity import check_integrity


def _bp_file(env) -> Path:
    return (
        env.proj_root / ".arqux" / "cycles" / env.cycle_id
        / "blueprints" / f"{env.bp_id}.md"
    )


def test_blueprint_lint_reports_structure_in_one_call(arqux_env) -> None:
    out = read_blueprint(
        arqux_env.bp_id, path=str(arqux_env.proj_root),
        cycle=arqux_env.cycle_id, lint=True,
    )
    assert out.profile == "OUT-WORK", out.to_text()
    lint = out.fields["lint"]
    assert lint["sections"]["count"] == 18
    assert lint["sections"]["once_each"] is True
    assert lint["markers"]["pairs_total"] == 19
    assert lint["markers"]["balanced"] is True
    assert lint["gates"]["required"]
    assert lint["gates"]["count_pending"] == 7
    assert lint["tasks"]["total"] >= 1
    assert lint["puml"]["total"] >= 0
    assert "placeholders" in lint


def test_cycle_lint_reports_structure_in_one_call(arqux_env) -> None:
    from arqux.handlers.cycle import read_cycle

    out = read_cycle(arqux_env.cycle_id, path=str(arqux_env.proj_root), lint=True)
    assert out.profile == "OUT-WORK", out.to_text()
    lint = out.fields["lint"]
    assert lint["sections"]["count"] == 9
    assert lint["markers"]["pairs_total"] == 9
    assert lint["markers"]["balanced"] is True
    assert lint["blueprints"]["total"] >= 1


def test_integrity_baseline_handler_writes_registry(arqux_env) -> None:
    out = integrity_check_handler(path=str(arqux_env.proj_root), baseline=True)
    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields["mode"] == "baseline"
    registry = arqux_env.proj_root / ".arqux" / "integrity.cortex"
    assert registry.is_file()
    assert out.fields["baseline_entries"] >= 1


def test_integrity_workspace_arqux_via_handler(arqux_env) -> None:
    """issue 2026-12-09: the workspace .arqux (meta-brain) is baselinable via MCP."""
    ws = arqux_env.ws_root
    out = integrity_check_handler(path=str(ws), baseline=True)
    assert out.profile == "OUT-WORK", out.to_text()
    assert out.fields["mode"] == "baseline"
    assert (ws / ".arqux" / "integrity.cortex").is_file()

    after = integrity_check_handler(path=str(ws))
    assert after.fields["in_sync"] is True, after.fields


def test_integrity_distinguishes_handler_write_from_native_edit(arqux_env) -> None:
    integrity_check_handler(path=str(arqux_env.proj_root), baseline=True)
    bp = _bp_file(arqux_env)

    # Governed write through the real handler (D1: _atomic_persist must record).
    updated = update_blueprint(
        arqux_env.bp_id, section="1",
        content="Problema actualizado por el handler.",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert updated.profile == "OUT-WORK", updated.to_text()
    after_handler = check_integrity(arqux_env.proj_root)
    assert after_handler["in_sync"] is True, after_handler
    assert after_handler["changed"] == []

    # Native write: no handler, no record -> the check reports it.
    governed = bp.read_text(encoding="utf-8")
    bp.write_text(governed + "\n<!-- native -->\n", encoding="utf-8")
    after_native = check_integrity(arqux_env.proj_root)
    assert after_native["in_sync"] is False
    changed = {item["path"] for item in after_native["changed"]}
    assert f"cycles/{arqux_env.cycle_id}/blueprints/{arqux_env.bp_id}.md" in changed


def test_integrity_reports_unregistered_new_governance_file(arqux_env) -> None:
    integrity_check_handler(path=str(arqux_env.proj_root), baseline=True)
    extra = (
        arqux_env.proj_root / ".arqux" / "cycles" / arqux_env.cycle_id
        / "blueprints" / "BLP-999.md"
    )
    extra.write_text("# native new blueprint\n", encoding="utf-8")
    result = check_integrity(arqux_env.proj_root)
    assert f"cycles/{arqux_env.cycle_id}/blueprints/BLP-999.md" in result["unregistered"]


def test_integrity_without_registry_requires_baseline(arqux_env) -> None:
    result = check_integrity(arqux_env.proj_root)
    assert result["registry_present"] is False
    assert result["baseline_required"] is True
    assert result["in_sync"] is None


def test_integrity_baseline_prunes_deleted_entries(arqux_env) -> None:
    integrity_check_handler(path=str(arqux_env.proj_root), baseline=True)
    bp = _bp_file(arqux_env)
    os.unlink(bp)
    assert check_integrity(arqux_env.proj_root)["missing"]
    integrity_check_handler(path=str(arqux_env.proj_root), baseline=True)
    after = check_integrity(arqux_env.proj_root)
    assert after["missing"] == []
    assert after["in_sync"] is True


def test_integrity_registry_survives_concurrent_writes(arqux_env) -> None:
    integrity_check_handler(path=str(arqux_env.proj_root), baseline=True)
    folder = (
        arqux_env.proj_root / ".arqux" / "cycles" / arqux_env.cycle_id
        / "blueprints"
    )

    def write(index: int) -> None:
        atomic_write_text(f"# BLP-9{index:02d}\n", str(folder / f"BLP-9{index:02d}.md"))

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(write, range(8)))

    after = check_integrity(arqux_env.proj_root)
    assert after["in_sync"] is True, after


def test_append_lesson_records_registry(arqux_env) -> None:
    """issue 2026-12-09: append_lesson is a governed write and must record."""
    from arqux.core.learning._lesson import LessonStore

    integrity_check_handler(path=str(arqux_env.proj_root), baseline=True)
    store = LessonStore(
        arqux_env.proj_root / ".arqux" / "identities" / "test-governor.lessons.cortex",
        agent="test-governor",
    )
    store.append_lesson(context="ctx", pattern="pat")
    result = check_integrity(arqux_env.proj_root)
    assert result["in_sync"] is True, result


def test_registry_write_failure_is_visible(arqux_env, monkeypatch) -> None:
    """issue 2026-12-09: a silent record failure becomes a reported counter."""
    from arqux import integrity as integrity_mod

    integrity_check_handler(path=str(arqux_env.proj_root), baseline=True)
    target = _bp_file(arqux_env)
    real_save = integrity_mod._save

    def boom(*args, **kwargs):
        raise OSError("simulated registry IO failure")

    monkeypatch.setattr(integrity_mod, "_save", boom)
    target.write_text(
        target.read_text(encoding="utf-8") + "\n<!-- native -->\n",
        encoding="utf-8",
    )
    integrity_mod.record_governance_write(target)  # must not raise
    monkeypatch.setattr(integrity_mod, "_save", real_save)

    result = check_integrity(arqux_env.proj_root)
    assert result["registry_write_failures"] >= 1
    assert result["in_sync"] is False


def test_puml_structural_failure_invalidates_even_if_render_passes(monkeypatch, tmp_path: Path) -> None:
    from arqux.cortex_out import CortexOUT
    from arqux.handlers.blueprint._lint import _puml_report

    def fake_validate(_path: str):
        return CortexOUT.work(
            "fake", total=2, passed=2, failed=0,
            checks={"D1_delimiters": False, "D2_metadata": True},
        )

    monkeypatch.setattr(
        "arqux.handlers.cortex.diagram.render_validate_file_handler", fake_validate,
    )
    target = tmp_path / "BLP-900.md"
    target.write_text("@startuml\nA -> B\n@startuml\nC -> D\n@enduml\n", encoding="utf-8")
    report = _puml_report(target, target.read_text(encoding="utf-8"))
    assert report["total"] == 2
    assert report["valid"] is False


def test_marker_ordering_and_tolerant_section_headers() -> None:
    crossed = "<!-- BLP:1 --><!-- BLP:2 --><!-- /BLP:1 --><!-- /BLP:2 -->"
    clean = "<!-- BLP:1 --><!-- BLP:2 --><!-- /BLP:2 --><!-- /BLP:1 -->"
    import re

    scan = re.compile(r"<!--\s*(/?)(BLP:[A-Z0-9]+)\s*-->")
    assert _markers_ordered(crossed, scan) is False
    assert _markers_ordered(clean, scan) is True

    body = "## § 7 — Mandatory Rules\ncontent\n## §8: Other\nmore"
    assert "Mandatory Rules" in _section_flex(body, 7)
    assert "more" in _section_flex(body, 8)
