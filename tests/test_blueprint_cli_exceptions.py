"""Blueprint exception-path CLI tests (REQ-010).

The four non-happy transitions (fail, block_for_architect, re_delegate,
cancel) are reachable through `arqux blueprint <sub> k=v...` and leave
their reason/evidence in the artifact.
"""

from __future__ import annotations

import os
from pathlib import Path

from click.testing import CliRunner

from arqux.cli import main
from arqux.constants import ARQUX_DIR
from arqux.handlers import cycle as cycle_handlers
from arqux.handlers import project as project_handlers
from arqux.handlers import workspace as workspace_handlers


def _setup(workspace_root: Path, governor_ctx) -> Path:
    workspace_handlers.init_workspace(path=str(workspace_root), ctx=governor_ctx)
    project_dir = workspace_root / "bp-app"
    project_dir.mkdir()
    project_handlers.init_project(name="bp-app", path=str(project_dir))
    cwd = os.getcwd()
    os.chdir(project_dir)
    cycle_handlers.create_cycle(name="bp cycle")
    os.chdir(cwd)
    return project_dir


def _bp_dir(project_dir: Path) -> Path:
    return project_dir / ARQUX_DIR / "cycles" / "CYCLE-01" / "blueprints"


def _create_bp(project_dir: Path, bp_id: str = "BLP-001") -> None:
    bp_dir = _bp_dir(project_dir)
    bp_dir.mkdir(parents=True, exist_ok=True)
    (bp_dir / f"{bp_id}.md").write_text(
        "---\ncycle_id: \"CYCLE-01\"\nstatus: \"in_progress\"\n---\n"
        f"# BLP {bp_id}\n",
        encoding="utf-8",
    )


def _run(project_dir: Path, args: list[str]) -> object:
    # The blueprint passthrough forwards k=v pairs to the handler — the
    # project root travels as a k=v arg, not a click flag.
    return CliRunner().invoke(
        main, ["blueprint"] + args + [f"path={project_dir}"]
    )


def test_fail_and_re_delegate_round_trip(workspace_root: Path, governor_ctx) -> None:
    project_dir = _setup(workspace_root, governor_ctx)
    _create_bp(project_dir)

    result = _run(project_dir, ["fail", "bp_id=BLP-001", "reason=obstaculo externo"])
    assert result.exit_code == 0, result.output
    text = (_bp_dir(project_dir) / "BLP-001.md").read_text(encoding="utf-8")
    assert "blocked" in text
    assert "obstaculo externo" in text

    result = _run(project_dir, ["re-delegate", "bp_id=BLP-001"])
    assert result.exit_code == 0, result.output
    text = (_bp_dir(project_dir) / "BLP-001.md").read_text(encoding="utf-8")
    assert "in_progress" in text


def test_cancel_records_reason(workspace_root: Path, governor_ctx) -> None:
    project_dir = _setup(workspace_root, governor_ctx)
    _create_bp(project_dir)

    result = _run(project_dir, ["cancel", "bp_id=BLP-001", "reason=ya no aplica"])
    assert result.exit_code == 0, result.output
    text = (_bp_dir(project_dir) / "BLP-001.md").read_text(encoding="utf-8")
    assert "cancelled" in text
    assert "ya no aplica" in text


def test_block_for_architect(workspace_root: Path, governor_ctx) -> None:
    project_dir = _setup(workspace_root, governor_ctx)
    _create_bp(project_dir)

    result = _run(project_dir, ["block-for-architect", "bp_id=BLP-001"])
    assert result.exit_code == 0, result.output
