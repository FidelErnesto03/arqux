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


def test_task_complete_without_evidence_reports_pending(
    workspace_root: Path, governor_ctx, executor_ctx
) -> None:
    project_dir = _setup_with_cycle(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        task.create_task(obj="Do thing", assignee="test-executor", ctx=governor_ctx)
        task.claim_task(task_id="T-001", ctx=executor_ctx)
        result = task.complete_task(task_id="T-001", ctx=executor_ctx)
        text = result.to_text()
        assert "event recorded" in text
        assert "evidence pending" in text
        assert "evidence in brain PULSE" not in text
        assert result.fields["evidence_status"] == "pending"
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
        # The BLOCK reason must also persist in the task artifact itself
        # (folded into NOTE) and survive a later update.
        tfile = (
            project_dir / ARQUX_DIR / "cycles" / "CYCLE-01" / "tasks" / "T-001.cortex"
        )
        assert "missing dependency" in tfile.read_text(encoding="utf-8")
        task.update_task(task_id="T-001", note="ping", ctx=governor_ctx)
        assert "missing dependency" in tfile.read_text(encoding="utf-8")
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


def test_task_update_preserves_artifact_name(
    workspace_root: Path, governor_ctx
) -> None:
    """ARQX:artifact{name:...} must survive rewrites (issue task-update-degrada).

    fm comes from WRK:task which has no name field; without preservation the
    metadata collapsed to the task id on every update.
    """
    project_dir = _setup_with_cycle(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        task.create_task(obj="Do thing", ctx=governor_ctx)
        tfile = (
            project_dir / ARQUX_DIR / "cycles" / "CYCLE-01" / "tasks" / "T-001.cortex"
        )
        text = tfile.read_text(encoding="utf-8")
        assert 'name:"T-001"' in text
        tfile.write_text(text.replace('name:"T-001"', 'name:"task"'), encoding="utf-8")

        task.update_task(task_id="T-001", note="first", ctx=governor_ctx)
        task.update_task(task_id="T-001", note="second", ctx=governor_ctx)
        out = tfile.read_text(encoding="utf-8")
        assert 'name:"task"' in out
        assert 'name:"T-001"' not in out
    finally:
        os.chdir(cwd)


def test_task_update_warns_on_empty_metadata(
    workspace_root: Path, governor_ctx
) -> None:
    """Empty assignee/created must surface as warnings, not silent rewrites."""
    project_dir = _setup_with_cycle(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        task.create_task(obj="Do thing", ctx=governor_ctx)
        tfile = (
            project_dir / ARQUX_DIR / "cycles" / "CYCLE-01" / "tasks" / "T-001.cortex"
        )
        text = tfile.read_text(encoding="utf-8")
        # Simulate a repaired artifact: assignee already empty (no assignee
        # at create) and created wiped.
        import re as _re

        broken = _re.sub(r'created:"[^"]*"', 'created:""', text)
        assert broken != text
        tfile.write_text(broken, encoding="utf-8")

        result = task.update_task(task_id="T-001", note="ping", ctx=governor_ctx)
        warnings = result.fields.get("warnings", [])
        assert any("assignee is empty" in w for w in warnings)
        assert any("created is empty" in w for w in warnings)
        # Values are NOT fabricated — the file keeps them empty.
        out = tfile.read_text(encoding="utf-8")
        assert 'assignee:""' in out
        assert 'created:""' in out
    finally:
        os.chdir(cwd)
