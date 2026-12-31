"""Brain maintenance and assisted-learning handlers (EXPERTA issues 2026-12-09).

This module implements the governed operations requested by the two EXPERTA
issues:

* ``cortex.archive`` — move a selection of entries to an integral, verifiable
  historical ``.cortex`` file before removing them from the brain.
* ``cortex.brain.stats`` — size/count/age report by section and sigil, with
  archive candidates.
* ``cortex.learn.inventory`` — compact, paginated LNG inventory with
  deterministic grouping hints (read-only).
* ``cortex.learn.coverage`` — omission report: which identifiers of the source
  lessons do not appear in the consolidated KNW (read-only).
* ``cortex.learn.consolidate`` — atomic LNG -> KNW consolidation; the agent
  supplies the grouping and the self-contained content.
* ``session.compact`` — fold a range of closed SES entries into one stage
  entry preserving BLPs, tasks, decisions, gaps and timelog references.

All mutating handlers share the same contract: ``dry_run`` by default, a
``preview_hash`` bound to the reviewed plan, atomic write, post-write
verification and rollback (AXM:silent_corruption). No handler invents content:
the agent always supplies the target text.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ...constants import ARQUX_DIR, BRAIN_CORTEX
from ...cortex.atomic import atomic_write_text
from ...cortex.reader import cortex_to_dict
from ...cortex.transaction import guard_write
from ...cortex.writer import _format_entry, write_cortex_from_json
from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from .entries import _file_lock

_SECTION_RE = re.compile(r"^\$?(\d+)$")
_TICKET_RE = re.compile(r"\b[A-Z][A-Z0-9]{1,9}-\d+\b")
_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_NUMBER_RE = re.compile(r"\b\d{2,}\b")
_PATH_RE = re.compile(r"(?:/[\w.-]+){2,}")
_HANDLER_RE = re.compile(r"\b[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+\b")

_STOPWORDS = {
    "about", "after", "again", "against", "because", "before", "being",
    "between", "cannot", "could", "every", "first", "found", "given",
    "known", "other", "should", "since", "still", "their", "there", "these",
    "thing", "those", "through", "under", "using", "value", "where", "which",
    "while", "would", "without", "project", "session", "entries", "entry",
    "lesson", "source", "sources", "content", "status",
}

_GENERIC_OUTCOMES = {
    "closed", "open", "active", "in_progress", "done", "pending",
    "completed", "ok", "success", "failed",
}


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _resolve_brain(path: str | None) -> Path | None:
    """Resolve a project root, ``.arqux`` dir or brain file to brain.cortex."""
    if not path:
        return None
    p = Path(path).expanduser().resolve()
    if p.is_file():
        return p
    if p.name == ARQUX_DIR:
        candidate = p / BRAIN_CORTEX
        return candidate if candidate.is_file() else None
    candidate = p / ARQUX_DIR / BRAIN_CORTEX
    if candidate.is_file():
        return candidate
    candidate = p / BRAIN_CORTEX
    return candidate if candidate.is_file() else None


def _project_root(brain: Path) -> Path:
    return brain.parent.parent if brain.parent.name == ARQUX_DIR else brain.parent


def _section_id(value: str | int) -> str:
    m = _SECTION_RE.match(str(value).strip())
    if not m:
        raise ValueError(f"invalid section id: {value!r}")
    return f"${m.group(1)}"


def _iter_entries(doc: dict[str, Any]):
    for sec in doc.get("sections", []):
        sid = str(sec.get("id", ""))
        for entry in sec.get("entries") or []:
            yield sid, sec, entry


def _entry_hash(entry: dict[str, Any]) -> str:
    return hashlib.sha256(_format_entry(entry).encode("utf-8")).hexdigest()


def _entry_date(entry: dict[str, Any]) -> str:
    value = entry.get("attrs")
    if not isinstance(value, dict):
        return ""
    for key in ("date", "updated", "closed", "created", "last_turn"):
        raw = str(value.get(key) or "").strip()
        if raw:
            return raw[:10]
    return ""


def _entry_text(entry: dict[str, Any]) -> str:
    value = entry.get("attrs")
    if isinstance(value, dict):
        return " ".join(str(v) for v in value.values() if v is not None)
    body = entry.get("body")
    return str(body or "")


def _select(
    doc: dict[str, Any],
    *,
    section: str | None = None,
    sigil: str | None = None,
    names: list[str] | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[tuple[str, dict[str, Any]]]:
    wanted_section = _section_id(section) if section else None
    wanted_sigil = sigil.upper() if sigil else None
    wanted_names = {n.split(":", 1)[-1] for n in (names or [])}
    selected: list[tuple[str, dict[str, Any]]] = []
    for sid, _sec, entry in _iter_entries(doc):
        if wanted_section and sid != wanted_section:
            continue
        if wanted_sigil and str(entry.get("sigil", "")).upper() != wanted_sigil:
            continue
        if wanted_names and str(entry.get("name")) not in wanted_names:
            continue
        if date_from or date_to:
            entry_day = _entry_date(entry)
            if not entry_day:
                continue
            if date_from and entry_day < date_from:
                continue
            if date_to and entry_day > date_to:
                continue
        selected.append((sid, entry))
    return selected


def _preview_hash(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:16]


def _next_section_id(doc: dict[str, Any]) -> str:
    used = [
        int(_SECTION_RE.match(str(sec.get("id", ""))).group(1))
        for sec in doc.get("sections", [])
        if _SECTION_RE.match(str(sec.get("id", "")))
    ]
    return f"${max(used or [0]) + 1}"


def _section_title(doc: dict[str, Any], sid: str) -> str:
    for sec in doc.get("sections", []):
        if str(sec.get("id", "")) == sid:
            return str(sec.get("title") or "")
    return ""


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _agent_id(ctx: PermissionContext | None) -> str:
    return str((ctx.effective_agent if ctx and ctx.effective_agent else "") or "unknown")


def _pulse_section(brain: Path, doc: dict[str, Any]) -> str:
    """Resolve the PULSE-titled section; never write evidence to ACTIVE_CONTEXT."""
    from ...core.state._crud import crud_section_id_for_title

    try:
        existing = crud_section_id_for_title(brain, "PULSE")
    except Exception:  # noqa: BLE001 — resolution is best-effort
        existing = None
    if existing and any(str(sec.get("id")) == existing for sec in doc.get("sections", [])):
        return existing
    sid = _next_section_id(doc)
    _ensure_section(doc, sid, "PULSE")
    return sid


def _next_event_id(doc: dict[str, Any]) -> str:
    highest = 0
    for _sid, _sec, entry in _iter_entries(doc):
        if str(entry.get("sigil", "")).upper() != "AUD":
            continue
        value = entry.get("attrs") if isinstance(entry.get("attrs"), dict) else {}
        for raw in (value.get("event"), entry.get("name")):
            match = re.search(r"E[-_](\d+)$", str(raw or ""))
            if match:
                highest = max(highest, int(match.group(1)))
    return f"E-{highest + 1:04d}"


def _append_audit(
    doc: dict[str, Any],
    brain: Path,
    *,
    kind: str,
    detail: str,
    ctx: PermissionContext | None,
    extra: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """Append a canonical PULSE AUD event (visible to evidence.list)."""
    sid = _pulse_section(brain, doc)
    event = _next_event_id(doc)
    value = {
        "date": _now_iso(),
        "event": event,
        "task": "-",
        "kind": kind,
        "agent": _agent_id(ctx),
        "result": detail,
        "evidence": detail,
    }
    if extra:
        value.update({k: v for k, v in extra.items() if v not in (None, "")})
    _add_entry(doc, sid, "AUD", event.replace("-", "_"), value, title="PULSE")
    return sid, event


def _ensure_section(doc: dict[str, Any], sid: str, title: str = "") -> dict[str, Any]:
    for sec in doc.get("sections", []):
        if str(sec.get("id", "")) == sid:
            return sec
    sec = {"id": sid, "title": title, "entries": []}
    doc.setdefault("sections", []).append(sec)
    return sec


def _add_entry(
    doc: dict[str, Any], sid: str, sigil: str, name: str, value: dict[str, Any],
    *, title: str = "",
) -> dict[str, Any]:
    sec = _ensure_section(doc, sid, title)
    taken = {str(e.get("name")) for e in sec.get("entries") or []}
    final = name
    n = 2
    while final in taken:
        final = f"{name}_{n}"
        n += 1
    entry = {"sigil": sigil, "name": final, "attrs": dict(value)}
    sec.setdefault("entries", []).append(entry)
    return entry


def _remove_entries(doc: dict[str, Any], selected: list[tuple[str, dict[str, Any]]]) -> int:
    targets = {id(entry) for _sid, entry in selected}
    removed = 0
    for sec in doc.get("sections", []):
        kept = []
        for entry in sec.get("entries") or []:
            if id(entry) in targets:
                removed += 1
            else:
                kept.append(entry)
        sec["entries"] = kept
    return removed


def _write_brain_verified(
    brain: Path,
    before_text: str,
    doc: dict[str, Any],
    *,
    allowed_sections: set[str],
    verify: Any,
) -> tuple[dict[str, Any] | None, str]:
    """Write brain atomically with guard + post-write verification + rollback.

    Rollback failures never escape the handler: they are reported in the error
    string (the caller returns OUT-ERROR). Rollback writes do NOT consume the
    backup chain (keep_backup=False): a rejected state must never become the
    recovery point a later ``cortex.restore_backup`` would restore.
    """
    after_text = write_cortex_from_json(doc)
    try:
        atomic_write_text(after_text, str(brain))
    except Exception as exc:  # noqa: BLE001
        return None, f"write failed: {exc}"

    violation = guard_write(
        str(brain), before_text,
        allowed_sections=allowed_sections | {"$0.1", "$19"},
    )
    if violation:
        # guard_write restores the pre-write bytes internally; do not write
        # again (a second restore would overwrite a concurrent commit).
        return None, violation.get("error", "transaction guard rejected write")

    try:
        post_doc = cortex_to_dict(brain.read_text(encoding="utf-8"))
        problem = verify(post_doc)
    except Exception as exc:  # noqa: BLE001
        problem = str(exc)
    if problem:
        try:
            atomic_write_text(before_text, str(brain), keep_backup=False)
        except Exception as exc:  # noqa: BLE001
            return None, f"post-write verification failed: {problem}; ROLLBACK FAILED: {exc}"
        return None, f"post-write verification failed: {problem} (rolled back)"
    return {"bytes": len(after_text.encode("utf-8"))}, ""


def _archive_doc_for(archive_path: Path, brain_doc: dict[str, Any], entries: list[dict[str, Any]], label: str) -> dict[str, Any]:
    if archive_path.is_file():
        doc = cortex_to_dict(archive_path.read_text(encoding="utf-8"))
    else:
        doc = {"sections": []}
        glossary = brain_doc.get("glossary")
        if glossary:
            doc["glossary"] = copy.deepcopy(glossary)
    sid = _next_section_id(doc)
    doc.setdefault("sections", []).append({
        "id": sid,
        "title": label,
        "entries": [copy.deepcopy(entry) for entry in entries],
    })
    return doc


def _verify_archive(archive_path: Path, expected: list[dict[str, Any]]) -> str:
    got = cortex_to_dict(archive_path.read_text(encoding="utf-8"))
    got_hashes = sorted(_entry_hash(e) for _sid, _sec, e in _iter_entries(got))
    want_hashes = sorted(_entry_hash(e) for e in expected)
    missing = [h for h in want_hashes if h not in got_hashes]
    if missing:
        return f"archive copy is missing {len(missing)} of {len(want_hashes)} entries"
    return ""


def archive_handler(
    path: str,
    *,
    section: str | None = None,
    sigil: str | None = None,
    names: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    archive_to: str | None = None,
    dry_run: bool = True,
    confirm_hash: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Archive entries to a historical .cortex file, then remove them.

    ``names`` is a comma-separated list of exact entry names (``SIGIL:name``
    or ``name``). At least one filter is required: an unfiltered archive would
    move the whole brain.
    """
    brain = _resolve_brain(path)
    if brain is None:
        return CortexOUT.error(f"brain.cortex not found from path={path!r}", code="NOT_FOUND")

    name_list = [n.strip() for n in (names or "").split(",") if n.strip()]
    if not any((section, sigil, name_list, date_from, date_to)):
        return CortexOUT.error(
            "archive requires at least one filter (section, sigil, names, date_from, date_to) — refusing to move the whole brain",
            code="INVALID_ARGS",
        )

    with _file_lock(str(brain)):
        before_text = brain.read_text(encoding="utf-8")
        doc = cortex_to_dict(before_text)
        selected = _select(
            doc, section=section, sigil=sigil, names=name_list,
            date_from=date_from, date_to=date_to,
        )
        if not selected:
            return CortexOUT.error("no entries match the archive filters", code="NOT_FOUND")

        label = f"ARCHIVE {_today()}"
        default_path = brain.parent / "archive" / f"brain-{_today()}.cortex"
        archive_path = Path(archive_to).expanduser().resolve() if archive_to else default_path
        if archive_path.resolve() == brain.resolve():
            return CortexOUT.error(
                "archive_to cannot be the brain being archived: the copy would be overwritten by the rewrite and the entries would be lost",
                code="INVALID_ARGS",
            )
        plan = {
            "operation": "archive",
            "brain": str(brain),
            "archive_to": str(archive_path),
            "label": label,
            "entries": [
                {"section": sid, "sigil": e.get("sigil"), "name": e.get("name"), "sha256": _entry_hash(e)}
                for sid, e in selected
            ],
        }
        preview = _preview_hash(plan)
        sections = {sid for sid, _e in selected}

        if dry_run:
            return CortexOUT.work(
                f"cortex.archive dry-run entries={len(selected)}",
                mode="dry_run", count=len(selected), entries=plan["entries"],
                archive_to=str(archive_path), preview_hash=preview,
                brain_bytes_before=len(before_text.encode("utf-8")),
                sections=sorted(sections),
            )

        if confirm_hash != preview:
            return CortexOUT.error(
                "preview approval required before archiving: run dry_run, review the plan, then pass confirm_hash",
                code="PREVIEW_MISMATCH", preview_hash=preview,
            )

        archive_path.parent.mkdir(parents=True, exist_ok=True)
        archive_doc = _archive_doc_for(archive_path, doc, [e for _s, e in selected], label)
        archive_text = write_cortex_from_json(archive_doc)
        try:
            atomic_write_text(archive_text, str(archive_path), keep_backup=True)
        except Exception as exc:  # noqa: BLE001
            return CortexOUT.error(f"archive write failed: {exc}", code="ARCHIVE_FAILED")
        archive_error = _verify_archive(archive_path, [e for _s, e in selected])
        if archive_error:
            return CortexOUT.error(
                f"archive integrity check failed (brain untouched): {archive_error}",
                code="ARCHIVE_VERIFY_FAILED", archive_to=str(archive_path),
            )

        removed = _remove_entries(doc, selected)
        pulse, event_id = _append_audit(
            doc, brain,
            kind="archive",
            detail=f"cortex.archive count={removed} to={archive_path}",
            ctx=ctx,
            extra={
                "count": removed,
                "sections": ",".join(sorted(sections)),
                "archive_to": str(archive_path),
                "archive_sha256": hashlib.sha256(archive_text.encode("utf-8")).hexdigest(),
            },
        )
        sections.add(pulse)

        def verify(post_doc: dict[str, Any]) -> str:
            remaining = {
                (str(e.get("sigil")), str(e.get("name")))
                for _s, _sec, e in _iter_entries(post_doc)
            }
            left = [f"{e.get('sigil')}:{e.get('name')}" for _s, e in selected
                    if (str(e.get("sigil")), str(e.get("name"))) in remaining]
            if left:
                return f"{len(left)} archived entries still present: {', '.join(left[:5])}"
            if not any(
                isinstance(e.get("attrs"), dict) and str(e["attrs"].get("event")) == event_id
                for _s, _sec, e in _iter_entries(post_doc)
            ):
                return f"AUD:{event_id} archive event was not written to PULSE"
            return ""

        result, error = _write_brain_verified(
            brain, before_text, doc, allowed_sections=sections, verify=verify,
        )
        if error:
            return CortexOUT.error(error, code="ARCHIVE_FAILED", archive_to=str(archive_path))
        return CortexOUT.work(
            f"cortex.archive ok entries={removed} to={archive_path}",
            mode="applied", count=removed, archive_to=str(archive_path),
            archive_sha256=hashlib.sha256(archive_text.encode("utf-8")).hexdigest(),
            brain_bytes_after=(result or {}).get("bytes"),
            preview_hash=preview,
        )


