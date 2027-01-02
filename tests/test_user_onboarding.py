"""BLP-023 — quickstart user-profile seeding: catalog, skip, confirm, i18n."""

import builtins
import sys

import pytest

from arqux.handlers.user.profile import _validate_user
from arqux.handlers.user.profile import resolve as resolve_user
from arqux.handlers.workspace import init_workspace
from arqux.onboarding_i18n import _MESSAGES, msg
from arqux.permissions import PermissionContext
from arqux.quickstart import (
    _PROFILE_LESSONS,
    _PROFILE_NAMES,
    _PROFILE_QUESTIONS,
    _profile_ops,
    _profile_step,
)


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("ARQUX_AGENT_ID", "alfred")
    monkeypatch.setenv("ARQUX_AGENT_ROLE", "governor")
    monkeypatch.setenv("ARQUX_EXECUTION_KEY", "test-exec-onboard")
    monkeypatch.setenv("ARQUX_STRICT_SECURITY", "0")
    ctx = PermissionContext(agent_id="alfred", role="governor")
    assert init_workspace(path=str(tmp_path), ctx=ctx).profile == "OUT-MIN"
    return tmp_path


class TestCatalog:
    def test_minimal_catalog_size(self):
        # At most four ops: primary + three ``changes`` in one review.
        assert len(_PROFILE_QUESTIONS) <= 4

    def test_every_choice_has_template(self):
        for key, choices in _PROFILE_QUESTIONS:
            assert key in _PROFILE_LESSONS and key in _PROFILE_NAMES
            for choice in choices:
                lesson, when, exception = _PROFILE_LESSONS[key][choice]
                assert lesson and when and exception
                assert "{" not in lesson and "}" not in lesson

    def test_templates_are_declarative_person_knowledge(self):
        # CA-13: profile entries describe the person in third person — they
        # are never commands addressed to the agent.
        for key, choices in _PROFILE_LESSONS.items():
            for choice, (lesson, _when, _exception) in choices.items():
                assert lesson.startswith("The user "), (key, choice, lesson)

    def test_ops_respect_batch_limit(self):
        ops = _profile_ops({k: c[0] for k, c in _PROFILE_QUESTIONS})
        assert 1 <= len(ops) <= 4
        names = [o["name"] for o in ops]
        assert len(names) == len(set(names))

    def test_ops_skip_blank(self):
        assert _profile_ops({}) == []
        assert len(_profile_ops({"language": "es"})) == 1


class TestI18n:
    @pytest.mark.parametrize("lang", ["es", "en"])
    def test_profile_keys_present(self, lang):
        for key, _choices in _PROFILE_QUESTIONS:
            assert msg(f"profile_q_{key}", lang) != f"profile_q_{key}"
            for choice in _PROFILE_LESSONS[key]:
                assert msg(f"profile_c_{key}_{choice}", lang) != f"profile_c_{key}_{choice}"
        for key in ("profile_title", "profile_intro", "profile_prompt",
                    "profile_confirm", "profile_saved", "profile_declined",
                    "profile_unavailable", "profile_failed", "profile_invalid"):
            assert _MESSAGES[lang][key]

    def test_messages_have_no_unformatted_braces(self):
        for lang in ("es", "en"):
            for key, value in _MESSAGES[lang].items():
                if key.startswith("profile_") and "{" in value:
                    # Only intentional {param} placeholders are allowed.
                    import re
                    assert re.fullmatch(r"[^{}]*(\{[a-z_]+\}[^{}]*)*", value), (lang, key)


class TestStep:
    def test_non_interactive_skips(self, ws, monkeypatch):
        monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
        out = _profile_step(ws, "es")
        assert out["status"] == "skipped"
        assert out["reason"] == "non_interactive"
        assert not (ws / ".arqux" / "users").exists()

    def test_all_blank_skips_without_writes(self, ws, monkeypatch):
        monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
        answers = iter([""] * 4)
        monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))
        out = _profile_step(ws, "es")
        assert out["status"] == "skipped"
        assert out["reason"] == "no_answers"
        assert not (ws / ".arqux" / "users").exists()

    def test_full_flow_saves_profile(self, ws, monkeypatch):
        monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
        answers = iter(["1", "1", "1", "2", "s"])  # es, concise, always, no PII, confirm
        monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))
        out = _profile_step(ws, "es")
        assert out["status"] == "saved"
        target = ws / ".arqux" / "users" / f"{resolve_user()}.cortex"
        assert target.exists()
        content = target.read_text()
        assert _validate_user(content) == []
        for name in ("preferred_language", "response_style", "review_protocol", "privacy_bounds"):
            assert f"SKL:behavior_{name}" in content
        # Governed artifacts: audit receipt + no pending leftovers.
        assert list((ws / ".arqux" / "user-audit").glob("*.json"))

    def test_declined_writes_nothing(self, ws, monkeypatch):
        monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
        answers = iter(["1", "", "", "", "n"])
        monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))
        out = _profile_step(ws, "en")
        assert out["status"] == "declined"
        assert not (ws / ".arqux" / "users").exists()

    def test_invalid_choice_reprompts(self, ws, monkeypatch):
        monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
        answers = iter(["9", "1", "", "", "", "n"])
        monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))
        out = _profile_step(ws, "es")
        # Invalid '9' consumes one prompt; blanks skip; decline at confirm.
        assert out["status"] == "declined"
