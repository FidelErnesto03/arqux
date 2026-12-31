"""Blueprint read and list handlers."""

from __future__ import annotations

import re
import stat
from pathlib import Path
from typing import Any

from ...constants import (
    BLUEPRINTS_DIR,
    CYCLES_DIR,
)
from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from ._helpers import (
    _effective_status,
    _find_blueprint,
    _read_blueprint,
    _resolve_root,
    section_hashes,
)


def _resolve_title(fm: dict, body: str | None, fallback: str) -> str:
    """Resolve a Blueprint title, tolerating an orphan frontmatter (BLP-003).

    Falls back to the body title — the ``<!-- BLP:TITLE -->`` marker first,
    then a ``# BLP-NNN:`` heading — and finally to *fallback* (the file stem).
    """
    title = fm.get("title")
    if title is not None and not isinstance(title, bool) and str(title).strip():
        return str(title).strip()
    return _body_title(body) or fallback


def _body_title(body: str | None) -> str:
    """Extract the title from a Blueprint body (BLP:TITLE marker or heading)."""
    text = body or ""
    marker = re.search(
        r"<!--\s*BLP:TITLE\s*-->(.*?)<!--\s*/BLP:TITLE\s*-->",
        text,
        re.DOTALL | re.IGNORECASE,
    )
    if marker:
        for line in marker.group(1).splitlines():
            line = line.strip()
            if not line:
                continue
            m = re.match(r"^#?\s*BLP-\d+:\s*(.*)$", line)
            if m and m.group(1).strip():
                return m.group(1).strip()
            return line.lstrip("#").strip()
    heading = re.search(r"^#\s+BLP-\d+:\s*(.+?)\s*$", text, re.MULTILINE)
    if heading and heading.group(1).strip():
        return heading.group(1).strip()
    return ""

# ---------------------------------------------------------------------------
# blueprint.read
# ---------------------------------------------------------------------------


