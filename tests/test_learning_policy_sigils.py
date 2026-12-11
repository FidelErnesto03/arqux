"""Learning-policy sigils are first-class (Heimdall audit H-01, BLP-010).

`learn-policies.cortex` uses THR/POL/PRT/GTE/RUL, but `_SIGIL_DEFS` did not
declare them, so `cortex.migrate(add-dialect)` refused with "unknown sigils"
and the BLP-010 precondition "contract_line('POL') no nulo" was false.
"""

from __future__ import annotations

from pathlib import Path

from arqux.formats import contract_line
from arqux.handlers.cortex.migrate import add_dialect_transform
from arqux.state import cortex_verify

LEARNING_SIGILS = ("THR", "POL", "PRT", "GTE", "RUL")

LEGACY_POLICY = """$0

# -- $0: LEARNING POLICY GLOSSARY --
# Sigil | Name | Type | Risk | Description
# THR   | threshold  | attrs | M | Learning thresholds
# POL   | policy     | attrs | M | Learning policy
# PRT   | protected  | attrs | H | Protected targets
# GTE   | gate       | attrs | H | Mutation gate
# RUL   | rule       | attrs | H | Executable enforce rule
# IDN   | identity   | attrs | B | Identity descriptor
# KNW   | knowledge  | attrs | B | Knowledge entry

$1: IDENTITY

IDN:learn_policies{name:"arqux_default", version:"0.1.0", status:"current"}

$2: SCORING

THR:golden{name:"golden", observed:1, repeated:2, pattern:3, candidate:5}

$3: PROTECTED

PRT:critical{name:"critical", items:"IDN|AXM"}

$4: POLICY

POL:candidate{name:"candidate", action:"score", enforce:"CODE"}
POL:auto{name:"auto", action:"apply", enforce:"CODE"}

$5: GATES

GTE:default{name:"default", default:"dry_run_first", enforce:"CODE"}
RUL:no_secret{name:"no_secret", on:"*", check:"secret_pattern", enforce:"CODE"}

$6: KNOWLEDGE

KNW:thresholds{name:"thresholds", topic:"thresholds", content:"Promotion thresholds", status:"current"}
"""


def test_learning_sigils_have_contracts() -> None:
    for sigil in LEARNING_SIGILS:
        assert contract_line(sigil), f"{sigil}: no canonical declaration"


def test_add_dialect_migrates_legacy_learning_policy(tmp_path: Path) -> None:
    migrated = add_dialect_transform(LEGACY_POLICY)
    assert "$0:format{cortex:1.0" in migrated
    for sigil in LEARNING_SIGILS:
        assert f"{sigil.lower()}_contract" in migrated

    target = tmp_path / "learn-policies.cortex"
    target.write_text(migrated, encoding="utf-8")
    report = cortex_verify(target)
    assert report["valid"], report


def test_add_dialect_is_idempotent_for_learning_policy() -> None:
    once = add_dialect_transform(LEGACY_POLICY)
    assert add_dialect_transform(once) == once
