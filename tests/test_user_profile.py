"""BLP-023 — user profile artifact: resolve, validation, plan transitions."""

import pytest

from arqux.handlers.user.profile import (
    _base_content,
    _commit_user,
    _plan_user,
    _validate_user,
    resolve,
)
from arqux.handlers.workspace import init_workspace
from arqux.permissions import PermissionContext


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "governor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "test-exec-user")
    monkeypatch.setenv("ARQUX_STRICT_SECURITY", "0")
    ctx = PermissionContext(agent_id="alfred", role="governor")
    assert init_workspace(path=str(tmp_path), ctx=ctx).profile == "OUT-MIN"
    return tmp_path


def _args(ws, **over):
    base = {
        "path": str(ws),
        "agent_id": "alfred",
        "user": "vatrox",
        "name": "tone",
        "lesson": "The Architect prefers terse Spanish answers.",
        "cause": "Observed preference",
        "when": "Any reply",
        "exception": "When detail is requested",
        "action": "add",
    }
    base.update(over)
    return base


def _ctx():
    return PermissionContext.from_env()


class TestResolve:
    def test_explicit_param_wins(self, monkeypatch):
        monkeypatch.setenv("ARQUX_USER", "ignored")
        assert resolve("Explicit.User") == "explicit.user"

    def test_os_fallback(self, monkeypatch):
        monkeypatch.setattr("getpass.getuser", lambda: "Builder")
        assert resolve(None) == "builder"

    def test_normalization(self):
        assert resolve("First.Last") == "first.last"
        assert resolve("JOHN DOE") == "john-doe"

    def test_invalid_rejected(self):
        from arqux.handlers.identity.behavior import Invalid

        with pytest.raises(Invalid) as ei:
            resolve("!!!")
        assert ei.value.code == "INVALID_USER"


class TestArtifact:
    def test_base_is_sealed_and_valid(self):
        content = _base_content("vatrox")
        assert content.startswith("# $INTEGRITY:")
        assert _validate_user(content) == []
        assert 'usage:"user-profile"' in content
        assert 'USR:vatrox{' in content

    def test_validate_rejects_wrong_usage(self):
        from arqux.security import seal_cortex_text

        bad = _base_content("vatrox").replace('usage:"user-profile"', 'usage:"identity"')
        bad = seal_cortex_text(bad)
        assert _validate_user(bad) != []

    def test_validate_rejects_extra_sections(self):
        from arqux.security import seal_cortex_text

        bad = seal_cortex_text(_base_content("vatrox") + "\n$7: EXTRA\nFOO:x{}\n")
        assert any("sections" in e for e in _validate_user(bad))


class TestPlanTransitions:
    def test_add_lazy_creates(self, ws):
        plan = _plan_user(_ctx(), _args(ws), "a" * 20)
        assert plan.subject == "vatrox"
        assert plan.agent == "alfred"
        assert plan.before == _base_content("vatrox")
        assert "SKL:behavior_tone{" in plan.after
        assert _validate_user(plan.after) == []

    def test_agent_id_mismatch_rejected(self, ws):
        from arqux.handlers.identity.behavior import Invalid

        with pytest.raises(Invalid) as ei:
            _plan_user(_ctx(), _args(ws, agent_id="jarvis"), "a" * 20)
        assert ei.value.code == "IDENTITY_MISMATCH"

    def test_replace_requires_current_revision(self, ws):
        from arqux.handlers.identity.behavior import Invalid

        args = _args(ws)
        plan = _plan_user(_ctx(), args, "a" * 20)
        _commit_user(plan, args)
        with pytest.raises(Invalid):
            _plan_user(
                _ctx(),
                _args(ws, action="replace", revision="deadbeef" * 5, lesson="New text"),
                "b" * 20,
            )

    def test_defer_produces_note(self, ws):
        plan = _plan_user(
            _ctx(),
            _args(ws, action="defer", retain_days=7, lesson="Tentative read of the user"),
            "c" * 20,
        )
        assert plan.note
        assert plan.before == plan.after

    def test_no_kind_or_prevention(self, ws):
        from arqux.handlers.identity.behavior import Invalid

        with pytest.raises(Invalid) as ei:
            _plan_user(_ctx(), _args(ws, prevention="nope"), "d" * 20)
        assert ei.value.code == "INVALID_ARGS"
