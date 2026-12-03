"""BLP-007 BUG-3 — legacy task artifacts lack the executable AUD contract.

Tasks written before the AUD-append feature carry the ``# AUD`` pipe-table
row but no ``AUD:<name>_contract{...type:...}`` declaration in ``$0``.
``append_cortex_section`` then produces a file the codec rejects with
I001_UNDECLARED_SYMBOL and the surgical write rolls back — leaving
``task.claim/complete/fail`` unusable on those artifacts.

Fixes under test: the write path self-declares the sigil it appends
(``task_mutate._ensure_sigil_declared``), ``cortex.migrate`` ``add-dialect``
declares prospective sigils for the artifact kind, and fresh artifacts were
already covered by ``formats._build_glossary`` (Fix C — verification only).
"""
from __future__ import annotations

from pathlib import Path

from arqux.core.state import _cc_parser
from arqux.core.task_mutate import (
    _ensure_sigil_declared,
    append_cortex_section,
)
from arqux.handlers.cortex.migrate import add_dialect_transform
from arqux.handlers.task import _write_task_mutation

#: Minimal legacy task: comment glossary + format + WRK contract, but NO
#: executable AUD declaration — the exact shape of EXPERTA T-001.cortex.
LEGACY_TASK = """$0

# -- $0: ARQUX GOVERNANCE GLOSSARY --
# Sigil | Name | Type | Risk | Cognitive Layer | Description
# WRK   | work       | attrs      | B | Working        | Current execution state
# AUD   | audit      | attrs      | M | Prefrontal     | Verification/audit record
#
$0:format{cortex:1.0, encoding:UTF-8}
WRK:wrk_contract{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"ArqUX WRK entry", open:true}

$1: TASK

WRK:task{id:"T-001", status:"open", governor:"Alfred", assignee:"", priority:"high", complexity:"standard", cycle:"CYCLE-03", created:"2026-11-13", updated:"2026-11-13"}
"""


def _parse_ok(text: str) -> bool:
    try:
        _cc_parser.parse_cortex(text, path="test.cortex")
        return True
    except Exception:
        return False


# --- Fix A: write path self-declares ----------------------------------------

def test_append_declares_missing_aud_contract():
    out = append_cortex_section(LEGACY_TASK, "EVIDENCE", "e1", "task done")
    assert 'AUD:aud_contract{type:"attrs"' in out
    # Declaration lands inside the $0 block (before the first $N: section)…
    assert out.index("AUD:aud_contract") < out.index("$1: TASK")
    # …and the appended entry still lands at the end.
    assert 'AUD:e1{text:"task done"}' in out
    assert _parse_ok(out), "mutated artifact must re-parse under codec-cortex"


def test_append_idempotent_when_aud_already_declared():
    once = append_cortex_section(LEGACY_TASK, "EVIDENCE", "e1", "done")
    twice = append_cortex_section(once, "NOTES", "n1", "extra note")
    assert twice.count("AUD:aud_contract") == 1
    assert _parse_ok(twice)


def test_ensure_sigil_declared_scoped_to_zero_block():
    """A ``type:``-carrying AUD *data* entry outside $0 must NOT count as a
    declaration — only contracts inside the glossary satisfy I001."""
    text = LEGACY_TASK + 'AUD:stray{type:"infrastructure", note:"lesson"}\n'
    out = _ensure_sigil_declared(text, "AUD")
    assert "AUD:aud_contract" in out


def test_ensure_sigil_declared_unknown_sigil_passthrough():
    assert _ensure_sigil_declared(LEGACY_TASK, "ZZZ") == LEGACY_TASK


def test_append_preserves_glossary_bytes():
    out = append_cortex_section(LEGACY_TASK, "EVIDENCE", "e1", "done")
    # Everything before the injected declaration is byte-identical.
    head = LEGACY_TASK.split("$0:format")[0]
    assert out.startswith(head)
    assert "# AUD   | audit" in out  # comment table untouched


# --- Fix B: add-dialect declares prospective sigils --------------------------

def test_add_dialect_declares_prospective_aud_for_task_artifacts():
    """``add-dialect`` must declare AUD on task artifacts even though the
    file does not use AUD yet — the handler will append it on complete."""
    out = add_dialect_transform(LEGACY_TASK)
    assert "AUD:aud_contract" in out
    assert _parse_ok(out)


def test_add_dialect_still_declares_used_but_undeclared_sigils():
    "Regression: a file USING AUD without declaring it still gets repaired."
    text = LEGACY_TASK + 'AUD:e9{text:"already there"}\n'
    # Strip any AUD declaration to simulate the broken state.
    assert "AUD:aud_contract" not in text
    out = add_dialect_transform(text)
    assert "AUD:aud_contract" in out
    assert _parse_ok(out)


def test_add_dialect_no_anchor_no_prospective_aud():
    """Non-task artifacts (no WRK:task anchor) do not gain AUD."""
    brain_like = LEGACY_TASK.replace("WRK:task{", "WRK:other{")
    out = add_dialect_transform(brain_like)
    assert "AUD:aud_contract" not in out


# --- End-to-end: the surgical write path that used to roll back --------------

def test_mutate_task_artifact_completes_legacy_task(tmp_path: Path):
    """The exact reported failure: ``task.complete`` on a legacy artifact
    aborted with I001 rollback. Now the AUD contract is injected first."""
    target = tmp_path / "T-001.cortex"
    target.write_text(LEGACY_TASK, encoding="utf-8")
    _write_task_mutation(
        target, "T-001",
        attr_updates={"status": "done", "updated": "2026-12-03"},
        append=("EVIDENCE", "completion", "verified against CA list"),
    )
    text = target.read_text(encoding="utf-8")
    assert 'status:"done"' in text
    assert "AUD:aud_contract" in text
    assert 'AUD:completion{text:"verified against CA list"}' in text
    assert _parse_ok(text)
