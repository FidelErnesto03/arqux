"""Filesystem truth for the sync metrics.

A counter written by hand goes stale the moment the tree changes. Every sync
path recomputes the totals here instead — blueprints by status, cycles
open/closed, tasks done/active, test files — so a metric can only ever express
what the project actually contains, and repeated writes are idempotent.

Fixes the frozen-KNW defect: handlers used to pass fixed constants
(``tasks_done=1``), so a KNW metric entry could never express a total.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def _count_blueprints(root: Path) -> dict[str, int]:
    """Count blueprints by status from the filesystem."""
    counts: dict[str, int] = {
        "done": 0, "draft": 0, "cancelled": 0,
        "review": 0, "in_progress": 0, "ready": 0,
        "blocked": 0,
    }

    cycles_dir = root / ".arqux" / "cycles"
    if not cycles_dir.is_dir():
        cycles_dir = root / "cycles"
    if not cycles_dir.is_dir():
        return counts

    for bp_file in sorted(cycles_dir.rglob("BLP-*.md")):
        try:
            text = bp_file.read_text(encoding="utf-8")
            m = re.search(r'^status:\s*"([^"]+)"', text, re.MULTILINE)
            if m and m.group(1) in counts:
                counts[m.group(1)] += 1
        except Exception:
            continue
    return counts


_TASK_STATUS_RE = re.compile(r'WRK:task\{[^}]*?status:"([^"]+)"')


def _read_task_status(tfile: Path) -> str:
    """Status from a task ``.cortex`` (CORTEX ``WRK:task{...status:\\"...\\"}``).

    ``parse_cortex_file`` expects YAML frontmatter, which task files do not
    carry, so it returns ``{}`` — hence the direct regex.
    """
    try:
        m = _TASK_STATUS_RE.search(tfile.read_text(encoding="utf-8"))
        return m.group(1) if m else ""
    except Exception:
        return ""


def recompute_brain_metrics(project_root: Path) -> dict[str, int]:
    """True count metrics recomputed from the filesystem.

    Fixes the frozen-KNW defect: handlers used to pass fixed constants
    (``tasks_done=1``), so KNW metric entries could never express totals.
    Recomputing absolute counts here lets every ``sync_brain`` /
    ``reconcile_brain`` write correct, idempotent values.
    """
    root = (project_root.parent if project_root.name == ".arqux"
            else project_root)
    bp = _count_blueprints(root)

    closed = opened = 0
    cycles_dir = root / ".arqux" / "cycles"
    if cycles_dir.is_dir():
        for cdir in sorted(cycles_dir.iterdir()):
            if not cdir.is_dir():
                continue
            status = ""
            manifest = cdir / "MANIFEST.md"
            if manifest.exists():
                m = re.search(r'^status:\s*"([^"]+)"',
                              manifest.read_text(encoding="utf-8"),
                              re.MULTILINE)
                status = m.group(1) if m else ""
            if status == "closed":
                closed += 1
            else:
                opened += 1

    tasks_done = tasks_active = 0
    if cycles_dir.is_dir():
        for tfile in cycles_dir.rglob("tasks/*.cortex"):
            st = _read_task_status(tfile).strip()
            if st in ("done", "completed"):
                tasks_done += 1
            elif st in ("in_progress", "in-progress", "active"):
                tasks_active += 1

    return {
        "blueprints_done": bp.get("done", 0),
        "blueprints_draft": bp.get("draft", 0),
        "blueprints_cancelled": bp.get("cancelled", 0),
        "cycles_closed": closed,
        "cycles_open": opened,
        "tasks_done": tasks_done,
        "tasks_active": tasks_active,
    }


def _merge_real_metrics(project_root: Path,
                        metrics: dict[str, Any]) -> dict[str, Any]:
    """Override count-metric keys with filesystem-recomputed totals."""
    try:
        real = recompute_brain_metrics(project_root)
    except Exception:
        logger.debug("sync_brain: metric recompute failed (continuing)")
        return metrics
    return {**metrics, **real}


def _count_tests(root: Path) -> int:
    """Count test files (*.py) in the tests/ directory of the project."""
    project_root = root.parent if root.name == ".arqux" else root
    tests_dir = project_root / "tests"
    if not tests_dir.is_dir():
        return 0
    try:
        return len(list(tests_dir.glob("*.py")))
    except Exception:
        return 0
