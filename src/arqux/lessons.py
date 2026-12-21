"""Shared lesson extraction from brain/meta-brain artifacts (BLP-011).

Used by session.bootstrap (compact preview) and workspace.lessons (full
workspace lesson listing with metadata). Both shapes are supported: proper
LNG attrs entries and legacy markdown bullet lists under a LESSONS section.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

LESSON_MIN_CHARS: int = 40


def lessons_from_brain(
    brain_path: Path | str,
    source: str,
    *,
    max_chars: int | None = 200,
    include_metadata: bool = False,
) -> list[dict[str, Any]]:
    """Extract non-stub lessons from *brain_path* with *source* label."""
    path = Path(brain_path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    try:
        from .cortex.reader import cortex_to_dict

        doc = cortex_to_dict(text)
        for sec in doc.get("sections") or []:
            for entry in sec.get("entries") or []:
                if entry.get("sigil") != "LNG":
                    continue
                value = entry.get("attrs") or entry.get("value") or {}
                if not isinstance(value, dict):
                    continue
                lesson = str(value.get("lesson") or value.get("content") or "").strip()
                if len(lesson) < LESSON_MIN_CHARS:
                    continue
                item: dict[str, Any] = {
                    "source": source,
                    "name": entry.get("name", ""),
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
        if len(lesson) < LESSON_MIN_CHARS:
            continue
        item = {
            "source": source,
            "name": "",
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
            })
        out.append(item)
    return out


__all__ = ["LESSON_MIN_CHARS", "lessons_from_brain"]
