from __future__ import annotations

from pathlib import Path

import pytest
from test_coordination_runs import setup

from arqux.permissions import MUTATING_HANDLERS, PermissionContext, PermissionDenied
from arqux.serve_ui import (
    _COORDINATION_ACTIONS,
    READ_ALLOWLIST,
    _coordination_action_payload,
    _LockError,
)

ROOT = Path(__file__).resolve().parents[1]


def test_coordination_read_allowlist_never_exposes_mutators() -> None:
    assert not (set(READ_ALLOWLIST.values()) & set(MUTATING_HANDLERS))
    assert _COORDINATION_ACTIONS["assignment.complete"] == "assignment.complete"
    assert "shell.exec" not in _COORDINATION_ACTIONS


def test_coordination_action_payload_validation_and_actor_binding(tmp_path: Path) -> None:
    proj, ses, gov = setup(tmp_path)
    ws = tmp_path
    with pytest.raises(_LockError):
        _coordination_action_payload(ws, {"action": "nope"}, gov)
    with pytest.raises(_LockError):
        _coordination_action_payload(ws, {"action": "assignment.complete", "scope": "proj", "payload": {}}, gov)
    with pytest.raises(_LockError):
        _coordination_action_payload(ws, {"action": "room.create", "scope": "proj", "payload": {"topic": []}}, gov)
    with pytest.raises(PermissionDenied):
        audit = PermissionContext(agent_id="heimdall", role="auditor")
        _coordination_action_payload(ws, {"action": "adapter.list", "scope": "proj"}, audit)
    # route source enforces auth/same-site/origin and never takes ctx from data
    src = (ROOT / "src/arqux/serve_ui.py").read_text(encoding="utf-8")
    block = src[src.index("def _coordination_action(self)"): src.index("def _identity_edit(self)")]
    for token in ("self._authed()", "self._same_site()", 'self.headers.get("Origin", "")', "_coordination_action_payload(state.workspace, data, ctx)"):
        assert token in block
