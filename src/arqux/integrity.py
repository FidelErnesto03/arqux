"""Governance write integrity registry (issue 2026-12-09 C2).

Every handler write of a tracked governance file records its sha256, size and
revision in ``<project>/.arqux/integrity.cortex``. The registry is opt-in per
project: it is created by ``governance.integrity.check(baseline=true)`` and,
from then on, every governed write refreshes its entry automatically. A later
check compares the real files with the registry and reports files changed,
missing or created outside the handlers — for any agent and any channel.

The registry itself is excluded from tracking, so recording never recurses.
Recording failures never fail the governance write they observe.
"""

from __future__ import annotations

import hashlib
import logging
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .concurrency import reentrant_file_lock
from .constants import ARQUX_DIR
from .cortex.reader import cortex_to_dict
from .cortex.writer import write_cortex_from_json

INTEGRITY_NAME = "integrity.cortex"
_REGISTRY_TITLE = "INTEGRITY"
_TRACKED_TOP = {
    "cycles", "identities", "skills", "originals", "templates", "issues",
    "handoffs", "loops", "reports", "vault", "timelog",
}
_TRACKED_ROOT_FILES = {
    "brain.cortex", "meta-brain.cortex", "projects.cortex",
    "learn-policies.cortex", "context.cortex", "vault-policy.cortex",
}
_LOCAL = threading.local()
_log = logging.getLogger(__name__)
#: Registry write failures per registry path. A failed record does not fail the
#: governed write, but it must not disappear silently: the next check reports
#: the counter so a lost entry is never mistaken for a native edit.
_WRITE_FAILURES: dict[str, int] = {}
_WRITE_FAILURES_LOCK = threading.Lock()


def _record_write_failure(registry: Path, exc: BaseException) -> None:
    key = str(registry)
    with _WRITE_FAILURES_LOCK:
        _WRITE_FAILURES[key] = _WRITE_FAILURES.get(key, 0) + 1
    _log.warning("integrity registry write failed for %s: %s", key, exc)


def registry_write_failures(registry: str | Path) -> int:
    """Number of failed registry recordings for *registry* in this process."""
    key = str(Path(registry).expanduser().resolve())
    with _WRITE_FAILURES_LOCK:
        return _WRITE_FAILURES.get(key, 0)


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def find_arqux(path: str | Path) -> Path | None:
    """Nearest ``.arqux`` directory containing *path* (file or directory)."""
    p = Path(path).expanduser().resolve()
    start = p if p.is_dir() else p.parent
    if start.name == ARQUX_DIR:
        return start
    for parent in [start, *start.parents]:
        if parent.name == ARQUX_DIR:
            return parent
    return None


def should_track(path: str | Path) -> bool:
    """True for governance files the registry covers."""
    p = Path(path).expanduser().resolve()
    arqux = find_arqux(p)
    if arqux is None:
        return False
    if p.suffix and not p.is_file():
        return False
    if p.name == INTEGRITY_NAME:
        return False
    if p.suffix.lower() not in {".cortex", ".md"}:
        return False
    if ".bak" in p.name or p.name.endswith(".lock") or p.suffix == ".tmp":
        return False
    try:
        rel = p.relative_to(arqux)
    except ValueError:
        return False
    parts = rel.parts
    if not parts:
        return False
    if any(part in {"archive", "backups"} for part in parts[:-1]):
        return False
    if parts[0] in _TRACKED_TOP:
        return True
    return str(rel) in _TRACKED_ROOT_FILES


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _entry_name(rel: str) -> str:
    return "I_" + hashlib.sha256(rel.encode("utf-8")).hexdigest()[:16]


def _load(registry: Path) -> dict[str, Any]:
    if not registry.is_file():
        return {
            "sections": [
                {"id": "$1", "title": _REGISTRY_TITLE, "entries": []},
            ]
        }
    return cortex_to_dict(registry.read_text(encoding="utf-8"))


