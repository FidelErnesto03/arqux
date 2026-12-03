"""T-025 — cycle closure driven by OBJECTIVES (§3), not by last BLP.

Covers the icon-state parser, §3 write conformance, the close preflight
(objectives + blueprint linkage + holistic warning) and close(dry_run).
"""

from __future__ import annotations

import hashlib

from arqux.handlers.blueprint.lifecycle import create_blueprint
from arqux.handlers.blueprint.manage import update_frontmatter
from arqux.handlers.cycle import (
    _objectives_conformance,
    _parse_objectives,
    close_cycle,
    create_cycle,
    read_cycle,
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

OBJECTIVES_DONE = """- [x] **CYC-OBJ-1:** objetivo de prueba — criterio [cumplido: fixture]
- [>] **CYC-OBJ-2:** objetivo absorbido [sobreseído por CYC-OBJ-1: absorbido]
- [-] **CYC-OBJ-3:** objetivo descartado [abandonado: fuera de alcance]"""


def _manifest(proj, cycle_id):
    return proj / ".arqux" / "cycles" / cycle_id / "MANIFEST.md"


def _fresh_cycle(env, name: str) -> str:
    created = create_cycle(name=name, path=str(env.proj_root), ctx=env.gov_ctx)
    return created.fields["cycle_id"]


def _fill_cycle(env, cycle_id: str, objectives: str) -> None:
    bodies = {
        1: "Propósito del ciclo.",
        2: "**Dentro:** todo\n**Fuera:** nada",
        3: objectives,
        4: "1. regla operativa",
        5: "- CP-01: punto — evidencia",
        8: "Reglas del ciclo.",
        9: GATE_TABLE,
    }
    for n, body in bodies.items():
        result = update_cycle_section(
            cycle_id, n, body, path=str(env.proj_root), ctx=env.gov_ctx
        )
        assert result.profile == "OUT-WORK", result.message


# ---------------------------------------------------------------------------
# F1 — parser
# ---------------------------------------------------------------------------


def test_parse_objectives_all_states_and_tokens() -> None:
    body = (
        "## §3: Objetivos\n\n<!-- CYCLE:3 -->\n"
        "- [ ] **CYC-OBJ-1:** pendiente — criterio\n"
        "- [x] **CYC-OBJ-2:** cumplido [cumplido: evidencia 2026-12-03]\n"
        "- [>] **CYC-OBJ-3:** absorbido [sobreseído por CYC-OBJ-2: absorbido]\n"
        "- [-] **CYC-OBJ-4:** descartado [abandonado: fuera de alcance]\n"
        "<!-- /CYCLE:3 -->\n"
    )
    objs = {o["id"]: o for o in _parse_objectives(body)}
    assert objs["CYC-OBJ-1"]["status"] == "pending"
    assert objs["CYC-OBJ-2"]["status"] == "fulfilled"
    assert objs["CYC-OBJ-2"]["reason"] == "evidencia 2026-12-03"
    assert objs["CYC-OBJ-3"]["status"] == "superseded"
    assert objs["CYC-OBJ-3"]["successor"] == "CYC-OBJ-2"
    assert objs["CYC-OBJ-3"]["reason"] == "absorbido"
    assert objs["CYC-OBJ-4"]["status"] == "abandoned"
    assert objs["CYC-OBJ-4"]["reason"] == "fuera de alcance"
    assert "[cumplido:" not in objs["CYC-OBJ-2"]["text"]


def test_objectives_conformance_errors() -> None:
    bad = _parse_objectives(
        "<!-- CYCLE:3 -->\n"
        "- [>] **CYC-OBJ-1:** x [sobreseído por CYC-OBJ-9: motivo]\n"
        "- [-] **CYC-OBJ-2:** y\n"
        "- [ ] **CYC-OBJ-1:** dup\n"
        "<!-- /CYCLE:3 -->"
    )
    errors = _objectives_conformance(bad)
    joined = " | ".join(errors)
    assert "duplicate objective id" in joined
    assert "unknown CYC-OBJ-9" in joined
    assert "abandoned without a motive" in joined
    assert _objectives_conformance([])  # empty set is an error


# ---------------------------------------------------------------------------
# F2 — §3 write conformance
# ---------------------------------------------------------------------------


def test_update_section_3_rejects_prose(arqux_env) -> None:
    result = update_cycle_section(
        arqux_env.cycle_id, 3, "Objetivos varios en prosa",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-ERROR"
    assert result.fields.get("code") == "VALIDATION"


def test_update_section_3_rejects_broken_states(arqux_env) -> None:
    for content in (
        "- [>] **CYC-OBJ-1:** x [sobreseído por CYC-OBJ-9: m]",
        "- [-] **CYC-OBJ-1:** x",
        "- [ ] **CYC-OBJ-1:** a\n- [ ] **CYC-OBJ-1:** b",
    ):
        result = update_cycle_section(
            arqux_env.cycle_id, 3, content,
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert result.profile == "OUT-ERROR", content
        assert result.fields.get("code") == "VALIDATION"


def test_update_section_3_accepts_valid_objectives(arqux_env) -> None:
    result = update_cycle_section(
        arqux_env.cycle_id, 3, OBJECTIVES_DONE,
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-WORK", result.message


# ---------------------------------------------------------------------------
# F3 — close preflight
# ---------------------------------------------------------------------------


def test_close_rejects_cycle_without_objectives(arqux_env) -> None:
    cycle_id = _fresh_cycle(arqux_env, "CYCLE-NOBJ")
    _fill_cycle(arqux_env, cycle_id, "- [ ] **CYC-OBJ-1:** pendiente")
    # Simulate a legacy manifest: §3 carries prose instead of objective lines.
    mf = _manifest(arqux_env.proj_root, cycle_id)
    text = mf.read_text(encoding="utf-8")
    import re
    text = re.sub(r"(<!-- CYCLE:3 -->).*?(<!-- /CYCLE:3 -->)", r"\1\nprosa sin objetivos\n\2", text, flags=re.S)
    mf.write_text(text, encoding="utf-8")
    result = close_cycle(cycle_id, summary="force", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert result.profile == "OUT-ERROR"
    assert "declares no objectives" in result.message


def test_close_rejects_pending_objectives(arqux_env) -> None:
    cycle_id = _fresh_cycle(arqux_env, "CYCLE-PEND")
    _fill_cycle(arqux_env, cycle_id, "- [ ] **CYC-OBJ-1:** pendiente — criterio")
    result = close_cycle(cycle_id, summary="force", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert result.profile == "OUT-ERROR"
    assert "unresolved objectives" in result.message
    assert "CYC-OBJ-1" in result.message


def test_close_rejects_blueprint_without_objective(arqux_env) -> None:
    created = create_blueprint(
        obj="undirected BLP", cycle=arqux_env.cycle_id,
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    undirected_id = created.fields["blueprint_id"]
    result = close_cycle(arqux_env.cycle_id, summary="force", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert result.profile == "OUT-ERROR"
    assert "blueprints with no objective" in result.message
    assert undirected_id in result.message


def test_close_rejects_unknown_objective_reference(arqux_env) -> None:
    result = update_frontmatter(
        arqux_env.bp_id, objective="CYC-OBJ-9",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-WORK"
    close = close_cycle(arqux_env.cycle_id, summary="force", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert close.profile == "OUT-ERROR"
    assert "references unknown objective CYC-OBJ-9" in close.message


def test_close_warns_on_fulfilled_objective_with_open_blueprints(arqux_env) -> None:
    """D4: sufficiency is holistic — warn, never a deterministic rejection."""
    result = close_cycle(arqux_env.cycle_id, summary="holistic close", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert result.profile == "OUT-WORK", result.message
    warnings = result.fields.get("warnings") or []
    assert any("holistic" in w.lower() for w in warnings), warnings


# ---------------------------------------------------------------------------
# F3 — dry_run
# ---------------------------------------------------------------------------


def test_close_dry_run_reports_without_writing(arqux_env) -> None:
    mf = _manifest(arqux_env.proj_root, arqux_env.cycle_id)
    before = hashlib.sha256(mf.read_bytes()).hexdigest()
    result = close_cycle(
        arqux_env.cycle_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx, dry_run=True
    )
    assert result.profile == "OUT-WORK"
    assert result.fields["would_close"] is True
    assert result.fields["dry_run"] is True
    assert result.fields["objectives_total"] == 1
    assert hashlib.sha256(mf.read_bytes()).hexdigest() == before


def test_close_dry_run_reports_unresolved(arqux_env) -> None:
    cycle_id = _fresh_cycle(arqux_env, "CYCLE-DRY")
    _fill_cycle(arqux_env, cycle_id, "- [ ] **CYC-OBJ-1:** pendiente")
    result = close_cycle(cycle_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx, dry_run=True)
    assert result.fields["would_close"] is False
    assert result.fields["unresolved_objectives"] == ["CYC-OBJ-1"]
    assert any("unresolved objectives" in e for e in result.fields["errors"])


# ---------------------------------------------------------------------------
# F4 — blueprint linkage
# ---------------------------------------------------------------------------


def test_create_blueprint_with_objective(arqux_env) -> None:
    created = create_blueprint(
        obj="linked BLP", cycle=arqux_env.cycle_id, objective="CYC-OBJ-1",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert created.profile == "OUT-WORK"
    bp_path = created.fields["path"]
    with open(bp_path, encoding="utf-8") as handle:
        assert 'objective: "CYC-OBJ-1"' in handle.read()


def test_create_blueprint_rejects_bad_objective(arqux_env) -> None:
    created = create_blueprint(
        obj="bad", cycle=arqux_env.cycle_id, objective="OBJ-1",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert created.profile == "OUT-ERROR"
    assert created.fields.get("code") == "INVALID_ARGS"


def test_frontmatter_update_objective(arqux_env) -> None:
    result = update_frontmatter(
        arqux_env.bp_id, objective="CYC-OBJ-1",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert result.profile == "OUT-WORK"
    assert result.fields.get("objective") == "CYC-OBJ-1"
    bad = update_frontmatter(
        arqux_env.bp_id, objective="nope",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert bad.profile == "OUT-ERROR"


# ---------------------------------------------------------------------------
# F5 — cycle.read
# ---------------------------------------------------------------------------


def test_read_cycle_exposes_objectives_and_blueprints(arqux_env) -> None:
    result = read_cycle(arqux_env.cycle_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert result.profile == "OUT-WORK"
    objectives = result.fields["objectives"]
    assert objectives[0]["id"] == "CYC-OBJ-1"
    assert objectives[0]["status"] == "fulfilled"
    assert [b["id"] for b in objectives[0]["blps"]] == [arqux_env.bp_id]
    assert result.fields["undirected_blps"] == []
    assert result.fields["blueprints"][0]["objective"] == "CYC-OBJ-1"


# ---------------------------------------------------------------------------
# F6 — indicators
# ---------------------------------------------------------------------------


def test_indicators_closing_exposes_objectives(arqux_env, monkeypatch) -> None:
    monkeypatch.chdir(arqux_env.proj_root)
    from arqux.indicators import collect_cycle

    cyc = collect_cycle(arqux_env.proj_root, arqux_env.cycle_id, arqux_env.gov_ctx, ws_root=arqux_env.ws_root)
    closing = cyc["closing"]
    assert closing["objectives_total"] == 1
    assert closing["objectives_resolved"] == 1
    assert closing["objectives_unresolved"] == []
    assert closing["undirected_blps"] == []
