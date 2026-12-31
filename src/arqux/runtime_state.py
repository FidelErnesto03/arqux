"""Loaded-code identity snapshot and disk fingerprint (CYCLE-26 / BLP-001, 010, 011).

The runtime_state module holds what THIS process currently has imported
(version, source, fingerprint) so ``server.info`` can compare it against
the package on disk and surface ``CODE_STALE`` passively.

Fingerprint scope (BLP-011): the disk fingerprint is a deterministic sha256 of
the *content* of the governed set — every ``.py`` module under the package plus
the packaged assets the runtime serves:

* ``guides.cortex``
* ``skills/*.md``
* ``identities/*.cortex``
* ``templates/*.md``

Excluded on purpose: ``__pycache__``, ``*.pyc`` and ``ui/static`` (volume only,
never served as handler contracts), plus anything outside the package (user
workspace ``.arqux`` governance trees, third-party packages).

Because the hash is taken over bytes, a same-size edit with a preserved mtime
still changes the fingerprint. Reading ~280 files / ~3.4 MB costs ~17 ms cold;
the disk snapshot is cached against a stat signature (size + mtime_ns +
ctime_ns per governed file) so a warm call only pays the stat walk (~4 ms).
ctime takes part in the signature precisely because it cannot be forged: any
content or metadata write invalidates the cache even when mtime is restored.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

_STATE: dict[str, Any] = {}

#: Governed asset patterns (relative to the package root) whose bytes are part
#: of the runtime freshness fingerprint. Declared scope of BLP-011 §8.
GOVERNED_ASSET_GLOBS: tuple[str, ...] = (
    "guides.cortex",
    "skills/*.md",
    "identities/*.cortex",
    "templates/*.md",
)

#: Directories excluded from the fingerprint walk (relative posix prefixes).
EXCLUDED_DIRS: frozenset[str] = frozenset({"__pycache__", "ui/static"})

#: Disk snapshot cache: resolved root -> {"signature", "fingerprint", "files"}.
#: Local memo only: the fingerprint itself is always a hash of file bytes; the
#: cache merely avoids re-reading files whose stat signature did not move.
_DISK_CACHE: dict[str, dict[str, Any]] = {}


def package_dir() -> Path:
    return Path(__file__).resolve().parent


def _excluded_dir(rel_dir: str) -> bool:
    if rel_dir in EXCLUDED_DIRS:
        return True
    parts = rel_dir.split("/")
    if parts and parts[-1] == "__pycache__":
        return True
    return any(
        rel_dir == prefix or rel_dir.startswith(prefix + "/")
        for prefix in EXCLUDED_DIRS
    )


def _governed_paths(base: Path) -> list[str]:
    """Sorted relative posix paths of the governed set (modules + assets)."""
    found: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(base):
        rel_dir = Path(dirpath).relative_to(base).as_posix()
        prefix = "" if rel_dir == "." else rel_dir + "/"
        dirnames[:] = sorted(
            d
            for d in dirnames
            if d != "__pycache__" and not _excluded_dir(f"{prefix}{d}")
        )
        for filename in sorted(filenames):
            if filename.endswith(".py"):
                found.add(f"{prefix}{filename}")
    for pattern in GOVERNED_ASSET_GLOBS:
        for path in base.glob(pattern):
            try:
                if not path.is_file():
                    continue
            except OSError:
                continue
            rel = path.relative_to(base).as_posix()
            if _excluded_dir(rel):
                continue
            found.add(rel)
    return sorted(found)


def _signature(base: Path, rels: list[str]) -> tuple[tuple[str, int, int, int], ...]:
    """Cheap stat signature of the governed set (no file reads).

    ctime_ns is part of the signature: it always moves on a write (even when
    the caller restores mtime with ``os.utime``), so a same-size, same-mtime
    edit cannot hide behind a cached fingerprint.
    """
    entries: list[tuple[str, int, int, int]] = []
    for rel in rels:
        try:
            stat = (base / rel).stat()
        except OSError:
            continue
        entries.append((rel, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))
    return tuple(entries)


def _hash_paths(base: Path, rels: list[str]) -> tuple[str, int]:
    """sha256 over ``rel_posix + NUL + bytes`` for every governed file."""
    digest = hashlib.sha256()
    hashed = 0
    for rel in rels:
        try:
            data = (base / rel).read_bytes()
        except OSError:
            continue
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(data)
        digest.update(b"\n")
        hashed += 1
    return digest.hexdigest(), hashed


def fingerprint(root: Path | None = None, *, fresh: bool = False) -> tuple[str, int]:
    """Content fingerprint of the governed set and how many files it hashed.

    Deterministic: same bytes -> same fingerprint, independent of filesystem
    iteration order (paths are sorted) and of mtime/size metadata. ``fresh``
    bypasses the disk snapshot cache.
    """
    base = (root or package_dir()).resolve()
    rels = _governed_paths(base)
    signature = _signature(base, rels)
    key = str(base)
    if not fresh:
        cached = _DISK_CACHE.get(key)
        if cached is not None and cached.get("signature") == signature:
            return str(cached["fingerprint"]), int(cached["files"])
    digest_hex, hashed = _hash_paths(base, rels)
    _DISK_CACHE[key] = {
        "signature": signature,
        "fingerprint": digest_hex,
        "files": hashed,
    }
    return digest_hex, hashed


def clear_cache(root: Path | None = None) -> None:
    """Drop the disk snapshot cache (all roots, or just *root*)."""
    if root is None:
        _DISK_CACHE.clear()
        return
    _DISK_CACHE.pop(str(Path(root).resolve()), None)


def _version() -> str:
    try:
        from .constants import ARQUX_VERSION

        return str(ARQUX_VERSION)
    except Exception:  # noqa: BLE001 — metadata best-effort
        return ""


def snapshot(root: Path | None = None) -> dict[str, Any]:
    """Disk snapshot: version, source, content fingerprint and files hashed.

    ``files`` counts every hashed governed file (modules *and* governed
    assets), not ``.py`` modules only (BLP-011 files-semantics).
    """
    base = (root or package_dir()).resolve()
    fp, count = fingerprint(base)
    return {
        "version": _version(),
        "source": str(base),
        "fingerprint": fp,
        "files": count,
    }


def set_loaded(snap: dict[str, Any]) -> None:
    _STATE.clear()
    _STATE.update(dict(snap))


def loaded_snapshot() -> dict[str, Any]:
    """Snapshot of the code loaded in this process; ``{}`` before priming.

    Priming happens in ``server.build_server()`` (``_prime_runtime_state``) and
    in ``runtime_reload.reload_runtime``. Read-only: never primes implicitly, so
    ``server.info`` on an unprimed process must report the *unknown* state
    (``primed=false`` / ``stale=null``, see ``handlers/runtime.server_info``)
    instead of claiming freshness.
    """
    return dict(_STATE)
