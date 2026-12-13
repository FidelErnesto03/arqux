"""CYCLE-21 / BLP-007 — governance evidence + parity tests.

Covers:
- B-09: a failed pulse/evidence write is audible (logged + surfaced as
  ``evidence_event="UNRECORDED"``), never silently swallowed.
- H-08: the workspace blueprint view resolves the project by its DOM
  ``path``, not by the (possibly case-divergent) DOM ``name``.
- H-09: ``loop.list`` accepts a project root or its ``.arqux`` dir, so
  ``indicators`` reports the same loops as ``loop.list``.
- H-06: ``governance.preflight`` reports the governed-write verdict and
  ``check_integrity`` flags writes without provenance.
"""

from __future__ import annotations

import logging

import pytest

import arqux.handlers.blueprint._helpers as bp_helpers
import arqux.pulse
from arqux.handlers.blueprint.lifecycle import claim_blueprint, ready_blueprint
from arqux.handlers.blueprint.manage import task_blueprint

# ---------------------------------------------------------------------------
# B-09: evidence write failure is audible
# ---------------------------------------------------------------------------


def _break_pulse(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*args, **kwargs):
        raise RuntimeError("pulse store gone")

    monkeypatch.setattr(arqux.pulse, "record_pulse", boom)
    monkeypatch.setattr(bp_helpers, "record_pulse", boom)


def test_record_helpers_log_and_return_none_on_failure(
    arqux_env, monkeypatch, caplog
) -> None:
    _break_pulse(monkeypatch)
    with caplog.at_level(logging.WARNING, logger="arqux.handlers.blueprint._helpers"):
        assert (
            bp_helpers._record_bp_evidence(
                arqux_env.proj_root, "BLP-001", "blueprint.task", "x"
            )
            is None
        )
        assert (
            bp_helpers._record_to_brain(
                arqux_env.proj_root, "BLP-001", "done", "x"
            )
            is None
        )
    assert "was not recorded" in caplog.text


def test_task_mark_surfaces_unrecorded_evidence(arqux_env, monkeypatch) -> None:
    from arqux.handlers.blueprint.lifecycle import _pending_placeholders
    from tests._blueprint_gates import satisfy_quality_gates

    bp_path = (
        arqux_env.proj_root / ".arqux" / "cycles" / arqux_env.cycle_id
        / "blueprints" / f"{arqux_env.bp_id}.md"
    )
    for marker in _pending_placeholders(bp_path, arqux_env.proj_root):
        text = bp_path.read_text(encoding="utf-8")
        bp_path.write_text(text.replace(marker, "filled"), encoding="utf-8")
    satisfy_quality_gates(arqux_env.proj_root, arqux_env.bp_id, arqux_env.cycle_id)
    ready_blueprint(arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    claim_blueprint(arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)

    _break_pulse(monkeypatch)
    result = task_blueprint(
        arqux_env.bp_id, "T-1.1", "completed",
        evidence="done",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert result.fields.get("evidence_event") == "UNRECORDED"


# ---------------------------------------------------------------------------
# H-08: workspace blueprint view resolves DOM path, not DOM name
# ---------------------------------------------------------------------------


def test_dashboard_counts_blueprints_via_dom_path(tmp_path) -> None:
    from arqux.dashboard import _count_blueprints, _hcortex_blueprints

    workspace = tmp_path / "ws"
    project = workspace / "ARQUX"  # name in DOM is lowercase; path is not
    bp_dir = project / ".arqux" / "cycles" / "CYCLE-01" / "blueprints"
    bp_dir.mkdir(parents=True)
    (bp_dir / "BLP-001.md").write_text(
        "---\nstatus: done\n---\n# BLP-001\n", encoding="utf-8"
    )
    projects = [{"name": "arqux", "path": str(project)}]
    md = _hcortex_blueprints(projects, workspace)
    assert "| arqux | 1 |" in md
    assert _count_blueprints(project)["done"] == 1


# ---------------------------------------------------------------------------
# H-09: loop.list accepts .arqux dir or project root
# ---------------------------------------------------------------------------


def test_loop_list_resolves_arqux_dir_and_project_root(arqux_env) -> None:
    from arqux.handlers.loops import loop_list

    brain = arqux_env.proj_root / ".arqux" / "brain.cortex"
    text = brain.read_text(encoding="utf-8")
    if "$4: LOOPS" not in text:
        text += '\n$4: LOOPS\n\nLOOP:probe{state:"active", recurrence:"manual"}\n'
        brain.write_text(text, encoding="utf-8")

    by_root = loop_list(path=str(arqux_env.proj_root))
    by_gov = loop_list(path=str(arqux_env.proj_root / ".arqux"))
    assert by_root.fields.get("total") == by_gov.fields.get("total")
    assert by_root.fields.get("total", 0) >= 1


# ---------------------------------------------------------------------------
# H-06: governance.preflight verdict + ungoverned write detection
# ---------------------------------------------------------------------------


def test_governance_preflight_reports_verdict(arqux_env) -> None:
    from arqux.handlers.governance import preflight_handler

    out = preflight_handler(path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx)
    assert "verdict" in out.fields
    assert out.fields["verdict"] in ("governed", "ungoverned", "advisory")
    assert "session_bound" in out.fields
    assert "cycle_open" in out.fields


def test_integrity_check_flags_native_write(arqux_env) -> None:
    from arqux.integrity import check_integrity

    root = arqux_env.proj_root / ".arqux"
    check_integrity(root, baseline=True)
    target = root / "brain.cortex"
    target.write_text(
        target.read_text(encoding="utf-8") + "\n# native append\n",
        encoding="utf-8",
    )
    result = check_integrity(root)
    assert result["changed"], "native write must show up as changed"
    paths = [w["path"] for w in result.get("ungoverned_writes", [])]
    assert "brain.cortex" in paths
