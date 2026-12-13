"""Transition rejections teach the next step (BLP-013 T-1.4)."""

from __future__ import annotations

from pathlib import Path

import pytest
from _governance_paths import has_workspace

from arqux.constants import ROLE_GOVERNOR
from arqux.handlers.loops import loop_activate
from arqux.handlers.session import handler_schemas as session_schemas
from arqux.handlers.task import claim_task
from arqux.permissions import PermissionContext

ROOT = Path(__file__).resolve().parent.parent
_GOV = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)

pytestmark = pytest.mark.skipif(
    not has_workspace(),
    reason="requires a populated .arqux workspace (dogfood integration)",
)


def _has_exit(fields: dict) -> bool:
    return bool(fields.get("missing_step")) and bool(
        fields.get("next_command")
    ) and str(fields.get("manual_ref", "")).startswith("handler.how_to")


def test_task_rejection_carries_the_way_out() -> None:
    out = claim_task("T-001", path=str(ROOT / ".arqux" / "cycles" / "CYCLE-20"), ctx=_GOV)
    assert out.profile == "OUT-ERROR"
    assert _has_exit(out.fields)


def test_loop_rejection_carries_the_way_out() -> None:
    out = loop_activate(str(ROOT), "higiene_memoria")
    assert out.profile == "OUT-ERROR"
    assert _has_exit(out.fields)


def test_session_rejection_carries_the_way_out() -> None:
    status = next(
        h for h in session_schemas if h["name"] == "session.status"
    )["fn"]
    out = status("SES999", path=str(ROOT))
    assert out.profile == "OUT-ERROR"
    assert _has_exit(out.fields)
