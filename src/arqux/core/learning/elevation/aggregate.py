"""Aggregation of source entries into target-shaped values (data table).

BLP-004: the generator never emits governance placeholder vocabulary. It
derives fields from the real source entries; validation (one contract shared
with scan) decides whether the resulting payload is elevatable or must be
suppressed as noise.
"""
from __future__ import annotations

import re
from typing import Any

from ..protocol import LearningDocument

_LIFECYCLE_VALUES = {
    "closed", "open", "active", "in_progress", "done", "pending",
    "completed", "ok", "success", "failed",
}

# Structural defaults only: no placeholder prose/content. A target whose real
# fields are absent stays incomplete and fails validation (or is suppressed).
TARGET_FIELD_DEFAULTS: dict[str, dict[str, Any]] = {
    "LNG": {"type": "operational"},
    "KNW": {"status": "active"},
    "SES": {},
    "CNST": {"severity": "blocking", "survive": "min"},
    "STP": {"status": "current", "survive": "min"},
}


def _sources(document: LearningDocument, source_entries: list[str]) -> list[Any]:
    wanted = set(source_entries)
    found = []
    for _section, e in document.iter_entries():
        if f"{e.sigil}:{e.name}" in wanted:
            found.append(e)
    return found


def aggregate_value(document: LearningDocument, source_entries: list[str], target: str) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    # Collect EVERY distinct signal per key — first-wins merging collapses a
    # cluster of real sessions into a single generic outcome ("active"),
    # which is what produced boilerplate lessons on elevation.
    collected: dict[str, list[str]] = {}
    keys = (
        "topic", "outcome", "decision", "lesson", "risk", "statement",
        "content", "cause", "prevention", "rule", "action", "reason",
        "owner", "input", "output", "type",
    )
    for e in _sources(document, source_entries):
        value = e.value if isinstance(e.value, dict) else {}
        for key in keys:
            v = value.get(key)
            if isinstance(v, str) and v:
                if key not in merged:
                    merged[key] = v
                bucket = collected.setdefault(key, [])
                if v not in bucket:
                    bucket.append(v)
        if value.get("user_validated") is True or str(value.get("user_validated", "")).lower() == "true":
            merged["user_validated"] = True

    if target == "LNG" and source_entries:
        # Every distinct signal counts: a cluster of sessions whose outcome is
        # just a lifecycle word (closed/active) still carries its real lesson
        # in output/input/decision. Short-circuiting on the first non-empty
        # key dropped those real signals and produced boilerplate lessons.
        pool = (
            list(collected.get("lesson", []))
            + list(collected.get("outcome", []))
            + list(collected.get("output", []))
            + list(collected.get("input", []))
            + list(collected.get("decision", []))
        )
        meaningful = []
        for v in pool:
            if v.strip() and v.strip().casefold() not in _LIFECYCLE_VALUES and v not in meaningful:
                meaningful.append(v)
        if meaningful:
            merged["lesson"] = (
                f"Recurring pattern across {len(source_entries)} sessions: "
                + "; ".join(meaningful[:5])
            )
        else:
            merged.pop("lesson", None)
        merged["evidence_ref"] = ", ".join(source_entries[:10]) + ("..." if len(source_entries) > 10 else "")

    defaults = dict(TARGET_FIELD_DEFAULTS.get(target, {}))
    if target == "LNG":
        merged.setdefault("type", defaults["type"])
    elif target == "KNW":
        content = merged.get("content") or merged.get("lesson") or merged.get("outcome")
        if content:
            merged["content"] = content
        if not str(merged.get("topic", "")).strip():
            # KNW requires topic in the codec (E032). Derive it from the real
            # source text (never placeholder prose); an empty payload stays
            # incomplete and fails validation.
            seed = str(merged.get("topic") or content or merged.get("lesson") or "").strip()
            if seed:
                first_sentence = re.split(r"[.;\n]", seed, maxsplit=1)[0].strip()
                words = first_sentence.split()
                merged["topic"] = " ".join(words[:8])[:80] or seed[:80]
        merged.setdefault("status", defaults["status"])
    elif target == "SES":
        pass
    elif target == "CNST":
        merged.setdefault("severity", defaults["severity"])
        merged.setdefault("survive", defaults["survive"])
    elif target == "STP":
        merged.setdefault("status", defaults["status"])
        merged.setdefault("survive", defaults["survive"])
    return merged


__all__ = ["TARGET_FIELD_DEFAULTS", "aggregate_value"]
