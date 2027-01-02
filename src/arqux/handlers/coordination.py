"""Shared-session participant and formal assignment handlers (BLP-017)."""

from __future__ import annotations

import calendar
import time
from pathlib import Path
from typing import Any

from .. import config as runtime_config
from .. import coordination_store
from ..coordination_adapter import list_adapters as list_adapters_impl
from ..cortex_out import CortexOUT
from ..permissions import PermissionContext, role_for_identity
from ..pulse import record_pulse
from ..session_identity import get_session
from ..session_shared import (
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
    return str(ctx.effective_agent or "").casefold() == str(run.get("identity_id") or "").casefold()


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
        participant_limit = runtime_config.get("session.max_active_participants", path=str(root))
        if active_count(participants) >= participant_limit:
            return _error("SESSION_PARTICIPANT_LIMIT", f"active participant limit is {participant_limit}")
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
    event_id = _evidence(root, session_ref, ctx.effective_agent, f"participant.add {agent} role={role}")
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
    event_id = _evidence(root, session_ref, ctx.effective_agent, f"participant.remove {agent} reason={reason or '-'}")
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
    if ctx.role not in ("governor", "auditor") and not is_active_participant(session, ctx.effective_agent):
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
    return ctx.role in ("governor", "auditor") or is_active_participant(session, ctx.effective_agent)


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
    if not (_is_gov(ctx) or is_active_participant(session, ctx.effective_agent)):
        return _error("NOT_AUTHORIZED", "requester must be a governor or active participant")
    if not agent_exists(root, owner_agent) or not is_active_participant(session, owner_agent):
        return _error("PARTICIPANT_NOT_FOUND", "owner_agent must be an active participant identity")
    owner_participant = participant_status(session, owner_agent) or {}
    if work_kind == "mutate" and (
        role_for_identity(owner_agent) == "auditor"
        or owner_participant.get("role") == "auditor"
    ):
        return _error("ROLE_READ_ONLY", "auditor cannot receive mutating work")
    item, applied = coordination_store.create_assignment(
        root, session_id=session_ref, title=title.strip(), objective=objective.strip(),
        scope=scope.strip(), owner_agent=owner_agent, requested_by=ctx.effective_agent,
        work_kind=work_kind, operation_ref=operation_ref,
    )
    event_id = _evidence(root, session_ref, ctx.effective_agent, f"assignment.create {item['assignment_id']} owner={owner_agent} kind={work_kind} applied={applied}") if applied else ""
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
    if str(ctx.effective_agent).casefold() != str(item.get("owner_agent") or "").casefold():
        return _error("NOT_AUTHORIZED", f"only the proposed owner may {action} this assignment")
    if not is_active_participant(session, ctx.effective_agent):
        return _error("PARTICIPANT_NOT_FOUND", "owner is not an active session participant")
    if item.get("status") != "requested":
        return _error("ASSIGNMENT_INVALID_TRANSITION", f"cannot {action} from {item.get('status')}")
    if ctx.role == "auditor" and item.get("work_kind") != "read":
        return _error("ROLE_READ_ONLY", "auditor is read-only for mutating work")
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
    event_id = _evidence(root, item["session_id"], ctx.effective_agent, f"assignment.{action} {assignment_ref} reason={reason or '-'}")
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
        or str(ctx.effective_agent).casefold() in (str(item.get("requested_by") or "").casefold(), str(item.get("owner_agent") or "").casefold())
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
    event_id = _evidence(root, item["session_id"], ctx.effective_agent, f"assignment.cancel {assignment_ref} reason={reason} auth={authorization_ref or '-'}")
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
        or str(ctx.effective_agent).casefold() in (str(item.get("requested_by") or "").casefold(), str(item.get("owner_agent") or "").casefold())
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
    event_id = _evidence(root, item["session_id"], ctx.effective_agent, f"assignment.transfer {assignment_ref} from={previous} to={new_agent}")
    return CortexOUT.work("assignment.transfer ok", assignment=updated, assignment_id=assignment_ref, event_id=event_id)


def assignment_complete(
    assignment_ref: str, evidence: str,
    path: str | None = None, ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if not str(evidence or "").strip():
        return _error("INVALID_ARGS", "evidence is required to complete an assignment")
    item, err_out = _assignment_ok(root, assignment_ref)
    if err_out:
        return err_out
    if ctx.role == "auditor" and item.get("work_kind") != "read":
        return _error("ROLE_READ_ONLY", "auditor is read-only for mutating work")
    session = get_session(root, item["session_id"])
    if session is None:
        return _error("SESSION_NOT_FOUND", "assignment session not found")
    if item.get("status") not in ("open", "active"):
        return _error("ASSIGNMENT_INVALID_TRANSITION", f"cannot complete from {item.get('status')}")
    allowed = (
        _is_gov(ctx)
        or str(ctx.effective_agent).casefold() == str(item.get("owner_agent") or "").casefold()
    )
    if not allowed:
        return _error("NOT_AUTHORIZED", "only the owner, governor or Architect may complete")
    if str(ctx.effective_agent).casefold() == str(item.get("owner_agent") or "").casefold() and not is_active_participant(session, ctx.effective_agent):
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
    event_id = _evidence(root, item["session_id"], ctx.effective_agent, f"assignment.complete {assignment_ref} evidence={evidence}")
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
            return _error(
                "ASN_NOT_OPEN",
                "assignment must belong to this session and owner",
                missing_step="assignment.accept",
                next_command=f"assignment.accept(assignment_ref='{assignment_id}')",
            )
        if item.get("status") != "open" or item.get("owner_run"):
            return _error(
                "ASN_NOT_OPEN",
                f"assignment status is {item.get('status')}, expected open",
                missing_step="assignment.accept",
                next_command=f"assignment.accept(assignment_ref='{assignment_id}')",
            )
    caps = capabilities if isinstance(capabilities, list) else [c.strip() for c in str(capabilities or "").split(",") if c.strip()]
    item, applied = coordination_store.create_run(
        root, identity_id=identity_id, session_id=session_ref, room_id=room_id, role=role,
        assignment_id=assignment_id, adapter=adapter.strip() or "handoff", scope=scope.strip(),
        context_ref=context_ref.strip(), capabilities=caps, created_by=ctx.effective_agent,
        operation_ref=operation_ref,
    )
    event_id = _evidence(root, session_ref, ctx.effective_agent, f"run.create {item['run_id']} identity={identity_id} assignment={assignment_id or '-'} applied={applied}", kind="run") if applied else ""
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
            return _error(
                "ASN_NOT_OPEN",
                f"assignment {aid} must be open without owner_run",
                missing_step="assignment.accept",
                next_command=f"assignment.accept(assignment_ref='{aid}')",
            )
        if item.get("session_id") != run.get("session_id") or str(item.get("owner_agent") or "").casefold() != str(run.get("identity_id") or "").casefold():
            return _error(
                "ASN_NOT_OPEN",
                "assignment must match RUN session and identity",
                missing_step="assignment.accept",
                next_command=f"assignment.accept(assignment_ref='{aid}')",
            )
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
    event_id = _evidence(root, updated["session_id"], ctx.effective_agent, f"run.activate {run_id} lease={lease_until} parallel={allow_parallel}", kind="run")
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
        _evidence(root, run["session_id"], ctx.effective_agent, f"run.stale {run_id} lease_expired", kind="run")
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
    event_id = _evidence(root, run["session_id"], ctx.effective_agent, f"run.heartbeat {run_id} lease={lease_until}", kind="run")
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
    event_id = _evidence(root, run["session_id"], ctx.effective_agent, f"run.pause {run_id} reason={reason or '-'}", kind="run")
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
            return _error(
                "ASN_NOT_OPEN",
                f"assignment {aid} must be open without owner_run",
                missing_step="assignment.accept",
                next_command=f"assignment.accept(assignment_ref='{aid}')",
            )
        if item.get("session_id") != run.get("session_id") or str(item.get("owner_agent") or "").casefold() != str(run.get("identity_id") or "").casefold():
            return _error(
                "ASN_NOT_OPEN",
                "assignment must match RUN session and identity",
                missing_step="assignment.accept",
                next_command=f"assignment.accept(assignment_ref='{aid}')",
            )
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
    event_id = _evidence(root, run["session_id"], ctx.effective_agent, f"run.resume {run_id} lease={lease_until}", kind="run")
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
    event_id = _evidence(root, run["session_id"], ctx.effective_agent, f"run.close {run_id} evidence={evidence or '-'}", kind="run")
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
    event_id = _evidence(root, run["session_id"], ctx.effective_agent, f"run.release {run_id} evidence={evidence or '-'}", kind="run")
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
                return _error(
                    "ASN_NOT_OPEN",
                    "assignment is not compatible with RUN recovery",
                    missing_step="assignment.accept",
                    next_command=f"assignment.accept(assignment_ref='{aid}')",
                )
            if item.get("status") == "active" and item.get("owner_run") != run_id:
                return _error(
                    "ASN_NOT_OPEN",
                    "assignment is owned by another RUN",
                    missing_step="assignment.accept",
                    next_command=f"assignment.accept(assignment_ref='{aid}')",
                )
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
    event_id = _evidence(root, run["session_id"], ctx.effective_agent, f"run.recover {run_id} outcome={outcome} lease={lease_until or '-'}", kind="run")
    return CortexOUT.work("run.recover ok", run=_run_view(updated) if updated else updated, run_id=run_id, outcome=outcome, event_id=event_id)


def _run_read_auth(root: Path, run: dict[str, Any], ctx: PermissionContext) -> CortexOUT | None:
    if _is_gov(ctx) or ctx.role == "auditor":
        return None
    session = get_session(root, run.get("session_id") or "")
    if session is not None and is_active_participant(session, ctx.effective_agent):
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
    if _is_gov(ctx) or ctx.role == "auditor" or is_active_participant(session, ctx.effective_agent):
        return session, None
    return None, _error("NOT_AUTHORIZED", "not a member of this ROOM")


def _room_rules(room: dict[str, Any]) -> dict[str, Any]:
    rules: dict[str, Any] = {}
    for key, default in coordination_store.ROOM_RULE_DEFAULTS.items():
        raw = room.get(key, default)
        if raw in (None, ""):
            raw = default
        if key == "addressing":
            rules[key] = str(raw)
        else:
            try:
                rules[key] = int(raw)
            except (TypeError, ValueError):
                rules[key] = int(default)
    return rules


def _validated_room_rules(
    addressing: str | None = None,
    max_consecutive: int | None = None,
    max_hops: int | None = None,
    max_msgs_per_min: int | None = None,
    max_body_chars: int | None = None,
    quiet_after_s: int | None = None,
    max_total: int | None = None,
) -> tuple[dict[str, str] | None, CortexOUT | None]:
    rules = dict(coordination_store.ROOM_RULE_DEFAULTS)
    if addressing is not None:
        value = str(addressing).strip()
        if value not in ("mention_or_reply", "open"):
            return None, _error("INVALID_ARGS", "addressing must be mention_or_reply or open")
        rules["addressing"] = value
    bounds = (
        ("max_consecutive", max_consecutive, 1, 10),
        ("max_hops", max_hops, 1, 10),
        ("max_msgs_per_min", max_msgs_per_min, 1, 120),
        ("max_body_chars", max_body_chars, 50, 8000),
        ("quiet_after_s", quiet_after_s, 1, 3600),
        ("max_total", max_total, 1, 1000),
    )
    for name, supplied, low, high in bounds:
        if supplied is None:
            continue
        try:
            value = int(supplied)
        except (TypeError, ValueError):
            return None, _error("INVALID_ARGS", f"{name} must be an integer")
        if value < low or value > high:
            return None, _error("INVALID_ARGS", f"{name} must be between {low} and {high}")
        rules[name] = str(value)
    return rules, None


def _message_header(identity_id: str, session: dict[str, Any], scope: str) -> str:
    project = str(session.get("project") or "")
    return f"⬡ {identity_id} | {project} | {scope}"


def _message_view(
    message: dict[str, Any],
    session: dict[str, Any],
    by_seq: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    view: dict[str, Any] = {key: message.get(key) for key in coordination_store.MSG_FIELDS}
    view["seq"] = int(message.get("seq") or 0)
    view["reply_to"] = int(message.get("reply_to") or 0)
    view["mentions"] = list(message.get("mentions") or [])
    scope = str(message.get("scope") or session.get("scope") or "")
    view["scope"] = scope
    view["header"] = _message_header(str(message.get("identity_id") or ""), session, scope)
    parent = by_seq.get(view["reply_to"]) if view["reply_to"] else None
    if parent is not None:
        parent_scope = str(parent.get("scope") or session.get("scope") or "")
        view["reply_header"] = _message_header(str(parent.get("identity_id") or ""), session, parent_scope)
    else:
        view["reply_header"] = None
    return view


def _normalize_mentions(raw: str | list[str] | None, session: dict[str, Any]) -> tuple[list[str] | None, str | None]:
    if isinstance(raw, list):
        parts = [str(part).strip() for part in raw]
    else:
        parts = [part.strip() for part in str(raw or "").split(",")]
    active = {
        str(p.get("agent") or "").casefold(): str(p.get("agent") or "")
        for p in parse_participants(session)
        if p.get("status") == "active"
    }
    result: list[str] = []
    seen: set[str] = set()
    for part in parts:
        if not part:
            continue
        cf = part.casefold()
        if cf not in active:
            return None, f"mention {part!r} is not an active participant"
        canonical = active[cf]
        if canonical not in seen:
            seen.add(canonical)
            result.append(canonical)
    return result, None


def _effective_mediator(room: dict[str, Any], session: dict[str, Any]) -> tuple[str, str | None]:
    raw = str(room.get("mediator") or "").strip()
    if not raw or raw.casefold() in ("governor", "arquitecto"):
        return "authority", None
    for participant in parse_participants(session):
        if participant.get("status") != "active":
            continue
        agent = str(participant.get("agent") or "")
        if agent.casefold() == raw.casefold():
            return "member", agent
    return "invalid", None


def _is_mediator(room: dict[str, Any], session: dict[str, Any], ctx: PermissionContext) -> bool:
    if ctx.role == "governor":
        return True
    kind, identity = _effective_mediator(room, session)
    return kind == "member" and identity is not None and identity.casefold() == ctx.effective_agent.casefold()


def _handoff_by_mediator(room: dict[str, Any], session: dict[str, Any], message: dict[str, Any]) -> bool:
    kind, identity = _effective_mediator(room, session)
    sender = str(message.get("identity_id") or "").casefold()
    if kind == "member":
        return identity is not None and sender == identity.casefold()
    if kind == "authority":
        # Authority handoff was already admitted at send time to governor/Architect;
        # the stored handoff is the grant regardless of whether the governor also
        # appears as an active session participant.
        return bool(str(message.get("identity_id") or "").strip())
    return False


def _reply_depth(by_seq: dict[int, dict[str, Any]], reply_to: int) -> int | None:
    depth = 0
    current = reply_to
    seen: set[int] = set()
    while current:
        if current in seen:
            return None
        seen.add(current)
        parent = by_seq.get(current)
        if parent is None:
            return None
        depth += 1
        current = int(parent.get("reply_to") or 0)
    return depth


def room_create(
    session_ref: str,
    topic: str = "",
    conversation_mode: str = "collaborative",
    mediator: str = "",
    channel_ref: str = "",
    addressing: str | None = None,
    max_consecutive: int | None = None,
    max_hops: int | None = None,
    max_msgs_per_min: int | None = None,
    max_body_chars: int | None = None,
    quiet_after_s: int | None = None,
    max_total: int | None = None,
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
    rules, rules_err = _validated_room_rules(
        addressing=addressing,
        max_consecutive=max_consecutive,
        max_hops=max_hops,
        max_msgs_per_min=max_msgs_per_min,
        max_body_chars=max_body_chars,
        quiet_after_s=quiet_after_s,
        max_total=max_total,
    )
    if rules_err:
        return rules_err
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
        rules=rules,
        created_by=ctx.effective_agent,
    )
    view = dict(item)
    view["rules"] = _room_rules(item)
    view["message_count"] = 0
    event_id = _evidence(root, session_ref, ctx.effective_agent, f"room.create {item['room_id']} mode={conversation_mode} mediator={mediator or 'governor'}", kind="room")
    return CortexOUT.work("room.create ok", room=view, room_id=item["room_id"], event_id=event_id)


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
    view["rules"] = _room_rules(room)
    view["message_count"] = len(coordination_store.list_messages(root, room_ref))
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
        if not (_is_gov(ctx) or ctx.role == "auditor" or is_active_participant(session, ctx.effective_agent)):
            continue
        if state and room.get("state") != state:
            continue
        if mode and room.get("conversation_mode") != mode:
            continue
        view = dict(room)
        members = _room_live_participants(session)
        view["participants"] = members
        view["roles"] = _room_roles(members)
        view["rules"] = _room_rules(room)
        view["message_count"] = len(coordination_store.list_messages(root, str(room.get("room_id") or "")))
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
    event_id = _evidence(root, updated["session_id"], ctx.effective_agent, f"room.set_mode {room_ref} mode={conversation_mode} mediator={updated.get('mediator') or 'governor'} reason={reason}", kind="room")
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
    event_id = _evidence(root, updated["session_id"], ctx.effective_agent, f"room.close {room_ref} reason={reason or '-'}", kind="room")
    return CortexOUT.work("room.close ok", room=updated, room_id=room_ref, event_id=event_id)


def room_message_send(
    room_ref: str,
    body: str,
    client_msg_id: str = "",
    reply_to: int = 0,
    mentions: str | list[str] | None = "",
    kind: str = "message",
    run_id: str = "",
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return _error("NOT_FOUND", "no project initialized")
    ctx = ctx_for(root, ctx)
    if ctx.role == "auditor":
        return _error("ROLE_READ_ONLY", "auditor is read-only")
    try:
        body_text = coordination_store.normalize_message_body(body)
    except ValueError as exc:
        return _error("INVALID_ARGS", str(exc))
    if not body_text:
        return _error("INVALID_ARGS", "body is required")
    client_id = str(client_msg_id or "").strip()
    if not client_id or len(client_id) > 128:
        return _error("INVALID_ARGS", "client_msg_id must be non-empty and at most 128 characters")
    kind_s = str(kind or "message").strip()
    if kind_s not in ("message", "note", "handoff"):
        return _error("INVALID_ARGS", "kind must be message, note or handoff")
    try:
        reply_to_int = int(reply_to or 0)
    except (TypeError, ValueError):
        return _error("INVALID_ARGS", "reply_to must be an integer")
    if reply_to_int < 0:
        return _error("INVALID_ARGS", "reply_to must be non-negative")
    run_id_s = str(run_id or "").strip()

    outcome: dict[str, Any] = {}

    def fail(code: str, message: str) -> bool:
        outcome["error"] = (code, message)
        return False

    def mut(doc: dict[str, list[dict[str, Any]]]) -> bool:
        room = next((r for r in doc.get("rooms", []) if r.get("room_id") == room_ref), None)
        if room is None:
            return fail("ROOM_NOT_FOUND", f"room {room_ref!r} not found")
        if room.get("state") != "open":
            return fail("ROOM_CLOSED", f"room {room_ref!r} is {room.get('state')}")
        session = get_session(root, str(room.get("session_id") or ""))
        if session is None:
            return fail("SESSION_NOT_FOUND", "ROOM session not found")
        participants = parse_participants(session)
        participant = find_participant(participants, ctx.effective_agent)
        if ctx.role != "governor":
            if participant is None or participant.get("status") != "active":
                return fail("NOT_AUTHORIZED", "sender is not an active participant")
            p_role = str(participant.get("role") or "member")
            if p_role in ("auditor", "observer"):
                return fail("ROLE_READ_ONLY", f"participant role {p_role} is read-only")
            if p_role not in ("orchestrator", "member"):
                return fail("NOT_AUTHORIZED", f"participant role {p_role} cannot send messages")
        actor = (
            str(participant.get("agent"))
            if participant is not None and participant.get("status") == "active"
            else str(ctx.effective_agent or "")
        )
        rules = _room_rules(room)
        if len(body_text) > rules["max_body_chars"]:
            return fail("ROOM_BODY_TOO_LONG", f"body exceeds max_body_chars={rules['max_body_chars']}")
        mentions_list, mention_err = _normalize_mentions(mentions, session)
        if mention_err:
            return fail("PARTICIPANT_NOT_FOUND", mention_err)
        if mentions_list is None:  # defensive: _normalize_mentions always returns a list on success
            return fail("INVALID_ARGS", "mentions normalization failed")
        existing = next(
            (
                m for m in doc.get("messages", [])
                if m.get("room_id") == room_ref and m.get("client_msg_id") == client_id
            ),
            None,
        )
        if existing is not None:
            same = (
                str(existing.get("identity_id") or "").casefold() == actor.casefold()
                and str(existing.get("body") or "") == body_text
                and str(existing.get("kind") or "") == kind_s
                and list(existing.get("mentions") or []) == mentions_list
                and int(existing.get("reply_to") or 0) == reply_to_int
                and str(existing.get("run_id") or "") == run_id_s
            )
            if not same:
                return fail("ROOM_IDEMPOTENCY_CONFLICT", "client_msg_id already used with different payload")
            outcome["message"] = existing
            outcome["session"] = session
            outcome["deduped"] = True
            return False
        run: dict[str, Any] | None = None
        if ctx.role != "governor" or run_id_s:
            if not run_id_s:
                return fail("RUN_REQUIRED", "run_id is required for non-governor senders")
            run = next((r for r in doc.get("runs", []) if r.get("run_id") == run_id_s), None)
            if run is None:
                return fail("RUN_NOT_FOUND", f"run {run_id_s!r} not found")
            if run.get("status") != "active":
                return fail("RUN_INVALID_TRANSITION", f"RUN status {run.get('status')} is not active")
            if _lease_expired(run):
                return fail("RUN_LEASE_EXPIRED", f"RUN {run_id_s!r} lease expired")
            if str(run.get("identity_id") or "").casefold() != ctx.effective_agent.casefold():
                return fail("NOT_AUTHORIZED", "RUN identity does not match sender")
            if str(run.get("session_id") or "") != str(room.get("session_id") or "") or str(run.get("room_id") or "") != room_ref:
                return fail("RUN_ROOM_MISMATCH", "RUN session/ROOM does not match ROOM")
        room_messages = sorted(
            (m for m in doc.get("messages", []) if m.get("room_id") == room_ref),
            key=lambda m: int(m.get("seq") or 0),
        )
        by_seq = {int(m.get("seq") or 0): m for m in room_messages}
        mediator_ok = _is_mediator(room, session, ctx)
        if kind_s == "handoff":
            if not mediator_ok:
                return fail("ROOM_MEDIATED_DENIED", "handoff requires effective mediator or governor")
            if len(mentions_list) != 1 or mentions_list[0].casefold() == actor.casefold():
                return fail("ROOM_HANDOFF_TARGET_INVALID", "handoff requires exactly one distinct active recipient")
            if reply_to_int:
                return fail("ROOM_HANDOFF_TARGET_INVALID", "handoff cannot carry reply_to")
        if reply_to_int:
            parent = by_seq.get(reply_to_int)
            if parent is None:
                return fail("INVALID_ARGS", f"reply_to seq {reply_to_int} not found in ROOM")
            if str(parent.get("identity_id") or "").casefold() == actor.casefold():
                return fail("INVALID_ARGS", "cannot reply to own message")
            depth = _reply_depth(by_seq, reply_to_int)
            if depth is None or depth > rules["max_hops"]:
                return fail("ROOM_HOP_LIMIT", f"reply chain exceeds max_hops={rules['max_hops']}")
        if room.get("conversation_mode") == "mediated" and not mediator_ok:
            last = room_messages[-1] if room_messages else None
            granted = (
                last is not None
                and last.get("kind") == "handoff"
                and _handoff_by_mediator(room, session, last)
                and len(list(last.get("mentions") or [])) == 1
                and str(list(last.get("mentions") or [""])[0]).casefold() == actor.casefold()
                and int(last.get("seq") or 0) == reply_to_int
            )
            if not granted:
                return fail("ROOM_MEDIATED_DENIED", "mediated ROOM only allows mediator, governor or handoff reply")
        if (
            rules["addressing"] == "mention_or_reply"
            and not mentions_list
            and reply_to_int == 0
            and kind_s != "handoff"
            and room_messages
        ):
            return fail("ROOM_ADDRESSING_REQUIRED", "message needs mentions or reply_to unless first message")
        if room_messages:
            last = room_messages[-1]
            if str(last.get("identity_id") or "").casefold() == actor.casefold():
                consecutive = 0
                for message in reversed(room_messages):
                    if str(message.get("identity_id") or "").casefold() == actor.casefold():
                        consecutive += 1
                    else:
                        break
                if consecutive >= rules["max_consecutive"]:
                    return fail("ROOM_CONSECUTIVE_LIMIT", f"max_consecutive={rules['max_consecutive']} reached")
            now_ts = time.time()
            recent = [
                m for m in room_messages
                if now_ts - _parse_ts(str(m.get("ts") or "")) < 60
            ]
            if len(recent) >= rules["max_msgs_per_min"]:
                return fail("ROOM_RATE_LIMITED", f"max_msgs_per_min={rules['max_msgs_per_min']} reached")
            if len(room_messages) >= rules["max_total"]:
                return fail("ROOM_FULL", f"ROOM message limit {rules['max_total']} reached")
        seq = (max(by_seq) if by_seq else 0) + 1
        message_id = f"{room_ref}-{seq:04d}"
        scope = str((run or {}).get("scope") or session.get("scope") or "")
        message = {
            "message_id": message_id,
            "room_id": room_ref,
            "seq": seq,
            "ts": _now(),
            "identity_id": actor,
            "session_id": str(room.get("session_id") or ""),
            "run_id": run_id_s,
            "scope": scope,
            "kind": kind_s,
            "body": body_text,
            "mentions": mentions_list,
            "reply_to": reply_to_int,
            "client_msg_id": client_id,
        }
        doc.setdefault("messages", []).append(message)
        outcome["message"] = message
        outcome["session"] = session
        outcome["deduped"] = False
        return True

    coordination_store.mutate(root, mut)
    if outcome.get("error"):
        code, message = outcome["error"]
        return _error(code, message)
    message = outcome.get("message")
    session = outcome.get("session")
    if message is None or session is None:
        return _error("INTERNAL_ERROR", "message was not recorded")
    room_messages = coordination_store.list_messages(root, room_ref)
    by_seq = {int(m.get("seq") or 0): m for m in room_messages}
    view = _message_view(message, session, by_seq)
    return CortexOUT.work(
        "room.message_send ok",
        **view,
        deduped=bool(outcome.get("deduped")),
    )


def room_message_list(
    room_ref: str,
    since_seq: int = 0,
    limit: int = 50,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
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
    try:
        since_int = int(since_seq or 0)
        limit_int = int(limit if limit is not None else 50)
    except (TypeError, ValueError):
        return _error("INVALID_ARGS", "since_seq and limit must be integers")
    if since_int < 0:
        return _error("INVALID_ARGS", "since_seq must be non-negative")
    limit_int = max(1, min(100, limit_int))
    messages = coordination_store.list_messages(root, room_ref)
    by_seq = {int(m.get("seq") or 0): m for m in messages}
    filtered = [m for m in messages if int(m.get("seq") or 0) > since_int]
    selected = filtered[:limit_int]
    views = [_message_view(m, session or {}, by_seq) for m in selected]
    next_cursor = int(selected[-1].get("seq") or 0) if selected else since_int
    return CortexOUT.work(
        "room.message_list ok",
        messages=views,
        next_cursor=next_cursor,
        has_more=len(filtered) > len(selected),
        count=len(views),
        room_id=room_ref,
        state=str(room.get("state") or ""),
    )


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
    {"name": "assignment.create", "fn": assignment_create, "description": "Create a formal assignment in requested state for an active participant owner. Preconditions: owner is an active participant of the shared session; next step is assignment.accept(assignment_ref) by that owner to move requested->open. A RUN with assignment_id requires the assignment open (ASN_NOT_OPEN otherwise).", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "title": {"type": "string"}, "objective": {"type": "string"}, "owner_agent": {"type": "string"}, "scope": {"type": "string"}, "work_kind": {"type": "string"}, "operation_ref": {"type": "string"}, "path": {"type": "string"}}, "required": ["session_ref", "title", "objective", "owner_agent"]}},
    {"name": "assignment.read", "fn": assignment_read, "description": "Read one formal assignment.", "input_schema": {"type": "object", "properties": {"assignment_ref": {"type": "string"}, "path": {"type": "string"}}, "required": ["assignment_ref"]}},
    {"name": "assignment.list", "fn": assignment_list, "description": "List formal assignments with optional filters.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "status": {"type": "string"}, "owner_agent": {"type": "string"}, "path": {"type": "string"}}}},
    {"name": "assignment.accept", "fn": assignment_accept, "description": "Proposed owner accepts a requested assignment after active-membership and role validation (requested->open). Next step: run.create with assignment_id requires this open assignment; run.activate then binds it (active) when the RUN references assignment_id.", "input_schema": {"type": "object", "properties": {"assignment_ref": {"type": "string"}, "evidence": {"type": "string"}, "path": {"type": "string"}}, "required": ["assignment_ref"]}},
    {"name": "assignment.reject", "fn": assignment_reject, "description": "Proposed owner rejects a requested assignment with reason.", "input_schema": {"type": "object", "properties": {"assignment_ref": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["assignment_ref", "reason"]}},
    {"name": "assignment.cancel", "fn": assignment_cancel, "description": "Cancel a requested/open assignment by requester, owner, governor or Architect.", "input_schema": {"type": "object", "properties": {"assignment_ref": {"type": "string"}, "reason": {"type": "string"}, "authorization_ref": {"type": "string"}, "path": {"type": "string"}}, "required": ["assignment_ref", "reason"]}},
    {"name": "assignment.transfer", "fn": assignment_transfer, "description": "Propose transfer to another active participant; new owner must accept.", "input_schema": {"type": "object", "properties": {"assignment_ref": {"type": "string"}, "new_agent": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["assignment_ref", "new_agent"]}},
    {"name": "assignment.complete", "fn": assignment_complete, "description": "Complete an open/active assignment with required evidence by owner, governor or Architect.", "input_schema": {"type": "object", "properties": {"assignment_ref": {"type": "string"}, "evidence": {"type": "string"}, "path": {"type": "string"}}, "required": ["assignment_ref", "evidence"]}},
    {"name": "run.create", "fn": run_create, "description": "Create a logical RUN in requested state (not active) for an active shared-session participant; room_id empty until BLP-019. Precondition: if assignment_id is provided it must belong to this session/owner and be open without owner_run (ASN_NOT_OPEN otherwise with missing_step/next_command). Next step: run.activate(run_id) attaches lease and binds that assignment; a RUN without assignment_id may activate without ASN (unchanged behavior).", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "identity_id": {"type": "string"}, "role": {"type": "string", "default": "member"}, "assignment_id": {"type": "string"}, "adapter": {"type": "string"}, "scope": {"type": "string"}, "room_id": {"type": "string"}, "context_ref": {"type": "string"}, "capabilities": {"type": "string"}, "operation_ref": {"type": "string"}, "path": {"type": "string"}}, "required": ["session_ref", "identity_id"]}},
    {"name": "run.activate", "fn": run_activate, "description": "Activate a requested RUN (requested->active) with a lease/heartbeat; if the RUN references assignment_id, that assignment must be open without owner_run and match RUN session/identity (ASN_NOT_OPEN otherwise with missing_step/next_command) and is bound active; if assignment_id is empty the RUN activates without ASN (current behavior documented). Next step: run.heartbeat to renew lease.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "lease_seconds": {"type": "integer", "default": 900}, "allow_parallel": {"type": "boolean", "default": False}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["run_id"]}},
    {"name": "run.heartbeat", "fn": run_heartbeat, "description": "Renew the lease/heartbeat of an active RUN (precondition: run.activate done and status active); expired leases are marked stale and rejected (RUN_LEASE_EXPIRED).", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "lease_seconds": {"type": "integer", "default": 900}, "path": {"type": "string"}}, "required": ["run_id"]}},
    {"name": "run.pause", "fn": run_pause, "description": "Pause an active RUN: clears its lease and returns a bound active assignment to open.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["run_id"]}},
    {"name": "run.resume", "fn": run_resume, "description": "Resume a paused RUN with a new lease and rebind an open assignment of the same owner.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "lease_seconds": {"type": "integer", "default": 900}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["run_id"]}},
    {"name": "run.close", "fn": run_close, "description": "Close a RUN without marking the participant left; blocks on active/non-terminal assignments.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "evidence": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["run_id"]}},
    {"name": "run.release", "fn": run_release, "description": "Explicit governor/Architect release: close RUN, free lease, mark participant left after assignment resolution.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "evidence": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["run_id"]}},
    {"name": "run.recover", "fn": run_recover, "description": "Governor/Architect recovery of a stale or lease-expired RUN to active with new lease or lost.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "outcome": {"type": "string", "default": "active"}, "reason": {"type": "string"}, "lease_seconds": {"type": "integer", "default": 900}, "path": {"type": "string"}}, "required": ["run_id", "reason"]}},
    {"name": "run.read", "fn": run_read, "description": "Read one RUN with computed lease_expired/effective_status without mutating.", "input_schema": {"type": "object", "properties": {"run_id": {"type": "string"}, "path": {"type": "string"}}, "required": ["run_id"]}},
    {"name": "run.list", "fn": run_list, "description": "List RUNs with optional session/status/identity filters and computed lease status.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "status": {"type": "string"}, "identity_id": {"type": "string"}, "path": {"type": "string"}}}},
    {"name": "room.create", "fn": room_create, "description": "Create an open ROOM for a shared session with derived live membership, conversation mode and optional deterministic rules.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "topic": {"type": "string"}, "conversation_mode": {"type": "string", "default": "collaborative"}, "mediator": {"type": "string"}, "channel_ref": {"type": "string"}, "addressing": {"type": "string"}, "max_consecutive": {"type": "integer"}, "max_hops": {"type": "integer"}, "max_msgs_per_min": {"type": "integer"}, "max_body_chars": {"type": "integer"}, "quiet_after_s": {"type": "integer"}, "max_total": {"type": "integer"}, "path": {"type": "string"}}, "required": ["session_ref"]}},
    {"name": "room.read", "fn": room_read, "description": "Read a ROOM with participants derived live from SES, durable anchors, rules and message count.", "input_schema": {"type": "object", "properties": {"room_ref": {"type": "string"}, "path": {"type": "string"}}, "required": ["room_ref"]}},
    {"name": "room.list", "fn": room_list, "description": "List accessible ROOMs with optional session/state/mode filters, rules and message count.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string"}, "state": {"type": "string"}, "mode": {"type": "string"}, "path": {"type": "string"}}}},
    {"name": "room.set_mode", "fn": room_set_mode, "description": "Change collaborative|mediated mode and optional mediator (governor/Architect only) with reason.", "input_schema": {"type": "object", "properties": {"room_ref": {"type": "string"}, "conversation_mode": {"type": "string"}, "mediator": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["room_ref", "conversation_mode", "reason"]}},
    {"name": "room.close", "fn": room_close, "description": "Close an open ROOM preserving metadata, rules and transcript.", "input_schema": {"type": "object", "properties": {"room_ref": {"type": "string"}, "reason": {"type": "string"}, "path": {"type": "string"}}, "required": ["room_ref"]}},
    {"name": "room.message_send", "fn": room_message_send, "description": "Append a message to an open ROOM transcript with membership, RUN lease, idempotency and deterministic room rules.", "input_schema": {"type": "object", "properties": {"room_ref": {"type": "string"}, "body": {"type": "string"}, "client_msg_id": {"type": "string"}, "reply_to": {"type": "integer", "default": 0}, "mentions": {"type": "string", "default": ""}, "kind": {"type": "string", "default": "message"}, "run_id": {"type": "string", "default": ""}, "path": {"type": "string"}}, "required": ["room_ref", "body", "client_msg_id"]}},
    {"name": "room.message_list", "fn": room_message_list, "description": "List ordered ROOM transcript messages after a sequence cursor with membership-scoped read access.", "input_schema": {"type": "object", "properties": {"room_ref": {"type": "string"}, "since_seq": {"type": "integer", "default": 0}, "limit": {"type": "integer", "default": 50}, "path": {"type": "string"}}, "required": ["room_ref"]}},
    {"name": "adapter.list", "fn": adapter_list, "description": "List available coordination adapters with capabilities and restricted flag (read-only).", "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}}},
]
