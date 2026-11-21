"""Round-trip tests for the CORTEX writer (G-12 / T-006).

Regression guard: re-writing an already-serialized (or corrupted)
.task artifact must NOT duplicate serialized-attr prefixes such as
``text=`` / ``criterion=``. See .arqux/issues/2026-07-19-writer-cortex-duplica.issue.md
"""

from __future__ import annotations

import re
import tempfile
from pathlib import Path

from arqux.core.state._project import parse_cortex_file
from arqux.core.state._render import write_cortex_pair


def _write_task(body: str, fm: dict | None = None) -> str:
    d = Path(tempfile.mkdtemp())
    fm = fm or {
        "id": "T-999", "status": "done", "governor": "alfred",
        "assignee": "jarvis", "priority": "high", "complexity": "standard",
        "cycle": "CYCLE-07", "created": "2026-07-19", "updated": "2026-07-19",
    }
    p = write_cortex_pair(d, "T-999", fm, body)
    return p[0].read_text()


def test_clean_roundtrip_no_duplication() -> None:
    body = (
        "# OBJ\nCorregir el handler session.handoff.\n\n"
        "# PRE\n- CYCLE-07 abierto\n\n"
        "# AC\n- AC-1: handoff respeta agent_id\n"
    )
    text = _write_task(body)
    assert 'OBJ:objective{text:"Corregir el handler session.handoff."}' in text
    assert 'CLAIM:ac1{criterion:"AC-1: handoff respeta agent_id"}' in text
    # No duplicated prefixes
    assert "text=text=" not in text
    assert "criterion=criterion=" not in text


def test_corrupted_roundtrip_idempotent() -> None:
    """A previously-corrupted artifact must be healed on re-write."""
    d = Path(tempfile.mkdtemp())
    fm = {
        "id": "T-999", "status": "done", "governor": "alfred",
        "assignee": "jarvis", "priority": "high", "complexity": "standard",
        "cycle": "CYCLE-07", "created": "2026-07-19", "updated": "2026-07-19",
    }
    body = (
        "# OBJ\n- text=- text=- text=Corregir el handler\n\n"
        "# AC\n- criterion=criterion=AC-1 handoff respeta agent_id\n"
    )
    src = write_cortex_pair(d, "T-999", fm, body)[0]
    fm2, body2 = parse_cortex_file(src)
    out = write_cortex_pair(d / "out", "T-999", fm2, body2)[0].read_text(encoding="utf-8")

    # Healed: single prefix only
    assert 'OBJ:objective{text:"Corregir el handler"}' in out
    assert 'CLAIM:ac1{criterion:"AC-1 handoff respeta agent_id"}' in out
    assert "text=text=" not in out
    assert "criterion=criterion=" not in out


def test_repeated_prefix_stripped() -> None:
    """Even deeply nested repetition collapses to a single value."""
    body = "# OBJ\ntext=text=text=Corregir\n"
    text = _write_task(body)
    # codec-cortex 1.0 also emits a generated OBJ:objective declaration in
    # $0 — anchor on the entry's own ``text:`` payload, not the first
    # ``OBJ:objective{`` match.
    m = re.search(r'OBJ:objective\{(text:[^}]*)\}', text)
    assert m is not None
    assert m.group(1) == 'text:"Corregir"'


def test_rewrite_existing_task_keeps_single_format_decl() -> None:
    """Every rewrite over an existing artifact must keep ONE $0:format.

    Regression for issue 2026-11-20: _restore_glossary inserted the preserved
    dialect line after the bare ``$0`` while the rendered glossary emitted
    another one, producing G006 and, on the next mutation, wiping the task
    metadata.
    """
    d = Path(tempfile.mkdtemp())
    fm = {
        "id": "T-999", "status": "done", "governor": "alfred",
        "assignee": "jarvis", "priority": "high", "complexity": "standard",
        "cycle": "CYCLE-07", "created": "2026-07-19", "updated": "2026-07-19",
    }
    body = "# OBJ\nCorregir el handler session.handoff.\n\n# EVIDENCE\ntests pass\n"

    first = write_cortex_pair(d, "T-999", fm, body)[0]
    assert first.read_text(encoding="utf-8").count("$0:format") == 1

    for note in ("progress one", "progress two", "progress three"):
        p = write_cortex_pair(d, "T-999", fm, body + f"\n# NOTE\n{note}\n")[0]
        text = p.read_text(encoding="utf-8")
        assert text.count("$0:format") == 1, text
        parsed, _ = parse_cortex_file(p)
        assert parsed["id"] == "T-999"
        assert parsed["status"] == "done"
        assert parsed["cycle"] == "CYCLE-07"


