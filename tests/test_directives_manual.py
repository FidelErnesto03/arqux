"""Directives resolve to the manual index (BLP-015 AC-05)."""

from __future__ import annotations

from pathlib import Path

import pytest
from _governance_paths import has_workspace

from arqux.core.protocol import ManualIndex
from arqux.handlers.governance import protocol_handler
from arqux.handlers.handler import _load_guides
from arqux.handlers.skill import handler_schemas as skill_schemas

ROOT = Path(__file__).resolve().parent.parent


def test_every_domain_manual_is_indexed() -> None:
    manuals = ManualIndex().index()
    assert len(manuals) == 17
    for entry in manuals:
        assert entry["manual_ref"].startswith("handler.how_to")
        assert ManualIndex().get(entry["topic"]) is not None


def test_directives_view_points_to_the_manual() -> None:
    out = protocol_handler(domain="directives", path=str(ROOT))
    assert out.fields["adopted"] is True
    assert out.fields["commands"]["manual"]
    assert all(m["manual_ref"] for m in out.fields["manuals"])


def test_task_guides_reference_real_handlers() -> None:
    from arqux.handlers import REGISTRY

    for guide in _load_guides():
        for handler in str(guide.get("handlers", "")).split(","):
            name = handler.strip()
            if name:
                assert name in REGISTRY, f"{guide['topic']} references {name}"


@pytest.mark.skipif(
    not has_workspace(),
    reason="requires the dogfood workspace skills tree",
)
def test_blueprint_skill_references_the_protocol_manual() -> None:
    get = next(h for h in skill_schemas if h["name"] == "skill.get")["fn"]
    out = get("blueprint-synthesize", path=str(ROOT))
    content = getattr(out, "fields", {}).get("content", "")
    assert "governance.protocol" in content
    assert "blueprint_lifecycle" in content
