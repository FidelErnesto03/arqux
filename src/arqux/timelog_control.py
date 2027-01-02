"""Query, correction and purge of timelogs (CYCLE-14 / BLP-004).

This is the user's side of the timelog: read it as pure data, correct it with
an explicit revision, and delete what the user orders deleted.

Guarantees:

* **Query is read-only.** It computes durations and totals from the file and
  never writes. A multi-session view keeps provenance and creates no joint file.
* **Durations are reproducible.** ``end - start`` in UTC for closed intervals.
  Open, invalid (end before start), timezone-less and unparseable data are
  *flagged*, never corrected or filled in. No rounding, no minimums.
* **Totals are a union, not a blind sum.** Overlapping intervals are merged and
  parent/child hierarchy is respected, so an interval is never counted twice.
* **Correction is explicit and authorized.** It writes a revision with a reason
  and the user's instruction reference, and marks previously projected receipts
  stale — it never edits what was already sent.
* **Purge is exact and authorized.** Archive, summarize or delete an exact
  selection; a minimal tombstone keeps integrity without the deleted content,
  and nothing recreates it afterwards.
"""

from __future__ import annotations

import calendar
import re
import time
from contextlib import suppress
from pathlib import Path
from typing import Any

from . import config as runtime_config
from . import timelog_store
from .session_identity import brain_lock, brain_path, get_session

_TS_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(Z|[+-]\d{2}:?\d{2})?$")


def _parse_epoch(ts: str) -> tuple[int | None, bool]:
    """Return (epoch|None, has_explicit_timezone)."""
    if not ts:
        return None, False
    m = _TS_RE.match(ts.strip())
    if not m:
        return None, False
    year, month, day, hour, minute, second, zone = m.groups()
    try:
        epoch = calendar.timegm((int(year), int(month), int(day),
                                 int(hour), int(minute), int(second), 0, 0, 0))
    except (ValueError, OverflowError):
        return None, False
    if zone in (None, ""):
        return epoch, False
    if zone == "Z":
        return epoch, True
    sign = 1 if zone[0] == "+" else -1
    digits = zone[1:].replace(":", "")
    offset = sign * (int(digits[:2]) * 3600 + int(digits[2:]) * 60)
    return epoch - offset, True


def _now_epoch() -> int:
    return int(time.time())


def _iso(epoch: int) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


_INTERVAL_SEGMENT_RE = re.compile(r"\[([^/]*)/([^\]]*)\]")


def _segments(block: dict[str, Any]) -> list[tuple[str, str]]:
    """Segments of one block: additive ``intervals`` first, pair as fallback.

    BLP-006: a block reopened in another cycle carries ``intervals`` in the
    same ``[start/end][start/]`` notation as ``SES.intervals`` while
    ``start``/``end`` describe the current (latest) segment. Blocks without
    the attribute keep the historical single segment ``(start, end)``.
    """
    raw = str(block.get("intervals") or "").strip()
    if raw:
        segments = [
            (m.group(1), m.group(2))
            for m in _INTERVAL_SEGMENT_RE.finditer(raw)
        ]
        if segments:
            return segments
    return [(str(block.get("start") or ""), str(block.get("end") or ""))]


def _describe_multi_segment(
    name: str, block: dict[str, Any], segments: list[tuple[str, str]], raw: str,
) -> dict[str, Any]:
    """Duration and flags for a block with several preserved intervals."""
    flags: list[str] = []
    current_start, current_end = segments[-1]
    described: dict[str, Any] = {
        "block_id": name,
        "start": current_start,
        "end": current_end,
        "state": block.get("state", "open"),
        "flags": flags,
        "intervals": raw,
        "segment_count": len(segments),
        "last_activity": block.get("last_activity", ""),
    }
    closed_total = 0
    closed_valid = True
    open_start: tuple[str, int | None] | None = None
    for seg_start, seg_end in segments:
        start_epoch, start_tz = _parse_epoch(seg_start)
        if not start_tz and "start_without_timezone" not in flags:
            flags.append("start_without_timezone")
        if not seg_end:
            if open_start is None:
                open_start = (seg_start, start_epoch)
            continue
        end_epoch, end_tz = _parse_epoch(seg_end)
        if not end_tz and "end_without_timezone" not in flags:
            flags.append("end_without_timezone")
        if start_epoch is None or end_epoch is None:
            if "unparsable_timestamp" not in flags:
                flags.append("unparsable_timestamp")
            closed_valid = False
            continue
        if end_epoch < start_epoch:
            if "end_before_start" not in flags:
                flags.append("end_before_start")
            closed_valid = False
            continue
        closed_total += end_epoch - start_epoch
    if open_start is not None:
        flags.append("open" if block.get("state") != "unterminated" else "unterminated")
        described["duration_seconds"] = None
        described["closed_seconds"] = closed_total
        start_epoch = open_start[1]
        if start_epoch is None:
            described["elapsed_seconds"] = None
            return described
        now = _now_epoch()
        described["elapsed_seconds"] = max(0, now - start_epoch)
        described["elapsed_is_window"] = True
        described["as_of"] = _iso(now)
        return described
    described["duration_seconds"] = closed_total if closed_valid else None
    if closed_valid:
        described["closed_seconds"] = closed_total
    return described


