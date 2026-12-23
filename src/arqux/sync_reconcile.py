"""Reconciliation — bring brain, meta-brain and manifest in line with the tree.

Three entry points, one rule: the filesystem is the source of truth and the
governed state is updated to match it, never the other way round.

* ``reconcile_brain`` — meta-brain FOCUS (workspace context) or brain
  OBJECTIVES (project context), plus the ``DOM:<project>`` counters;
* ``reconcile_cycle`` — a cycle's ``MANIFEST.md`` (§6 index, §7 metrics,
  frontmatter);
* ``reconcile_workspace_projects`` — the meta-brain registry itself:
  discovered / created / updated / stale ``DOM`` rows.

Operator-authored text survives: an existing objective keeps its goal, an
existing focus keeps its ``what`` — only bookkeeping fields are refreshed. Rows
whose path no longer resolves to a governed project are marked ``stale`` rather
than deleted, so the change stays traceable.
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .sync_cycle_manifest import (
    _build_blp_index,
    _build_cycle_metrics,
    _rewrite_manifest,
    _scan_cycle_blueprints,
    _scan_cycle_tasks,
)
from .sync_meta import (
    _dedupe_meta_dom,
    _meta_registry_sec,
    _meta_self_dom,
    _normalize_dom_name,
    _project_name,
    _upsert_meta_dom,
)
from .sync_metrics import _count_blueprints, _count_tests, recompute_brain_metrics
from .sync_write import _upsert_metrics

logger = logging.getLogger(__name__)


def reconcile_workspace_projects(ws_root: Path) -> dict[str, Any]:
    """Align the meta-brain ``REGISTRY/DOM:*`` records with governed projects.

    Source of truth: sibling directories containing ``.arqux/brain.cortex``
    (the workspace directory itself is a container — its self-DOM, marked
    by ``path:"."`` or ``domain:"workspace"``, is left untouched).

    For every discovered project: ensure a ``DOM:<name>`` exists with
    ``name``/``path``/``status`` populated.  For existing DOMs whose
    ``path`` no longer resolves to a governed project (moved, deleted,
    pytest residue) and whose name matches no discovered project: mark
    ``status:"stale"`` — traceable, never deleted.  Runs
    ``_dedupe_meta_dom`` afterwards.  Idempotent.
    """
    from arqux.state import crud_read, crud_update

    result: dict[str, Any] = {
        "discovered": [],
        "created": [],
        "updated": [],
        "stale": [],
        "errors": [],
    }
    ws_dir = ws_root.parent if ws_root.name == ".arqux" else ws_root
    meta_brain = ws_root / "meta-brain.cortex" if ws_root.name == ".arqux" \
        else ws_root / ".arqux" / "meta-brain.cortex"
    if not meta_brain.exists():
        result["errors"].append("meta-brain.cortex not found")
        return result

    # 1. Discover governed projects on the filesystem.
    discovered: dict[str, Path] = {}
    for child in sorted(ws_dir.iterdir()):
        if not child.is_dir():
            continue
        if (child / ".arqux" / "brain.cortex").exists():
            discovered[_normalize_dom_name(child.name)] = child
    result["discovered"] = sorted(discovered)

    # 2. Read existing DOMs (identify self-DOM vs project DOMs).
    reg_sec = _meta_registry_sec(meta_brain)
    try:
        dom_entries = crud_read(str(meta_brain), f"{reg_sec}/DOM:*").get("entries", [])
    except Exception as exc:
        result["errors"].append(f"cannot read {reg_sec}/DOM:* — {exc!r}")
        return result

    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    # 3. Upsert discovered projects.
    known_names = {
        _normalize_dom_name(str(e.get("name") or "")) for e in dom_entries
    }
    for dom_name, proj_dir in discovered.items():
        if dom_name in known_names:
            crud_update(
                str(meta_brain), f"{reg_sec}/DOM:{dom_name}",
                set_={"path": str(proj_dir), "status": "current",
                      "updated": ts, "event": "workspace.sync"},
                force=True,
            )
            result["updated"].append(dom_name)
        else:
            _upsert_meta_dom(meta_brain, dom_name, proj_dir)
            result["created"].append(dom_name)

    # 4. Mark orphan DOMs stale (skip self-DOM and discovered names).
    for entry in dom_entries:
        attrs = entry.get("value") or entry.get("attrs") or {}
        entry_name = str(entry.get("name") or "")
        if attrs.get("path") == "." or attrs.get("domain") == "workspace":
            continue  # self-DOM: the workspace container record
        norm = _normalize_dom_name(entry_name)
        if norm in discovered:
            continue
        path_str = str(attrs.get("path") or "").strip()
        resolved = (ws_dir / path_str).resolve() if path_str else None
        is_governed = bool(
            resolved and resolved.is_dir()
            and (resolved / ".arqux" / "brain.cortex").exists()
        )
        if not is_governed and attrs.get("status") != "stale":
            crud_update(
                str(meta_brain), f"{reg_sec}/DOM:{entry_name}",
                set_={"status": "stale", "updated": ts,
                      "event": "workspace.sync"},
                force=True,
            )
            result["stale"].append(entry_name)

    # 5. Dedupe after alignment.
    result["dedupe"] = _dedupe_meta_dom(meta_brain)
    return result


@dataclass
class _ReconcileSnapshot:
    """Filesystem facts gathered before the brain is touched."""

    bp_counts: dict[str, int]
    test_count: int
    open_cycles: list[str]
    closed_cycles: list[str]

    @property
    def total_blueprints(self) -> int:
        return sum(self.bp_counts.values())

    @property
    def cycle_count(self) -> int:
        return len(self.open_cycles) + len(self.closed_cycles)

    @property
    def sorted_cycles(self) -> str:
        return ", ".join(sorted(self.open_cycles + self.closed_cycles))


def _scan_cycle_dirs(project_root: Path) -> tuple[list[str], list[str]]:
    """Split the project's cycle directories into (open, closed)."""
    open_cycles: list[str] = []
    closed_cycles: list[str] = []

    cycles_dir = project_root / ".arqux" / "cycles"
    if cycles_dir.is_dir():
        for cdir in sorted(cycles_dir.iterdir()):
            if cdir.is_dir():
                manifest = cdir / "MANIFEST.md"
                if manifest.exists():
                    text = manifest.read_text(encoding="utf-8")
                    m = re.search(r'^status:\s*"([^"]+)"', text, re.MULTILINE)
                    if m:
                        status = m.group(1)
                        if status == "closed":
                            closed_cycles.append(cdir.name)
                        else:
                            open_cycles.append(cdir.name)
                    else:
                        open_cycles.append(cdir.name)
                else:
                    open_cycles.append(cdir.name)
            elif cdir.name != "MANIFEST.md":
                open_cycles.append(cdir.name)
    return open_cycles, closed_cycles


