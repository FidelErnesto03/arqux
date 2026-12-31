"""Regression for the 2026-12-11 Mesa_de_entrada_AI concurrency issues.

Concurrent sessions (issue F): several open sessions per project keyed by
execution/harness, each with its own timelog; session.status lists them;
closing one does not close the others; cycle close warns about open sessions.
Identity ownership (issue E): reattaching an open session owned by another
identity requires explicit takeover; mutating handlers stamp the active
session-context identity, not the transport actor.
"""

from __future__ import annotations

import pytest

from arqux.execution import mint_execution_key
from arqux.handlers.session import context_set, status
from arqux.permissions import PermissionContext
from arqux.session_identity import (
    SessionOwnedByOther,
    close_session,
    get_session,
    open_session,
    open_sessions,
)


def _ctx(key: str, agent: str = "test-governor", active: str | None = None):
    return PermissionContext(agent_id=agent, role="governor",
                             execution_key=key, active_agent=active)


class TestConcurrentSessions:
    def test_two_executions_hold_their_own_open_session(self, arqux_env) -> None:
        key_a = mint_execution_key()
        key_b = mint_execution_key()
        a = open_session(arqux_env.proj_root, agent="alfred",
                         project="test-proj", execution=key_a, scope="CYCLE-A")
        b = open_session(arqux_env.proj_root, agent="jarvis",
                         project="test-proj", execution=key_b, scope="CYCLE-B")

        assert a["session_id"] != b["session_id"]
        assert a["timelog"] != b["timelog"]
        assert {s["session_id"] for s in open_sessions(arqux_env.proj_root)} == {
            a["session_id"], b["session_id"]}

    def test_context_set_opens_own_session_without_obeying_another_execution(self, arqux_env) -> None:
        key_a = mint_execution_key()
        a = open_session(arqux_env.proj_root, agent="alfred",
                         project="test-proj", execution=key_a, scope="CYCLE-A")

        key_b = mint_execution_key()
        out = context_set(project="test-proj", scope="CYCLE-B",
                          path=str(arqux_env.ws_root),
                          ctx=_ctx(key_b, agent="jarvis"))
        assert out.profile == "OUT-WORK", out
        assert out.fields["session_ref"] != a["session_id"]
        assert out.fields["agent"] == "jarvis"
        # The other execution's session is untouched.
        assert get_session(arqux_env.proj_root, a["session_id"])["state"] == "open"

    def test_status_lists_all_open_sessions(self, arqux_env) -> None:
        key_a = mint_execution_key()
        key_b = mint_execution_key()
        a = open_session(arqux_env.proj_root, agent="alfred",
                         project="test-proj", execution=key_a, scope="CYCLE-A")
        b = open_session(arqux_env.proj_root, agent="jarvis",
                         project="test-proj", execution=key_b, scope="CYCLE-B")

        out = status(session_ref=a["session_id"], path=str(arqux_env.proj_root))
        assert out.profile == "OUT-WORK", out
        listed = {row["session_ref"] for row in (out.fields.get("open_sessions") or [])}
        assert listed == {a["session_id"], b["session_id"]}

    def test_closing_one_leaves_the_other_open(self, arqux_env) -> None:
        a = open_session(arqux_env.proj_root, agent="alfred",
                         project="test-proj", execution=mint_execution_key())
        b = open_session(arqux_env.proj_root, agent="jarvis",
                         project="test-proj", execution=mint_execution_key())
        close_session(arqux_env.proj_root, a["session_id"], agent="alfred",
                      summary="terminado")
        assert get_session(arqux_env.proj_root, a["session_id"])["state"] == "closed"
        assert get_session(arqux_env.proj_root, b["session_id"])["state"] == "open"

    def test_cycle_close_dry_run_warns_about_open_sessions(self, arqux_env) -> None:
        from arqux.handlers.cycle import close_cycle

        open_session(arqux_env.proj_root, agent="alfred",
                     project="test-proj", execution=mint_execution_key())
        out = close_cycle(arqux_env.cycle_id, path=str(arqux_env.proj_root),
                          ctx=arqux_env.gov_ctx, dry_run=True)
        assert any("open session" in w for w in (out.fields.get("warnings") or [])), out.fields


class TestCrossIdentityOwnership:
    def test_other_identity_cannot_reattach_open_session(self, arqux_env) -> None:
        owner_key = mint_execution_key()
        session = open_session(arqux_env.proj_root, agent="alfred",
                               project="test-proj", execution=owner_key)
        with pytest.raises(SessionOwnedByOther) as exc:
            open_session(arqux_env.proj_root, agent="jarvis",
                         project="test-proj", execution=mint_execution_key(),
                         intent="resumed", session_ref=session["session_id"])
        assert exc.value.code == "SESSION_OWNED_BY_OTHER"

    def test_same_identity_reattach_after_restart_stays_allowed(self, arqux_env) -> None:
        owner_key = mint_execution_key()
        session = open_session(arqux_env.proj_root, agent="alfred",
                               project="test-proj", execution=owner_key)
        resumed = open_session(arqux_env.proj_root, agent="alfred",
                               project="test-proj", execution=mint_execution_key(),
                               intent="resumed", session_ref=session["session_id"])
        assert resumed["session_id"] == session["session_id"]
        assert resumed["state"] == "open"

    def test_reopening_closed_session_of_other_identity_requires_takeover(self, arqux_env) -> None:
        session = open_session(arqux_env.proj_root, agent="alfred",
                               project="test-proj", execution=mint_execution_key())
        close_session(arqux_env.proj_root, session["session_id"], agent="alfred",
                      summary="terminado")
        with pytest.raises(SessionOwnedByOther) as exc:
            open_session(arqux_env.proj_root, agent="jarvis",
                         project="test-proj", execution=mint_execution_key(),
                         intent="resumed", session_ref=session["session_id"])
        assert exc.value.code == "SESSION_OWNED_BY_OTHER"
        reopened = open_session(arqux_env.proj_root, agent="jarvis",
                                project="test-proj", execution=mint_execution_key(),
                                intent="resumed", session_ref=session["session_id"],
                                takeover=True,
                                ctx=_ctx(mint_execution_key(), agent="alfred"))
        assert reopened["session_id"] == session["session_id"]
        assert reopened["agent"] == "jarvis"

    def test_same_execution_identity_handoff_stays_allowed(self, arqux_env) -> None:
        key = mint_execution_key()
        session = open_session(arqux_env.proj_root, agent="alfred",
                               project="test-proj", execution=key)
        # identity.switch within the same execution rebinds its own session.
        rebound = open_session(arqux_env.proj_root, agent="jarvis",
                               project="test-proj", execution=key,
                               intent="resumed", session_ref=session["session_id"])
        assert rebound["agent"] == "jarvis"
        assert rebound["session_id"] == session["session_id"]


