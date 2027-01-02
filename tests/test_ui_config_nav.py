"""BLP-025 T-6.1 — the runtime config panel lives inside Ajustes.

The panel started as a standalone page linked from the nav; the Architect
required it inside the SPA settings view. These checks pin the integration:
the section is rendered by ``ajustes()``, the standalone page and its nav
anchor are gone, and the help dialog routes to the in-app view.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "src" / "arqux" / "ui" / "static" / "src" / "v5" / "app.mjs"
STATIC = ROOT / "src" / "arqux" / "ui" / "static"


def _ajustes_block() -> str:
    text = APP.read_text(encoding="utf-8")
    start = text.index("function ajustes(){")
    end = text.index("function projectVision(", start)
    return text[start:end]


def test_config_section_is_rendered_inside_ajustes():
    block = _ajustes_block()
    assert "${configSettings()}" in block, "Ajustes must render the runtime config section"
    assert "namedSection('runtime-config'" in APP.read_text(encoding="utf-8")


def test_standalone_config_page_is_retired():
    assert not (STATIC / "config.html").exists()
    assert not (STATIC / "src" / "config-panel.mjs").exists()
    assert 'href="./config.html"' not in APP.read_text(encoding="utf-8")


def test_help_dialog_routes_to_ajustes():
    text = APP.read_text(encoding="utf-8")
    anchor = text.index('data-tour-start="1"')
    tail = text[anchor : anchor + 900]
    assert 'data-go="ajustes"' in tail, "help dialog must route to the in-app settings view"
