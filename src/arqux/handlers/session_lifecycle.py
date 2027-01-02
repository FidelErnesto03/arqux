"""Session lifecycle: close, resume, status and the pulse wrappers.

Every handler here picks the session the same way: an explicit ``session_ref``,
then the session bound to this execution, then an explicit error. The newest
session of a project is never adopted implicitly, and a mutation never borrows
another execution's session (issue 2026-11-18) — an execution that never bound
a session can still leave its summary behind as ``session_orphan`` evidence.

``close`` is also the natural boundary of the session's native timelog block, so
it captures the closing event while the session is still open and surfaces a
silent skip instead of degrading quietly.
"""

from __future__ import annotations

from contextlib import suppress
from pathlib import Path
from typing import Any

from ..cortex_out import CortexOUT
from ..execution import authoritative_execution_key
from ..permissions import PermissionContext
from ..pulse import read_pulse_from_brain, record_pulse
from ..session_identity import close_session, get_session, list_sessions
from ..state import find_project_root, find_project_root_with_source
from .session_context import (
    _authoritative_execution,
    _hygiene_exclusions,
    timelog_hygiene_gate,
)
from .session_facade import facade_attr
from .session_ses import _build_ses, _parse_csv, _parse_ses, find_unresolved_placeholders


def close(
    summary: str,
    blps: str | None = None,
    tasks: str | None = None,
    decisions: str | None = None,
    gaps: str | None = None,
    session_ref: str | None = None,
    orphan: bool = False,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Close the session and write its portable summary to brain PULSE.

    The session that gets closed is the one this execution is bound to (or the
    explicit ``session_ref``); the global pointer and the newest event of the
    project are never used to pick someone else's session.

    ``orphan=True`` covers the unbound-execution case (issue
    2026-11-18-session-context-set-resuelven-el-proyecto-equivocado): when
    this execution never bound a session, the summary is recorded as a
    ``session_orphan`` PULSE event instead of being rejected — the work is
    real and deserves a trace even without a session to close. External
    evidence belongs in *summary* (e.g. NEX request_ids).

    Args:
        summary: Short human-readable summary of what was accomplished.
        blps: Comma-separated list of active blueprint IDs (e.g. "BLP-006,BLP-007").
        tasks: Comma-separated list of pending task IDs (e.g. "T-002,T-003").
        decisions: Comma-separated list of key decisions made.
        gaps: Comma-separated list of detected gaps or pending items.
        session_ref: Explicit ``SESxxx`` to close. Defaults to this execution's.
        orphan: Record the summary as evidence without closing a session
            (requires SESSION_BINDING_REQUIRED, i.e. no session bound).
        path: Path to project root. Defaults to cwd.
    """
    root = find_project_root(start=path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    agent = (ctx or PermissionContext.from_env()).effective_agent
    execution = _authoritative_execution(ctx)

    blps_list = _parse_csv(blps)
    tasks_list = _parse_csv(tasks)
    decisions_list = _parse_csv(decisions)
    gaps_list = _parse_csv(gaps)

    placeholders = find_unresolved_placeholders({
        "summary": summary,
        "blps": blps,
        "tasks": tasks,
        "decisions": decisions,
        "gaps": gaps,
    })
    if placeholders:
        field, token = placeholders[0]
        return CortexOUT.error(
            f"session.close rejected: field {field} contains unresolved placeholder "
            f"{token}; use a concrete value or escape literal angle brackets as &lt;...&gt;.",
            code="SES_PLACEHOLDER_UNRESOLVED",
        )

    ses_payload = _build_ses(
        summary=summary,
        blps=blps_list,
        tasks=tasks_list,
        decisions=decisions_list,
        gaps=gaps_list,
        agent=agent,
    )

    if len(ses_payload) > 2048:
        return CortexOUT.error(
            f"SES exceeds 2KB ({len(ses_payload)} bytes). Prioritize critical info.",
            code="SES_TOO_LARGE",
        )

    session, error = _read_session(root, session_ref, execution, for_mutation=True)
    if error:
        # Orphan close: the execution never bound a session but the work is
        # real — record the summary as a session_orphan PULSE event so it is
        # not lost (issue 2026-11-18). Only for SESSION_BINDING_REQUIRED —
        # an explicit but missing session_ref keeps its hard error.
        if orphan and error.get("code") == "SESSION_BINDING_REQUIRED":
            event_id = record_pulse(
                root,
                task_id="-",
                kind="session_orphan",
                agent=agent,
                payload=f"[session.close orphan] {ses_payload}",
            )
            return CortexOUT.work(
                f"session.close ok orphan (no bound session — summary recorded "
                f"as {event_id})",
                orphan=True,
                event_id=event_id,
                agent=agent,
            )
        return CortexOUT.error(error["message"], code=error["code"],
                               **{k: v for k, v in error.items() if k not in ("code", "message")})

    ses_ref = session["session_id"] if session else ""
    event_id = record_pulse(
        root,
        task_id="-",
        kind="session",
        agent=agent,
        payload=ses_payload,
        ses_ref=ses_ref or None,
    )

    # CYCLE-14 / BLP-003: the close is a natural boundary of the session block.
    # It must be captured while the session is still OPEN — after close_session
    # the recorder refuses to touch a closed session (and the block would be
    # left open).
    from ..timelog_capture import observe, pending_warning

    lifecycle = observe(root, ctx, event="close",
                        operation_ref=f"session:{ses_ref or 'legacy'}",
                        activity="session", session_ref=ses_ref or None)

    # Gate: a silent lifecycle skip means the session's work was never
    # registered in the native timelog. Surface it loudly — in the result
    # and in the audit trail — instead of degrading quietly.
    warnings: list[str] = []
    if lifecycle.get("status") == "skipped":
        reason = lifecycle.get("reason", "")
        warnings.append(
            "TIMELOG_UNBOUND: session.close wrote no native timelog block "
            f"({reason}). This session's work is NOT registered — bind a "
            "session via session.context_set(project, scope) or session.open "
            "before closing."
        )
        with suppress(Exception):
            record_pulse(
                root,
                task_id="-",
                kind="timelog_unbound",
                agent=agent,
                payload=f"[timelog] close without bound session: {reason}",
                ses_ref=ses_ref or None,
            )
    elif lifecycle.get("status") == "pending":
        # BLP-006: a pending close must never fail open. Surface it explicitly;
        # vault evaluates session_end fail-closed from the brain SES state.
        reason = lifecycle.get("reason", "")
        warning = pending_warning(lifecycle, action="session.close") or (
            f"TIMELOG_PENDING: session.close timelog annotation is pending "
            f"({reason}). The session boundary is enforced fail-closed from the "
            "brain SES state: any until=session_end grant is treated as expired."
        )
        warnings.append(warning)

    if session is not None:
        close_session(
            root,
            ses_ref,
            agent=agent,
            summary=summary,
            blps=",".join(blps_list),
            tasks=",".join(tasks_list),
            decisions=",".join(decisions_list),
            gaps=",".join(gaps_list),
            lng_count=len(blps_list) + len(tasks_list) + len(decisions_list) + len(gaps_list),
            event=event_id,
        )

    # CYCLE-12 / BLP-027: closing used to compact this session's pulse trail
    # into a single LNG census, erasing the per-turn record (SES015,
    # 2026-10-28: five checkpoints became "checkpoint:5"). Consolidating
    # evidence is the Architect's decision, so the close only reports what it
    # leaves behind; session.pulse.compact stays as the explicit operation.
    pulse_events = 0
    if ses_ref:
        with suppress(Exception):
            from ..pulse import read_pulse_from_brain

            pulse_events = sum(
                1 for e in read_pulse_from_brain(root, ses_ref=ses_ref, limit=10_000)
                if e.get("id") != event_id
            )

    fields: dict[str, Any] = {
        "event_id": event_id,
        "session_ref": ses_ref,
        "agent": agent,
        "size_bytes": len(ses_payload),
        "summary": summary,
        "pulse_events": pulse_events,
        "lifecycle": lifecycle,
        "warnings": warnings,
    }
    if pulse_events:
        fields["hint"] = (
            f"{pulse_events} pulse event(s) from this session are left "
            f"uncompacted; consolidate them with "
            f"session.pulse.compact(session_id='{event_id}', ses_ref='{ses_ref}') "
            "if you want the census instead of the trail"
        )
    fields["reflection_hint"]="If this changed your judgment, compare experience and expectation via identity.get(view=reflection). Skip routine closures."
    return CortexOUT.work("session.close ok", **fields)


def pulse_compact(
    session_id: str,
    *,
    ses_ref: str | None = None,
    dry_run: bool = False,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Compact pulse entries for a session. BLP-013 handler.

    With ``ses_ref`` the selection is by membership, never by position.
    """
    from ..pulse import compact_session_pulse
    root = find_project_root(start=path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")
    agent = (ctx or PermissionContext.from_env()).effective_agent
    result = compact_session_pulse(root, session_id=session_id, agent_id=agent,
                                   dry_run=dry_run, ses_ref=ses_ref)
    if result.get("error"):
        return CortexOUT.error(result["error"], code="COMPACT_ERROR")
    # BLP-017 added ``warning`` to the positional (deprecated) selection when
    # ses_ref is absent; BLP-020 / R4 relays it additively — no other field
    # changes and nothing is added when the warning is absent.
    warning = result.get("warning")
    extra = {"warning": warning} if warning else {}
    if result.get("skip"):
        return CortexOUT.work(f"pulse.compact skip {result.get('reason','')}", entry_count=result.get("entry_count", 0), dry_run=dry_run, **extra)
    if result.get("dry_run"):
        return CortexOUT.work("pulse.compact dry_run ok", entry_count=result.get("entry_count", 0), entries_to_prune=result.get("entries_to_prune", []), dry_run=True, **extra)
    return CortexOUT.work("pulse.compact ok", pruned=result.get("pruned", 0), entry_count=result.get("entry_count", 0), lng_name=result.get("lng_name", ""), meta_event=result.get("meta_event", ""), dry_run=False, **extra)


def pulse_gc(
    *,
    dry_run: bool = False,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Explicit sweep of legacy brain-PULSE entries (compatibility path).

    Canonical pulse events live in the session timelog ``$5 EVENTS`` and are
    append-only — this handler only ever touches residual AUD entries still
    held in a legacy brain PULSE section, pruning those outside the window
    (rank > PULSE_KEEP_COUNT or age > PULSE_KEEP_DAYS) into the rolling
    ``LNG:pulse_sweep`` archive. The write path never sweeps.
    """
    from ..pulse import sweep_pulse_window
    root = find_project_root(start=path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")
    result = sweep_pulse_window(root, dry_run=dry_run)
    if result.get("error"):
        return CortexOUT.error(result["error"], code="SWEEP_ERROR")
    if result.get("dry_run"):
        return CortexOUT.work(
            "session.pulse.gc dry_run ok",
            aud_total=result.get("aud_total", 0),
            would_prune=result.get("would_prune", 0),
            keep_count=result.get("keep_count", 0),
            keep_days=result.get("keep_days", 0),
            dry_run=True,
        )
    if result.get("skip"):
        return CortexOUT.work(
            f"session.pulse.gc skip {result.get('reason', '')}",
            aud_total=result.get("aud_total", 0),
            dry_run=False,
        )
    return CortexOUT.work(
        "session.pulse.gc ok",
        pruned=result.get("pruned", 0),
        aud_total_before=result.get("aud_total_before", 0),
        batch=result.get("batch", ""),
        total_pruned=result.get("total_pruned", 0),
        dry_run=False,
    )


def checkpoint_context(
    content: str = "",
    *,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Session-level wrapper for cortex.checkpoint."""
    from ..handlers.cortex.checkpoint import checkpoint_handler
    return checkpoint_handler(content=content, path=path, ctx=ctx)


def compact_context(
    content: str = "",
    *,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Serialize current state and return WRK:full."""
    root = find_project_root(start=path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")
    brain_path = root / "brain.cortex"
    if not brain_path.exists():
        return CortexOUT.error("brain.cortex not found", code="NOT_FOUND")
    return CortexOUT.work("cortex.compact ok", wrk_full=content[:200])


def _read_session(
    root: Path,
    session_ref: str | None,
    execution: str | None,
    *,
    for_mutation: bool = False,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Select the session a call must act on. Never mutates.

    Resolution order:

    1. an explicit ``session_ref`` (a real ``SESxxx`` entry);
    2. the session bound to this execution;
    3. ``None`` — the brain has no real session identity at all, so the legacy
       PULSE ``SES:`` payload selection applies unchanged.

    A read may fall back to the project's only real session and says so in
    ``selected_by``. A mutation may not adopt another execution's session: with
    concurrent open sessions that is how one execution ends up closing another
    one's work.
    """
    from ..session_identity import find_session_for_execution

    if session_ref:
        session = get_session(root, session_ref)
        if session is None:
            return None, {"code": "SESSION_NOT_FOUND",
                          "message": f"session {session_ref!r} not found in this project",
                          "missing_step": "session_ref",
                          "next_command": "session.status(session_ref='SESNNN')",
                          "manual_ref": "handler.how_to(topic='sesion')"}
        return session, None

    if execution:
        session = find_session_for_execution(root, execution, state=None)
        if session is not None:
            return session, None

    # ``list_sessions`` is read back from the public facade so a patch applied
    # to ``arqux.handlers.session.list_sessions`` reaches this call site.
    sessions = facade_attr("list_sessions", list_sessions)(root)
    if not sessions:
        return None, None

    if not for_mutation and len(sessions) == 1:
        return sessions[0], None

    code = "SESSION_BINDING_REQUIRED" if for_mutation else "SESSION_AMBIGUOUS"
    message = (
        "this execution has no session of its own in this project — a mutation "
        "never adopts another execution's session; pass session_ref explicitly"
        if for_mutation else
        "several sessions exist in this project and none is bound to this "
        "execution — pass session_ref explicitly; the latest session is "
        "never selected implicitly"
    )
    return None, {
        "code": code,
        "message": message,
        "alternatives": _alternatives(sessions),
        "missing_step": "session_ref",
        "next_command": "session.status(session_ref='SESNNN')",
        "manual_ref": "handler.how_to(topic='sesion')",
    }


def _alternatives(sessions: list[dict[str, Any]]) -> list[str]:
    return [
        f'{s["session_id"]} ({s.get("state", "?")}, {s.get("agent", "?")}, '
        f'opened {s.get("date", "?")})'
        for s in sessions[-10:]
    ]


def _open_session_rows(root: Path) -> list[dict[str, str]]:
    """All open sessions of the project (concurrent sessions, issue 2026-12-11)."""
    try:
        sessions = facade_attr("list_sessions", list_sessions)(root)
    except Exception:  # noqa: BLE001 — status stays useful without the listing
        return []
    return [
        {
            "session_ref": s["session_id"],
            "agent": s.get("agent", ""),
            "execution": s.get("execution", ""),
            "scope": s.get("scope", ""),
            "opened_at": s.get("date", ""),
        }
        for s in sessions
        if s.get("state") == "open"
    ]


def _selected_by(session_ref: str | None, execution: str | None,
                 session: dict[str, Any]) -> str:
    """How the session was picked — never silently implied."""
    if session_ref:
        return "explicit"
    if execution and session.get("execution") == execution:
        return "execution"
    return "single_session_project"


def resume(
    session_ref: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Read the session identified by ``session_ref`` (or this execution's) and
    return its context. Read-only: never writes and never reopens."""
    root = find_project_root(start=path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    if session_ref:
        from ..session_retention import get_archived_session

        archived = get_archived_session(root, session_ref)
        if archived:
            return CortexOUT.error(
                f"session {session_ref!r} is archived; resume is not available",
                code="SESSION_ARCHIVED",
                session_ref=session_ref,
                archived=True,
                archive_file=archived.get("archive_file"),
            )

    execution = (ctx.execution_key if ctx else None) or authoritative_execution_key()

    # T-017: session-start timelog hygiene gate (event-driven, no daemons).
    # BLP-007: resolve the execution first so this execution's own sessions and
    # the explicit target session never self-block; foreign stale blocks still do.
    hygiene_blocked = timelog_hygiene_gate(
        root,
        exclude_session_refs=_hygiene_exclusions(root, execution, session_ref),
    )
    if hygiene_blocked is not None:
        return hygiene_blocked

    session, error = _read_session(root, session_ref, execution)
    if error:
        return CortexOUT.error(error["message"], code=error["code"],
                               **{k: v for k, v in error.items() if k not in ("code", "message")})

    # Never adopt the identity of a historical session being inspected.
    from .identity.behavior import owner, summary
    from .identity.get import get_handler
    active = owner(root,ctx or PermissionContext.from_env())
    guidance = {}
    if session is not None and str(session.get("agent","")).casefold()==active:
        identity=get_handler(agent_id=active,path=str(root),ctx=ctx)
        guidance=summary(identity.fields.get("content",""),limit=3,situation=str(session.get("summary","")),path=str(root))
    if session is not None:
        return CortexOUT.work(
            "session.resume ok",
            **guidance,
            selected_by=_selected_by(session_ref, execution, session),
            session_ref=session["session_id"],
            state=session.get("state", ""),
            opened_at=session.get("date", ""),
            closed_at=session.get("closed", ""),
            timelog=session.get("timelog", ""),
            agent=session.get("agent", ""),
            project=session.get("project", ""),
            scope=session.get("scope", ""),
            blp=session.get("blp", ""),
            execution=session.get("execution", ""),
            summary=session.get("summary", ""),
            blps=_parse_csv(session.get("blps", "")),
            tasks=_parse_csv(session.get("tasks", "")),
            decisions=_parse_csv(session.get("decisions", "")),
            gaps=_parse_csv(session.get("gaps", "")),
            lng_count=int(session.get("lng_count", "0") or 0),
            source="session_identity",
        )

    events = read_pulse_from_brain(root, limit=10_000)
    ses_entries = [e for e in events if e.get("kind") == "session"]

    if not ses_entries:
        return CortexOUT.error("no previous session found", code="NOT_FOUND")

    last_ses = ses_entries[-1]
    payload = last_ses.get("payload", "")

    parsed = _parse_ses(payload)

    return CortexOUT.work(
        "session.resume ok",
        event_id=last_ses.get("id", "?"),
        ts=last_ses.get("ts", ""),
        agent=last_ses.get("agent", ""),
        summary=parsed.get("summary", ""),
        blps=parsed.get("blps", []),
        tasks=parsed.get("tasks", []),
        decisions=parsed.get("decisions", []),
        gaps=parsed.get("gaps", []),
        lng_count=parsed.get("lng_count", 0),
        source="pulse_legacy",
    )


def status(
    session_ref: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Read session metadata without restoring full context. Read-only."""
    root, resolution = find_project_root_with_source(start=path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    if session_ref:
        from ..session_retention import get_archived_session

        archived = get_archived_session(root, session_ref)
        if archived:
            return CortexOUT.work(
                "session.status ok",
                project_resolution=resolution,
                warnings=[],
                archived=True,
                archive_file=archived.get("archive_file"),
                session_ref=session_ref,
                state=archived.get("state", ""),
                opened_at=archived.get("date", ""),
                closed_at=archived.get("closed", ""),
                timelog=archived.get("timelog", ""),
                agent=archived.get("agent", ""),
                project=archived.get("project", ""),
                scope=archived.get("scope", ""),
                summary=archived.get("summary", ""),
                source="session_archive",
            )

    # Issue 2026-11-18 (session resuelta contra el proyecto equivocado): a
    # project resolved through the SHARED workspace pointer may belong to a
    # different execution entirely — surface it instead of answering as if
    # the binding were certain.
    shared_pointer_warning = (
        "project resolved from the shared workspace pointer (WRK:last_touch), "
        "not from this execution — the answer may describe another execution's "
        "project; bind your own via session.context_set(project, scope)"
    )

    execution = (ctx.execution_key if ctx else None) or authoritative_execution_key()
    session, error = _read_session(root, session_ref, execution)
    if error:
        return CortexOUT.error(error["message"], code=error["code"],
                               project_resolution=resolution,
                               **{k: v for k, v in error.items() if k not in ("code", "message")})

    if session is not None:
        return CortexOUT.work(
            "session.status ok",
            project_resolution=resolution,
            warnings=[shared_pointer_warning] if resolution == "shared_pointer" else [],
            open_sessions=_open_session_rows(root),
            selected_by=_selected_by(session_ref, execution, session),
            session_ref=session["session_id"],
            state=session.get("state", ""),
            opened_at=session.get("date", ""),
            closed_at=session.get("closed", ""),
            timelog=session.get("timelog", ""),
            agent=session.get("agent", ""),
            project=session.get("project", ""),
            scope=session.get("scope", ""),
            execution=session.get("execution", ""),
            summary=session.get("summary", ""),
            blp_count=len(_parse_csv(session.get("blps", ""))),
            task_count=len(_parse_csv(session.get("tasks", ""))),
            decision_count=len(_parse_csv(session.get("decisions", ""))),
            gap_count=len(_parse_csv(session.get("gaps", ""))),
            lng_count=int(session.get("lng_count", "0") or 0),
            source="session_identity",
        )

    events = read_pulse_from_brain(root, limit=10_000)
    ses_entries = [e for e in events if e.get("kind") == "session"]

    if not ses_entries:
        return CortexOUT.error("no previous session found", code="NOT_FOUND")

    last_ses = ses_entries[-1]
    payload = last_ses.get("payload", "")
    parsed = _parse_ses(payload)

    return CortexOUT.work(
        "session.status ok",
        project_resolution=resolution,
        warnings=[shared_pointer_warning] if resolution == "shared_pointer" else [],
        open_sessions=_open_session_rows(root),
        event_id=last_ses.get("id", "?"),
        ts=last_ses.get("ts", ""),
        agent=last_ses.get("agent", ""),
        summary=parsed.get("summary", ""),
        blp_count=len(parsed.get("blps", [])),
        task_count=len(parsed.get("tasks", [])),
        decision_count=len(parsed.get("decisions", [])),
        gap_count=len(parsed.get("gaps", [])),
        lng_count=parsed.get("lng_count", 0),
        source="pulse_legacy",
    )
