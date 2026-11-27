"""Surgical mutation of task .cortex artifacts (issue 2026-11-22-task).

The previous ``task.update``/``claim``/``complete``/``fail`` write path was
parse → markdown serialization → full re-render (``task_to_cortex``): a
lossy dialect round-trip whose intermediate ``k=v`` form had no escaping and
whose ``sec_map`` silently dropped any unmapped ``# X`` section. Every new
multi-field attr repeated the bug class that corrupted BLK.

Mutation now edits the ORIGINAL bytes in place:

- attr updates (status/assignee/updated) rewrite ONLY the task's
  ``WRK:<name>{...}`` entry line, preserving attr order and every other
  attr verbatim;
- appended notes/evidence/blocks become canonical CORTEX sections
  (``$N: TITLE`` + ``AUD:...``) at the end of the file, exactly what the
  old renderer would have produced after its normalizing rewrite.

Every other byte — glossary, section order, extra attrs, ``$0:format``,
``ARQX:artifact`` metadata — is preserved verbatim. Callers still hold the
``<target>.lock`` sidecar across read-mutate-write so no concurrent writer
loses an update.
"""

from __future__ import annotations

import re
from typing import Any

from ..formats import _escape_attr_string
from .primitives import parse_attrs

__all__ = [
    "TaskMutateError",
    "update_wrk_attrs",
    "append_cortex_section",
]

#: A WRK entry line: ``WRK:<name>{...}`` on a single line (attrs never span
#: lines — I004_SHAPE_DELIMITER_MISMATCH). Only same-line trailing blanks are
#: consumed: ``\s*$`` would swallow the blank lines separating sections.
_WRK_ENTRY_RE = re.compile(r"^(WRK:[\w.-]+)\{([^}\n]*)\}[ \t]*$", re.MULTILINE)

#: A section header: ``$N:`` or ``$N: TITLE``.
_SECTION_HEADER_RE = re.compile(r"^\$(\d+):", re.MULTILINE)


class TaskMutateError(Exception):
    """Raised when the task artifact cannot be surgically mutated."""


def update_wrk_attrs(text: str, task_id: str, updates: dict[str, Any]) -> str:
    """Rewrite *updates* on the task's ``WRK`` entry line, byte-preserving.

    The entry is located by its ``id`` attr; a file with a single WRK entry
    that lost its ``id`` (legacy shape) still mutates that entry. Attr order
    and untouched values are preserved; updated/new attrs are appended in
    dict order with canonical escaping.
    """
    matches = list(_WRK_ENTRY_RE.finditer(text))
    if not matches:
        raise TaskMutateError(f"no WRK entry found in task artifact for {task_id!r}")
    target = next(
        (m for m in matches if str(parse_attrs(m.group(2)).get("id", "")) == task_id),
        matches[0],
    )
    attrs = parse_attrs(target.group(2))
    attrs.update(updates)
    rendered = ", ".join(
        f'{key}:"{_escape_attr_string(str(value))}"' for key, value in attrs.items()
    )
    replacement = f"{target.group(1)}{{{rendered}}}"
    return text[: target.start()] + replacement + text[target.end() :]


def append_cortex_section(
    text: str,
    title: str,
    entry: str,
    value: str,
) -> str:
    """Append ``$N: TITLE`` + ``AUD:<entry>{text:"..."}`` to *text*.

    *value* is normalized the same way the old renderer normalized body
    lines: non-empty lines stripped of bullets and ``text=`` prefixes, then
    joined with single spaces (attrs entries can never span lines).
    """
    normalized = " ".join(
        _strip_attr_prefix(line.strip().lstrip("-* "), "text")
        for line in value.splitlines()
        if line.strip()
    )
    if not normalized:
        raise TaskMutateError("refusing to append an empty section")
    numbers = [int(m.group(1)) for m in _SECTION_HEADER_RE.finditer(text)]
    next_num = max(numbers) + 1 if numbers else 1
    entry_line = f'AUD:{entry}{{text:"{_escape_attr_string(normalized)}"}}'
    return (
        text.rstrip("\n")
        + f"\n\n${next_num}: {title}\n\n{entry_line}\n"
    )


def _strip_attr_prefix(value: str, attr: str) -> str:
    """Remove a leading ``attr=`` / ``attr:`` serialization prefix."""
    return re.sub(rf"^{re.escape(attr)}\s*[:=]\s*", "", value)
