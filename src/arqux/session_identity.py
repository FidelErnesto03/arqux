"""Real session identity entries in the project brain (CYCLE-14 / BLP-001).

Before this module the ArqUX session was not an object: ``session.close``
minted a PULSE event id (``E-XXXX``) and wrote the ``SES:`` summary as its
payload, so the *only* thing that identified a session was a position in a flat
event list. ``resume``/``status`` took the last entry and ``session.pulse.compact``
pruned everything between the two last session entries.

A session now has an identity of its own: an ``SESxxx`` entry in ``$4 SESSIONS``
of the project brain, carrying its own original UTC start, the execution it
belongs to, and the timelog file name derived from both. The PULSE ``SES:`` line
is retained as a summary payload, but it is no longer the identity.

Guarantees:

* Monotonic ``SESxxx`` allocation under an exclusive file lock — an atomic
  replace is not enough to exclude concurrent updates.
* Idempotent opening: repeating the same binding for the same execution returns
  the same session, with the same id and the same original start.
* Concurrent sessions: several open sessions per project are allowed, one per
  execution/harness (the issue 2026-12-11 model). Re-attaching an open session
  owned by ANOTHER identity requires explicit ``takeover``; same-identity
  (client restart) and same-execution (identity handoff) re-attaches stay
  allowed. Work exclusivity lives at the BLP/task claim level.
* Renaming on resume is impossible by construction: the name is computed once
  from the original start and stored on the entry.
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .brain_paths import (
    TIMELOG_DIR,
    brain_lock,
    brain_lock_path,  # noqa: F401 — re-export for callers
    brain_path,
    ensure_timelog_registered,
    timelog_name,
)
from .concurrency import file_lock, reentrant_file_lock
from .state import crud_add, crud_list, crud_update

if TYPE_CHECKING:  # pragma: no cover — typing only, avoids permissions cycle
    from .permissions import PermissionContext

SESSION_SECTION = "$5"  # legacy position — retained for reference only
SESSION_SIGIL = "SES"
SESSION_ID_RE = re.compile(r"^SES(\d{3,})$")
SESSION_LOCK = ".sessions.lock"
# Brain-wide exclusion. Every read-modify-write of brain.cortex (crud_add /
# crud_update rewrite the whole file) must hold it, or two processes that
# overlap between read and write silently drop the loser's write. The session
# lock only orders *identity allocation*; it does not protect the file.
# Sidecar next to the artifact itself: brain.cortex -> brain.cortex.lock.
# The CRUD read-modify-write takes the same path, so the two exclusions are one.
BRAIN_LOCK_SUFFIX = ".lock"


def lock_path(project_root: Path | str) -> Path:
    """Path of the exclusive lock guarding session identity allocation."""
    return brain_path(project_root).parent / SESSION_LOCK


def now_utc() -> str:
    """Current UTC timestamp in the brain's ISO-8601 ``Z`` form."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def timelog_path(project_root: Path | str, session_id: str, opened_at: str) -> Path:
    """Planned durable location of the session's timelog (BLP-002 creates it)."""
    return brain_path(project_root).parent / TIMELOG_DIR / timelog_name(session_id, opened_at)


def _is_session_id(name: str) -> bool:
    return bool(SESSION_ID_RE.match(name or ""))


def _session_section(path: Path) -> str:
    """Resolve the SESSIONS section by title — GRADIENT-12 canon ``$10``,
    legacy ``$5`` — never positional."""
    from .core.state._crud import crud_section_id_for_title
    return crud_section_id_for_title(path, "SESSIONS", fallback="$10")


def list_sessions(project_root: Path | str) -> list[dict[str, Any]]:
    """All real session entries of the project, oldest id first."""
    path = brain_path(project_root)
    if not path.exists():
        return []
    try:
        result = crud_list(path, sigil=SESSION_SIGIL)
    except Exception:
        return []
    sessions = []
    for entry in result.get("entries", []):
        name = entry.get("name") or ""
        if not _is_session_id(name):
            continue  # legacy agent-binding entries keep their own shape
        value = entry.get("value")
        value = value if isinstance(value, dict) else {}
        sessions.append({"session_id": name, **value})
    sessions.sort(key=lambda s: int(SESSION_ID_RE.match(s["session_id"]).group(1)))
    return sessions


