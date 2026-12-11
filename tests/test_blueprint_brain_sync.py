"""BLP-005 H-02 / H-08 — the brain must not contradict itself.

``FCS:current`` carries both a human ``what`` and a machine ``cycle``. The
cycle is what routes later blueprint lookups. ``blueprint.ready`` used to
write a focus naming the blueprint while leaving ``cycle`` pointing at a
previous, closed cycle — a self-contradictory entry in the exact field that
decides where writes land.
"""

from __future__ import annotations

from pathlib import Path

from arqux.handlers.blueprint.lifecycle import claim_blueprint, ready_blueprint


def _bp_file(env) -> Path:
    return (
        env.proj_root / ".arqux" / "cycles" / env.cycle_id
        / "blueprints" / f"{env.bp_id}.md"
    )


def _read_fcs(env) -> dict:
    from arqux.state import crud_read

    brain = env.proj_root / ".arqux" / "brain.cortex"
    result = crud_read(brain, "FCS:current")
    entries = result.get("entries") or []
    return entries[0].get("value", {}) if entries else {}


def _prepare(env) -> None:
    from arqux.handlers.blueprint.lifecycle import _pending_placeholders

    from ._blueprint_gates import satisfy_quality_gates

    bp_file = _bp_file(env)
    for marker in _pending_placeholders(bp_file, env.proj_root):
        text = bp_file.read_text(encoding="utf-8")
        bp_file.write_text(text.replace(marker, "filled"), encoding="utf-8")
    satisfy_quality_gates(env.proj_root, env.bp_id, env.cycle_id)


class TestFocusCycleCoherence:
    def test_ready_writes_the_right_cycle(self, arqux_env) -> None:
        """ready must set FCS.cycle to the blueprint's own cycle."""
        _prepare(arqux_env)
        out = ready_blueprint(
            arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-WORK", out

        fcs = _read_fcs(arqux_env)
        assert fcs.get("cycle") == arqux_env.cycle_id

    def test_focus_and_cycle_do_not_contradict(self, arqux_env) -> None:
        """The regression itself: what names one cycle, cycle names another."""
        _prepare(arqux_env)
        ready_blueprint(
            arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        fcs = _read_fcs(arqux_env)
        what = str(fcs.get("what", ""))
        cycle = str(fcs.get("cycle", ""))

        assert cycle, "FCS.cycle must be populated"
        # If the focus text mentions a cycle explicitly, it must be this one.
        import re
        mentioned = re.findall(r"CYCLE-[A-Z0-9]+", what)
        for candidate in mentioned:
            assert candidate == cycle, (
                f"FCS is contradictory: what mentions {candidate}, cycle says {cycle}"
            )

    def test_claim_keeps_the_cycle_aligned(self, arqux_env) -> None:
        _prepare(arqux_env)
        ready_blueprint(
            arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        claim_blueprint(
            arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        fcs = _read_fcs(arqux_env)
        assert fcs.get("cycle") == arqux_env.cycle_id
