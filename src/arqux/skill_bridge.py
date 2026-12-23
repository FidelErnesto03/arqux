"""Agent Skills bridge — project the SKILL-CORTEX 1.0 canon to standard SKILL.md.

The `.skill.md` CORTEX document remains the normative canon. This module only
generates the thin distribution wrapper expected by Agent Skills clients:
YAML frontmatter (`name`, `description`, `license`, `metadata.version`) plus
the CORTEX body.
"""

from __future__ import annotations

import json
import re
from typing import Any

import yaml

_ACTIVATION_RX = re.compile(r"^IDN:([A-Za-z0-9_.-]+)\{([^\n]*)\}", re.M)
_FIELDS = ("name", "description", "version", "license")


def _activation_fields(text: str, name: str | None = None) -> dict[str, str]:
    match = None
    for m in _ACTIVATION_RX.finditer(text):
        raw_m = m.group(2)
        if not re.search(r"\bname:\s*\"", raw_m):
            continue  # $0 contract declaration, not the activation entry
        if name is None or m.group(1) == name:
            match = m
            break
    if match is None:
        raise ValueError("SKILL-CORTEX activation IDN entry not found")
    raw = match.group(2)
    out: dict[str, str] = {}
    for key in _FIELDS:
        m = re.search(rf'\b{key}:\s*"((?:[^"\\]|\\.)*)"', raw)
        if m:
            out[key] = json.loads(f'"{m.group(1)}"')
    if not out.get("name") or not out.get("description"):
        raise ValueError("SKILL-CORTEX activation requires name and description")
    return out


def render_skill_md(cortex_text: str, name: str | None = None) -> str:
    """Return a standard SKILL.md (YAML frontmatter + CORTEX body)."""
    fields = _activation_fields(cortex_text, name=name)
    meta: dict[str, Any] = {
        "name": fields["name"],
        "description": fields["description"],
        "license": fields.get("license") or "Apache-2.0",
    }
    if fields.get("version"):
        meta["metadata"] = {"version": fields["version"]}
    frontmatter = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True)
    return f"---\n{frontmatter}---\n\n{cortex_text.rstrip()}\n"
