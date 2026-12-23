"""Durable assignment store: <project>/.arqux/coordination.cortex (BLP-017)."""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .brain_paths import brain_path
from .concurrency import reentrant_file_lock
from .state import cortex_write

ASSIGNMENT_FIELDS = (
    "assignment_id",
    "session_id",
    "title",
    "objective",
    "scope",
    "owner_agent",
    "requested_by",
    "status",
    "work_kind",
    "reason",
    "evidence_refs",
    "transferred_from",
    "operation_ref",
    "created_at",
    "updated_at",
    "closed_at",
    "revision",
)

_LINE_RE = re.compile(r"^ASN:([A-Za-z0-9_.-]+)\{(.*)\}\s*$")
_FIELD_RE = re.compile(r'([A-Za-z0-9_]+):"((?:[^"\\]|\\.)*)"')
_GLOSSARY = """$0
$0:format{cortex:1.0, encoding:UTF-8}

# -- $0: COORDINATION LOCAL GLOSSARY --
ASN:assignment{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"Formal assignment", open:true}
"""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def coordination_path(project_root: Path | str) -> Path:
    return brain_path(project_root).parent / "coordination.cortex"


def _lock_path(path: Path) -> Path:
    return path.with_name(path.name + ".lock")


def _escape(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        value = ",".join(str(v) for v in value)
    return str("" if value is None else value).replace("\\", "\\\\").replace('"', "'").replace("\n", " ").strip()


def _serialize(assignments: list[dict[str, Any]]) -> str:
    lines = [_GLOSSARY.rstrip("\n"), "", "$1: ASSIGNMENTS"]
    for item in assignments:
        attrs = ",".join(f'{key}:"{_escape(item.get(key, ""))}"' for key in ASSIGNMENT_FIELDS)
        lines.append(f'ASN:{item["assignment_id"]}{{{attrs}}}')
    return "\n".join(lines) + "\n"


def _parse(text: str) -> list[dict[str, Any]]:
    assignments: list[dict[str, Any]] = []
    in_assignments = False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("$1"):
            in_assignments = True
            continue
        if line.startswith("$0") or line.startswith("<!--"):
            in_assignments = False
            continue
        if not in_assignments:
            continue
        m = _LINE_RE.match(line)
        if not m:
            continue
        item: dict[str, Any] = {"assignment_id": m.group(1)}
        for key, value in _FIELD_RE.findall(m.group(2)):
            item[key] = value.replace('\\"', '"').replace("\\\\", "\\")
        refs = str(item.get("evidence_refs") or "")
        item["evidence_refs"] = [r.strip() for r in refs.split(",") if r.strip()]
        if "revision" in item:
            try:
                item["revision"] = int(item["revision"])
            except (TypeError, ValueError):
                item["revision"] = 1
        assignments.append(item)
    return assignments


def list_assignments(project_root: Path | str) -> list[dict[str, Any]]:
    path = coordination_path(project_root)
    if not path.exists():
        return []
    with reentrant_file_lock(_lock_path(path)):
        return _parse(path.read_text(encoding="utf-8"))


def get_assignment(project_root: Path | str, assignment_ref: str) -> dict[str, Any] | None:
    for item in list_assignments(project_root):
        if item.get("assignment_id") == assignment_ref:
            return item
    return None


def _next_id(assignments: list[dict[str, Any]]) -> str:
    highest = 0
    for item in assignments:
        m = re.match(r"^ASN(\d+)$", str(item.get("assignment_id") or ""))
        if m:
            highest = max(highest, int(m.group(1)))
    return f"ASN{highest + 1:03d}"


def _write(project_root: Path | str, path: Path, assignments: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    result = cortex_write(path, _serialize(assignments))
    if isinstance(result, dict) and result.get("error"):
        raise RuntimeError(str(result["error"]))


def create_assignment(
    project_root: Path | str,
    *,
    session_id: str,
    title: str,
    objective: str,
    scope: str,
    owner_agent: str,
    requested_by: str,
    work_kind: str,
    operation_ref: str = "",
) -> tuple[dict[str, Any], bool]:
    path = coordination_path(project_root)
    with reentrant_file_lock(_lock_path(path)):
        assignments = _parse(path.read_text(encoding="utf-8")) if path.exists() else []
        if operation_ref:
            for existing in assignments:
                if existing.get("operation_ref") == operation_ref:
                    return existing, False
        now = _now()
        item = {
            "assignment_id": _next_id(assignments),
            "session_id": session_id,
            "title": title,
            "objective": objective,
            "scope": scope,
            "owner_agent": owner_agent,
            "requested_by": requested_by,
            "status": "requested",
            "work_kind": work_kind,
            "reason": "",
            "evidence_refs": [],
            "transferred_from": "",
            "operation_ref": operation_ref,
            "created_at": now,
            "updated_at": now,
            "closed_at": "",
            "revision": 1,
        }
        assignments.append(item)
        _write(project_root, path, assignments)
        return item, True


def update_assignment(
    project_root: Path | str,
    assignment_id: str,
    mutator: Callable[[dict[str, Any]], None],
) -> dict[str, Any] | None:
    path = coordination_path(project_root)
    with reentrant_file_lock(_lock_path(path)):
        assignments = _parse(path.read_text(encoding="utf-8")) if path.exists() else []
        target = next((a for a in assignments if a.get("assignment_id") == assignment_id), None)
        if target is None:
            return None
        before = dict(target)
        mutator(target)
        target["updated_at"] = _now()
        target["revision"] = int(before.get("revision") or 1) + 1
        _write(project_root, path, assignments)
        return target
