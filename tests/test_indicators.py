"""CYCLE-18 / T-004: indicators.* family — the MCP source of portal numbers.

Covers AC:
- indicators.workspace registered, discoverable via handler.list(tier=NANO).
- Shared computation: the portal snapshot embeds the SAME aggregate dicts the
  handler returns (portal and agent cannot diverge).
- indicators_workspace exposed on the serve-ui read allowlist.
"""

from __future__ import annotations

from arqux.cli import _out_fields
from arqux.handlers import REGISTRY
from arqux.indicators import collect_workspace
from arqux.serve_ui import READ_ALLOWLIST, _live_snapshot


def test_indicators_workspace_registered_and_nano():
    assert "indicators.workspace" in REGISTRY
    spec = REGISTRY["indicators.workspace"]
    assert spec.fn is not None

    # Discoverable by the smallest agent at boot.
    from arqux.handlers.handler import NANO_HANDLERS

    assert "indicators.workspace" in NANO_HANDLERS


def test_indicators_workspace_handler_returns_block(arqux_env, monkeypatch):
    # collect_workspace resolves the "active" project via cwd/context —
    # anchor cwd to the fixture project so the resolution is deterministic
    # (other tests leak os.chdir into deleted tmp workspaces).
    monkeypatch.chdir(arqux_env.proj_root)
    out = REGISTRY["indicators.workspace"].fn(
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
    )
    fields = _out_fields(out)

    assert fields["level"] == "workspace"
    assert fields["live"] is True
    for key in ("workspace", "arqUX", "health", "cycles", "blueprints", "tasks", "attention"):
        assert key in fields, f"missing indicator block: {key}"
    # Real data from the fixture env.
    assert fields["cycles"]["total"] >= 1
    assert fields["blueprints"]["total"] >= 1


def test_portal_snapshot_embeds_same_indicator_blocks(arqux_env, monkeypatch):
    """Parity: the snapshot the portal draws shares the indicator aggregates."""
    monkeypatch.chdir(arqux_env.proj_root)
    collected = collect_workspace(arqux_env.ws_root, arqux_env.gov_ctx)
    snapshot, indicators = collected["snapshot"], collected["indicators"]

    # Same objects by construction — the dicts are literally shared.
    assert snapshot["workspace"] is indicators["workspace"]
    assert snapshot["arqUX"] is indicators["arqUX"]
    assert snapshot["governance"] is indicators["governance"]
    assert snapshot["intervention"] is indicators["intervention"]
    assert snapshot["drift"] is indicators["drift"]

    # And _live_snapshot (the portal surface) returns the same envelope schema.
    live = _live_snapshot(arqux_env.ws_root, arqux_env.gov_ctx)
    assert live["arqUX"]["cycles"] == snapshot["arqUX"]["cycles"]
    assert live["arqUX"]["blps"]["total"] == snapshot["arqUX"]["blps"]["total"]


def test_indicators_workspace_on_read_allowlist():
    assert READ_ALLOWLIST.get("indicators_workspace") == "indicators.workspace"


def test_indicators_project_registered_and_nano():
    """T-007: project level of the vision-by-indicators pattern."""
    assert "indicators.project" in REGISTRY
    spec = REGISTRY["indicators.project"]
    assert spec.fn is not None

    from arqux.handlers.handler import NANO_HANDLERS

    assert "indicators.project" in NANO_HANDLERS


def test_indicators_project_handler_returns_block(arqux_env, monkeypatch):
    """The handler returns the project's indicator block with real data."""
    monkeypatch.chdir(arqux_env.proj_root)
    out = REGISTRY["indicators.project"].fn(
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
    )
    fields = _out_fields(out)

    assert fields["level"] == "project"
    assert fields["live"] is True
    for key in ("project", "cycles", "blueprints", "tasks", "attention", "knowledge", "health"):
        assert key in fields, f"missing indicator block: {key}"
    assert fields["project"]["id"] == arqux_env.proj_root.name
    # Real data from the fixture env: 1 cycle, 1 blueprint.
    assert fields["cycles"]["total"] >= 1
    assert fields["blueprints"]["total"] >= 1
    # Light lists for the attention tray are present (may be empty).
    assert "blocked_list" in fields["attention"]
    assert "inconsistent_cycles" in fields["attention"]


def test_indicators_project_matches_portal_drill(arqux_env, monkeypatch):
    """Parity: the portal's lazy drill and the indicator block share ONE
    computation — collect_project — so agent and portal cannot diverge."""
    monkeypatch.chdir(arqux_env.proj_root)
    from arqux.indicators import collect_project
    from arqux.serve_ui import _drill_payload

    collected = collect_project(arqux_env.proj_root, arqux_env.gov_ctx,
                                ws_root=arqux_env.ws_root)
    drill, ind = collected["drill"], collected["indicators"]

    # The drill rows and the indicator aggregates count the same entities.
    assert ind["blueprints"]["total"] == len(drill["blps"])
    assert ind["cycles"]["total"] == len(drill["cycles"])
    assert ind["tasks"]["returned"] == len(drill["tasks"])

    # And the serve-ui drill surface returns exactly the shared computation.
    served = _drill_payload(arqux_env.ws_root, arqux_env.proj_root.name,
                            arqux_env.gov_ctx)
    assert served["scope"] == drill["scope"]
    assert len(served["blps"]) == len(drill["blps"])
    assert len(served["cycles"]) == len(drill["cycles"])


def test_indicators_project_on_read_allowlist():
    assert READ_ALLOWLIST.get("indicators_project") == "indicators.project"
