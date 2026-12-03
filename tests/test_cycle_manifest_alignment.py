"""T-024 — cycle manifest authoring aligned with the BLP pattern.

Covers the guide next_section + format_contract, deterministic
``cycle.update`` (guards, lock, atomic), ``cycle.read`` and the close
preflight (placeholders in any status + §9 quality gates).
"""

from __future__ import annotations

import re
import threading
from pathlib import Path

import pytest

from arqux.handlers.cycle import (
    close_cycle,
    create_cycle,
    read_cycle,
    synthesize_cycle,
    update_cycle_section,
)

GATE_TABLE = """| Compuerta | Estado |
|---|---|
| has_clear_purpose | ✅ |
| has_explicit_scope | ✅ |
| has_measurable_objectives | ✅ |
| has_operational_guidelines | ✅ |
| has_control_points | ✅ |
| aligns_with_project | ✅ |"""


def _manifest(proj: Path, cycle_id: str) -> Path:
    return proj / ".arqux" / "cycles" / cycle_id / "MANIFEST.md"


def _fill_sections(proj: Path, cycle_id: str, ctx) -> None:
    bodies = {
        1: "Propósito del ciclo.",
        2: "**Dentro:** todo\n**Fuera:** nada",
        3: "- [x] **CYC-OBJ-1:** objetivo — métrica [cumplido: test]",
        4: "1. regla operativa",
        5: "- CP-01: punto — evidencia",
        8: "Reglas del ciclo.",
    }
    for n, body in bodies.items():
        result = update_cycle_section(cycle_id, n, body, path=str(proj), ctx=ctx)
        assert result.profile == "OUT-WORK", result.message


# ---------------------------------------------------------------------------
# F1 — guide next_section + format_contract
# ---------------------------------------------------------------------------


