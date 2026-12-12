"""Common protocol layer (BLP-012 §8).

Every governed domain answers the same question with the same shape:
*where am I, what is legal next, what is missing, and where is the manual*.
This module owns that shape. Domain views import it; they do not redefine it.

Contents
--------
``protocol_envelope``
    The single introspection payload shared by every domain view.
``instructive_error``
    A rejection that teaches the next step: ordering errors must carry
    ``missing_step``, ``next_command`` and ``manual_ref``.
``ManualIndex``
    One manual per domain, served from the packaged ``guides.cortex``
    corpus (the same source ``handler.how_to`` uses).
``resolve_unique``
    Deterministic resolution by explicit path/identifier. Ambiguity is
    returned as data, never resolved by guessing.
``stamp_provenance``
    The single writer of ``last_writer`` metadata for governed writes.
``content_sha256``
    The hash both provenance and integrity compare against.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from ..cortex_out import CortexOUT
from .timeutil import now_iso as _now_iso

ENVELOPE_KEYS: tuple[str, ...] = (
    "domain",
    "state",
    "steps_done",
    "next_legal",
    "blocking",
    "commands",
    "evidence_pending",
    "provenance",
    "manual_ref",
)

_LIST_KEYS = ("steps_done", "next_legal", "blocking", "commands", "evidence_pending")


def protocol_envelope(
    domain: str,
    *,
    state: str | None = None,
    steps_done: list[str] | None = None,
    next_legal: list[str] | None = None,
    blocking: list[str] | None = None,
    commands: dict[str, str] | list[str] | None = None,
    evidence_pending: list[str] | None = None,
    provenance: str | None = None,
    manual_ref: str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """Build the one introspection payload every domain returns.

    List fields default to ``[]`` so callers never have to distinguish
    "absent" from "empty"; ``domain`` is always present. Domain-specific
    payload (``items``, ``meta``, ...) rides in ``extra`` at the top level,
    never replacing a common key.
    """
    if not isinstance(domain, str) or not domain.strip():
        raise ValueError("protocol_envelope requires a non-empty domain")
    envelope: dict[str, Any] = {
        "domain": domain,
        "state": state,
        "steps_done": list(steps_done or []),
        "next_legal": list(next_legal or []),
        "blocking": list(blocking or []),
        "commands": dict(commands or {}) if isinstance(commands, dict) else list(commands or []),
        "evidence_pending": list(evidence_pending or []),
        "provenance": provenance,
        "manual_ref": manual_ref,
    }
    for key, value in extra.items():
        if key in ENVELOPE_KEYS:
            raise ValueError(f"extra key {key!r} would shadow a common envelope key")
        envelope[key] = value
    return envelope


def instructive_error(
    code: str,
    message: str,
    *,
    missing_step: str | None = None,
    next_command: str | None = None,
    manual_ref: str | None = None,
    **fields: Any,
) -> CortexOUT:
    """Rejection that teaches: code, what is missing, the command, the manual.

    When the error is about *order* (``missing_step`` provided), the next
    command and the manual reference are mandatory. A rejection with no
    way out is a defect, not a guard.
    """
    if missing_step is not None:
        missing = [
            name
            for name, value in (
                ("next_command", next_command),
                ("manual_ref", manual_ref),
            )
            if not value
        ]
        if missing:
            raise ValueError(
                "instructive ordering error requires " + ", ".join(missing)
            )
    payload: dict[str, Any] = {"code": code}
    payload["missing_step"] = missing_step
    payload["next_command"] = next_command
    payload["manual_ref"] = manual_ref
    payload.update(fields)
    return CortexOUT.error(message, **payload)


class ManualIndex:
    """One manual per domain, loaded from the packaged ``guides.cortex``.

    The corpus is the same one ``handler.how_to`` serves, so a domain
    manual cannot drift into a second copy. Loading is lazy and read-only.
    """

    ROOT_TOPIC = "arqux_operation_manual"

    def __init__(self, guides_path: str | Path | None = None) -> None:
        self._guides_path = Path(guides_path) if guides_path is not None else None
        self._guides: list[dict[str, Any]] | None = None

    def _load(self) -> list[dict[str, Any]]:
        if self._guides is not None:
            return self._guides
        if self._guides_path is None:
            # Reuse the packaged-corpus loader so there is exactly one parser.
            from ..handlers.handler import _load_guides  # noqa: PLC0415

            self._guides = _load_guides(include_domains=True)
        else:
            from ..handlers.cortex import handler_schemas as cortex_schemas  # noqa: PLC0415

            entry_list = next(
                h for h in cortex_schemas if h["name"] == "cortex.entry.list"
            )["fn"]
            out = entry_list(str(self._guides_path), section="$1")
            fields = out.fields if hasattr(out, "fields") else {}
            entries = fields.get("entries") or []
            self._guides = [
                {"topic": e["name"], **(e.get("value") or {})}
                for e in entries
                if e.get("sigil") == "GDE"
            ]
        return self._guides

    def index(self) -> list[dict[str, str]]:
        """Return the domain manual index: topic + its actionable reference."""
        return [
            {"topic": guide["topic"], "manual_ref": self.manual_ref(guide["topic"])}
            for guide in sorted(self._load(), key=lambda g: g.get("topic", ""))
            if guide.get("kind") == "domain"
        ]

    def get(self, domain: str) -> dict[str, Any] | None:
        """Exact topic/name/domain match, case-insensitive. Never guesses."""
        needle = domain.casefold().strip()
        for guide in self._load():
            names = {
                str(guide.get("topic", "")).casefold(),
                str(guide.get("name", "")).casefold(),
                str(guide.get("domain", "")).casefold(),
            }
            if needle in names:
                topic = guide.get("topic")
                return {"topic": topic, "manual_ref": self.manual_ref(topic), **guide}
        return None

    def has(self, domain: str) -> bool:
        return self.get(domain) is not None

    def manual_ref(self, domain: str) -> str:
        return f"handler.how_to(topic='{domain}')"


def resolve_unique(
    candidates: Iterable[str | Path],
    *,
    kind: str,
    ident: str,
) -> dict[str, Any]:
    """Resolve an identifier to exactly one artifact, or say why not.

    Ordering is sorted so the same inputs always produce the same result,
    independent of filesystem walk order. This is what stops a reader from
    merging two artifacts that share an identifier.
    """
    paths = sorted({str(Path(c).expanduser().resolve()) for c in candidates})
    if not paths:
        return {
            "status": "not_found",
            "kind": kind,
            "ident": ident,
            "path": None,
            "candidates": [],
        }
    if len(paths) > 1:
        return {
            "status": "ambiguous",
            "kind": kind,
            "ident": ident,
            "path": None,
            "candidates": paths,
        }
    return {
        "status": "ok",
        "kind": kind,
        "ident": ident,
        "path": paths[0],
        "candidates": paths,
    }


def boot_guidance() -> dict[str, Any]:
    """The two fields a fresh agent needs at boot (BLP-012 OPP-8).

    ``manual_index`` makes every domain manual reachable without prior
    knowledge; ``next_actions`` names the first legal calls. Additive: it
    never replaces a boot payload, only annotates it.
    """
    manual = ManualIndex()
    return {
        "manual_index": manual.index(),
        "next_actions": [
            "governance.protocol(action='index')",
            manual.manual_ref(ManualIndex.ROOT_TOPIC),
        ],
    }


def content_sha256(content: str | bytes) -> str:
    """Hash of the exact bytes a writer persists (UTF-8 for text)."""
    data = content.encode("utf-8") if isinstance(content, str) else content
    return hashlib.sha256(data).hexdigest()


def stamp_provenance(
    *,
    handler: str,
    agent: str,
    content: str | bytes,
    at: str | None = None,
) -> dict[str, str]:
    """Build the provenance record every governed write must carry."""
    if not handler or not agent:
        raise ValueError("provenance requires handler and agent")
    return {
        "handler": handler,
        "agent": agent,
        "sha256": content_sha256(content),
        "at": at or _now_iso(),
    }
