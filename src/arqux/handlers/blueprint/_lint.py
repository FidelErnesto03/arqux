"""One-call structural lint for Blueprints and cycle manifests (issue 2026-12-09 C1).

The lint exists so an agent never needs a native shell read of a governance
file to answer questions like "are all 18 sections present, are the markers
balanced, how many placeholders remain, which gates are pending, how many
diagrams validate?". It is read-only and channel-agnostic.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any

from ...constants import BLUEPRINTS_DIR
from ._helpers import QUALITY_GATES, _read_quality_gates

_BLP_EXPECTED = ["BLP:TITLE", *[f"BLP:{i}" for i in range(1, 19)]]
_CYCLE_EXPECTED = [f"CYCLE:{i}" for i in range(1, 10)]
_BLP_MARKER_OPEN = re.compile(r"<!--\s*(BLP:[A-Z0-9]+)\s*-->")
_BLP_MARKER_CLOSE = re.compile(r"<!--\s*/(BLP:[A-Z0-9]+)\s*-->")
_CYCLE_MARKER_OPEN = re.compile(r"<!--\s*(CYCLE:\d+)\s*-->")
_CYCLE_MARKER_CLOSE = re.compile(r"<!--\s*/(CYCLE:\d+)\s*-->")
_SECTION_HEAD = re.compile(r"(?m)^##\s*§\s*(\d+)\s*[:—-]?\s*(.*)$")
_BLP_MARKER_SCAN = re.compile(r"<!--\s*(/?)(BLP:[A-Z0-9]+)\s*-->")
_CYCLE_MARKER_SCAN = re.compile(r"<!--\s*(/?)(CYCLE:\d+)\s*-->")


def _section_flex(body: str, number: int) -> str:
    """Section text tolerating ``## § 7 —``/``## §7:`` variants."""
    match = re.search(
        rf"(?m)^##\s*§\s*{number}\s*[:—-].*?(?=^##\s*§\s*\d+|\Z)",
        body,
        re.DOTALL,
    )
    return match.group(0) if match else ""


def _markers_ordered(text: str, scan) -> bool:
    """True when opens/closes nest correctly (no crossed or orphan pairs)."""
    stack: list[str] = []
    for match in scan.finditer(text):
        closing, name = match.group(1), match.group(2)
        if not closing:
            stack.append(name)
        else:
            if not stack or stack[-1] != name:
                return False
            stack.pop()
    return not stack


_TASK_LINE = re.compile(
    r"(?m)^\s*-\s*\[([ ~x])\]\s*\*\*(T-\d+(?:\.\d+)?):\*\*\s*(.*)$"
)
_BLP_NNN = re.compile(r"\bBLP-NNN\b")


def _marker_report(text: str, expected: list[str], open_re, close_re, scan) -> dict[str, Any]:
    opens = open_re.findall(text)
    closes = close_re.findall(text)
    open_count = Counter(opens)
    close_count = Counter(closes)
    names = sorted(set(expected) | set(open_count) | set(close_count))
    pairs = {
        name: {"open": open_count.get(name, 0), "close": close_count.get(name, 0)}
        for name in names
    }
    duplicated = sorted(
        name for name, counts in pairs.items()
        if counts["open"] > 1 or counts["close"] > 1
    )
    unbalanced = sorted(
        name for name, counts in pairs.items() if counts["open"] != counts["close"]
    )
    missing = sorted(name for name in expected if pairs.get(name, {}).get("open", 0) == 0)
    unexpected = sorted(name for name in pairs if name not in expected)
    ordered = _markers_ordered(text, scan)
    return {
        "expected": len(expected),
        "open_total": len(opens),
        "close_total": len(closes),
        "pairs_total": min(len(opens), len(closes)),
        "balanced": not unbalanced and not duplicated and ordered,
        "ordered": ordered,
        "unbalanced": unbalanced,
        "duplicated": duplicated,
        "missing": missing,
        "unexpected": unexpected,
        "pairs": pairs,
    }