def brain_stats_handler(
    path: str,
    *,
    age_days: int = 30,
    max_entries: int = 200,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Report brain size, family counts, oldest entries and archive candidates."""
    brain = _resolve_brain(path)
    if brain is None:
        return CortexOUT.error(f"brain.cortex not found from path={path!r}", code="NOT_FOUND")
    text = brain.read_text(encoding="utf-8")
    doc = cortex_to_dict(text)
    cutoff = datetime.now(timezone.utc).date().toordinal() - max(0, int(age_days))

    sections: list[dict[str, Any]] = []
    by_sigil: dict[str, int] = {}
    oldest: dict[str, dict[str, Any]] = {}
    candidates: list[dict[str, Any]] = []
    total_entries = 0
    for sec in doc.get("sections", []):
        sid = str(sec.get("id", ""))
        entries = sec.get("entries") or []
        size = sum(len(_format_entry(e).encode("utf-8")) for e in entries)
        sections.append({
            "section": sid, "title": sec.get("title", ""),
            "entries": len(entries), "bytes": size,
        })
        for entry in entries:
            total_entries += 1
            sigil = str(entry.get("sigil", ""))
            by_sigil[sigil] = by_sigil.get(sigil, 0) + 1
            day = _entry_date(entry)
            if day and (sigil not in oldest or day < oldest[sigil]["date"]):
                oldest[sigil] = {"name": entry.get("name"), "date": day, "section": sid}
            if day:
                try:
                    ordinal = (
                        datetime.strptime(day, "%Y-%m-%d")
                        .replace(tzinfo=timezone.utc)
                        .date()
                        .toordinal()
                    )
                except ValueError:
                    ordinal = None
                if ordinal is not None and ordinal < cutoff:
                    candidates.append({
                        "sigil": sigil, "name": entry.get("name"),
                        "section": sid, "date": day, "reason": f"older than {age_days}d",
                    })
    heavy = [name for name, count in by_sigil.items() if count > max_entries]
    for sigil in heavy:
        candidates.append({
            "sigil": sigil, "name": "*", "section": "*",
            "count": by_sigil[sigil], "reason": f"family exceeds {max_entries} entries",
        })

    return CortexOUT.work(
        f"cortex.brain.stats ok entries={total_entries} bytes={len(text.encode('utf-8'))}",
        path=str(brain), file_bytes=len(text.encode("utf-8")),
        total_entries=total_entries, sections=sections, by_sigil=by_sigil,
        oldest=oldest, archive_candidates=candidates,
        policy={"age_days": age_days, "max_entries": max_entries},
    )


def _tokens(text: str) -> set[str]:
    return {
        t for t in re.findall(r"[a-z0-9_]{4,}", text.casefold())
        if t not in _STOPWORDS and not t.isdigit()
    }


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _normalized(entry: dict[str, Any], section: str) -> dict[str, Any]:
    value = entry.get("attrs") if isinstance(entry.get("attrs"), dict) else {}
    text = _entry_text(entry)
    name = str(entry.get("name", ""))
    return {
        "name": name,
        "selector": f"{entry.get('sigil')}:{name}",
        "section": section,
        "date": _entry_date(entry),
        "type": str(value.get("type") or ""),
        "status": str(value.get("status") or ""),
        "cause": str(value.get("cause") or "")[:200],
        "lesson": str(value.get("lesson") or "")[:240],
        "prevention": str(value.get("prevention") or "")[:200],
        "user_validated": str(value.get("user_validated") or "").lower() == "true",
        "tickets": sorted(set(_TICKET_RE.findall(text))),
    }


def _trim_item(item: dict[str, Any], level: int) -> dict[str, Any]:
    limits = [(200, 240, 200), (120, 160, 120), (60, 90, 60), (0, 0, 0)][min(level, 3)]
    trimmed = dict(item)
    trimmed["cause"] = item["cause"][: limits[0]] if limits[0] else ""
    trimmed["lesson"] = item["lesson"][: limits[1]] if limits[1] else ""
    trimmed["prevention"] = item["prevention"][: limits[2]] if limits[2] else ""
    return trimmed


def _inventory_payload(
    entries: list[dict[str, Any]],
    overlaps: list[dict[str, Any]],
    *,
    sigil: str,
    page: int,
    page_size: int,
    total: int,
    start: int,
    threshold: float,
    max_chars: int,
    offset_mode: bool,
    chars: int = 0,
) -> dict[str, Any]:
    next_offset = start + len(entries)
    more = next_offset < total
    return {
        "sigil": sigil.upper(),
        "page": page,
        "page_size": page_size,
        "total": total,
        "returned": len(entries),
        "next_offset": next_offset if more else None,
        # In offset mode the cursor is next_offset; next_page is not emitted
        # (nulling it AFTER fitting the budget used to overflow max_chars).
        "next_page": (page + 1 if more else None) if not offset_mode else None,
        "chars": chars,
        "max_chars": max_chars,
        "entries": entries,
        "overlaps": overlaps,
        "hints": {
            "ordering": "date,name",
            "overlap_metric": "jaccard(tokens>=4,stopwords removed)",
            "threshold": threshold,
        },
    }


def _fit_inventory_page(
    items: list[dict[str, Any]],
    overlaps: list[dict[str, Any]],
    *,
    start: int,
    requested: int,
    max_chars: int,
    sigil: str,
    page: int,
    threshold: float,
    offset_mode: bool,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    total = len(items)
    entries: list[dict[str, Any]] = []
    for idx in range(start, min(start + requested, total)):
        candidate = entries + [items[idx]]
        payload = _inventory_payload(
            candidate, [], sigil=sigil, page=page, page_size=len(candidate),
            total=total, start=start, threshold=threshold,
            max_chars=max_chars, offset_mode=offset_mode,
        )
        if len(json.dumps(payload)) > max_chars:
            if not entries:
                for level in range(4):
                    trimmed = _trim_item(items[idx], level)
                    payload = _inventory_payload(
                        [trimmed], [], sigil=sigil, page=page, page_size=1,
                        total=total, start=start, threshold=threshold,
                        max_chars=max_chars, offset_mode=offset_mode,
                    )
                    if len(json.dumps(payload)) <= max_chars:
                        entries = [trimmed]
                        break
                else:
                    raise ValueError(
                        f"max_chars={max_chars} is too small to return even one inventory entry"
                    )
            break
        entries = candidate

    used_overlaps: list[dict[str, Any]] = []
    for overlap in overlaps[:200]:
        candidate = used_overlaps + [overlap]
        payload = _inventory_payload(
            entries, candidate, sigil=sigil, page=page, page_size=len(entries),
            total=total, start=start, threshold=threshold,
            max_chars=max_chars, offset_mode=offset_mode,
        )
        if len(json.dumps(payload)) <= max_chars:
            used_overlaps = candidate
        else:
            break

    while True:
        payload = _inventory_payload(
            entries, used_overlaps, sigil=sigil, page=page, page_size=len(entries),
            total=total, start=start, threshold=threshold,
            max_chars=max_chars, offset_mode=offset_mode,
        )
        # Publish `chars` as the exact size of the final payload. The field
        # itself contributes digits, so iterate to the fixed point.
        size = 0
        for _ in range(5):
            payload["chars"] = size
            measured = len(json.dumps(payload))
            if measured == size:
                break
            size = measured
        actual = len(json.dumps(payload))
        if actual <= max_chars:
            break
        if used_overlaps:
            used_overlaps.pop()
        elif len(entries) > 1:
            entries.pop()
        elif entries:
            trimmed = _trim_item(entries[0], 3)
            if trimmed == entries[0]:
                raise ValueError(
                    f"max_chars={max_chars} is too small to return even one inventory entry"
                )
            entries = [trimmed]
        else:
            raise ValueError(
                f"max_chars={max_chars} is too small to return the inventory metadata"
            )
    return entries, used_overlaps, payload


def inventory_handler(
    path: str,
    *,
    sigil: str = "LNG",
    page: int = 1,
    page_size: int = 30,
    overlap_threshold: float = 0.35,
    max_chars: int = 30000,
    offset: int | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Compact, paginated inventory of a family with deterministic hints."""
    brain = _resolve_brain(path)
    if brain is None:
        return CortexOUT.error(f"brain.cortex not found from path={path!r}", code="NOT_FOUND")
    try:
        page_i = max(1, int(page))
        size_i = max(1, min(200, int(page_size)))
        threshold = float(overlap_threshold)
        budget = int(max_chars)
        offset_i = None if offset is None else max(0, int(offset))
    except (TypeError, ValueError):
        return CortexOUT.error(
            "page, page_size, overlap_threshold and max_chars must be numeric",
            code="INVALID_ARGS",
        )
    if budget < 800:
        return CortexOUT.error(
            "max_chars must be >= 800 (metadata alone does not fit below that)",
            code="INVALID_ARGS",
        )

    doc = cortex_to_dict(brain.read_text(encoding="utf-8"))
    items = [
        _normalized(entry, sid)
        for sid, _sec, entry in _iter_entries(doc)
        if str(entry.get("sigil", "")).upper() == sigil.upper()
    ]
    items.sort(key=lambda item: (item["date"], item["name"]))

    token_sets = {
        item["selector"]: _tokens(" ".join([item["cause"], item["lesson"], item["prevention"]]))
        for item in items
    }
    overlaps = []
    for i, left in enumerate(items):
        for right in items[i + 1:]:
            score = _jaccard(token_sets[left["selector"]], token_sets[right["selector"]])
            if score >= threshold:
                overlaps.append({
                    "left": left["selector"], "right": right["selector"],
                    "jaccard": round(score, 3),
                })
    overlaps.sort(key=lambda pair: (-pair["jaccard"], pair["left"], pair["right"]))

    try:
        if offset_i is not None:
            start = offset_i
        else:
            # Page boundaries depend on how many entries fit the budget, so the
            # start of page N is the sum of the deterministic fits of pages
            # 1..N-1. This loop can raise the same budget error as the target
            # page; it is governed below, never propagated.
            start = 0
            for prior in range(1, page_i):
                fitted, _used, _payload = _fit_inventory_page(
                    items, overlaps, start=start, requested=size_i,
                    max_chars=budget, sigil=sigil, page=prior, threshold=threshold,
                    offset_mode=False,
                )
                if not fitted:
                    break
                start += len(fitted)

        entries, used_overlaps, payload = _fit_inventory_page(
            items, overlaps, start=start, requested=size_i,
            max_chars=budget, sigil=sigil, page=page_i, threshold=threshold,
            offset_mode=offset_i is not None,
        )
    except ValueError as exc:
        return CortexOUT.error(str(exc), code="INVALID_ARGS")

    return CortexOUT.work(
        f"cortex.learn.inventory ok sigil={sigil} total={len(items)} page={page_i}",
        **payload,
    )


def _identifiers(text: str) -> dict[str, list[str]]:
    return {
        "tickets": sorted(set(_TICKET_RE.findall(text))),
        "dates": sorted(set(_DATE_RE.findall(text))),
        "numbers": sorted(set(_NUMBER_RE.findall(text))),
        "handlers": sorted(set(_HANDLER_RE.findall(text))),
        "paths": sorted(set(_PATH_RE.findall(text))),
        "terms": sorted(_tokens(text)),
    }


def _coverage_report(target_text: str, sources: list[tuple[str, str]]) -> list[dict[str, Any]]:
    needle = target_text.casefold()
    report = []
    for name, text in sources:
        ids = _identifiers(text)
        missing = {kind: [token for token in values if token.casefold() not in needle]
                   for kind, values in ids.items()}
        missing = {kind: values for kind, values in missing.items() if values}
        report.append({"source": name, "missing": missing})
    return report


def coverage_handler(
    path: str,
    *,
    content: str | None = None,
    knw_name: str | None = None,
    source_lng: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Report identifiers present in the source lessons but absent in the KNW."""
    brain = _resolve_brain(path)
    if brain is None:
        return CortexOUT.error(f"brain.cortex not found from path={path!r}", code="NOT_FOUND")
    names = [n.strip() for n in (source_lng or "").split(",") if n.strip()]
    if not names:
        return CortexOUT.error("source_lng is required (comma-separated lesson names)", code="INVALID_ARGS")

    doc = cortex_to_dict(brain.read_text(encoding="utf-8"))
    sources: list[tuple[str, str]] = []
    for raw in names:
        name = raw.split(":", 1)[-1]
        found = [
            entry for _sid, _sec, entry in _iter_entries(doc)
            if str(entry.get("sigil", "")).upper() == "LNG" and str(entry.get("name")) == name
        ]
        if not found:
            return CortexOUT.error(f"source lesson not found: {raw}", code="NOT_FOUND")
        sources.append((name, _entry_text(found[0])))

    if content is None:
        if not knw_name:
            return CortexOUT.error("provide content or knw_name", code="INVALID_ARGS")
        found = [
            entry for _sid, _sec, entry in _iter_entries(doc)
            if str(entry.get("name")) == knw_name.split(":", 1)[-1]
        ]
        if not found:
            return CortexOUT.error(f"KNW not found: {knw_name}", code="NOT_FOUND")
        attrs = found[0].get("attrs") if isinstance(found[0].get("attrs"), dict) else {}
        content = str(attrs.get("content") or _entry_text(found[0]))

    report = _coverage_report(content, sources)
    omitted = sum(len(values) for item in report for values in item["missing"].values())
    return CortexOUT.work(
        f"cortex.learn.coverage ok sources={len(sources)} omitted={omitted}",
        target=knw_name or "content", sources=[name for name, _ in sources],
        coverage=report, omitted=omitted,
        note="Omission check only: it reports identifiers/terms absent from the target, not semantic quality.",
    )


def consolidate_handler(
    path: str,
    *,
    name: str | None = None,
    content: str | None = None,
    topic: str | None = None,
    section: str | None = None,
    source_lng: str | None = None,
    archive_to: str | None = None,
    apply: bool = False,
    confirm_hash: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Atomically consolidate LNG lessons into one self-contained KNW.

    The agent supplies ``name``, ``content`` and the ``source_lng`` list: the
    semantic grouping is the agent's judgement, not the engine's. Dry-run
    returns the plan, coverage report and preview_hash; apply requires that
    hash and writes KNW + removes sources in one atomic operation.
    """
    brain = _resolve_brain(path)
    if brain is None:
        return CortexOUT.error(f"brain.cortex not found from path={path!r}", code="NOT_FOUND")
    if not name or not content:
        return CortexOUT.error("name and content are required (agent-authored KNW)", code="INVALID_ARGS")
    target_name = name.split(":", 1)[-1]
    names = [n.strip().split(":", 1)[-1] for n in (source_lng or "").split(",") if n.strip()]
    if not names:
        return CortexOUT.error("source_lng is required (comma-separated lesson names)", code="INVALID_ARGS")
    if target_name in names:
        return CortexOUT.error("target KNW name cannot be one of its sources", code="INVALID_ARGS")
    if len(names) != len(set(names)):
        duplicates = sorted({name for name in names if names.count(name) > 1})
        return CortexOUT.error(
            f"source_lng contains duplicated names: {', '.join(duplicates)}",
            code="INVALID_ARGS",
        )

    with _file_lock(str(brain)):
        before_text = brain.read_text(encoding="utf-8")
        doc = cortex_to_dict(before_text)

        existing_target = [
            entry for _sid, _sec, entry in _iter_entries(doc)
            if str(entry.get("name")) == target_name
        ]
        if existing_target:
            return CortexOUT.error(
                f"target entry already exists: {existing_target[0].get('sigil')}:{target_name}",
                code="CONFLICT",
            )

        selected: list[tuple[str, dict[str, Any]]] = []
        seen: set[str] = set()
        for source_name in names:
            matches = [
                (sid, entry) for sid, _sec, entry in _iter_entries(doc)
                if str(entry.get("sigil", "")).upper() == "LNG"
                and str(entry.get("name")) == source_name
            ]
            if not matches:
                return CortexOUT.error(f"source lesson not found: {source_name}", code="NOT_FOUND")
            if len(matches) > 1 and source_name not in seen:
                return CortexOUT.error(
                    f"source lesson is ambiguous ({len(matches)} matches): {source_name}",
                    code="AMBIGUOUS",
                )
            seen.add(source_name)
            selected.append(matches[0])

        if section:
            target_section = _section_id(section)
            if not any(str(sec.get("id")) == target_section for sec in doc.get("sections", [])):
                return CortexOUT.error(
                    f"target section {target_section} does not exist", code="NOT_FOUND"
                )
        else:
            from ...core.state._crud import crud_section_id_for_title

            target_section = crud_section_id_for_title(brain, "KNOWLEDGE")
            if not target_section:
                return CortexOUT.error(
                    "no KNOWLEDGE-titled section found; pass section explicitly (never guess: $10 is SESSIONS in the canonical brain)",
                    code="NOT_FOUND",
                )

        archive_path: Path | None = None
        if archive_to:
            archive_path = Path(archive_to).expanduser().resolve()
            if archive_path == brain.resolve():
                return CortexOUT.error(
                    "archive_to cannot be the brain being consolidated: the archive copy would be overwritten",
                    code="INVALID_ARGS",
                )

        source_text = [(str(e.get("name")), _entry_text(e)) for _s, e in selected]
        coverage = _coverage_report(content, source_text)
        value = {
            "topic": topic or target_name,
            "content": content,
            "status": "current",
            "source_count": len(selected),
            "sources": ", ".join(name for name, _ in source_text),
        }
        plan = {
            "operation": "consolidate",
            "brain": str(brain),
            "target": {"sigil": "KNW", "name": target_name, "section": target_section, "value": value},
            "remove": [
                {"section": sid, "sigil": e.get("sigil"), "name": e.get("name"), "sha256": _entry_hash(e)}
                for sid, e in selected
            ],
            "archive_to": str(archive_path) if archive_path else "",
            "coverage": coverage,
        }
        preview = _preview_hash(plan)
        source_sections = {sid for sid, _e in selected}

        if not apply:
            return CortexOUT.work(
                f"cortex.learn.consolidate dry-run target=KNW:{target_name} sources={len(selected)}",
                mode="dry_run", target=f"KNW:{target_name}", section=target_section,
                sources=[e.get("name") for _s, e in selected], coverage=coverage,
                preview_hash=preview, diff=plan,
            )
        if confirm_hash != preview:
            return CortexOUT.error(
                "preview approval required before consolidating: run dry_run, review the plan, then pass confirm_hash",
                code="PREVIEW_MISMATCH", preview_hash=preview,
            )

        if archive_path is not None:
            archive_path.parent.mkdir(parents=True, exist_ok=True)
            archive_doc = _archive_doc_for(
                archive_path, doc, [e for _s, e in selected],
                f"CONSOLIDATED {_today()}",
            )
            archive_text = write_cortex_from_json(archive_doc)
            try:
                atomic_write_text(archive_text, str(archive_path), keep_backup=True)
            except Exception as exc:  # noqa: BLE001
                return CortexOUT.error(f"archive write failed: {exc}", code="ARCHIVE_FAILED")
            archive_error = _verify_archive(archive_path, [e for _s, e in selected])
            if archive_error:
                return CortexOUT.error(
                    f"archive integrity check failed (brain untouched): {archive_error}",
                    code="ARCHIVE_VERIFY_FAILED",
                )

        _add_entry(doc, target_section, "KNW", target_name, value, title=_section_title(doc, target_section))
        removed = _remove_entries(doc, selected)
        pulse, event_id = _append_audit(
            doc, brain,
            kind="consolidation",
            detail=f"cortex.learn.consolidate KNW:{target_name} removed={removed}",
            ctx=ctx,
            extra={
                "target": f"KNW:{target_name}",
                "count": removed,
                "sections": ",".join(sorted(source_sections)),
                "archive_to": str(archive_path) if archive_path else "",
            },
        )
        allowed = source_sections | {target_section, pulse}

        def verify(post_doc: dict[str, Any]) -> str:
            names_left = {
                str(e.get("name")) for _s, _sec, e in _iter_entries(post_doc)
                if str(e.get("sigil", "")).upper() == "LNG"
            }
            left = [n for n in names if n in names_left]
            if left:
                return f"source lessons still present: {', '.join(left[:5])}"
            target_found = any(
                str(e.get("sigil", "")).upper() == "KNW" and str(e.get("name")) == target_name
                for _s, _sec, e in _iter_entries(post_doc)
            )
            if not target_found:
                return f"target KNW:{target_name} was not written"
            if not any(
                isinstance(e.get("attrs"), dict) and str(e["attrs"].get("event")) == event_id
                for _s, _sec, e in _iter_entries(post_doc)
            ):
                return f"AUD:{event_id} consolidation event was not written to PULSE"
            return ""

        result, error = _write_brain_verified(
            brain, before_text, doc, allowed_sections=allowed, verify=verify,
        )
        if error:
            return CortexOUT.error(error, code="CONSOLIDATE_FAILED")
        return CortexOUT.work(
            f"cortex.learn.consolidate ok target=KNW:{target_name} removed={removed}",
            mode="applied", target=f"KNW:{target_name}", section=target_section,
            removed=removed, coverage=coverage, preview_hash=preview,
            brain_bytes_after=(result or {}).get("bytes"),
            archive_to=archive_to or "",
        )


def _session_number(name: str) -> int | None:
    m = re.match(r"^SES(\d+)$", name)
    return int(m.group(1)) if m else None


def _is_closed_session(entry: dict[str, Any]) -> bool:
    value = entry.get("attrs") if isinstance(entry.get("attrs"), dict) else {}
    state = str(value.get("state") or value.get("outcome") or "").casefold()
    return state == "closed" or bool(str(value.get("closed") or "").strip())


def compact_sessions_handler(
    path: str,
    *,
    from_session: str | None = None,
    to_session: str | None = None,
    name: str | None = None,
    summary: str | None = None,
    apply: bool = False,
    confirm_hash: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Fold a range of closed SES entries into one stage SES entry."""
    brain = _resolve_brain(path)
    if brain is None:
        return CortexOUT.error(f"brain.cortex not found from path={path!r}", code="NOT_FOUND")
    if not from_session or not to_session:
        return CortexOUT.error("from_session and to_session are required (e.g. SES016, SES039)", code="INVALID_ARGS")
    start, end = _session_number(from_session.split(":", 1)[-1]), _session_number(to_session.split(":", 1)[-1])
    if start is None or end is None or start > end:
        return CortexOUT.error("invalid session range", code="INVALID_ARGS")

    with _file_lock(str(brain)):
        before_text = brain.read_text(encoding="utf-8")
        doc = cortex_to_dict(before_text)
        selected: list[tuple[str, dict[str, Any]]] = []
        open_sessions: list[str] = []
        for sid, _sec, entry in _iter_entries(doc):
            if str(entry.get("sigil", "")).upper() != "SES":
                continue
            number = _session_number(str(entry.get("name", "")))
            if number is None or not (start <= number <= end):
                continue
            if not _is_closed_session(entry):
                open_sessions.append(str(entry.get("name")))
            selected.append((sid, entry))

        if not selected:
            return CortexOUT.error("no sessions found in the requested range", code="NOT_FOUND")
        if open_sessions:
            return CortexOUT.error(
                f"refusing to compact open session(s): {', '.join(open_sessions)}",
                code="VALIDATION", open_sessions=open_sessions,
            )

        merged = {"blps": [], "tasks": [], "decisions": [], "gaps": [], "timelogs": []}
        dates: list[str] = []
        closed: list[str] = []
        for _sid, entry in selected:
            value = entry.get("attrs") if isinstance(entry.get("attrs"), dict) else {}
            # Real brains use both "blp" (singular, one BLP) and "blps".
            for key in ("blp", "blps", "tasks", "decisions", "gaps"):
                target_key = "blps" if key == "blp" else key
                for item in str(value.get(key) or "").split(","):
                    item = item.strip()
                    if item and item not in ("-", "[]", "None") and item not in merged[target_key]:
                        merged[target_key].append(item)
            if value.get("date"):
                dates.append(str(value["date"])[:10])
            if value.get("closed"):
                closed.append(str(value["closed"]))
            if value.get("timelog"):
                merged["timelogs"].append(str(value["timelog"]))

        stage_name = name or f"SES{start:03d}_{end:03d}"
        source_names = [str(e.get("name")) for _s, e in selected]
        if stage_name in source_names:
            return CortexOUT.error("stage session name collides with a source session", code="CONFLICT")
        draft = (
            f"Sessions {source_names[0]}..{source_names[-1]} compacted. "
            f"BLPs: {', '.join(merged['blps']) or '-'}. "
            f"Tasks: {', '.join(merged['tasks']) or '-'}. "
            f"Decisions: {len(merged['decisions'])}. Gaps: {len(merged['gaps'])}."
        )
        last_attrs = (
            selected[-1][1].get("attrs")
            if isinstance(selected[-1][1].get("attrs"), dict)
            else {}
        )
        value = {
            "date": min(dates) if dates else "",
            "closed": max(closed) if closed else "",
            "state": "closed",
            "agent": str(last_attrs.get("agent") or _agent_id(ctx)),
            "project": str(last_attrs.get("project") or ""),
            "range": f"{source_names[0]}..{source_names[-1]}",
            "summary": summary or draft,
            "source_sessions": ", ".join(source_names),
            "blps": ", ".join(merged["blps"]),
            "tasks": ", ".join(merged["tasks"]),
            "decisions": " | ".join(merged["decisions"]),
            "gaps": " | ".join(merged["gaps"]),
            "timelogs": ", ".join(merged["timelogs"]),
        }
        plan = {
            "operation": "compact_sessions",
            "brain": str(brain),
            "range": [source_names[0], source_names[-1]],
            # The stage summary is authored/edited by the agent after the
            # preview; it is deliberately not part of the approval hash. The
            # hash binds the selection and the mechanically merged fields.
            "stage": {
                "name": stage_name,
                "value": {k: v for k, v in value.items() if k != "summary"},
            },
            "remove": [
                {"section": sid, "name": e.get("name"), "sha256": _entry_hash(e)}
                for sid, e in selected
            ],
        }
        preview = _preview_hash(plan)
        sections = {sid for sid, _e in selected}

        if not apply:
            return CortexOUT.work(
                f"session.compact dry-run range={source_names[0]}..{source_names[-1]} count={len(selected)}",
                mode="dry_run", count=len(selected), range=plan["range"],
                stage=stage_name, draft=draft, summary=summary or "", preview_hash=preview,
            )
        if confirm_hash != preview:
            return CortexOUT.error(
                "preview approval required before compacting: run dry_run, review the draft, then pass confirm_hash",
                code="PREVIEW_MISMATCH", preview_hash=preview,
            )

        target_section = selected[0][0]
        _add_entry(doc, target_section, "SES", stage_name, value,
                   title=_section_title(doc, target_section))
        removed = _remove_entries(doc, selected)
        pulse, event_id = _append_audit(
            doc, brain,
            kind="session_compaction",
            detail=f"session.compact range={plan['range']} removed={removed}",
            ctx=ctx,
            extra={
                "range": plan["range"],
                "count": removed,
                "stage": stage_name,
            },
        )
        sections.add(pulse)

        def verify(post_doc: dict[str, Any]) -> str:
            names_now = {
                str(e.get("name")) for _s, _sec, e in _iter_entries(post_doc)
                if str(e.get("sigil", "")).upper() == "SES"
            }
            left = [n for n in source_names if n in names_now]
            if left:
                return f"source sessions still present: {', '.join(left[:5])}"
            if stage_name not in names_now:
                return f"stage session {stage_name} was not written"
            if not any(
                isinstance(e.get("attrs"), dict) and str(e["attrs"].get("event")) == event_id
                for _s, _sec, e in _iter_entries(post_doc)
            ):
                return f"AUD:{event_id} compaction event was not written to PULSE"
            return ""

        result, error = _write_brain_verified(
            brain, before_text, doc, allowed_sections=sections, verify=verify,
        )
        if error:
            return CortexOUT.error(error, code="COMPACT_FAILED")
        return CortexOUT.work(
            f"session.compact ok range={plan['range']} removed={removed}",
            mode="applied", range=plan["range"], stage=stage_name,
            removed=removed, preview_hash=preview,
            brain_bytes_after=(result or {}).get("bytes"),
        )


def find_archived_pointer(project_root: Path, selector: str) -> dict[str, Any] | None:
    """Locate an archived entry by ``SIGIL:name`` under .arqux/archive/."""
    raw = selector.strip().strip("$")
    if ":" not in raw:
        return None
    sigil, name = raw.rsplit("/", 1)[-1].split(":", 1)
    name = name.strip()
    archive_dir = project_root / ARQUX_DIR / "archive"
    if not archive_dir.is_dir():
        return None
    for candidate in sorted(archive_dir.glob("*.cortex")):
        try:
            doc = cortex_to_dict(candidate.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        for sid, _sec, entry in _iter_entries(doc):
            if str(entry.get("sigil", "")).upper() == sigil.upper() and str(entry.get("name")) == name:
                return {"path": str(candidate), "section": sid, "sigil": sigil.upper(), "name": name}
    return None


__all__ = [
    "archive_handler",
    "brain_stats_handler",
    "compact_sessions_handler",
    "consolidate_handler",
    "coverage_handler",
    "find_archived_pointer",
    "inventory_handler",
]
