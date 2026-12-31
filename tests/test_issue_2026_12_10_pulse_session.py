"""Regression for the 2026-12-10 Mesa_de_entrada_AI issue.

PULSE-writing blueprint handlers must surface TIMELOG_UNBOUND when the
execution has no bound session, and evidence.list must return events in
chronological order across legacy brain PULSE and session timelog events.
"""

from __future__ import annotations

from pathlib import Path

from arqux.execution import mint_execution_key
from arqux.handlers.blueprint.lifecycle import claim_blueprint, ready_blueprint
from arqux.handlers.blueprint.manage import task_blueprint, update_blueprint
from arqux.permissions import PermissionContext
from arqux.session_identity import open_session


def _bp_file(env) -> Path:
    return (
        env.proj_root / ".arqux" / "cycles" / env.cycle_id
        / "blueprints" / f"{env.bp_id}.md"
    )


def _prepare(env) -> None:
    bp_file = _bp_file(env)
    from arqux.handlers.blueprint.lifecycle import _pending_placeholders

    for marker in _pending_placeholders(bp_file, env.proj_root):
        text = bp_file.read_text(encoding="utf-8")
        bp_file.write_text(text.replace(marker, "filled"), encoding="utf-8")
    from ._blueprint_gates import satisfy_quality_gates

    satisfy_quality_gates(env.proj_root, env.bp_id)
    out = ready_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)
    assert out.profile == "OUT-WORK", out
    out = claim_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)
    assert out.profile == "OUT-WORK", out


def _warnings(result) -> list[str]:
    return list(result.fields.get("warnings") or [])


class TestBlueprintWarnsWhenUnbound:
    def test_task_warns_timelog_unbound(self, arqux_env) -> None:
        _prepare(arqux_env)
        out = task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-WORK", out
        assert any("TIMELOG_UNBOUND" in w and "blueprint.task" in w
                   for w in _warnings(out)), out.fields

    def test_update_warns_timelog_unbound(self, arqux_env) -> None:
        _prepare(arqux_env)
        out = update_blueprint(
            arqux_env.bp_id, note="nota de prueba",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-WORK", out
        assert any("TIMELOG_UNBOUND" in w and "blueprint.update" in w
                   for w in _warnings(out)), out.fields

    def test_task_with_bound_session_does_not_warn(self, arqux_env) -> None:
        _prepare(arqux_env)
        key = mint_execution_key()
        open_session(arqux_env.proj_root, agent="test-governor",
                     project="test-proj", execution=key, scope="CYCLE-TEST")
        ctx = PermissionContext(agent_id="test-governor", role="governor",
                                execution_key=key)
        out = task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=ctx,
        )
        assert out.profile == "OUT-WORK", out
        assert not any("TIMELOG_UNBOUND" in w for w in _warnings(out)), out.fields


class TestEvidenceChronologicalOrder:
    def test_evidence_list_sorts_by_ts(self, arqux_env, monkeypatch) -> None:
        from arqux import pulse as pulse_mod

        times = iter(["2026-12-11T10:00:00Z", "2026-12-11T09:00:00Z"])
        monkeypatch.setattr(pulse_mod, "_now_iso", lambda: next(times))
        pulse_mod.record_pulse(arqux_env.proj_root, task_id="T-1.1",
                               kind="note", agent="test-governor",
                               payload="evento posterior")
        pulse_mod.record_pulse(arqux_env.proj_root, task_id="T-1.1",
                               kind="note", agent="test-governor",
                               payload="evento anterior")

        events = pulse_mod.read_pulse_from_brain(arqux_env.proj_root, limit=None)
        ts = [e["ts"] for e in events]
        assert ts == sorted(ts), ts
        assert ts == ["2026-12-11T09:00:00Z", "2026-12-11T10:00:00Z"]

    def test_since_filter_runs_over_the_sorted_stream(self, arqux_env, monkeypatch) -> None:
        from arqux import pulse as pulse_mod

        times = iter(["2026-12-11T10:00:00Z", "2026-12-11T09:00:00Z"])
        monkeypatch.setattr(pulse_mod, "_now_iso", lambda: next(times))
        pulse_mod.record_pulse(arqux_env.proj_root, task_id="T-1.1",
                               kind="note", agent="test-governor",
                               payload="evento posterior")
        pulse_mod.record_pulse(arqux_env.proj_root, task_id="T-1.1",
                               kind="note", agent="test-governor",
                               payload="evento anterior")

        events = pulse_mod.read_pulse_from_brain(
            arqux_env.proj_root, since="2026-12-11T09:30:00Z", limit=None,
        )
        assert [e["ts"] for e in events] == ["2026-12-11T10:00:00Z"]