def _section_report(body: str, expected_count: int) -> dict[str, Any]:
    present = [int(number) for number, _title in _SECTION_HEAD.findall(body)]
    counts = Counter(present)
    duplicated = sorted(number for number, count in counts.items() if count > 1)
    missing = [number for number in range(1, expected_count + 1) if number not in counts]
    unexpected = sorted(number for number in counts if number < 1 or number > expected_count)
    titles = {
        int(number): title.strip()
        for number, title in _SECTION_HEAD.findall(body)
    }
    return {
        "expected": expected_count,
        "present": sorted(counts),
        "count": len(present),
        "duplicated": duplicated,
        "missing": missing,
        "unexpected": unexpected,
        "once_each": not duplicated and not missing and not unexpected,
        "titles": titles,
    }


def _tasks_report(body: str) -> dict[str, Any]:
    state = {" ": "pending", "~": "in_progress", "x": "done"}
    items = []
    counts = {"pending": 0, "in_progress": 0, "done": 0}
    for marker, task_id, title in _TASK_LINE.findall(_section_flex(body, 14)):
        status = state[marker]
        counts[status] += 1
        items.append({"id": task_id, "status": status, "title": title.strip()})
    return {"counts": counts, "total": len(items), "items": items}


def _gates_report(fm: dict[str, Any], body: str) -> dict[str, Any]:
    frontmatter = _read_quality_gates(fm)
    gate_section = _section_flex(body, 18)
    section_values: dict[str, bool] = {}
    for gate in QUALITY_GATES:
        match = re.search(
            rf"\|\s*{re.escape(gate)}\s*\|\s*(✅|☐|true|false)\s*\|",
            gate_section,
            re.IGNORECASE,
        )
        if match:
            section_values[gate] = match.group(1) in ("✅", "true", "True")
    section = section_values if len(section_values) == len(QUALITY_GATES) else None
    marked: list[str] = []
    pending: list[str] = []
    for gate in QUALITY_GATES:
        values = []
        if isinstance(frontmatter, dict) and gate in frontmatter:
            values.append(bool(frontmatter[gate]))
        if isinstance(section, dict) and gate in section:
            values.append(bool(section[gate]))
        if values and all(values):
            marked.append(gate)
        else:
            pending.append(gate)
    return {
        "required": list(QUALITY_GATES),
        "marked": marked,
        "pending": pending,
        "count_marked": len(marked),
        "count_pending": len(pending),
        "frontmatter": frontmatter,
        "section_table": section,
        "in_sync": (
            isinstance(frontmatter, dict)
            and isinstance(section, dict)
            and all(bool(frontmatter.get(g)) == bool(section.get(g)) for g in QUALITY_GATES)
        ),
    }


def _puml_report(bp_path: Path, body: str) -> dict[str, Any]:
    total = len(re.findall(r"@startuml", body))
    if total == 0:
        return {"total": 0, "passed": 0, "failed": 0, "checks": {}, "valid": True}
    try:
        from ..cortex.diagram import render_validate_file_handler

        out = render_validate_file_handler(str(bp_path))
        fields = getattr(out, "fields", {}) or {}
        if getattr(out, "profile", "") == "OUT-ERROR":
            return {
                "total": total, "passed": 0, "failed": total,
                "checks": {}, "valid": False, "error": out.to_text()[:240],
            }
        return {
            "total": total,
            "passed": int(fields.get("passed", 0)),
            "failed": int(fields.get("failed", 0)),
            "validator_total": int(fields.get("total", 0)),
            "checks": fields.get("checks", {}),
            "human_checks": ["D4_flow"],
            # D1/D2/D3/D5 are automated; D4 (flow completeness) is human.
            # A single failed structural check invalidates the diagram even
            # when PlantUML rendered the remaining blocks.
            "valid": (
                int(fields.get("failed", 0)) == 0
                and bool(fields.get("checks"))
                and all(bool(v) for v in (fields.get("checks") or {}).values())
            ),
        }
    except Exception as exc:  # noqa: BLE001 — lint must not fail on validator drift
        return {"total": total, "passed": 0, "failed": total, "checks": {}, "valid": False, "error": str(exc)[:240]}


