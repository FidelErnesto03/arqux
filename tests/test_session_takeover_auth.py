"""BLP-008 — session takeover anchored to the authenticated actor.

The takeover gate authorizes from ``ctx.agent_id`` (transport identity) and
``role_for_identity``, not from the execution context pointer that a reused
execution key could carry. It also requires the pointer's ``active_agent`` to
agree with the actor (absent, equal, or a registered governor identity.switch
handoff). Covered both through the MCP wrapper (apply_active_identity_role)
and directly for the error fields.
"""

from __future__ import annotations

import asyncio

import pytest

from arqux.constants import ROLE_AUDITOR, ROLE_EXECUTOR, ROLE_GOVERNOR
from arqux.execution import mint_execution_key
from arqux.handlers.session import context_get, context_set
from arqux.permissions import (
    PermissionContext,
    PermissionDenied,
    apply_active_identity_role,
)
from arqux.pulse import read_pulse_from_brain
from arqux.session_identity import get_session, open_session


def _ctx(
    agent: str,
    *,
    key: str,
    role: str = ROLE_GOVERNOR,
    active: str | None = None,
) -> PermissionContext:
    return PermissionContext(
        agent_id=agent, role=role, execution_key=key, active_agent=active,
    )


def _wrapper_call(**kwargs):
    from arqux.server import _wrap_handler

    wrapped = _wrap_handler("session.context.set", context_set)
    return asyncio.run(wrapped(**kwargs))


def _env_identity(monkeypatch, *, agent: str, role: str, key: str) -> None:
    monkeypatch.setenv("ARQUX_AGENT_ID", agent)
    monkeypatch.setenv("ARQUX_AGENT_ROLE", role)
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", key)


def _takeover_pulses(project_root) -> list[dict[str, str]]:
    return [
        event
        for event in read_pulse_from_brain(project_root, limit=None)
        if event.get("kind") == "session_takeover"
    ]


class TestReusedExecutionKeyDenied:
    def test_mcp_wrapper_rejects_non_governor_reusing_governor_key(
        self, arqux_env, monkeypatch
    ):
        """CA-01: authenticated jarvis with alfred's pointer is denied."""
        key = mint_execution_key()
        opened = context_set(
            project="test-proj", scope="CYCLE-A",
            path=str(arqux_env.ws_root), ctx=_ctx("alfred", key=key),
        )
        assert opened.profile == "OUT-WORK", opened
        sid = opened.fields["session_ref"]
        before = get_session(arqux_env.proj_root, sid)

        _env_identity(monkeypatch, agent="jarvis", role=ROLE_EXECUTOR, key=key)
        result = _wrapper_call(
            project="test-proj", scope="CYCLE-A", intent="resumed",
            session_ref=sid, takeover=True, path=str(arqux_env.ws_root),
        )

        assert "OUT-ERROR" in result, result
        assert "PERMISSION_DENIED" in result, result
        after = get_session(arqux_env.proj_root, sid)
        assert after["agent"] == before["agent"] == "alfred"
        assert after["execution"] == before["execution"] == key
        assert after["state"] == "open"
        assert not _takeover_pulses(arqux_env.proj_root)
        assert context_get(path=str(arqux_env.ws_root)).fields["agent"] == "alfred"

    def test_mcp_wrapper_rejects_incoherent_governor_pointer_without_handoff(
        self, arqux_env, monkeypatch
    ):
        """CA-01: actor and active_agent diverge with no governor handoff."""
        key = mint_execution_key()
        opened = context_set(
            project="test-proj", scope="CYCLE-A",
            path=str(arqux_env.ws_root), ctx=_ctx("governor", key=key),
        )
        assert opened.profile == "OUT-WORK", opened
        sid = opened.fields["session_ref"]

        _env_identity(monkeypatch, agent="alfred", role=ROLE_GOVERNOR, key=key)
        result = _wrapper_call(
            project="test-proj", scope="CYCLE-A", intent="resumed",
            session_ref=sid, takeover=True, path=str(arqux_env.ws_root),
        )

        assert "OUT-ERROR" in result, result
        assert "PERMISSION_DENIED" in result, result
        assert get_session(arqux_env.proj_root, sid)["agent"] == "governor"
        assert not _takeover_pulses(arqux_env.proj_root)

    def test_direct_gate_reports_actionable_fields_for_non_governor(self, arqux_env):
        key = mint_execution_key()
        session = open_session(
            arqux_env.proj_root, agent="alfred", project="test-proj",
            execution=mint_execution_key(),
        )
        ctx = _ctx("jarvis", key=key, active="alfred")

        out = context_set(
            project="test-proj", scope="CYCLE-A", intent="resumed",
            session_ref=session["session_id"], takeover=True,
            path=str(arqux_env.ws_root), ctx=ctx,
        )

        assert out.profile == "OUT-ERROR"
        assert out.fields["code"] == "PERMISSION_DENIED"
        assert out.fields["missing_step"] == "governor_authorization"
        assert "session.context_set" in out.fields["next_command"]
        assert out.fields["actor"] == "jarvis"
        stored = get_session(arqux_env.proj_root, session["session_id"])
        assert stored["agent"] == "alfred"
        assert stored.get("previous_agent") is None

    def test_direct_gate_rejects_identity_mismatch_without_handoff(self, arqux_env):
        key = mint_execution_key()
        session = open_session(
            arqux_env.proj_root, agent="jarvis", project="test-proj",
            execution=mint_execution_key(),
        )
        ctx = _ctx("alfred", key=key, active="governor")

        out = context_set(
            project="test-proj", scope="CYCLE-A", intent="resumed",
            session_ref=session["session_id"], takeover=True,
            path=str(arqux_env.ws_root), ctx=ctx,
        )

        assert out.profile == "OUT-ERROR"
        assert out.fields["code"] == "PERMISSION_DENIED"
        assert out.fields["missing_step"] == "identity_coherence"
        assert "identity.switch" in out.fields["next_command"]
        assert get_session(arqux_env.proj_root, session["session_id"])["agent"] == "jarvis"


