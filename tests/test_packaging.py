"""Tests for arqux packaging — workflows library retirement (2026-11-20).

Validates that:
- the workflows skill and subdirectory are NOT shipped in package-data
- arqux init does NOT copy a workflows directory into new workspaces

Historical copy lives outside the package in
``archive/hygiene-20261120/workflows-skill/``.
"""

from __future__ import annotations

import importlib.resources
import subprocess
import sys
import tempfile
from pathlib import Path


class TestWorkflowsArchived:
    """The dormant workflows library must not ship with the package."""

    def test_workflows_skill_not_in_package(self) -> None:
        files = importlib.resources.files("arqux")
        assert not files.joinpath("skills/workflows.skill.md").is_file(), (
            "workflows.skill.md must not be packaged (archived 2026-11-20)"
        )

    def test_workflows_dir_not_in_package(self) -> None:
        files = importlib.resources.files("arqux")
        assert not files.joinpath("skills/workflows").is_dir(), (
            "skills/workflows/ must not be packaged (archived 2026-11-20)"
        )


class TestInitDoesNotCopyWorkflows:
    """workspace.init must no longer install the archived workflows library."""

    def test_init_does_not_create_workflows(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = subprocess.run(
                [sys.executable, "-m", "arqux", "call", "workspace.init", f"path={tmpdir}"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            assert result.returncode == 0, f"workspace.init failed: {result.stderr}"
            workflows_dst = Path(tmpdir) / ".arqux" / "skills" / "workflows"
            assert not workflows_dst.exists(), (
                "workspace.init must not install the archived workflows library"
            )
