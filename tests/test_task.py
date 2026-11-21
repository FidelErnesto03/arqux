"""Tests for the `task` module.

Task completion and failure now record evidence in the project brain's
PULSE section, not in a separate `pulse.jsonl` file.
"""

from __future__ import annotations

import os
from pathlib import Path

from arqux.constants import ARQUX_DIR, BRAIN_CORTEX
from arqux.handlers import cycle, project, task, workspace


def _setup_with_cycle(workspace_root: Path, governor_ctx) -> Path:
    workspace.init_workspace(path=str(workspace_root), ctx=governor_ctx)
    project_dir = workspace_root / "my-app"
    project_dir.mkdir()
    project.init_project(name="my-app", path=str(project_dir))
    cwd = os.getcwd()
    os.chdir(project_dir)
    cycle.create_cycle(name="Test cycle")
    os.chdir(cwd)
    return project_dir


def test_task_create_assigns_sequential_id(workspace_root: Path, governor_ctx) -> None:
    project_dir = _setup_with_cycle(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        r1 = task.create_task(obj="First task", ctx=governor_ctx)
        r2 = task.create_task(obj="Second task", ctx=governor_ctx)
        assert "id=T-001" in r1.to_text()
        assert "id=T-002" in r2.to_text()
    finally:
        os.chdir(cwd)


def test_task_claim_transitions_to_in_progress(workspace_root: Path, governor_ctx, executor_ctx) -> None:
    project_dir = _setup_with_cycle(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        task.create_task(obj="Do thing", assignee="test-executor", ctx=governor_ctx)
        result = task.claim_task(task_id="T-001", ctx=executor_ctx)
        assert "status=in_progress" in result.to_text()
    finally:
        os.chdir(cwd)


def test_task_complete_records_evidence_in_brain(workspace_root: Path, governor_ctx, executor_ctx) -> None:
    project_dir = _setup_with_cycle(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        task.create_task(obj="Do thing", assignee="test-executor", ctx=governor_ctx)
        task.claim_task(task_id="T-001", ctx=executor_ctx)
        result = task.complete_task(task_id="T-001", evidence="tests pass", ctx=executor_ctx)
        assert "status=done" in result.to_text()
        assert "brain PULSE" in result.to_text()
        # The evidence should be in brain.cortex, NOT in pulse.jsonl.
        brain_text = (project_dir / ARQUX_DIR / BRAIN_CORTEX).read_text(encoding="utf-8")
        assert ": PULSE" in brain_text  # title-resolved; slot is layout-dependent
        assert "task_complete" in brain_text
        assert "tests pass" in brain_text
        assert not (project_dir / ARQUX_DIR / "cycles" / "CYCLE-01" / "pulse.jsonl").exists()
    finally:
        os.chdir(cwd)


def test_task_fail_records_cause_in_brain(workspace_root: Path, governor_ctx, executor_ctx) -> None:
    project_dir = _setup_with_cycle(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        task.create_task(obj="Do thing", assignee="test-executor", ctx=governor_ctx)
        task.claim_task(task_id="T-001", ctx=executor_ctx)
        result = task.fail_task(task_id="T-001", reason="missing dependency", ctx=executor_ctx)
        assert "status=blocked" in result.to_text()
        assert "brain PULSE" in result.to_text()
        # The cause should be in brain.cortex.
        brain_text = (project_dir / ARQUX_DIR / BRAIN_CORTEX).read_text(encoding="utf-8")
        assert "task_block" in brain_text
        assert "missing dependency" in brain_text
    finally:
        os.chdir(cwd)


def test_task_list_returns_all(workspace_root: Path, governor_ctx) -> None:
    project_dir = _setup_with_cycle(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        task.create_task(obj="A", ctx=governor_ctx)
        task.create_task(obj="B", ctx=governor_ctx)
        result = task.list_tasks()
        text = result.to_text()
        assert "T-001" in text
        assert "T-002" in text
    finally:
        os.chdir(cwd)


def test_task_read_returns_content(workspace_root: Path, governor_ctx) -> None:
    project_dir = _setup_with_cycle(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        task.create_task(obj="Hello world", ctx=governor_ctx)
        result = task.read_task(task_id="T-001")
        assert "task.read ok" in result.to_text()
    finally:
        os.chdir(cwd)


def test_task_update_refuses_unparseable_artifact(workspace_root: Path, governor_ctx) -> None:
    """A corrupted task must fail closed instead of being rewritten empty."""
    project_dir = _setup_with_cycle(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        task.create_task(obj="Do thing", ctx=governor_ctx)
        tfile = (
            project_dir / ARQUX_DIR / "cycles" / "CYCLE-01" / "tasks" / "T-001.cortex"
        )
        text = tfile.read_text(encoding="utf-8")
        corrupted = text.replace(
            "$0\n", "$0\n$0:format{cortex:1.0, encoding:UTF-8}\n", 1
        )
        assert corrupted != text
        tfile.write_text(corrupted, encoding="utf-8")

        result = task.update_task(task_id="T-001", note="should fail", ctx=governor_ctx)
        assert "TASK_PARSE_ERROR" in result.to_text()
        # The artifact is untouched: no empty metadata was written over it.
        assert 'id:"T-001"' in tfile.read_text(encoding="utf-8")
    finally:
        os.chdir(cwd)


def test_task_list_survives_unparseable_artifact(
    workspace_root: Path, governor_ctx
) -> None:
    """One corrupt task must not take down the whole listing (audit O1)."""
    project_dir = _setup_with_cycle(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        task.create_task(obj="Healthy", ctx=governor_ctx)
        task.create_task(obj="Broken", ctx=governor_ctx)
        tfile = (
            project_dir / ARQUX_DIR / "cycles" / "CYCLE-01" / "tasks" / "T-002.cortex"
        )
        text = tfile.read_text(encoding="utf-8")
        tfile.write_text(
            text.replace("$0\n", "$0\n$0:format{cortex:1.0, encoding:UTF-8}\n", 1),
            encoding="utf-8",
        )

        result = task.list_tasks(cycle="CYCLE-01")
        assert result.fields["total"] == 2
        assert result.fields["parse_errors"][0]["id"] == "T-002"
        statuses = {t["id"]: t["status"] for t in result.fields["tasks"]}
        assert statuses["T-001"] == "draft"
        assert statuses["T-002"] is None
    finally:
        os.chdir(cwd)


def test_task_update_preserves_note_and_evidence(
    workspace_root: Path, governor_ctx, executor_ctx
) -> None:
    """A rewrite must not drop NOTE/EVIDENCE sections (audit O8)."""
    project_dir = _setup_with_cycle(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        task.create_task(obj="Do thing", assignee="test-executor", ctx=governor_ctx)
        task.claim_task(task_id="T-001", ctx=executor_ctx)
        task.complete_task(
            task_id="T-001", evidence="evidencia preservada", ctx=executor_ctx
        )
        task.update_task(task_id="T-001", note="nota posterior", ctx=governor_ctx)
        task.update_task(task_id="T-001", note="nota final", ctx=governor_ctx)
        text = (
            project_dir / ARQUX_DIR / "cycles" / "CYCLE-01" / "tasks" / "T-001.cortex"
        ).read_text(encoding="utf-8")
        assert "evidencia preservada" in text
        assert "nota posterior" in text
        assert "nota final" in text
    finally:
        os.chdir(cwd)
