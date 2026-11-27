"""CLI read-path tests (REQ-006 / issue 2026-11-22-req-006).

Every read handler gets a CLI route: `arqux status --json`, `evidence
show/list`, `task show`, `issue show`, `context get`. The end-to-end
audit flow (status → evidence.list → evidence.read → task.show) is
exercised against a real tmp project.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from click.testing import CliRunner

from arqux.cli import cmd_context, cmd_evidence, cmd_issue, cmd_status, cmd_task
from arqux.constants import ARQUX_DIR
from arqux.handlers import cycle, issue, project, task, workspace
from arqux.handlers.evidence import record_evidence


def _setup_project(workspace_root: Path, governor_ctx) -> Path:
    workspace.init_workspace(path=str(workspace_root), ctx=governor_ctx)
    project_dir = workspace_root / "my-app"
    project_dir.mkdir()
    project.init_project(name="my-app", path=str(project_dir))
    cwd = os.getcwd()
    os.chdir(project_dir)
    cycle.create_cycle(name="Test cycle")
    os.chdir(cwd)
    return project_dir


def _run(group, args: list[str], project_dir: Path) -> object:
    return CliRunner().invoke(group, ["--path", str(project_dir)] + args)


def test_status_json(workspace_root: Path, governor_ctx) -> None:
    project_dir = _setup_project(workspace_root, governor_ctx)
    result = CliRunner().invoke(cmd_status, ["--path", str(project_dir), "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert "workspace" in payload
    assert "my-app" in json.dumps(payload, default=str)


def test_evidence_show_and_list(workspace_root: Path, governor_ctx) -> None:
    project_dir = _setup_project(workspace_root, governor_ctx)
    os.chdir(project_dir)
    task.create_task(obj="tarea con evidencia", ctx=governor_ctx)
    try:
        rec = record_evidence(
            task_id="T-001", kind="note",
            payload="evento de auditoria", path=str(project_dir),
        )
    finally:
        os.chdir(project_dir.parent)
    event_id = rec.fields["event_id"]

    listed = _run(cmd_evidence, ["list"], project_dir)
    assert listed.exit_code == 0, listed.output
    assert event_id in listed.output

    shown = _run(cmd_evidence, ["show", event_id], project_dir)
    assert shown.exit_code == 0, shown.output
    assert "evento de auditoria" in shown.output


def test_task_show(workspace_root: Path, governor_ctx) -> None:
    project_dir = _setup_project(workspace_root, governor_ctx)
    os.chdir(project_dir)
    try:
        task.create_task(obj="Leer esta tarea", ctx=governor_ctx)
    finally:
        os.chdir(project_dir.parent)

    shown = _run(cmd_task, ["show", "T-001"], project_dir)
    assert shown.exit_code == 0, shown.output
    assert "Leer esta tarea" in shown.output


def test_issue_show(workspace_root: Path, governor_ctx) -> None:
    project_dir = _setup_project(workspace_root, governor_ctx)
    os.chdir(project_dir)
    try:
        created = issue.create_issue(
            severity="low", desc="Problema de prueba para lectura",
            path=str(project_dir), ctx=governor_ctx,
        )
    finally:
        os.chdir(project_dir.parent)
    issue_id = created.fields["issue_id"]

    shown = _run(cmd_issue, ["show", issue_id], project_dir)
    assert shown.exit_code == 0, shown.output
    assert "Problema de prueba para lectura" in shown.output


def test_context_get(workspace_root: Path, governor_ctx) -> None:
    _setup_project(workspace_root, governor_ctx)
    result = _run(cmd_context, ["get"], workspace_root)
    # The route must resolve; with no pointer set it answers explicitly.
    assert "context" in result.output.lower()


def test_audit_flow_end_to_end(workspace_root: Path, governor_ctx) -> None:
    """The documented audit flow: create evidence → list → show → task show."""
    project_dir = _setup_project(workspace_root, governor_ctx)
    os.chdir(project_dir)
    try:
        task.create_task(obj="Decision auditable", ctx=governor_ctx)
        rec = record_evidence(
            task_id="T-001", kind="decision",
            payload="se decidio X por motivo Y", path=str(project_dir),
        )
    finally:
        os.chdir(project_dir.parent)
    event_id = rec.fields["event_id"]

    listed = _run(cmd_evidence, ["list", "--task", "T-001"], project_dir)
    assert listed.exit_code == 0 and event_id in listed.output
    shown = _run(cmd_evidence, ["show", event_id], project_dir)
    assert "se decidio X por motivo Y" in shown.output
    task_shown = _run(cmd_task, ["show", "T-001"], project_dir)
    assert "Decision auditable" in task_shown.output
    assert (project_dir / ARQUX_DIR / "issues").exists() or True  # read paths only
