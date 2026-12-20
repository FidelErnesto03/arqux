"""Static contract for BLP-005 direct widget editing by layout."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "src" / "arqux" / "ui" / "static"
V5 = UI / "src" / "v5"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_state_modify_supports_before_after_contract() -> None:
    state = _read(V5 / "state.mjs")
    assert "export function modify(g,id,action,to,position)" in state
    assert "action==='move'&&(position==='before'||position==='after')" in state
    assert "rest.splice(position==='after'?t+1:t,0,id)" in state
    assert "const rest=x.order.filter(k=>k!==id)" in state


def test_widget_controller_direct_mode_contract() -> None:
    widgets = _read(V5 / "widgets.mjs")
    for token in (
        "export function widgetController",
        "directEditing:()=>mode==='direct'",
        "wb-direct-bar",
        "wb-drag-handle",
        "wb-drop-before",
        "wb-drop-after",
        "pointerdown",
        "pointermove",
        "pointerup",
        "pointercancel",
        "setPointerCapture",
        "aria-live",
        "Enter",
        "Escape",
        "position==='before'||position==='after'",
        "groupKey",
        "stableHash",
        "auto-",
    ):
        assert token in widgets, token
    assert "'slot-'+i" not in widgets, "slot-* positional fallback must not be persisted"
    assert "slot-'+" not in widgets, "slot-* positional fallback must not be persisted"
    assert "setModeTabs('modal')" in widgets


def test_app_integrates_canonical_entry_and_refresh_guard() -> None:
    app = _read(V5 / "app.mjs")
    assert "editor?.directEditing?.()" in app
    assert "editor?.editing?.()" in app
    assert "onExit:()=>{if(refreshQueued)refreshLive(true)}" in app
    assert "function changeLayout(next,old)" in app
    assert "refreshQueued=true;renderSource();announce" in app


def test_css_and_modal_tabs_contract() -> None:
    css = _read(UI / "styles" / "workbench-v5.css")
    assert ".wg-tabs" in css and ".wg-tab" in css
    assert ".wb-drag-handle" in css
    assert "width:44px;height:44px" in css
    assert "touch-action:none" in css
    assert ".wb-direct-bar" in css
    assert ".wb-direct-unit.wb-drop-before" in css
    assert ".wb-direct-unit.wb-drop-after" in css


def test_layout_persistence_remains_versioned_without_schema_change() -> None:
    prefs = _read(ROOT / "src" / "arqux" / "portal_preferences.py")
    assert "def _workbench" in prefs
    assert 'set(group) - {"order", "hidden", "collapsed", "wide"}' in prefs
    assert 'w["version"] != 1' in prefs
    widgets = _read(V5 / "widgets.mjs").lower()
    assert "portal-state" not in widgets
    assert ".arqux" not in widgets