class TestLegitimateGovernorTakeover:
    def test_mcp_wrapper_allows_governor_in_own_identity(self, arqux_env, monkeypatch):
        """CA-02: authenticated governor with coherent identity takes over."""
        session = open_session(
            arqux_env.proj_root, agent="jarvis", project="test-proj",
            execution=mint_execution_key(),
        )
        key = mint_execution_key()
        _env_identity(monkeypatch, agent="alfred", role=ROLE_GOVERNOR, key=key)

        result = _wrapper_call(
            project="test-proj", scope="CYCLE-A", intent="resumed",
            session_ref=session["session_id"], takeover=True,
            path=str(arqux_env.ws_root),
        )

        assert "OUT-WORK" in result, result
        stored = get_session(arqux_env.proj_root, session["session_id"])
        assert stored["execution"] == key
        assert stored["agent"].casefold() == "alfred"
        takeovers = _takeover_pulses(arqux_env.proj_root)
        assert takeovers, "session_takeover pulse missing"
        event = takeovers[-1]
        assert event["agent"].casefold() == "alfred"
        assert event["ses_ref"] == session["session_id"]
        assert session["session_id"] in event["payload"]
        assert "jarvis" in event["payload"]

    def test_mcp_wrapper_allows_governor_after_identity_switch_handoff(
        self, arqux_env, monkeypatch
    ):
        """CA-02: governor-to-governor switch with registered handoff is allowed."""
        from arqux.handlers.identity.switch import switch

        key = mint_execution_key()
        setup_ctx = _ctx("alfred", key=key)
        opened = context_set(
            project="test-proj", scope="CYCLE-A",
            path=str(arqux_env.ws_root), ctx=setup_ctx,
        )
        assert opened.profile == "OUT-WORK", opened
        switched = switch(
            agent_id="governor", path=str(arqux_env.ws_root), ctx=setup_ctx,
        )
        assert switched.profile != "OUT-ERROR", switched.fields
        assert switched.fields["from_agent"].casefold() == "alfred"

        foreign = open_session(
            arqux_env.proj_root, agent="jarvis", project="test-proj",
            execution=mint_execution_key(),
        )
        _env_identity(monkeypatch, agent="alfred", role=ROLE_GOVERNOR, key=key)

        result = _wrapper_call(
            project="test-proj", scope="CYCLE-A", intent="resumed",
            session_ref=foreign["session_id"], takeover=True,
            path=str(arqux_env.ws_root),
        )

        assert "OUT-WORK" in result, result
        stored = get_session(arqux_env.proj_root, foreign["session_id"])
        assert stored["execution"] == key
        takeovers = _takeover_pulses(arqux_env.proj_root)
        assert takeovers
        event = takeovers[-1]
        assert event["agent"].casefold() == "alfred"
        assert event["ses_ref"] == foreign["session_id"]
        assert "jarvis" in event["payload"]

    def test_apply_active_identity_role_propagates_pointer_but_gate_uses_actor(
        self, arqux_env, monkeypatch
    ):
        """The wrapper's effective-role helper must not bypass the actor gate."""
        key = mint_execution_key()
        monkeypatch.setenv("ARQUX_EXECUTION_KEY", key)
        session = open_session(
            arqux_env.proj_root, agent="alfred", project="test-proj",
            execution=mint_execution_key(),
        )
        setup = context_set(
            project="test-proj", scope="CYCLE-A",
            path=str(arqux_env.ws_root), ctx=_ctx("alfred", key=key),
        )
        assert setup.profile == "OUT-WORK", setup

        ctx = PermissionContext(
            agent_id="Jarvis", role=ROLE_EXECUTOR, execution_key=key,
        )
        apply_active_identity_role(
            ctx, handler="session.context.set", path=str(arqux_env.ws_root),
        )
        assert ctx.active_agent == "alfred"
        assert ctx.role == ROLE_GOVERNOR

        out = context_set(
            project="test-proj", scope="CYCLE-A", intent="resumed",
            session_ref=session["session_id"], takeover=True,
            path=str(arqux_env.ws_root), ctx=ctx,
        )
        assert out.profile == "OUT-ERROR"
        assert out.fields["code"] == "PERMISSION_DENIED"
        assert get_session(arqux_env.proj_root, session["session_id"])["agent"] == "alfred"


