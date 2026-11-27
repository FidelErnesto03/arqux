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


def test_blk_roundtrip_single_action() -> None:
    """BLK entries must keep exactly one action attr across rewrites.

    Regression for issue 2026-11-20-task-update-degrada: the markdown
    serialization emits ``- condition=X, action=Y`` and the renderer used to
    keep the whole tail inside the condition, then append a fresh
    ``action:`` — duplicating the field on every update.
    """
    body = (
        "# OBJ\nDo thing.\n\n"
        "# BLK\n- wait for review\n- missing dependency\n"
    )
    fm = {
        "id": "T-999", "status": "open", "governor": "alfred",
        "assignee": "jarvis", "priority": "medium", "complexity": "standard",
        "cycle": "CYCLE-07", "created": "2026-07-19", "updated": "2026-07-19",
    }
    d = Path(tempfile.mkdtemp())
    p = write_cortex_pair(d, "T-999", fm, body)[0]
    for _ in range(3):
        fm2, body2 = parse_cortex_file(p)
        p = write_cortex_pair(d, "T-999", fm2, body2 + "\n# NOTE\nprogress\n")[0]
        text = p.read_text(encoding="utf-8")
        blk_entries = re.findall(r"BLK:b\d+\{([^}]*)\}", text)
        assert len(blk_entries) == 2
        for attrs in blk_entries:
            assert attrs.count("action:") == 1, attrs
            m = re.search(r'condition:"(.*?)", action:', attrs)
            assert m is not None, attrs
            assert "action=" not in m.group(1), m.group(1)
        assert 'condition:"wait for review"' in text
        assert 'condition:"missing dependency"' in text
        assert "action=HALT_AND_REPORT, action" not in text


def test_blk_custom_action_survives_roundtrip() -> None:
    """A non-default BLK action must not flatten to HALT_AND_REPORT."""
    d = Path(tempfile.mkdtemp())
    fm = {
        "id": "T-999", "status": "open", "governor": "alfred",
        "assignee": "jarvis", "priority": "medium", "complexity": "standard",
        "cycle": "CYCLE-07", "created": "2026-07-19", "updated": "2026-07-19",
    }
    p = write_cortex_pair(d, "T-999", fm, "# OBJ\nX\n# BLK\n- hold\n")[0]
    text = p.read_text(encoding="utf-8")
    assert 'action:"HALT_AND_REPORT"' in text
    p.write_text(text.replace('action:"HALT_AND_REPORT"', 'action:"ESCALATE"'), encoding="utf-8")

    fm2, body2 = parse_cortex_file(p)
    out = write_cortex_pair(d / "out", "T-999", fm2, body2)[0].read_text(encoding="utf-8")
    assert 'action:"ESCALATE"' in out
    assert "HALT_AND_REPORT" not in out


def test_blk_corrupted_condition_heals() -> None:
    """An action embedded inside the condition string is stripped on rewrite."""
    d = Path(tempfile.mkdtemp())
    fm = {
        "id": "T-999", "status": "open", "governor": "alfred",
        "assignee": "jarvis", "priority": "medium", "complexity": "standard",
        "cycle": "CYCLE-07", "created": "2026-07-19", "updated": "2026-07-19",
    }
    src = write_cortex_pair(d, "T-999", fm, "# OBJ\nDo thing\n# BLK\n- hold\n")[0]
    text = src.read_text(encoding="utf-8")
    clean = 'BLK:b1{condition:"hold", action:"HALT_AND_REPORT"}'
    assert clean in text
    corrupted = (
        'BLK:b1{condition:"wait for review, action=HALT_AND_REPORT", '
        'action:"HALT_AND_REPORT"}'
    )
    src.write_text(text.replace(clean, corrupted), encoding="utf-8")

    fm2, body2 = parse_cortex_file(src)
    out = write_cortex_pair(d / "out", "T-999", fm2, body2)[0].read_text(encoding="utf-8")
    assert 'condition:"wait for review"' in out
    blk = re.search(r"BLK:b1\{([^}]*)\}", out)
    assert blk is not None
    assert blk.group(1).count("action:") == 1


def test_proc_kv_and_bullet_steps_survive_second_rewrite() -> None:
    """PROC serialized as ``- action=X`` (and plain bullets) must render.

    Regression: parse_cortex_file emits steps as ``- action=X``; the old
    renderer only accepted ``N.`` numbered lines, so PROC vanished on the
    second rewrite (issue task-update-degrada).
    """
    body = (
        "# OBJ\nX\n\n"
        "# PROC\n- action=first step\n- action=second step\n- plain bullet step\n"
    )
    d = Path(tempfile.mkdtemp())
    fm = {
        "id": "T-999", "status": "open", "governor": "alfred",
        "assignee": "jarvis", "priority": "medium", "complexity": "standard",
        "cycle": "CYCLE-07", "created": "2026-07-19", "updated": "2026-07-19",
    }
    p = write_cortex_pair(d, "T-999", fm, body)[0]
    text = p.read_text(encoding="utf-8")
    for needle in (
        'STP:step1{action:"first step"}',
        'STP:step2{action:"second step"}',
        'STP:step3{action:"plain bullet step"}',
    ):
        assert needle in text, needle
    # Second generation: parse the rendered file and rewrite again.
    fm2, body2 = parse_cortex_file(p)
    out = write_cortex_pair(d / "out", "T-999", fm2, body2)[0].read_text(encoding="utf-8")
    assert out.count("STP:step") >= 3
    assert 'action:"first step"' in out
    assert 'action:"plain bullet step"' in out


def test_blk_condition_with_action_substring_not_truncated() -> None:
    """A condition ending in "transaction:"/"interaction=" must not strip."""
    body = "# OBJ\nX\n\n# BLK\n- verify transaction: COMMITTED\n"
    d = Path(tempfile.mkdtemp())
    fm = {
        "id": "T-999", "status": "open", "governor": "alfred",
        "assignee": "jarvis", "priority": "medium", "complexity": "standard",
        "cycle": "CYCLE-07", "created": "2026-07-19", "updated": "2026-07-19",
    }
    text = write_cortex_pair(d, "T-999", fm, body)[0].read_text(encoding="utf-8")
    assert 'condition:"verify transaction: COMMITTED"' in text


def test_task_sections_fidelity_roundtrip() -> None:
    """PRE/AC/BLK/NOTE/EVIDENCE survive a full parse→render cycle."""
    body = (
        "# OBJ\nShip the fix.\n\n"
        "# PRE\n- tests green\n- review done\n\n"
        "# PROC\n1. patch handler\n2. run suite\n\n"
        "# AC\n- AC-1: bug gone\n\n"
        "# BLK\n- external dep missing\n\n"
        "# NOTE\nfirst note\n\n"
        "# EVIDENCE\npytest output\n"
    )
    d = Path(tempfile.mkdtemp())
    fm = {
        "id": "T-999", "status": "open", "governor": "alfred",
        "assignee": "jarvis", "priority": "medium", "complexity": "standard",
        "cycle": "CYCLE-07", "created": "2026-07-19", "updated": "2026-07-19",
    }
    p = write_cortex_pair(d, "T-999", fm, body)[0]
    fm2, body2 = parse_cortex_file(p)
    out = write_cortex_pair(d / "out", "T-999", fm2, body2)[0].read_text(encoding="utf-8")
    for needle in (
        'text:"tests green"', 'text:"review done"',
        'action:"patch handler"', 'action:"run suite"',
        'criterion:"AC-1: bug gone"',
        'condition:"external dep missing"',
        "first note", "pytest output",
    ):
        assert needle in out, needle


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
