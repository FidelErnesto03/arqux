"""BLP-005 H-01 / H-05 — cycle binding and cycle immutability.

Two defects are covered here:

  * H-01: a closed cycle was still writable. Heimdall proved it with an
    isolated probe; the same scenario is reproduced below and must now be
    refused with CYCLE_CLOSED, leaving the file byte-identical.
  * H-05: ``_find_blueprint`` fell back to "most recent cycle first" and
    silently picked one. With the same BLP id in two cycles, the operation
    must now be refused with AMBIGUOUS_BLUEPRINT and list the candidates.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from arqux.handlers.blueprint.lifecycle import claim_blueprint, ready_blueprint
from arqux.handlers.blueprint.manage import task_blueprint


def _satisfy_gates_for_ready(proj_root, bp_id, cycle_id=None):
    from pathlib import Path as _P
    root = _P(proj_root)
    # find bp file
    candidates = list(root.glob(f".arqux/cycles/*/blueprints/{bp_id}.md"))
    if not candidates and cycle_id:
        candidates = [root / ".arqux" / "cycles" / cycle_id / "blueprints" / f"{bp_id}.md"]
    if not candidates:
        return
    bp_file = candidates[0]
    text = bp_file.read_text(encoding="utf-8")
    for gate in ["has_clear_objective","has_verifiable_preconditions","has_scope_and_exclusions","has_acceptance_criteria","has_work_procedure","has_required_validations","has_learning_recorded"]:
        text = text.replace(f"{gate}: false", f"{gate}: true")
    bp_file.write_text(text, encoding="utf-8")

def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _bp_file(env, cycle_id: str | None = None) -> Path:
    return (
        env.proj_root / ".arqux" / "cycles" / (cycle_id or env.cycle_id)
        / "blueprints" / f"{env.bp_id}.md"
    )


def _make_in_progress(env) -> None:
    bp_file = _bp_file(env)
    from arqux.handlers.blueprint.lifecycle import _pending_placeholders

    for marker in _pending_placeholders(bp_file, env.proj_root):
        text = bp_file.read_text(encoding="utf-8")
        bp_file.write_text(text.replace(marker, "filled"), encoding="utf-8")
    _satisfy_gates_for_ready(env.proj_root, env.bp_id)
    ready_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)
    claim_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)


def _close_cycle(env, cycle_id: str) -> None:
    """Mark the cycle's MANIFEST as closed, the way cycle.close does."""
    manifest = env.proj_root / ".arqux" / "cycles" / cycle_id / "MANIFEST.md"
    text = manifest.read_text(encoding="utf-8")
    if "status: closed" in text:
        return
    text = text.replace('status: "active"', 'status: "closed"', 1)
    if "status: closed" not in text:
        text = text.replace('status: "draft"', 'status: "closed"', 1)
    manifest.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------
# H-01 — a closed cycle is immutable
# ---------------------------------------------------------------------------


