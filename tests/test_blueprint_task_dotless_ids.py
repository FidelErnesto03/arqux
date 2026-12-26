"""Issue 2026-12-22: blueprint.task failed on T-N ids without a decimal part.

BLP-023 of Conquistadores used T-1..T-7; the post-write verification (and the
claim parser, the execution-complete gate and the indicators parser) only
recognised ``T-N.N`` ids, so marking those tasks completed returned
WRITE_NOT_VERIFIED even though the write had landed on disk.
"""

from __future__ import annotations

from pathlib import Path

from arqux.handlers.blueprint.lifecycle import (
    _pending_placeholders,
    claim_blueprint,
    ready_blueprint,
)
from arqux.handlers.blueprint.manage import task_blueprint, update_blueprint

from ._blueprint_gates import satisfy_quality_gates

DOTLESS_TASKS = (
    "- [ ] **T-1:** primera tarea\n"
    "- [ ] **T-2:** segunda tarea\n"
    "- [ ] **T-3:** tercera tarea"
)


def _bp_file(env) -> Path:
    return (
        env.proj_root / ".arqux" / "cycles" / env.cycle_id
        / "blueprints" / f"{env.bp_id}.md"
    )


def _write_tasks(env) -> None:
    out = update_blueprint(
        env.bp_id, section="14", content=DOTLESS_TASKS,
        path=str(env.proj_root), ctx=env.gov_ctx,
    )
    assert out.profile == "OUT-WORK", out


def _ready(env) -> None:
    _write_tasks(env)
    bp_file = _bp_file(env)
    for marker in _pending_placeholders(bp_file, env.proj_root):
        text = bp_file.read_text(encoding="utf-8")
        bp_file.write_text(text.replace(marker, "filled"), encoding="utf-8")
    satisfy_quality_gates(env.proj_root, env.bp_id, env.cycle_id)
    out = ready_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)
    assert out.profile == "OUT-WORK", out


def _in_progress(env) -> None:
    _ready(env)
    out = claim_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)
    assert out.profile == "OUT-WORK", out


def test_completing_dotless_task_verifies_write(arqux_env):
    _in_progress(arqux_env)
    claimed = task_blueprint(
        arqux_env.bp_id, "T-1", "in_progress",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert claimed.profile == "OUT-WORK", claimed

    done = task_blueprint(
        arqux_env.bp_id, "T-1", "completed",
        evidence="evidencia de prueba",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert done.profile == "OUT-WORK", done
    assert done.fields["verified"] is True

    body = _bp_file(arqux_env).read_text(encoding="utf-8")
    assert "- [x] **T-1:**" in body
    assert "done @" in body


def test_sequential_guard_sees_dotless_claim(arqux_env):
    _in_progress(arqux_env)
    first = task_blueprint(
        arqux_env.bp_id, "T-1", "in_progress",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert first.profile == "OUT-WORK", first

    second = task_blueprint(
        arqux_env.bp_id, "T-2", "in_progress",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert second.profile == "OUT-ERROR", second
    assert second.fields["code"] == "SEQUENCE_VIOLATION"
    assert "T-1" in str(second.fields["blocking"])


def test_completing_dotless_task_frees_the_next_claim(arqux_env):
    _in_progress(arqux_env)
    task_blueprint(
        arqux_env.bp_id, "T-1", "in_progress",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    task_blueprint(
        arqux_env.bp_id, "T-1", "completed",
        evidence="evidencia de prueba",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    nxt = task_blueprint(
        arqux_env.bp_id, "T-2", "in_progress",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert nxt.profile == "OUT-WORK", nxt


def test_claim_scope_accepts_dotless_task_id(arqux_env):
    _ready(arqux_env)
    out = claim_blueprint(
        arqux_env.bp_id, path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        scope="task:T-1",
    )
    assert out.profile == "OUT-WORK", out


def test_task_lines_outside_14_guard_covers_dotless(arqux_env):
    out = update_blueprint(
        arqux_env.bp_id, section="7",
        content="Reglas:\n- [ ] **T-7:** tarea infiltrada",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert out.profile == "OUT-ERROR", out
    assert out.fields["code"] == "INVALID_ARGS"
    assert "§14" in out.message


def test_complete_gate_flags_dotless_task_without_evidence():
    from arqux.handlers.blueprint._helpers import _validate_execution_complete

    body = (
        "## §14: Tareas\n"
        "- [x] **T-1:** hecha sin nota\n"
    )
    errors = _validate_execution_complete(body, "evidence")
    assert errors["tasks_without_evidence"] == ["T-1"]


def test_task_has_evidence_reads_dotless_block():
    from arqux.handlers.blueprint._helpers import _task_has_evidence

    body = (
        "- [x] **T-2:** algo\n"
        "  > [2026-12-22T00:00:00Z] done @Alfred — evidencia\n"
    )
    assert _task_has_evidence(body, "T-2")
    assert not _task_has_evidence(body, "T-3")


def test_execute_helpers_read_dotless_ids():
    from arqux.handlers.blueprint.execute import _live_claim, _task_id_of

    assert _task_id_of("- [ ] **T-2:** algo") == "T-2"
    body = "- [~] **T-2:** algo\n> [ts] claim @Alfred scope=sequential\n"
    assert _live_claim(body) == "T-2"