def get_session(project_root: Path | str, session_id: str) -> dict[str, Any] | None:
    """Return one session entry by id, or ``None``."""
    if not _is_session_id(session_id or ""):
        return None
    for session in list_sessions(project_root):
        if session["session_id"] == session_id:
            return session
    return None


def next_session_id(project_root: Path | str) -> str:
    """Allocate the next ``SESxxx`` id. Callers must hold the lock."""
    highest = 0
    for session in list_sessions(project_root):
        highest = max(highest, int(SESSION_ID_RE.match(session["session_id"]).group(1)))
    try:
        from .session_retention import read_high_water

        highest = max(highest, read_high_water(project_root))
    except Exception:
        pass
    return f"SES{highest + 1:03d}"


def find_session_for_execution(
    project_root: Path | str,
    execution: str,
    *,
    state: str | None = "open",
) -> dict[str, Any] | None:
    """The session bound to *execution*, ignoring any global context pointer."""
    if not execution:
        return None
    for session in reversed(list_sessions(project_root)):
        if session.get("execution") != execution:
            continue
        if state is not None and session.get("state") != state:
            continue
        return session
    return None


def open_sessions(project_root: Path | str, execution: str | None = None) -> list[dict[str, Any]]:
    """Open sessions, optionally restricted to one execution."""
    return [
        s
        for s in list_sessions(project_root)
        if s.get("state") == "open" and (execution is None or s.get("execution") == execution)
    ]


class SessionOwnedByOther(Exception):
    """The session is open under another identity — re-attaching needs consent.

    A second agent cannot reattach an open session owned by another identity
    without an explicit takeover (issue 2026-12-11): sessions belong to the
    execution/identity that opened them.
    """

    code = "SESSION_OWNED_BY_OTHER"

    def __init__(self, session: dict[str, Any]) -> None:
        super().__init__(self.code)
        self.session = session


def require_takeover_ctx(ctx: PermissionContext | None) -> None:
    """BLP-020 / R3 — domain half of the takeover gate.

    ``takeover=True`` requires an authenticated governor context: the role is
    decided by ``role_for_identity(ctx.agent_id)`` (the transport identity,
    never the execution context pointer) and the check runs before any session
    state is touched. The handler half (``session.context.set``) additionally
    enforces pointer/handoff coherence.
    """
    from .constants import ROLE_GOVERNOR
    from .permissions import PermissionDenied, role_for_identity

    if ctx is None:
        raise PermissionDenied(
            agent_id="anonymous",
            role="unknown",
            handler="session.takeover",
            reason=(
                "takeover requires an authenticated PermissionContext of "
                "role=governor, but no ctx was supplied; pass the transport "
                "ctx or open your own session with intent='new'"
            ),
        )
    actor = str(ctx.agent_id or "").strip()
    role = role_for_identity(actor)
    if role != ROLE_GOVERNOR:
        raise PermissionDenied(
            agent_id=actor or "anonymous",
            role=str(ctx.role or role or "unknown"),
            handler="session.takeover",
            reason=(
                f"takeover requires role=governor for the authenticated actor; "
                f"actor {actor!r} (role={role or ctx.role or 'unknown'}) cannot "
                "take over a session owned by another identity without "
                "governor/Architect authorization; open your own session with "
                "intent='new' instead"
            ),
        )


