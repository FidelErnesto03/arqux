"""BLP-011 acceptance criteria: states, provenance, claim, ready, manual."""

from __future__ import annotations

from pathlib import Path

import pytest

from arqux.handlers.blueprint._helpers import QUALITY_GATES, _write_blueprint
from arqux.handlers.blueprint.lifecycle import claim_blueprint, ready_blueprint
from arqux.handlers.governance import protocol_handler
from arqux.handlers.handler import how_to

_GATES = "\n".join(f"| {gate} | ☐ |" for gate in QUALITY_GATES)
_FM = """---
title: fixture
status: {status}
cycle: CYCLE-01
governor: alfred
executor: alfred
---

# BLP-001: fixture

## §14: Tareas

- [ ] **T-1.1:** nothing

## §18: Contrato de Calidad

| Compuerta | Estado |
|---|---|
{gates}
"""


def _project(tmp_path: Path, status: str) -> Path:
    arqux = tmp_path / ".arqux"
    bp_dir = arqux / "cycles" / "CYCLE-01" / "blueprints"
    bp_dir.mkdir(parents=True)
    (arqux / "brain.cortex").write_text("$0\n", encoding="utf-8")
    (bp_dir / "BLP-001.md").write_text(
        _FM.format(status=status, gates=_GATES), encoding="utf-8"
    )
    return tmp_path


def _view(root: Path) -> dict:
    out = protocol_handler(
        domain="blueprint", id="BLP-001", cycle="CYCLE-01", path=str(root)
    )
    return out.fields


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("draft", ["ready", "cancelled"]),
        ("ready", ["in_progress", "cancelled"]),
        ("in_progress", ["done", "blocked", "cancelled"]),
        ("blocked", ["in_progress", "cancelled"]),
        ("done", []),
    ],
)
def test_next_legal_per_state(tmp_path, status, expected) -> None:
    root = _project(tmp_path, status)
    assert _view(root)["next_legal"] == expected


def test_claim_without_ready_is_protocol_step_missing(tmp_path) -> None:
    root = _project(tmp_path, "draft")
    out = claim_blueprint("BLP-001", cycle="CYCLE-01", path=str(root))
    assert out.profile == "OUT-ERROR"
    assert out.fields["code"] == "PROTOCOL_STEP_MISSING"
    assert out.fields["missing_step"] == "ready"
    assert out.fields["next_command"].startswith("blueprint.ready")


def test_ready_with_pending_gates_is_instructive(tmp_path) -> None:
    root = _project(tmp_path, "draft")
    out = ready_blueprint("BLP-001", path=str(root), cycle="CYCLE-01")
    assert out.profile == "OUT-ERROR"
    assert out.fields["missing_step"] == "quality_gates"
    assert out.fields["next_command"].startswith("blueprint.frontmatter.update")
    assert out.fields["manual_ref"].startswith("handler.how_to")


def test_provenance_current_then_diverged(tmp_path) -> None:
    root = _project(tmp_path, "draft")
    target = root / ".arqux" / "cycles" / "CYCLE-01" / "blueprints" / "BLP-001.md"
    body = "# BLP-001: fixture\n\n## §14: Tareas\n\n- [ ] **T-1.1:** nothing\n"
    _write_blueprint(
        target,
        {"title": "fixture", "status": "draft", "cycle": "CYCLE-01"},
        body,
        handler="blueprint.update",
    )
    assert _view(root)["provenance"] == "current"

    target.write_text(
        target.read_text(encoding="utf-8") + "\nedicion manual\n", encoding="utf-8"
    )
    assert _view(root)["provenance"] == "diverged"


def test_manual_is_discoverable_by_intent() -> None:
    out = how_to("protocolo del BLP")
    assert out.fields["topic"] == "blueprint_lifecycle"
