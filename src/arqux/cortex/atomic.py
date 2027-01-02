"""BLP-003: Atomic file writing for ArqUX CORTEX files.

Replaces cortex.crud.transactions.atomic_write_cortex() with a pure
ArqUX implementation that uses write_cortex_from_json() for serialization.

No dependency on CODEC-CORTEX (``cortex.core`` or ``codec_cortex``).
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import shutil
import tempfile
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path

from ..concurrency import reentrant_file_lock
from .writer import write_cortex_from_json

__all__ = [
    "WriteResult",
    "AtomicWriteError",
    "atomic_write_json",
    "atomic_write_text",
]


@dataclass
class WriteResult:
    """Result of an atomic write operation."""
    path: str
    backup: str | None
    bytes_written: int
    diagnostics: list[dict] = field(default_factory=list)
    dry_run: bool = False


class AtomicWriteError(Exception):
    """Raised when atomic write fails."""
    pass


def atomic_write_json(
    doc: dict,
    path: str,
    *,
    force: bool = False,
    dry_run: bool = False,
    keep_backup: bool = True,
    strict: bool = True,
) -> WriteResult:
    """Atomically write a JSON doc as CORTEX to path.

    1. Serialize *doc* to CORTEX text using :func:`write_cortex_from_json`.
    2. Write to a unique tmp file (via :func:`tempfile.mkstemp`).
    3. Copy original to ``path.bak`` (if *keep_backup* and file exists).
    4. Rename ``tmp`` → *path* (atomic on POSIX).

    No dependency on CODEC-CORTEX for writing.

    Parameters
    ----------
    doc:
        The JSON/dict document model (see :mod:`arqux.cortex.writer`).
    path:
        Target file path.
    force:
        Reserved for future use (overwrite even if content identical).
    dry_run:
        If ``True``, compute the result without touching the filesystem.
    keep_backup:
        If ``True`` (default), copy the pre-existing file to ``path.bak``.

    Returns
    -------
    WriteResult
        Metadata about the write (bytes, backup path, dry_run flag).

    Raises
    ------
    AtomicWriteError
        On any filesystem failure during the write.
    ValueError
        If *doc* is malformed (propagated from :func:`write_cortex_from_json`).
    """
    # Serialize
    text = write_cortex_from_json(doc, strict=strict)
    return atomic_write_text(text, path, dry_run=dry_run, keep_backup=keep_backup)


def _sha256_file(path: str) -> str | None:
    try:
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                digest.update(chunk)
        return digest.hexdigest()
    except OSError:
        return None


_approved: ContextVar[tuple[str, str, str] | None] = ContextVar("behavior_transition",default=None)


@contextlib.contextmanager
def approved_transition(path: Path, before: str, after: str):
    """Internal one-write scope, inaccessible as a handler argument."""
    token = _approved.set((str(path.resolve()),before,after))
    try:
        yield
    finally:
        _approved.reset(token)


def guidance_projection(text: str) -> list[tuple[str, str]]:
    """Agent ``SKL:behavior_`` lines with the section that contains them."""
    section = ""
    result = []
    for line in text.splitlines():
        if line.startswith("$"):
            section = line
        if line.lstrip().startswith("SKL:behavior_"):
            result.append((section, line))
    return result


def guidance_differs(before: str, after: str) -> bool:
    return guidance_projection(before) != guidance_projection(after)


def guard_guidance(path: Path, after: str) -> None:
    """Inside the target lock, preserve agent entries across other writes.

    BLP-023: the same protection covers ``users/*.cortex`` — ``SKL:
    behavior_`` guidance there changes only through a reviewed
    ``user.record`` transition (``approved_transition``), never through
    generic cortex writes, entry edits, restores or migrations.
    """
    path=path.resolve()
    owner_dir = path.parent.name.casefold()
    if owner_dir not in ("identities", "users") or path.suffix.casefold() != ".cortex":
        return
    before=path.read_text(encoding="utf-8") if path.exists() else ""
    if _approved.get()==(str(path),before,after):
        return
    if guidance_projection(before)!=guidance_projection(after):
        handler = "user.record" if owner_dir == "users" else "identity.record"
        raise AtomicWriteError(f"Agent guidance requires a reviewed {handler} transition")


_config_write: ContextVar[str | None] = ContextVar("config_write", default=None)


@contextlib.contextmanager
def config_write_scope(path: Path | str):
    """Internal one-file write scope for ``.arqux/config.cortex``.

    ``config.set`` (and first-seed materialization) is the only governed
    writer of the runtime config artifact. The scope names the exact
    resolved target so a nested write to any other path still hits the
    guard — same posture as ``approved_transition``: unreachable as a
    handler argument.
    """
    token = _config_write.set(str(Path(path).resolve()))
    try:
        yield
    finally:
        _config_write.reset(token)


def guard_config_write(path: Path) -> None:
    """BLP-024 / issue 2027-01-01: config.cortex mutates only via config.set.

    Every governed write funnels through ``atomic_write_text``; outside a
    matching ``config_write_scope`` the file is read-only at this layer —
    covering ``cortex.write``, ``cortex.entry.*``, patch, migrate and
    restore uniformly. Native filesystem writes stay outside MCP
    enforcement (the integrity baseline detects them), the same boundary
    every other ``.cortex`` artifact already has.
    """
    p = path.resolve()
    if p.name.casefold() != "config.cortex" or p.parent.name.casefold() != ".arqux":
        return
    if _config_write.get() == str(p):
        return
    raise AtomicWriteError(
        ".arqux/config.cortex mutates only via config.set (governed write)"
    )


def atomic_write_text(
    text: str,
    path: str,
    *,
    dry_run: bool = False,
    keep_backup: bool = True,
) -> WriteResult:
    """Atomically write raw text to *path*.

    1. Take the ``<path>.lock`` sidecar lock (reentrant; see
       :func:`arqux.concurrency.reentrant_file_lock`).
    2. Write to a unique tmp file (via :func:`tempfile.mkstemp`).
    3. Copy original to ``path.bak`` (if *keep_backup* and file exists).
    4. Rename ``tmp`` → *path* (atomic on POSIX).

    Parameters
    ----------
    text:
        Raw text content to write.
    path:
        Target file path.
    dry_run:
        If ``True``, compute the result without touching the filesystem.
    keep_backup:
        If ``True`` (default), copy the pre-existing file to ``path.bak``.

    Returns
    -------
    WriteResult
        Metadata about the write (bytes, backup path, dry_run flag).

    Raises
    ------
    AtomicWriteError
        On any filesystem failure during the write.
    """
    path = str(Path(path).resolve())
    if path.endswith(".cortex") and ".bak" not in path:
        from ..security import seal_cortex_text

        text = seal_cortex_text(text)
    bytes_to_write = len(text.encode("utf-8"))
    before_sha = _sha256_file(path)

    if dry_run:
        return WriteResult(
            path=path,
            backup=None,
            bytes_written=bytes_to_write,
            diagnostics=[],
            dry_run=True,
        )

    # issue 2026-11-22-writers (OBS-3, restore TOCTOU audit): the backup
    # rotation + rename below MUST be exclusion with concurrent readers/
    # writers of the same artifact, not just atomic. Callers that already
    # hold ``<target>.lock`` re-enter for free (the lock is reentrant per
    # thread); every other writer (migration, identity, gc, render,
    # elevate) is now covered by default.
    try:
        with reentrant_file_lock(Path(path + ".lock")):
            guard_guidance(Path(path),text)
            guard_config_write(Path(path))
            result = _replace_file(path, text, bytes_to_write, keep_backup=keep_backup)
    except AtomicWriteError:
        raise
    except (OSError, TimeoutError) as exc:
        # Lock acquisition itself failed (read-only dir, lock timeout) —
        # surface as the module's own error type, like every other failure.
        raise AtomicWriteError(f"Cannot acquire artifact lock: {exc}") from exc

    # C2 (issue 2026-12-09): every governed write refreshes the project's
    # integrity registry. Recording is opt-in per project (the registry must
    # exist) and never fails the write it observes.
    try:
        from ..integrity import record_governance_write

        record_governance_write(path, previous_sha256=before_sha)
    except Exception:  # noqa: BLE001 — integrity must not break governance writes
        pass
    return result


def _replace_file(path: str, text: str, bytes_to_write: int, *, keep_backup: bool) -> WriteResult:
    """tmp-file + backup rotation + atomic rename, under ``<target>.lock``."""
    # Ensure parent directory exists
    parent = os.path.dirname(os.path.abspath(path))
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)

    # Create unique tmp file in same directory (for atomic rename on same filesystem)
    # OBS-005: Use tempfile.mkstemp so concurrent writes don't collide on a
    # predictable ``path + ".tmp"`` name.
    try:
        fd, tmp_path = tempfile.mkstemp(
            dir=parent or ".",
            prefix=os.path.basename(path) + ".",
            suffix=".tmp",
        )
        os.close(fd)  # We'll open it ourselves with proper encoding
    except OSError as e:
        raise AtomicWriteError(f"Cannot create tmp file: {e}")

    bak_path = path + ".bak"

    # Write tmp file content with fsync for crash-consistency (OBS-008)
    try:
        with open(tmp_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
    except OSError as e:
        with contextlib.suppress(OSError):
            os.remove(tmp_path)
        raise AtomicWriteError(f"Cannot write tmp file: {e}")

    # OBS-001: Preserve permissions from the original file (best-effort)
    if os.path.exists(path):
        try:
            st = os.stat(path)
            os.chmod(tmp_path, st.st_mode)
        except OSError:
            pass  # best-effort

    # Backup original
    backup_created = None
    if keep_backup and os.path.exists(path):
        try:
            # Rotate: keep the PREVIOUS backup before overwriting the current
            # one. A single `path.bak` is overwritten on every write, so it
            # only ever holds the immediately preceding state — after a
            # second compaction the pre-compaction brain existed nowhere but
            # in git. `.bak.1` is a cheap second generation and costs one
            # rename. Best-effort: a failure to rotate must not block the
            # write itself.
            previous = bak_path + ".1"
            if os.path.exists(bak_path):
                with contextlib.suppress(OSError):
                    os.replace(bak_path, previous)
            shutil.copy2(path, bak_path)
            backup_created = bak_path
        except OSError as e:
            with contextlib.suppress(OSError):
                os.remove(tmp_path)
            raise AtomicWriteError(f"Cannot create backup: {e}")

    # Atomic rename
    try:
        os.replace(tmp_path, path)
    except OSError as e:
        with contextlib.suppress(OSError):
            os.remove(tmp_path)
        raise AtomicWriteError(f"Cannot replace target file: {e}")

    return WriteResult(
        path=path,
        backup=backup_created,
        bytes_written=bytes_to_write,
        diagnostics=[],
        dry_run=False,
    )
