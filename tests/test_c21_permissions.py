"""CYCLE-21 permission and identity-elevation regressions."""

from __future__ import annotations

from pathlib import Path

import pytest

from arqux.constants import ROLE_AUDITOR, ROLE_EXECUTOR, ROLE_GOVERNOR
from arqux.handlers.blueprint.manage import update_frontmatter
from arqux.handlers.identity.switch import switch
from arqux.permissions import (
    MUTATING_HANDLERS,
    PermissionContext,
    PermissionDenied,
    role_for_identity,
)

ROOT = Path(__file__).resolve().parent.parent


def test_mutating_handlers_include_frontmatter_and_cycle_reopen() -> None:
    assert "blueprint.frontmatter.update" in MUTATING_HANDLERS
    assert "cycle.reopen" in MUTATING_HANDLERS


def test_identity_role_map_is_public() -> None:
    assert role_for_identity("alfred") == ROLE_GOVERNOR
    assert role_for_identity("jarvis") == ROLE_EXECUTOR
    assert role_for_identity("heimdall") == ROLE_AUDITOR
    assert role_for_identity("unknown") is None


def test_auditor_cannot_update_blueprint_frontmatter() -> None:
    auditor = PermissionContext(agent_id="heimdall", role=ROLE_AUDITOR, verified=True)
    with pytest.raises(PermissionDenied):
        update_frontmatter(
            "BLP-001",
            cycle="CYCLE-21",
            title="must not write",
            path=str(ROOT),
            ctx=auditor,
        )


def test_executor_cannot_switch_to_governor_identity() -> None:
    executor = PermissionContext(agent_id="jarvis", role=ROLE_EXECUTOR, verified=True)
    out = switch(agent_id="alfred", dry_run=True, path=str(ROOT), ctx=executor)
    assert out.profile == "OUT-ERROR"
    assert out.fields["code"] == "PERMISSION_DENIED"
    assert out.fields["missing_step"] == "architect_authorization"
    assert out.fields["manual_ref"].startswith("handler.how_to")
