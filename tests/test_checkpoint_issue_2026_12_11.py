"""Regression for the 2026-12-11 Mesa_de_entrada_AI issue.

``cortex.checkpoint`` must (1) reject an unquoted comma that would silently
truncate a value instead of writing it with ok+verified, (2) attribute the
checkpoint to the active session-context identity (not the transport actor)
and (3) surface TIMELOG_UNBOUND when no session is bound to the execution.
"""

from __future__ import annotations

from arqux.execution import mint_execution_key
from arqux.handlers.cortex.checkpoint import checkpoint_handler
from arqux.permissions import PermissionContext
from arqux.session_identity import open_session
from arqux.state import crud_read


def _wrk_value(env):
    brain = env.proj_root / ".arqux" / "brain.cortex"
    entries = crud_read(brain, "$7/WRK:current")["entries"]
    return entries[0]["value"] if entries else None


class TestUnquotedComma:
    def test_unquoted_comma_is_rejected_not_silently_truncated(self, arqux_env):
        before = _wrk_value(arqux_env)
        content = (
            "fcs:foco activo,"
            "obj:atender issue,"
            "tasks:commit local abf816d (6 archivos solo comentarios, "
            "grep CA=0 y regla=0, suite 361/361); LNG pendiente,"
            "state:ok"
        )
        out = checkpoint_handler(content=content, path=str(arqux_env.proj_root))
        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "INVALID_ARGS"
        assert "quote" in out.message.lower()
        assert _wrk_value(arqux_env) == before

    def test_quoted_comma_is_preserved(self, arqux_env):
        out = checkpoint_handler(
            content='fcs:"foco",obj:"atender",tasks:"a,b;c",state:"ok"',
            path=str(arqux_env.proj_root),
        )
        assert out.profile == "OUT-WORK", out
        assert _wrk_value(arqux_env)["tasks"] == "a,b;c"


class TestContextualIdentity:
    def test_checkpoint_agent_is_the_active_identity(self, arqux_env):
        key = mint_execution_key()
        open_session(arqux_env.proj_root, agent="jarvis", project="test-proj",
                     execution=key, scope="CYCLE-TEST")
        ctx = PermissionContext(agent_id="alfred", role="governor",
                                execution_key=key, active_agent="jarvis")
        out = checkpoint_handler(content='fcs:"x",obj:"y"',
                                 path=str(arqux_env.proj_root), ctx=ctx)
        assert out.profile == "OUT-WORK", out
        assert out.fields["agent"] == "jarvis"
        assert _wrk_value(arqux_env)["agent"] == "jarvis"


class TestUnboundWarning:
    def test_checkpoint_warns_when_unbound(self, arqux_env):
        ctx = PermissionContext(agent_id="test-governor", role="governor")
        out = checkpoint_handler(content='fcs:"x",obj:"y"',
                                 path=str(arqux_env.proj_root), ctx=ctx)
        assert out.profile == "OUT-WORK", out
        warnings = out.fields.get("warnings") or []
        assert any("TIMELOG_UNBOUND" in w and "cortex.checkpoint" in w for w in warnings)

    def test_checkpoint_no_warning_when_bound(self, arqux_env):
        key = mint_execution_key()
        open_session(arqux_env.proj_root, agent="test-governor", project="test-proj",
                     execution=key, scope="CYCLE-TEST")
        ctx = PermissionContext(agent_id="test-governor", role="governor",
                                execution_key=key)
        out = checkpoint_handler(content='fcs:"x",obj:"y"',
                                 path=str(arqux_env.proj_root), ctx=ctx)
        assert out.profile == "OUT-WORK", out
        warnings = out.fields.get("warnings") or []
        assert not any("TIMELOG_UNBOUND" in w for w in warnings), warnings


class TestUnknownKeyGuard:
    def test_unquoted_comma_with_colon_tail_is_rejected(self, arqux_env):
        before = _wrk_value(arqux_env)
        out = checkpoint_handler(
            content='fcs:"x",obj:"y",tasks:uno, nota: algo',
            path=str(arqux_env.proj_root),
        )
        assert out.profile == "OUT-ERROR", out
        assert out.fields["code"] == "INVALID_ARGS"
        assert _wrk_value(arqux_env) == before

    def test_known_extra_keys_stay_accepted(self, arqux_env):
        out = checkpoint_handler(
            content='fcs:"x",obj:"y",blp:"BLP-014",cycle:"CYCLE-04",agent:"test"',
            path=str(arqux_env.proj_root),
        )
        assert out.profile == "OUT-WORK", out


def test_checkpoint_content_accepts_ses_key(arqux_env) -> None:
    """A raw WRK line with ses: is accepted; authorship stays the bound session."""
    key = mint_execution_key()
    session = open_session(
        arqux_env.proj_root,
        agent="jarvis",
        project="test-proj",
        execution=key,
        scope="CYCLE-TEST",
    )
    ctx = PermissionContext(
        agent_id="alfred",
        role="governor",
        execution_key=key,
        active_agent="jarvis",
    )
    out = checkpoint_handler(
        content='fcs:"foco",obj:"atender",tasks:"x",state:"ok",ses:"SES005"',
        path=str(arqux_env.proj_root),
        ctx=ctx,
    )
    assert out.profile == "OUT-WORK", out
    stored = _wrk_value(arqux_env)
    assert stored["ses"] == session["session_id"]
    assert stored["ses"] != "SES005"