def open_session(
    project_root: Path | str,
    *,
    agent: str,
    project: str,
    execution: str,
    scope: str = "",
    blp: str = "",
    intent: str = "new",
    session_ref: str | None = None,
    takeover: bool = False,
    ctx: PermissionContext | None = None,
) -> dict[str, Any]:
    """Create — or recover — the real session for this execution.

    ``intent`` is ``new`` (default) or ``resumed``. ``resumed`` requires an
    unambiguous ``session_ref``; it re-attaches that session without changing
    its id or its original start. When no ``session_ref`` is given, an already
    open session bound to this execution is returned unchanged (AC-01).

    ``takeover=True`` requires an authenticated governor ``ctx``
    (``role_for_identity(ctx.agent_id) == ROLE_GOVERNOR``); it is checked
    before any session state is touched (BLP-020 / R3).
    """
    if takeover:
        require_takeover_ctx(ctx)

    path = brain_path(project_root)

    from .handlers.session_ses import find_unresolved_placeholders

    placeholders = find_unresolved_placeholders({
        "agent": agent,
        "project": project,
        "execution": execution,
        "scope": scope,
        "blp": blp,
    })
    if placeholders:
        raise ValueError("SES_PLACEHOLDER_UNRESOLVED")

    if intent == "resumed":
        if not session_ref:
            raise ValueError("SESSION_SELECTION_REQUIRED")
        # BLP-018: the ownership/state check and the bind/reopen are ONE
        # critical section. Lock order is session (.sessions.lock) -> brain,
        # matching the assignment path of `intent='new'` and close_session.
        # brain_lock is a reentrant_file_lock, so _bind/reopen_session nest
        # under the same brain lock without deadlock.
        with reentrant_file_lock(lock_path(project_root)), brain_lock(project_root):
            existing = get_session(project_root, session_ref)
            if existing is None:
                raise ValueError("SESSION_NOT_FOUND")
            # Concurrent sessions (issue 2026-12-11): multiple open sessions
            # per project are legal, keyed by execution/harness. Re-attaching
            # a session owned by ANOTHER identity needs explicit takeover;
            # same-execution (identity handoff) and same-identity (client
            # restart) re-attaches stay allowed.
            owner = str(existing.get("agent", "") or "")
            same_execution = existing.get("execution") == execution
            if (
                owner and agent and owner.casefold() != agent.casefold()
                and not same_execution and not takeover
            ):
                raise SessionOwnedByOther(existing)
            if existing.get("state") == "open":
                return _bind(project_root, existing, execution=execution,
                             agent=agent, scope=scope, blp=blp)
            # Reopening a closed session owned by another identity/execution
            # needs the same explicit consent as re-attaching an open one.
            return reopen_session(
                project_root,
                session_ref,
                execution=execution,
                agent=agent,
                scope=scope,
                blp=blp,
            )

    with file_lock(lock_path(project_root)), brain_lock(project_root):
        current = find_session_for_execution(project_root, execution)
        if current is not None:
            return current  # idempotent: same id, same original start

        # Concurrent sessions (issue 2026-12-11): several open sessions per
        # project are allowed, one per execution/harness. Exclusivity lives at
        # the BLP/task claim level, not on the session table.
        session_id = next_session_id(project_root)
        opened_at = now_utc()
        value = {
            "date": opened_at,
            "state": "open",
            "agent": agent,
            "project": project,
            "execution": execution,
            "intent": intent,
            "scope": scope,
            "blp": blp,
            "timelog": timelog_name(session_id, opened_at),
            "intervals": f"[{opened_at}/]",
            "closed": "",
            # CODEC SES contract requires input/output/outcome non-empty.
            # An open session honestly reports itself in flight; close()
            # rewrites output/outcome with the real result.
            "input": f"{intent}:{project}/{scope}",
            "output": "in_progress",
            "outcome": "open",
            "summary": "",
            "blps": "",
            "tasks": "",
            "decisions": "",
            "gaps": "",
            "lng_count": "0",
            "event": "",
        }
        ses_sec = _session_section(path)
        crud_add(path, ses_sec, SESSION_SIGIL, session_id, value,
                     create_section=True, section_title="SESSIONS", force=True)

        # Second file: the canonical timelog (BLP-002). Opening is deliberately
        # not atomic across the two files; the phase is recorded so a retry can
        # complete the same session instead of opening a second one.
        timelog = ensure_timelog_registered(
            project_root, {"session_id": session_id, **value},
            operation_ref="session.open",
        )
        value["timelog_state"] = timelog.get("state", "unknown")
        crud_update(path, f"{ses_sec}/{SESSION_SIGIL}:{session_id}",
                    set_={"timelog_state": value["timelog_state"],
                          "timelog": timelog.get("timelog", "")}, force=True)
        # ``timelog`` is the canonical file name (stable, comparable with the
        # field persisted on the entry); the full location is ``timelog_path``.
        return {"session_id": session_id, **value,
                "timelog": timelog.get("timelog", ""),
                "timelog_path": timelog.get("path", ""),
                "timelog_state": timelog.get("state", "unknown")}


