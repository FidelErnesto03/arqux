"""Tests for the `cycle` module."""

from __future__ import annotations

import os
from pathlib import Path

from arqux.handlers import cycle, project, workspace


def _setup_project(workspace_root: Path, governor_ctx) -> Path:
    workspace.init_workspace(path=str(workspace_root), ctx=governor_ctx)
    project_dir = workspace_root / "my-app"
    project_dir.mkdir()
    project.init_project(name="my-app", path=str(project_dir))
    return project_dir


def _fill_manifest_placeholders(manifest_path: Path) -> None:
    """Strip all underscore-delimited template markers from a manifest.

    Uses the same MARKER_PATTERN as cycle.py's _manifest_body_has_placeholders.
    """
    import re

    text = manifest_path.read_text(encoding="utf-8")
    text = re.sub(
        r"(?<!\w)_([\w¿¡][\w\s\-/.,;:¿?!¡()]*?)_(?!\w)",
        "filled",
        text,
    )
    # T-024: close requires a satisfied §9 gate table (prose/☐ blocks it).
    import re as _re
    _m9 = _re.search(r"<!-- CYCLE:9 -->.*?<!-- /CYCLE:9 -->", text, _re.DOTALL)
    _table = """| Compuerta | Estado |
|---|---|
| has_clear_purpose | ✅ |
| has_explicit_scope | ✅ |
| has_measurable_objectives | ✅ |
| has_operational_guidelines | ✅ |
| has_control_points | ✅ |
| aligns_with_project | ✅ |"""
    if _m9:
        text = text.replace(_m9.group(0), "<!-- CYCLE:9 -->\n" + _table + "\n<!-- /CYCLE:9 -->")
    elif "## §9:" in text:
        text = _re.sub(r"(?ms)(## §9:[^\n]*\n)(.*?)(?=^## §\d+:|\Z)", lambda m: m.group(1) + _table + "\n", text, count=1)
    else:
        text = text.rstrip() + "\n\n## §9: Contrato de Calidad\n\n<!-- CYCLE:9 -->\n" + _table + "\n<!-- /CYCLE:9 -->\n"
    # T-025: close requires terminal objectives in §3.
    import re as _re3
    _m3 = _re3.search(r"<!-- CYCLE:3 -->.*?<!-- /CYCLE:3 -->", text, _re3.DOTALL)
    _obj = "- [x] **CYC-OBJ-1:** Fixture objective [cumplido: fixture]"
    if _m3:
        text = text.replace(_m3.group(0), "<!-- CYCLE:3 -->\n" + _obj + "\n<!-- /CYCLE:3 -->")
    elif "## §3:" in text:
        text = _re3.sub(r"(?ms)(## §3:[^\n]*\n)(.*?)(?=^## §\d+:|\Z)", lambda m: m.group(1) + _obj + "\n", text, count=1)
    else:
        text = text.rstrip() + "\n\n## §3: Objetivos\n\n<!-- CYCLE:3 -->\n" + _obj + "\n<!-- /CYCLE:3 -->\n"
    manifest_path.write_text(text, encoding="utf-8")



def test_cycle_create_assigns_sequential_id(workspace_root: Path, governor_ctx) -> None:
    project_dir = _setup_project(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        r1 = cycle.create_cycle(name="First cycle")
        r2 = cycle.create_cycle(name="Second cycle")
        assert "id=CYCLE-01" in r1.to_text()
        assert "id=CYCLE-02" in r2.to_text()
    finally:
        os.chdir(cwd)


def test_cycle_list_returns_all(workspace_root: Path, governor_ctx) -> None:
    project_dir = _setup_project(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        cycle.create_cycle(name="A")
        cycle.create_cycle(name="B")
        result = cycle.list_cycles()
        text = result.to_text()
        assert "CYCLE-01" in text
        assert "CYCLE-02" in text
        assert "cycles=2" in text
    finally:
        os.chdir(cwd)


def test_cycle_current_returns_latest(workspace_root: Path, governor_ctx) -> None:
    project_dir = _setup_project(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        cycle.create_cycle(name="A")
        cycle.create_cycle(name="B")
        result = cycle.current_cycle()
        assert "open_cycles=" in result.to_text()
        assert "CYCLE-02" in result.to_text()
        assert "CYCLE-01" in result.to_text()
        assert "count=2" in result.to_text()
        assert "latest=CYCLE-02" in result.to_text()
    finally:
        os.chdir(cwd)


def test_cycle_close_changes_status(workspace_root: Path, governor_ctx) -> None:
    project_dir = _setup_project(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        cycle.create_cycle(name="A")
        # Fill manifest placeholders so close_cycle's validation passes
        manifest = project_dir / ".arqux" / "cycles" / "CYCLE-01" / "MANIFEST.md"
        if manifest.exists():
            _fill_manifest_placeholders(manifest)
        result = cycle.close_cycle(cycle_id="CYCLE-01", summary="done")
        text = result.to_text()
        assert "status=closed" in text
        assert "learning_scan=" in text
        assert "learning_candidates=" in text
    finally:
        os.chdir(cwd)