def read_blueprint(
    bp_id: str,
    format: str = "hcortex",
    path: str | None = None,
    cycle: str | None = None,
    lint: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Read a full Blueprint; ``lint=True`` adds the one-call structural lint."""
    root = _resolve_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    # An explicit project/cycle/id may report confirmed absence, but only
    # after checking the exact directory. Generic NOT_FOUND remains ambiguous.
    if path and cycle and re.fullmatch(r"CYCLE-\d+", cycle) and re.fullmatch(r"BLP-\d+", bp_id):
        try:
            resolved_root = root.resolve(strict=True)
            requested = Path(path).resolve(strict=True)
            if requested not in (resolved_root, resolved_root.parent):
                return CortexOUT.error("project scope mismatch", code="SCOPE_MISMATCH")
            cycles_dir = resolved_root / CYCLES_DIR
            cycle_dir = cycles_dir / cycle
            bp_dir = cycle_dir / BLUEPRINTS_DIR
            for directory in (cycles_dir, cycle_dir, bp_dir):
                if not stat.S_ISDIR(directory.lstat().st_mode):
                    return CortexOUT.error("cycle or blueprint directory unavailable", code="NOT_FOUND", scope_unavailable=True)
            target = bp_dir / f"{bp_id}.md"
            try:
                target.lstat()
            except FileNotFoundError:
                return CortexOUT.error("blueprint absent", code="NOT_FOUND", absence_confirmed=True,
                                       cycle=cycle, blueprint_id=bp_id, project_root=str(resolved_root.parent))
            if not target.resolve(strict=True).is_relative_to(resolved_root):
                return CortexOUT.error("blueprint outside project", code="SCOPE_MISMATCH")
        except (OSError, ValueError):
            return CortexOUT.error("project or cycle unavailable", code="NOT_FOUND", scope_unavailable=True)

    bp_path, fm, body = _find_blueprint(root, bp_id, cycle=cycle)
    if bp_path is None:
        return CortexOUT.error(f"blueprint {bp_id} not found", code="NOT_FOUND")

    # Canonical identity: legacy BLPs may omit blueprint_id/cycle in their
    # frontmatter. ``blueprint.list`` already falls back to the file stem and
    # the directory cycle; ``blueprint.read`` must return the same identity or
    # the portal's contract check fails (issue 2026-12-02).
    if not str(fm.get("blueprint_id", "")).strip():
        fm["blueprint_id"] = bp_path.stem
    if not str(fm.get("cycle", "")).strip() and bp_path.parent.name == BLUEPRINTS_DIR:
        fm["cycle"] = bp_path.parent.parent.name

    extra: dict[str, Any] = {}
    # Revision tokens (issue 2026-12-11): blueprint.update(expected_hash=...)
    # rejects a stale write when the artifact changed since it was read.
    from ...core.protocol import content_sha256

    extra["body_hash"] = content_sha256(body.strip())
    extra["section_hashes"] = section_hashes(body)
    if bp_path.parent.name == BLUEPRINTS_DIR:
        directory_cycle = bp_path.parent.parent.name
        extra["directory_cycle"] = directory_cycle
        fm_cycle = str(fm.get("cycle", "")).strip()
        if fm_cycle and fm_cycle != directory_cycle:
            # The artifact lives in one cycle but declares another: report it,
            # never merge or silently trust the frontmatter.
            extra["cycle_mismatch"] = True
    if lint:
        from ._lint import blueprint_lint

        extra["lint"] = blueprint_lint(bp_path, fm, body, root)

    if format == "cortex":
        cortex_body = f"BLP:{bp_id}{{status:{fm.get('status','')}, cycle:{fm.get('cycle','')}, governor:{fm.get('governor','')}"
        return CortexOUT.work(cortex_body, **fm, **extra)
    else:
        return CortexOUT.work(body, **fm, **extra)


# ---------------------------------------------------------------------------
# blueprint.list
# ---------------------------------------------------------------------------


def list_blueprints(
    cycle: str | None = None,
    status: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> CortexOUT:
    """List Blueprints with optional filters.

    Paginated when ``limit`` is given: fields total, returned, offset
    and next_offset report the pagination state.
    """
    root = _resolve_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    cycles_base = root / CYCLES_DIR
    if not cycles_base.exists():
        return CortexOUT.work("no blueprints yet", blueprints=[])

    all_bps: list[tuple[dict[str, Any], str]] = []
    for cdir in sorted(cycles_base.iterdir()):
        if not cdir.is_dir():
            continue
        if cycle and cdir.name != cycle:
            continue
        bp_dir = cdir / BLUEPRINTS_DIR
        if not bp_dir.exists():
            continue
        for bp_file in sorted(bp_dir.glob("*.md")):
            if bp_file.name == "BLP_TEMPLATE.md":
                continue
            read = _read_blueprint(bp_file)
            if read is None:
                continue
            fm, body = read
            bp_status = _effective_status(fm)
            if status and bp_status != status:
                continue
            entry = {
                "id": fm.get("blueprint_id", bp_file.stem),
                "title": _resolve_title(fm, body, bp_file.stem),
                "cycle": str(fm.get("cycle", "")).strip() or cdir.name,
                "status": bp_status,
                "governor": fm.get("governor", ""),
                "executor": fm.get("executor", ""),
                "verification_loop": fm.get("verification_loop", 0),
            }
            # A file living under one cycle but declaring another is the source
            # of duplicated (cycle,id) rows (issue 2026-12-09). Surface it on
            # the row without touching the file — closed BLPs are legacy.
            if entry["cycle"] != cdir.name:
                entry["cycle_mismatch"] = True
                entry["directory_cycle"] = cdir.name
            raw_status = str(fm.get("status", "")).strip().lower()
            if raw_status != bp_status:
                entry["raw_status"] = raw_status
            all_bps.append((entry, str(bp_file.relative_to(root))))

    # One row per (cycle,id): the frontmatter cycle is authoritative, so two
    # files can collide. Report the collision explicitly instead of inflating
    # the inventory (indicators and the drill already deduplicate).
    unique: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    duplicates: list[dict[str, str]] = []
    for entry, rel in all_bps:
        key = (str(entry.get("cycle") or ""), str(entry.get("id") or ""))
        if key in seen:
            duplicates.append({"cycle": key[0], "id": key[1], "file": rel})
            continue
        seen.add(key)
        unique.append(entry)
    all_bps = unique

    try:
        offset_i = int(offset)
        limit_i = int(limit) if limit is not None else None
    except (TypeError, ValueError):
        return CortexOUT.error("limit and offset must be integers", code="INVALID_ARGS")
    if limit_i is not None and (limit_i < 1 or offset_i < 0):
        return CortexOUT.error("limit must be >= 1 and offset must be >= 0", code="INVALID_ARGS")
    if offset_i < 0:
        return CortexOUT.error("offset must be >= 0", code="INVALID_ARGS")

    total = len(all_bps)
    page = all_bps[offset_i:] if limit_i is None else all_bps[offset_i : offset_i + limit_i]
    next_offset = (
        offset_i + limit_i
        if limit_i is not None and offset_i + limit_i < total
        else None
    )

    return CortexOUT.work(
        f"blueprints: {len(page)}",
        count=len(page),
        blueprints=page,
        total=total,
        returned=len(page),
        offset=offset_i,
        next_offset=next_offset,
        duplicates_count=len(duplicates),
        duplicates=duplicates,
    )
