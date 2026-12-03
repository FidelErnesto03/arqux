"""Tests for the add-dialect transform (G010 remediation, issue 2026-11-20).

A sigil artifact without ``$0:format`` and executable declarations is
immutable under fail-closed parsing (G010_FORMAT_REQUIRED). The
``add-dialect`` transform repairs it byte-surgically: only the ``$0``
block gains the dialect line and the missing contracts; body entries and
sections are preserved verbatim (round-trip loss=0).
"""

from __future__ import annotations

import pytest

from arqux.handlers.cortex.migrate import add_dialect_transform

G010_TASK = """$0

# -- $0: ARQUX GOVERNANCE GLOSSARY --
# Sigil | Name | Type | Risk | Cognitive Layer | Description
# ARQX  | artifact  | attrs      | B | Semantic       | ArqUX artifact metadata
# WRK   | work      | attrs      | B | Working        | Current execution state
# OBJ   | objective | attrs      | H | Working        | Active goal
# CNST  | constraint| attrs      | H | Prefrontal     | Precondition


$19: ARQUX METADATA

ARQX:artifact{level:2, name:"T-001", usage:"state", kind:"native"}


$1: TASK

WRK:task{id:"T-001", status:"done", governor:"alfred", assignee:"alfred", cycle:"CYCLE-01", created:"2026-09-08T14:50:08Z", updated:"2026-09-21T17:33:01Z"}


$2: OBJECTIVE

OBJ:objective{text:"Endurecimiento operacional de NEX"}


$3: PRECONDITIONS

CNST:pre1{text:"BLP-006 done"}
"""


def _entry_lines(text: str) -> list[str]:
    return [
        line
        for line in text.splitlines()
        if line and not line.startswith(("$", "#", " ")) and "{" in line
        and "contract" not in line and ":format" not in line
    ]


def test_adds_format_and_contracts() -> None:
    out = add_dialect_transform(G010_TASK)
    assert "$0:format{cortex:1.0, encoding:UTF-8}" in out
    for sigil in ("ARQX", "WRK", "OBJ", "CNST"):
        assert f"{sigil}:{sigil.lower()}_contract{{type:" in out
    # BLP-007 BUG-3: task artifacts (WRK:task anchor) proactively declare AUD
    # so later task.complete/update AUD appends never hit I001_UNDECLARED.
    assert "AUD:aud_contract{type:" in out
    # Declarations live inside $0 — before the first $N section.
    zero_end = out.index("$19:")
    assert out.index("$0:format") < zero_end
    assert out.index("WRK:wrk_contract") < zero_end


def test_body_entries_byte_identical() -> None:
    out = add_dialect_transform(G010_TASK)
    assert _entry_lines(out) == _entry_lines(G010_TASK)
    assert "WRK:task{id:" in out
    assert 'OBJ:objective{text:"Endurecimiento operacional de NEX"}' in out


def test_idempotent() -> None:
    once = add_dialect_transform(G010_TASK)
    assert add_dialect_transform(once) == once


def test_unknown_sigil_refuses() -> None:
    text = G010_TASK + "\n\n$9: WEIRD\n\nXXU:mystery{text:\"?\"}\n"
    with pytest.raises(ValueError, match="unknown sigils"):
        add_dialect_transform(text)


def test_no_zero_section_refuses() -> None:
    with pytest.raises(ValueError, match="no \\$0 section"):
        add_dialect_transform("# just prose\n")


def test_healthy_file_untouched() -> None:
    healthy = G010_TASK.replace(
        "# WRK   | work      | attrs      | B | Working        | Current execution state\n",
        "# WRK   | work      | attrs      | B | Working        | Current execution state\n"
        "$0:format{cortex:1.0, encoding:UTF-8}\n"
        'WRK:wrk_contract{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"x", open:true}\n'
        'OBJ:obj_contract{type:"attrs", weight:"H", fields:"value:any?", focus:"value", desc:"x", open:true}\n'
        'CNST:cnst_contract{type:"attrs", weight:"H", fields:"value:any?", focus:"value", desc:"x", open:true}\n'
        'ARQX:arqx_contract{type:"attrs", weight:"M", fields:"value:any?", focus:"value", desc:"x", open:true}\n'
        'AUD:aud_contract{type:"attrs", weight:"M", fields:"value:any?", focus:"value", desc:"x", open:true}\n',
    )
    assert add_dialect_transform(healthy) == healthy


def test_handler_migrate_add_dialect(tmp_path) -> None:
    from arqux.handlers.cortex.migrate import migrate_handler

    src = tmp_path / "T-009.cortex"
    src.write_text(G010_TASK, encoding="utf-8")
    dst = tmp_path / "out.cortex"

    dry = migrate_handler(str(src), str(dst), "add-dialect", dry_run=True)
    assert "dry_run" in dry.message
    assert not dst.exists()

    result = migrate_handler(str(src), str(dst), "add-dialect")
    assert "ok" in result.message
    migrated = dst.read_text(encoding="utf-8")
    assert "$0:format{cortex:1.0, encoding:UTF-8}" in migrated
    assert _entry_lines(migrated) == _entry_lines(G010_TASK)


def test_real_g010_artifact_parses_after_migration(tmp_path) -> None:
    """Regression: the sampled Manhattan G010 shape parses after the fix."""
    from arqux.core.state import _HAS_CODEC_CORTEX, _cc_parser

    src = tmp_path / "T-001.cortex"
    src.write_text(G010_TASK, encoding="utf-8")
    out = add_dialect_transform(G010_TASK)
    src.write_text(out, encoding="utf-8")
    if _HAS_CODEC_CORTEX and _cc_parser is not None:
        _cc_parser.parse_cortex(out, path=str(src))
