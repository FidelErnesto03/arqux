"""BLP-025 T-1.1 — the config panel is reachable from the SPA navigation.

The panel used to be linked only from the help dialog; a human who never
opens help could not find it. The nav group "Conocimiento y control" now
carries its own entry, and the help-dialog link stays.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "src" / "arqux" / "ui" / "static" / "src" / "v5" / "app.mjs"


def _nav_block() -> str:
    text = APP.read_text(encoding="utf-8")
    start = text.index("function nav()")
    end = text.index("function ", start + len("function nav()"))
    return text[start:end]


def test_nav_group_links_the_config_panel():
    block = _nav_block()
    group = block[block.index("Conocimiento y control") :]
    assert 'href="./config.html"' in group, "config panel link missing from the nav group"
    assert 'target="_blank"' in group and 'rel="noopener"' in group
    assert "Configuración runtime" in group


def test_help_dialog_link_is_preserved():
    text = APP.read_text(encoding="utf-8")
    assert text.count('href="./config.html"') >= 2, "help dialog link must survive the nav entry"
    help_link = text[text.index('href="./tour.html"') :]
    assert 'href="./config.html"' in help_link[:600]


def test_nav_entry_uses_the_gear_icon():
    block = _nav_block()
    assert "icon('gear')" in block
