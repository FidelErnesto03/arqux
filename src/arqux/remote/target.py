"""Immutable remote destination (CYCLE-23 / BLP-001 / ADR-005).

A ``Destination`` is the *verified selection* the caller asked for: which
server authority, which space, which project, which agent identity acts and
which person the link was admitted for. It is born when the remote profile
is resolved, never mutates, and dies with ``close()``. The ``bind`` reply
must echo these five identifiers verbatim — any mismatch is a
``BINDING_CONFLICT``, never a silent redirect.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

ID = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}"


def identifier(value: object) -> bool:
    """True when *value* is a protocol identifier (opaque, bounded, single line)."""
    return isinstance(value, str) and re.fullmatch(ID, value) is not None


@dataclass(frozen=True)
class Destination:
    """Verified remote selection. Immutable by contract."""

    server: str
    space: str
    project: str
    agent: str
    person: str

    def fields(self) -> dict[str, str]:
        """The five echoed identifiers, as a plain mapping."""
        return {
            "server": self.server,
            "space": self.space,
            "project": self.project,
            "agent": self.agent,
            "person": self.person,
        }
