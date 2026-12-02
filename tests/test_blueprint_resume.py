"""BLP-005 — an interrupted run is resumable from the blueprint itself.

The point of writing each claim to disk before the work runs is that a cut
leaves a map. These tests simulate the cut by writing the state the interrupted
run would have left, then require the next run to continue from there instead
of starting over — and to not burn the attempt budget doing so.
"""

from __future__ import annotations

from pathlib import Path

from arqux.handlers.blueprint.execute import ATTEMPTS_KEY, execute_blueprint
from arqux.handlers.blueprint.lifecycle import claim_blueprint, ready_blueprint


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

def _bp_file(env) -> Path:
    return (
        env.proj_root / ".arqux" / "cycles" / env.cycle_id
        / "blueprints" / f"{env.bp_id}.md"
    )


def _read_fm(env) -> dict[str, str]:
    text = _bp_file(env).read_text(encoding="utf-8")
    front = text.split("---", 2)[1]
    out: dict[str, str] = {}
    for line in front.splitlines():
        if ":" in line and not line.strip().startswith("#"):
            key, _, value = line.partition(":")
            out[key.strip()] = value.strip().strip('"')
    return out


def _read_body(env) -> str:
    return _bp_file(env).read_text(encoding="utf-8").split("---", 2)[2]


def _install_tasks(env, lines: list[str]) -> None:
    """Put explicit §14 tasks (with [exec:...]) into the fixture blueprint."""
    bp_file = _bp_file(env)
    text = bp_file.read_text(encoding="utf-8")
    import re

    block = "\n".join(lines)
    text = re.sub(
        r"(<!-- BLP:14 -->).*?(<!-- /BLP:14 -->)",
        rf"\1\n## §14: Tareas\n\n{block}\n\2",
        text,
        flags=re.DOTALL,
    )
    bp_file.write_text(text, encoding="utf-8")


def _prepare(env) -> None:
    from arqux.handlers.blueprint.lifecycle import _pending_placeholders

    bp_file = _bp_file(env)
    for marker in _pending_placeholders(bp_file, env.proj_root):
        text = bp_file.read_text(encoding="utf-8")
        bp_file.write_text(text.replace(marker, "filled"), encoding="utf-8")
    _satisfy_gates_for_ready(env.proj_root, env.bp_id)
    ready_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)
    out = claim_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)
    assert out.profile == "OUT-WORK", out


def _two_tasks(env) -> None:
    _install_tasks(env, [
        "- [ ] **T-1.1:** escribir uno [exec:write_file path=a.txt content=uno]",
        "- [ ] **T-1.2:** escribir dos [exec:write_file path=b.txt content=dos]",
    ])


# ---------------------------------------------------------------------------
# AC-01 — the cut leaves the claim on disk
# ---------------------------------------------------------------------------


class TestInterruptionLeavesMap:
    def test_claim_survives_on_disk(self, arqux_env) -> None:
        """A claimed task is written before the work runs, so it survives."""
        _two_tasks(arqux_env)
        _prepare(arqux_env)

        from arqux.handlers.blueprint.manage import task_blueprint
        out = task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-WORK", out

        # Simulate the cut here: no completion, process dies.
        body = _read_body(arqux_env)
        assert "- [~] **T-1.1" in body
        assert "claim @" in body
        assert "- [ ] **T-1.2" in body, "the next task must remain untouched"


# ---------------------------------------------------------------------------
# AC-02 — resuming does not consume the attempt budget
# ---------------------------------------------------------------------------


class TestResumeDoesNotBurnBudget:
    def test_resume_does_not_increment_attempts(self, arqux_env) -> None:
        _two_tasks(arqux_env)
        _prepare(arqux_env)

        before = int(_read_fm(arqux_env).get(ATTEMPTS_KEY, 0) or 0)

        from arqux.handlers.blueprint.manage import task_blueprint
        task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        # Resume: a live claim exists, so the run continues the same attempt.
        execute_blueprint(
            arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        after = int(_read_fm(arqux_env).get(ATTEMPTS_KEY, 0) or 0)
        assert after == before, "resuming must not consume an attempt"

    def test_fresh_run_does_increment_attempts(self, arqux_env) -> None:
        """The complement: a real run still counts, or the budget is useless."""
        _two_tasks(arqux_env)
        _prepare(arqux_env)

        before = int(_read_fm(arqux_env).get(ATTEMPTS_KEY, 0) or 0)
        execute_blueprint(
            arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        after = int(_read_fm(arqux_env).get(ATTEMPTS_KEY, 0) or 0)

        assert after == before + 1

    def test_three_interruptions_do_not_exhaust_budget(self, arqux_env) -> None:
        """Three cuts are still one attempt: the budget counts failures only."""
        _two_tasks(arqux_env)
        _prepare(arqux_env)
        from arqux.handlers.blueprint.manage import task_blueprint

        for _ in range(3):
            task_blueprint(
                arqux_env.bp_id, "T-1.1", "in_progress",
                path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
            )
            execute_blueprint(
                arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
            )

        used = int(_read_fm(arqux_env).get(ATTEMPTS_KEY, 0) or 0)
        assert used < 3, f"interruptions exhausted the budget (used={used})"


# ---------------------------------------------------------------------------
# AC-01/AC-18 — a run claims, executes and closes, task by task
# ---------------------------------------------------------------------------


class TestExecutionWritesPerTask:
    def test_run_completes_both_tasks_with_evidence(self, arqux_env) -> None:
        _two_tasks(arqux_env)
        _prepare(arqux_env)

        out = execute_blueprint(
            arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        body = _read_body(arqux_env)
        assert "- [x] **T-1.1" in body
        assert "- [x] **T-1.2" in body
        assert "done @" in body
        # The real side effects happened.
        assert (arqux_env.proj_root / "a.txt").exists()
        assert (arqux_env.proj_root / "b.txt").exists()
        assert out.profile in ("OUT-WORK",), out