def _collect_reconcile_metrics(project_root: Path) -> _ReconcileSnapshot:
    """Scan blueprints, tests and cycle directories of the project."""
    open_cycles, closed_cycles = _scan_cycle_dirs(project_root)
    return _ReconcileSnapshot(
        bp_counts=_count_blueprints(project_root),
        test_count=_count_tests(project_root),
        open_cycles=open_cycles,
        closed_cycles=closed_cycles,
    )


def _snapshot_metrics(snapshot: _ReconcileSnapshot) -> dict[str, Any]:
    """Render the report metrics from a filesystem snapshot."""
    return {
        "total_blueprints": snapshot.total_blueprints,
        "blueprints_by_status": snapshot.bp_counts,
        "open_cycles": len(snapshot.open_cycles),
        "closed_cycles": len(snapshot.closed_cycles),
        "tests": snapshot.test_count,
    }


def _refresh_workspace_focus(
    result: dict[str, Any],
    ws_root: Path,
    snapshot: _ReconcileSnapshot,
    ts: str,
) -> None:
    """Workspace context: refresh meta-brain $3 (FCS) timestamp.

    focus_create_only semantics (T-010): an existing FCS:current keeps its
    what/priority/status; the generic reconciliation text is written only
    when no FCS entry exists.
    """
    meta_brain = ws_root / "meta-brain.cortex"
    if not meta_brain.exists():
        return

    from arqux.state import crud_add, crud_read, crud_update

    result["meta_deduplication"] = _dedupe_meta_dom(meta_brain)
    result["workspace_projects"] = reconcile_workspace_projects(ws_root)
    fcs_text = (
        f"Reconciliacion completada. {snapshot.total_blueprints} BLPs gestionados "
        f"en {snapshot.cycle_count} ciclos "
        f"({snapshot.sorted_cycles})."
    )
    from arqux.core.state._crud import crud_section_id_for_title
    fcs_sec = crud_section_id_for_title(meta_brain, "FOCUS", fallback="$5")
    existing_fcs = crud_read(str(meta_brain), f"{fcs_sec}/FCS:current").get("entries", [])
    if existing_fcs:
        crud_update(
            str(meta_brain),
            f"{fcs_sec}/FCS:current",
            set_={"updated": ts, "event": "brain.reconcile"},
            force=True,
        )
    else:
        crud_add(
            str(meta_brain),
            fcs_sec,
            "FCS",
            "current",
            {
                "name": "current",
                "what": fcs_text,
                "priority": "low",
                "status": "current",
                "survive": "work",
                "updated": ts,
                "event": "brain.reconcile",
            },
            create_section=True,
            force=True,
        )
    result["reconciled"] = True


