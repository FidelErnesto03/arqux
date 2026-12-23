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


def test_intervention_separates_decisions_from_in_progress(arqux_env, monkeypatch):
    """A plan in progress is not a human request; scope and availability stay explicit."""
    monkeypatch.chdir(arqux_env.proj_root)
    result = collect_workspace(arqux_env.ws_root, arqux_env.gov_ctx)
    intervention = result["snapshot"]["intervention"]

    assert intervention["human_gates"] is None
    assert isinstance(intervention["in_progress_blps"], int)
    assert intervention["decision_requests"]["available"] is False
    assert intervention["decision_requests"]["count"] is None
    assert intervention["decision_requests"]["scope"]
    assert result["snapshot"]["project"]["id"] == arqux_env.proj_root.name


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


def test_snapshot_events_use_evidence_rows(arqux_env, monkeypatch):
    """Snapshot events carry real kind/actor/detail from evidence.list rows."""
    import arqux.indicators as indicators

    monkeypatch.chdir(arqux_env.proj_root)
    real_call = indicators._call

    def fake_call(ctx, name, **kwargs):
        if name == "evidence.list":
            return {
                "events": ["E-0001"],
                "rows": [{
                    "id": "E-0001",
                    "kind": "note",
                    "actor": "alfred",
                    "detail": "real detail",
                    "ts": "2026-01-01",
                    "task": "T-001",
                    "cycle": "CYCLE-01",
                    "ses_ref": "",
                }],
                "total": 1,
            }
        return real_call(ctx, name, **kwargs)

    monkeypatch.setattr(indicators, "_call", fake_call)
    snapshot = indicators.collect_workspace(
        arqux_env.ws_root, arqux_env.gov_ctx
    )["snapshot"]
    assert snapshot["events"] == [{
        "id": "E-0001",
        "kind": "note",
        "actor": "alfred",
        "detail": "real detail",
        "ts": "2026-01-01",
        "task": "T-001",
        "cycle": "CYCLE-01",
        "ses_ref": "",
    }]


def test_drift_signals_carry_human_contract(arqux_env, monkeypatch):
    """T-021: each drift signal explains what happened, impact and action."""
    import arqux.indicators as indicators

    monkeypatch.chdir(arqux_env.proj_root)
    real_call = indicators._call

    def fake_call(ctx, name, **kwargs):
        out = real_call(ctx, name, **kwargs)
        if name == "workspace.status":
            out = {**out, "projects_index": False}
        elif name == "session.context.get":
            return {
                "project": arqux_env.proj_root.name,
                "scope": "CYCLE-CLOSED",
                "ses": "SES-TEST",
            }
        return out

    monkeypatch.setattr(indicators, "_call", fake_call)
    drift = indicators.collect_workspace(
        arqux_env.ws_root, arqux_env.gov_ctx
    )["indicators"]["drift"]
    by_id = {s["id"]: s for s in drift}

    assert {"L-02", "L-03"} <= set(by_id), drift
    required = {
        "id",
        "kind",
        "severity",
        "title",
        "summary",
        "impact",
        "action",
        "owner",
        "technical_detail",
        "detail",
    }
    for signal in drift:
        assert required <= set(signal), signal
        assert signal["severity"] in {"decision", "warning", "false-positive", "info"}
        assert signal["title"] and signal["summary"] and signal["impact"]
        assert signal["action"] and signal["owner"] and signal["technical_detail"]

    assert by_id["L-02"]["severity"] == "decision"
    assert "CYCLE-CLOSED" in by_id["L-02"]["summary"]
    assert "CYCLE-01" in by_id["L-02"]["summary"]
    assert by_id["L-03"]["severity"] == "warning"
    assert "REGISTRY" in by_id["L-03"]["summary"]
    assert "projects.cortex" in by_id["L-03"]["technical_detail"]
    assert by_id["L-03"]["action"].startswith("Registrar")
    assert by_id["L-03"]["owner"] == "governor"


def test_indicators_workspace_on_read_allowlist():
    assert READ_ALLOWLIST.get("indicators_workspace") == "indicators.workspace"


def test_workspace_status_reports_live_registry(arqux_env):
    """issue 2026-12-09: health must read REGISTRY, not retired projects_index."""
    from arqux.handlers.workspace import status

    fields = _out_fields(status(path=str(arqux_env.ws_root)))
    assert fields["projects_index"] is True
    assert fields["registry_projects"] >= 1


