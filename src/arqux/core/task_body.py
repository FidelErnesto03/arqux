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
            # fail_task appends "# BLOCK (<ts>)\\n<reason>" — there is no
            # BLOCK renderer, so without this the reason was dropped on the
            # next rewrite. Fold it into NOTE so it survives as AUD:note.
            if current_key == "BLOCK":
                current_key = "NOTE"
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
    # Canonical attr carrying the human text per sigil family. Entries
    # written by task_to_cortex use condition/criterion for BLK/AC — the
    # old text|desc|value-only regex missed them and fell back to the raw
    # attrs blob, which re-emitted duplicated fields on the next write
    # (issue 2026-11-20-task-update-degrada).
    attr_for_key = {
        "pre": "text", "ac": "criterion", "blk": "condition",
        "note": "text", "evidence": "text",
    }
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
        primary = attr_for_key[key]
        for entry in re.finditer(
            r"^(\w+):\w+\{(.*)\}\s*$", section.group(1), re.MULTILINE
        ):
            attrs = entry.group(2)
            match = re.search(
                rf'(?:{primary}|text|desc|value|condition|criterion):"(.*?)"',
                attrs,
            )
            value = match.group(1) if match else attrs
            if key == "blk":
                # Corrupted files carry the action INSIDE the condition
                # string ("… action=HALT_AND_REPORT"); task_to_cortex
                # re-adds the field, so strip every embedded remnant —
                # same loop semantics as the formats.py renderer (the
                # rightmost/real attr wins there; here we only clean the
                # value). \b avoids truncating "transaction:" tails.
                while True:
                    cleaned = re.sub(
                        r'[,;]?\s*\baction\s*[:=]\s*"?[A-Za-z_]\w*"?\s*$',
                        "", value,
                    ).rstrip(" ,;")
                    if cleaned == value:
                        break
                    value = cleaned
            out[key].append(value)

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