def _refresh_project_objective(
    result: dict[str, Any],
    project_root: Path,
    snapshot: _ReconcileSnapshot,
    ts: str,
) -> None:
    """Project context: refresh brain.cortex §4 (OBJ), preserving the
    operator-authored goal.

    Tolerant: resolves the first OBJ:* entry — a missing OBJ is recorded in
    errors[] instead of aborting (BLP-008 / BUG-003).
    create_only semantics (T-015): an existing OBJ keeps its
    operator-authored goal — only success/updated/event are refreshed. The
    generic goal is written only when no OBJ entry exists.
    """
    brain_path = project_root / ".arqux" / "brain.cortex"
    if not brain_path.exists():
        return

    from arqux.core.state._crud import crud_section_id_for_title
    from arqux.state import crud_add, crud_read, crud_update

    goal = (
        f"Mantener sincronia entre brain.cortex y estado real del proyecto. "
        f"{snapshot.total_blueprints} BLPs gestionados en {snapshot.cycle_count} ciclos "
        f"({snapshot.sorted_cycles})."
    )

    obj_sec = crud_section_id_for_title(brain_path, "OBJECTIVES", fallback="$6")
    try:
        objs = crud_read(str(brain_path), f"{obj_sec}/OBJ:*").get("entries", [])
    except Exception:
        objs = []
    if objs:
        crud_update(
            str(brain_path),
            f"{obj_sec}/OBJ:{objs[0].get('name')}",
            set_={
                "success": "synced",
                "updated": ts,
                "event": "brain.reconcile",
            },
            force=True,
        )
    else:
        result["errors"].append("brain has no OBJ entry in OBJECTIVES")
        crud_add(
            str(brain_path),
            obj_sec,
            "OBJ",
            "sync",
            {
                "name": "sync",
                "goal": goal,
                "status": "current",
                "success": "synced",
                "survive": "work",
                "updated": ts,
                "event": "brain.reconcile",
            },
            create_section=True,
            force=True,
        )
    result["reconciled"] = True

    # Upsert real count metrics into $11/KNW (issue: KNW metrics
    # were frozen because reconcile never wrote them).
    try:
        from arqux.cortex.atomic import atomic_write_json as _awj
        from arqux.cortex.reader import cortex_to_dict as _c2d
        _doc = _c2d(brain_path.read_text(encoding="utf-8"))
        if _upsert_metrics(_doc,
                           recompute_brain_metrics(project_root),
                           ts):
            _awj(_doc, str(brain_path))
    except Exception as _exc:
        result["errors"].append(f"metrics upsert failed: {_exc!r}")
        result["reconciled"] = False


