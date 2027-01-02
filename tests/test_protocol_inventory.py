"""Inventory helper: pagination and filter validation (BLP-014 T-1.1)."""

from __future__ import annotations

import pytest

from arqux.config_schema import spec_for
from arqux.core.inventory import FilterError, page, validate_filters

DEFAULT_LIMIT = spec_for("pagination.default_limit").default


def test_page_defaults_to_fifty_and_reports_next_offset() -> None:
    window, meta = page(range(120))
    assert len(window) == DEFAULT_LIMIT
    assert meta == {
        "total": 120,
        "returned": 50,
        "offset": 0,
        "limit": 50,
        "next_offset": 50,
    }


def test_page_last_window_has_no_next() -> None:
    window, meta = page(range(120), offset=100)
    assert len(window) == 20
    assert meta["next_offset"] is None


def test_page_rejects_invalid_limit_and_offset() -> None:
    with pytest.raises(ValueError):
        page([1], limit=0)
    with pytest.raises(ValueError):
        page([1], offset=-1)


def test_validate_filters_accepts_known_only() -> None:
    assert validate_filters({"query": "x"}, ["query", "limit"]) == {"query": "x"}


def test_validate_filters_carries_allowed_list() -> None:
    with pytest.raises(FilterError) as exc:
        validate_filters({"bogus": 1}, ["query", "limit"])
    fields = exc.value.as_fields("handler.how_to(topic='cortex')")
    assert fields["allowed_filters"] == ["limit", "query"]
    assert fields["missing_step"] == "filter"
    assert fields["manual_ref"].startswith("handler.how_to")