def describe_block(name: str, block: dict[str, Any]) -> dict[str, Any]:
    """Duration and integrity flags for one activity block.

    An open block has no duration yet, but it is not unknown either: the server
    stamps ``last_activity`` and computes the elapsed window with its own clock,
    declaring it as a window rather than productive time (issue 2026-10-26).
    """
    raw_intervals = str(block.get("intervals") or "").strip()
    if raw_intervals:
        segments = _segments(block)
        if len(segments) > 1:
            return _describe_multi_segment(name, block, segments, raw_intervals)
    start, start_tz = _parse_epoch(block.get("start", ""))
    end_raw = block.get("end", "")
    state = block.get("state", "open")
    described: dict[str, Any] = {
        "block_id": name,
        "start": block.get("start", ""),
        "end": end_raw,
        "state": state,
        "flags": [],
    }
    if not start_tz:
        described["flags"].append("start_without_timezone")
    if not end_raw:
        described["flags"].append("open" if state != "unterminated" else "unterminated")
        described["duration_seconds"] = None
        described["last_activity"] = block.get("last_activity", "")
        if start is None:
            described["elapsed_seconds"] = None
            return described
        now = _now_epoch()
        described["elapsed_seconds"] = max(0, now - start)
        described["elapsed_is_window"] = True
        described["as_of"] = _iso(now)
        return described
    end, end_tz = _parse_epoch(end_raw)
    if not end_tz:
        described["flags"].append("end_without_timezone")
    if start is None or end is None:
        described["flags"].append("unparsable_timestamp")
        described["duration_seconds"] = None
        return described
    if end < start:
        described["flags"].append("end_before_start")
        described["duration_seconds"] = None
        return described
    described["duration_seconds"] = end - start
    return described


def union_seconds(blocks: list[dict[str, Any]]) -> dict[str, Any]:
    """Union of closed, eligible intervals — overlaps counted once.

    Returns the total, the merged intervals and the overlap count so the report
    can explain the definition and preserve provenance (AC-03).
    """
    intervals: list[tuple[int, int]] = []
    open_elapsed: list[int] = []
    open_count = 0
    for block in blocks:
        if block.get("state") in ("archived", "suppressed"):
            continue
        segments = _segments(block)
        if len(segments) > 1:
            block_open = False
            for seg_start, seg_end in segments:
                if not seg_end:
                    if not block_open:
                        block_open = True
                        open_count += 1
                        start_epoch, _ = _parse_epoch(seg_start)
                        if start_epoch is not None:
                            open_elapsed.append(max(0, _now_epoch() - start_epoch))
                    continue
                start, _ = _parse_epoch(seg_start)
                end, _ = _parse_epoch(seg_end)
                if start is None or end is None or end < start:
                    continue
                intervals.append((start, end))
            continue
        described = describe_block(block.get("block_id", ""), block)
        if described.get("duration_seconds") is None:
            if not block.get("end"):
                open_count += 1
                elapsed = described.get("elapsed_seconds")
                if elapsed is not None:
                    open_elapsed.append(elapsed)
            continue
        start, _ = _parse_epoch(block.get("start", ""))
        end, _ = _parse_epoch(block.get("end", ""))
        intervals.append((start, end))
    intervals.sort()
    merged: list[list[int]] = []
    overlaps = 0
    for start, end in intervals:
        if merged and start < merged[-1][1]:
            overlaps += 1
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    total = sum(end - start for start, end in merged)
    return {
        # Zero and unknown are different answers. While a block is open the
        # total cannot be known, so it is null — never 0 (issue 2026-10-26).
        "total_seconds": None if open_count else total,
        "closed_seconds": total,
        "open_elapsed_seconds": sum(open_elapsed),
        "open_block_count": open_count,
        "as_of": _iso(_now_epoch()),
        "interval_count": len(intervals),
        "overlaps_merged": overlaps,
        "definition": "union of closed intervals; overlapping time counted once. "
                      "total_seconds is null while any block is open; "
                      "open_elapsed_seconds is a window, not productive time",
        "merged": [{"start_epoch": s, "end_epoch": e} for s, e in merged],
    }