def _sync_meta_dom(
    result: dict[str, Any],
    ws_root: Path | None,
    project_root: Path,
    is_workspace_root: bool,
    snapshot: _ReconcileSnapshot,
    ts: str,
) -> None:
    """Step 4 — sync the ``DOM:<project>`` row in the meta-brain (always)."""
    from arqux.state import crud_update

    try:
        if ws_root is not None:
            meta_brain = ws_root / "meta-brain.cortex"
            if meta_brain.exists():
                if "meta_deduplication" not in result:
                    result["meta_deduplication"] = _dedupe_meta_dom(meta_brain)
                dom_updates = {
                    "updated": ts,
                    "last_event": "brain.reconcile",
                    "blueprints_done": str(snapshot.bp_counts.get("done", 0)),
                    "blueprints_draft": str(snapshot.bp_counts.get("draft", 0)),
                    "blueprints_cancelled": str(snapshot.bp_counts.get("cancelled", 0)),
                    "blueprints_completed": str(snapshot.bp_counts.get("review", 0)),
                    "tests": str(snapshot.test_count),
                    "open_cycles": str(len(snapshot.open_cycles)),
                    "closed_cycles": str(len(snapshot.closed_cycles)),
                    "total_blueprints": str(snapshot.total_blueprints),
                }

                if is_workspace_root:
                    dom_name = _meta_self_dom(meta_brain) or _project_name(project_root)
                else:
                    dom_name = _project_name(project_root)
                try:
                    _upsert_meta_dom(meta_brain, dom_name, project_root)
                except Exception:
                    logger.debug("reconcile: could not create DOM:%s (continuing)", dom_name)

                crud_update(
                    str(meta_brain),
                    f"{_meta_registry_sec(meta_brain)}/DOM:{dom_name}",
                    set_=dom_updates,
                    force=True,
                )
                result["meta_synced"] = True
    except Exception as e:
        result["errors"].append(f"Failed to sync meta-brain: {e}")
        result["reconciled"] = False


def _wrk_coherence(
    project_root: Path,
    ws_root: Path,
    is_workspace_root: bool,
) -> dict[str, Any]:
    """Read-only comparison of meta-brain pointer vs project WRK (BLP-009)."""
    result: dict[str, Any] = {
        "checked": False,
        "in_sync": True,
        "divergences": [],
    }
    try:
        from .core.state._crud import crud_read, crud_section_id_for_title

        meta_brain = ws_root / "meta-brain.cortex"
        if not meta_brain.exists():
            result.update(
                checked=True, in_sync=False, divergences=["meta_brain_missing"]
            )
            return result
        ac = crud_section_id_for_title(meta_brain, "ACTIVE_CONTEXT", fallback="$7")
        p_entries = crud_read(str(meta_brain), f"{ac}/WRK:last_touch").get("entries", [])
        if not p_entries:
            # Legacy name — workspaces written before the last_touch rename.
            p_entries = crud_read(str(meta_brain), f"{ac}/WRK:current").get("entries", [])
        pointer = p_entries[0].get("value", {}) if p_entries else {}
        if not pointer:
            result.update(
                checked=True, in_sync=False, divergences=["workspace_pointer_missing"]
            )
            return result
        result["pointer"] = {
            k: pointer.get(k)
            for k in ("name", "agent", "project", "scope", "blp", "ses", "project_root", "updated")
        }
        result["checked"] = True
        if is_workspace_root:
            return result

        proj = project_root.parent if project_root.name == ".arqux" else project_root
        brain = proj / ".arqux" / "brain.cortex"
        if not brain.exists():
            result["divergences"].append("project_brain_missing")
            result["in_sync"] = False
            return result
        acp = crud_section_id_for_title(brain, "ACTIVE_CONTEXT", fallback="$7")
        w_entries = crud_read(str(brain), f"{acp}/WRK:current").get("entries", [])
        wrk = w_entries[0].get("value", {}) if w_entries else {}
        result["project_wrk"] = {
            k: wrk.get(k)
            for k in ("name", "phase", "current", "event", "ses", "blp", "updated")
            if k in wrk
        }
        if not wrk:
            result["divergences"].append("project_wrk_missing")
            result["in_sync"] = False
            return result

        def _norm(value: object) -> str:
            return re.sub(r"[^a-z0-9]+", "_", str(value or "").casefold()).strip("_")

        declared = _project_name(proj)
        ptr_proj = pointer.get("project")
        if ptr_proj and _norm(ptr_proj) != _norm(declared):
            result["divergences"].append(f"project:{ptr_proj}!={declared}")
        for field in ("ses", "blp"):
            left = str(pointer.get(field) or "").strip()
            right = str(wrk.get(field) or "").strip()
            if left and right and left != right:
                result["divergences"].append(f"{field}:{left}!={right}")
        result["in_sync"] = not result["divergences"]
    except Exception as exc:  # noqa: BLE001 — report, never mutate
        result["checked"] = False
        result["in_sync"] = False
        result["errors"] = [str(exc)]
    return result