def _section(doc: dict[str, Any]) -> dict[str, Any]:
    for section in doc.get("sections", []):
        if str(section.get("title") or "") == _REGISTRY_TITLE:
            return section
    section = {"id": "$1", "title": _REGISTRY_TITLE, "entries": []}
    doc.setdefault("sections", []).append(section)
    return section


def _save(registry: Path, doc: dict[str, Any]) -> None:
    if getattr(_LOCAL, "recording", False):
        return
    _LOCAL.recording = True
    try:
        from .cortex.atomic import atomic_write_text

        atomic_write_text(write_cortex_from_json(doc), str(registry), keep_backup=True)
    finally:
        _LOCAL.recording = False


def _entry_map(doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    section = _section(doc)
    mapped: dict[str, dict[str, Any]] = {}
    for entry in section.get("entries") or []:
        attrs = entry.get("attrs")
        if isinstance(attrs, dict) and attrs.get("path"):
            mapped[str(attrs["path"])] = attrs
    return mapped


def _record_entry(
    doc: dict[str, Any], rel: str, path: Path, *,
    revision: int | None = None, previous_sha256: str | None = None,
    agent: str | None = None,
) -> None:
    section = _section(doc)
    digest = _sha(path)
    name = _entry_name(rel)
    attrs = {
        "path": rel,
        "sha256": digest,
        "bytes": path.stat().st_size,
        "revision": revision if revision is not None else 1,
        "updated": _now(),
    }
    if agent:
        attrs["agent"] = agent
    if previous_sha256:
        attrs["previous_sha256"] = previous_sha256
    for entry in section.get("entries") or []:
        if str(entry.get("name")) == name:
            entry["attrs"] = attrs
            return
    section.setdefault("entries", []).append(
        {"sigil": "AUD", "name": name, "attrs": attrs}
    )


def record_governance_write(
    path: str | Path, *, force: bool = False, previous_sha256: str | None = None,
) -> None:
    """Refresh the registry entry for *path* after a governed write."""
    if getattr(_LOCAL, "recording", False):
        return
    p = Path(path).expanduser().resolve()
    if not should_track(p) or not p.is_file():
        return
    arqux = find_arqux(p)
    if arqux is None:
        return
    registry = arqux / INTEGRITY_NAME
    if not registry.is_file() and not force and os.environ.get("ARQUX_INTEGRITY") != "1":
        return
    try:
        rel = p.relative_to(arqux).as_posix()
        # Serialize the registry read-modify-write: two concurrent governed
        # writes in different threads must not lose each other's entry.
        with reentrant_file_lock(str(registry) + ".lock"):
            doc = _load(registry)
            existing = _entry_map(doc).get(rel, {})
            try:
                revision = int(existing.get("revision", 0)) + 1
            except (TypeError, ValueError):
                revision = 1
            digest = _sha(p)
            if previous_sha256:
                previous_sha = previous_sha256
            else:
                previous = existing.get("sha256")
                previous_sha = (
                    str(previous)
                    if previous and str(previous) != digest
                    else existing.get("previous_sha256")
                )
            _record_entry(
                doc, rel, p, revision=revision,
                previous_sha256=str(previous_sha) if previous_sha else None,
                agent=os.environ.get("ARQUX_AGENT_ID") or None,
            )
            _save(registry, doc)
    except Exception as exc:  # noqa: BLE001 — an integrity record never blocks the write
        _record_write_failure(registry, exc)
        return


def read_provenance(path: str | Path) -> dict[str, Any] | None:
    """Read the registry record of the last governed write to *path*."""
    p = Path(path).expanduser().resolve()
    arqux = find_arqux(p)
    if arqux is None:
        return None
    registry = arqux / INTEGRITY_NAME
    if not registry.is_file():
        return None
    try:
        rel = p.relative_to(arqux).as_posix()
    except ValueError:
        return None
    attrs = _entry_map(_load(registry)).get(rel)
    if not attrs:
        return None
    return {
        "path": rel,
        "sha256": attrs.get("sha256"),
        "updated": attrs.get("updated"),
        "revision": attrs.get("revision"),
        "agent": attrs.get("agent"),
    }


def _blueprint_provenance_issue(path: Path) -> str | None:
    """Classify a changed blueprint as governed or edited outside handlers.

    Compares the ``last_writer@`` sha256 stamped by the handler writer with
    the hash of the body currently on disk. Returns ``None`` when the write
    is the one a handler made; otherwise a short reason.
    """
    import re

    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return "unreadable"
    parts = text.split("---", 2)
    if len(parts) < 3:
        return "missing_frontmatter"
    match = re.search(r"^last_writer@:\s*(.*)$", parts[1], re.MULTILINE)
    if not match:
        return "missing_provenance"
    digest = re.search(r"sha256:([0-9a-f]{64})", match.group(1))
    if not digest:
        return "malformed_provenance"
    from .core.protocol import content_sha256

    return (
        None
        if content_sha256(parts[2].strip()) == digest.group(1)
        else "body_hash_mismatch"
    )


def check_integrity(path: str | Path, *, baseline: bool = False) -> dict[str, Any]:
    """Compare tracked files with the registry, or (re)build the baseline."""
    candidate = Path(path).expanduser().resolve()
    if candidate.name == ARQUX_DIR:
        arqux = candidate
    elif (candidate / ARQUX_DIR).is_dir():
        arqux = candidate / ARQUX_DIR
    else:
        arqux = find_arqux(candidate)
    if arqux is None or not arqux.is_dir():
        return {"error": "no .arqux directory found", "code": "NOT_FOUND"}

    files = sorted(
        p for p in arqux.rglob("*")
        if p.is_file() and should_track(p)
    )
    registry = arqux / INTEGRITY_NAME

    if baseline:
        # A baseline is a rebuild, not a merge: entries for files that no
        # longer exist are pruned so `missing` cannot become permanent.
        doc = {"sections": [{"id": "$1", "title": _REGISTRY_TITLE, "entries": []}]}
        existing = _entry_map(_load(registry))
        for file in files:
            rel = file.relative_to(arqux).as_posix()
            try:
                revision = int(existing.get(rel, {}).get("revision", 0)) + 1
            except (TypeError, ValueError):
                revision = 1
            _record_entry(doc, rel, file, revision=revision)
        _save(registry, doc)
        return {
            "mode": "baseline",
            "registry": str(registry),
            "tracked": len(files),
            "baseline_entries": len(_entry_map(doc)),
            "registry_write_failures": registry_write_failures(registry),
        }

    if not registry.is_file():
        return {
            "mode": "check",
            "registry": str(registry),
            "registry_present": False,
            "baseline_required": True,
            "checked": len(files),
            "changed": [],
            "missing": [],
            "unregistered": [],
            "in_sync": None,
            "registry_write_failures": registry_write_failures(registry),
        }

    registered = _entry_map(_load(registry))
    current = {file.relative_to(arqux).as_posix(): file for file in files}
    changed = []
    missing = []
    for rel, attrs in sorted(registered.items()):
        file = current.get(rel)
        if file is None:
            missing.append({"path": rel, "registered_sha256": attrs.get("sha256")})
            continue
        actual = _sha(file)
        if actual != attrs.get("sha256"):
            changed.append({
                "path": rel,
                "registered_sha256": attrs.get("sha256"),
                "actual_sha256": actual,
                "registered_updated": attrs.get("updated"),
                "revision": attrs.get("revision"),
            })
    unregistered = sorted(set(current) - set(registered))
    # Every governed write refreshes its registry entry (record_governance_
    # write), so a tracked file whose on-disk sha differs from the registry
    # is a write that bypassed the governed paths (H-06, issue
    # 2026-12-12-ejecución-sin-blp-listo). Blueprints additionally carry a
    # last_writer@<pid> sha256 provenance stamp that names the concrete
    # mismatch; other tracked files report the hash divergence itself.
    # Unregistered files materialized under .arqux/ without any governed
    # record are ungoverned creations.
    ungoverned_writes = []
    for item in changed:
        rel = item["path"]
        if "/blueprints/" in f"/{rel}" and rel.endswith(".md"):
            issue = _blueprint_provenance_issue(current[rel])
            if issue:
                ungoverned_writes.append({"path": rel, "reason": issue})
                continue
        ungoverned_writes.append(
            {"path": rel, "reason": "changed_without_recorded_write"}
        )
    for rel in unregistered:
        ungoverned_writes.append(
            {"path": rel, "reason": "created_outside_governance"}
        )
    return {
        "mode": "check",
        "registry": str(registry),
        "registry_present": registry.is_file(),
        "checked": len(files),
        "registered": len(registered),
        "changed": changed,
        "missing": missing,
        "unregistered": unregistered,
        "ungoverned_writes": ungoverned_writes,
        "in_sync": not changed and not missing and not unregistered,
        "registry_write_failures": registry_write_failures(registry),
    }


def collect_integrity_hashes(
    path: str | Path,
    paths: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Return read-only hash/state records for tracked governance artifacts.

    BLP-010: each record carries path, current sha256, registered sha256,
    in_sync, size, revision, updated and state (tracked|changed|missing|
    unregistered). ``paths`` filters relative paths inside .arqux and rejects
    traversal or untracked files. No registry or file is written.
    """
    candidate = Path(path).expanduser().resolve()
    if candidate.name == ARQUX_DIR:
        arqux = candidate
    elif (candidate / ARQUX_DIR).is_dir():
        arqux = candidate / ARQUX_DIR
    else:
        arqux = find_arqux(candidate)
    if arqux is None or not arqux.is_dir():
        raise ValueError("no .arqux directory found")

    registered = _entry_map(_load(arqux / INTEGRITY_NAME))
    current = {
        p.relative_to(arqux).as_posix(): p
        for p in arqux.rglob("*")
        if p.is_file() and should_track(p)
    }
    selected: list[str]
    if paths is not None:
        if not isinstance(paths, (list, tuple)):
            raise ValueError("paths must be a list of relative paths")
        selected = []
        seen: set[str] = set()
        for raw in paths:
            if not isinstance(raw, str) or not raw.strip():
                raise ValueError(f"invalid path: {raw!r}")
            norm = raw.replace("\\", "/").strip()
            rel = Path(norm)
            if rel.is_absolute() or any(
                part in ("", ".", "..") for part in rel.parts
            ):
                raise ValueError(f"path escapes .arqux or is invalid: {raw!r}")
            key = rel.as_posix()
            if key not in current and key not in registered:
                raise ValueError(
                    f"path is not a tracked governance artifact: {raw!r}"
                )
            if key not in seen:
                selected.append(key)
                seen.add(key)
    else:
        selected = sorted(set(current) | set(registered))

    records: list[dict[str, Any]] = []
    for rel in selected:
        file_path = current.get(rel)
        attrs = registered.get(rel, {})
        registered_sha = attrs.get("sha256")
        if file_path is not None:
            actual = _sha(file_path)
            in_sync = bool(registered_sha and actual == registered_sha)
            state = "unregistered" if not registered_sha else (
                "tracked" if in_sync else "changed"
            )
            records.append({
                "path": rel,
                "sha256": actual,
                "registered_sha256": registered_sha,
                "in_sync": in_sync,
                "size": file_path.stat().st_size,
                "revision": attrs.get("revision"),
                "updated": attrs.get("updated"),
                "state": state,
            })
        else:
            records.append({
                "path": rel,
                "sha256": None,
                "registered_sha256": registered_sha,
                "in_sync": False,
                "size": None,
                "revision": attrs.get("revision"),
                "updated": attrs.get("updated"),
                "state": "missing",
            })
    return records


__all__ = [
    "INTEGRITY_NAME",
    "check_integrity",
    "collect_integrity_hashes",
    "find_arqux",
    "record_governance_write",
    "registry_write_failures",
    "should_track",
]
