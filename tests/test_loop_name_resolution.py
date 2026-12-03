"""BLP-007 BUG-1 — loop handlers must operate on legacy hyphenated names.

Loops registered before the 2026-12-01 canonicalization fix carry names
like ``blp002-integracion-pipeline`` verbatim in the brain ``LOOP:`` entries.
The shared selector API normalizes selector names (``-`` → ``_``) and therefore
cannot address those entries; ``handlers/loops.py`` must resolve and write by
the stored name instead (Heimdall HM-01: no changes to ``core/state/_crud.py``).
"""
from __future__ import annotations

import pytest

from arqux import loops as loops_mod
from arqux.handlers.loops import (
    _find,
    _set,
    loop_advance,
    loop_complete,
    loop_deactivate,
    loop_remove,
    loop_suggest,
    loop_wake,
)

BRAIN = """\
$1: FOCUS

FCS:x{what:"t"}

$9: LOOPS

LOOP:blp002-integracion-pipeline{state:"active", index:"0", retries:"0", phases:"a, b", recurrence:"on_bootstrap", max_stall:"60", expected_duration:"", next:"resume integration", checkpoint:"mid pipeline", owner:"", session:"SES001", claimed_by:"", claim_ts:"0", created:"1", last_run:"0", last_activity:"0"}
"""


@pytest.fixture
def legacy(proj):
    """Project whose brain holds a legacy hyphenated LOOP entry."""
    (proj / ".arqux" / "brain.cortex").write_text(BRAIN, encoding="utf-8")
    return proj


@pytest.fixture
def proj(tmp_path):
    (tmp_path / ".arqux").mkdir()
    (tmp_path / ".arqux" / "brain.cortex").write_text(
        "$1: FOCUS\n\nFCS:x{what:\"t\"}\n", encoding="utf-8")
    return tmp_path


def _loop(proj, name):
    return next((l for l in loops_mod.load_loops(proj / ".arqux" / "brain.cortex")
                 if l["name"] == name), None)


def _text(out):
    return str(out)


# --- CA-01: mutations on hyphenated stored names ----------------------------

def test_complete_hyphenated_loop(legacy):
    out = loop_complete(path=str(legacy), name="blp002-integracion-pipeline",
                        summary="done")
    assert "INTERNAL_ERROR" not in _text(out)
    assert "ok" in _text(out)
    assert _loop(legacy, "blp002-integracion-pipeline")["state"] == "done"


def test_deactivate_hyphenated_loop(legacy):
    out = loop_deactivate(path=str(legacy), name="blp002-integracion-pipeline")
    assert "INTERNAL_ERROR" not in _text(out)
    assert _loop(legacy, "blp002-integracion-pipeline")["state"] == "paused"


def test_advance_hyphenated_loop(legacy):
    out = loop_advance(path=str(legacy), name="blp002-integracion-pipeline",
                       checkpoint="phase a done")
    assert "INTERNAL_ERROR" not in _text(out)
    loop = _loop(legacy, "blp002-integracion-pipeline")
    assert loop["index"] == "1" and loop["checkpoint"] == "phase a done"


def test_remove_hyphenated_loop(legacy):
    # armed → allowed; legacy entry is active, deactivate first
    loop_deactivate(path=str(legacy), name="blp002-integracion-pipeline")
    out = loop_remove(path=str(legacy), name="blp002-integracion-pipeline")
    assert "INTERNAL_ERROR" not in _text(out)
    assert _loop(legacy, "blp002-integracion-pipeline")["state"] == "removed"


def test_canonical_spelling_resolves_same_entry(legacy):
    """``blp002_integracion_pipeline`` must reach the hyphenated entry."""
    loop = _find(str(legacy), "blp002_integracion_pipeline")
    assert loop is not None
    assert loop["name"] == "blp002-integracion-pipeline"
    out = loop_deactivate(path=str(legacy), name="blp002_integracion_pipeline")
    assert "ok" in _text(out)
    assert _loop(legacy, "blp002-integracion-pipeline")["state"] == "paused"


# --- HM-01: exact match wins over canonical on name collision ---------------

BRAIN_COLLISION = BRAIN + """\
LOOP:a_b{state:"active", index:"0", retries:"0", phases:"", recurrence:"on_bootstrap", max_stall:"60", expected_duration:"", next:"", checkpoint:"", owner:"", session:"", claimed_by:"", claim_ts:"0", created:"1", last_run:"0", last_activity:"0"}
"""
# 'a-b' canonicalizes to 'a_b' — both entries coexist; each must stay distinct.
BRAIN_COLLISION = BRAIN_COLLISION.replace(
    "LOOP:blp002-integracion-pipeline",
    "LOOP:a-b")


@pytest.fixture
def collision(proj):
    (proj / ".arqux" / "brain.cortex").write_text(BRAIN_COLLISION, encoding="utf-8")
    return proj


def test_find_prefers_exact_match(collision):
    assert _find(str(collision), "a-b")["name"] == "a-b"
    assert _find(str(collision), "a_b")["name"] == "a_b"


def test_mutation_hits_exact_entry_not_canonical_twin(collision):
    out = loop_deactivate(path=str(collision), name="a-b")
    assert "ok" in _text(out)
    assert _loop(collision, "a-b")["state"] == "paused"
    assert _loop(collision, "a_b")["state"] == "active"


# --- suggest / wake use the same resolution ---------------------------------

def test_suggest_hyphenated(legacy):
    out = loop_suggest(path=str(legacy), name="blp002-integracion-pipeline")
    assert "ok" in _text(out)
    assert "blp002-integracion-pipeline" in str(out.fields.get("suggestions"))
    out = loop_suggest(path=str(legacy), name="blp002_integracion_pipeline")
    assert "ok" in _text(out)


def test_wake_uses_stored_name(legacy):
    loop_wake(path=str(legacy), name="blp002-integracion-pipeline",
              checkpoint="resume")
    wake = legacy / ".arqux" / "loops" / "blp002-integracion-pipeline.wake"
    assert wake.exists()
    pl = loops_mod.dispatch_pending_loops(legacy / ".arqux" / "brain.cortex")
    assert pl["loop"] == "blp002-integracion-pipeline"


def test_claim_stamp_persists_for_hyphenated(legacy):
    """dispatch claim stamping must reach hyphenated entries too — a silent
    failure here disables multi-session claim protection (V-lease)."""
    pl = loops_mod.dispatch_pending_loops(
        legacy / ".arqux" / "brain.cortex", claimant="exec-A")
    assert pl["loop"] == "blp002-integracion-pipeline"
    loop = _loop(legacy, "blp002-integracion-pipeline")
    assert loop["claimed_by"] == "exec-A"


# --- residual selector failure maps to NOT_FOUND, never INTERNAL_ERROR -------

def test_set_unknown_name_reports_not_found(proj):
    res = _set(str(proj), "ghost-loop", {"state": "done"})
    assert "error" in res
    assert res.get("code") == "NOT_FOUND" or "not found" in res["error"].lower()
