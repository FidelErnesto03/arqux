"""Static contract for the bundled Workspace UI v0.10.

The UI is plain ES modules served from ``arqux/ui/static``; these checks keep
the version and the data-truth labels aligned with the framework contract.
"""

from __future__ import annotations

import json
from pathlib import Path

from arqux.constants import ARQUX_VERSION

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "src" / "arqux" / "ui"


def test_bundled_ui_is_v010() -> None:
    metadata = json.loads((UI / "static" / "UI-VERSION.json").read_text(encoding="utf-8"))
    assert metadata["framework_version"] == ARQUX_VERSION
    assert metadata["ui_version"] == "0.10.0"
    assert metadata["ui_build"] == "V10"
    assert (UI / "static" / "index.html").is_file()
    shell = (UI / "static" / "index.html").read_text(encoding="utf-8")
    assert "connect-src 'self'" in shell
    assert "font-src 'self' data:" in shell
    assert "ArqUX · Workspace" in shell
    styles = UI / "static" / "styles"
    tokens = (styles / "tokens.css").read_text(encoding="utf-8")
    for value in ("--ink:#0b1d31", "--paper:#fcfdff", "--flow:#e28a09",
                  "--teal:#386484", "--radius:12px", "--focus:#1475ba", "--bg:#0b1625"):
        assert value in tokens
    assert shell.index("workbench-v8.css") < shell.index("workbench-v9.css")
    assert shell == (UI / "static" / "workbench.html").read_text(encoding="utf-8")
    css = (styles / "workbench-v9.css").read_text(encoding="utf-8")
    for weight in (400, 700):
        font = f"inter-{weight}.woff"
        assert font in css
        assert (styles / "fonts" / font).read_bytes().startswith(b"wOFF")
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


def test_ui_normalizes_duplicate_event_ids_tolerantly() -> None:
    model = (UI / "static" / "src" / "v5" / "model.mjs").read_text(encoding="utf-8")
    assert "function eventRows(" in model
    assert "source_id" in model
    app = (UI / "static" / "src" / "v5" / "app.mjs").read_text(encoding="utf-8")
    assert "e.raw?.source_id||e.raw?.id||e.id" in app


def test_ui_event_normalizer_runs_under_node() -> None:
    import shutil
    import subprocess

    node = shutil.which("node")
    if not node:
        return
    script = r"""
import { normalizeSnapshot } from './src/arqux/ui/static/src/v5/model.mjs';
const snapshot = {
  generated_at: new Date().toISOString(),
  workspace: {registered_projects: 0, meta_brain_projects: 0, governed_roots: 0, nested_projects: 0, sandbox_roots: 0, workspace_roots: 0, identities: 0, health: {pass: 0, warn: 0, fail: 0}},
  arqUX: {cycles: 0, cycles_open: 0, cycles_closed: 0, events: 4, issues_open: 0, lessons: 0, skills: 0, loops: 0, agents: 0, blps: {}, tasks: {}},
  knowledge: {skills: [], loops: []},
  governance: {health: []},
  intervention: {blocked_blps: 0, human_gates: 0, in_progress_blps: 0, issues_open_by_project: {}},
  project: {id: 'P', path: '/p', source: 'project.status'},
  projects: [{id: 'P', name: 'P'}],
  cycles: [], blps: [], tasks: [], identities: [], sessions: [], drift: [],
  events: [{id: 'X'}, {id: 'X', kind: 'decision'}, {id: 'X'}, {id: 'Y'}],
};
const n = normalizeSnapshot(snapshot);
const ids = n.events.map(e => e.id);
if (new Set(ids).size !== ids.length) throw new Error('duplicate ids remain: ' + ids);
if (n.events[1].source_id !== 'X') throw new Error('source_id missing');
if (ids[0] !== 'X' || ids[1] !== 'X#2' || ids[2] !== 'X#3') throw new Error('unexpected ids: ' + ids);
console.log('ok');
"""
    result = subprocess.run(
        [node, "--input-type=module", "-e", script],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


def test_ui_human_ergonomics_are_pinned() -> None:
    css = (UI / "static" / "styles" / "workbench-v9.css").read_text(encoding="utf-8")
    app = (UI / "static" / "src" / "v5" / "app.mjs").read_text(encoding="utf-8")

    assert ".app .top .btn-icon,.app .btn-primary,.app .btn-secondary" in css
    assert "min-width:44px;min-height:44px" in css
    assert "h1,h2,h3,summary,button,a,select,input,textarea):focus-visible{outline:3px solid var(--focus)" in css
    assert "prefers-reduced-motion:no-preference" in css
    assert "if(!token){revokeRead();return}" in app

    for below in ('font-size:9px', 'font-size:9.5px', 'font-size:10px', 'font-size:10.5px', 'font-size:11px', 'font-size:11.5px'):
        assert below not in css

    assert '<button class="signal"' in app
    assert '<button class="compareline"' in app
    assert "row.matches('div,tr,span')" in app
    assert 'refreshLive(true)' in app
    assert 'if(!silent){' in app
    assert 'function renderSoft()' in app
    assert 'diffPanels(' in app
    assert 'renderSoft()' in app


def test_live_refresh_preserves_scroll_and_interaction() -> None:
    """Auto-refresh must be silent and not move the reading position."""
    app = (UI / "static" / "src" / "v5" / "app.mjs").read_text(encoding="utf-8")
    start = app.index("async function refreshLive(")
    end = app.index("async function boot(", start)
    fn = app[start:end]
    assert "const sameRevision=" in fn
    assert "render(false)" in fn
    assert "render(true)" not in fn
    assert "keepScroll" in fn
    assert "cur().scroll=keepScroll" in fn
    assert "setInterval(checkRevision,8000)" in app
