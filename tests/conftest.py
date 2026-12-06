"""Shared pytest fixtures.

Every test runs in a fresh tmp_path with no inherited governance state.
Permission contexts are constructed explicitly so tests do not depend
on the host's environment variables.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from arqux.constants import (
    PRODUCT_NAME_UPPER,
    ROLE_AUDITOR,
    ROLE_EXECUTOR,
    ROLE_GOVERNOR,
)
from arqux.permissions import PermissionContext


def rotate_session(
    proj_root: Path,
    *,
    agent: str = "test-governor",
    project: str = "test-proj",
    scope: str = "",
    execution: str | None = None,
    summary: str = "rotacion de prueba",
) -> dict:
    """Close the open room and open the next session.

    Room model (Architect, 2026-10-28): a project has one open session at a
    time, so a test that needs a second session closes the first one. The
    closed session keeps its timelog and its SES entry — that is what makes
    the history comparable.
    """
    from arqux.execution import mint_execution_key
    from arqux.session_identity import close_session, open_session, open_sessions

    for current in open_sessions(proj_root):
        close_session(proj_root, current["session_id"],
                      agent=current.get("agent") or agent, summary=summary)
    return open_session(proj_root, agent=agent, project=project,
                        execution=execution or mint_execution_key(), scope=scope)


@pytest.fixture
def workspace_root(tmp_path: Path) -> Path:
    """A clean workspace root directory."""
    return tmp_path


@pytest.fixture
def governor_ctx() -> PermissionContext:
    return PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)


@pytest.fixture
def executor_ctx() -> PermissionContext:
    return PermissionContext(agent_id="test-executor", role=ROLE_EXECUTOR)


@pytest.fixture
def auditor_ctx() -> PermissionContext:
    return PermissionContext(agent_id="test-auditor", role=ROLE_AUDITOR)


@pytest.fixture(autouse=True)
def _transport_execution_key():
    """Bind an execution key for every test, as the MCP transport does.

    CYCLE-14 / BLP-001: session identity belongs to an execution, and only the
    transport can say which one it is. Tests that exercise the keyless path
    bind ``None`` themselves.
    """
    from arqux.execution import bind_execution_key, mint_execution_key, reset_execution_key

    token = bind_execution_key(mint_execution_key())
    yield
    reset_execution_key(token)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove any ARQUX_* env vars set by previous tests.

    A test process must still BE an agent: the governance layer now rejects
    governed mutations from an unattributed context, so the harness binds a
    named identity (as the transport does) instead of running as anonymous.
    Tests that exercise the keyless/anonymous path clear it themselves.
    """
    for key in list(os.environ.keys()):
        if key.startswith(f"{PRODUCT_NAME_UPPER}_"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv(f"{PRODUCT_NAME_UPPER}_AGENT_ID", "test-governor")
    monkeypatch.setenv(f"{PRODUCT_NAME_UPPER}_AGENT_ROLE", "governor")


@pytest.fixture
def arqux_env(request, tmp_path, monkeypatch):
    """Create a fully initialized ArqUX workspace in tmp_path.

    Returns a helper object with:
    - .ws_root: Path to workspace root
    - .proj_root: Path to project root
    - .gov_ctx: Governor PermissionContext
    - .exec_ctx: Executor PermissionContext
    - .cycle_id: str
    - .bp_id: str
    """
    from dataclasses import dataclass

    from arqux.handlers.blueprint.lifecycle import create_blueprint
    from arqux.handlers.cycle import create_cycle, synthesize_cycle
    from arqux.handlers.project import init_project
    from arqux.handlers.workspace import init_workspace

    for key in list(os.environ.keys()):
        if key.startswith(f"{PRODUCT_NAME_UPPER}_"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv(f"{PRODUCT_NAME_UPPER}_AGENT_ID", "test-governor")
    monkeypatch.setenv(f"{PRODUCT_NAME_UPPER}_AGENT_ROLE", "governor")

    ws_root = Path(tmp_path)
    proj_root = ws_root / "test-proj"
    proj_root.mkdir()

    gov_ctx = PermissionContext(agent_id="test-governor", role=ROLE_GOVERNOR)
    exec_ctx = PermissionContext(agent_id="test-executor", role=ROLE_EXECUTOR)

    init_workspace(path=str(ws_root), ctx=gov_ctx)
    init_project(name="test-proj", path=str(proj_root), ctx=gov_ctx)

    result = create_cycle(name="CYCLE-TEST", path=str(proj_root), ctx=gov_ctx)
    cycle_id = result.fields["cycle_id"]

    synthesize_cycle(cycle_id=cycle_id, content="$1:{Test purpose}$2:{Test scope: inside, outside}$3:{- [x] **CYC-OBJ-1:** Test objective — fixture [cumplido: fixture]}$4:{Test guideline}$5:{Test checkpoint}$6:{BLP index}$7:{Metrics: 0}$8:{Test rule}$9:{| Compuerta | Estado |\n|---|---|\n| has_clear_purpose | ✅ |\n| has_explicit_scope | ✅ |\n| has_measurable_objectives | ✅ |\n| has_operational_guidelines | ✅ |\n| has_control_points | ✅ |\n| aligns_with_project | ✅ |}", path=str(proj_root), ctx=gov_ctx)

    # BLP-003: mature_cycle removed. Cycles stay in draft (normal active state).
    result = create_blueprint(obj="test BLP", objective="CYC-OBJ-1", path=str(proj_root), ctx=gov_ctx)
    bp_id = result.fields["blueprint_id"]

    @dataclass
    class ArqUXEnv:
        ws_root: Path
        proj_root: Path
        gov_ctx: PermissionContext
        exec_ctx: PermissionContext
        cycle_id: str
        bp_id: str

    yield ArqUXEnv(
        ws_root=ws_root,
        proj_root=proj_root,
        gov_ctx=gov_ctx,
        exec_ctx=exec_ctx,
        cycle_id=cycle_id,
        bp_id=bp_id,
    )
