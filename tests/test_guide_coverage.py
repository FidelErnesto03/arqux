"""Guide-coverage tests (REQ-014).

Every handler module (domain) must be covered by at least one GDE guide,
and the published handler→guide map (docs/{es,en}/referencia/handler-guides.md)
must match the packaged guides.cortex corpus.
"""

from __future__ import annotations

import re
from pathlib import Path

from arqux.handlers import REGISTRY
from arqux.handlers.handler import _load_guides

ROOT = Path(__file__).resolve().parent.parent


def _handler_to_guides() -> dict[str, set[str]]:
    h2g: dict[str, set[str]] = {}
    for guide in _load_guides():
        for handler in str(guide.get("handlers", "")).split(","):
            handler = handler.strip()
            if handler:
                h2g.setdefault(handler, set()).add(guide["topic"])
    return h2g


def _module_covered(module: str, h2g: dict[str, set[str]]) -> bool:
    return any(
        handler in h2g
        for handler in REGISTRY
        if handler.split(".")[0] == module
    )


def test_every_domain_has_a_guide() -> None:
    """No handler module without at least one covering GDE (REQ-014)."""
    h2g = _handler_to_guides()
    modules = sorted({name.split(".")[0] for name in REGISTRY})
    uncovered = [m for m in modules if not _module_covered(m, h2g)]
    assert not uncovered, f"domains without any GDE guide: {uncovered}"


def test_guides_reference_real_handlers() -> None:
    """A guide's handlers field must only name handlers that exist."""
    h2g = _handler_to_guides()
    phantom = sorted(set(h2g) - set(REGISTRY))
    assert not phantom, f"guides reference unknown handlers: {phantom}"


def test_published_map_matches_corpus() -> None:
    text = (ROOT / "docs" / "es" / "referencia" / "handler-guides.md").read_text(
        encoding="utf-8"
    )
    published: dict[str, str] = {}
    for line in text.splitlines():
        match = re.match(r"^\| `([\w.]+)` \| \w+ \| (.+) \|$", line)
        if match:
            published[match.group(1)] = match.group(2)

    missing = sorted(set(REGISTRY) - set(published))
    stale = sorted(set(published) - set(REGISTRY))
    assert not missing, f"handlers missing from the published map: {missing}"
    assert not stale, f"map rows for unknown handlers: {stale}"

    h2g = _handler_to_guides()
    for name in REGISTRY:
        module = name.split(".")[0]
        expected = h2g.get(name) or {
            t for h, ts in h2g.items() if h.split(".")[0] == module for t in ts
        }
        got = published[name]
        for topic in expected:
            assert topic in got, f"{name}: guide {topic} missing from the map"
