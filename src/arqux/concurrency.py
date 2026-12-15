"""
arqux.concurrency — File locking primitives (NEW in v0.4.0).

Solves ALTO-2 (race condition in ID generation) detected in the
v2.0 experimental benchmark.

Provides:
    - `file_lock()` context manager using OS-native file locking.
    - `next_blueprint_id_safe()` — race-free blueprint ID generation.
    - `next_task_id_safe()` — race-free task ID generation.
    - `next_cycle_id_safe()` — race-free cycle ID generation.

Design:
    - POSIX: `fcntl.flock(LOCK_EX)` on a sidecar `.lock` file.
    - Windows: `msvcrt.locking(LK_NBLCK/LK_UNLCK)` on the sidecar `.lock` file,
      giving real cross-process locking on native Windows.
    - Last-resort fallback: `threading.Lock()` (in-process only) only when
      neither OS locking primitive is available.
    - Lock files live at `<dir>/.<name>.lock` (hidden, gitignored).
    - Context manager ensures lock release even on exceptions.
"""

from __future__ import annotations

import re
import threading
import time
from collections.abc import Generator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import IO

# --- Platform detection ----------------------------------------------------

try:
    import fcntl
    _HAS_FCNTL = True
except ImportError:
    _HAS_FCNTL = False

try:
    import msvcrt
    _HAS_MSVCRT = True
except ImportError:
    _HAS_MSVCRT = False

# Fallback per-thread locks when no OS-level locking primitive is available.
_THREAD_LOCKS: dict[str, threading.Lock] = {}
_THREAD_LOCKS_GUARD = threading.Lock()


@contextmanager
def _posix_file_lock(
    lock_path: Path,
    *,
    timeout: float,
    poll_interval: float,
) -> Generator[IO[bytes], None, None]:
    """Cross-process lock via fcntl.flock on the sidecar file."""
    fh = lock_path.open("a+b")
    deadline = time.monotonic() + timeout
    while True:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except (BlockingIOError, OSError):
            if time.monotonic() >= deadline:
                fh.close()
                raise TimeoutError(
                    f"could not acquire lock {lock_path} within {timeout}s"
                )
            time.sleep(poll_interval)
    try:
        yield fh
    finally:
        with suppress(OSError):
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        fh.close()


@contextmanager
def _windows_file_lock(
    lock_path: Path,
    *,
    timeout: float,
    poll_interval: float,
) -> Generator[IO[bytes], None, None]:
    """Cross-process lock via msvcrt.locking on the sidecar file.

    ``msvcrt.locking`` locks ``nbytes`` starting at the current file offset
    and requires a non-empty range, so the sidecar is seeded with one byte and
    every lock/unlock call re-seeks to offset 0.
    """
    fh = lock_path.open("a+b")
    fh.seek(0, 2)
    if fh.tell() == 0:
        fh.write(b"\0")
        fh.flush()
    deadline = time.monotonic() + timeout
    while True:
        fh.seek(0)
        try:
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            break
        except OSError:
            if time.monotonic() >= deadline:
                fh.close()
                raise TimeoutError(
                    f"could not acquire lock {lock_path} within {timeout}s"
                )
            time.sleep(poll_interval)
    try:
        yield fh
    finally:
        with suppress(OSError):
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        fh.close()


@contextmanager
def file_lock(
    lock_path: Path | str,
    *,
    timeout: float = 10.0,
    poll_interval: float = 0.05,
) -> Generator[IO[bytes] | None, None, None]:
    """Acquire an exclusive file lock.

    On POSIX uses ``fcntl.flock``; on Windows uses ``msvcrt.locking``. Both
    operate on a sidecar lock file, so the protected artifact is not touched.
    Falls back to a per-thread lock only when neither OS primitive exists.

    Args:
        lock_path: Path to the lock file (created if it doesn't exist).
        timeout: Maximum seconds to wait for the lock.
        poll_interval: Sleep duration between lock attempts.

    Yields:
        File handle (POSIX/Windows) or None (last-resort thread fallback).

    Raises:
        TimeoutError: If lock cannot be acquired within `timeout` seconds.
    """
    lock_path = Path(lock_path)
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    # Per-thread lock key (for fallback mode and to avoid re-entrancy issues).
    lock_key = str(lock_path.resolve())

    if _HAS_FCNTL:
        with _posix_file_lock(lock_path, timeout=timeout, poll_interval=poll_interval) as fh:
            yield fh
    elif _HAS_MSVCRT:
        with _windows_file_lock(lock_path, timeout=timeout, poll_interval=poll_interval) as fh:
            yield fh
    else:
        # Fallback: threading.Lock (in-process only).
        with _THREAD_LOCKS_GUARD:
            if lock_key not in _THREAD_LOCKS:
                _THREAD_LOCKS[lock_key] = threading.Lock()
            tlock = _THREAD_LOCKS[lock_key]

        acquired = tlock.acquire(timeout=timeout)
        if not acquired:
            raise TimeoutError(
                f"could not acquire thread lock {lock_path} within {timeout}s"
            )
        try:
            yield None
        finally:
            tlock.release()


_RELOCKS: dict[str, threading.RLock] = {}
_RELOCKS_GUARD = threading.Lock()
_RELOCAL = threading.local()