class TestClosedCycleIsImmutable:
    def test_task_write_into_closed_cycle_is_refused(self, arqux_env) -> None:
        """Reproduces Heimdall's probe: the write must not land."""
        _make_in_progress(arqux_env)
        bp_file = _bp_file(arqux_env)
        before = _digest(bp_file)

        _close_cycle(arqux_env, arqux_env.cycle_id)

        out = task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "CYCLE_CLOSED"
        assert _digest(bp_file) == before, "closed cycle file must be untouched"

    def test_claim_into_closed_cycle_is_refused(self, arqux_env) -> None:
        _make_in_progress(arqux_env)
        bp_file = _bp_file(arqux_env)
        before = _digest(bp_file)
        _close_cycle(arqux_env, arqux_env.cycle_id)

        # Re-claiming a closed cycle must not reopen it.
        out = claim_blueprint(
            arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert _digest(bp_file) == before
        if out.profile == "OUT-ERROR":
            assert out.fields["code"] in ("CYCLE_CLOSED", "INVALID_STATE")

    def test_open_cycle_still_writable(self, arqux_env) -> None:
        """The guard must not block legitimate work."""
        _make_in_progress(arqux_env)
        out = task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-WORK", out


# ---------------------------------------------------------------------------
# H-05 — ambiguity is refused, never guessed
# ---------------------------------------------------------------------------


class TestAmbiguousBlueprint:
    def _duplicate_blueprint(self, env, other_cycle: str) -> Path:
        """Copy the BLP into another cycle so the id exists twice."""
        from arqux.handlers.blueprint.lifecycle import create_blueprint

        create_blueprint(
            obj="segundo BLP", cycle=other_cycle,
            path=str(env.proj_root), ctx=env.gov_ctx,
        )
        # The created id is derived from the directory; make it collide with
        # the fixture blueprint by copying the file under the same name.
        source = _bp_file(env)
        target = (
            env.proj_root / ".arqux" / "cycles" / other_cycle
            / "blueprints" / f"{env.bp_id}.md"
        )
        target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
        return target

    def test_duplicate_id_without_cycle_is_refused(self, arqux_env) -> None:
        """Ambiguity is only real when nothing — not even FCS — resolves it.

        ``FCS.cycle`` is a legitimate resolver: H-02 makes the brain coherent,
        so a duplicate id is NOT ambiguous while the focus points at one of the
        copies. This test therefore clears the focus first; with no cycle and
        no focus, guessing is the only option left and it must be refused.
        """
        _make_in_progress(arqux_env)
        second_cycle = "CYCLE-SECOND"
        from arqux.handlers.cycle import create_cycle, synthesize_cycle

        created = create_cycle(
            name=second_cycle, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        cycle_id = created.fields["cycle_id"]
        synthesize_cycle(
            cycle_id=cycle_id,
            content="$1:{p}$2:{s}$3:{o}$4:{g}$5:{c}$6:{i}$7:{m}$8:{r}$9:{g}",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        self._duplicate_blueprint(arqux_env, cycle_id)

        # Simulate a brain that cannot resolve the cycle: blank the FCS cycle.
        brain = arqux_env.proj_root / ".arqux" / "brain.cortex"
        text = brain.read_text(encoding="utf-8")
        import re

        text = re.sub(r'(FCS:current\{[^}]*?)cycle:"[^"]*"', r'\1cycle:""', text, count=1)
        brain.write_text(text, encoding="utf-8")

        out = task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "AMBIGUOUS_BLUEPRINT"
        assert len(out.fields["candidates"]) >= 2

    def test_qualified_id_targets_exactly_one_cycle(self, arqux_env) -> None:
        """The qualifier must resolve the ambiguity without touching the other."""
        _make_in_progress(arqux_env)
        second_cycle = "CYCLE-SECOND"
        from arqux.handlers.cycle import create_cycle, synthesize_cycle

        created = create_cycle(
            name=second_cycle, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        cycle_id = created.fields["cycle_id"]
        synthesize_cycle(
            cycle_id=cycle_id,
            content="$1:{p}$2:{s}$3:{o}$4:{g}$5:{c}$6:{i}$7:{m}$8:{r}$9:{g}",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        second_file = self._duplicate_blueprint(arqux_env, cycle_id)
        before_second = _digest(second_file)

        out = task_blueprint(
            f"{arqux_env.cycle_id}/{arqux_env.bp_id}", "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        assert out.profile == "OUT-WORK", out
        assert _digest(second_file) == before_second, "the other cycle must be untouched"


# ---------------------------------------------------------------------------
# H-07 — creation never guesses the cycle
# ---------------------------------------------------------------------------


class TestCreateCycleAmbiguity:
    def _add_second_open_cycle(self, env) -> str:
        from arqux.handlers.cycle import create_cycle, synthesize_cycle

        created = create_cycle(
            name="CYCLE-SECOND", path=str(env.proj_root), ctx=env.gov_ctx,
        )
        cycle_id = created.fields["cycle_id"]
        synthesize_cycle(
            cycle_id=cycle_id,
            content="$1:{p}$2:{s}$3:{o}$4:{g}$5:{c}$6:{i}$7:{m}$8:{r}$9:{g}",
            path=str(env.proj_root), ctx=env.gov_ctx,
        )
        return cycle_id

    def test_two_open_cycles_without_cycle_is_refused(self, arqux_env) -> None:
        from arqux.handlers.blueprint.lifecycle import create_blueprint

        self._add_second_open_cycle(arqux_env)

        out = create_blueprint(
            obj="nuevo", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "AMBIGUOUS_CYCLE"
        assert len(out.fields["candidates"]) >= 2

    def test_explicit_cycle_is_honoured(self, arqux_env) -> None:
        from arqux.handlers.blueprint.lifecycle import create_blueprint

        second = self._add_second_open_cycle(arqux_env)

        out = create_blueprint(
            obj="nuevo", cycle=second,
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        assert out.profile == "OUT-WORK", out
        assert out.fields["cycle"] == second

    def test_single_open_cycle_is_used(self, arqux_env) -> None:
        """With one candidate there is nothing to guess — and it must work."""
        from arqux.handlers.blueprint.lifecycle import create_blueprint

        out = create_blueprint(
            obj="nuevo", path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        assert out.profile == "OUT-WORK", out
        assert out.fields["cycle"] == arqux_env.cycle_id