class TestContextualIdentityStamp:
    def test_blueprint_task_stamps_session_identity_not_transport(self, arqux_env) -> None:
        from arqux.handlers.blueprint.lifecycle import claim_blueprint, ready_blueprint
        from arqux.handlers.blueprint.manage import task_blueprint

        bp_file = (
            arqux_env.proj_root / ".arqux" / "cycles" / arqux_env.cycle_id
            / "blueprints" / f"{arqux_env.bp_id}.md"
        )
        from arqux.handlers.blueprint.lifecycle import _pending_placeholders
        from tests._blueprint_gates import satisfy_quality_gates

        for marker in _pending_placeholders(bp_file, arqux_env.proj_root):
            text = bp_file.read_text(encoding="utf-8")
            bp_file.write_text(text.replace(marker, "filled"), encoding="utf-8")
        satisfy_quality_gates(arqux_env.proj_root, arqux_env.bp_id)
        assert ready_blueprint(arqux_env.bp_id, path=str(arqux_env.proj_root),
                               ctx=arqux_env.gov_ctx).profile == "OUT-WORK"
        assert claim_blueprint(arqux_env.bp_id, path=str(arqux_env.proj_root),
                               ctx=arqux_env.gov_ctx).profile == "OUT-WORK"

        key = mint_execution_key()
        open_session(arqux_env.proj_root, agent="jarvis", project="test-proj",
                     execution=key, scope="CYCLE-TEST")
        ctx = _ctx(key, agent="alfred", active="jarvis")
        out = task_blueprint(arqux_env.bp_id, "T-1.1", "in_progress",
                             path=str(arqux_env.proj_root), ctx=ctx)
        assert out.profile == "OUT-WORK", out
        body = bp_file.read_text(encoding="utf-8")
        assert "claim @jarvis" in body
        assert "claim @alfred" not in body


class TestTakeoverGovernance:
    def test_takeover_requires_governor_role(self, arqux_env) -> None:
        owner_key = mint_execution_key()
        session = open_session(arqux_env.proj_root, agent="alfred",
                               project="test-proj", execution=owner_key)
        executor_key = mint_execution_key()
        ctx = PermissionContext(agent_id="jarvis", role="executor",
                                execution_key=executor_key)
        out = context_set(project="test-proj", scope="CYCLE-A",
                          intent="resumed", session_ref=session["session_id"],
                          takeover=True, path=str(arqux_env.ws_root), ctx=ctx)
        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "PERMISSION_DENIED"
        # The other identity's session was not touched.
        assert get_session(arqux_env.proj_root, session["session_id"])["agent"] == "alfred"

    def test_governor_takeover_records_session_takeover_pulse(self, arqux_env) -> None:
        from arqux.pulse import read_pulse_from_brain

        owner_key = mint_execution_key()
        session = open_session(arqux_env.proj_root, agent="jarvis",
                               project="test-proj", execution=owner_key)
        gov_key = mint_execution_key()
        ctx = PermissionContext(agent_id="alfred", role="governor",
                                execution_key=gov_key)
        out = context_set(project="test-proj", scope="CYCLE-A",
                          intent="resumed", session_ref=session["session_id"],
                          takeover=True, path=str(arqux_env.ws_root), ctx=ctx)
        assert out.profile == "OUT-WORK", out
        events = read_pulse_from_brain(arqux_env.proj_root, limit=None)
        takeovers = [e for e in events if e.get("kind") == "session_takeover"]
        assert takeovers, events
        assert session["session_id"] in takeovers[-1]["payload"]
        assert "jarvis" in takeovers[-1]["payload"]


class TestSameIdentityOpenSessionNotice:
    def test_new_session_warns_about_other_open_sessions_of_same_identity(self, arqux_env) -> None:
        key_a = mint_execution_key()
        first = open_session(arqux_env.proj_root, agent="alfred",
                             project="test-proj", execution=key_a, scope="CYCLE-A")
        key_b = mint_execution_key()
        out = context_set(project="test-proj", scope="CYCLE-B",
                          path=str(arqux_env.ws_root),
                          ctx=_ctx(key_b, agent="alfred"))
        assert out.profile == "OUT-WORK", out
        warnings = out.fields.get("warnings") or []
        assert any("Otras sesiones abiertas de esta identidad" in w
                   and first["session_id"] in w for w in warnings), warnings
        assert out.fields["session_ref"] != first["session_id"]
