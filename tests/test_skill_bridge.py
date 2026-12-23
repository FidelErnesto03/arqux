"""Agent Skills bridge — standard SKILL.md generated from the CORTEX canon."""

from __future__ import annotations

from pathlib import Path

import yaml

from arqux.skill_bridge import render_skill_md

ROOT = Path(__file__).resolve().parents[1]
CANON = ROOT / "src" / "arqux" / "skills" / "arqux.skill.md"


def _split_frontmatter(md: str) -> tuple[dict, str]:
    assert md.startswith("---\n")
    end = md.index("\n---\n", 4)
    meta = yaml.safe_load(md[4:end])
    return meta, md[end + len("\n---\n") :]


def test_bridge_from_canonical_skill() -> None:
    text = CANON.read_text(encoding="utf-8")
    md = render_skill_md(text)
    meta, body = _split_frontmatter(md)
    assert meta["name"] == "arqux"
    assert 20 <= len(meta["description"]) <= 1024
    assert "session start" in meta["description"]
    assert meta["license"] == "Apache-2.0"
    assert meta["metadata"]["version"] == "1.0.0"
    assert "$0:format{cortex:1.0" in body


def test_bridge_rejects_document_without_activation() -> None:
    try:
        render_skill_md("$0\n$0:format{cortex:1.0, encoding:UTF-8}\n")
    except ValueError as exc:
        assert "activation" in str(exc)
    else:
        raise AssertionError("bridge accepted a skill without activation")
