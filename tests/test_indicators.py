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


def test_indicators_cycle_registered_and_nano():
    """T-008: cycle level of the vision-by-indicators pattern."""
    assert "indicators.cycle" in REGISTRY
    spec = REGISTRY["indicators.cycle"]
    assert spec.fn is not None

    from arqux.handlers.handler import NANO_HANDLERS

    assert "indicators.cycle" in NANO_HANDLERS


def test_indicators_cycle_handler_returns_block(arqux_env, monkeypatch):
    """The handler returns the cycle's indicator block — a slice of the
    project computation, with the closing gate as the level's own form."""
    monkeypatch.chdir(arqux_env.proj_root)
    out = REGISTRY["indicators.cycle"].fn(
        path=str(arqux_env.proj_root), cycle=arqux_env.cycle_id,
        ctx=arqux_env.gov_ctx,
    )
    fields = _out_fields(out)

    assert fields["level"] == "cycle"
    assert fields["live"] is True
    for key in ("project", "cycle", "blueprints", "tasks", "closing", "attention"):
        assert key in fields, f"missing indicator block: {key}"
    assert fields["cycle"]["id"] == arqux_env.cycle_id
    assert fields["cycle"]["project"] == arqux_env.proj_root.name
    # The slice counts only this cycle's rows.
    assert fields["blueprints"]["total"] >= 1
    # Closing gate: its own attention form — pending conditions, manifest,
    # seal. Absent data stays absent, never coerced.
    closing = fields["closing"]
    for key in ("tasks_open", "tasks_blocked", "blocked_blps", "pending", "ready", "manifest"):
        assert key in closing, f"missing closing field: {key}"
    assert closing["pending"] == (
        closing["tasks_open"] + closing["tasks_blocked"] + closing["blocked_blps"]
    )
    assert closing["ready"] == (closing["pending"] == 0)
    # The fixture cycle carries a real MANIFEST.md — surfaced, not invented.
    assert closing["manifest"]["present"] is True


def test_indicators_cycle_default_resolves_single_open(arqux_env, monkeypatch):
    """cycle=None resolves the single open cycle; ambiguity is honest."""
    monkeypatch.chdir(arqux_env.proj_root)
    out = REGISTRY["indicators.cycle"].fn(
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
    )
    fields = _out_fields(out)
    assert fields["cycle"]["id"] == arqux_env.cycle_id


def test_indicators_cycle_unknown_cycle_errors(arqux_env, monkeypatch):
    monkeypatch.chdir(arqux_env.proj_root)
    out = REGISTRY["indicators.cycle"].fn(
        path=str(arqux_env.proj_root), cycle="CYCLE-999",
        ctx=arqux_env.gov_ctx,
    )
    fields = _out_fields(out)
    assert fields.get("code") == "CYCLE_NOT_FOUND"


def test_indicators_cycle_is_slice_of_project(arqux_env, monkeypatch):
    """Parity: cycle indicators are a SLICE of collect_project — the same
    rows the project drill serves, never an independent re-read."""
    monkeypatch.chdir(arqux_env.proj_root)
    from arqux.indicators import collect_cycle, collect_project

    proj = collect_project(arqux_env.proj_root, arqux_env.gov_ctx,
                           ws_root=arqux_env.ws_root)
    cyc = collect_cycle(arqux_env.proj_root, arqux_env.cycle_id,
                        arqux_env.gov_ctx, ws_root=arqux_env.ws_root)

    proj_blps = [b for b in proj["drill"]["blps"] if b["cycle"] == arqux_env.cycle_id]
    proj_tasks = [t for t in proj["drill"]["tasks"] if t["cycle"] == arqux_env.cycle_id]
    assert cyc["blueprints"]["total"] == len(proj_blps)
    assert cyc["blueprints"]["list"] == proj_blps
    assert cyc["tasks"]["list"] == proj_tasks


def test_indicators_cycle_on_read_allowlist():
    assert READ_ALLOWLIST.get("indicators_cycle") == "indicators.cycle"


def test_indicators_blueprint_registered_and_nano():
    """T-009: blueprint level of the vision-by-indicators pattern."""
    assert "indicators.blueprint" in REGISTRY
    spec = REGISTRY["indicators.blueprint"]
    assert spec.fn is not None

    from arqux.handlers.handler import NANO_HANDLERS

    assert "indicators.blueprint" in NANO_HANDLERS


def test_indicators_blueprint_requires_id(arqux_env, monkeypatch):
    monkeypatch.chdir(arqux_env.proj_root)
    out = REGISTRY["indicators.blueprint"].fn(
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
    )
    fields = _out_fields(out)
    assert fields.get("code") == "INVALID_ARGS"


def test_indicators_blueprint_handler_returns_block(arqux_env, monkeypatch):
    """The handler returns the blueprint's contract card — gates, §14
    execution, identity, evidence — the level's own attention form."""
    monkeypatch.chdir(arqux_env.proj_root)
    out = REGISTRY["indicators.blueprint"].fn(
        path=str(arqux_env.proj_root), blueprint=arqux_env.bp_id,
        cycle=arqux_env.cycle_id, ctx=arqux_env.gov_ctx,
    )
    fields = _out_fields(out)

    assert fields["level"] == "blueprint"
    assert fields["live"] is True
    for key in ("project", "blueprint", "contract", "execution", "identity", "attention"):
        assert key in fields, f"missing indicator block: {key}"
    assert fields["blueprint"]["id"] == arqux_env.bp_id
    assert fields["blueprint"]["cycle"] == arqux_env.cycle_id
    # Contract gates come from the frontmatter — present, not invented.
    contract = fields["contract"]
    assert contract["present"] is True
    assert contract["gates_total"] >= 1
    assert contract["gates_passed"] <= contract["gates_total"]
    # §14 execution: the same checklist blueprint.task updates.
    ex = fields["execution"]
    assert ex["tasks_total"] >= 1
    assert ex["tasks_done"] + ex["tasks_in_progress"] + ex["tasks_pending"] == ex["tasks_total"]
    if ex["tasks_total"]:
        assert 0.0 <= ex["progress"] <= 1.0


def test_indicators_blueprint_unknown_id_errors(arqux_env, monkeypatch):
    monkeypatch.chdir(arqux_env.proj_root)
    out = REGISTRY["indicators.blueprint"].fn(
        path=str(arqux_env.proj_root), blueprint="BLP-999",
        ctx=arqux_env.gov_ctx,
    )
    fields = _out_fields(out)
    assert fields.get("code") == "NOT_FOUND"


def test_indicators_blueprint_is_slice_of_project(arqux_env, monkeypatch):
    """Parity: blueprint indicators slice collect_project — the same row the
    project drill serves, never an independent re-read."""
    monkeypatch.chdir(arqux_env.proj_root)
    from arqux.indicators import collect_blueprint, collect_project

    proj = collect_project(arqux_env.proj_root, arqux_env.gov_ctx,
                           ws_root=arqux_env.ws_root)
    blp = collect_blueprint(arqux_env.proj_root, arqux_env.bp_id,
                            arqux_env.gov_ctx, ws_root=arqux_env.ws_root,
                            cycle=arqux_env.cycle_id)

    row = next(b for b in proj["drill"]["blps"] if b["id"] == arqux_env.bp_id)
    assert blp["blueprint"]["status"] == row["status"]
    assert blp["blueprint"]["title"] == row["title"]
    assert blp["blueprint"]["cycle"] == row["cycle"]


def test_indicators_blueprint_on_read_allowlist():
    assert READ_ALLOWLIST.get("indicators_blueprint") == "indicators.blueprint"
