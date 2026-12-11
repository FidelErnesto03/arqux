"""Issue #2 regressions: GUIDE MODE only + deterministic section conformance."""

from __future__ import annotations

from pathlib import Path

from arqux.constants import OUT_ERROR, OUT_WORK
from arqux.handlers.blueprint._synthesize_common import verify_no_placeholders
from arqux.handlers.blueprint.lifecycle import ready_blueprint
from arqux.handlers.blueprint.manage import update_blueprint
from arqux.handlers.blueprint.synthesize import (
    _GENERIC_FORMAT_CONTRACT,
    _section_format_contract,
    synthesize_blueprint,
)

from ._blueprint_gates import satisfy_quality_gates
from .test_blueprint_integration import _scrub_placeholders


def _prepare_without_sections(arqux_env, bp_id: str) -> None:
    _scrub_placeholders(arqux_env.proj_root, bp_id)
    update_blueprint(
        bp_id, section="12", content="Prosa corrida sin criterios.",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    update_blueprint(
        bp_id, section="14", content="Prosa corrida sin tareas.",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    satisfy_quality_gates(
        arqux_env.proj_root, bp_id, arqux_env.cycle_id, ensure_sections=False,
        ensure_gate_rows=True,
    )


def test_ready_rejects_missing_ac_and_task_sections(arqux_env) -> None:
    _prepare_without_sections(arqux_env, arqux_env.bp_id)
    out = ready_blueprint(
        arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert out.profile == OUT_ERROR, out.to_text()
    assert out.fields.get("code") == "VALIDATION"
    missing = " ".join(out.fields.get("missing", []))
    assert "§12" in missing
    assert "§14" in missing


def test_ready_rejects_missing_gate_rows(arqux_env) -> None:
    _scrub_placeholders(arqux_env.proj_root, arqux_env.bp_id)
    update_blueprint(
        arqux_env.bp_id, section="18",
        content="| Compuerta | Estado |\n|---|---|\n| has_clear_objective | ✅ |",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    satisfy_quality_gates(
        arqux_env.proj_root, arqux_env.bp_id, arqux_env.cycle_id,
        ensure_sections=False,
    )
    out = ready_blueprint(
        arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert out.profile == OUT_ERROR, out.to_text()
    assert out.fields.get("code") == "VALIDATION"
    assert any("§18" in str(item) for item in out.fields.get("missing", []))


def test_guide_mode_end_to_end_reaches_ready(arqux_env) -> None:
    bp_id = "BLP-500"
    out = synthesize_blueprint(
        bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert out.profile == OUT_WORK, out.to_text()

    for _ in range(30):
        next_section = out.fields.get("next_section")
        if not next_section:
            break
        sid = str(next_section["section_id"])
        content = {
            "12": "- [ ] **CA-01:** criterio verificable",
            "14": "- [ ] **T-1.1:** tarea verificable",
        }.get(sid, "Contenido de prueba")
        updated = update_blueprint(
            bp_id, section=sid, content=content,
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert updated.profile == OUT_WORK, updated.to_text()
        out = synthesize_blueprint(
            bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

    assert out.fields.get("next_section") is None, out.fields
    satisfy_quality_gates(
        arqux_env.proj_root, bp_id, arqux_env.cycle_id,
    )
    ready = ready_blueprint(
        bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert ready.profile == OUT_WORK, ready.to_text()


def test_synthesize_returns_format_contract(arqux_env) -> None:
    out = synthesize_blueprint(
        "BLP-501", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert out.profile == OUT_WORK, out.to_text()
    nxt = out.fields.get("next_section")
    assert nxt is not None
    assert nxt.get("format_contract"), nxt


def test_section_format_contracts_cover_machine_sections() -> None:
    t14 = _section_format_contract("14")
    assert "T-N.M" in t14
    assert "**T-1.1:**" in t14
    t12 = _section_format_contract("12")
    assert "CA-NN" in t12
    t18 = _section_format_contract("18")
    assert "has_clear_objective" in t18
    assert "☐" in t18
    # Unmapped section ids fall back to the generic skeleton contract.
    assert _section_format_contract("99") == _GENERIC_FORMAT_CONTRACT


def test_verify_no_placeholders_reports_attribute_dump(tmp_path: Path) -> None:
    bp = tmp_path / "BLP-900.md"
    bp.write_text(
        "---\nblueprint_id: BLP-900\n---\n"
        "<!-- BLP:1 -->\n## §1: Problema\n"
        'key: "value"\nother: "value"\nthird: "value"\n'
        "<!-- /BLP:1 -->\n",
        encoding="utf-8",
    )
    report = verify_no_placeholders(bp)
    assert report["verified"] is True
    assert report["format_warnings"], report
    assert "§1" in report["format_warnings"][0]
