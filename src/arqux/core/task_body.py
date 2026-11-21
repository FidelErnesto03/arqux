"""Single task-body parser shared by render (formats) and execution (task)."""

from __future__ import annotations

import re
from typing import Any

_TITLE_MAP = {
    "OBJECTIVE": "OBJ",
    "PRECONDITIONS": "PRE",
    "PROCEDURE": "PROC",
    "ACCEPTANCE": "AC",
    "BLOCKERS": "BLK",
    "NOTE": "NOTE",
    "EVIDENCE": "EVIDENCE",
}


def _parse_sections(text: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    current_key: str | None = None
    current_lines: list[str] = []

    def _flush() -> None:
        if current_key and current_lines:
            chunk = "\n".join(current_lines).strip()
            if not chunk:
                return
            previous = sections.get(current_key, "")
            sections[current_key] = (
                f"{previous}\n{chunk}".strip() if previous else chunk
            )

    for line in text.splitlines():
        md = re.match(r"^#\s*(\w+)", line)
        cx = re.match(r"^\$\d+:\s*([A-Za-z ]+?)\s*$", line)
        if md:
            _flush()
            current_key = md.group(1).upper()
            current_lines = []
        elif cx:
            _flush()
            current_key = _TITLE_MAP.get(cx.group(1).strip().upper())
            current_lines = []
        elif current_key:
            current_lines.append(line)
    _flush()
    return sections


def _parse_lists(text: str) -> dict[str, Any]:
    out: dict[str, Any] = {
        "obj": "",
        "pre": [],
        "proc": [],
        "ac": [],
        "blk": [],
        "note": [],
        "evidence": [],
    }

    cortex_obj = re.search(r'^OBJ:objective\{text:"(.*)"\}\s*$', text, re.MULTILINE)
    if cortex_obj:
        out["obj"] = cortex_obj.group(1)
    for step in re.finditer(r'^STP:step\w*\{action:"(.*)"\}\s*$', text, re.MULTILINE):
        out["proc"].append(step.group(1))
    for sigil, key in (
        ("PRE", "pre"),
        ("AC", "ac"),
        ("BLK", "blk"),
        ("NOTE", "note"),
        ("EVIDENCE", "evidence"),
    ):
        section = re.search(
            rf"^\$\d+:\s*{sigil}\b(.*?)(?=^\$\d+:|\Z)",
            text,
            re.MULTILINE | re.DOTALL,
        )
        if not section:
            continue
        for entry in re.finditer(
            r"^(\w+):\w+\{(.*)\}\s*$", section.group(1), re.MULTILINE
        ):
            attrs = entry.group(2)
            match = re.search(r'(?:text|desc|value):"(.*?)"', attrs)
            out[key].append(match.group(1) if match else attrs)

    if out["obj"] or out["proc"] or out["note"] or out["evidence"]:
        return out

    current: str | None = None
    for line in text.splitlines():
        match = re.match(
            r"^#\s+(OBJ|PRE|PROC|AC|BLK|NOTE|EVIDENCE)\s*$", line.strip()
        )
        if match:
            current = match.group(1).lower()
            continue
        if current is None:
            continue
        line = line.strip()
        if not line:
            continue
        if current == "obj":
            out["obj"] = (out["obj"] + " " + line).strip() if out["obj"] else line
        else:
            cleaned = re.sub(r"^[-\d.]+\s*", "", line)
            out[current].append(cleaned)
    return out


def parse_task_body(text: str) -> dict[str, Any]:
    """Return both views: render sections and executable lists."""
    return {"sections": _parse_sections(text), **_parse_lists(text)}
