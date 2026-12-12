"""Single state tables for the domains with a lifecycle (BLP-013 T-1.1).

The tables are the one place a legal transition is declared. Views read
them; a handler that diverges from its table is a defect caught by test.
"""

from __future__ import annotations

NEXT_LEGAL: dict[str, dict[str, tuple[str, ...]]] = {
    "cycle": {
        "active": ("close",),
        "closed": ("reopen",),
    },
    "task": {
        "open": ("claim",),
        "in_progress": ("complete", "fail"),
        "blocked": ("reopen",),
        "done": (),
        "cancelled": (),
    },
    "session": {
        "open": ("close",),
        "closed": ("resume",),
    },
    "loop": {
        "armed": ("activate",),
        "active": ("advance", "deactivate", "complete"),
        "paused": ("activate",),
        "stalled": ("activate",),
        "done": (),
    },
}


def next_legal(domain: str, state: str) -> list[str]:
    """Legal next steps for one domain state (empty when terminal/unknown)."""
    return list(NEXT_LEGAL.get(domain, {}).get(state, ()))
