"""Shared time primitives for ArqUX (UTC, ISO-8601 seconds)."""

from __future__ import annotations

import time


def now_iso() -> str:
    """Current UTC instant in the canonical ArqUX format."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
