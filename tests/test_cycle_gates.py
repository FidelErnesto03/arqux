"""G-03: one gate parser, §9 preferred over frontmatter."""

from __future__ import annotations

from arqux.cycle_gates import parse_cycle_gates


def test_section9_wins_over_frontmatter():
    content = """---
quality_gates@: {
  has_clear_purpose: false,
}
---
## §9: Contrato de Calidad
| Compuerta | Estado |
|---|---|
| has_clear_purpose | ✅ |
| aligns_with_project | ☐ |
"""
    gates, source = parse_cycle_gates(content, {"has_clear_purpose": "false,"})
    assert source == "§9"
    assert gates == {"has_clear_purpose": True, "aligns_with_project": False}


def test_frontmatter_fallback_when_no_section9():
    gates, source = parse_cycle_gates(
        "---\nquality_gates@: {\n  has_clear_purpose: true,\n}\n---\n",
        {"aligns_with_project": "false,"},
    )
    assert source == "frontmatter"
    assert gates["has_clear_purpose"] is True
    assert gates["aligns_with_project"] is False


def test_no_gates_is_reported_honestly():
    gates, source = parse_cycle_gates("")
    assert gates == {}
    assert source == "none"