def _bind(
    project_root: Path | str,
    session: dict[str, Any],
    *,
    execution: str,
    agent: str,
    scope: str,
    blp: str,
) -> dict[str, Any]:
    """Re-point an existing session at the current execution/agent.

    Re-attaching a session after a client restart necessarily moves its
    execution binding. That move is reported (issue 2026-12-01): the caller must
    know the previous execution stops recording into this session instead of
    discovering it from a missing timelog block later.
    """
    previous_execution = session.get("execution", "")
    previous_agent = str(session.get("agent", "") or "")
    updates = {"execution": execution, "agent": agent}
    if scope:
        updates["scope"] = scope
    if blp:
        updates["blp"] = blp
    with brain_lock(project_root):
        bp = brain_path(project_root)
        crud_update(bp,
                    f"{_session_section(bp)}/{SESSION_SIGIL}:{session['session_id']}",
                    set_=updates, force=True)
    return {
        **session,
        **updates,
        "previous_execution": previous_execution,
        "previous_agent": previous_agent,
        "execution_rebound": bool(previous_execution) and previous_execution != execution,
    }


def _reopen_session_timelog(
    project_root: Path | str,
    session_ref: str,
    *,
    start: str,
    session_date: str,
) -> None:
    """Reopen the session's ACT block so timelog and brain stay coherent.

    BLP-006: reopening a closed session writes brain SES and timelog ACT in the
    same governed transition (lock order brain -> timelog, already held by the
    caller). A legacy/suppressed timelog or a session without a boundary block
    is left untouched; a block that exists closed is reopened preserving every
    previous interval and verified as ``open`` afterwards.
    """
    from . import timelog_store

    document = timelog_store.load(
        project_root, session_ref, opened_at=session_date or None
    )
    if document is None:
        return  # legacy or suppressed timelog: nothing to reopen
    block_name = f"session_{session_ref}"
    if block_name not in (document.get("blocks") or {}):
        return  # no session boundary block recorded yet
    timelog_store.reopen_block(
        project_root, session_ref,
        operation_ref=f"session:{session_ref}",
        start=start,
        opened_at=session_date or None,
    )
    after = timelog_store.load(
        project_root, session_ref, opened_at=session_date or None
    )
    block = ((after or {}).get("blocks") or {}).get(block_name) or {}
    if block.get("state") != "open" or block.get("end"):
        raise timelog_store.TimelogError(
            f"timelog block {block_name} did not reopen for {session_ref}",
            code="TIMELOG_REOPEN_FAILED",
        )


def _restore_session_fields(
    project_root: Path | str,
    session_ref: str,
    previous: dict[str, Any],
) -> None:
    """Rollback the SES entry to its pre-reopen value after a failed reopen."""
    from .core.state._crud import crud_replace_attrs

    previous_value = {
        k: v for k, v in previous.items() if k != "session_id"
    }
    bp = brain_path(project_root)
    crud_replace_attrs(
        bp,
        f"{_session_section(bp)}/{SESSION_SIGIL}:{session_ref}",
        previous_value,
        force=True,
    )


def reopen_session(
    project_root: Path | str,
    session_ref: str,
    *,
    execution: str,
    agent: str,
    scope: str = "",
    blp: str = "",
) -> dict[str, Any]:
    """Reopen a closed session by adding an interval, never changing its identity.

    The original ``date`` and the timelog name are preserved: a resumed session
    keeps the file name it was given at opening (AC-02).

    BLP-006: the timelog's ACT block is reopened in the same governed
    transition and verified ``open``; if it fails, the brain SES write is
    rolled back so both stores stay ``closed``.
    """
    with brain_lock(project_root):
        # Read and write under the same lock: reading first and writing after
        # loses the interval another process appended in between.
        session = get_session(project_root, session_ref)
        if session is None:
            raise ValueError("SESSION_NOT_FOUND")

        opened_at = now_utc()
        previous_execution = session.get("execution", "")
        previous_agent = str(session.get("agent", "") or "")
        intervals = session.get("intervals") or ""
        intervals = (f"{intervals}[{opened_at}/]" if intervals.startswith("[")
                     else f"[{opened_at}/]")
        updates = {"state": "open", "intervals": intervals, "closed": "",
                   "execution": execution, "agent": agent,
                   # Keep the SES entry codec-complete across the reopen:
                   # legacy entries may lack input/output/outcome.
                   "input": session.get("input") or
                            f"{session.get('intent', 'resumed')}:{session.get('project', '')}/{session.get('scope', '')}",
                   "output": "in_progress",
                   "outcome": "open"}
        if scope:
            updates["scope"] = scope
        if blp:
            updates["blp"] = blp
        bp = brain_path(project_root)
        crud_update(
            bp,
            f"{_session_section(bp)}/{SESSION_SIGIL}:{session_ref}",
            set_=updates,
            force=True,
        )
        try:
            _reopen_session_timelog(
                project_root, session_ref,
                start=opened_at, session_date=session.get("date", ""),
            )
        except Exception as exc:
            # R-02: a partial reopen (brain open, timelog still closed) is the
            # divergence this BLP removes. Restore the brain entry and fail.
            _restore_session_fields(project_root, session_ref, session)
            raise ValueError("SESSION_TIMELOG_REOPEN_FAILED") from exc
    return {
        **session,
        **updates,
        "previous_execution": previous_execution,
        "previous_agent": previous_agent,
        "execution_rebound": bool(previous_execution) and previous_execution != execution,
    }