def query(
    project_root: Path | str,
    session_id: str,
    *,
    view: str = "session",
    opened_at: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> dict[str, Any]:
    """Read-only view of one session, or an explicit multi-session view."""
    if view == "multisession":
        sessions = timelog_store.list_timelogs(project_root)
        views = []
        for name in sessions:
            ses = name.split("_", 1)[0]
            document = timelog_store.load(project_root, ses, opened_at=None,
                                          path=timelog_store.timelog_dir(project_root) / name)
            if document is None:
                continue
            described = _describe_document(document, ses, view="session")
            described["file"] = name
            views.append(described)
        return {
            "view": "multisession",
            "provenance": "one entry per canonical file; no joint file is created",
            "sessions": views,
        }

    document = timelog_store.load(project_root, session_id, opened_at=opened_at)
    if document is None:
        return {"error": "timelog not found", "code": "TIMELOG_NOT_FOUND"}
    result = _describe_document(document, session_id, view="session")
    if limit is not None:
        result["blocks"] = result["blocks"][offset:offset + limit]
        result["offset"] = offset
        result["returned"] = len(result["blocks"])
    return result


def _projection_block_ids(raw: str) -> list[str]:
    """Block ids covered by a projection mark's ``block_id@revision`` list."""
    return [part.split("@", 1)[0] for part in (raw or "").split(",") if part]


def _describe_projections(marks: dict[str, Any]) -> list[dict[str, Any]]:
    """Read the native projection registry: what was sent where, and as what."""
    projections = []
    for key in sorted(marks):
        mark = marks[key]
        projections.append({
            "key": key,
            "operation": mark.get("operation", ""),
            "status": mark.get("status", "pending"),
            "destination": mark.get("destination", ""),
            "state": mark.get("state", "unknown"),
            "remote": mark.get("remote", ""),
            "blocks": mark.get("blocks", ""),
            "block_ids": _projection_block_ids(mark.get("blocks", "")),
            "interval": {"start": mark.get("start", ""), "end": mark.get("end", ""),
                         "minutes": mark.get("minutes", "")},
            "agent": mark.get("agent", ""),
            "projected_at": mark.get("projected_at", ""),
        })
    return projections


def _describe_document(document: dict[str, Any], session_id: str, *, view: str) -> dict[str, Any]:
    projections = _describe_projections(document.get("projections", {}))
    by_block: dict[str, list[dict[str, Any]]] = {}
    for mark in projections:
        for block_id in mark["block_ids"]:
            by_block.setdefault(block_id, []).append({
                "destination": mark["destination"],
                "remote": mark["remote"],
                "state": mark["state"],
                "status": mark["status"],
            })
    blocks = [
        describe_block(name, {**block, "block_id": name})
        for name, block in sorted(document["blocks"].items())
    ]
    for block in blocks:
        block["projections"] = by_block.get(block["block_id"], [])
    return {
        "view": view,
        "session_ref": session_id,
        "project": document.get("project", ""),
        "opened_at": document.get("opened", ""),
        "revision": document.get("revision", ""),
        "blocks": blocks,
        "projections": projections,
        "total": union_seconds([
            {**block, "block_id": name} for name, block in document["blocks"].items()
        ]),
    }


def summary(
    project_root: Path | str,
    session_id: str,
    *,
    period: str = "day",
) -> dict[str, Any]:
    """Aggregate the record by day, session or project.

    ``day`` counts blocks that start on the current UTC day (a block that
    crosses midnight is counted on its start day); ``session`` is the current
    session; ``project`` is every canonical file. Totals follow the union rule
    and stay ``null`` while any block is open.
    """
    if period not in ("day", "session", "project"):
        return {"error": f"unknown period {period!r}", "code": "TIMELOG_INVALID_PERIOD"}

    today = _iso(_now_epoch())[:10]
    per_session: list[dict[str, Any]] = []
    collected: list[dict[str, Any]] = []
    directory = timelog_store.timelog_dir(project_root)
    for name in timelog_store.list_timelogs(project_root):
        ses = name.split("_", 1)[0]
        if period == "session" and ses != session_id:
            continue
        document = timelog_store.load(project_root, ses, opened_at=None,
                                      path=directory / name)
        if document is None:
            continue
        blocks = [
            {**block, "block_id": key}
            for key, block in sorted(document["blocks"].items())
        ]
        if period == "day":
            blocks = [b for b in blocks if b.get("start", "")[:10] == today]
        if not blocks:
            continue
        per_session.append({
            "session_ref": ses,
            "file": name,
            "opened": document.get("opened", ""),
            "blocks": len(blocks),
            "total": union_seconds(blocks),
        })
        collected.extend(blocks)

    return {
        "period": period,
        "day": today if period == "day" else "",
        "as_of": _iso(_now_epoch()),
        "sessions": per_session,
        "total": union_seconds(collected),
        "definition": "per-session union of closed intervals, then union across sessions",
        "window_vs_productive": (
            "native blocks are work windows that include pauses between turns; "
            "they are not productive hours"
        ),
    }


def review(
    project_root: Path | str,
    session_id: str,
    *,
    block_id: str,
    changes: dict[str, Any],
    reason: str,
    authorization_ref: str,
    expected_revision: str | None = None,
    opened_at: str | None = None,
) -> dict[str, Any]:
    """Authorized correction: write a revision with reason, mark receipts stale."""
    if not reason or not authorization_ref:
        return {"error": "a correction needs a reason and the user's authorization reference",
                "code": "TIMELOG_AUTHORIZATION_REQUIRED"}

    def mutate(document: dict[str, Any]) -> bool:
        block = document["blocks"].get(block_id)
        if block is None:
            raise timelog_store.UnknownOperation(block_id)
        changed = False
        for key in ("start", "end", "state"):
            if key in changes and changes[key] != block.get(key):
                block[key] = changes[key]
                changed = True
        if not changed:
            return False
        block["note"] = reason
        block["auth"] = authorization_ref
        block["revision"] = str(int(document["revision"] or "0") + 1)
        # Previously projected receipts become stale; the remote copy is never
        # edited here.
        for receipt in document["receipts"].values():
            if receipt.get("status") == "pending":
                receipt["status"] = "stale"
        # The native projection marks that cover the corrected origin become
        # stale too: a changed block is no longer what was sent.
        for mark in document.get("projections", {}).values():
            if (mark.get("status") != "stale"
                    and block_id in _projection_block_ids(mark.get("blocks", ""))):
                mark["status"] = "stale"
        return True

    try:
        result = timelog_store.update(
            project_root, session_id, operation_ref=f"review:{block_id}",
            expected_revision=expected_revision, opened_at=opened_at, mutate=mutate,
        )
    except timelog_store.UnknownOperation:
        return {"error": f"block {block_id!r} is not recorded in this timelog",
                "code": "TIMELOG_BLOCK_NOT_FOUND"}
    if result.get("state") == "uncertain":
        return {"status": "pending", "code": "TIMELOG_WRITE_UNCERTAIN",
                "detail": result.get("error", "")}
    return {"status": "applied" if result.get("applied") else "noop",
            "session_ref": session_id, "revision": result.get("revision", ""),
            "block_id": block_id}


def purge(
    project_root: Path | str,
    session_id: str,
    *,
    selection: list[str],
    mode: str = "delete",
    preview: bool = True,
    authorization_ref: str,
    expected_revision: str | None = None,
    opened_at: str | None = None,
) -> dict[str, Any]:
    """Archive, summarize or delete an exact selection. Preview mutates nothing.

    Projection marks live in the same file as the blocks they cover, so they are
    never removed ahead of their origin: a partial delete leaves the remaining
    marks intact, and a full delete removes them only under the same
    authorization and tombstone that removes the blocks themselves.
    """
    if mode not in ("archive", "summarize", "delete"):
        return {"error": f"unknown purge mode {mode!r}", "code": "TIMELOG_INVALID_MODE"}
    if not authorization_ref:
        return {"error": "purge needs the user's authorization reference",
                "code": "TIMELOG_AUTHORIZATION_REQUIRED"}

    document = timelog_store.load(project_root, session_id, opened_at=opened_at)
    if document is None:
        return {"error": "timelog not found", "code": "TIMELOG_NOT_FOUND"}

    present = [name for name in selection if name in document["blocks"]]
    missing = [name for name in selection if name not in document["blocks"]]
    plan = {
        "mode": mode,
        "selection": present,
        "not_found": missing,
        "auxiliaries": [_auxiliary(session_id)] if mode == "delete" else [],
        "declared_limits": "Git history and unmanaged external copies are out of scope",
    }

    if preview:
        return {"status": "preview", **plan}

    def mutate(doc: dict[str, Any]) -> bool:
        if mode == "delete":
            for name in present:
                doc["blocks"].pop(name, None)
        elif mode == "archive":
            for name in present:
                doc["blocks"][name]["state"] = "archived"
        else:  # summarize
            for name in present:
                block = doc["blocks"][name]
                block["state"] = "suppressed"
                block["note"] = "summarized on user's order"
        return bool(present)

    result = timelog_store.update(
        project_root, session_id, operation_ref=f"purge:{mode}",
        expected_revision=expected_revision, opened_at=opened_at, mutate=mutate,
    )
    if result.get("state") == "uncertain":
        return {"status": "pending", "code": "TIMELOG_WRITE_UNCERTAIN", **plan}

    if mode == "delete" and not result.get("blocks"):
        _apply_tombstone(project_root, session_id, opened_at, authorization_ref)

    return {"status": "applied", "revision": result.get("revision", ""), **plan}


def _auxiliary(session_id: str) -> str:
    return f"{session_id} timelog (canonical file and its locks)"


def _apply_tombstone(project_root: Path | str, session_id: str,
                     opened_at: str | None, authorization_ref: str) -> None:
    """Remove the canonical file and leave a minimal, content-free tombstone.

    The brain keeps only integrity metadata; the deleted content is not stored
    anywhere. A deleted file is never recreated by resume, retry or a pending
    projection.
    """
    with brain_lock(project_root):
        path = timelog_store.canonical_path(project_root, session_id, opened_at or "")
        if not path.exists() and opened_at is None:
            for name in timelog_store.list_timelogs(project_root):
                if name.startswith(f"{session_id}_"):
                    path = timelog_store.timelog_dir(project_root) / name
                    break
        with suppress(OSError):
            path.unlink(missing_ok=True)
        from .core.state._crud import crud_section_id_for_title
        from .state import crud_update

        bp = brain_path(project_root)
        ses_sec = crud_section_id_for_title(bp, "SESSIONS", fallback="$10")
        crud_update(
            bp,
            f"{ses_sec}/SES:{session_id}",
            set_={"suppressed": "true", "timelog": "", "summary": "",
                  "purged_ref": authorization_ref, "purged_at": _now()},
            force=True,
        )


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# --- Session-start timelog hygiene gate (T-017, on-demand, no daemons) -------

#: Defaults for "sin control" classification live in the config schema
#: (timelog.hygiene_stale_hours / hygiene_max_elapsed_hours). Conservative: a
#: block is flagged when it is open/unterminated AND belongs to another
#: session/execution AND shows staleness/anomaly signals. Thresholds are
#: windows, not productive time.


def _block_is_uncontrolled(
    block: dict[str, Any],
    *,
    now: int,
    stale_seconds: int,
    max_elapsed_seconds: int,
) -> tuple[bool, list[str]]:
    """Classify one open/unterminated block as uncontrolled or not.

    Returns (is_uncontrolled, reasons). A closed block is never uncontrolled.
    """
    described = describe_block(block.get("block_id", ""), block)
    state = block.get("state", "open")
    end_raw = block.get("end", "")
    if end_raw:
        return False, []

    reasons: list[str] = []
    flags = set(described.get("flags", []))
    if "unterminated" in flags or state == "unterminated":
        reasons.append("unterminated")
    if "open" in flags or state == "open":
        # "open" is the base state; only becomes uncontrolled with signals below.
        pass

    last_activity = str(block.get("last_activity") or "").strip()
    start_epoch, _ = _parse_epoch(str(block.get("start", "")))
    elapsed = described.get("elapsed_seconds")
    if elapsed is None and start_epoch is not None:
        elapsed = max(0, now - start_epoch)

    if not last_activity:
        reasons.append("last_activity_missing")
    else:
        la_epoch, _ = _parse_epoch(last_activity)
        if la_epoch is None:
            reasons.append("last_activity_unparseable")
        elif now - la_epoch > stale_seconds:
            reasons.append("last_activity_stale")

    if elapsed is not None and elapsed > max_elapsed_seconds:
        reasons.append("elapsed_anomalous")

    # An open block is uncontrolled when it is unterminated OR it shows at least
    # one staleness/anomaly signal. A freshly open block with recent activity is
    # not flagged.
    uncontrolled = "unterminated" in reasons or any(
        r in reasons
        for r in ("last_activity_missing", "last_activity_unparseable",
                  "last_activity_stale", "elapsed_anomalous")
    )
    return uncontrolled, reasons


def hygiene_scan(
    project_root: Path | str,
    *,
    exclude_session_refs: set[str] | None = None,
    stale_hours: int | None = None,
    max_elapsed_hours: int | None = None,
) -> dict[str, Any]:
    """On-demand scan for uncontrolled open/unterminated timelog blocks.

    Read-only. Never writes, never creates. Scans canonical timelog files in the
    project and reports blocks that need remediation before normal session work.

    ``exclude_session_refs`` should contain the session being bound/resumed by
    the current execution so a legitimate current session is not flagged.
    """
    exclude = {str(s).strip() for s in (exclude_session_refs or set()) if str(s).strip()}
    if stale_hours is None:
        stale_hours = int(runtime_config.get("timelog.hygiene_stale_hours", path=project_root))
    if max_elapsed_hours is None:
        max_elapsed_hours = int(
            runtime_config.get("timelog.hygiene_max_elapsed_hours", path=project_root)
        )
    now = _now_epoch()
    stale_seconds = max(0, int(stale_hours)) * 3600
    max_elapsed_seconds = max(0, int(max_elapsed_hours)) * 3600

    findings: list[dict[str, Any]] = []
    scanned_sessions = 0
    for name in timelog_store.list_timelogs(project_root):
        ses = name.split("_", 1)[0]
        if ses in exclude:
            continue
        document = timelog_store.load(
            project_root, ses, opened_at=None,
            path=timelog_store.timelog_dir(project_root) / name,
        )
        if document is None:
            continue
        scanned_sessions += 1
        for block_name, block in sorted((document.get("blocks") or {}).items()):
            candidate = {**block, "block_id": block_name}
            uncontrolled, reasons = _block_is_uncontrolled(
                candidate, now=now,
                stale_seconds=stale_seconds,
                max_elapsed_seconds=max_elapsed_seconds,
            )
            if not uncontrolled:
                continue
            described = describe_block(block_name, candidate)
            findings.append({
                "session_ref": ses,
                "block_id": block_name,
                "state": candidate.get("state", "open"),
                "start": candidate.get("start", ""),
                "end": candidate.get("end", ""),
                "last_activity": candidate.get("last_activity", ""),
                "elapsed_seconds": described.get("elapsed_seconds"),
                "elapsed_is_window": described.get("elapsed_is_window", False),
                "flags": described.get("flags", []),
                "reasons": reasons,
                "revision": str(document.get("revision", "")),
                "file": name,
            })

    return {
        "status": "uncontrolled_blocks" if findings else "clean",
        "scanned_sessions": scanned_sessions,
        "excluded_sessions": sorted(exclude),
        "findings": findings,
        "count": len(findings),
        "thresholds": {
            "stale_hours": stale_hours,
            "max_elapsed_hours": max_elapsed_hours,
        },
        "policy": (
            "Open/unterminated timelog blocks with staleness/anomaly signals must "
            "be remediated before normal session work continues. Remediation is "
            "explicit and audited: timelog.review(block_id, changes, reason, "
            "authorization_ref, expected_revision). No daemons; this check runs "
            "on-demand at session start."
        ),
    }


__all__ = [
    "query", "review", "purge", "describe_block", "union_seconds", "get_session",
    "hygiene_scan",
]
