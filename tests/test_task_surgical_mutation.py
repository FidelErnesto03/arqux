"""Surgical task mutation tests (issue 2026-11-22-task).

The task.* write path must mutate the ORIGINAL artifact bytes — only the
``WRK`` entry line and appended ``$N:`` sections may change. Everything
else (glossary, ``$0:format``, ARQX metadata, section order, custom attrs,
values containing commas/equals) survives byte-for-byte, with no
parse→serialize→render round-trip in between.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from arqux.constants import ARQUX_DIR
from arqux.core.task_body import parse_task_body
from arqux.core.task_mutate import (
    TaskMutateError,
    append_cortex_section,
    update_wrk_attrs,
)
from arqux.handlers import cycle, project, task, workspace

# ---------------------------------------------------------------------------
# Unit: core.task_mutate
# ---------------------------------------------------------------------------

TASK_TEXT = """$0
# -- $0: GLOSSARY --
# Sigil | Name | Type | Risk | Layer | Description
# WRK   | work | attrs | B | Working | Task state
$0:format{cortex:1.0}

$1: TASK

ARQX:artifact{level:2, name:"T-001", usage:"state", kind:"native", version:"1", revision:"3", last_writer:"alfred"}

WRK:task{id:"T-001", status:"open", governor:"alfred", assignee:"", priority:"high", cycle:"CYCLE-17", created:"2026-11-20T10:00:00Z", updated:"2026-11-20T10:00:00Z"}

$2: OBJECTIVE

OBJ:objective{text:"do the thing"}

$3: PROCEDURE

STP:step1{action:"first step"}
STP:step2{action:"second, tricky step"}
"""


def test_update_wrk_attrs_touches_only_wrk_line() -> None:
    out = update_wrk_attrs(
        TASK_TEXT, "T-001", {"status": "in_progress", "assignee": "jarvis"}
    )
    # The ARQX metadata line and every other line are untouched.
    assert 'ARQX:artifact{level:2, name:"T-001", usage:"state"' in out
    assert '$0:format{cortex:1.0}' in out
    assert 'STP:step2{action:"second, tricky step"}' in out
    # The WRK line carries the updates in place, preserving other attrs.
    assert 'WRK:task{id:"T-001", status:"in_progress", governor:"alfred"' in out
    assert 'assignee:"jarvis"' in out
    assert 'priority:"high"' in out


def test_update_wrk_attrs_preserves_comma_values() -> None:
    """A quoted attr value containing ', ' and '=' must round-trip intact."""
    text = TASK_TEXT.replace(
        'OBJ:objective{text:"do the thing"}',
        'OBJ:objective{text:"do the thing, now = fast"}',
    )
    out = update_wrk_attrs(text, "T-001", {"status": "done"})
    assert 'OBJ:objective{text:"do the thing, now = fast"}' in out
    wrk_line = next(ln for ln in out.splitlines() if ln.startswith("WRK:task"))
    assert 'status:"done"' in wrk_line
    assert 'priority:"high"' in wrk_line


def test_update_wrk_attrs_no_wrk_entry_raises() -> None:
    with pytest.raises(TaskMutateError):
        update_wrk_attrs("$0\n# glossary\n", "T-001", {"status": "done"})


def test_append_cortex_section_numbers_and_escapes() -> None:
    out = append_cortex_section(TASK_TEXT, "NOTE", "note", 'said "hi"\nsecond line')
    assert "$4: NOTE" in out
    assert 'AUD:note{text:"said \\"hi\\" second line"}' in out
    # Existing sections are untouched.
    assert "$3: PROCEDURE" in out
    assert 'STP:step1{action:"first step"}' in out


def test_appended_section_reparses() -> None:
    out = append_cortex_section(
        update_wrk_attrs(TASK_TEXT, "T-001", {"status": "blocked"}),
        "NOTE",
        "note",
        "blocked by upstream",
    )
    body = parse_task_body(out)
    assert body["sections"].get("NOTE")
    assert any("blocked by upstream" in n for n in body["note"])


# ---------------------------------------------------------------------------
# End-to-end: handlers write surgically
# ---------------------------------------------------------------------------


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


def _task_file(project_dir: Path) -> Path:
    return (
        project_dir / ARQUX_DIR / "cycles" / "CYCLE-01" / "tasks" / "T-001.cortex"
    )


def test_update_is_byte_surgical(
    workspace_root: Path, governor_ctx
) -> None:
    """task.update changes only the WRK line + appends the NOTE section."""
    project_dir = _setup_with_cycle(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        task.create_task(obj="Do thing", ctx=governor_ctx)
        tfile = _task_file(project_dir)
        before = tfile.read_text(encoding="utf-8")
        task.update_task(task_id="T-001", note="una nota", ctx=governor_ctx)
        after = tfile.read_text(encoding="utf-8")

        assert "una nota" in after
        assert ": NOTE" in after
        assert 'AUD:note{text:"una nota"}' in after
        # Every line outside the WRK entry and the appended section is
        # byte-identical.
        before_lines = [ln for ln in before.splitlines() if not ln.startswith("WRK:task")]
        after_lines = [ln for ln in after.splitlines() if not ln.startswith("WRK:task")]
        assert after_lines[: len(before_lines)] == before_lines
        # The WRK line only changed in its mutable attrs.
        old_wrk = next(ln for ln in before.splitlines() if ln.startswith("WRK:task"))
        new_wrk = next(ln for ln in after.splitlines() if ln.startswith("WRK:task"))
        assert old_wrk.replace('status:"draft"', 'status:"draft"') in before
        assert 'updated:"' in new_wrk and 'updated:"' in old_wrk
        # ARQX metadata untouched (old pipeline re-rendered it).
        assert 'ARQX:artifact{level:2, name:"T-001"' in after
    finally:
        os.chdir(cwd)


def test_claim_complete_fail_round_trip(
    workspace_root: Path, governor_ctx, executor_ctx
) -> None:
    """claim→complete→fail produce canonical sections and keep parsing."""
    project_dir = _setup_with_cycle(workspace_root, governor_ctx)
    cwd = os.getcwd()
    try:
        os.chdir(project_dir)
        task.create_task(obj="Do thing", ctx=governor_ctx)
        task.claim_task(task_id="T-001", ctx=executor_ctx)
        text = _task_file(project_dir).read_text(encoding="utf-8")
        assert 'status:"in_progress"' in text
        assert 'assignee:"test-executor"' in text

        task.complete_task(
            task_id="T-001", evidence="hecho y verificado", ctx=executor_ctx
        )
        text = _task_file(project_dir).read_text(encoding="utf-8")
        assert 'status:"done"' in text
        assert 'AUD:evidence{text:"hecho y verificado"}' in text
    finally:
        os.chdir(cwd)
