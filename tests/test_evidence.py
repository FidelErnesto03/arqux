"""Tests for the `evidence` module.

Evidence (pulse) entries now live INSIDE the project brain's PULSE section,
not in a separate `pulse.jsonl` file. These tests verify that.
"""

from __future__ import annotations

import os
from pathlib import Path

from arqux import pulse
from arqux.constants import ARQUX_DIR
from arqux.handlers import cycle, evidence, project, task, workspace


def _setup_with_task(workspace_root: Path, governor_ctx, executor_ctx) -> Path:
    workspace.init_workspace(path=str(workspace_root), ctx=governor_ctx)
    project_dir = workspace_root / "my-app"
    project_dir.mkdir()
    project.init_project(name="my-app", path=str(project_dir))
    cwd = os.getcwd()
    os.chdir(project_dir)
    cycle.create_cycle(name="C")
    task.create_task(obj="Do thing", assignee="test-executor", ctx=governor_ctx)
    task.claim_task(task_id="T-001", ctx=executor_ctx)
    os.chdir(cwd)
    return project_dir


def test_evidence_record_writes_to_brain_pulse(workspace_root: Path, governor_ctx, executor_ctx) -> None:
    project_dir = _setup_with_task(workspace_root, governor_ctx, executor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        result = evidence.record_evidence(
            task_id="T-001", kind="note", payload="halfway done", ctx=executor_ctx,
        )
        assert "evidence.record ok" in result.to_text()
        # Events live in session timelog $5 EVENTS (canonical) or the brain
        # PULSE fallback — never in pulse.jsonl.
        events = pulse.read_pulse_from_brain(project_dir)
        assert any("halfway done" in (e.get("payload") or "") for e in events), events
        # No pulse.jsonl file should exist anymore.
        assert not (project_dir / ARQUX_DIR / "cycles" / "CYCLE-01" / "pulse.jsonl").exists()
    finally:
        os.chdir(cwd)


def test_evidence_list_reads_from_brain(workspace_root: Path, governor_ctx, executor_ctx) -> None:
    project_dir = _setup_with_task(workspace_root, governor_ctx, executor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        evidence.record_evidence(task_id="T-001", kind="note", payload="one", ctx=executor_ctx)
        evidence.record_evidence(task_id="T-001", kind="note", payload="two", ctx=executor_ctx)
        result = evidence.list_evidence(task_id="T-001")
        text = result.to_text()
        assert "events=2" in text
        assert "brain PULSE" in text
    finally:
        os.chdir(cwd)


def test_evidence_list_returns_compact_rows(workspace_root: Path, governor_ctx, executor_ctx) -> None:
    project_dir = _setup_with_task(workspace_root, governor_ctx, executor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        evidence.record_evidence(task_id="T-001", kind="note", payload="hello   row", ctx=executor_ctx)
        result = evidence.list_evidence(task_id="T-001")
        rows = result.fields["rows"]
        assert len(rows) == 1
        row = rows[0]
        assert row["id"] == result.fields["events"][0]
        assert row["kind"] == "note"
        assert row["actor"]
        assert row["detail"] == "hello row"
    finally:
        os.chdir(cwd)


def test_evidence_read_returns_event(workspace_root: Path, governor_ctx, executor_ctx) -> None:
    project_dir = _setup_with_task(workspace_root, governor_ctx, executor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        evidence.record_evidence(task_id="T-001", kind="note", payload="hello", ctx=executor_ctx)
        result = evidence.read_evidence(event_id="E-0001")
        assert "event=E-0001" in result.to_text()
        assert "brain PULSE" in result.to_text()
    finally:
        os.chdir(cwd)


def test_evidence_record_explicit_cycle_and_invalid_cycle(
    workspace_root: Path, governor_ctx, executor_ctx
) -> None:
    project_dir = _setup_with_task(workspace_root, governor_ctx, executor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        second = cycle.create_cycle(name="Second", ctx=governor_ctx)
        second_id = second.fields["cycle_id"]
        task.create_task(
            obj="Task in second cycle",
            assignee="test-executor",
            cycle=second_id,
            ctx=governor_ctx,
        )
        first = evidence.record_evidence(
            task_id="T-001",
            kind="note",
            payload="explicit first",
            cycle="CYCLE-01",
            ctx=executor_ctx,
        )
        assert first.profile == "OUT-WORK", first.to_text()
        assert first.fields["cycle"] == "CYCLE-01"

        second_ev = evidence.record_evidence(
            task_id="T-001",
            kind="note",
            payload="explicit second",
            cycle=second_id,
            ctx=executor_ctx,
        )
        assert second_ev.fields["cycle"] == second_id

        bad = evidence.record_evidence(
            task_id="T-001",
            kind="note",
            payload="bad cycle",
            cycle="CYCLE-99",
            ctx=executor_ctx,
        )
        assert bad.profile == "OUT-ERROR"
        assert bad.fields["code"] == "NOT_FOUND"
        assert bad.fields["cycle"] == "CYCLE-99"

        exists_no_task = evidence.record_evidence(
            task_id="T-404",
            kind="note",
            payload="missing task",
            cycle="CYCLE-01",
            ctx=executor_ctx,
        )
        assert exists_no_task.profile == "OUT-ERROR"
        assert exists_no_task.fields["code"] == "NOT_FOUND"
    finally:
        os.chdir(cwd)


def test_evidence_record_prefers_current_cycle_then_ambiguous(
    workspace_root: Path, governor_ctx, executor_ctx
) -> None:
    project_dir = _setup_with_task(workspace_root, governor_ctx, executor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        second = cycle.create_cycle(name="Second", ctx=governor_ctx)
        second_id = second.fields["cycle_id"]
        task.create_task(
            obj="Second T-001",
            assignee="test-executor",
            cycle=second_id,
            ctx=governor_ctx,
        )
        current = evidence.record_evidence(
            task_id="T-001", kind="note", payload="current wins", ctx=executor_ctx
        )
        assert current.profile == "OUT-WORK", current.to_text()
        assert current.fields["cycle"] == second_id

        # A third empty open cycle makes current contain no T-001 while two
        # other cycles do -> TASK_AMBIGUOUS with candidates, never first match.
        cycle.create_cycle(name="Third", ctx=governor_ctx)
        ambiguous = evidence.record_evidence(
            task_id="T-001", kind="note", payload="ambiguous", ctx=executor_ctx
        )
        assert ambiguous.profile == "OUT-ERROR"
        assert ambiguous.fields["code"] == "TASK_AMBIGUOUS"
        assert set(ambiguous.fields["candidates"]) == {"CYCLE-01", second_id}
        assert "cycle=" in ambiguous.fields["hint"]
    finally:
        os.chdir(cwd)


def test_evidence_record_unique_cycle_outside_current(
    workspace_root: Path, governor_ctx, executor_ctx
) -> None:
    project_dir = _setup_with_task(workspace_root, governor_ctx, executor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        cycle.create_cycle(name="Empty second", ctx=governor_ctx)
        cycle.create_cycle(name="Empty third", ctx=governor_ctx)
        result = evidence.record_evidence(
            task_id="T-001", kind="note", payload="unique fallback", ctx=executor_ctx
        )
        assert result.profile == "OUT-WORK", result.to_text()
        assert result.fields["cycle"] == "CYCLE-01"
    finally:
        os.chdir(cwd)
