"""Regression tests: _find_blueprint must resolve by active cycle (FCS:current).

Bug: find_project_root returns the .arqux dir, but _find_blueprint built
brain_path as root/.arqux/brain.cortex (i.e. .arqux/.arqux/brain.cortex),
so the active-cycle mechanism was silently skipped and resolution fell
back to "most recent cycle first", colliding bp_ids across cycles.
"""

from __future__ import annotations

from pathlib import Path

from arqux.handlers.blueprint._helpers import _find_blueprint

ARQUX_DIR = ".arqux"

BRAIN_TEMPLATE = """$0
$2: FOCUS
FCS:current{{status:current,what:"test",cycle:"{cycle}"}}
$6: PULSE
"""

BLP_TEMPLATE = """---
blueprint_id: "BLP-001"
title: "{title}"
cycle: "{cycle}"
status: "draft"
---
# {title}
"""


def _make_project(tmp_path: Path, active_cycle: str) -> Path:
    """Two cycles (CYCLE-02 older, CYCLE-03 newer) with colliding BLP-001."""
    arqx = tmp_path / ARQUX_DIR
    arqx.mkdir(parents=True)
    (arqx / "brain.cortex").write_text(BRAIN_TEMPLATE.format(cycle=active_cycle))
    for cycle, title in (("CYCLE-02", "older-cycle-blp"), ("CYCLE-03", "newer-cycle-blp")):
        bp_dir = arqx / "cycles" / cycle / "blueprints"
        bp_dir.mkdir(parents=True)
        (bp_dir / "BLP-001.md").write_text(BLP_TEMPLATE.format(title=title, cycle=cycle))
    return arqx


def test_resolves_active_cycle_not_newest(tmp_path: Path):
    """Active cycle CYCLE-02 must win over newer CYCLE-03."""
    arqx = _make_project(tmp_path, "CYCLE-02")
    bp_path, fm, _ = _find_blueprint(arqx, "BLP-001")
    assert bp_path is not None
    assert "CYCLE-02" in str(bp_path)
    assert fm["title"] == "older-cycle-blp"


def test_resolves_newest_when_active(tmp_path: Path):
    """Active cycle CYCLE-03 resolves CYCLE-03 (sanity)."""
    arqx = _make_project(tmp_path, "CYCLE-03")
    bp_path, fm, _ = _find_blueprint(arqx, "BLP-001")
    assert bp_path is not None
    assert "CYCLE-03" in str(bp_path)
    assert fm["title"] == "newer-cycle-blp"


def test_fcs_location_agnostic(tmp_path: Path):
    """FCS:current resolves regardless of which section hosts it ($1 legacy)."""
    arqx = tmp_path / ARQUX_DIR
    arqx.mkdir(parents=True)
    (arqx / "brain.cortex").write_text(
        "$0\n"
        "$1: METADATA\n"
        'FCS:current{status:current,what:"test",cycle:"CYCLE-02"}\n'
        "$6: PULSE\n"
    )
    for cycle, title in (("CYCLE-02", "older-cycle-blp"), ("CYCLE-03", "newer-cycle-blp")):
        bp_dir = arqx / "cycles" / cycle / "blueprints"
        bp_dir.mkdir(parents=True)
        (bp_dir / "BLP-001.md").write_text(BLP_TEMPLATE.format(title=title, cycle=cycle))
    bp_path, fm, _ = _find_blueprint(arqx, "BLP-001")
    assert bp_path is not None
    assert "CYCLE-02" in str(bp_path)


def test_fallback_without_hint_refuses_to_guess(tmp_path: Path):
    """BLP-005 H-05: with no cycle hint and two copies, refuse — never guess.

    This used to assert "most recent cycle wins" (CYCLE-03). That silent choice
    is how a governed write landed in a different artifact than the caller
    intended while still answering ok. The contract is now: ambiguity is an
    error that names the candidates.
    """
    arqx = tmp_path / ARQUX_DIR
    arqx.mkdir(parents=True)
    (arqx / "brain.cortex").write_text(
        "$0\n$2: FOCUS\n"
        'FCS:current{status:current,what:"test"}\n'
        "$6: PULSE\n"
    )
    for cycle, title in (("CYCLE-02", "older-cycle-blp"), ("CYCLE-03", "newer-cycle-blp")):
        bp_dir = arqx / "cycles" / cycle / "blueprints"
        bp_dir.mkdir(parents=True)
        (bp_dir / "BLP-001.md").write_text(BLP_TEMPLATE.format(title=title, cycle=cycle))

    import pytest

    from arqux.handlers.blueprint._helpers import AmbiguousBlueprint

    with pytest.raises(AmbiguousBlueprint) as exc:
        _find_blueprint(arqx, "BLP-001")

    assert set(exc.value.candidates) == {"CYCLE-02", "CYCLE-03"}


def test_fallback_with_single_copy_still_resolves(tmp_path: Path):
    """The guard must not break the unambiguous case."""
    arqx = tmp_path / ARQUX_DIR
    arqx.mkdir(parents=True)
    (arqx / "brain.cortex").write_text(
        "$0\n$2: FOCUS\n"
        'FCS:current{status:current,what:"test"}\n'
        "$6: PULSE\n"
    )
    bp_dir = arqx / "cycles" / "CYCLE-02" / "blueprints"
    bp_dir.mkdir(parents=True)
    (bp_dir / "BLP-001.md").write_text(
        BLP_TEMPLATE.format(title="only-copy", cycle="CYCLE-02")
    )

    bp_path, fm, _ = _find_blueprint(arqx, "BLP-001")
    assert bp_path is not None
    assert "CYCLE-02" in str(bp_path)


def test_explicit_cycle_qualifier_wins_over_active_cycle(tmp_path: Path):
    arqx = _make_project(tmp_path, "CYCLE-02")
    bp_path, fm, _ = _find_blueprint(arqx, "BLP-001", cycle="CYCLE-03")
    assert bp_path is not None
    assert "CYCLE-03" in str(bp_path)
    assert fm["title"] == "newer-cycle-blp"


def test_qualified_bp_id_selects_requested_cycle(tmp_path: Path):
    arqx = _make_project(tmp_path, "CYCLE-03")
    bp_path, fm, _ = _find_blueprint(arqx, "CYCLE-02/BLP-001")
    assert bp_path is not None
    assert "CYCLE-02" in str(bp_path)
    assert fm["title"] == "older-cycle-blp"


def test_explicit_cycle_missing_returns_not_found(tmp_path: Path):
    arqx = _make_project(tmp_path, "CYCLE-02")
    bp_path, fm, body = _find_blueprint(arqx, "BLP-001", cycle="CYCLE-99")
    assert bp_path is None
    assert fm is None
    assert body is None
