"""Deterministic blueprint reading and frontmatter/directory mismatch."""

from __future__ import annotations

from pathlib import Path

from arqux.handlers.blueprint._read import read_blueprint

_FM = """---
title: fixture
status: done
cycle: {cycle}
---

# BLP-001: fixture

body
"""


def _project(tmp_path: Path, declared_cycle: str) -> Path:
    arqux = tmp_path / ".arqux"
    (arqux / "cycles" / "CYCLE-01" / "blueprints").mkdir(parents=True)
    (arqux / "brain.cortex").write_text("$0\n", encoding="utf-8")
    (arqux / "cycles" / "CYCLE-01" / "blueprints" / "BLP-001.md").write_text(
        _FM.format(cycle=declared_cycle), encoding="utf-8"
    )
    return tmp_path


def test_read_reports_directory_cycle(tmp_path) -> None:
    root = _project(tmp_path, "CYCLE-01")
    out = read_blueprint("BLP-001", cycle="CYCLE-01", path=str(root))
    assert out.profile == "OUT-WORK"
    assert out.fields["directory_cycle"] == "CYCLE-01"
    assert "cycle_mismatch" not in out.fields


def test_read_flags_frontmatter_cycle_mismatch(tmp_path) -> None:
    root = _project(tmp_path, "CYCLE-02")
    out = read_blueprint("BLP-001", cycle="CYCLE-01", path=str(root))
    assert out.profile == "OUT-WORK"
    assert out.fields["cycle"] == "CYCLE-02"
    assert out.fields["directory_cycle"] == "CYCLE-01"
    assert out.fields["cycle_mismatch"] is True


def test_read_by_cycle_is_exact(tmp_path) -> None:
    root = _project(tmp_path, "CYCLE-01")
    out = read_blueprint("BLP-001", cycle="CYCLE-01", path=str(root))
    assert "fixture" in out.fields["title"]
    missing = read_blueprint("BLP-001", cycle="CYCLE-99", path=str(root))
    assert missing.profile == "OUT-ERROR"
    assert missing.fields["code"] == "NOT_FOUND"
