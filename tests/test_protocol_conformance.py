"""Conformance gate for the operation protocol (BLP-012 T-1.6)."""

from __future__ import annotations

from arqux.handlers.governance import (
    DOMAIN_CATALOG,
    PROTOCOL_PRINCIPLES,
    protocol_handler,
)

_VALID_STATUS = {"pass", "gap", "pending"}


def test_every_catalog_domain_is_measured() -> None:
    out = protocol_handler(action="conformance")
    assert set(out.fields["matrix"]) == set(DOMAIN_CATALOG)


def test_no_gap_and_every_pending_has_an_owner() -> None:
    out = protocol_handler(action="conformance")
    assert out.fields["counts"]["gap"] == 0
    for domain, row in out.fields["matrix"].items():
        assert row["_blp_ref"], f"{domain}: pending without owning BLP"
        for principle in PROTOCOL_PRINCIPLES:
            cell = row[principle]
            assert cell["status"] in _VALID_STATUS, (domain, principle, cell)
            assert cell["reason"], (domain, principle, "missing reason")


def test_manual_coverage_is_proven_not_declared() -> None:
    out = protocol_handler(action="conformance")
    for domain, row in out.fields["matrix"].items():
        assert row["OPP-2_manual"]["status"] == "pass", domain
