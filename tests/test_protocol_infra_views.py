"""Infrastructure-domain views behind governance.protocol (BLP-015)."""

from __future__ import annotations

from pathlib import Path

import pytest
from _governance_paths import has_workspace

from arqux.core.protocol import ENVELOPE_KEYS
from arqux.handlers.governance import protocol_handler

ROOT = Path(__file__).resolve().parent.parent


def _view(domain: str, ident: str = ""):
    return protocol_handler(domain=domain, id=ident, path=str(ROOT))


@pytest.mark.skipif(
    not has_workspace(),
    reason="requires a populated .arqux workspace (dogfood integration)",
)
def test_workspace_view_reports_context() -> None:
    out = _view("workspace")
    assert set(ENVELOPE_KEYS).issubset(out.fields)
    assert out.fields["adopted"] is True
    assert out.fields["workspace"]


@pytest.mark.skipif(
    not has_workspace(),
    reason="requires a populated .arqux workspace (dogfood integration)",
)
def test_project_view_reports_project_context() -> None:
    out = _view("project")
    assert out.fields["adopted"] is True
    assert Path(out.fields["project"]).resolve() == ROOT.resolve()


def test_identity_view_summarizes_a_contract() -> None:
    out = _view("identity", "alfred")
    assert out.fields["agent_id"] == "alfred"
    assert out.fields["commands"]["switch"].startswith("identity.switch")


def test_vault_view_never_requires_values() -> None:
    out = _view("vault")
    assert set(ENVELOPE_KEYS).issubset(out.fields)
    assert "policy" in out.fields["commands"]


def test_vault_view_serializes_no_secret_values() -> None:
    import json
    import re

    out = _view("vault")
    blob = json.dumps(out.fields, default=str)
    assert not re.search(
        r"(password|passwd|token|secret|credential)s?\s*[:=]\s*[\"'][^\"']{6,}",
        blob,
        re.IGNORECASE,
    )


def test_handlers_view_reports_registry_total() -> None:
    out = _view("handlers")
    assert out.fields["total"] == 143


def test_directives_view_points_to_the_manual_index() -> None:
    out = _view("directives")
    assert len(out.fields["manuals"]) == 17
    assert out.fields["commands"]["manual"].startswith("handler.how_to")
