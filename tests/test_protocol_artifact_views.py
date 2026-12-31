"""Artifact-domain views behind governance.protocol (BLP-014)."""

from __future__ import annotations

from pathlib import Path

import pytest
from _governance_paths import has_workspace

from arqux.core.protocol import ENVELOPE_KEYS
from arqux.handlers.governance import protocol_handler

ROOT = Path(__file__).resolve().parent.parent


def _view(domain: str, ident: str = ""):
    return protocol_handler(domain=domain, id=ident, path=str(ROOT))


def test_cortex_view_lists_artifacts() -> None:
    out = _view("cortex")
    assert set(ENVELOPE_KEYS).issubset(out.fields)
    assert out.fields["adopted"] is True
    assert out.fields["count"] > 0


@pytest.mark.skipif(
    not has_workspace(),
    reason="requires a populated .arqux workspace (dogfood integration)",
)
def test_skill_view_lists_and_resolves_one_skill() -> None:
    listing = _view("skill")
    # 7 native project skills (including team) + workspace portal-craft fallback.
    assert listing.fields["count"] == 8
    one = _view("skill", "arqux")
    assert one.fields["skill"]["name"] == "arqux"
    missing = _view("skill", "no-existe")
    assert missing.fields["blocking"]


@pytest.mark.skipif(
    not has_workspace(),
    reason="requires a populated .arqux workspace (dogfood integration)",
)
def test_issue_view_lists_and_resolves_one_issue() -> None:
    listing = _view("issue")
    assert listing.fields["total"] >= 1
    known = listing.fields["issues"][0]["id"]
    one = _view("issue", known)
    assert one.fields["issue"]["id"] == known
    missing = _view("issue", "no-existe")
    assert missing.fields["blocking"]


@pytest.mark.skipif(
    not has_workspace(),
    reason="requires a populated .arqux workspace (dogfood integration)",
)
def test_evidence_view_lists_events() -> None:
    out = _view("evidence")
    assert out.fields["total"] >= 1
    assert out.fields["events"]


def test_timelog_view_requires_a_session_ref() -> None:
    out = _view("timelog")
    assert "session_ref_required" in out.fields["blocking"]
    assert out.fields["commands"]["query"].startswith("timelog.query")


def test_timelog_view_reads_a_session() -> None:
    out = _view("timelog", "SES037")
    assert out.fields["session_ref"] == "SES037"
    assert set(ENVELOPE_KEYS).issubset(out.fields)
