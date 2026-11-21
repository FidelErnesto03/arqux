"""Shared parsing primitives used across ArqUX modules."""

from __future__ import annotations

import contextlib
import json
from typing import Any


def split_top_level(
    text: str,
    sep: str,
    maxsplit: int = -1,
) -> list[str]:
    """Split *text* on *sep*, ignoring separators inside quotes or brackets.

    Backslash escapes inside quoted spans are preserved. ``maxsplit`` follows
    ``str.split`` semantics (-1 means no limit).
    """
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    quote: str | None = None
    splits = 0
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and i + 1 < len(text):
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in "\"'":
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch in "[{(":
            depth += 1
        elif ch in "]})":
            depth = max(0, depth - 1)
        if ch == sep and depth == 0 and (maxsplit < 0 or splits < maxsplit):
            parts.append("".join(buf))
            buf = []
            splits += 1
            i += 1
            continue
        buf.append(ch)
        i += 1
    parts.append("".join(buf))
    return parts


def _unescape(value: str) -> str:
    return value.replace('\\"', '"').replace("\\'", "'").replace("\\\\", "\\")


def parse_attrs(
    text: str,
    *,
    lower: bool = False,
    coerce: bool = False,
) -> dict[str, Any]:
    """Parse ``{key:value, ...}`` into a dict.

    ``lower`` reproduces the semantic-validator casing; ``coerce`` reproduces
    the legacy JSON-ish coercion (bool/int/float) used by ``formats``.
    """
    if not text:
        return {}
    body = text.strip()
    if body.startswith("{") and body.endswith("}"):
        body = body[1:-1]
    out: dict[str, Any] = {}
    for part in split_top_level(body, ","):
        part = part.strip()
        if not part or ":" not in part:
            continue
        key, _, value = part.partition(":")
        key = key.strip().strip('"').strip("'")
        if coerce and any(ch.isspace() for ch in key):
            # Legacy formats_parse_attrs treated a bare body containing a colon
            # as non-attrs; do not reinterpret prose as key/value pairs.
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] in ('"', "'") and value[-1] == value[0]:
            value = value[1:-1]
            if coerce:
                value = _unescape(value)
        elif coerce:
            value = value.split()[0] if value else value
            if value == "true":
                value = True
            elif value == "false":
                value = False
            else:
                with contextlib.suppress(TypeError, ValueError):
                    value = float(value) if "." in value else int(value)
        if lower:
            key = key.lower()
            if isinstance(value, str):
                value = value.lower()
        if key:
            out[key] = value
    return out


def yaml_value(value: Any, *, json_lists: bool = False) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (list, tuple)):
        if json_lists:
            return json.dumps(value)
        if not value:
            return "[]"
        return "[" + ", ".join(str(v) for v in value) + "]"
    if isinstance(value, dict):
        return json.dumps(value)
    return str(value)


def render_cortex(
    frontmatter: dict[str, Any],
    body: str,
    *,
    json_lists: bool = False,
) -> str:
    """Render YAML frontmatter plus a CORTEX body."""
    lines: list[str] = ["---"]
    for key, value in frontmatter.items():
        lines.append(f"{key}: {yaml_value(value, json_lists=json_lists)}")
    lines.append("---")
    lines.append("")
    lines.append(body.rstrip())
    lines.append("")
    return "\n".join(lines)

