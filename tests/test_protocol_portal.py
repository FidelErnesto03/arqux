"""Tests for governance.protocol (BLP-012 T-1.3 / T-1.6)."""

from __future__ import annotations

import pytest
from _governance_paths import has_workspace

from arqux.core.protocol import ENVELOPE_KEYS
from arqux.handlers import REGISTRY
from arqux.handlers.governance import DOMAIN_CATALOG, protocol_handler


def test_protocol_is_registered() -> None:
    assert "governance.protocol" in REGISTRY


def test_index_lists_every_catalog_domain() -> None:
    out = protocol_handler(action="index")
    assert out.profile == "OUT-WORK"
    assert out.fields["domains"] == 16
    listed = {item["domain"] for item in out.fields["items"]}
    assert listed == set(DOMAIN_CATALOG)
    assert all(item["manual_available"] for item in out.fields["items"])


@pytest.mark.skipif(
    not has_workspace(),
    reason="requires a populated .arqux workspace (dogfood integration)",
)
def test_view_returns_the_common_envelope() -> None:
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    out = protocol_handler(
        domain="blueprint", id="BLP-012", cycle="CYCLE-20", path=str(root)
    )
    assert out.profile == "OUT-WORK"
    assert set(ENVELOPE_KEYS).issubset(out.fields)
    assert out.fields["domain"] == "blueprint"
    assert out.fields["adopted"] is True
    assert out.fields["blp_ref"] == "BLP-011"
    assert out.fields["state"] in {
        "draft", "ready", "in_progress", "blocked", "done", "cancelled",
    }
    assert "complete" in out.fields["commands"]
    assert out.fields["manual_ref"].startswith("handler.how_to")


def test_view_unknown_domain_is_instructive() -> None:
    out = protocol_handler(domain="no-existe")
    assert out.profile == "OUT-ERROR"
    assert out.fields["code"] == "NOT_FOUND"
    assert out.fields["next_command"].startswith("governance.protocol")
    assert out.fields["manual_ref"]
    assert len(out.fields["allowed_domains"]) == 16


def test_view_requires_a_domain() -> None:
    out = protocol_handler()
    assert out.profile == "OUT-ERROR"
    assert out.fields["code"] == "INVALID_ARGS"


def test_conformance_matrix_covers_every_domain() -> None:
    out = protocol_handler(action="conformance")
    assert out.profile == "OUT-WORK"
    assert out.fields["domains"] == 16
    assert out.fields["counts"]["gap"] == 0
    assert out.fields["counts"]["pass"] >= 16
    for row in out.fields["matrix"].values():
        assert row["OPP-2_manual"]["status"] == "pass"
        assert row["OPP-1_introspection"]["status"] in {"pass", "pending"}


def test_unknown_action_is_instructive() -> None:
    out = protocol_handler(action="delete")
    assert out.profile == "OUT-ERROR"
    assert out.fields["allowed_actions"] == ["index", "view", "conformance"]


def test_boot_guidance_lists_the_domain_manuals() -> None:
    from arqux.core.protocol import boot_guidance

    guidance = boot_guidance()
    assert len(guidance["manual_index"]) == 17
    assert any(
        "governance.protocol" in action for action in guidance["next_actions"]
    )
