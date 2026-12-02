"""BLP-005 — the claim protocol and its guards.

The blueprint is the resume map: a task is claimed on disk before the work
runs, and closed with evidence before the next one is taken. These tests pin
the two things that make the map trustworthy:

  * the claim survives on disk with agent, timestamp and scope (AC-01)
  * the declared scope decides whether a concurrent claim is legal (AC-03/04)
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

def _bp_file(env) -> Path:
    return (
        env.proj_root / ".arqux" / "cycles" / env.cycle_id
        / "blueprints" / f"{env.bp_id}.md"
    )


def _body(env) -> str:
    text = _bp_file(env).read_text(encoding="utf-8")
    return text.split("---", 2)[2]


def _digest(env) -> str:
    return hashlib.sha256(_bp_file(env).read_bytes()).hexdigest()


def _prepare(env, scope: str = "sequential") -> None:
    bp_file = _bp_file(env)
    from arqux.handlers.blueprint.lifecycle import _pending_placeholders

    for marker in _pending_placeholders(bp_file, env.proj_root):
        text = bp_file.read_text(encoding="utf-8")
        bp_file.write_text(text.replace(marker, "filled"), encoding="utf-8")
    _satisfy_gates_for_ready(env.proj_root, env.bp_id)
    ready_blueprint(env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx)
    out = claim_blueprint(
        env.bp_id, path=str(env.proj_root), ctx=env.gov_ctx, scope=scope,
    )
    assert out.profile == "OUT-WORK", out


# ---------------------------------------------------------------------------
# AC-01 — the claim lands on disk before the work runs
# ---------------------------------------------------------------------------


class TestClaimPersists:
    def test_claim_writes_agent_timestamp_and_scope(self, arqux_env) -> None:
        _prepare(arqux_env)
        out = task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-WORK", out

        body = _body(arqux_env)
        assert "claim @" in body
        assert "scope=sequential" in body
        # The task line itself is now marked as claimed.
        assert "- [~] **T-1.1" in body

    def test_claim_response_names_cycle_and_path(self, arqux_env) -> None:
        """H-04: the answer says where it wrote, not just that it wrote."""
        _prepare(arqux_env)
        out = task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.fields["cycle"] == arqux_env.cycle_id
        assert out.fields["path"].endswith(f"{arqux_env.bp_id}.md")

    def test_second_claim_is_refused_under_sequential(self, arqux_env) -> None:
        """AC-03: sequential means exactly one live claim."""
        _prepare(arqux_env)
        first = task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert first.profile == "OUT-WORK", first

        second = task_blueprint(
            arqux_env.bp_id, "T-1.2", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        assert second.profile == "OUT-ERROR", second
        assert second.fields["code"] == "SEQUENCE_VIOLATION"
        assert "T-1.1" in str(second.fields["blocking"])

    def test_completing_frees_the_next_claim(self, arqux_env) -> None:
        _prepare(arqux_env)
        task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        closed = task_blueprint(
            arqux_env.bp_id, "T-1.1", "completed",
            evidence="pytest 12 passed",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert closed.profile == "OUT-WORK", closed

        nxt = task_blueprint(
            arqux_env.bp_id, "T-1.2", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert nxt.profile == "OUT-WORK", nxt


# ---------------------------------------------------------------------------
# AC-04 — per-task scope allows parallel work, but not the same task twice
# ---------------------------------------------------------------------------


class TestPerTaskScope:
    def test_two_tasks_can_be_claimed_in_parallel(self, arqux_env) -> None:
        _prepare(arqux_env, scope="task:T-1.1")

        first = task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        second = task_blueprint(
            arqux_env.bp_id, "T-1.2", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        assert first.profile == "OUT-WORK", first
        assert second.profile == "OUT-WORK", second
        body = _body(arqux_env)
        assert "- [~] **T-1.1" in body
        assert "- [~] **T-1.2" in body

    def test_same_task_cannot_be_claimed_twice(self, arqux_env) -> None:
        """AC-04: exclusivity per task_id even in parallel scope."""
        from arqux.permissions import ROLE_EXECUTOR, PermissionContext

        _prepare(arqux_env, scope="task:T-1.1")
        task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        other = PermissionContext(agent_id="otro-agente", role=ROLE_EXECUTOR)
        out = task_blueprint(
            arqux_env.bp_id, "T-1.1", "in_progress",
            path=str(arqux_env.proj_root), ctx=other,
        )

        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "CLAIM_CONFLICT"


# ---------------------------------------------------------------------------
# AC-05 — closing requires evidence
# ---------------------------------------------------------------------------


class TestEvidenceRequired:
    def test_completion_without_evidence_is_refused(self, arqux_env) -> None:
        _prepare(arqux_env)
        before = _digest(arqux_env)

        out = task_blueprint(
            arqux_env.bp_id, "T-1.1", "completed",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )

        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "EVIDENCE_REQUIRED"
        assert _digest(arqux_env) == before, "no write may happen without evidence"

    def test_completion_with_evidence_records_it(self, arqux_env) -> None:
        _prepare(arqux_env)
        out = task_blueprint(
            arqux_env.bp_id, "T-1.1", "completed",
            evidence="tests/test_x.py 7 passed",
            path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
        )
        assert out.profile == "OUT-WORK", out

        body = _body(arqux_env)
        assert "done @" in body
        assert "tests/test_x.py 7 passed" in body
        assert "- [x] **T-1.1" in body


# ---------------------------------------------------------------------------
# Claim from a legacy blueprint with no annotations must keep working
# ---------------------------------------------------------------------------


def test_legacy_blueprint_without_claims_still_works(arqux_env) -> None:
    _prepare(arqux_env)
    out = task_blueprint(
        arqux_env.bp_id, "T-1.1", "in_progress",
        path=str(arqux_env.proj_root), ctx=arqux_env.gov_ctx,
    )
    assert out.profile == "OUT-WORK", out
