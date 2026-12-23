"""Shared-session participant and formal assignment handlers (BLP-017)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import coordination_store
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


def _evidence(root: Path, session_ref: str, actor: str, payload: str) -> str:
    try:
        return record_pulse(
            root, task_id="-", kind="assignment", agent=actor,
            payload=payload, ses_ref=session_ref or None,
        )
    except Exception:
        return ""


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
    if not (ctx.role == "governor" or str(ctx.agent_id).casefold() in ("alfred", "arquitecto") or is_active_participant(session, ctx.agent_id)):
        return _error("NOT_AUTHORIZED", "requester must be a governor, Architect or active participant")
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
    if item.get("status") not in ("requested", "open"):
        return _error("ASSIGNMENT_INVALID_TRANSITION", f"cannot cancel from {item.get('status')}")
    allowed = (
        ctx.role == "governor"
        or str(ctx.agent_id).casefold() in ("alfred", "arquitecto")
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
        ctx.role == "governor"
        or str(ctx.agent_id).casefold() in ("alfred", "arquitecto")
        or str(ctx.agent_id).casefold() in (str(item.get("requested_by") or "").casefold(), str(item.get("owner_agent") or "").casefold())
    )
    if not allowed:
        return _error("NOT_AUTHORIZED", "not allowed to transfer assignment")
    if not agent_exists(root, new_agent) or not is_active_participant(session, new_agent):
        return _error("PARTICIPANT_NOT_FOUND", "new owner must be an active participant identity")
    new_p = participant_status(session, new_agent) or {}
    if new_p.get("role") == "auditor" and item.get("work_kind") == "mutate":
        return _error("ROLE_READ_ONLY", "auditor cannot receive mutating work")
    if item.get("status") not in ("requested", "open"):
        return _error("ASSIGNMENT_INVALID_TRANSITION", f"cannot transfer from {item.get('status')}")
    previous = item.get("owner_agent") or ""
    def mut(target: dict[str, Any]) -> None:
        target["owner_agent"] = new_agent
        target["transferred_from"] = previous
        target["status"] = "requested"
        target["reason"] = reason.strip()
        target["closed_at"] = ""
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
    if item.get("status") != "open":
        return _error("ASSIGNMENT_INVALID_TRANSITION", f"cannot complete from {item.get('status')}")
    allowed = (
        ctx.role == "governor"
        or str(ctx.agent_id).casefold() in ("alfred", "arquitecto")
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
    updated = coordination_store.update_assignment(root, assignment_ref, mut)
    if updated is None:
        return _error("ASSIGNMENT_NOT_FOUND", f"assignment {assignment_ref!r} not found")
    event_id = _evidence(root, item["session_id"], ctx.agent_id, f"assignment.complete {assignment_ref} evidence={evidence}")
    return CortexOUT.work("assignment.complete ok", assignment=updated, assignment_id=assignment_ref, event_id=event_id)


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
    {"name": "assignment.complete", "fn": assignment_complete, "description": "Complete an open assignment with required evidence by owner, governor or Architect.", "input_schema": {"type": "object", "properties": {"assignment_ref": {"type": "string"}, "evidence": {"type": "string"}, "path": {"type": "string"}}, "required": ["assignment_ref", "evidence"]}},
]