def test_guide_returns_next_section_with_format_contract(arqux_env) -> None:
    created = create_cycle(name="CYCLE-GUIDE", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    cycle_id = created.fields["cycle_id"]
    result = synthesize_cycle(cycle_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert result.profile == "OUT-WORK"
    assert result.fields["mode"] == "guide"
    nxt = result.fields["next_section"]
    assert nxt["section_id"] == "$1"
    assert "Purpose" in nxt["format_contract"]
    assert nxt["template"]
    # markers from the template never leak into the skeleton (guard safety)
    assert "<!-- CYCLE:" not in nxt["template"]
    assert "sections_pending" in result.fields
    # $6/$7 are auto-populated and never offered as pending
    assert "$6" not in result.fields["pending_sections"]
    assert "$7" not in result.fields["pending_sections"]


def test_guide_contract_for_section_9_requires_gate_table(arqux_env) -> None:
    created = create_cycle(name="CYCLE-G9", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    cycle_id = created.fields["cycle_id"]
    _fill_sections(arqux_env.proj_root, cycle_id, arqux_env.gov_ctx)
    result = synthesize_cycle(cycle_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    nxt = result.fields["next_section"]
    assert nxt["section_id"] == "$9"
    assert "has_clear_purpose" in nxt["format_contract"]
    assert "blocks cycle.close" in nxt["format_contract"]


def test_guide_complete_when_gates_satisfied(arqux_env) -> None:
    _fill_sections(arqux_env.proj_root, arqux_env.cycle_id, arqux_env.gov_ctx)
    update_cycle_section(arqux_env.cycle_id, 9, GATE_TABLE, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    result = synthesize_cycle(arqux_env.cycle_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert result.fields["next_section"] is None


# ---------------------------------------------------------------------------
# F2 — deterministic cycle.update
# ---------------------------------------------------------------------------


def test_update_writes_section_and_preserves_markers(arqux_env) -> None:
    mf = _manifest(arqux_env.proj_root, arqux_env.cycle_id)
    before = mf.read_text(encoding="utf-8")
    opens_before = len(re.findall(r"<!--\s*CYCLE:\d+\s*-->", before))
    result = update_cycle_section(
        arqux_env.cycle_id, 1, "Propósito nuevo.", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
    )
    assert result.profile == "OUT-WORK"
    after = mf.read_text(encoding="utf-8")
    assert "Propósito nuevo." in after
    assert len(re.findall(r"<!--\s*CYCLE:\d+\s*-->", after)) == opens_before
    assert len(re.findall(r"<!--\s*/CYCLE:\d+\s*-->", after)) == opens_before


def test_update_accepts_section_prefixed_forms(arqux_env) -> None:
    for form in ("§2", "$2", 2, "2"):
        result = update_cycle_section(
            arqux_env.cycle_id, form, f"Scope {form}", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
        )
        assert result.profile == "OUT-WORK", result.message


def test_update_refuses_marker_literals(arqux_env) -> None:
    result = update_cycle_section(
        arqux_env.cycle_id, 1, "texto <!-- CYCLE:1 --> inyectado",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-ERROR"
    assert result.fields.get("code") == "VALIDATION"


def test_update_refuses_section_headers(arqux_env) -> None:
    result = update_cycle_section(
        arqux_env.cycle_id, 1, "## §2: hack", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
    )
    assert result.profile == "OUT-ERROR"
    assert result.fields.get("code") == "VALIDATION"


def test_update_rejects_invalid_section(arqux_env) -> None:
    for bad in (0, 10, "x"):
        result = update_cycle_section(
            arqux_env.cycle_id, bad, "x", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
        )
        assert result.profile == "OUT-ERROR"
        assert result.fields.get("code") == "INVALID_ARGS"


def test_update_is_atomic_on_write_failure(arqux_env, monkeypatch) -> None:
    """A failing persist leaves the manifest byte-identical."""
    import arqux.handlers.cycle as cycle_mod

    mf = _manifest(arqux_env.proj_root, arqux_env.cycle_id)
    before = mf.read_text(encoding="utf-8")

    def boom(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(cycle_mod, "atomic_write_text", boom)
    with pytest.raises(OSError):
        update_cycle_section(
            arqux_env.cycle_id, 1, "nuevo", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
        )
    assert mf.read_text(encoding="utf-8") == before


def test_update_concurrent_sections_do_not_clobber(arqux_env) -> None:
    errors: list[Exception] = []

    def worker(n: int) -> None:
        try:
            update_cycle_section(
                arqux_env.cycle_id, n, f"Contenido {n}", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(n,)) for n in (1, 2, 4, 5, 8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    text = _manifest(arqux_env.proj_root, arqux_env.cycle_id).read_text(encoding="utf-8")
    for n in (1, 2, 4, 5, 8):
        assert f"Contenido {n}" in text


# ---------------------------------------------------------------------------
# F3 — cycle.read
# ---------------------------------------------------------------------------


def test_read_cycle_returns_frontmatter_body_and_sections(arqux_env) -> None:
    update_cycle_section(
        arqux_env.cycle_id, 1, "Propósito legible.", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
    )
    result = read_cycle(arqux_env.cycle_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert result.profile == "OUT-WORK"
    assert result.fields["cycle_id"] == arqux_env.cycle_id
    assert result.fields["markers_ok"] is True
    assert "cycle_id" in result.fields["frontmatter"]
    assert result.fields["sections"]["1"] == "Propósito legible."
    assert "#" in result.fields["body"] or "§1" in result.fields["body"]


# ---------------------------------------------------------------------------
# F4 — close preflight
# ---------------------------------------------------------------------------


def test_close_refuses_placeholders_in_active_status(arqux_env) -> None:
    """G-4: an ACTIVE cycle with template placeholders must not close."""
    created = create_cycle(name="CYCLE-PH", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    cycle_id = created.fields["cycle_id"]
    mf = _manifest(arqux_env.proj_root, cycle_id)
    text = mf.read_text(encoding="utf-8").replace('status: "draft"', 'status: "active"', 1)
    mf.write_text(text, encoding="utf-8")
    result = close_cycle(cycle_id, summary="force", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert result.profile == "OUT-ERROR"
    assert result.fields.get("code") == "INVALID_STATE"
    assert "placeholders" in result.message


def test_close_refuses_prose_section_9(arqux_env) -> None:
    _fill_sections(arqux_env.proj_root, arqux_env.cycle_id, arqux_env.gov_ctx)
    update_cycle_section(
        arqux_env.cycle_id, 9, "Las compuertas se cumplen por diseño.",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    result = close_cycle(arqux_env.cycle_id, summary="force", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert result.profile == "OUT-ERROR"
    assert "quality gate table" in result.message
    assert "cycle.update" in str(result.fields.get("remediation", ""))


def test_close_refuses_false_gates(arqux_env) -> None:
    _fill_sections(arqux_env.proj_root, arqux_env.cycle_id, arqux_env.gov_ctx)
    table = GATE_TABLE.replace("| has_clear_purpose | ✅ |", "| has_clear_purpose | ☐ |")
    update_cycle_section(
        arqux_env.cycle_id, 9, table, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
    )
    result = close_cycle(arqux_env.cycle_id, summary="force", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert result.profile == "OUT-ERROR"
    assert "has_clear_purpose" in result.message


def test_close_succeeds_when_manifest_is_complete(arqux_env) -> None:
    _fill_sections(arqux_env.proj_root, arqux_env.cycle_id, arqux_env.gov_ctx)
    update_cycle_section(
        arqux_env.cycle_id, 9, GATE_TABLE, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
    )
    result = close_cycle(arqux_env.cycle_id, summary="cierre limpio", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert result.profile == "OUT-WORK", result.message
    assert result.fields.get("status") == "closed"


# ---------------------------------------------------------------------------
# F6 — bulk deprecation
# ---------------------------------------------------------------------------


def test_bulk_content_warns_but_still_writes(arqux_env) -> None:
    result = synthesize_cycle(
        arqux_env.cycle_id,
        content="$1:{Propósito bulk}$9:{| Compuerta | Estado |\n|---|---|\n| has_clear_purpose | ✅ |}",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-WORK"
    warnings = result.fields.get("warnings") or []
    assert any("CONTENT_DEPRECATED" in w for w in warnings)
    text = _manifest(arqux_env.proj_root, arqux_env.cycle_id).read_text(encoding="utf-8")
    assert "Propósito bulk" in text
