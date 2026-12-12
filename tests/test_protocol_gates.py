"""Quality gates require evidence (BLP-011 T-1.6)."""

from __future__ import annotations

from pathlib import Path

from arqux.handlers.blueprint._helpers import QUALITY_GATES, _read_blueprint
from arqux.handlers.blueprint.manage import update_frontmatter

_GATES_TABLE = "\n".join(f"| {gate} | ☐ |" for gate in QUALITY_GATES)
_FM = f"""---
title: fixture
status: draft
cycle: CYCLE-01
governor: alfred
---

# BLP-001: fixture

## §18: Contrato de Calidad

| Compuerta | Estado |
|---|---|
{_GATES_TABLE}
"""


def _project(tmp_path: Path) -> Path:
    arqux = tmp_path / ".arqux"
    bp_dir = arqux / "cycles" / "CYCLE-01" / "blueprints"
    bp_dir.mkdir(parents=True)
    (arqux / "brain.cortex").write_text("$0\n", encoding="utf-8")
    (bp_dir / "BLP-001.md").write_text(_FM, encoding="utf-8")
    return tmp_path


def test_gates_true_without_evidence_are_rejected(tmp_path) -> None:
    root = _project(tmp_path)
    out = update_frontmatter(
        "BLP-001", quality_gates=True, target_cycle="CYCLE-01", path=str(root)
    )
    assert out.profile == "OUT-ERROR"
    assert out.fields["code"] == "VALIDATION"
    assert out.fields["missing_step"] == "gate_evidence"
    assert out.fields["next_command"].startswith("blueprint.frontmatter.update")
    assert out.fields["manual_ref"].startswith("handler.how_to")
    assert set(out.fields["missing_gate_evidence"]) == set(QUALITY_GATES)


def test_gates_with_evidence_are_persisted(tmp_path) -> None:
    root = _project(tmp_path)
    evidence = {gate: f"doc:{gate}" for gate in QUALITY_GATES}
    out = update_frontmatter(
        "BLP-001",
        quality_gates=True,
        gate_evidence=evidence,
        target_cycle="CYCLE-01",
        path=str(root),
    )
    assert out.profile == "OUT-WORK"
    fm, _body = _read_blueprint(
        root / ".arqux" / "cycles" / "CYCLE-01" / "blueprints" / "BLP-001.md"
    ) or ({}, "")
    assert "quality_gates_evidence@" in fm
    assert "has_clear_objective=doc:has_clear_objective" in fm["quality_gates_evidence@"]


def test_false_gates_need_no_evidence(tmp_path) -> None:
    root = _project(tmp_path)
    out = update_frontmatter(
        "BLP-001", quality_gates=False, target_cycle="CYCLE-01", path=str(root)
    )
    assert out.profile == "OUT-WORK"
