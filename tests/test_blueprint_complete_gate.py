"""BLP-005 — closing a blueprint requires tasks that are actually closed.

``blueprint.complete`` already refused unchecked tasks. It did not refuse two
subtler lies:

  * a task left ``[~]`` — a claim nobody resolved, work in flight
  * a task marked ``[x]`` with no done note — completion nobody can verify

The second is exactly what BLP-004 did with 40 tasks before its 28 criteria
were ever certified.
"""

from __future__ import annotations

import re
from pathlib import Path

from arqux.handlers.blueprint.lifecycle import claim_blueprint, ready_blueprint
from arqux.handlers.blueprint.review import complete_blueprint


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


def _read_body(env) -> str:
    return _bp_file(env).read_text(encoding="utf-8").split("---", 2)[2]


def _prepare(env) -> None:
    from arqux.handlers.blueprint.lifecycle import _pending_placeholders

    bp_file = _bp_file(env)
    for marker in _pending_placeholders(bp_file, env.proj_root):
        text = bp_file.read_text(encoding="utf-8")
        bp_file.write_text(text.replace(marker, "filled"), encoding="utf-8")
    _satisfy_gates_for_ready(env.proj_root, env.bp_id)
    ready_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)
    claim_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)


def _set_section14(env, lines: list[str]) -> None:
    bp_file = _bp_file(env)
    text = bp_file.read_text(encoding="utf-8")
    block = "\n".join(lines)
    text = re.sub(
        r"(<!-- BLP:14 -->).*?(<!-- /BLP:14 -->)",
        rf"\1\n## §14: Tareas\n\n{block}\n\2",
        text,
        flags=re.DOTALL,
    )
    bp_file.write_text(text, encoding="utf-8")


class TestCompleteRejectsOpenClaims:
    def test_live_claim_blocks_completion(self, arqux_env) -> None:
        """A `[~]` is work in flight, not work done."""
        _set_section14(arqux_env, ["- [ ] **T-1.1:** una tarea"])
        _prepare(arqux_env)

        from arqux.handlers.blueprint.manage import task_blueprint
        task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert "- [~] **T-1.1" in _read_body(arqux_env)

        out = complete_blueprint(
            arqux_env.bp_id, evidence="intento de cierre",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "EXECUTION_INCOMPLETE"
        assert out.fields.get("missing_tasks"), "the open claim must be reported"


class TestCompleteRejectsUnprovenTasks:
    def test_checked_without_evidence_blocks_completion(self, arqux_env) -> None:
        """BLP-004's pattern: 40 tasks checked, nothing verifiable."""
        _set_section14(arqux_env, ["- [ ] **T-1.1:** una tarea"])
        _prepare(arqux_env)

        # Flip the marker by hand — exactly the shortcut that must now fail.
        bp_file = _bp_file(arqux_env)
        text = bp_file.read_text(encoding="utf-8")
        text = text.replace("- [ ] **T-1.1:", "- [x] **T-1.1:")
        bp_file.write_text(text, encoding="utf-8")
        assert "- [x] **T-1.1" in _read_body(arqux_env)

        out = complete_blueprint(
            arqux_env.bp_id, evidence="todo hecho, confia en mi",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "EXECUTION_INCOMPLETE"
        assert "T-1.1" in str(out.fields.get("tasks_without_evidence"))

    def test_checked_with_evidence_passes_that_gate(self, arqux_env) -> None:
        """The complement: honest work must not be blocked."""
        _set_section14(arqux_env, ["- [ ] **T-1.1:** una tarea"])
        _prepare(arqux_env)

        from arqux.handlers.blueprint.manage import task_blueprint
        closed = task_blueprint(
            arqux_env.bp_id, "T-1.1", "completed",
            evidence="pytest tests/test_x.py 7 passed",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert closed.profile == "OUT-WORK", closed

        out = complete_blueprint(
            arqux_env.bp_id, evidence="todo verificado",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        # It may still fail for AC reasons; it must NOT fail for task evidence.
        if out.profile == "OUT-ERROR":
            assert "tasks_without_evidence" not in out.fields