def blueprint_lint(bp_path: Path, fm: dict[str, Any], body: str, root: Path) -> dict[str, Any]:
    """Structural lint of one Blueprint (read-only)."""
    from .lifecycle import _pending_placeholders

    placeholders = _pending_placeholders(bp_path, root)
    template_markers = _BLP_NNN.findall(body)
    markers = _marker_report(
        body, _BLP_EXPECTED, _BLP_MARKER_OPEN, _BLP_MARKER_CLOSE, _BLP_MARKER_SCAN
    )
    sections = _section_report(body, 18)
    tasks = _tasks_report(body)
    gates = _gates_report(fm, body)
    puml = _puml_report(bp_path, body)
    ok = (
        sections["once_each"]
        and markers["balanced"]
        and not markers["missing"]
        and not placeholders
        and not template_markers
        and not gates["pending"]
        and puml["valid"]
    )
    return {
        "blueprint_id": str(fm.get("blueprint_id") or bp_path.stem),
        "cycle": str(fm.get("cycle") or bp_path.parent.parent.name),
        "status": str(fm.get("status") or ""),
        "path": str(bp_path),
        "ok": ok,
        "sections": sections,
        "markers": markers,
        "placeholders": placeholders,
        "template_markers": template_markers,
        "gates": gates,
        "tasks": tasks,
        "puml": puml,
    }


def cycle_lint(cdir: Path, manifest: Path) -> dict[str, Any]:
    """Structural lint of one cycle MANIFEST.md (read-only)."""
    from ..cycle import MARKER_PATTERN

    text = manifest.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    body = parts[2] if len(parts) >= 3 else text
    markers = _marker_report(
        body, _CYCLE_EXPECTED, _CYCLE_MARKER_OPEN, _CYCLE_MARKER_CLOSE,
        _CYCLE_MARKER_SCAN,
    )
    sections = _section_report(body, 9)
    # Template-driven placeholders only: raw ``_..._`` scanning flags markdown
    # emphasis as an unfilled placeholder (audit 2026-12-09 D7).
    from ._helpers import _find_workspace_template

    template = _find_workspace_template(cdir, "CYCLE_MANIFEST_TEMPLATE.md")
    if template is None:
        template = Path(__file__).resolve().parents[2] / "templates" / "CYCLE_MANIFEST_TEMPLATE.md"
    template_markers = set()
    if template and template.is_file():
        template_markers = {
            f"_{m.group(1)}_" for m in MARKER_PATTERN.finditer(template.read_text(encoding="utf-8"))
        }
    placeholders = sorted(marker for marker in template_markers if marker in body)
    gates: dict[str, Any] = {}
    gate_section = _section_flex(body, 9)
    for name in (
        "has_clear_purpose", "has_explicit_scope", "has_measurable_objectives",
        "has_operational_guidelines", "has_control_points", "aligns_with_project",
    ):
        match = re.search(rf"\|\s*{re.escape(name)}\s*\|\s*(✅|☐)\s*\|", gate_section)
        gates[name] = (match.group(1) == "✅") if match else None
    try:
        from ...sync_cycle_manifest import _scan_cycle_blueprints

        _path, rows = _scan_cycle_blueprints(cdir / BLUEPRINTS_DIR)
    except Exception:  # noqa: BLE001
        rows = []
    by_status: dict[str, int] = {}
    for row in rows:
        status = str(row.get("status") or "unknown")
        by_status[status] = by_status.get(status, 0) + 1
    pending_gates = [name for name, value in gates.items() if value is not True]
    ok = (
        sections["once_each"]
        and markers["balanced"]
        and not markers["missing"]
        and not placeholders
        and not pending_gates
    )
    return {
        "cycle": cdir.name,
        "path": str(manifest),
        "ok": ok,
        "sections": sections,
        "markers": markers,
        "placeholders": placeholders,
        "gates": gates,
        "pending_gates": pending_gates,
        "blueprints": {"total": len(rows), "by_status": by_status},
    }


__all__ = ["blueprint_lint", "cycle_lint"]
