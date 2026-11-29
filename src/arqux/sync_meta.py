"""Workspace meta-brain: registry (DOM) records and their counters.

The workspace meta-brain carries one ``DOM:<project>`` row per governed project
in its registry section (canonical ``REGISTRY``; legacy ``PROJECTS`` /
``DOMAINS``). This module owns the rows end to end: name normalization, the
declared identity of a project, the merge of semantically duplicate rows, the
upsert, and the counter push performed after a brain mutation.

The workspace directory is a container, never a project: its self-DOM
(``path:"."`` or ``domain:"workspace"``) is recognised and left untouched.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from .sync_metrics import _count_blueprints, _count_tests

logger = logging.getLogger(__name__)


def _normalize_dom_name(name: str) -> str:
    """Normalize a project display name into a CORTEX DOM entry name.

    Convention (workspace projects.cortex / meta-brain §2): lowercase,
    ``[^a-z0-9_]`` → ``_``.  ``ARQUX`` → ``arqux``, ``Banco Familiar`` →
    ``banco_familiar``.
    """
    return re.sub(r"[^a-z0-9_]", "_", name.strip().lower())


def _project_name(project_root: Path) -> str:
    """Resolve the DOM entry name for *project_root*.

    Prefers the brain's declared identity (``$1/IDN:project{name}``);
    falls back to the directory name (parent when *project_root* is the
    ``.arqux`` directory itself).
    """
    try:
        from arqux.state import crud_read

        if project_root.name == ".arqux":
            brain_path = project_root / "brain.cortex"
            fallback = project_root.parent.name
        else:
            brain_path = project_root / ".arqux" / "brain.cortex"
            fallback = project_root.name
        if brain_path.exists():
            read = crud_read(brain_path, "$1/IDN:project")
            for entry in read.get("entries", []):
                value = entry.get("value") or {}
                declared = value.get("name") or value.get("product")
                if declared:
                    return _normalize_dom_name(str(declared))
        return _normalize_dom_name(fallback)
    except Exception:
        fallback = project_root.parent.name if project_root.name == ".arqux" else project_root.name
        return _normalize_dom_name(fallback)


def _meta_registry_sec(meta_brain_path: Path) -> str:
    """Resolve the DOM-registry section by title — canonical ``REGISTRY``
    (GRADIENT-12), legacy ``PROJECTS``/``DOMAINS``, else ``$10``."""
    from arqux.core.state._crud import crud_section_id_for_title
    for title in ("REGISTRY", "PROJECTS", "DOMAINS"):
        sec = crud_section_id_for_title(meta_brain_path, title)
        if sec:
            return sec
    return "$10"


def _upsert_meta_dom(meta_brain_path: Path, dom_name: str, project_root: Path) -> None:
    """Ensure ``DOM:<dom_name>`` exists in the meta-brain REGISTRY (create if absent)."""
    from arqux.state import crud_add, crud_read

    reg_sec = _meta_registry_sec(meta_brain_path)
    try:
        existing = crud_read(meta_brain_path, f"{reg_sec}/DOM:{dom_name}")
    except Exception:
        existing = {"entries": []}
    if existing.get("entries"):
        return
    proj_dir = project_root.parent if project_root.name == ".arqux" else project_root
    crud_add(
        meta_brain_path, reg_sec, "DOM", dom_name,
        {"name": proj_dir.name, "path": str(proj_dir), "status": "current"},
        create_section=False,
        force=True,
    )


def _dom_identity(entry: dict[str, Any]) -> tuple[str, str]:
    """Return the stable identity used to merge duplicate DOM records."""
    attrs = entry.get("attrs") or {}
    display_name = str(attrs.get("name") or entry.get("name") or "")
    return ("name", _normalize_dom_name(display_name))


def _dom_score(entry: dict[str, Any], canonical_name: str) -> tuple[int, int, int, str]:
    """Prefer canonical names, populated paths, and the newest record."""
    attrs = entry.get("attrs") or {}
    entry_name = _normalize_dom_name(str(entry.get("name") or ""))
    exact_name = int(entry_name == canonical_name)
    has_path = int(bool(str(attrs.get("path") or "").strip()))
    completeness = sum(1 for value in attrs.values() if value not in (None, ""))
    updated = str(attrs.get("updated") or "")
    return (exact_name, has_path, completeness, updated)


def _dedupe_meta_dom(meta_brain_path: Path) -> dict[str, Any]:
    """Merge semantically duplicate ``DOM`` entries in a workspace brain.

    Older sync implementations avoided exact CORTEX key collisions by adding
    suffixes to entry names (for example ``manhattan_0001_0005``).  That made
    syntactically unique entries which still described the same project.  The
    repair groups records by their declared project name, retains the newest
    canonical entry, and fills missing non-conflicting attributes from the
    historical records.  It is idempotent and writes only when a merge is
    required.
    """
    result: dict[str, Any] = {
        "duplicate_groups": 0,
        "removed": 0,
        "canonical": [],
        "changed": False,
    }
    if not meta_brain_path.exists():
        return result

    try:
        from arqux.cortex.atomic import atomic_write_json
        from arqux.cortex.reader import cortex_to_dict

        doc = cortex_to_dict(meta_brain_path.read_text(encoding="utf-8"))
    except Exception as exc:
        result["error"] = repr(exc)
        return result

    for section in doc.get("sections", []):
        if not isinstance(section, dict) or str(section.get("title") or "").upper() not in ("REGISTRY", "PROJECTS", "DOMAINS"):
            continue
        entries = section.get("entries", [])
        if not isinstance(entries, list):
            continue

        groups: dict[tuple[str, str], list[tuple[int, dict[str, Any]]]] = {}
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict) or entry.get("sigil") != "DOM":
                continue
            identity = _dom_identity(entry)
            if identity[1]:
                groups.setdefault(identity, []).append((index, entry))

        replacements: dict[int, dict[str, Any]] = {}
        removals: set[int] = set()
        for (_, canonical_name), members in groups.items():
            if len(members) < 2:
                continue
            result["duplicate_groups"] += 1
            ranked = sorted(
                members,
                key=lambda item: _dom_score(item[1], canonical_name),
                reverse=True,
            )
            keep_index, keep_entry = ranked[0]
            merged = dict(keep_entry)
            merged_attrs = dict(keep_entry.get("attrs") or {})
            # Older entries may carry domain/cycle/governor while the newer
            # metrics row carries the current counters.  Merge only missing
            # values so current metrics and timestamps remain authoritative.
            for _, candidate in ranked[1:]:
                for key, value in (candidate.get("attrs") or {}).items():
                    if key not in merged_attrs or merged_attrs[key] in (None, ""):
                        merged_attrs[key] = value
            merged["name"] = canonical_name
            merged["attrs"] = merged_attrs
            replacements[keep_index] = merged
            for index, _ in members:
                if index != keep_index:
                    removals.add(index)
            result["removed"] += len(members) - 1
            result["canonical"].append(canonical_name)

        if removals:
            rebuilt: list[dict[str, Any]] = []
            for index, entry in enumerate(entries):
                if index in removals:
                    continue
                rebuilt.append(replacements.get(index, entry))
            section["entries"] = rebuilt
            result["changed"] = True

    if result["changed"]:
        try:
            atomic_write_json(doc, str(meta_brain_path))
        except Exception as exc:
            result["error"] = repr(exc)
            result["changed"] = False
    return result


def _sync_meta_brain(
    project_root: Path,
    metrics: dict[str, Any],
    event: str,
    ts: str,
) -> None:
    """Sync metrics to the meta-brain ``DOM:<project>`` entry."""
    try:
        from arqux.state import crud_update, find_workspace_root

        search_start = project_root.parent if project_root.name == ".arqux" else project_root

        ws_root = find_workspace_root(start=search_start)
        if ws_root is None:
            logger.debug("sync_brain: workspace root not found, skipping meta-brain sync")
            return

        meta_brain_path = ws_root / "meta-brain.cortex"
        if not meta_brain_path.exists():
            logger.debug("sync_brain: meta-brain.cortex not found at %s", meta_brain_path)
            return

        dom_name = _project_name(project_root)

        _dedupe_meta_dom(meta_brain_path)

        dom_updates: dict[str, Any] = {"updated": ts, "last_event": event}

        try:
            bp_counts = _count_blueprints(project_root)
            dom_updates["blueprints_done"] = str(bp_counts.get("done", 0))
            dom_updates["blueprints_draft"] = str(bp_counts.get("draft", 0))
            dom_updates["blueprints_cancelled"] = str(bp_counts.get("cancelled", 0))
            dom_updates["blueprints_completed"] = str(bp_counts.get("review", 0))
        except Exception:
            logger.debug("sync_brain: failed to count blueprints, using metric values (continuing)")
            for key in ("blueprints_done", "blueprints_draft",
                        "blueprints_cancelled", "blueprints_completed"):
                if key in metrics:
                    dom_updates[key] = str(metrics[key])

        try:
            test_count = _count_tests(project_root)
            dom_updates["tests"] = str(test_count)
        except Exception:
            logger.debug("sync_brain: failed to count tests, using metric values (continuing)")

        # handlers is a canonical computed surface (scripts/check_surfaces.py),
        # not a passed metric — keep the DOM count live after any mutation.
        try:
            from arqux.handlers import handler_count

            dom_updates["handlers"] = str(handler_count())
        except Exception:
            logger.debug("sync_brain: failed to count handlers, using metric value (continuing)")

        for key, value in metrics.items():
            if key in ("handlers", "tasks_done", "tasks_active", "cycles_closed"):
                dom_updates[key] = str(value)

        try:
            _upsert_meta_dom(meta_brain_path, dom_name, project_root)
        except Exception:
            logger.debug("sync_brain: could not create DOM:%s (continuing)", dom_name)

        reg_sec = _meta_registry_sec(meta_brain_path)
        crud_update(
            str(meta_brain_path),
            f"{reg_sec}/DOM:{dom_name}",
            set_=dom_updates,
            force=True,
        )
    except Exception:
        logger.exception("sync_brain: failed to sync meta-brain @ DOM:<project> (continuing)")


def _meta_self_dom(meta_brain: Path) -> str | None:
    """Return the name of the workspace's self-DOM entry (``path:"."`` or
    ``domain:"workspace"``) in the meta-brain, or None if absent."""
    try:
        from arqux.state import crud_read

        doms = crud_read(
            meta_brain, f"{_meta_registry_sec(meta_brain)}/DOM:*"
        ).get("entries", [])
        for entry in doms:
            value = entry.get("value") or {}
            if value.get("path") == "." or value.get("domain") == "workspace":
                return entry.get("name")
    except Exception:
        pass
    return None