def test_collect_workspace_requires_brain_cortex_for_nested_projects(
    arqux_env, monkeypatch
):
    """issue 2026-12-02: an empty .arqux must not become a phantom project.

    ``Mesa_de_entrada_AI/.arqux`` contained only a lock. collect_workspace
    treated it as governed, so the snapshot inherited the parent's cycles and
    BLPs and the portal offered a blueprint read that ``blueprint.read``
    rejected with SCOPE_MISMATCH.
    """
    from arqux.handlers.project import init_project

    monkeypatch.chdir(arqux_env.proj_root)
    base = arqux_env.proj_root / "subproyectos"
    fake = base / "Mesa_de_entrada_AI"
    (fake / ".arqux").mkdir(parents=True)
    real = base / "Real"
    real.mkdir()
    init_project(name="Real", path=str(real), ctx=arqux_env.gov_ctx)

    snapshot = collect_workspace(arqux_env.ws_root, arqux_env.gov_ctx)["snapshot"]
    ids = [p["id"] for p in snapshot["projects"]]
    assert "Real" in ids
    assert "Mesa_de_entrada_AI" not in ids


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
    for key in ("tasks_open", "tasks_blocked", "blocked_blps", "pending",
                "ready", "manifest", "verdict", "gates_missing",
                "manifest_absent", "sealed_open", "closed_unsealed",
                "objectives", "objectives_total", "objectives_resolved",
                "objectives_unresolved", "undirected_blps"):
        assert key in closing, f"missing closing field: {key}"
    # pending weighs EVERYTHING it claims to weigh — manifest gates AND the
    # T-025 objective contract count.
    assert closing["pending"] == (
        closing["tasks_open"] + closing["tasks_blocked"]
        + closing["blocked_blps"] + closing["gates_missing"]
        + len(closing["objectives_unresolved"]) + len(closing["undirected_blps"])
        + (0 if closing["objectives_total"] else 1)
    )
    assert closing["ready"] == (closing["verdict"] == "ready")
    # The fixture cycle carries a real MANIFEST.md — surfaced, not invented.
    assert closing["manifest"]["present"] is True


def test_indicators_cycle_closing_verdict(arqux_env, monkeypatch):
    """H-01/H-02/H-08 remediation: the gate's verdict is a code, never
    inferred. An open cycle with unmet gates is 'pending'; recording a seal
    on an open cycle flips it to the 'sealed_open' anomaly; a closed cycle
    without a seal is 'closed_unsealed' — never 'ready to close'."""
    monkeypatch.chdir(arqux_env.proj_root)
    from arqux.indicators import collect_cycle

    env = arqux_env
    # T-024: the shared fixture now ships a satisfied §9 table; this test
    # needs a pending gate. cycle.update reconciles, so the frontmatter
    # quality_gates@ block (which indicators reads) follows the §9 row.
    from arqux.handlers.cycle import update_cycle_section

    update_cycle_section(
        env.cycle_id, 9,
        "| Compuerta | Estado |\n|---|---|\n"
        "| has_clear_purpose | ☐ |\n"
        "| has_explicit_scope | ✅ |\n"
        "| has_measurable_objectives | ✅ |\n"
        "| has_operational_guidelines | ✅ |\n"
        "| has_control_points | ✅ |\n"
        "| aligns_with_project | ✅ |",
        path=str(env.proj_root), ctx=env.gov_ctx,
    )
    cyc = collect_cycle(env.proj_root, env.cycle_id, env.gov_ctx,
                        ws_root=env.ws_root)
    closing = cyc["closing"]
    # Fixture cycle: open, manifest present, no seal — an open cycle with
    # pending gates (or none) is never 'closed' nor 'sealed_open'.
    assert closing["manifest_absent"] is False
    assert closing["closed_unsealed"] is False
    assert closing["verdict"] in ("pending", "ready")
    assert closing["ready"] == (closing["verdict"] == "ready")
    if closing["manifest"].get("gates_total", 0) > 0:
        # Gates declared but not met — they weigh into pending.
        assert closing["gates_missing"] > 0
        assert closing["verdict"] == "pending"

    # Recorded seal on an open cycle -> sealed_open anomaly, never ready.
    mdir = env.proj_root / ".arqux" / "cycles" / env.cycle_id
    mf = mdir / "MANIFEST.md"
    text = mf.read_text(encoding="utf-8")
    assert text.startswith("---\n"), "fixture MANIFEST.md must carry frontmatter"
    mf.write_text(text.replace("---\n", "---\nseal_sha256: deadbeef\n", 1),
                  encoding="utf-8")
    cyc2 = collect_cycle(env.proj_root, env.cycle_id, env.gov_ctx,
                         ws_root=env.ws_root)
    assert cyc2["closing"]["verdict"] == "sealed_open"
    assert cyc2["closing"]["sealed_open"] is True
    assert cyc2["closing"]["ready"] is False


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


