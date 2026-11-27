"""Tier matrix drift test (REQ-012).

The published tier×role matrix (docs/{es,en}/referencia/tiers.md) must
cover exactly the handler registry — a new handler without a published
row fails here, so the matrix never silently drifts.
"""

from __future__ import annotations

import re
from pathlib import Path

from arqux.handlers import REGISTRY
from arqux.handlers.handler import _tier_of
from arqux.permissions import (
    CONDITIONAL_MUTATING,
    GOVERNOR_ONLY,
    MUTATING_HANDLERS,
)

ROOT = Path(__file__).resolve().parent.parent


def _published() -> dict[str, tuple[str, str, str]]:
    text = (ROOT / "docs" / "es" / "referencia" / "tiers.md").read_text(
        encoding="utf-8"
    )
    out: dict[str, tuple[str, str, str]] = {}
    for line in text.splitlines():
        match = re.match(r"^\| `([\w.]+)` \| (\w+) \| (NANO|LITE|FULL) \| (.+) \|$", line)
        if match:
            out[match.group(1)] = (
                match.group(2), match.group(3), match.group(4)
            )
    return out


def test_matrix_covers_every_handler() -> None:
    published = _published()
    missing = sorted(set(REGISTRY) - set(published))
    stale = sorted(set(published) - set(REGISTRY))
    assert not missing, f"handlers without a published row: {missing}"
    assert not stale, f"published rows for unknown handlers: {stale}"


def test_matrix_tiers_match_code() -> None:
    published = _published()
    for name, (_module, tier, _role) in published.items():
        assert tier == _tier_of(name), f"{name}: doc says {tier}, code says {_tier_of(name)}"


def test_matrix_roles_match_permissions() -> None:
    published = _published()
    for name, (_module, _tier, role) in published.items():
        if name in GOVERNOR_ONLY:
            assert role == "governor", name
        elif name in MUTATING_HANDLERS:
            assert role.startswith("governor+executor"), name
        elif name in CONDITIONAL_MUTATING:
            assert "condicional" in role, name
        else:
            assert "lectura" in role, name
