"""Project-level discovery and context helpers."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ...constants import ARQUX_DIR, BRAIN_CORTEX, META_BRAIN_CORTEX

# BLP-fix (T-005/G-9): _HAS_CODEC_CORTEX / _cc_* are defined in
# core.state.__init__ (as None when CODEC-CORTEX is absent), so a
# top-level 'from . import' is safe and no longer circular.
from . import _HAS_CODEC_CORTEX, _cc_parser

#: Name of the session context file inside ``.arqux/``.
CONTEXT_CORTEX: str = "context.cortex"
#: Per-execution context pointers (``.arqux/contexts/<exec>.cortex``).
CONTEXTS_DIR: str = "contexts"


# --- CORTEX file parsing (legacy fallback) -----------------------------------

_SECTION_RE = re.compile(r"^# ([A-Z][A-Z_]+)\s*$", re.MULTILINE)

_LEADING_GARBAGE = "\ufeff \t\r\n"


class CortexParseError(RuntimeError):
    """A sigil-format artifact that cannot be parsed by the strict codec.

    Callers must not degrade to the legacy YAML parser: doing so returned an
    empty document and let the next mutation wipe the artifact's metadata
    (issue 2026-11-20).
    """


def _is_sigil_text(text: str) -> bool:
    """True when *text* starts a sigil document, tolerating BOM/whitespace
    and the optional leading ``$INTEGRITY`` seal (BLP-002)."""
    from ...security import strip_integrity_header

    lead = strip_integrity_header(text.lstrip(_LEADING_GARBAGE))
    return lead.startswith("$") and "$0" in lead[:40]


def parse_cortex_file(path: Path) -> tuple[dict[str, Any], str]:
    """Parse a CORTEX file: YAML frontmatter + body.

    Returns (frontmatter_dict, body_text).

    If CODEC-CORTEX is available and the file is in canonical format,
    the parsing delegates to the full parser.
    """
    text = path.read_text(encoding="utf-8")

    # Try CODEC-CORTEX parser first for canonical .cortex files.
    if _HAS_CODEC_CORTEX and _is_sigil_text(text):
        try:
            doc = _cc_parser.parse_cortex(text, path=str(path))
            fm: dict[str, Any] = {"document": path.stem, "sections": len(doc.sections)}
            # Extract task metadata if this is a task file (has WRK:task entry).
            task_fm: dict[str, Any] = {}
            found_task = False
            for sec in doc.sections:
                for e in (sec.entries or []):
                    if e.sigil == "WRK" and e.name == "task":
                        task_fm = {
                            "id": e.value.get("id", ""),
                            "status": e.value.get("status", ""),
                            "governor": e.value.get("governor", ""),
                            "assignee": e.value.get("assignee", ""),
                            "priority": e.value.get("priority", "medium"),
                            "complexity": e.value.get("complexity", "standard"),
                            "cycle": e.value.get("cycle", ""),
                            "created": e.value.get("created", ""),
                            "updated": e.value.get("updated", ""),
                        }
                        if not task_fm["id"]:
                            task_fm["id"] = path.stem
                        fm.update(task_fm)
                        found_task = True
                        break
                if found_task:
                    break
            # Fallback: try to extract id from filename
            if not fm.get("id"):
                fm["id"] = path.stem
            # Serialize sections back to a markdown-like body with # SECTION headers
            # that parse_brain_sections can read.
            sigil_section_map = {
                "IDENTITY": None, "FOCUS": "FOCUS", "OBJECTIVES": "OBJECTIVES",
                "SESSIONS": "SESSIONS", "HANDOFFS": "HANDOFFS", "PULSE": "PULSE",
                "LESSONS": "LESSONS", "ACTIVE_CONTEXT": "ACTIVE_CONTEXT",
                "RISKS": "RISKS", "KNOWLEDGE": "KNOWLEDGE",
                "CONCURRENCY": "CONCURRENCY",
                "TASK": None, "WORKSPACE": None,
                "META-BRAIN": None, "PROJECTS": None, "CYCLE": None,
                "PRECONDITIONS": "PRE", "PROCEDURE": "PROC",
                "ACCEPTANCE": "AC", "BLOCKERS": "BLK",
                "OBJECTIVE": "OBJ", "NOTE": "NOTE", "EVIDENCE": "EVIDENCE",
            }
            body_parts = []
            for sec in doc.sections:
                sec_title = (sec.title or sec.id).upper()
                target = sigil_section_map.get(sec_title, sec_title)
                if target is None:
                    continue
                body_parts.append(f"# {target}")
                body_parts.append("")
                for entry in sec.entries:
                    val = entry.value
                    if isinstance(val, dict):
                        parts = []
                        for k, v in val.items():
                            parts.append(f"{k}={v}")
                        body_parts.append("- " + ", ".join(parts))
                    elif val:
                        body_parts.append(str(val))
                body_parts.append("")
            return fm, "\n".join(body_parts)
        except Exception as exc:  # noqa: BLE001
            # AXM:silent_corruption — a sigil artifact that the strict parser
            # cannot read must NOT degrade to the legacy YAML parser, which
            # returns {} and lets the next mutation rewrite the file with empty
            # metadata (issue 2026-11-20, G006 duplicate format).
            raise CortexParseError(
                f"cannot parse sigil-format artifact {path}: {exc}. "
                "Refusing to degrade to the legacy parser."
            ) from exc
    elif _is_sigil_text(text):
        # Sigil-format file but no codec: broken install — fail closed
        # instead of feeding sigil text to the legacy YAML parser.
        raise RuntimeError(
            "CODEC-CORTEX is required. Install with: pip install codec-cortex>=1.0,<1.1"
        )

    # Legacy YAML frontmatter parser.
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    fm_text = parts[1].strip()
    body = parts[2].strip()
    fm: dict[str, Any] = {}
    for line in fm_text.splitlines():
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        value = value.strip()
        if value.startswith("[") and value.endswith("]"):
            value = [v.strip() for v in value[1:-1].split(",") if v.strip()]
        fm[key.strip()] = value
    return fm, body


# --- Discovery -------------------------------------------------------------


@dataclass
class WorkspaceRoot:
    path: Path
    manifest: dict[str, Any] = field(default_factory=dict)


def find_workspace_root(start: Path | str | None = None) -> Path | None:
    """Walk up from `start` (default: cwd) looking for `.<product>/meta-brain.cortex`."""
    cursor = Path(start or os.getcwd()).resolve()
    target_dir = ARQUX_DIR
    target_file = META_BRAIN_CORTEX

    while True:
        candidate = cursor / target_dir / target_file
        if candidate.exists():
            return cursor / target_dir
        if cursor.parent == cursor:
            return None
        cursor = cursor.parent


def list_registered_projects(arqux_dir: Path | str) -> list[dict[str, str]]:
    """Project DOM entries from the workspace meta-brain, with absolute paths.

    ``arqux_dir`` is the workspace ``.arqux/`` directory (the value returned by
    :func:`find_workspace_root`). Relative paths are resolved against the
    workspace base so every entry is actionable. An entry without both ``name``
    and ``path`` is not a project registration and is skipped.

    Subprojects live outside the workspace root (e.g.
    ``EXPERTA/subproyectos/Prestadores_Conectados``); the listing must carry
    that path or the caller is forced to search the filesystem (issue
    2026-12-01).
    """
    meta_path = Path(arqux_dir) / META_BRAIN_CORTEX
    if not meta_path.exists():
        return []
    try:
        text = meta_path.read_text(encoding="utf-8")
    except OSError:
        return []

    base = Path(arqux_dir).parent
    projects: list[dict[str, str]] = []
    for match in re.finditer(r"DOM:\w+\s*\{([^}]*)\}", text):
        body = match.group(1)
        name_match = re.search(r'name:"([^"]*)"', body)
        path_match = re.search(r'path:"([^"]*)"', body)
        if not name_match or not path_match:
            continue
        raw_path = path_match.group(1).strip()
        if not raw_path:
            continue
        candidate = Path(raw_path)
        if not candidate.is_absolute():
            raw_path = str((base / candidate).resolve())
        projects.append({"name": name_match.group(1), "path": raw_path})
    return projects


def find_project_root(start: Path | str | None = None) -> Path | None:
    """Find a project-level `.<product>/` directory (must contain brain.cortex).

    First walks up from *start* (default: cwd). If that fails and *start* is None,
    falls back to resolving the project from the workspace context file
    (``.arqux/context.cortex``), which is written by ``session.context.set``.
    """
    root, _ = find_project_root_with_source(start)
    return root


def find_project_root_with_source(
    start: Path | str | None = None,
) -> tuple[Path | None, str | None]:
    """``find_project_root`` plus *how* the root was resolved.

    Returns ``(root, source)`` where source is one of:

    - ``"path"`` — walked up from an explicit *start*;
    - ``"cwd"`` — walked up from the process working directory;
    - ``"execution_pointer"`` — this execution's own context file
      (``.arqux/contexts/<exec>.cortex``);
    - ``"shared_pointer"`` — the workspace-wide ``WRK:last_touch`` /
      ``context.cortex`` slot written by whichever execution last ran
      ``session.context_set``. A project resolved from here may belong
      to ANOTHER execution entirely (issue
      2026-11-18-session-context-set-resuelven-el-proyecto-equivocado):
      consumers that surface an answer to the operator SHOULD warn.
    - ``None`` — no root found.
    """
    cursor = Path(start or os.getcwd()).resolve()
    target_dir = ARQUX_DIR

    # BC-6 fix: if start path itself ends with /.arqux, we are already inside
    # the .arqux/ directory — return it directly (no double nesting).
    if cursor.name == target_dir and (cursor / BRAIN_CORTEX).exists():
        return cursor, "path" if start is not None else "cwd"

    while True:
        candidate = cursor / target_dir / BRAIN_CORTEX
        if candidate.exists():
            return cursor / target_dir, "path" if start is not None else "cwd"
        if cursor.parent == cursor:
            break
        cursor = cursor.parent

    # Fallback: try to resolve from workspace context.cortex
    if start is not None:
        return None, None

    ws_root = find_workspace_root()
    if ws_root is None:
        return None, None

    # The per-execution pointer wins over the global one. ``context.cortex`` is
    # a single slot that any execution can overwrite: another client setting a
    # different project made a checkpoint land in the wrong brain
    # (2026-10-28, ARQUX -> Manhattan).
    for ctx_path in _context_candidates(ws_root):
        if not ctx_path.exists():
            continue
        raw = ctx_path.read_text(encoding="utf-8")
        m = re.search(r'project_root[=:]"([^"]*)"', raw)
        if not m:
            continue
        candidate = Path(m.group(1))
        if candidate.exists() and (candidate / ARQUX_DIR / BRAIN_CORTEX).exists():
            source = (
                "execution_pointer"
                if ctx_path.parent.name == CONTEXTS_DIR
                else "shared_pointer"
            )
            return candidate / ARQUX_DIR, source
    return None, None


def find_write_project_root(start: Path | str | None = None) -> Path | None:
    """Resolve the project a WRITE may target — never from the shared pointer.

    ``find_project_root`` falls back to ``.arqux/context.cortex``, the workspace
    slot any execution can overwrite. That is acceptable for reading (a stale
    answer is merely stale), but not for writing: a concurrent client left the
    slot pointing at another project and the write landed there, twice.

      * 2026-10-28: a checkpoint reached Manhattan instead of ARQUX.
      * 2026-11-14: 14 ``blueprint.update`` calls with cycle=CYCLE-16 wrote into
        CYCLE-14, and ``task.create`` wrote T-009 into CODEC-CORTEX/CYCLE-03.
        Both returned ``ok``.

    A write resolves only from unambiguous sources: an explicit ``start`` that
    contains a project brain, this execution's own pointer, or the cwd walk-up.
    The global slot is never consulted. Callers get ``None`` and must fail with
    an actionable error rather than guess (BLP task T-003).
    """
    cursor = Path(start or os.getcwd()).resolve()

    # Explicit path already inside a project.
    if cursor.name == ARQUX_DIR and (cursor / BRAIN_CORTEX).exists():
        return cursor

    # Walk up from the start path.
    probe = cursor
    while True:
        candidate = probe / ARQUX_DIR / BRAIN_CORTEX
        if candidate.exists():
            return probe / ARQUX_DIR
        if probe.parent == probe:
            break
        probe = probe.parent

    # This execution's own pointer only — never the shared workspace slot.
    ws_root = find_workspace_root()
    if ws_root is None:
        return None
    for ctx_path in _context_candidates(ws_root):
        if ctx_path in (ws_root / CONTEXT_CORTEX, ws_root / META_BRAIN_CORTEX):
            continue  # the shared slot is not a valid source for writes
        if not ctx_path.exists():
            continue
        raw = ctx_path.read_text(encoding="utf-8")
        m = re.search(r'project_root[=:]"([^"]*)"', raw)
        if not m:
            continue
        candidate = Path(m.group(1))
        if candidate.exists() and (candidate / ARQUX_DIR / BRAIN_CORTEX).exists():
            return candidate / ARQUX_DIR
    return None


def _context_candidates(ws_root: Path) -> list[Path]:
    """This execution's pointer first, then the canonical shared pointer.

    GRADIENT-12: the shared context pointer is ``WRK:last_touch`` inside
    meta-brain ACTIVE_CONTEXT — the regex ``project_root[=:]"..."`` matches
    its attrs the same way it matched the retired context.cortex entry.
    The retired ``context.cortex`` stays last as a compat read for
    workspaces that predate the meta-brain pointer.
    """
    candidates: list[Path] = []
    try:
        import hashlib

        from ...execution import authoritative_execution_key

        execution = authoritative_execution_key()
    except Exception:  # noqa: BLE001
        execution = None
    if execution:
        readable = re.sub(r"[^A-Za-z0-9._-]", "_", execution).strip("._")[:64] or "exec"
        digest = hashlib.sha256(execution.encode("utf-8")).hexdigest()[:12]
        candidates.append(ws_root / CONTEXTS_DIR / f"{readable}-{digest}.cortex")
    candidates.append(ws_root / META_BRAIN_CORTEX)
    candidates.append(ws_root / CONTEXT_CORTEX)
    return candidates