def test_duplicate_format_is_fail_closed() -> None:
    """A sigil artifact that does not parse must raise, never degrade to {}."""
    import pytest

    d = Path(tempfile.mkdtemp())
    p = d / "T-999.cortex"
    p.write_text(
        "$0\n\n$0:format{cortex:1.0, encoding:UTF-8}\n\n"
        "$0:format{cortex:1.0, encoding:UTF-8}\n\n"
        "$1: TASK\n\n"
        'WRK:task{id:"T-999", status:"done", cycle:"CYCLE-07"}\n',
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="cannot parse sigil-format artifact"):
        parse_cortex_file(p)


def test_bom_duplicate_format_is_fail_closed() -> None:
    """A BOM/leading whitespace must not bypass the strict-parse gate."""
    import pytest

    d = Path(tempfile.mkdtemp())
    p = d / "T-999.cortex"
    p.write_text(
        "\ufeff$0\n\n$0:format{cortex:1.0, encoding:UTF-8}\n\n"
        "$0:format{cortex:1.0, encoding:UTF-8}\n\n"
        "$1: TASK\n\n"
        'WRK:task{id:"T-999", status:"done", cycle:"CYCLE-07"}\n',
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="cannot parse sigil-format artifact"):
        parse_cortex_file(p)


def test_empty_task_id_keeps_filename_and_status() -> None:
    """An empty WRK:task id must not hide the rest of the metadata."""
    d = Path(tempfile.mkdtemp())
    fm = {
        "id": "T-042", "status": "done", "governor": "alfred",
        "assignee": "", "priority": "medium", "complexity": "standard",
        "cycle": "CYCLE-07", "created": "2026-07-19", "updated": "2026-07-19",
    }
    p = write_cortex_pair(d, "T-042", fm, "# OBJ\nSomething\n")[0]
    text = p.read_text(encoding="utf-8")
    broken = text.replace('id:"T-042"', 'id:""')
    assert broken != text
    p.write_text(broken, encoding="utf-8")
    parsed, _ = parse_cortex_file(p)
    assert parsed["id"] == "T-042"
    assert parsed["status"] == "done"
    assert parsed["cycle"] == "CYCLE-07"


def test_legacy_declarations_replaced_by_canonical_ones() -> None:
    """One declaration per sigil: legacy ``*_contract`` names must not collide.

    Live probe 2026-11-20: a task carrying ``ARQX:arqx_contract`` acquired the
    rendered canonical ``ARQX:artifact`` declaration on rewrite and the codec
    rejected the result with G015_DUPLICATE_SYMBOL.
    """
    d = Path(tempfile.mkdtemp())
    src = d / "T-999.cortex"
    src.write_text(
        "$0\n\n$0:format{cortex:1.0, encoding:UTF-8}\n\n"
        'ARQX:arqx_contract{type:"attrs", weight:"M", focus:"value", '
        'fields:"value:any?", desc:"ArqUX ARQX entry", open:true}\n'
        'OBJ:obj_contract{type:"attrs", weight:"M", focus:"value", '
        'fields:"value:any?", desc:"ArqUX OBJ entry", open:true}\n'
        'WRK:wrk_contract{type:"attrs", weight:"M", focus:"value", '
        'fields:"value:any?", desc:"ArqUX WRK entry", open:true}\n\n'
        "$19: ARQUX METADATA\n\n"
        'ARQX:artifact{level:2, name:"T-999", usage:"state", kind:"native"}\n\n'
        "$1: TASK\n\n"
        'WRK:task{id:"T-999", status:"done", cycle:"CYCLE-07"}\n\n'
        "$2: OBJECTIVE\n\n"
        'OBJ:objective{text:"Legacy task"}\n',
        encoding="utf-8",
    )
    fm, body = parse_cortex_file(src)
    out = write_cortex_pair(d / "out", "T-999", fm, body)[0]
    text = out.read_text(encoding="utf-8")
    assert text.count("$0:format") == 1
    assert "ARQX:arqx_contract" not in text
    assert "ARQX:artifact{type:" in text
    parsed, _ = parse_cortex_file(out)
    assert parsed["id"] == "T-999"
    assert parsed["status"] == "done"