class TestNonTakeoverPathsUnaffected:
    def test_non_governor_still_resumes_own_session_without_takeover(self, arqux_env):
        """CA-03: same-identity re-attach does not go through the takeover gate."""
        key_a = mint_execution_key()
        session = open_session(
            arqux_env.proj_root, agent="jarvis", project="test-proj",
            execution=key_a,
        )
        key_b = mint_execution_key()
        out = context_set(
            project="test-proj", scope="CYCLE-A", intent="resumed",
            session_ref=session["session_id"], path=str(arqux_env.ws_root),
            ctx=_ctx("jarvis", key=key_b, role=ROLE_EXECUTOR),
        )
        assert out.profile == "OUT-WORK", out
        assert out.fields["session_ref"] == session["session_id"]
        assert get_session(arqux_env.proj_root, session["session_id"])["execution"] == key_b

    def test_foreign_session_without_takeover_keeps_owned_by_other(self, arqux_env):
        """CA-03: SESSION_OWNED_BY_OTHER contract is preserved."""
        session = open_session(
            arqux_env.proj_root, agent="jarvis", project="test-proj",
            execution=mint_execution_key(),
        )
        out = context_set(
            project="test-proj", scope="CYCLE-A", intent="resumed",
            session_ref=session["session_id"], path=str(arqux_env.ws_root),
            ctx=_ctx("alfred", key=mint_execution_key()),
        )
        assert out.profile == "OUT-ERROR"
        assert out.fields["code"] == "SESSION_OWNED_BY_OTHER"
        assert out.fields["missing_step"] == "takeover"


class TestDomainTakeoverGate:
    """BLP-020 / R3: open_session(takeover=True) enforces its own gate."""

    @staticmethod
    def _open_foreign(arqux_env):
        return open_session(
            arqux_env.proj_root, agent="jarvis", project="test-proj",
            execution=mint_execution_key(),
        )

    def _assert_denied_without_mutation(
        self, arqux_env, session: dict, ctx, expected_reason: str,
    ) -> None:
        before = get_session(arqux_env.proj_root, session["session_id"])
        with pytest.raises(PermissionDenied) as exc:
            open_session(
                arqux_env.proj_root, agent="alfred", project="test-proj",
                execution=mint_execution_key(), intent="resumed",
                session_ref=session["session_id"], takeover=True, ctx=ctx,
            )
        assert exc.value.handler == "session.takeover"
        assert expected_reason in exc.value.reason
        after = get_session(arqux_env.proj_root, session["session_id"])
        assert after == before
        assert after["agent"] == "jarvis"
        assert after["state"] == "open"

    def test_takeover_without_ctx_is_denied_without_mutation(self, arqux_env):
        session = self._open_foreign(arqux_env)
        self._assert_denied_without_mutation(arqux_env, session, None, "no ctx")

    def test_takeover_with_executor_ctx_is_denied_without_mutation(self, arqux_env):
        session = self._open_foreign(arqux_env)
        ctx = _ctx("jarvis", key=mint_execution_key(), role=ROLE_EXECUTOR)
        self._assert_denied_without_mutation(arqux_env, session, ctx, "governor")

    def test_takeover_with_auditor_ctx_is_denied_without_mutation(self, arqux_env):
        session = self._open_foreign(arqux_env)
        ctx = _ctx("heimdall", key=mint_execution_key(), role=ROLE_AUDITOR)
        self._assert_denied_without_mutation(arqux_env, session, ctx, "governor")

    def test_takeover_with_governor_ctx_succeeds(self, arqux_env):
        session = self._open_foreign(arqux_env)
        key = mint_execution_key()
        ctx = _ctx("alfred", key=key)
        taken = open_session(
            arqux_env.proj_root, agent="alfred", project="test-proj",
            execution=key, intent="resumed", session_ref=session["session_id"],
            takeover=True, ctx=ctx,
        )
        assert taken["session_id"] == session["session_id"]
        assert taken["agent"] == "alfred"
        stored = get_session(arqux_env.proj_root, session["session_id"])
        assert stored["agent"] == "alfred"
        assert stored["execution"] == key
        assert stored["state"] == "open"
