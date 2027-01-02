"""Shared inventory helper: pagination and filter validation (BLP-014 T-1.1)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from .. import config as runtime_config


class FilterError(ValueError):
    """Unknown filter requested; carries the filters the domain accepts."""

    def __init__(self, allowed: Iterable[str], unknown: Iterable[str]) -> None:
        self.allowed_filters = sorted(allowed)
        self.unknown_filters = sorted(unknown)
        super().__init__(
            "unknown filter(s): " + ", ".join(self.unknown_filters)
        )

    def as_fields(self, manual_ref: str) -> dict[str, Any]:
        return {
            "allowed_filters": self.allowed_filters,
            "unknown_filters": self.unknown_filters,
            "missing_step": "filter",
            "next_command": "governance.protocol(action='index')",
            "manual_ref": manual_ref,
        }


def validate_filters(
    filters: Mapping[str, Any] | None, allowed: Iterable[str]
) -> dict[str, Any]:
    """Return the filters when every key is known, else raise FilterError."""
    provided = dict(filters or {})
    allowed_set = set(allowed)
    unknown = set(provided) - allowed_set
    if unknown:
        raise FilterError(allowed_set, unknown)
    return provided


def page(
    items: Iterable[Any],
    *,
    limit: int | None = None,
    offset: int = 0,
    default_limit: int | None = None,
    path: str | None = None,
) -> tuple[list[Any], dict[str, int | None]]:
    """Slice a collection and report the pagination state honestly."""
    values = list(items)
    total = len(values)
    if default_limit is None:
        default_limit = int(runtime_config.get("pagination.default_limit", path=path))
    try:
        limit_i = default_limit if limit is None else int(limit)
        offset_i = int(offset)
    except (TypeError, ValueError):
        raise ValueError("limit and offset must be integers") from None
    if limit_i < 1 or offset_i < 0:
        raise ValueError("limit must be >= 1 and offset must be >= 0")
    window = values[offset_i : offset_i + limit_i]
    next_offset = offset_i + limit_i if offset_i + limit_i < total else None
    return window, {
        "total": total,
        "returned": len(window),
        "offset": offset_i,
        "limit": limit_i,
        "next_offset": next_offset,
    }
