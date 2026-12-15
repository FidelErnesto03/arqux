"""Native Windows portability guards.

These tests run on every platform. On POSIX they simulate the Windows locking
primitive (msvcrt) and the absence of fcntl; on Windows CI they exercise the
real msvcrt backend through the same public API.
"""

from __future__ import annotations

import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1]
SRC = PACKAGE / "src"
POSIX_ONLY_MODULES = {
    "fcntl", "termios", "tty", "pty", "pwd", "grp", "resource",
    "syslog", "crypt", "spwd", "nis",
}


def _module_level_imports(path: Path) -> list[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[tuple[int, str]] = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.append((node.lineno, alias.name.split(".")[0]))
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.append((node.lineno, node.module.split(".")[0]))
    return found


def test_no_unguarded_posix_only_imports() -> None:
    """POSIX-only stdlib imports are guarded or eliminated at module top level."""
    offenders: list[str] = []
    for path in (SRC / "arqux").rglob("*.py"):
        for lineno, module in _module_level_imports(path):
            if module in POSIX_ONLY_MODULES:
                rel = path.relative_to(SRC)
                offenders.append(f"{rel}:{lineno}: {module}")
    assert offenders == [], (
        "unguarded POSIX-only top-level imports break import on native Windows: "
        + ", ".join(offenders)
    )


def test_core_imports_and_lesson_store_write_without_fcntl(tmp_path: Path) -> None:
    """Simulate module import on a platform that has no fcntl (Windows)."""
    script = """
import sys
sys.modules["fcntl"] = None
from pathlib import Path
from arqux.concurrency import file_lock, _HAS_FCNTL, _HAS_MSVCRT
from arqux.core.learning._lesson import LessonStore

assert _HAS_FCNTL is False, "fcntl should be unavailable in this simulation"
p = Path(sys.argv[1]) / "jarvis.lessons.cortex"
store = LessonStore(p, agent="jarvis")
store.append_lesson(context="windows", pattern="no fcntl import")
assert "LNG:" in p.read_text(encoding="utf-8")
assert store.import_from_brain

with file_lock(Path(sys.argv[1]) / "x.lock") as fh:
    assert (fh is not None) == _HAS_MSVCRT, "OS-backed lock yields a handle; pure fallback yields None"
print("OK")
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC) + os.pathsep + env.get("PYTHONPATH", "")
    proc = subprocess.run(
        [sys.executable, "-c", script, str(tmp_path)],
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, proc.stderr
    assert "OK" in proc.stdout


class _FakeMsvcrt:
    LK_UNLCK = 0
    LK_LOCK = 1
    LK_NBLCK = 2
    LK_NBRLCK = 3

    def __init__(self) -> None:
        self.held = False
        self.calls: list[tuple[int, int, int]] = []

    def locking(self, fd: int, mode: int, nbytes: int) -> None:
        offset = os.lseek(fd, 0, os.SEEK_CUR)
        size = os.fstat(fd).st_size
        self.calls.append((mode, nbytes, offset))
        if offset + nbytes > size:
            raise OSError("lock range exceeds file size")
        if mode == self.LK_NBLCK:
            if self.held:
                raise OSError("lock already held")
            self.held = True
        elif mode == self.LK_UNLCK:
            self.held = False


def _use_fake_windows_backend(monkeypatch: pytest.MonkeyPatch) -> _FakeMsvcrt:
    from arqux import concurrency

    fake = _FakeMsvcrt()
    monkeypatch.setattr(concurrency, "_HAS_FCNTL", False)
    monkeypatch.setattr(concurrency, "_HAS_MSVCRT", True)
    monkeypatch.setattr(concurrency, "msvcrt", fake, raising=False)
    return fake


def test_windows_lock_backend_acquires_and_releases(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from arqux.concurrency import file_lock

    fake = _use_fake_windows_backend(monkeypatch)
    lock_file = tmp_path / "win.lock"
    with file_lock(lock_file) as fh:
        assert fh is not None
        assert fake.held is True
        assert lock_file.stat().st_size >= 1
    assert fake.held is False
    assert fake.calls == [
        (fake.LK_NBLCK, 1, 0),
        (fake.LK_UNLCK, 1, 0),
    ]


def test_windows_lock_backend_timeout(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from arqux.concurrency import file_lock

    _use_fake_windows_backend(monkeypatch)
    lock_file = tmp_path / "win-timeout.lock"
    with file_lock(lock_file), pytest.raises(TimeoutError), file_lock(
        lock_file, timeout=0.02, poll_interval=0.005
    ):
        pass


def test_vault_roundtrip_and_windows_mode_skip(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from arqux import vault

    secret = tmp_path / "secret.bin"
    vault._secure_write(secret, b"data")
    assert vault._secure_read(secret) == b"data"

    # Native Windows has no POSIX permission bits: the 0644 check is skipped.
    secret.chmod(0o644)
    monkeypatch.setattr(vault, "_IS_POSIX", False)
    assert vault._secure_read(secret) == b"data"
    vault._secure_write(tmp_path / "other.bin", b"x")


def test_pid_alive_current_process() -> None:
    from arqux.serve_ui import _pid_alive

    assert _pid_alive(os.getpid()) is True
    assert _pid_alive(2_000_000_000) is False


def test_cortex_integrity_uses_canonical_lf(tmp_path: Path) -> None:
    """Sealed writes emit LF bytes and verify survives a CRLF copy."""
    from arqux.security import secure_write_cortex, verify_cortex

    sealed = tmp_path / "sealed.cortex"
    secure_write_cortex(sealed, "$0: test\nbody line\n")
    assert verify_cortex(sealed) is True
    assert b"\r\n" not in sealed.read_bytes()

    # A CRLF copy (Windows editor/checkout) still verifies via LF canonicalization.
    crlf = tmp_path / "crlf.cortex"
    crlf.write_bytes(sealed.read_bytes().replace(b"\n", b"\r\n"))
    assert verify_cortex(crlf) is True


def test_vault_without_fchmod_and_geteuid(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from arqux import vault

    monkeypatch.delattr(vault.os, "fchmod", raising=False)
    monkeypatch.delattr(vault.os, "geteuid", raising=False)
    assert vault._current_uid() == 0
    target = tmp_path / "no-fchmod.bin"
    vault._secure_write(target, b"payload")
    assert target.read_bytes() == b"payload"