def reconcile_brain(project_root: Path) -> dict[str, Any]:
    """Reconcile brain.cortex persistent state with filesystem reality.

    Scans all cycles and blueprints, counts by status, and updates:
    - For project root: brain.cortex OBJECTIVES: an existing entry keeps its
      operator-authored goal/status/survive — only success/updated/event
      are refreshed; a generic goal is created only when no OBJ exists
    - For workspace root: meta-brain.cortex FOCUS: an existing
      FCS:current keeps its what/priority/status — only updated/event
      are refreshed; a generic FCS is created only when absent
    - For both: meta-brain.cortex REGISTRY/DOM:<project>: counts if meta-brain exists

    Returns dict with reconciliation report.
    """
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    result: dict[str, Any] = {
        "reconciled": False,
        "discrepancies": [],
        "metrics": {},
        "errors": [],
    }

    # 1. Scan filesystem
    try:
        snapshot = _collect_reconcile_metrics(project_root)
        result["metrics"] = _snapshot_metrics(snapshot)

        # 2. Determine context: workspace root vs project root
        from arqux.state import find_workspace_root

        ws_root = find_workspace_root(start=project_root)
        if ws_root is None:
            result["errors"].append("workspace root not found")
            return result

        # workspace root is .arqux/ directory; project_root is its parent
        # When project_root == ws_root.parent, we're at workspace context
        is_workspace_root = (ws_root.parent == project_root)

        # 3. Update brain or meta-brain based on context
        if is_workspace_root:
            _refresh_workspace_focus(result, ws_root, snapshot, ts)
        else:
            _refresh_project_objective(result, project_root, snapshot, ts)

        # 4. Sync to meta-brain DOM:<project> (always)
        _sync_meta_dom(
            result, ws_root, project_root, is_workspace_root, snapshot, ts
        )

        # 5. Read-only coherence report between workspace pointer and project WRK
        result["wrk_coherence"] = _wrk_coherence(
            project_root, ws_root, is_workspace_root
        )

    except Exception as e:
        result["errors"].append(f"Reconciliation failed: {e}")
        result["reconciled"] = False
    return result


def reconcile_cycle(project_root: Path, cycle_id: str) -> dict[str, Any]:
    """Reconcile a single cycle's MANIFEST.md with filesystem reality.

    Scans BLPs and tasks in the cycle, updates §6 (BLP index table)
    and §7 (metrics counts) in the cycle's MANIFEST.md.

    This is the automatic reconciliation that runs after every mutation
    at task and blueprint level. Always keeps the cycle MANIFEST fresh.

    Returns dict with reconciliation report.
    """
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    result: dict[str, Any] = {
        "reconciled": False,
        "cycle_id": cycle_id,
        "metrics": {},
        "errors": [],
    }

    # Callers pass either the project root or the .arqux/ directory
    # (find_project_root returns .arqux/). Normalize to the project root
    # so the cycles lookup below is correct (BLP-003).
    project_root = project_root.parent if project_root.name == ".arqux" else project_root

    cycles_dir = project_root / ".arqux" / "cycles"
    cdir = cycles_dir / cycle_id
    if not cdir.is_dir():
        result["errors"].append(f"cycle directory not found: {cycle_id}")
        return result

    manifest_path = cdir / "MANIFEST.md"
    if not manifest_path.exists():
        result["errors"].append(f"MANIFEST.md not found for {cycle_id}")
        return result

    # 1. Scan BLPs in this cycle
    bp_counts, bp_rows = _scan_cycle_blueprints(cdir / "blueprints")

    # 2. Scan tasks in this cycle
    task_counts = _scan_cycle_tasks(cdir / "tasks")

    total_blps = sum(bp_counts.values())
    total_tasks = sum(task_counts.values())

    result["metrics"] = {
        "total_blueprints": total_blps,
        "blueprints_by_status": bp_counts,
        "total_tasks": total_tasks,
        "tasks_by_status": task_counts,
    }

    # 3. Build §6 BLP table
    section_6 = _build_blp_index(bp_rows)

    # 4. Build §7 metrics
    section_7 = _build_cycle_metrics(
        bp_counts, task_counts, total_blps, total_tasks
    )

    # 5. Rewrite MANIFEST.md sections
    _rewrite_manifest(
        manifest_path, section_6, section_7, bp_counts, project_root, ts, result
    )

    return result
