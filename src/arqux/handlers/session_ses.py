"""SES entry format and the text primitives the session handlers share.

A SES (session summary) is one self-contained PULSE payload under 2KB:

    SES:{ts} agent={agent} summary="..." blps=[...] tasks=[...]
        decisions=[...] gaps=[...] lng_count=N

``_build_ses`` renders it and ``_parse_ses`` reads it back — brains whose
session identity still lives in a PULSE payload depend on that round-trip.
``_parse_csv`` and ``_escape_ses_value`` are the value primitives shared with
the context and handoff documents, which quote their attributes the same way.
"""

from __future__ import annotations

import re
from typing import Any

# BLP-008: unresolved angle-bracket template tokens in session fields. Escaped
# HTML entities (&lt;...&gt;) are literals and do not match.
_UNRESOLVED_PLACEHOLDER_RE = re.compile(r"<[A-Za-z][A-Za-z0-9_-]*>")

# --- SES format helpers -----------------------------------------------------

SES_TEMPLATE = (
    "SES:{ts} agent={agent} "
    'summary="{summary}" '
    "blps=[{blps}] "
    "tasks=[{tasks}] "
    "decisions=[{decisions}] "
    "gaps=[{gaps}] "
    "lng_count={lng_count}"
)


def unresolved_placeholder(value: object) -> str | None:
    """Return the first unresolved ``<token>`` in *value*, or ``None``."""
    if value is None:
        return None
    m = _UNRESOLVED_PLACEHOLDER_RE.search(str(value))
    return m.group(0) if m else None


def find_unresolved_placeholders(fields: dict[str, object]) -> list[tuple[str, str]]:
    """Return ``(field, token)`` pairs for unresolved placeholders in *fields*."""
    found: list[tuple[str, str]] = []
    for name, value in fields.items():
        values = value if isinstance(value, (list, tuple)) else [value]
        for item in values:
            token = unresolved_placeholder(item)
            if token:
                found.append((name, token))
                break
    return found


def _build_ses(
    summary: str,
    blps: list[str],
    tasks: list[str],
    decisions: list[str],
    gaps: list[str],
    agent: str = "",
) -> str:
    """Build a compact SES string (< 2KB)."""
    import time

    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    return SES_TEMPLATE.format(
        ts=ts,
        agent=agent,
        summary=_escape_ses_value(summary),
        blps=",".join(blps) if blps else "-",
        tasks=",".join(tasks) if tasks else "-",
        decisions=",".join(decisions) if decisions else "-",
        gaps=",".join(gaps) if gaps else "-",
        lng_count=len(blps) + len(tasks) + len(decisions) + len(gaps),
    )


def _parse_ses(payload: str) -> dict[str, Any]:
    """Parse a SES string back into structured data."""
    result: dict[str, Any] = {
        "summary": "",
        "blps": [],
        "tasks": [],
        "decisions": [],
        "gaps": [],
        "lng_count": 0,
    }

    m = re.search(r'summary="([^"]*)"', payload)
    if m:
        result["summary"] = m.group(1)

    for field in ("blps", "tasks", "decisions", "gaps"):
        m = re.search(rf"{field}=\[([^\]]*)\]", payload)
        if m:
            raw = m.group(1)
            result[field] = [x.strip() for x in raw.split(",") if x.strip() and x.strip() != "-"]

    m = re.search(r"lng_count=(\d+)", payload)
    if m:
        result["lng_count"] = int(m.group(1))

    return result


def _parse_csv(value: str | None) -> list[str]:
    """Parse a comma-separated string into a list."""
    if not value or not value.strip():
        return []
    return [x.strip() for x in value.split(",") if x.strip()]


def _escape_ses_value(value: str) -> str:
    """Escape a value for safe embedding in a SES string."""
    return value.replace('"', "'").replace("\n", " ")
