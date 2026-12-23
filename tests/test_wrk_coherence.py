"""BLP-009: coherencia brain↔meta-brain y puntero WRK sin estado stale."""
from __future__ import annotations

from pathlib import Path

from arqux.constants import ROLE_GOVERNOR
from arqux.core.state._crud import crud_read, crud_section_id_for_title, crud_update
from arqux.handlers.project import init_project
from arqux.handlers.session_context import context_set
from arqux.handlers.sync import reconcile_handler
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext
from arqux.sync_reconcile import reconcile_brain
from arqux.wake import wake_payload


def _env(tmp_path: Path):
    ws = tmp_path / "ws"
    ws.mkdir()
    proj = ws / "proj"
    proj.mkdir()
    gov = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    init_workspace(path=str(ws), ctx=gov)
    init_project(name="proj", path=str(proj), ctx=gov)
    return ws, proj, gov


def _actor() -> PermissionContext:
    return PermissionContext(agent_id="alfred", role=ROLE_GOVERNOR)


def _meta_wrk(ws: Path) -> tuple[Path, str, dict]:
    path = ws / ".arqux" / "meta-brain.cortex"
    ac = crud_section_id_for_title(path, "ACTIVE_CONTEXT", fallback="$7")
    return path, ac, _wrk_value(path, f"{ac}/WRK:last_touch")


def _wrk_value(path: Path, selector: str) -> dict:
    entries = crud_read(str(path), selector).get("entries", [])
    return dict(entries[0].get("value") or {}) if entries else {}


def _set_context(ws: Path, project: str, scope: str = "CYCLE-01", blp: str = "BLP-009"):
    return context_set(
        project=project,
        scope=scope,
        blp=blp,
        intent="new",
        path=str(ws),
        ctx=_actor(),
    )


def test_pointer_replaces_full_value_and_drops_stale_keys(tmp_path: Path):
    ws, proj, gov = _env(tmp_path)
    assert _set_context(ws, "proj").profile == "OUT-WORK"
    meta, ac, before = _meta_wrk(ws)
    assert before.get("project") == "proj"
    crud_update(
        str(meta),
        f"{ac}/WRK:last_touch",
        set_={
            "phase": "consolidation",
            "state": "iter4_done",
            "cycle": "CYCLE-16",
            "task": "VAMOS loop iter-4",
            "pendiente": "old",
        },
        force=True,
    )
    assert _set_context(ws, "proj").profile == "OUT-WORK"
    after = _meta_wrk(ws)[2]
    assert "phase" not in after
    assert "state" not in after
    assert "cycle" not in after
    assert "task" not in after
    assert "pendiente" not in after
    assert set(after) == {
        "name", "agent", "project", "scope", "blp", "ses", "project_root", "updated"
    }
    assert after["name"] == "workspace"
    assert after["project"] == "proj"


def test_changing_project_updates_pointer_and_leaves_project_wrk(tmp_path: Path):
    ws, proj, gov = _env(tmp_path)
    proj2 = ws / "proj2"
    proj2.mkdir()
    init_project(name="proj2", path=str(proj2), ctx=gov)
    assert _set_context(ws, "proj").profile == "OUT-WORK"
    brain = proj / ".arqux" / "brain.cortex"
    ac = crud_section_id_for_title(brain, "ACTIVE_CONTEXT", fallback="$7")
    before = _wrk_value(brain, f"{ac}/WRK:current")
    assert _set_context(ws, "proj2").profile == "OUT-WORK"
    after = _wrk_value(brain, f"{ac}/WRK:current")
    assert before == after
    meta = _meta_wrk(ws)[2]
    assert meta["project"] == "proj2"
    assert meta["project_root"].endswith("proj2")
    assert meta["name"] == "workspace"


def test_wake_filters_stale_meta_pointer_fields(tmp_path: Path):
    ws, proj, gov = _env(tmp_path)
    assert _set_context(ws, "proj").profile == "OUT-WORK"
    meta, ac, _ = _meta_wrk(ws)
    crud_update(
        str(meta),
        f"{ac}/WRK:last_touch",
        set_={
            "phase": "consolidation",
            "state": "iter4_done",
            "cycle": "CYCLE-16",
            "task": "VAMOS loop iter-4",
        },
        force=True,
    )
    payload = wake_payload("alfred", ws, proj)
    assert "iter4_done" not in payload
    assert "CYCLE-16" not in payload
    assert "VAMOS loop" not in payload
    assert "name:workspace" in payload or 'name:"workspace"' in payload
    assert "$3: STATE" in payload


def test_reconcile_reports_divergence_without_mutating_and_recovers(tmp_path: Path):
    ws, proj, gov = _env(tmp_path)
    assert _set_context(ws, "proj").profile == "OUT-WORK"
    meta, ac, _ = _meta_wrk(ws)
    crud_update(
        str(meta), f"{ac}/WRK:last_touch", set_={"project": "otro-proyecto"}, force=True
    )
    result = reconcile_brain(proj)
    coh = result.get("wrk_coherence") or {}
    assert coh.get("checked") is True
    assert coh.get("in_sync") is False
    assert any("project:" in d for d in coh.get("divergences", []))
    assert _meta_wrk(ws)[2]["project"] == "otro-proyecto"

    assert _set_context(ws, "proj").profile == "OUT-WORK"
    handler = reconcile_handler(path=str(proj), ctx=gov)
    assert handler.profile == "OUT-WORK", handler.to_text()
    coh2 = handler.fields.get("wrk_coherence") or {}
    assert coh2.get("in_sync") is True, coh2
