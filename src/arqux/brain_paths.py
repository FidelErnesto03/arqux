"""Neutral brain/timelog path helpers shared without import cycles."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .concurrency import reentrant_file_lock
from .constants import ARQUX_DIR, BRAIN_CORTEX
from .state import find_project_root

BRAIN_LOCK_SUFFIX = ".lock"
TIMELOG_DIR = "timelog"

_ensure_timelog: Callable[..., dict[str, Any]] | None = None


def register_timelog_ensurer(fn: Callable[..., dict[str, Any]]) -> None:
    """Register the timelog creator without importing timelog_store."""
    global _ensure_timelog
    _ensure_timelog = fn


def ensure_timelog_registered(
    project_root: Path | str,
    value: dict[str, Any],
    **kwargs: Any,
) -> dict[str, Any]:
    if _ensure_timelog is None:
        return {}
    return _ensure_timelog(project_root, value, **kwargs)


def brain_path(project_root: Path | str) -> Path:
    """Resolve ``<project>/.arqux/brain.cortex`` for *project_root*."""
    root = find_project_root(start=str(project_root))
    if root is not None:
        return root / "brain.cortex"
    base = Path(project_root)
    if base.name == ARQUX_DIR:
        return base / BRAIN_CORTEX
    return base / ".arqux" / "brain.cortex"


def brain_lock_path(project_root: Path | str) -> Path:
    """Path of the brain-wide write lock shared by every brain writer."""
    path = brain_path(project_root)
    return path.with_name(path.name + BRAIN_LOCK_SUFFIX)


@contextmanager
def brain_lock(project_root: Path | str) -> Iterator[None]:
    """Reentrant brain-wide write lock."""
    with reentrant_file_lock(brain_lock_path(project_root)):
        yield


def timestamp_slug(opened_at: str) -> str:
    """``2026-10-14T23:02:57Z`` -> ``20261014_230257``."""
    digits = re.sub(r"[^0-9]", "", opened_at)
    return f"{digits[0:8]}_{digits[8:14]}" if len(digits) >= 14 else digits


def timelog_name(session_id: str, opened_at: str) -> str:
    """Canonical timelog file name ``SESXXX_yyyymmdd_hhmiss.cortex``."""
    return f"{session_id}_{timestamp_slug(opened_at)}.cortex"
