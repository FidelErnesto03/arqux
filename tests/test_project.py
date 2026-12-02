"""Tests for the `project` module.

Project sessions now live INSIDE the project brain's SESSIONS section,
not in a separate `bindings.cortex` file. These tests verify that.
"""

from __future__ import annotations

import os
from pathlib import Path

from arqux.constants import ARQUX_DIR, BRAIN_CORTEX
from arqux.handlers import project, workspace


def test_project_init_creates_local_governance(workspace_root: Path, governor_ctx) -> None:
    workspace.init_workspace(path=str(workspace_root), ctx=governor_ctx)

    project_dir = workspace_root / "my-app"
    project_dir.mkdir()
    result = project.init_project(name="my-app", path=str(project_dir))

    gov = project_dir / ARQUX_DIR
    assert (gov / BRAIN_CORTEX).exists()
    assert "project.init ok" in result.to_text()


def test_project_bind_writes_session_to_brain(workspace_root: Path, governor_ctx) -> None:
    workspace.init_workspace(path=str(workspace_root), ctx=governor_ctx)
    project_dir = workspace_root / "my-app"
    project_dir.mkdir()
    project.init_project(name="my-app", path=str(project_dir))

    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        result = project.bind(agent_id="ex-1", role="executor")
        # The session should be in brain.cortex, NOT in bindings.cortex.
        brain_text = (project_dir / ARQUX_DIR / BRAIN_CORTEX).read_text(encoding="utf-8")
        assert "$10: SESSIONS" in brain_text
        assert "agent=ex-1" in brain_text or "SES:ex_1" in brain_text
        assert "role=executor" in brain_text or "executor" in brain_text
        # No bindings.cortex file should exist.
        assert not (project_dir / ARQUX_DIR / "bindings.cortex").exists()
        assert "brain" in result.to_text()
    finally:
        os.chdir(cwd)


def test_project_unbind_marks_session_released_in_brain(workspace_root: Path, governor_ctx) -> None:
    workspace.init_workspace(path=str(workspace_root), ctx=governor_ctx)
    project_dir = workspace_root / "my-app"
    project_dir.mkdir()
    project.init_project(name="my-app", path=str(project_dir))

    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        project.bind(agent_id="ex-1", role="executor")
        project.bind(agent_id="ex-2", role="executor")
        project.unbind(agent_id="ex-1")
        brain_text = (project_dir / ARQUX_DIR / BRAIN_CORTEX).read_text(encoding="utf-8")
        # ex-1 should be marked as released (history preserved).
        assert "SES:ex_1" in brain_text or "agent=ex-1" in brain_text
        assert "released" in brain_text
        # ex-2 should still be active.
        assert "SES:ex_2" in brain_text or "agent=ex-2" in brain_text
        assert "active" in brain_text
    finally:
        os.chdir(cwd)


def test_project_status_reports_brain_version(workspace_root: Path, governor_ctx) -> None:
    workspace.init_workspace(path=str(workspace_root), ctx=governor_ctx)
    project_dir = workspace_root / "my-app"
    project_dir.mkdir()
    project.init_project(name="my-app", path=str(project_dir))

    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        project.bind(agent_id="ex-1", role="executor")
        result = project.status()
        text = result.to_text()
        # After one bind, brain_version should be 1 (one mutation).
        assert "brain_version=1" in text
        assert "active_agents=1" in text
    finally:
        os.chdir(cwd)


def test_project_lessons_returns_contextual_kind(workspace_root: Path, governor_ctx) -> None:
    workspace.init_workspace(path=str(workspace_root), ctx=governor_ctx)
    project_dir = workspace_root / "my-app"
    project_dir.mkdir()
    project.init_project(name="my-app", path=str(project_dir))

    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        result = project.lessons()
        text = result.to_text()
        assert "contextual" in text
        # Behavioral lessons live in identity .cortex, not here.
        assert "behavioral" in text
    finally:
        os.chdir(cwd)


def test_project_handlers_suggest_registered_subproject_path(
    workspace_root: Path, governor_ctx
) -> None:
    """issue 2026-12-01: a wrong top-level path must point at the real one.

    Bootstrap listed subprojects by name only, so the agent guessed
    ``<workspace>/<name>`` and ``project.status`` returned a bare NOT_FOUND
    even though the project was registered under ``EXPERTA/subproyectos/``.
    The error now carries the registered path as a suggestion.
    """
    workspace.init_workspace(path=str(workspace_root), ctx=governor_ctx)
    sub_root = (
        workspace_root / "EXPERTA" / "subproyectos" / "Prestadores_Conectados"
    )
    sub_root.mkdir(parents=True)
    project.init_project(
        name="Prestadores_Conectados", path=str(sub_root), ctx=governor_ctx
    )
    wrong = workspace_root / "Prestadores_Conectados"
    assert not wrong.exists()

    calls = [
        lambda: project.status(path=str(wrong)),
        lambda: project.lessons(path=str(wrong)),
        lambda: project.bind(agent_id="ex-1", role="executor", path=str(wrong)),
        lambda: project.unbind(agent_id="ex-1", path=str(wrong)),
        lambda: project.hygiene(path=str(wrong)),
    ]
    for call in calls:
        result = call()
        assert result.profile == "OUT-ERROR"
        assert result.fields["code"] == "NOT_FOUND"
        suggestions = result.fields["suggestions"]
        assert any(s["path"] == str(sub_root) for s in suggestions), result.to_text()
        assert str(sub_root) in result.to_text()
