"""BLP-007 — the session hygiene gate is scoped to the target execution/session.

Covers CA-01 (own open block does not self-block), CA-02 (a foreign stale open
block still blocks with the documented remediation and is never healed) and
CA-03 (resume and bootstrap feed ``exclude_session_refs`` through the shared
helper).
"""

from __future__ import annotations

from pathlib import Path

from arqux import timelog_store
from arqux.execution import mint_execution_key
from arqux.handlers.session import bootstrap, context_set, resume
from arqux.handlers.session_context import _hygiene_exclusions
from arqux.permissions import PermissionContext
from arqux.session_identity import list_sessions, open_session

STALE_START = "2020-01-01T00:00:00Z"


def _ctx(key: str, agent: str = "test-governor") -> PermissionContext:
    return PermissionContext(agent_id=agent, role="governor", execution_key=key)


def _session(env, key: str | None = None, *, scope: str = "CYCLE-A") -> dict:
    return open_session(
        env.proj_root, agent="test-governor", project="test-proj",
        execution=key or mint_execution_key(), scope=scope,
    )


def _stale_open_block(root: Path, session: dict) -> str:
    """Open the session boundary block with an old start (stale + anomalous)."""
    sid = session["session_id"]
    op = f"session:{sid}"
    timelog_store.open_block(root, sid, operation_ref=op, start=STALE_START)
    return timelog_store._entry_name(op)


def _fresh_open_block(root: Path, session: dict) -> str:
    import time

    sid = session["session_id"]
    op = f"session:{sid}"
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    timelog_store.open_block(root, sid, operation_ref=op, start=now)
    return timelog_store._entry_name(op)


class TestContextSetHygieneScope:
    def test_own_stale_block_does_not_self_block_with_two_executions_open(
        self, arqux_env
    ) -> None:
        """CA-01: execution A's own stale block is excluded; B is fresh."""
        key_a, key_b = mint_execution_key(), mint_execution_key()
        a = _session(arqux_env, key_a)
        b = _session(arqux_env, key_b, scope="CYCLE-B")
        _stale_open_block(arqux_env.proj_root, a)
        _fresh_open_block(arqux_env.proj_root, b)

        out = context_set(
            project="test-proj", scope="CYCLE-A", path=str(arqux_env.ws_root),
            ctx=_ctx(key_a),
        )
        assert out.profile == "OUT-WORK", out
        assert out.fields["session_ref"] == a["session_id"]

    def test_foreign_stale_block_still_blocks_and_is_not_healed(
        self, arqux_env
    ) -> None:
        """CA-02: another execution's stale block blocks with remediation."""
        key_a, key_b = mint_execution_key(), mint_execution_key()
        b = _session(arqux_env, key_b, scope="CYCLE-B")
        block_id = _stale_open_block(arqux_env.proj_root, b)

        out = context_set(
            project="test-proj", scope="CYCLE-A", path=str(arqux_env.ws_root),
            ctx=_ctx(key_a),
        )
        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "TIMELOG_HYGIENE_BLOCKED"
        assert "timelog.review" in out.message
        findings = out.fields["findings"]
        assert any(f["session_ref"] == b["session_id"] and f["block_id"] == block_id
                   for f in findings)
        # No auto-heal: the foreign block is still open and no session was opened.
        document = timelog_store.load(
            arqux_env.proj_root, b["session_id"], opened_at=b["date"]
        )
        assert document["blocks"][block_id]["state"] == "open"
        assert [s["session_id"] for s in list_sessions(arqux_env.proj_root)] == [
            b["session_id"]
        ]

    def test_own_excluded_but_foreign_stale_still_blocks(self, arqux_env) -> None:
        key_a, key_b = mint_execution_key(), mint_execution_key()
        a = _session(arqux_env, key_a)
        b = _session(arqux_env, key_b, scope="CYCLE-B")
        _stale_open_block(arqux_env.proj_root, a)  # own: excluded
        _stale_open_block(arqux_env.proj_root, b)  # foreign: blocks

        out = context_set(
            project="test-proj", scope="CYCLE-A", path=str(arqux_env.ws_root),
            ctx=_ctx(key_a),
        )
        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "TIMELOG_HYGIENE_BLOCKED"
        findings = out.fields["findings"]
        assert {f["session_ref"] for f in findings} == {b["session_id"]}

    def test_resumed_target_session_is_excluded(self, arqux_env) -> None:
        key_a, key_b = mint_execution_key(), mint_execution_key()
        _session(arqux_env, key_a)
        b = _session(arqux_env, key_b, scope="CYCLE-B")
        _stale_open_block(arqux_env.proj_root, b)

        out = context_set(
            project="test-proj", scope="CYCLE-B", intent="resumed",
            session_ref=b["session_id"], path=str(arqux_env.ws_root),
            ctx=_ctx(key_a),
        )
        assert out.profile == "OUT-WORK", out
        assert out.fields["session_ref"] == b["session_id"]