@contextmanager
def reentrant_file_lock(
    lock_path: Path | str,
    *,
    timeout: float = 10.0,
) -> Generator[None, None, None]:
    """Exclusive lock that may be re-entered by the same thread.

    Every read-modify-write of a .cortex file goes through this: the parser
    reads the whole file, the mutation applies in memory, and the writer
    replaces the file. An atomic *replace* is not exclusion — two processes
    that both read the old text and then both write lose one of the two
    writes, silently, with no error anywhere.

    Reentrancy is required because legitimate callers nest: opening a session
    takes the brain lock and then performs several CORTEX operations, each of
    which takes it again. A plain second ``flock`` on a new descriptor would
    deadlock against the one the same thread already holds.
    """
    path = Path(lock_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    key = str(path.resolve())
    with _RELOCKS_GUARD:
        rlock = _RELOCKS.setdefault(key, threading.RLock())
    if not rlock.acquire(timeout=timeout):
        raise TimeoutError(f"could not acquire lock {path} within {timeout}s")
    depths = getattr(_RELOCAL, "depths", None)
    if depths is None:
        depths = _RELOCAL.depths = {}
    depth = depths.get(key, 0)
    depths[key] = depth + 1
    try:
        if depth:
            yield
        else:
            with file_lock(path, timeout=timeout):
                yield
    finally:
        depths[key] = depth
        rlock.release()


# --- Race-free ID generators ----------------------------------------------


def next_blueprint_id_safe(bp_dir: Path) -> str:
    """Generate the next blueprint ID (BLP-NNN) with file locking.

    Race-free version of `handlers.blueprint._next_blueprint_id`.
    Two concurrent calls will get different IDs.

    IMPORTANT: This function creates a placeholder file to reserve the ID.
    The caller should overwrite this file with the actual blueprint content.
    Without the placeholder, a second caller could get the same ID after
    we release the lock but before the caller writes the file.

    Args:
        bp_dir: Directory containing BLP-*.md files.

    Returns:
        Next blueprint ID (e.g. "BLP-001").
    """
    bp_dir.mkdir(parents=True, exist_ok=True)
    lock_file = bp_dir / ".blueprints.lock"
    with file_lock(lock_file):
        existing = []
        for f in bp_dir.glob("BLP-*.md"):
            m = re.match(r"BLP-(\d+)\.md", f.name)
            if m:
                existing.append(int(m.group(1)))
        n = max(existing) + 1 if existing else 1
        bp_id = f"BLP-{n:03d}"
        # Create a placeholder file to reserve the ID.
        # This prevents a second caller from getting the same ID even
        # after we release the lock.
        placeholder = bp_dir / f"{bp_id}.md"
        placeholder.write_text(f"<!-- reserved by next_blueprint_id_safe at {__import__('time').time()} -->", encoding="utf-8")
        return bp_id


def next_task_id_safe(project_root: Path, cycle_id: str, tasks_dir_name: str = "tasks") -> str:
    """Generate the next task ID (T-NNN) with file locking.

    Race-free version of `state.next_task_id`.

    IMPORTANT: Creates a placeholder .cortex file to reserve the ID.

    Args:
        project_root: Path to .arqux/ directory.
        cycle_id: Cycle identifier (e.g. "CYCLE-01").
        tasks_dir_name: Subdirectory name for tasks (default: "tasks").

    Returns:
        Next task ID (e.g. "T-001").
    """
    tasks_dir = project_root / "cycles" / cycle_id / tasks_dir_name
    tasks_dir.mkdir(parents=True, exist_ok=True)
    lock_file = tasks_dir / ".tasks.lock"
    with file_lock(lock_file):
        existing = sorted(
            p.stem.replace(".cortex", "")
            for p in tasks_dir.glob("T-*.cortex")
        )
        if not existing:
            n = 1
        else:
            last = existing[-1].removeprefix("T-")
            try:
                n = int(last) + 1
            except ValueError:
                n = len(existing) + 1
        task_id = f"T-{n:03d}"
        # Reserve the ID with a placeholder file.
        placeholder = tasks_dir / f"{task_id}.cortex"
        placeholder.write_text(
            f"# $0 reserved by next_task_id_safe at {__import__('time').time()}\n",
            encoding="utf-8",
        )
        return task_id


def next_cycle_id_safe(project_root: Path) -> str:
    """Generate the next cycle ID (CYCLE-NN) with file locking.

    Race-free version of `state.next_cycle_id`.

    IMPORTANT: Creates a placeholder directory to reserve the ID.

    Args:
        project_root: Path to .arqux/ directory.

    Returns:
        Next cycle ID (e.g. "CYCLE-01").
    """
    cycles_base = project_root / "cycles"
    cycles_base.mkdir(parents=True, exist_ok=True)
    lock_file = cycles_base / ".cycles.lock"
    with file_lock(lock_file):
        numbers = []
        for entry in cycles_base.iterdir():
            if not entry.is_dir():
                continue
            tail = entry.name.removeprefix("CYCLE-")
            if tail.isdigit():
                numbers.append(int(tail))
        n = (max(numbers) + 1) if numbers else 1
        cycle_id = f"CYCLE-{n:02d}"
        # Reserve the ID with a placeholder directory.
        placeholder_dir = cycles_base / cycle_id
        placeholder_dir.mkdir(parents=True, exist_ok=True)
        # Create a MANIFEST.md placeholder so the cycle is "valid".
        (placeholder_dir / "MANIFEST.md").write_text(
            f"---\ncycle_id: \"{cycle_id}\"\nstatus: \"reserved\"\n---\n# Reserved\n",
            encoding="utf-8",
        )
        return cycle_id
