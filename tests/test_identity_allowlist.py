"""BLP-010: per-identity mutation allowlist layered on the AUDITOR role.

Each identity's granted set encodes its behavioral contract (.cortex canon):
heimdall records security findings (evidence+issues+session), seshat and
hypatia write brains and evidence, the pure `auditor` identity stays sealed.
identity.switch is universal by Architect decision (2026-12-25).
"""

import pytest

from arqux.permissions import (
    GOVERNOR_ONLY,
    IDENTITY_AUDITOR_ALLOW,
    MUTATING_HANDLERS,
    PermissionContext,
    PermissionDenied,
    auditor_allow_for,
    role_for_identity,
)


def _ctx(agent: str, role: str = "auditor") -> PermissionContext:
    return PermissionContext(agent_id=agent, role=role)


def _can(agent: str, handler: str, role: str = "auditor", **kwargs) -> bool:
    try:
        _ctx(agent, role).check(handler, **kwargs)
        return True
    except PermissionDenied:
        return False


class TestAllowlistShape:
    def test_exact_grants_heimdall(self):
        assert auditor_allow_for("heimdall") == frozenset({
            "evidence.record", "issue.create", "issue.update",
            "session.context.set",
            "assignment.accept", "assignment.complete", "assignment.reject",
        })

    def test_exact_grants_seshat_hypatia(self):
        for agent in ("seshat", "hypatia"):
            assert auditor_allow_for(agent) == frozenset({
                "cortex.entry.add", "evidence.record", "session.context.set",
                "assignment.accept", "assignment.complete", "assignment.reject",
            })

    def test_pure_auditor_gets_nothing(self):
        assert auditor_allow_for("auditor") == frozenset()
        assert auditor_allow_for("jarvis") == frozenset()

    def test_grants_are_subset_of_mutating(self):
        for agent, grants in IDENTITY_AUDITOR_ALLOW.items():
            stray = grants - MUTATING_HANDLERS
            assert not stray, f"{agent}: grants not in MUTATING_HANDLERS: {stray}"

    def test_casefold_canonical_names(self):
        # _canonical_agent_id returns the IDN name ("Heimdall" capitalized).
        assert auditor_allow_for("Heimdall") == auditor_allow_for("heimdall")


class TestHypatiaMapping:
    def test_hypatia_is_explicit_auditor(self):
        assert role_for_identity("hypatia") == "auditor"
        assert role_for_identity("Hypatia") == "auditor"


class TestHeimdallCan:
    @pytest.mark.parametrize("handler", [
        "evidence.record", "issue.create", "issue.update",
        "session.context.set", "identity.switch",
    ])
    def test_allowed(self, handler):
        assert _can("heimdall", handler)

    @pytest.mark.parametrize("handler", [
        "blueprint.update", "blueprint.synthesize", "cycle.update",
        "cortex.entry.add", "cortex.entry.delete", "cortex.write",
        "session.close", "skill.install", "timelog.review",
        "session.retention",
    ])
    def test_denied(self, handler):
        assert not _can("heimdall", handler)

    def test_governor_only_still_denied(self):
        for handler in GOVERNOR_ONLY:
            assert not _can("heimdall", handler)

    def test_conditional_mutating_denied_when_mutating(self):
        assert not _can("heimdall", "identity.elevate", apply=True)
        assert not _can("heimdall", "cortex.learn.elevate", apply=True)

    def test_conditional_mutating_allowed_as_preview(self):
        # identity.elevate previews stay open; identity.edit is now
        # unconditionally mutating (editing ≠ creating).
        assert _can("heimdall", "identity.elevate")
        assert not _can("heimdall", "identity.edit")
        assert not _can("heimdall", "identity.edit", content="x")


class TestSeshatHypatiaCan:
    @pytest.mark.parametrize("agent", ["seshat", "hypatia"])
    @pytest.mark.parametrize("handler", [
        "cortex.entry.add", "evidence.record", "session.context.set",
        "identity.switch",
    ])
    def test_allowed(self, agent, handler):
        assert _can(agent, handler)

    @pytest.mark.parametrize("agent", ["seshat", "hypatia"])
    @pytest.mark.parametrize("handler", [
        "issue.create", "issue.update", "blueprint.update",
        "cortex.entry.delete", "cortex.entry.update",
        "cycle.update", "session.retention",
    ])
    def test_denied(self, agent, handler):
        assert not _can(agent, handler)


class TestPureAuditor:
    @pytest.mark.parametrize("handler", [
        "evidence.record", "issue.create", "cortex.entry.add",
        "session.context.set", "blueprint.update", "assignment.accept",
        "assignment.complete", "assignment.reject",
    ])
    def test_all_mutating_denied(self, handler):
        assert not _can("auditor", handler)

    def test_switch_allowed(self):
        assert _can("auditor", "identity.switch")


class TestSwitchUniversal:
    @pytest.mark.parametrize("agent, role", [
        ("heimdall", "auditor"), ("seshat", "auditor"), ("hypatia", "auditor"),
        ("auditor", "auditor"), ("jarvis", "executor"), ("alfred", "governor"),
    ])
    def test_any_role_can_switch(self, agent, role):
        assert _can(agent, "identity.switch", role=role)


class TestBaseRolesUnchanged:
    def test_governor_unrestricted(self):
        for handler in GOVERNOR_ONLY:
            assert _can("alfred", handler, role="governor")

    def test_executor_denied_governor_only(self):
        for handler in GOVERNOR_ONLY:
            assert not _can("jarvis", handler, role="executor")

    def test_executor_all_other(self):
        assert _can("jarvis", "blueprint.update", role="executor")
        assert _can("jarvis", "evidence.record", role="executor")
