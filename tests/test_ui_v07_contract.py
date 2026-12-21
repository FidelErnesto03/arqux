"""Static contract for the bundled Workspace UI v0.8.

The UI is plain ES modules served from ``arqux/ui/static``; these checks keep
the version and the data-truth labels aligned with the framework contract.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "src" / "arqux" / "ui"


def test_bundled_ui_is_v07() -> None:
    metadata = json.loads((UI / "static" / "UI-VERSION.json").read_text(encoding="utf-8"))
    assert metadata["framework_version"] == "1.0.2"
    assert metadata["ui_version"] == "0.8.0"
    assert (UI / "static" / "index.html").is_file()
    shell = (UI / "static" / "index.html").read_text(encoding="utf-8")
    assert "connect-src 'self'" in shell
    assert "font-src 'self' data:" in shell
    assert "ArqUX · Workspace" in shell
    css = (UI / "static" / "styles" / "workbench-v5.css").read_text(encoding="utf-8")
    for token in (
        "--ink:#0A1420",
        "--paper:#FAF9F5",
        "--amber:#D77A00",
        "--teal:#2E9C8B",
        "--max:none",
        "--radius:18px",
        "--header-height:72px",
        "--gutter:12px",
        "--section-y:32px",
    ):
        assert token in css
    assert "@font-face{font-family:\"IBM Plex Sans\"" in css
    app = (UI / "static" / "src" / "v5" / "app.mjs").read_text(encoding="utf-8")
    assert "function renderSoft()" in app
    assert 'arqux:{get label(){return uiText("ArqUX — identidad del producto")},pal:ARQUX_PAL}' in app
    assert "const PREFS_DEF={palette:'arqux'" in app
    for token in (
        "green600:'#167A55'",
        "teal400:'#61D9C6'",
        "teal500:'#2E9C8B'",
        "amber700:'#D77A00'",
        "red600:'#A83C42'",
        "slate600:'#596772'",
        "mist300:'#DCE2E3'",
    ):
        assert token in app
    assert "386484" not in app.split("const ARQUX_PAL=", 1)[1].split("const PALETTES=", 1)[0]


def test_ui_separates_decisions_from_in_progress() -> None:
    app = (UI / "static" / "src" / "v5" / "app.mjs").read_text(encoding="utf-8")
    model = (UI / "static" / "src" / "v5" / "model.mjs").read_text(encoding="utf-8")

    assert "decision_requests" in app
    assert "in_progress_blps" in app
    assert "Solicitudes de decisión" in app
    assert "decision_requests" in model
    assert "in_progress_blps" in model
    assert "const scope" in model  # scope is validated before attributing rows


def test_ui_uses_the_active_project_not_a_hardcoded_arqx() -> None:
    app = (UI / "static" / "src" / "v5" / "app.mjs").read_text(encoding="utf-8")
    assert "S.project?.id" in app
    assert "function resolveBase()" in app
    assert "projectPath(S.projects,BASE)" in app


def test_ui_human_ergonomics_are_pinned() -> None:
    css = (UI / "static" / "styles" / "workbench-v5.css").read_text(encoding="utf-8")
    app = (UI / "static" / "src" / "v5" / "app.mjs").read_text(encoding="utf-8")

    assert ".iconbtn{width:44px;height:44px" in css
    assert ".button{" in css and "min-height:44px" in css
    assert ".head h1:focus-visible{outline:3px solid var(--focus)" in css
    assert ".home h1:focus-visible,.home h2:focus-visible,.home h3:focus-visible{outline:3px solid var(--focus)" in css

    for below in ('font-size:9px', 'font-size:9.5px', 'font-size:10px', 'font-size:10.5px', 'font-size:11px', 'font-size:11.5px'):
        assert below not in css

    assert '<button class="signal"' in app
    assert '<button class="compareline"' in app
    assert "row.matches('div,tr,span')" in app
    assert 'refreshLive(true)' in app
    assert 'if(!silent){' in app
    assert 'function renderSoft()' in app
    assert 'function patchNodes(' in app
    assert 'renderSoft()' in app