class TestResumeHygieneScope:
    def test_resume_is_not_blocked_by_its_own_stale_block(self, arqux_env) -> None:
        key = mint_execution_key()
        own = _session(arqux_env, key)
        _stale_open_block(arqux_env.proj_root, own)

        out = resume(path=str(arqux_env.proj_root), ctx=_ctx(key))
        assert out.profile == "OUT-WORK", out
        assert out.fields["session_ref"] == own["session_id"]

    def test_resume_still_blocks_on_a_foreign_stale_block(self, arqux_env) -> None:
        key_a, key_b = mint_execution_key(), mint_execution_key()
        own = _session(arqux_env, key_a)
        foreign = _session(arqux_env, key_b, scope="CYCLE-B")
        _stale_open_block(arqux_env.proj_root, own)
        _stale_open_block(arqux_env.proj_root, foreign)

        out = resume(path=str(arqux_env.proj_root), ctx=_ctx(key_a))
        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "TIMELOG_HYGIENE_BLOCKED"
        assert any(f["session_ref"] == foreign["session_id"]
                   for f in out.fields["findings"])

    def test_resume_with_explicit_target_excludes_that_session(self, arqux_env) -> None:
        key_a, key_b = mint_execution_key(), mint_execution_key()
        _session(arqux_env, key_a)
        target = _session(arqux_env, key_b, scope="CYCLE-B")
        _stale_open_block(arqux_env.proj_root, target)

        out = resume(session_ref=target["session_id"],
                     path=str(arqux_env.proj_root), ctx=_ctx(key_a))
        assert out.profile == "OUT-WORK", out
        assert out.fields["session_ref"] == target["session_id"]


class TestBootstrapHygieneScope:
    def test_bootstrap_is_not_blocked_by_own_stale_block(self, arqux_env) -> None:
        key = mint_execution_key()
        own = _session(arqux_env, key)
        _stale_open_block(arqux_env.proj_root, own)

        out = bootstrap(path=str(arqux_env.proj_root), ctx=_ctx(key))
        assert out.profile == "OUT-WORK", out
        assert out.fields.get("code") != "TIMELOG_HYGIENE_BLOCKED"

    def test_bootstrap_still_blocks_on_a_foreign_stale_block(self, arqux_env) -> None:
        key_a, key_b = mint_execution_key(), mint_execution_key()
        own = _session(arqux_env, key_a)
        foreign = _session(arqux_env, key_b, scope="CYCLE-B")
        _stale_open_block(arqux_env.proj_root, own)
        _stale_open_block(arqux_env.proj_root, foreign)

        out = bootstrap(path=str(arqux_env.proj_root), ctx=_ctx(key_a))
        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "TIMELOG_HYGIENE_BLOCKED"
        assert any(f["session_ref"] == foreign["session_id"]
                   for f in out.fields["findings"])


class TestExclusionHelper:
    def test_only_own_open_sessions_and_target_are_excluded(self, arqux_env) -> None:
        key_a, key_b = mint_execution_key(), mint_execution_key()
        a = _session(arqux_env, key_a)
        b = _session(arqux_env, key_b, scope="CYCLE-B")

        excluded = _hygiene_exclusions(arqux_env.proj_root, key_a, "SES999")
        assert excluded == {a["session_id"], "SES999"}
        assert b["session_id"] not in excluded
        assert _hygiene_exclusions(arqux_env.proj_root, None) == set()
        assert _hygiene_exclusions(arqux_env.proj_root, key_b) == {b["session_id"]}

    def test_closed_session_of_the_execution_is_not_in_the_exclusion(self, arqux_env) -> None:
        from arqux.session_identity import close_session

        key = mint_execution_key()
        session = _session(arqux_env, key)
        close_session(arqux_env.proj_root, session["session_id"],
                      agent="test-governor", summary="closed")
        assert _hygiene_exclusions(arqux_env.proj_root, key) == set()
