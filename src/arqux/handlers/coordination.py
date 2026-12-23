"""Shared-session participant and formal assignment handlers (BLP-017)."""

from __future__ import annotations

import calendar
import time
from pathlib import Path
from typing import Any

from .. import coordination_store
from ..coordination_adapter import list_adapters as list_adapters_impl
from ..cortex_out import CortexOUT
from ..permissions import PermissionContext
from ..pulse import record_pulse
from ..session_identity import get_session
from ..session_shared import (
    MAX_ACTIVE_PARTICIPANTS,
    PARTICIPANT_ROLES,
    active_count,
    agent_exists,
    can_manage_participants,
    ctx_for,
    derive_roles,
    find_participant,
    is_active_participant,
    parse_participants,
    participant_status,
    serialize_participants,
    session_kind,
    timelog_reference,
    update_session_fields,
)
from ..state import find_project_root


def _root(path: str | None) -> Path | None:
    return find_project_root(start=path)


def _error(code: str, message: str, **extra: Any) -> CortexOUT:
    return CortexOUT.error(message, code=code, **extra)


def _session_ok(root: Path, session_ref: str) -> tuple[dict[str, Any] | None, CortexOUT | None]:
    session = get_session(root, session_ref)
    if session is None:
        return None, _error("SESSION_NOT_FOUND", f"session {session_ref!r} not found")
    return session, None


def _evidence(root: Path, session_ref: str, actor: str, payload: str, kind: str = "assignment") -> str:
    try:
        return record_pulse(
            root, task_id="-", kind=kind, agent=actor,
            payload=payload, ses_ref=session_ref or None,
        )
    except Exception:
        return ""


def _now_ts() -> float:
    return time.time()


