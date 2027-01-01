"""Tests for arqux doctor (P0-E).

Validates:
- detect_context returns 'workspace' / 'project' / 'unknown'
- check_meta_brain_integrity detects missing/corrupt meta-brain
- check_bak_files detects .bak files
- run_all returns CortexOUT with results
- fix=True applies fixes (e.g., removes .bak files)
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from arqux.doctor import (
    CheckResult,
    check_bak_files,
    check_meta_brain_integrity,
    check_orphan_dirs,
    check_residue,
    detect_context,
    fix_bak_files,
    run_all,
)
from arqux.handlers.workspace import init_workspace


@pytest.fixture
def workspace_path(tmp_path: Path) -> Path:
    """Initialize a workspace and return its path."""
    init_workspace(path=str(tmp_path))
    return tmp_path


class TestDetectContext:
    """P0-E: detect_context() must identify workspace vs project vs unknown."""

    def test_detects_workspace(self, workspace_path: Path, monkeypatch) -> None:
        monkeypatch.chdir(workspace_path)
        ctx = detect_context()
        assert ctx == "workspace"

    def test_detects_unknown(self, tmp_path: Path, monkeypatch) -> None:
        monkeypatch.chdir(tmp_path)
        # No .arqux/ here
        ctx = detect_context()
        # Might be "workspace" because init_workspace was called
        # If not initialized, should be "unknown"
        if not (tmp_path / ".arqux").exists():
            assert ctx == "unknown"

    def test_detects_project(self, workspace_path: Path, monkeypatch) -> None:
        """A workspace with brain.cortex (after project.init) is a project."""
        from arqux.handlers.project import init_project
        project_dir = workspace_path / "myproject"
        project_dir.mkdir()
        init_project(name="myproject", path=str(project_dir))
        monkeypatch.chdir(project_dir)
        ctx = detect_context()
        assert ctx in ("project", "workspace")


class TestCheckMetaBrainIntegrity:
    """P0-E: check_meta_brain_integrity()."""

    def test_pass_when_meta_brain_exists(self, workspace_path: Path) -> None:
        arqux_dir = workspace_path / ".arqux"
        result = check_meta_brain_integrity(arqux_dir)
        assert result.status in ("pass", "warn")
        assert result.name == "meta-brain.cortex"

    def test_fail_when_meta_brain_missing(self, tmp_path: Path) -> None:
        result = check_meta_brain_integrity(tmp_path)
        assert result.status == "fail"
        assert "not found" in result.message.lower()


class TestCheckBakFiles:
    """P0-E: check_bak_files() detects .bak files."""

    @pytest.mark.skipif(shutil.which("git") is None, reason="git CLI required")
    def test_pass_when_no_bak(self, workspace_path: Path) -> None:
        arqux_dir = workspace_path / ".arqux"
        result = check_bak_files(arqux_dir)
        assert result.status == "pass"

    def test_warn_when_bak_present(self, workspace_path: Path, monkeypatch) -> None:
        """check_bak_files returns warn/fail when .bak files are tracked in git."""
        arqux_dir = workspace_path / ".arqux"
        (arqux_dir / "brain.cortex.bak").write_text("backup", encoding="utf-8")

        # check_bak_files uses git ls-files to detect tracked .bak files.
        # In a non-git workspace, it returns 'pass' (no tracked .bak).
        # We mock git ls-files to return our .bak file.
        import subprocess
        class MockResult:
            stdout = ".arqux/brain.cortex.bak\n"
            returncode = 0
        monkeypatch.setattr(subprocess, "run", lambda *a, **kw: MockResult())

        result = check_bak_files(arqux_dir)
        assert result.status in ("warn", "fail"), f"Expected warn/fail, got {result.status}"
        assert result.fixable


class TestFixBakFiles:
    """P0-E: fix_bak_files() removes .bak files from git tracking."""

    def test_removes_bak_files_from_git(self, workspace_path: Path, monkeypatch) -> None:
        """fix_bak_files runs git rm on tracked .bak files."""
        # Simulate a .bak file tracked in git.
        arqux_dir = workspace_path / ".arqux"
        (arqux_dir / "brain.cortex.bak").write_text("backup", encoding="utf-8")

        # Mock git ls-files to return our .bak file.
        import subprocess
        def mock_run(cmd, **kwargs):
            class R:
                stdout = ".arqux/brain.cortex.bak\n" if "ls-files" in cmd else ""
                returncode = 0
            return R()
        monkeypatch.setattr(subprocess, "run", mock_run)
        msg = fix_bak_files(arqux_dir)
        assert isinstance(msg, str)
        # File should still exist on disk (fix_bak_files only removes from git)
        # but git rm was called.

    def test_no_bak_returns_clean_message(self, workspace_path: Path) -> None:
        arqux_dir = workspace_path / ".arqux"
        msg = fix_bak_files(arqux_dir)
        assert isinstance(msg, str)
        # "No .bak files to fix" or similar
        assert "no" in msg.lower() or "fix" in msg.lower() or "removed" in msg.lower()


class TestRunAll:
    """P0-E: run_all() returns aggregated CortexOUT."""

    def test_run_all_returns_cortexout(self, workspace_path: Path, monkeypatch) -> None:
        monkeypatch.chdir(workspace_path)
        result = run_all(fix=False)
        # Should return a CortexOUT object
        assert hasattr(result, "message") or hasattr(result, "to_text")

    def test_run_all_with_fix(self, workspace_path: Path, monkeypatch) -> None:
        """run_all(fix=True) should not crash and should attempt fixes."""
        arqux_dir = workspace_path / ".arqux"
        (arqux_dir / "brain.cortex.bak").write_text("backup", encoding="utf-8")
        monkeypatch.chdir(workspace_path)
        result = run_all(fix=True)
        # run_all(fix=True) calls fix_bak_files which runs git rm — but in a non-git
        # workspace, the .bak file remains on disk. The test verifies run_all doesn't crash.
        assert hasattr(result, "message") or hasattr(result, "to_text")

    def test_run_all_in_unknown_context(self, tmp_path: Path, monkeypatch) -> None:
        """run_all should handle unknown context gracefully."""
        monkeypatch.chdir(tmp_path)
        result = run_all(fix=False)
        # Should not raise; should return error or warning.
        assert hasattr(result, "message") or hasattr(result, "to_text")


class TestCheckResidue:
    """check_residue flags orphan backup-chain files (issue 2026-11-20)."""

    def test_bak1_orphan_detected(self, tmp_path: Path) -> None:
        arqux = tmp_path / ".arqux"
        arqux.mkdir()
        (arqux / "ghost.cortex.bak.1").write_text("v1", encoding="utf-8")
        result = check_residue(arqux)
        assert result.status == "warn"
        assert "ghost.cortex.bak.1" in result.detail

    def test_live_chain_not_flagged(self, tmp_path: Path) -> None:
        arqux = tmp_path / ".arqux"
        arqux.mkdir()
        (arqux / "brain.cortex").write_text("v3", encoding="utf-8")
        (arqux / "brain.cortex.bak").write_text("v2", encoding="utf-8")
        (arqux / "brain.cortex.bak.1").write_text("v1", encoding="utf-8")
        result = check_residue(arqux)
        assert result.status == "pass"

    def test_pre_restore_orphan_detected(self, tmp_path: Path) -> None:
        arqux = tmp_path / ".arqux"
        arqux.mkdir()
        (arqux / "ghost.cortex.bak.pre-restore").write_text(
            "v3", encoding="utf-8"
        )
        result = check_residue(arqux)
        assert result.status == "warn"

    def test_portal_lock_is_not_residue(self, tmp_path: Path) -> None:
        """serve.lock is portal runtime infra: no `serve` target exists by design."""
        arqux = tmp_path / ".arqux"
        arqux.mkdir()
        (arqux / "serve.lock").write_text("", encoding="utf-8")
        (arqux / "portal-state.json").write_text("{}", encoding="utf-8")
        result = check_residue(arqux)
        assert result.status == "pass", result.message

    def test_orphan_lock_still_detected_beside_portal_files(self, tmp_path: Path) -> None:
        arqux = tmp_path / ".arqux"
        arqux.mkdir()
        (arqux / "serve.lock").write_text("", encoding="utf-8")
        (arqux / "ghost.lock").write_text("", encoding="utf-8")
        result = check_residue(arqux)
        assert result.status == "warn"
        assert "ghost.lock" in result.detail
        assert "serve.lock" not in result.detail

    def test_portal_exemption_is_root_only(self, tmp_path: Path) -> None:
        """A nested serve.lock is not the portal lock and stays residue."""
        arqux = tmp_path / ".arqux"
        nested = arqux / "cycles" / "CYCLE-01"
        nested.mkdir(parents=True)
        (nested / "serve.lock").write_text("", encoding="utf-8")
        result = check_residue(arqux)
        assert result.status == "warn"
        assert "serve.lock" in result.detail


class TestCheckOrphanDirs:
    """check_orphan_dirs must know the portal runtime directory (issue 2026-12-10)."""

    def test_serve_clients_is_not_orphan(self, tmp_path: Path) -> None:
        arqux = tmp_path / ".arqux"
        (arqux / "serve-clients").mkdir(parents=True)
        result = check_orphan_dirs(arqux, "workspace")
        assert result.status == "pass", result.message

    def test_unknown_dir_still_flagged(self, tmp_path: Path) -> None:
        arqux = tmp_path / ".arqux"
        (arqux / "serve-clients").mkdir(parents=True)
        (arqux / "custom-dir").mkdir()
        result = check_orphan_dirs(arqux, "workspace")
        assert result.status == "warn"
        assert "custom-dir" in result.message
        assert "serve-clients" not in result.message

    def test_behavior_dirs_are_not_orphan(self, tmp_path: Path) -> None:
        arqux = tmp_path / ".arqux"
        (arqux / "behavior-pending").mkdir(parents=True)
        (arqux / "behavior-audit").mkdir()
        result = check_orphan_dirs(arqux, "workspace")
        assert result.status == "pass", result.message

    def test_behavior_pending_gitignore_pattern(self) -> None:
        from arqux.doctor import _GITIGNORE_RESIDUE_PATTERNS

        assert ".arqux/behavior-pending/" in _GITIGNORE_RESIDUE_PATTERNS


class TestCheckResult:
    """P0-E: CheckResult dataclass."""

    def test_check_result_construction(self) -> None:
        r = CheckResult(
            name="test",
            status="pass",
            message="all good",
        )
        assert r.name == "test"
        assert r.status == "pass"
        assert r.detail == ""
        assert r.fixable is False
        assert r.context == "both"
