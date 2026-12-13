"""T-1.21 — a sub-agent booted with the migrated identity.

This used to be a script executed at import time. It resolved the repository
root as its workspace, so a clean checkout (CI) aborted pytest collection with
``SystemExit`` before any test ran. The checks now run as ordinary tests over a
``tmp_path`` workspace with an explicit governor context: no import-time side
effects, no dependency on the developer's working tree.
"""
from __future__ import annotations

from pathlib import Path

from arqux.constants import CortexLevel
from arqux.handlers import workspace
from arqux.handlers.workspace import status as workspace_status
from arqux.identity import IdentityManager
from arqux.permissions import ROLE_GOVERNOR, PermissionContext


def _governor() -> PermissionContext:
    return PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)


def test_migrated_identity_boots_with_its_contract(tmp_path: Path) -> None:
    """The migrated identity resolves at BEHAVIORAL level and governs a workspace."""
    ws = tmp_path / "ws"
    ws.mkdir()

    initialized = workspace.init_workspace(path=str(ws), ctx=_governor())
    assert "workspace.init ok" in initialized.to_text()
    assert (ws / ".arqux" / "identities" / "alfred.cortex").exists()

    manager = IdentityManager(project_root=ws)
    artifact = manager.resolve("alfred")
    assert artifact.level is CortexLevel.BEHAVIORAL

    for token in (
        "AXM:architect_first",
        "AXM:handlers_only",
        "LIM:no_auto_commit",
        "DESC:persona",
        "ARQX:artifact",
    ):
        assert token in artifact.payload, f"contract entry missing: {token}"

    status = workspace_status(path=str(ws), ctx=_governor())
    assert status.fields["meta_brain"] is True
    assert "workspace" in status.to_text().lower()


def test_uninitialized_workspace_is_reported_without_aborting(tmp_path: Path) -> None:
    """A missing workspace is an OUT-ERROR, not a collection-time exit."""
    empty = tmp_path / "empty"
    empty.mkdir()

    status = workspace_status(path=str(empty))

    assert "NOT_FOUND" in status.to_text()
