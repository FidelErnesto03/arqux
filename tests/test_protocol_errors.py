"""Ordering rejections that teach the next step (BLP-011 T-1.5)."""

from __future__ import annotations

from pathlib import Path

from arqux.handlers.blueprint.lifecycle import claim_blueprint
from arqux.handlers.blueprint.review import complete_blueprint

_FM = """---
title: fixture
status: draft
cycle: CYCLE-01
governor: alfred
executor:
---

# BLP-001: fixture

## §14: Tareas

- [ ] **T-1.1:** nothing

## §18: Contrato de Calidad

| Compuerta | Estado |
|---|---|
| has_clear_objective | ☐ |
"""


def _project(tmp_path: Path) -> Path:
    arqux = tmp_path / ".arqux"
    bp_dir = arqux / "cycles" / "CYCLE-01" / "blueprints"
    bp_dir.mkdir(parents=True)
    (arqux / "brain.cortex").write_text("$0\n", encoding="utf-8")
    (bp_dir / "BLP-001.md").write_text(_FM, encoding="utf-8")
    return tmp_path


def test_claim_rejection_carries_the_way_out(tmp_path) -> None:
    root = _project(tmp_path)
    out = claim_blueprint("BLP-001", cycle="CYCLE-01", path=str(root))
    assert out.profile == "OUT-ERROR"
    assert out.fields["missing_step"]
    assert out.fields["next_command"].startswith("blueprint.")
    assert out.fields["manual_ref"].startswith("handler.how_to")


def test_complete_on_draft_points_to_claim(tmp_path) -> None:
    root = _project(tmp_path)
    out = complete_blueprint("BLP-001", cycle="CYCLE-01", path=str(root))
    assert out.profile == "OUT-ERROR"
    assert out.fields["missing_step"] == "claim"
    assert out.fields["next_command"].startswith("blueprint.claim")
    assert out.fields["manual_ref"].startswith("handler.how_to")