def _close_open_interval(intervals: str, closed_at: str) -> str:
    """Close the trailing open interval, keeping the ``[start/end]`` notation.

    ``[start/]`` -> ``[start/end]`` and ``[a/b][c/]`` -> ``[a/b][c/end]``. The
    open marker is one character, so slicing it off by two used to eat the
    timestamp as well.
    """
    if not intervals.endswith("/]"):
        return intervals
    return f"{intervals[:-2]}/{closed_at}]"


def close_session(
    project_root: Path | str,
    session_ref: str,
    *,
    agent: str,
    summary: str,
    blps: str = "",
    tasks: str = "",
    decisions: str = "",
    gaps: str = "",
    lng_count: int = 0,
    event: str = "",
) -> dict[str, Any]:
    """Close the original session entry and emit its close evidence."""
    # BLP-018: serialize with open_session(resumed) on the same session lock
    # (.sessions.lock -> brain, never the reverse) so a close cannot land
    # between resume's state check and its bind.
    with reentrant_file_lock(lock_path(project_root)), brain_lock(project_root):
        return _close_locked(
            project_root, session_ref, agent=agent, summary=summary, blps=blps,
            tasks=tasks, decisions=decisions, gaps=gaps, lng_count=lng_count,
            event=event,
        )


def _close_locked(
    project_root: Path | str,
    session_ref: str,
    *,
    agent: str,
    summary: str,
    blps: str = "",
    tasks: str = "",
    decisions: str = "",
    gaps: str = "",
    lng_count: int = 0,
    event: str = "",
) -> dict[str, Any]:
    """Close the session. Caller holds the brain lock."""
    session = get_session(project_root, session_ref)
    if session is None:
        raise ValueError("SESSION_NOT_FOUND")

    closed_at = now_utc()
    intervals = _close_open_interval(session.get("intervals") or "", closed_at)

    updates = {
        "state": "closed",
        "closed": closed_at,
        "intervals": intervals,
        "summary": summary,
        # CODEC SES contract: output/outcome carry the episode result.
        # Also repairs legacy entries that predate the fields.
        "input": session.get("input") or
                 f"{session.get('intent', 'new')}:{session.get('project', '')}/{session.get('scope', '')}",
        "output": summary or "session closed without summary",
        "outcome": "closed",
        "blps": blps,
        "tasks": tasks,
        "decisions": decisions,
        "gaps": gaps,
        "lng_count": str(lng_count),
    }
    if event:
        updates["event"] = event
    bp = brain_path(project_root)
    crud_update(
        bp,
        f"{_session_section(bp)}/{SESSION_SIGIL}:{session_ref}",
        set_=updates,
        force=True,
    )
    return {**session, **updates}


def current_session_ref(project_root: Path | str, execution: str | None) -> str:
    """Session id bound to *execution*, or ``""`` when there is none.

    Used by evidence writers to label new pulses with their session
    membership. Returns an empty string rather than guessing: an unlabelled
    pulse is never attributed later.
    """
    if not execution:
        return ""
    session = find_session_for_execution(project_root, execution, state=None)
    return session["session_id"] if session else ""
