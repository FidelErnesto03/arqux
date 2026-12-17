"""State-domain views behind governance.protocol (BLP-013 T-1.2/T-1.3)."""

from __future__ import annotations

from pathlib import Path

import pytest
from _governance_paths import has_workspace

from arqux.core.protocol import ENVELOPE_KEYS
from arqux.handlers.governance import protocol_handler

ROOT = Path(__file__).resolve().parent.parent


def _view(domain: str, ident: str = "", cycle: str | None = None):
    return protocol_handler(
        domain=domain, id=ident, cycle=cycle, path=str(ROOT)
    )


@pytest.mark.skipif(
    not has_workspace(),
    reason="requires a populated .arqux workspace (dogfood integration)",
)
def test_cycle_view_reports_current_cycle_and_commands() -> None:
    # Resolve through cycle.current like a real caller: pinning a cycle id
    # (this used to hardcode CYCLE-21) breaks the suite every time the
    # dogfooding cycle closes — lifecycle transitions are not regressions.
    out = _view("cycle")
    assert set(ENVELOPE_KEYS).issubset(out.fields)
    assert out.fields["adopted"] is True
    assert out.fields["state"] in {"active", "closed"}
    if out.fields["state"] == "active":
        assert "close" in out.fields["next_legal"]
        assert out.fields["commands"]["close"].startswith("cycle.close")
    else:
        assert "reopen" in out.fields["next_legal"]
        assert out.fields["commands"]["reopen"].startswith("cycle.reopen")


@pytest.mark.skipif(
    not has_workspace(),
    reason="requires a populated .arqux workspace (dogfood integration)",
)
def test_task_view_reads_governed_task_state() -> None:
    out = _view("task", "T-001", "CYCLE-20")
    assert out.fields["adopted"] is True
    assert out.fields["state"] == "done"
    assert out.fields["next_legal"] == []
    assert out.fields["commands"]["read"].startswith("task.read")


def test_task_view_missing_is_actionable() -> None:
    out = _view("task", "T-999", "CYCLE-20")
    assert out.profile == "OUT-WORK"
    assert "task_not_found" in out.fields["blocking"]
    assert "list" in out.fields["commands"]


@pytest.mark.skipif(
    not has_workspace(),
    reason="requires a populated .arqux workspace (dogfood integration)",
)
def test_session_view_reports_open_session() -> None:
    from arqux.session_identity import open_sessions

    sessions = open_sessions(ROOT)
    if not sessions:
        pytest.skip("live workspace has no open session")
    out = _view("session", str(sessions[0]["session_id"]))
    assert out.fields["adopted"] is True
    assert out.fields["state"] == "open"
    assert "close" in out.fields["next_legal"]


@pytest.mark.skipif(
    not has_workspace(),
    reason="requires a populated .arqux workspace (dogfood integration)",
)
def test_loop_view_reports_done_loop_without_next_steps() -> None:
    out = _view("loop", "higiene_memoria")
    assert out.fields["state"] == "done"
    assert out.fields["next_legal"] == []


def test_loop_view_missing_points_to_register() -> None:
    out = _view("loop", "loop-que-no-existe")
    assert "loop_not_found" in out.fields["blocking"]
    assert out.fields["commands"]["register"].startswith("loop.register")