def test_indicators_task_registered_and_nano():
    """T-010: task level of the vision-by-indicators pattern."""
    assert "indicators.task" in REGISTRY
    spec = REGISTRY["indicators.task"]
    assert spec.fn is not None

    from arqux.handlers.handler import NANO_HANDLERS

    assert "indicators.task" in NANO_HANDLERS


def test_indicators_task_requires_id(arqux_env, monkeypatch):
    monkeypatch.chdir(arqux_env.proj_root)
    out = REGISTRY["indicators.task"].fn(
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx
    )
    fields = _out_fields(out)
    assert fields.get("code") == "INVALID_ARGS"


def _make_governed_task(arqux_env):
    """The fixture env has no governed tasks — create one the governed way."""
    from arqux.handlers import REGISTRY as _R

    _R["task.create"].fn(
        obj="test work order",
        proc=["step one", "step two"],
        ac=["criterion one"],
        assignee="test-executor",
        path=str(arqux_env.proj_root),
        ctx=arqux_env.gov_ctx,
    )
    from arqux.indicators import collect_project
    proj = collect_project(arqux_env.proj_root, arqux_env.gov_ctx,
                           ws_root=arqux_env.ws_root)
    tasks = proj["drill"]["tasks"]
    assert tasks, "governed task must appear in the drill"
    return tasks[0]


def test_indicators_task_handler_returns_block(arqux_env, monkeypatch):
    """The handler returns the governed task's work order — objective,
    steps, acceptance criteria, identity, evidence — the level's own form."""
    monkeypatch.chdir(arqux_env.proj_root)
    row = _make_governed_task(arqux_env)
    task_id = row["id"]

    out = REGISTRY["indicators.task"].fn(
        path=str(arqux_env.proj_root), task=task_id,
        cycle=row["cycle"], ctx=arqux_env.gov_ctx,
    )
    fields = _out_fields(out)

    assert fields["level"] == "task"
    assert fields["live"] is True
    for key in ("project", "task", "order", "identity", "evidence", "attention"):
        assert key in fields, f"missing indicator block: {key}"
    assert fields["task"]["id"] == task_id
    assert fields["task"]["kind"] == "governed"
    order = fields["order"]
    for key in ("objective", "steps", "claims", "objective_supplied",
                "procedure_supplied", "criteria_supplied"):
        assert key in order, f"missing order field: {key}"
    # Absent data stays absent — never coerced.
    assert isinstance(order["steps"], list)
    assert isinstance(order["claims"], list)


def test_indicators_task_unknown_id_errors(arqux_env, monkeypatch):
    monkeypatch.chdir(arqux_env.proj_root)
    out = REGISTRY["indicators.task"].fn(
        path=str(arqux_env.proj_root), task="T-999",
        ctx=arqux_env.gov_ctx,
    )
    fields = _out_fields(out)
    assert fields.get("code") == "NOT_FOUND"


def test_indicators_task_is_slice_of_project(arqux_env, monkeypatch):
    """Parity: task indicators slice collect_project — the same row the
    project drill serves, never an independent re-read."""
    monkeypatch.chdir(arqux_env.proj_root)
    row = _make_governed_task(arqux_env)
    from arqux.indicators import collect_task

    task = collect_task(arqux_env.proj_root, row["id"],
                        arqux_env.gov_ctx, ws_root=arqux_env.ws_root,
                        cycle=row["cycle"])
    assert task["task"]["status"] == row["status"]
    assert task["task"]["cycle"] == row["cycle"]


def test_indicators_task_on_read_allowlist():
    assert READ_ALLOWLIST.get("indicators_task") == "indicators.task"
