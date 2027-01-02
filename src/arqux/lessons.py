"""Shared lesson extraction from brain/meta-brain artifacts (BLP-011/004).

Used by session.bootstrap (compact preview) and workspace.lessons (full
workspace lesson listing with metadata). Both shapes are supported: proper
LNG attrs entries and legacy markdown bullet lists under a LESSONS section.
BLP-004 extends workspace.lessons to discover KNW entries elevated into the
meta-brain $3 KNOWLEDGE with provenance (source_project/source_lesson/
evidence_ref), without changing the legacy LNG rules.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from . import config as runtime_config


def lessons_from_brain(
    brain_path: Path | str,
    source: str,
    *,
    max_chars: int | None = 200,
    include_metadata: bool = False,
    include_knw: bool = False,
) -> list[dict[str, Any]]:
    """Extract non-stub lessons from *brain_path* with *source* label."""
    path = Path(brain_path)
    min_chars = int(runtime_config.get("bootstrap.lessons_min_chars", path=brain_path))
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    try:
        from .cortex.reader import cortex_to_dict

        doc = cortex_to_dict(text)
        allowed_sigils = {"LNG"} | ({"KNW"} if include_knw else set())
        for sec in doc.get("sections") or []:
            for entry in sec.get("entries") or []:
                sigil = entry.get("sigil")
                if sigil not in allowed_sigils:
                    continue
                value = entry.get("attrs") or entry.get("value") or {}
                if not isinstance(value, dict):
                    continue
                if sigil == "KNW":
                    lesson = str(value.get("content") or value.get("lesson") or "").strip()
                    if not lesson:
                        continue
                    if not (
                        value.get("source_project")
                        or value.get("source_lesson")
                        or value.get("evidence_ref")
                    ):
                        continue
                else:
                    lesson = str(value.get("lesson") or value.get("content") or "").strip()
                    if len(lesson) < min_chars:
                        continue
                item: dict[str, Any] = {
                    "source": source,
                    "name": entry.get("name", ""),
                    "sigil": sigil,
                    "lesson": lesson[:max_chars] if max_chars is not None else lesson,
                }
                if include_metadata:
                    project = str(value.get("source_project") or value.get("project") or "")
                    item.update({
                        "source_project": project,
                        "project": project,
                        "type": str(value.get("type") or ""),
                        "date": str(value.get("date") or ""),
                        "status": str(value.get("status") or ""),
                        "scope": str(value.get("scope") or ""),
                        "topic": str(value.get("topic") or ""),
                        "cause": str(value.get("cause") or ""),
                        "prevention": str(value.get("prevention") or ""),
                        "source_lesson": str(value.get("source_lesson") or ""),
                        "evidence_ref": str(value.get("evidence_ref") or ""),
                    })
                out.append(item)
    except Exception:  # noqa: BLE001 — markdown fallback below still runs
        pass
    if out:
        return out

    in_lessons = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("$") and ":" in stripped:
            in_lessons = stripped.lower().lstrip("$0123456789.: ").startswith("lesson")
            continue
        if not in_lessons or not stripped.startswith("-"):
            continue
        lesson = stripped.lstrip("-").strip().lstrip("- ").strip()
        if len(lesson) < min_chars:
            continue
        item = {
            "source": source,
            "name": "",
            "sigil": "LNG",
            "lesson": lesson[:max_chars] if max_chars is not None else lesson,
        }
        if include_metadata:
            item.update({
                "source_project": "",
                "project": "",
                "type": "legacy",
                "date": "",
                "status": "current",
                "scope": source,
                "topic": "",
                "cause": "",
                "prevention": "",
                "source_lesson": "",
                "evidence_ref": "",
            })
        out.append(item)
    return out


__all__ = ["lessons_from_brain"]