def _iso_from_ts(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def _parse_ts(value: str) -> float:
    try:
        return float(calendar.timegm(time.strptime(str(value), "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return 0.0


def _is_gov(ctx: PermissionContext) -> bool:
    return ctx.role == "governor"


def _is_owner(ctx: PermissionContext, run: dict[str, Any]) -> bool:
    return str(ctx.agent_id or "").casefold() == str(run.get("identity_id") or "").casefold()


def _lease_expired(run: dict[str, Any], now_ts: float | None = None) -> bool:
    if run.get("status") != "active":
        return False
    until = _parse_ts(run.get("lease_until") or "")
    if not until:
        return True
    return (now_ts if now_ts is not None else _now_ts()) > until


def _run_view(run: dict[str, Any]) -> dict[str, Any]:
    view = dict(run)
    expired = _lease_expired(run)
    view["lease_expired"] = expired
    view["effective_status"] = "stale" if expired else run.get("status", "")
    return view


def _run_ok(root: Path, run_ref: str) -> tuple[dict[str, Any] | None, CortexOUT | None]:
    run = coordination_store.get_run(root, run_ref)
    if run is None:
        return None, _error("RUN_NOT_FOUND", f"run {run_ref!r} not found")
    return run, None


def _other_run_conflict(root: Path, run: dict[str, Any]) -> dict[str, Any] | None:
    identity = str(run.get("identity_id") or "").casefold()
    session = str(run.get("session_id") or "")
    room = str(run.get("room_id") or "")
    for other in coordination_store.list_runs(root):
        if other.get("run_id") == run.get("run_id"):
            continue
        if str(other.get("identity_id") or "").casefold() != identity:
            continue
        if str(other.get("session_id") or "") != session:
            continue
        if str(other.get("room_id") or "") != room:
            continue
        if other.get("status") in ("active", "paused"):
            return other
    return None


def _assignment_guard(root: Path, run: dict[str, Any]) -> dict[str, Any] | None:
    aid = str(run.get("assignment_id") or "")
    if not aid:
        return None
    item = coordination_store.get_assignment(root, aid)
    if item is None:
        return None
    identity = str(run.get("identity_id") or "").casefold()
    owner = str(item.get("owner_agent") or "").casefold()
    status = item.get("status")
    if item.get("owner_run") == run.get("run_id") and status == "active":
        return item
    if owner == identity and status in ("requested", "open", "active", "blocked"):
        return item
    return None


def _blocked_message(item: dict[str, Any]) -> str:
    return (
        f"RUN_HAS_ACTIVE_ASSIGNMENT: {item.get('assignment_id')} status={item.get('status')}; "
        "complete, cancel or transfer the assignment before closing/releasing the RUN"
    )


def _bump(item: dict[str, Any], now: str) -> None:
    item["updated_at"] = now
    item["revision"] = int(item.get("revision") or 1) + 1


def _auth(ctx: PermissionContext, allowed: bool) -> CortexOUT | None:
    if ctx.role == "auditor" and not allowed:
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    if not allowed:
        return _error("NOT_AUTHORIZED", "actor is not authorized for this operation")
    return None


def _now() -> str:
    return coordination_store._now()


def session_participant_add(
    session_ref: str,
    agent: str,
    role: str = "member",
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    err = _auth(ctx, can_manage_participants(ctx))
    if err:
        return err
    if role not in PARTICIPANT_ROLES:
        return _error("INVALID_ROLE", f"role must be one of {list(PARTICIPANT_ROLES)}")
    if not agent_exists(root, agent):
        return _error("IDENTITY_NOT_FOUND", f"identity {agent!r} not found")
    session, err_out = _session_ok(root, session_ref)
    if err_out:
        return err_out
    participants = parse_participants(session)
    existing = find_participant(participants, agent)
    now = _now()
    if existing is not None:
        if existing.get("status") == "active":
            existing["role"] = role
            existing["left_at"] = ""
        else:
            existing["status"] = "active"
            existing["role"] = role
            existing["left_at"] = ""
            existing["joined_at"] = existing.get("joined_at") or now
    else:
        if active_count(participants) >= MAX_ACTIVE_PARTICIPANTS:
            return _error("SESSION_PARTICIPANT_LIMIT", f"active participant limit is {MAX_ACTIVE_PARTICIPANTS}")
        participants.append({
            "agent": agent, "role": role, "status": "active",
            "joined_at": now, "left_at": "", "context_ref": "",
        })
    changes = {
        "kind": "shared",
        "participants": serialize_participants(participants),
        "roles": derive_roles(participants),
    }
    try:
        updated = update_session_fields(root, session_ref, changes)
    except ValueError as exc:
        return _error(str(exc), str(exc))
    event_id = _evidence(root, session_ref, ctx.agent_id, f"participant.add {agent} role={role}")
    return CortexOUT.work(
        "session.participant.add ok", session_ref=session_ref, agent=agent, role=role,
        kind=session_kind(updated), participants=parse_participants(updated),
        active_count=active_count(parse_participants(updated)), event_id=event_id,
    )


def session_participant_remove(
    session_ref: str,
    agent: str,
    reason: str = "",
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    err = _auth(ctx, can_manage_participants(ctx))
    if err:
        return err
    session, err_out = _session_ok(root, session_ref)
    if err_out:
        return err_out
    participants = parse_participants(session)
    target = find_participant(participants, agent)
    if target is None:
        return _error("PARTICIPANT_NOT_FOUND", f"participant {agent!r} not found")
    if target.get("status") == "left":
        return CortexOUT.work("session.participant.remove ok", session_ref=session_ref, agent=agent, participants=participants, already_left=True)
    # A non-terminal assignment keeps its owner in the session.
    for item in coordination_store.list_assignments(root):
        if item.get("session_id") != session_ref:
            continue
        if str(item.get("owner_agent") or "").casefold() == agent.casefold() and item.get("status") in ("requested", "open", "blocked"):
            return _error("PARTICIPANT_BUSY", f"{agent!r} owns non-terminal assignment {item.get('assignment_id')}")
    if target.get("role") == "orchestrator":
        active_orch = [p for p in participants if p.get("status") == "active" and p.get("role") == "orchestrator" and str(p.get("agent")).casefold() != agent.casefold()]
        if not active_orch:
            return _error("SESSION_ORCHESTRATOR_REQUIRED", "cannot remove the last active orchestrator")
    target["status"] = "left"
    target["left_at"] = _now()
    changes = {
        "kind": "shared",
        "participants": serialize_participants(participants),
        "roles": derive_roles(participants),
    }
    try:
        updated = update_session_fields(root, session_ref, changes)
    except ValueError as exc:
        return _error(str(exc), str(exc))
    event_id = _evidence(root, session_ref, ctx.agent_id, f"participant.remove {agent} reason={reason or '-'}")
    return CortexOUT.work(
        "session.participant.remove ok", session_ref=session_ref, agent=agent,
        kind=session_kind(updated), participants=parse_participants(updated),
        active_count=active_count(parse_participants(updated)), event_id=event_id,
    )


def session_participant_list(
    session_ref: str,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    session, err_out = _session_ok(root, session_ref)
    if err_out:
        return err_out
    if ctx.role not in ("governor", "auditor") and not is_active_participant(session, ctx.agent_id):
        return _error("NOT_AUTHORIZED", "only session members, governor or auditor may list participants")
    participants = parse_participants(session)
    tl_name, tl_err = timelog_reference(session)
    if tl_err:
        return _error(tl_err, "session timelog reference is missing or invalid")
    return CortexOUT.work(
        "session.participant.list ok", session_ref=session_ref, kind=session_kind(session),
        participants=participants, roles=derive_roles(participants),
        active_count=active_count(participants), timelog_ref=tl_name,
        timelog_ref_valid=True,
    )


def _assignment_ok(root: Path, ref: str) -> tuple[dict[str, Any] | None, CortexOUT | None]:
    item = coordination_store.get_assignment(root, ref)
    if item is None:
        return None, _error("ASSIGNMENT_NOT_FOUND", f"assignment {ref!r} not found")
    return item, None


def _can_read(session: dict[str, Any], ctx: PermissionContext) -> bool:
    return ctx.role in ("governor", "auditor") or is_active_participant(session, ctx.agent_id)


def assignment_create(
    session_ref: str,
    title: str,
    objective: str,
    owner_agent: str,
    scope: str = "",
    work_kind: str = "mutate",
    operation_ref: str = "",
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    if not title.strip() or not objective.strip():
        return _error("INVALID_ARGS", "title and objective are required")
    if work_kind not in ("read", "mutate"):
        return _error("INVALID_ARGS", "work_kind must be read or mutate")
    session, err_out = _session_ok(root, session_ref)
    if err_out:
        return err_out
    if session_kind(session) != "shared":
        return _error("SESSION_NOT_SHARED", "assignments require a shared session")
    if not (_is_gov(ctx) or is_active_participant(session, ctx.agent_id)):
        return _error("NOT_AUTHORIZED", "requester must be a governor or active participant")
    if not agent_exists(root, owner_agent) or not is_active_participant(session, owner_agent):
        return _error("PARTICIPANT_NOT_FOUND", "owner_agent must be an active participant identity")
    item, applied = coordination_store.create_assignment(
        root, session_id=session_ref, title=title.strip(), objective=objective.strip(),
        scope=scope.strip(), owner_agent=owner_agent, requested_by=ctx.agent_id,
        work_kind=work_kind, operation_ref=operation_ref,
    )
    event_id = _evidence(root, session_ref, ctx.agent_id, f"assignment.create {item['assignment_id']} owner={owner_agent} kind={work_kind} applied={applied}") if applied else ""
    return CortexOUT.work(
        "assignment.create ok", assignment=item, assignment_id=item["assignment_id"],
        applied=applied, event_id=event_id,
    )


def assignment_read(assignment_ref: str, path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    item, err_out = _assignment_ok(root, assignment_ref)
    if err_out:
        return err_out
    session = get_session(root, item["session_id"])
    if session is None:
        return _error("SESSION_NOT_FOUND", "assignment session not found")
    if not _can_read(session, ctx):
        return _error("NOT_AUTHORIZED", "not allowed to read assignment")
    return CortexOUT.work("assignment.read ok", assignment=item)


def assignment_list(
    session_ref: str | None = None,
    status: str | None = None,
    owner_agent: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if session_ref:
        session = get_session(root, session_ref)
        if session is None:
            return _error("SESSION_NOT_FOUND", f"session {session_ref!r} not found")
        if not _can_read(session, ctx):
            return _error("NOT_AUTHORIZED", "not allowed to read assignments of this session")
    items = coordination_store.list_assignments(root)
    if session_ref:
        items = [a for a in items if a.get("session_id") == session_ref]
    if status:
        items = [a for a in items if a.get("status") == status]
    if owner_agent:
        items = [a for a in items if str(a.get("owner_agent")).casefold() == owner_agent.casefold()]
    return CortexOUT.work("assignment.list ok", assignments=items, count=len(items))


def _owner_accept_reject(
    root: Path, assignment_ref: str, ctx: PermissionContext, *,
    action: str, reason: str = "", evidence: str = "",
) -> CortexOUT:
    item, err_out = _assignment_ok(root, assignment_ref)
    if err_out:
        return err_out
    session = get_session(root, item["session_id"])
    if session is None:
        return _error("SESSION_NOT_FOUND", "assignment session not found")
    if str(ctx.agent_id).casefold() != str(item.get("owner_agent") or "").casefold():
        return _error("NOT_AUTHORIZED", f"only the proposed owner may {action} this assignment")
    if not is_active_participant(session, ctx.agent_id):
        return _error("PARTICIPANT_NOT_FOUND", "owner is not an active session participant")
    if item.get("status") != "requested":
        return _error("ASSIGNMENT_INVALID_TRANSITION", f"cannot {action} from {item.get('status')}")
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    if action == "accept":
        def mut(target: dict[str, Any]) -> None:
            target["status"] = "open"
            if evidence:
                target["evidence_refs"] = list(target.get("evidence_refs") or []) + [evidence]
        updated = coordination_store.update_assignment(root, assignment_ref, mut)
    else:
        if not reason.strip():
            return _error("INVALID_ARGS", "reject requires reason")
        def mut(target: dict[str, Any]) -> None:
            target["status"] = "cancelled"
            target["reason"] = reason.strip()
            target["closed_at"] = _now()
        updated = coordination_store.update_assignment(root, assignment_ref, mut)
    if updated is None:
        return _error("ASSIGNMENT_NOT_FOUND", f"assignment {assignment_ref!r} not found")
    event_id = _evidence(root, item["session_id"], ctx.agent_id, f"assignment.{action} {assignment_ref} reason={reason or '-'}")
    return CortexOUT.work(f"assignment.{action} ok", assignment=updated, assignment_id=assignment_ref, event_id=event_id)


def assignment_accept(assignment_ref: str, evidence: str = "", path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    return _owner_accept_reject(root, assignment_ref, ctx_for(root, ctx), action="accept", evidence=evidence)


def assignment_reject(assignment_ref: str, reason: str, path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    return _owner_accept_reject(root, assignment_ref, ctx_for(root, ctx), action="reject", reason=reason)


def assignment_cancel(
    assignment_ref: str, reason: str, authorization_ref: str = "",
    path: str | None = None, ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    item, err_out = _assignment_ok(root, assignment_ref)
    if err_out:
        return err_out
    if item.get("status") not in ("requested", "open", "active"):
        return _error("ASSIGNMENT_INVALID_TRANSITION", f"cannot cancel from {item.get('status')}")
    allowed = (
        _is_gov(ctx)
        or str(ctx.agent_id).casefold() in (str(item.get("requested_by") or "").casefold(), str(item.get("owner_agent") or "").casefold())
    )
    if not allowed:
        return _error("NOT_AUTHORIZED", "not allowed to cancel assignment")
    if not reason.strip():
        return _error("INVALID_ARGS", "cancel requires reason")
    def mut(target: dict[str, Any]) -> None:
        target["status"] = "cancelled"
        target["reason"] = reason.strip()
        target["closed_at"] = _now()
        target["owner_run"] = ""
        target["run_id"] = ""
        target["lease_until"] = ""
    updated = coordination_store.update_assignment(root, assignment_ref, mut)
    if updated is None:
        return _error("ASSIGNMENT_NOT_FOUND", f"assignment {assignment_ref!r} not found")
    event_id = _evidence(root, item["session_id"], ctx.agent_id, f"assignment.cancel {assignment_ref} reason={reason} auth={authorization_ref or '-'}")
    return CortexOUT.work("assignment.cancel ok", assignment=updated, assignment_id=assignment_ref, event_id=event_id)


def assignment_transfer(
    assignment_ref: str, new_agent: str, reason: str = "",
    path: str | None = None, ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    item, err_out = _assignment_ok(root, assignment_ref)
    if err_out:
        return err_out
    session = get_session(root, item["session_id"])
    if session is None:
        return _error("SESSION_NOT_FOUND", "assignment session not found")
    allowed = (
        _is_gov(ctx)
        or str(ctx.agent_id).casefold() in (str(item.get("requested_by") or "").casefold(), str(item.get("owner_agent") or "").casefold())
    )
    if not allowed:
        return _error("NOT_AUTHORIZED", "not allowed to transfer assignment")
    if not agent_exists(root, new_agent) or not is_active_participant(session, new_agent):
        return _error("PARTICIPANT_NOT_FOUND", "new owner must be an active participant identity")
    new_p = participant_status(session, new_agent) or {}
    if new_p.get("role") == "auditor" and item.get("work_kind") == "mutate":
        return _error("ROLE_READ_ONLY", "auditor cannot receive mutating work")
    if item.get("status") not in ("requested", "open", "active"):
        return _error("ASSIGNMENT_INVALID_TRANSITION", f"cannot transfer from {item.get('status')}")
    previous = item.get("owner_agent") or ""
    def mut(target: dict[str, Any]) -> None:
        target["owner_agent"] = new_agent
        target["transferred_from"] = previous
        target["status"] = "requested"
        target["reason"] = reason.strip()
        target["closed_at"] = ""
        target["owner_run"] = ""
        target["run_id"] = ""
        target["lease_until"] = ""
    updated = coordination_store.update_assignment(root, assignment_ref, mut)
    if updated is None:
        return _error("ASSIGNMENT_NOT_FOUND", f"assignment {assignment_ref!r} not found")
    event_id = _evidence(root, item["session_id"], ctx.agent_id, f"assignment.transfer {assignment_ref} from={previous} to={new_agent}")
    return CortexOUT.work("assignment.transfer ok", assignment=updated, assignment_id=assignment_ref, event_id=event_id)


def assignment_complete(
    assignment_ref: str, evidence: str,
    path: str | None = None, ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    if not str(evidence or "").strip():
        return _error("INVALID_ARGS", "evidence is required to complete an assignment")
    item, err_out = _assignment_ok(root, assignment_ref)
    if err_out:
        return err_out
    session = get_session(root, item["session_id"])
    if session is None:
        return _error("SESSION_NOT_FOUND", "assignment session not found")
    if item.get("status") not in ("open", "active"):
        return _error("ASSIGNMENT_INVALID_TRANSITION", f"cannot complete from {item.get('status')}")
    allowed = (
        _is_gov(ctx)
        or str(ctx.agent_id).casefold() == str(item.get("owner_agent") or "").casefold()
    )
    if not allowed:
        return _error("NOT_AUTHORIZED", "only the owner, governor or Architect may complete")
    if str(ctx.agent_id).casefold() == str(item.get("owner_agent") or "").casefold() and not is_active_participant(session, ctx.agent_id):
        return _error("PARTICIPANT_NOT_FOUND", "owner is not an active session participant")
    def mut(target: dict[str, Any]) -> None:
        target["status"] = "done"
        target["evidence_refs"] = list(target.get("evidence_refs") or []) + [evidence]
        target["closed_at"] = _now()
        target["owner_run"] = ""
        target["run_id"] = ""
        target["lease_until"] = ""
    updated = coordination_store.update_assignment(root, assignment_ref, mut)
    if updated is None:
        return _error("ASSIGNMENT_NOT_FOUND", f"assignment {assignment_ref!r} not found")
    event_id = _evidence(root, item["session_id"], ctx.agent_id, f"assignment.complete {assignment_ref} evidence={evidence}")
    return CortexOUT.work("assignment.complete ok", assignment=updated, assignment_id=assignment_ref, event_id=event_id)


def _lease_seconds(value: int) -> int | None:
    try:
        seconds = int(value)
    except (TypeError, ValueError):
        return None
    return seconds if seconds >= 1 else None


def _run_by_id(doc: dict[str, list[dict[str, Any]]], run_id: str) -> dict[str, Any] | None:
    return next((r for r in doc.get("runs", []) if r.get("run_id") == run_id), None)


def _assignment_by_id(doc: dict[str, list[dict[str, Any]]], assignment_id: str) -> dict[str, Any] | None:
    return next((a for a in doc.get("assignments", []) if a.get("assignment_id") == assignment_id), None)


def _participant_left_block(session: dict[str, Any], agent: str) -> str | None:
    parts = parse_participants(session)
    target = find_participant(parts, agent)
    if target is None or target.get("status") == "left":
        return None
    if target.get("role") == "orchestrator":
        others = [p for p in parts if p.get("status") == "active" and p.get("role") == "orchestrator"
                  and str(p.get("agent") or "").casefold() != agent.casefold()]
        if not others:
            return "SESSION_ORCHESTRATOR_REQUIRED"
    return None


def _mark_participant_left(root: Path, session_ref: str, agent: str, reason: str = "") -> CortexOUT | None:
    session = get_session(root, session_ref)
    if session is None:
        return _error("SESSION_NOT_FOUND", f"session {session_ref!r} not found")
    parts = parse_participants(session)
    target = find_participant(parts, agent)
    if target is None or target.get("status") == "left":
        return None
    target["status"] = "left"
    target["left_at"] = _now()
    if reason:
        target["context_ref"] = str(target.get("context_ref") or "")[:64]
    changes = {"kind": "shared", "participants": serialize_participants(parts), "roles": derive_roles(parts)}
    try:
        update_session_fields(root, session_ref, changes)
    except ValueError as exc:
        return _error(str(exc), str(exc))
    return None


def run_create(
    session_ref: str,
    identity_id: str,
    role: str = "member",
    assignment_id: str = "",
    adapter: str = "handoff",
    scope: str = "",
    room_id: str = "",
    context_ref: str = "",
    capabilities: str | list[str] = "",
    operation_ref: str = "",
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    if not _is_gov(ctx):
        return _error("NOT_AUTHORIZED", "run.create requires governor/Architect authority")
    if role not in PARTICIPANT_ROLES:
        return _error("INVALID_ARGS", f"role must be one of {list(PARTICIPANT_ROLES)}")
    if not agent_exists(root, identity_id):
        return _error("IDENTITY_NOT_FOUND", f"identity {identity_id!r} not found")
    session, err_out = _session_ok(root, session_ref)
    if err_out:
        return err_out
    if session_kind(session) != "shared":
        return _error("SESSION_NOT_SHARED", "RUN requires a shared session")
    if room_id:
        room = coordination_store.get_room(root, room_id)
        if room is None or room.get("session_id") != session_ref:
            return _error("ROOM_NOT_FOUND", f"room {room_id!r} not found in session {session_ref!r}")
        if room.get("state") != "open":
            return _error("ROOM_INVALID_TRANSITION", f"room {room_id!r} is {room.get('state')}")
    if not is_active_participant(session, identity_id):
        return _error("PARTICIPANT_NOT_FOUND", "identity_id must be an active participant")
    if assignment_id:
        item = coordination_store.get_assignment(root, assignment_id)
        if item is None:
            return _error("ASSIGNMENT_NOT_FOUND", f"assignment {assignment_id!r} not found")
        if item.get("session_id") != session_ref or str(item.get("owner_agent") or "").casefold() != identity_id.casefold():
            return _error("ASN_NOT_OPEN", "assignment must belong to this session and owner")
        if item.get("status") != "open" or item.get("owner_run"):
            return _error("ASN_NOT_OPEN", f"assignment status is {item.get('status')}, expected open")
    caps = capabilities if isinstance(capabilities, list) else [c.strip() for c in str(capabilities or "").split(",") if c.strip()]
    item, applied = coordination_store.create_run(
        root, identity_id=identity_id, session_id=session_ref, room_id=room_id, role=role,
        assignment_id=assignment_id, adapter=adapter.strip() or "handoff", scope=scope.strip(),
        context_ref=context_ref.strip(), capabilities=caps, created_by=ctx.agent_id,
        operation_ref=operation_ref,
    )
    event_id = _evidence(root, session_ref, ctx.agent_id, f"run.create {item['run_id']} identity={identity_id} assignment={assignment_id or '-'} applied={applied}", kind="run") if applied else ""
    return CortexOUT.work("run.create ok", run=item, run_id=item["run_id"], applied=applied, event_id=event_id)


def run_activate(
    run_id: str,
    lease_seconds: int = 900,
    allow_parallel: bool = False,
    reason: str = "",
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    run, err_out = _run_ok(root, run_id)
    if err_out:
        return err_out
    if not (_is_gov(ctx) or _is_owner(ctx, run)):
        return _error("NOT_AUTHORIZED", "only governor/Architect or the RUN identity may activate")
    if allow_parallel and not _is_gov(ctx):
        return _error("NOT_AUTHORIZED", "allow_parallel requires governor/Architect authority")
    if allow_parallel and not reason.strip():
        return _error("INVALID_ARGS", "allow_parallel requires reason")
    seconds = _lease_seconds(lease_seconds)
    if seconds is None:
        return _error("INVALID_ARGS", "lease_seconds must be an integer >= 1")
    if run.get("status") != "requested":
        return _error("RUN_INVALID_TRANSITION", f"cannot activate from {run.get('status')}")
    if run.get("room_id"):
        room = coordination_store.get_room(root, str(run.get("room_id") or ""))
        if room is None or room.get("session_id") != run.get("session_id"):
            return _error("ROOM_NOT_FOUND", "RUN room not found in session")
        if room.get("state") != "open":
            return _error("ROOM_INVALID_TRANSITION", f"RUN room is {room.get('state')}")
    session = get_session(root, run.get("session_id") or "")
    if session is None:
        return _error("SESSION_NOT_FOUND", "RUN session not found")
    if not is_active_participant(session, run.get("identity_id") or ""):
        return _error("PARTICIPANT_NOT_FOUND", "RUN identity is not an active participant")
    aid = str(run.get("assignment_id") or "")
    if aid:
        item = coordination_store.get_assignment(root, aid)
        if item is None or item.get("status") != "open" or item.get("owner_run"):
            return _error("ASN_NOT_OPEN", f"assignment {aid} must be open without owner_run")
        if item.get("session_id") != run.get("session_id") or str(item.get("owner_agent") or "").casefold() != str(run.get("identity_id") or "").casefold():
            return _error("ASN_NOT_OPEN", "assignment must match RUN session and identity")
    conflict = _other_run_conflict(root, run)
    if conflict and not allow_parallel:
        return _error("RUN_IDENTITY_BUSY", f"identity already has {conflict.get('run_id')} in status {conflict.get('status')}")
    now_iso = _iso_from_ts(_now_ts())
    lease_until = _iso_from_ts(_now_ts() + seconds)

    def mut(doc: dict[str, list[dict[str, Any]]]) -> bool:
        target = _run_by_id(doc, run_id)
        if target is None or target.get("status") != "requested":
            return False
        target["status"] = "active"
        target["lease_until"] = lease_until
        target["heartbeat_at"] = now_iso
        if not target.get("started_at"):
            target["started_at"] = now_iso
        target["allow_parallel"] = "true" if allow_parallel else "false"
        if reason.strip():
            target["reason"] = reason.strip()
        _bump(target, now_iso)
        if aid:
            assignment = _assignment_by_id(doc, aid)
            if assignment is not None:
                assignment["status"] = "active"
                assignment["owner_run"] = run_id
                assignment["run_id"] = run_id
                assignment["lease_until"] = lease_until
                _bump(assignment, now_iso)
        return True

    doc = coordination_store.mutate(root, mut)
    updated = _run_by_id(doc, run_id)
    if updated is None or updated.get("status") != "active":
        return _error("RUN_INVALID_TRANSITION", f"cannot activate from {updated.get('status') if updated else 'missing'}")
    event_id = _evidence(root, updated["session_id"], ctx.agent_id, f"run.activate {run_id} lease={lease_until} parallel={allow_parallel}", kind="run")
    return CortexOUT.work("run.activate ok", run=updated, run_id=run_id, lease_until=lease_until, event_id=event_id)


def run_heartbeat(
    run_id: str,
    lease_seconds: int = 900,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    run, err_out = _run_ok(root, run_id)
    if err_out:
        return err_out
    if not (_is_gov(ctx) or _is_owner(ctx, run)):
        return _error("NOT_AUTHORIZED", "only governor/Architect or the RUN identity may heartbeat")
    if run.get("status") != "active":
        return _error("RUN_INVALID_TRANSITION", f"cannot heartbeat from {run.get('status')}")
    now_ts = _now_ts()
    if _lease_expired(run, now_ts):
        now_iso = _iso_from_ts(now_ts)
        coordination_store.update_run(root, run_id, lambda t: (t.update({"status": "stale", "reason": "lease_expired"}), _bump(t, now_iso)))
        _evidence(root, run["session_id"], ctx.agent_id, f"run.stale {run_id} lease_expired", kind="run")
        return _error("RUN_LEASE_EXPIRED", "RUN lease expired; marked stale; use run.recover")
    seconds = _lease_seconds(lease_seconds)
    if seconds is None:
        return _error("INVALID_ARGS", "lease_seconds must be an integer >= 1")
    now_iso = _iso_from_ts(now_ts)
    lease_until = _iso_from_ts(now_ts + seconds)

    def mut(doc: dict[str, list[dict[str, Any]]]) -> bool:
        target = _run_by_id(doc, run_id)
        if target is None or target.get("status") != "active":
            return False
        target["lease_until"] = lease_until
        target["heartbeat_at"] = now_iso
        _bump(target, now_iso)
        aid = str(target.get("assignment_id") or "")
        assignment = _assignment_by_id(doc, aid) if aid else None
        if assignment is not None and assignment.get("status") == "active" and assignment.get("owner_run") == run_id:
            assignment["lease_until"] = lease_until
            _bump(assignment, now_iso)
        return True

    doc = coordination_store.mutate(root, mut)
    updated = _run_by_id(doc, run_id)
    event_id = _evidence(root, run["session_id"], ctx.agent_id, f"run.heartbeat {run_id} lease={lease_until}", kind="run")
    return CortexOUT.work("run.heartbeat ok", run=updated, run_id=run_id, lease_until=lease_until, event_id=event_id)


def run_pause(
    run_id: str,
    reason: str = "",
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    run, err_out = _run_ok(root, run_id)
    if err_out:
        return err_out
    if not (_is_gov(ctx) or _is_owner(ctx, run)):
        return _error("NOT_AUTHORIZED", "only governor/Architect or the RUN identity may pause")
    if run.get("status") != "active":
        return _error("RUN_INVALID_TRANSITION", f"cannot pause from {run.get('status')}")
    now_ts = _now_ts()
    now_iso = _iso_from_ts(now_ts)
    if _lease_expired(run, now_ts):
        coordination_store.update_run(root, run_id, lambda t: (t.update({"status": "stale", "reason": "lease_expired"}), _bump(t, now_iso)))
        return _error("RUN_LEASE_EXPIRED", "RUN lease expired; marked stale; use run.recover")

    def mut(doc: dict[str, list[dict[str, Any]]]) -> bool:
        target = _run_by_id(doc, run_id)
        if target is None or target.get("status") != "active":
            return False
        target["status"] = "paused"
        target["lease_until"] = ""
        if reason.strip():
            target["reason"] = reason.strip()
        _bump(target, now_iso)
        aid = str(target.get("assignment_id") or "")
        assignment = _assignment_by_id(doc, aid) if aid else None
        if assignment is not None and assignment.get("status") == "active" and assignment.get("owner_run") == run_id:
            assignment["status"] = "open"
            assignment["owner_run"] = ""
            assignment["run_id"] = ""
            assignment["lease_until"] = ""
            _bump(assignment, now_iso)
        return True

    doc = coordination_store.mutate(root, mut)
    updated = _run_by_id(doc, run_id)
    event_id = _evidence(root, run["session_id"], ctx.agent_id, f"run.pause {run_id} reason={reason or '-'}", kind="run")
    return CortexOUT.work("run.pause ok", run=updated, run_id=run_id, event_id=event_id)


def run_resume(
    run_id: str,
    lease_seconds: int = 900,
    reason: str = "",
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    run, err_out = _run_ok(root, run_id)
    if err_out:
        return err_out
    if not (_is_gov(ctx) or _is_owner(ctx, run)):
        return _error("NOT_AUTHORIZED", "only governor/Architect or the RUN identity may resume")
    if run.get("status") != "paused":
        return _error("RUN_INVALID_TRANSITION", f"cannot resume from {run.get('status')}")
    seconds = _lease_seconds(lease_seconds)
    if seconds is None:
        return _error("INVALID_ARGS", "lease_seconds must be an integer >= 1")
    session = get_session(root, run.get("session_id") or "")
    if session is None:
        return _error("SESSION_NOT_FOUND", "RUN session not found")
    if not is_active_participant(session, run.get("identity_id") or ""):
        return _error("PARTICIPANT_NOT_FOUND", "RUN identity is not an active participant")
    aid = str(run.get("assignment_id") or "")
    if aid:
        item = coordination_store.get_assignment(root, aid)
        if item is None or item.get("status") != "open" or item.get("owner_run"):
            return _error("ASN_NOT_OPEN", f"assignment {aid} must be open without owner_run")
        if item.get("session_id") != run.get("session_id") or str(item.get("owner_agent") or "").casefold() != str(run.get("identity_id") or "").casefold():
            return _error("ASN_NOT_OPEN", "assignment must match RUN session and identity")
    conflict = _other_run_conflict(root, run)
    if conflict and str(run.get("allow_parallel") or "false") != "true":
        return _error("RUN_IDENTITY_BUSY", f"identity already has {conflict.get('run_id')} in status {conflict.get('status')}")
    now_ts = _now_ts()
    now_iso = _iso_from_ts(now_ts)
    lease_until = _iso_from_ts(now_ts + seconds)

    def mut(doc: dict[str, list[dict[str, Any]]]) -> bool:
        target = _run_by_id(doc, run_id)
        if target is None or target.get("status") != "paused":
            return False
        target["status"] = "active"
        target["lease_until"] = lease_until
        target["heartbeat_at"] = now_iso
        if not target.get("started_at"):
            target["started_at"] = now_iso
        if reason.strip():
            target["reason"] = reason.strip()
        _bump(target, now_iso)
        assignment = _assignment_by_id(doc, aid) if aid else None
        if assignment is not None:
            assignment["status"] = "active"
            assignment["owner_run"] = run_id
            assignment["run_id"] = run_id
            assignment["lease_until"] = lease_until
            _bump(assignment, now_iso)
        return True

    doc = coordination_store.mutate(root, mut)
    updated = _run_by_id(doc, run_id)
    event_id = _evidence(root, run["session_id"], ctx.agent_id, f"run.resume {run_id} lease={lease_until}", kind="run")
    return CortexOUT.work("run.resume ok", run=updated, run_id=run_id, lease_until=lease_until, event_id=event_id)


def run_close(
    run_id: str,
    evidence: str = "",
    reason: str = "",
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    run, err_out = _run_ok(root, run_id)
    if err_out:
        return err_out
    if run.get("status") == "closed":
        return CortexOUT.work("run.close ok", run=run, run_id=run_id, already_closed=True)
    if not (_is_gov(ctx) or _is_owner(ctx, run)):
        return _error("NOT_AUTHORIZED", "only governor/Architect or the RUN identity may close")
    status = run.get("status")
    if status in ("stale", "lost") and not _is_gov(ctx):
        return _error("NOT_AUTHORIZED", "stale/lost RUN can only be closed by governor/Architect")
    if status not in ("requested", "active", "paused", "stale", "lost"):
        return _error("RUN_INVALID_TRANSITION", f"cannot close from {status}")
    now_ts = _now_ts()
    now_iso = _iso_from_ts(now_ts)
    if _lease_expired(run, now_ts):
        coordination_store.update_run(root, run_id, lambda t: (t.update({"status": "stale", "reason": "lease_expired"}), _bump(t, now_iso)))
        if not _is_gov(ctx):
            return _error("RUN_LEASE_EXPIRED", "RUN lease expired; marked stale")
    blocked = _assignment_guard(root, run)
    if blocked is not None:
        return _error("RUN_HAS_ACTIVE_ASSIGNMENT", _blocked_message(blocked), assignment=blocked)

    def mut(doc: dict[str, list[dict[str, Any]]]) -> bool:
        target = _run_by_id(doc, run_id)
        if target is None or target.get("status") == "closed":
            return False
        target["status"] = "closed"
        target["lease_until"] = ""
        target["ended_at"] = now_iso
        if reason.strip():
            target["reason"] = reason.strip()
        target["evidence"] = evidence
        _bump(target, now_iso)
        return True

    doc = coordination_store.mutate(root, mut)
    updated = _run_by_id(doc, run_id)
    event_id = _evidence(root, run["session_id"], ctx.agent_id, f"run.close {run_id} evidence={evidence or '-'}", kind="run")
    return CortexOUT.work("run.close ok", run=updated, run_id=run_id, event_id=event_id)


def run_release(
    run_id: str,
    evidence: str = "",
    reason: str = "",
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    if not _is_gov(ctx):
        return _error("NOT_AUTHORIZED", "run.release requires governor/Architect authority")
    run, err_out = _run_ok(root, run_id)
    if err_out:
        return err_out
    if run.get("status") == "closed":
        return CortexOUT.work("run.release ok", run=run, run_id=run_id, already_closed=True, released=False)
    blocked = _assignment_guard(root, run)
    if blocked is not None:
        return _error("RUN_HAS_ACTIVE_ASSIGNMENT", _blocked_message(blocked), assignment=blocked)
    conflict = _other_run_conflict(root, run)
    if conflict is not None:
        return _error("RUN_IDENTITY_BUSY", f"identity has another RUN {conflict.get('run_id')} in status {conflict.get('status')}")
    session = get_session(root, run.get("session_id") or "")
    if session is None:
        return _error("SESSION_NOT_FOUND", "RUN session not found")
    participant_err = _participant_left_block(session, run.get("identity_id") or "")
    if participant_err:
        return _error(participant_err, "cannot mark participant left")
    now_iso = _iso_from_ts(_now_ts())

    def mut(doc: dict[str, list[dict[str, Any]]]) -> bool:
        target = _run_by_id(doc, run_id)
        if target is None or target.get("status") == "closed":
            return False
        target["status"] = "closed"
        target["lease_until"] = ""
        target["ended_at"] = now_iso
        if reason.strip():
            target["reason"] = reason.strip()
        target["evidence"] = evidence
        _bump(target, now_iso)
        return True

    doc = coordination_store.mutate(root, mut)
    updated = _run_by_id(doc, run_id)
    left_err = _mark_participant_left(root, run["session_id"], run["identity_id"], reason)
    if left_err is not None:
        return left_err
    event_id = _evidence(root, run["session_id"], ctx.agent_id, f"run.release {run_id} evidence={evidence or '-'}", kind="run")
    return CortexOUT.work("run.release ok", run=updated, run_id=run_id, released=True, participant="left", event_id=event_id)


def run_recover(
    run_id: str,
    outcome: str = "active",
    reason: str = "",
    lease_seconds: int = 900,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    if not _is_gov(ctx):
        return _error("NOT_AUTHORIZED", "run.recover requires governor/Architect authority")
    if outcome not in ("active", "lost"):
        return _error("INVALID_ARGS", "outcome must be active or lost")
    if not reason.strip():
        return _error("INVALID_ARGS", "run.recover requires reason")
    run, err_out = _run_ok(root, run_id)
    if err_out:
        return err_out
    now_ts = _now_ts()
    if not (run.get("status") == "stale" or _lease_expired(run, now_ts)):
        return _error("RUN_INVALID_TRANSITION", f"cannot recover from {run.get('status')}")
    now_iso = _iso_from_ts(now_ts)
    aid = str(run.get("assignment_id") or "")
    lease_until = ""
    if outcome == "active":
        seconds = _lease_seconds(lease_seconds)
        if seconds is None:
            return _error("INVALID_ARGS", "lease_seconds must be an integer >= 1")
        lease_until = _iso_from_ts(now_ts + seconds)
        session = get_session(root, run.get("session_id") or "")
        if session is None:
            return _error("SESSION_NOT_FOUND", "RUN session not found")
        if not is_active_participant(session, run.get("identity_id") or ""):
            return _error("PARTICIPANT_NOT_FOUND", "RUN identity is not an active participant")
        if aid:
            item = coordination_store.get_assignment(root, aid)
            if item is None or item.get("session_id") != run.get("session_id") or str(item.get("owner_agent") or "").casefold() != str(run.get("identity_id") or "").casefold() or item.get("status") not in ("open", "active"):
                return _error("ASN_NOT_OPEN", "assignment is not compatible with RUN recovery")
            if item.get("status") == "active" and item.get("owner_run") != run_id:
                return _error("ASN_NOT_OPEN", "assignment is owned by another RUN")
        conflict = _other_run_conflict(root, run)
        if conflict and str(run.get("allow_parallel") or "false") != "true":
            return _error("RUN_IDENTITY_BUSY", f"identity already has {conflict.get('run_id')} in status {conflict.get('status')}")
    def mut(doc: dict[str, list[dict[str, Any]]]) -> bool:
        target = _run_by_id(doc, run_id)
        if target is None:
            return False
        target["reason"] = reason.strip()
        if outcome == "active":
            target["status"] = "active"
            target["lease_until"] = lease_until
            target["heartbeat_at"] = now_iso
            if not target.get("started_at"):
                target["started_at"] = now_iso
            target["ended_at"] = ""
            _bump(target, now_iso)
            assignment = _assignment_by_id(doc, aid) if aid else None
            if assignment is not None:
                assignment["status"] = "active"
                assignment["owner_run"] = run_id
                assignment["run_id"] = run_id
                assignment["lease_until"] = lease_until
                _bump(assignment, now_iso)
        else:
            target["status"] = "lost"
            target["lease_until"] = ""
            target["ended_at"] = now_iso
            _bump(target, now_iso)
            assignment = _assignment_by_id(doc, aid) if aid else None
            if assignment is not None and assignment.get("status") == "active" and assignment.get("owner_run") == run_id:
                assignment["status"] = "open"
                assignment["owner_run"] = ""
                assignment["run_id"] = ""
                assignment["lease_until"] = ""
                _bump(assignment, now_iso)
        return True
    doc = coordination_store.mutate(root, mut)
    updated = _run_by_id(doc, run_id)
    event_id = _evidence(root, run["session_id"], ctx.agent_id, f"run.recover {run_id} outcome={outcome} lease={lease_until or '-'}", kind="run")
    return CortexOUT.work("run.recover ok", run=_run_view(updated) if updated else updated, run_id=run_id, outcome=outcome, event_id=event_id)


def _run_read_auth(root: Path, run: dict[str, Any], ctx: PermissionContext) -> CortexOUT | None:
    if _is_gov(ctx) or ctx.role == "auditor":
        return None
    session = get_session(root, run.get("session_id") or "")
    if session is not None and is_active_participant(session, ctx.agent_id):
        return None
    return _error("NOT_AUTHORIZED", "not allowed to read RUN")


def run_read(run_id: str, path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    run, err_out = _run_ok(root, run_id)
    if err_out:
        return err_out
    denied = _run_read_auth(root, run, ctx)
    if denied:
        return denied
    return CortexOUT.work("run.read ok", run=_run_view(run))


def run_list(
    session_ref: str | None = None,
    status: str | None = None,
    identity_id: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if session_ref:
        session = get_session(root, session_ref)
        if session is None:
            return _error("SESSION_NOT_FOUND", f"session {session_ref!r} not found")
        if not _can_read(session, ctx):
            return _error("NOT_AUTHORIZED", "not allowed to list RUNs of this session")
    items = coordination_store.list_runs(root)
    if session_ref:
        items = [r for r in items if r.get("session_id") == session_ref]
    if identity_id:
        items = [r for r in items if str(r.get("identity_id") or "").casefold() == identity_id.casefold()]
    views = [_run_view(r) for r in items]
    if status:
        views = [r for r in views if r.get("effective_status") == status or r.get("status") == status]
    if not session_ref and not (_is_gov(ctx) or ctx.role == "auditor"):
        views = [r for r in views if _run_read_auth(root, r, ctx) is None]
    return CortexOUT.work("run.list ok", runs=views, count=len(views))


def _room_live_participants(session: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"agent": p.get("agent"), "role": p.get("role"), "status": p.get("status")}
        for p in parse_participants(session) if p.get("status") == "active"
    ]


def _room_roles(participants: list[dict[str, Any]]) -> list[str]:
    return sorted({str(p.get("role") or "member") for p in participants})


def _room_ok(root: Path, room_ref: str) -> tuple[dict[str, Any] | None, CortexOUT | None]:
    room = coordination_store.get_room(root, room_ref)
    if room is None:
        return None, _error("ROOM_NOT_FOUND", f"room {room_ref!r} not found")
    return room, None


def _room_readable(root: Path, room: dict[str, Any], ctx: PermissionContext) -> tuple[dict[str, Any] | None, CortexOUT | None]:
    session = get_session(root, str(room.get("session_id") or ""))
    if session is None:
        return None, _error("SESSION_NOT_FOUND", "ROOM session not found")
    if _is_gov(ctx) or ctx.role == "auditor" or is_active_participant(session, ctx.agent_id):
        return session, None
    return None, _error("NOT_AUTHORIZED", "not a member of this ROOM")


def room_create(
    session_ref: str,
    topic: str = "",
    conversation_mode: str = "collaborative",
    mediator: str = "",
    channel_ref: str = "",
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    if not _is_gov(ctx):
        return _error("NOT_AUTHORIZED", "room.create requires governor/Architect authority")
    if conversation_mode not in ("collaborative", "mediated"):
        return _error("INVALID_ARGS", "conversation_mode must be collaborative or mediated")
    session, err_out = _session_ok(root, session_ref)
    if err_out:
        return err_out
    if session_kind(session) != "shared":
        return _error("SESSION_NOT_SHARED", "ROOM requires a shared session")
    members = _room_live_participants(session)
    if mediator and mediator not in ("governor", "arquitecto") and not any(
        str(m.get("agent") or "").casefold() == mediator.casefold() for m in members
    ):
        return _error("PARTICIPANT_NOT_FOUND", "mediator must be governor/Arquitecto or an active participant")
    item, _ = coordination_store.create_room(
        root,
        session_id=session_ref,
        topic=topic.strip(),
        participants=[str(m.get("agent")) for m in members],
        roles=_room_roles(members),
        conversation_mode=conversation_mode,
        mediator=mediator.strip(),
        channel_ref=channel_ref.strip(),
        created_by=ctx.agent_id,
    )
    event_id = _evidence(root, session_ref, ctx.agent_id, f"room.create {item['room_id']} mode={conversation_mode} mediator={mediator or 'governor'}", kind="room")
    return CortexOUT.work("room.create ok", room=item, room_id=item["room_id"], event_id=event_id)


def room_read(room_ref: str, path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    room, err_out = _room_ok(root, room_ref)
    if err_out:
        return err_out
    session, err_out = _room_readable(root, room, ctx)
    if err_out:
        return err_out
    members = _room_live_participants(session or {})
    view = dict(room)
    view["participants"] = members
    view["roles"] = _room_roles(members)
    return CortexOUT.work("room.read ok", room=view, room_id=room_ref)


def room_list(
    session_ref: str | None = None,
    state: str | None = None,
    mode: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if session_ref:
        session, err_out = _session_ok(root, session_ref)
        if err_out:
            return err_out
        if not _can_read(session, ctx):
            return _error("NOT_AUTHORIZED", "not allowed to list ROOMs of this session")
    rooms = coordination_store.list_rooms(root)
    if session_ref:
        rooms = [r for r in rooms if r.get("session_id") == session_ref]
    views: list[dict[str, Any]] = []
    for room in rooms:
        session = get_session(root, str(room.get("session_id") or ""))
        if session is None:
            continue
        if not (_is_gov(ctx) or ctx.role == "auditor" or is_active_participant(session, ctx.agent_id)):
            continue
        if state and room.get("state") != state:
            continue
        if mode and room.get("conversation_mode") != mode:
            continue
        view = dict(room)
        members = _room_live_participants(session)
        view["participants"] = members
        view["roles"] = _room_roles(members)
        views.append(view)
    return CortexOUT.work("room.list ok", rooms=views, count=len(views))


def room_set_mode(
    room_ref: str,
    conversation_mode: str,
    mediator: str | None = None,
    reason: str = "",
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    if not _is_gov(ctx):
        return _error("NOT_AUTHORIZED", "room.set_mode requires governor/Architect authority")
    if conversation_mode not in ("collaborative", "mediated"):
        return _error("INVALID_ARGS", "conversation_mode must be collaborative or mediated")
    if not reason.strip():
        return _error("INVALID_ARGS", "room.set_mode requires reason")
    room, err_out = _room_ok(root, room_ref)
    if err_out:
        return err_out
    if room.get("state") != "open":
        return _error("ROOM_INVALID_TRANSITION", f"room is {room.get('state')}")
    session = get_session(root, str(room.get("session_id") or ""))
    if session is None:
        return _error("SESSION_NOT_FOUND", "ROOM session not found")
    if mediator is not None and mediator not in ("", "governor", "arquitecto"):
        members = _room_live_participants(session)
        if not any(str(m.get("agent") or "").casefold() == mediator.casefold() for m in members):
            return _error("PARTICIPANT_NOT_FOUND", "mediator must be governor/Arquitecto or an active participant")
    def mut(target: dict[str, Any]) -> None:
        target["conversation_mode"] = conversation_mode
        if mediator is not None:
            target["mediator"] = mediator.strip()
    updated = coordination_store.update_room(root, room_ref, mut)
    if updated is None:
        return _error("ROOM_NOT_FOUND", f"room {room_ref!r} not found")
    event_id = _evidence(root, updated["session_id"], ctx.agent_id, f"room.set_mode {room_ref} mode={conversation_mode} mediator={updated.get('mediator') or 'governor'} reason={reason}", kind="room")
    return CortexOUT.work("room.set_mode ok", room=updated, room_id=room_ref, event_id=event_id)


def room_close(
    room_ref: str,
    reason: str = "",
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    if not _is_gov(ctx):
        return _error("NOT_AUTHORIZED", "room.close requires governor/Architect authority")
    room, err_out = _room_ok(root, room_ref)
    if err_out:
        return err_out
    if room.get("state") != "open":
        return _error("ROOM_INVALID_TRANSITION", f"room is {room.get('state')}")
    now = _now()
    def mut(target: dict[str, Any]) -> None:
        target["state"] = "closed"
        target["closed_at"] = now
        target["mediator"] = target.get("mediator") or ""
    updated = coordination_store.update_room(root, room_ref, mut)
    if updated is None:
        return _error("ROOM_NOT_FOUND", f"room {room_ref!r} not found")
    event_id = _evidence(root, updated["session_id"], ctx.agent_id, f"room.close {room_ref} reason={reason or '-'}", kind="room")
    return CortexOUT.work("room.close ok", room=updated, room_id=room_ref, event_id=event_id)


def adapter_list(path: str | None = None, ctx: PermissionContext | None = None) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    adapters = list_adapters_impl()
    return CortexOUT.work("adapter.list ok", adapters=adapters, count=len(adapters))


handler_schemas = [
    {"name": "session.participant.add", "fn": session_participant_add, "description": "Add or reactivate a participant in a shared session. Requires governor/Architect authority and bounded SES metadata.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "agent": {"type": "string"}, "role": {"type": "string", "default": "member"}, "path": {"type": "string"}}, "required": ["session_ref", "agent"]}},
    {"name": "session.participant.remove", "fn": session_participant_remove, "description": "Mark a shared-session participant left without deleting history; blocks non-terminal assignment owners.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "agent": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["session_ref", "agent"]}},
    {"name": "session.participant.list", "fn": session_participant_list, "description": "Read shared-session participants, derived roles and canonical timelog reference.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "path": {"type": "string"}}, "required": ["session_ref"]}},
    {"name": "assignment.create", "fn": assignment_create, "description": "Create a formal assignment in requested state for an active participant owner.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "title": {"type": "string"}, "objective": {"type": "string"}, "owner_agent": {"type": "string"}, "scope": {"type": "string"}, "work_kind": {"type": "string"}, "operation_ref": {"type": "string"}, "path": {"type": "string"}}, "required": ["session_ref", "title", "objective", "owner_agent"]}},
    {"name": "assignment.read", "fn": assignment_read, "description": "Read one formal assignment.", "input_schema": {"type": "object", "properties": {"assignment_ref": {"type": "string"}, "path": {"type": "string"}}, "required": ["assignment_ref"]}},
    {"name": "assignment.list", "fn": assignment_list, "description": "List formal assignments with optional filters.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "status": {"type": "string"}, "owner_agent": {"type": "string"}, "path": {"type": "string"}}}},
    {"name": "assignment.accept", "fn": assignment_accept, "description": "Proposed owner accepts a requested assignment after active-membership and role validation.", "input_schema": {"type": "object", "properties": {"assignment_ref": {"type": "string"}, "evidence": {"type": "string"}, "path": {"type": "string"}}, "required": ["assignment_ref"]}},
    {"name": "assignment.reject", "fn": assignment_reject, "description": "Proposed owner rejects a requested assignment with reason.", "input_schema": {"type": "object", "properties": {"assignment_ref": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["assignment_ref", "reason"]}},
    {"name": "assignment.cancel", "fn": assignment_cancel, "description": "Cancel a requested/open assignment by requester, owner, governor or Architect.", "input_schema": {"type": "object", "properties": {"assignment_ref": {"type": "string"}, "reason": {"type": "string"}, "authorization_ref": {"type": "string"}, "path": {"type": "string"}}, "required": ["assignment_ref", "reason"]}},
    {"name": "assignment.transfer", "fn": assignment_transfer, "description": "Propose transfer to another active participant; new owner must accept.", "input_schema": {"type": "object", "properties": {"assignment_ref": {"type": "string"}, "new_agent": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["assignment_ref", "new_agent"]}},
    {"name": "assignment.complete", "fn": assignment_complete, "description": "Complete an open/active assignment with required evidence by owner, governor or Architect.", "input_schema": {"type": "object", "properties": {"assignment_ref": {"type": "string"}, "evidence": {"type": "string"}, "path": {"type": "string"}}, "required": ["assignment_ref", "evidence"]}},
    {"name": "run.create", "fn": run_create, "description": "Create a logical RUN requested for an active shared-session participant; room_id empty until BLP-019.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "identity_id": {"type": "string"}, "role": {"type": "string", "default": "member"}, "assignment_id": {"type": "string"}, "adapter": {"type": "string"}, "scope": {"type": "string"}, "room_id": {"type": "string"}, "context_ref": {"type": "string"}, "capabilities": {"type": "string"}, "operation_ref": {"type": "string"}, "path": {"type": "string"}}, "required": ["session_ref", "identity_id"]}},
    {"name": "run.activate", "fn": run_activate, "description": "Activate a requested RUN with a lease and bind an open assignment of the same owner.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "lease_seconds": {"type": "integer", "default": 900}, "allow_parallel": {"type": "boolean", "default": False}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["run_id"]}},
    {"name": "run.heartbeat", "fn": run_heartbeat, "description": "Renew the lease/heartbeat of an active RUN; expired leases are marked stale and rejected.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "lease_seconds": {"type": "integer", "default": 900}, "path": {"type": "string"}}, "required": ["run_id"]}},
    {"name": "run.pause", "fn": run_pause, "description": "Pause an active RUN: clears its lease and returns a bound active assignment to open.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["run_id"]}},
    {"name": "run.resume", "fn": run_resume, "description": "Resume a paused RUN with a new lease and rebind an open assignment of the same owner.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "lease_seconds": {"type": "integer", "default": 900}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["run_id"]}},
    {"name": "run.close", "fn": run_close, "description": "Close a RUN without marking the participant left; blocks on active/non-terminal assignments.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "evidence": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["run_id"]}},
    {"name": "run.release", "fn": run_release, "description": "Explicit governor/Architect release: close RUN, free lease, mark participant left after assignment resolution.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "evidence": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["run_id"]}},
    {"name": "run.recover", "fn": run_recover, "description": "Governor/Architect recovery of a stale or lease-expired RUN to active with new lease or lost.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "outcome": {"type": "string", "default": "active"}, "reason": {"type": "string"}, "lease_seconds": {"type": "integer", "default": 900}, "path": {"type": "string"}}, "required": ["run_id", "reason"]}},
    {"name": "run.read", "fn": run_read, "description": "Read one RUN with computed lease_expired/effective_status without mutating.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "path": {"type": "string"}}, "required": ["run_id"]}},
    {"name": "run.list", "fn": run_list, "description": "List RUNs with optional session/status/identity filters and computed lease status.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "status": {"type": "string"}, "identity_id": {"type": "string"}, "path": {"type": "string"}}}},
    {"name": "room.create", "fn": room_create, "description": "Create an open ROOM for a shared session with derived live membership and conversation mode.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "topic": {"type": "string"}, "conversation_mode": {"type": "string", "default": "collaborative"}, "mediator": {"type": "string"}, "channel_ref": {"type": "string"}, "path": {"type": "string"}}, "required": ["session_ref"]}},
    {"name": "room.read", "fn": room_read, "description": "Read a ROOM with participants derived live from SES and durable anchors.", "input_schema": {"type": "object", "properties": {"room_ref": {"type": "string"}, "path": {"type": "string"}}, "required": ["room_ref"]}},
    {"name": "room.list", "fn": room_list, "description": "List accessible ROOMs with optional session/state/mode filters.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "state": {"type": "string"}, "mode": {"type": "string"}, "path": {"type": "string"}}}},
    {"name": "room.set_mode", "fn": room_set_mode, "description": "Change collaborative|mediated mode and optional mediator (governor/Architect only) with reason.", "input_schema": {"type": "object", "properties": {"room_ref": {"type": "string"}, "conversation_mode": {"type": "string"}, "mediator": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["room_ref", "conversation_mode", "reason"]}},
    {"name": "room.close", "fn": room_close, "description": "Close an open ROOM preserving metadata and durable anchors.", "input_schema": {"type": "object", "properties": {"room_ref": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["room_ref"]}},
    {"name": "adapter.list", "fn": adapter_list, "description": "List available coordination adapters with capabilities and restricted flag (read-only).", "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}}},
]
