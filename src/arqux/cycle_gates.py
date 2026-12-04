"""Single source for cycle quality gates (G-03).

The canonical declaration is the §9 table of MANIFEST.md. Frontmatter
``has_*``/``aligns_*`` keys are only a fallback for legacy manifests.
"""

from __future__ import annotations

import re
from typing import Any

_SECTION_9 = re.compile(r"^##\s*§?9[^\n]*\n(.*?)(?=^##\s|\Z)", re.M | re.S)
_ROW = re.compile(r"^\|\s*([A-Za-z0-9_]+)\s*\|\s*([^|]+?)\s*\|", re.M)
_BLOCK = re.compile(r"quality_gates@\s*:\s*\{(.*?)\}", re.S)
_PAIR = re.compile(r"([A-Za-z0-9_]+)\s*:\s*(true|false)")
_TRUE = {"✅", "true", "True", "sí", "si"}
_FALSE = {"☐", "❌", "false", "False", "no"}


def parse_cycle_gates(
    content: str, frontmatter: dict[str, Any] | None = None
) -> tuple[dict[str, bool], str]:
    """Return ``(gates, source)`` with §9 preferred over frontmatter."""
    gates: dict[str, bool] = {}
    section = _SECTION_9.search(content or "")
    if section:
        for name, mark in _ROW.findall(section.group(1)):
            if name.lower() == "compuerta":
                continue
            value = mark.strip()
            if value in _TRUE:
                gates[name] = True
            elif value in _FALSE:
                gates[name] = False
        if gates:
            return gates, "§9"

    block = _BLOCK.search(content or "")
    if block:
        for name, value in _PAIR.findall(block.group(1)):
            gates[name] = value == "true"
    if frontmatter:
        for key, value in frontmatter.items():
            if key.startswith(("has_", "aligns_")):
                gates.setdefault(
                    key, str(value).rstrip(",").strip('"').lower() == "true"
                )
    return gates, "frontmatter" if gates else "none"
