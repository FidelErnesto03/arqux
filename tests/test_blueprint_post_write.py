"""BLP-005 H-04 — an ``ok`` is not evidence; the effect is.

The handler used to report success from the value the writer returned. If the
write silently failed, or landed somewhere else, the caller was told ``ok``
anyway — that is how a blueprint gets marked done while its file never
changed. These tests break the writer on purpose and require the handler to
refuse instead of lying.
"""

from __future__ import annotations

from pathlib import Path

import arqux.handlers.blueprint.manage as manage
from arqux.handlers.blueprint.lifecycle import claim_blueprint, ready_blueprint
from arqux.handlers.blueprint.manage import task_blueprint


def _satisfy_gates_for_ready(proj_root, bp_id, cycle_id=None):
    from pathlib import Path as _P
    root = _P(proj_root)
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


def _prepare(env) -> None:
    bp_file = _bp_file(env)
    from arqux.handlers.blueprint.lifecycle import _pending_placeholders

    for marker in _pending_placeholders(bp_file, env.proj_root):
        text = bp_file.read_text(encoding="utf-8")
        bp_file.write_text(text.replace(marker, "filled"), encoding="utf-8")
    # Satisfy quality gates required by ready/claim (issue 2026-12-01).
    text = bp_file.read_text(encoding="utf-8")
    for gate in [
        "has_clear_objective",
        "has_verifiable_preconditions",
        "has_scope_and_exclusions",
        "has_acceptance_criteria",
        "has_work_procedure",
        "has_required_validations",
        "has_learning_recorded",
    ]:
        text = text.replace(f"{gate}: false", f"{gate}: true")
    bp_file.write_text(text, encoding="utf-8")
    _satisfy_gates_for_ready(env.proj_root, env.bp_id)
    ready_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)
    out = claim_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)
    assert out.profile == "OUT-WORK", out


def test_successful_write_reports_verified(arqux_env) -> None:
    _prepare(arqux_env)
    out = task_blueprint(
        arqux_env.bp_id, "T-1.1", "in_progress",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )

    assert out.profile == "OUT-WORK", out
    assert out.fields["verified"] is True
    assert out.fields["cycle"] == arqux_env.cycle_id
    assert out.fields["path"].endswith(f"{arqux_env.bp_id}.md")


def test_silent_write_failure_is_refused_not_reported_as_ok(
    arqux_env, monkeypatch
) -> None:
    """A writer that writes nothing must produce WRITE_NOT_VERIFIED."""
    _prepare(arqux_env)

    def _silent_noop(path, fm, body):  # noqa: ANN001 - test double
        return None

    monkeypatch.setattr(manage, "_write_blueprint", _silent_noop)

    out = task_blueprint(
        arqux_env.bp_id, "T-1.1", "in_progress",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )

    assert out.profile == "OUT-ERROR", out
    assert out.fields["code"] == "WRITE_NOT_VERIFIED"


def test_write_to_another_file_is_refused(arqux_env, monkeypatch) -> None:
    """The write landing somewhere else must not be reported as success."""
    _prepare(arqux_env)
    decoy = _bp_file(arqux_env).with_name("BLP-DECOY.md")

    def _write_elsewhere(path, fm, body):  # noqa: ANN001 - test double
        decoy.write_text("---\nblueprint_id: BLP-DECOY\n---\n", encoding="utf-8")

    monkeypatch.setattr(manage, "_write_blueprint", _write_elsewhere)

    out = task_blueprint(
        arqux_env.bp_id, "T-1.1", "in_progress",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )

    assert out.profile == "OUT-ERROR", out
    assert out.fields["code"] == "WRITE_NOT_VERIFIED"


def test_completion_verification_checks_the_done_note(arqux_env, monkeypatch) -> None:
    """Marking [x] without persisting the done note must be refused."""
    _prepare(arqux_env)
    original = manage._write_blueprint

    def _write_without_note(path, fm, body):  # noqa: ANN001 - test double
        # Strip the done annotation the handler added, keeping only the marker.
        stripped = "\n".join(
            line for line in body.splitlines() if "done @" not in line
        )
        original(path, fm, stripped)

    monkeypatch.setattr(manage, "_write_blueprint", _write_without_note)

    out = task_blueprint(
        arqux_env.bp_id, "T-1.1", "completed",
        evidence="deberia estar en disco",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )

    assert out.profile == "OUT-ERROR", out
    assert out.fields["code"] == "WRITE_NOT_VERIFIED"
