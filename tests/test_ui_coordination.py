from __future__ import annotations

from pathlib import Path

import pytest
from test_coordination_runs import setup

from arqux.permissions import PermissionContext, PermissionDenied
from arqux.serve_ui import (
    READ_ALLOWLIST,
    _coordination_action_payload,
    _coordination_state_payload,
    _LockError,
    _sanitize_error,
)

ROOT = Path(__file__).resolve().parents[1]


def test_ui_coordination_projection_and_endpoint_tokens() -> None:
    app = (ROOT / "src/arqux/ui/static/src/v5/app.mjs").read_text(encoding="utf-8")
    for token in (
        "coordinationView",
        "coordination_state",
        "coordination_action",
        "data-coord-action",
        "data-coord-refresh",
        "Coordinación",
        "RUN/leases",
        "refreshCoordination",
        "scrollTop=top",
    ):
        assert token in app, f"missing UI coordination token: {token}"
    src = (ROOT / "src/arqux/serve_ui.py").read_text(encoding="utf-8")
    for token in (
        '"/api/coordination_action"',
        "_coordination_action_payload",
        "_coordination_state_payload",
        '"coordination_state": "__coordination_state__"',
        '"indicators_coordination": "indicators.coordination"',
        "self._same_site()",
        'self.headers.get("Origin", "")',
        'ctx.role == "auditor"',
    ):
        assert token in src


def test_coordination_state_and_actions_payload_security(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    ws = tmp_path
    state = _coordination_state_payload(ws, {"scope": "proj"}, gov)
    assert "indicators" in state and "assignments" in state and "runs" in state and "rooms" in state and "adapters" in state
    res = _coordination_action_payload(ws, {"action": "adapter.list", "scope": "proj", "payload": {}}, gov)
    assert res["ok"] is True
    # injected ctx/role/path are ignored/blocked
    res2 = _coordination_action_payload(ws, {"action": "adapter.list", "scope": "proj", "payload": {"ctx": {"role": "governor"}, "path": "/etc"}}, gov)
    assert res2["ok"] is True
    with pytest.raises(_LockError):
        _coordination_action_payload(ws, {"action": "shell.exec", "scope": "proj"}, gov)
    with pytest.raises(_LockError):
        _coordination_action_payload(ws, {"action": "adapter.list", "scope": "../escape"}, gov)
    with pytest.raises(PermissionDenied):
        audit = PermissionContext(agent_id="heimdall", role="auditor")
        _coordination_action_payload(ws, {"action": "room.close", "scope": "proj", "payload": {"room_ref": "ROOM001"}}, audit)
    assert "<path>" in _sanitize_error("failed /home/user/secret/file error")
    assert "<redacted>" in _sanitize_error("Bearer abc.def.ghi failed")
    # GET allowlist only exposes read handlers / curated helpers
    from arqux.permissions import MUTATING_HANDLERS

    assert not (set(READ_ALLOWLIST.values()) & set(MUTATING_HANDLERS))
