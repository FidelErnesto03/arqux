"""identity.switch handler (BLP-011).

Hot identity switch as a single atomic MCP call:

1. Validate the target identity exists (project → workspace → packaged).
2. Hydrate the full behavioral contract (composes ``identity.get`` logic).
3. Register the handoff record + PULSE audit (composes ``session.handoff``).
4. Update the active session context (``context.cortex`` — agent field) and
   return the ready-to-use HCORTEX header.

The agent NEVER touches governance files directly: every mutation happens
inside this handler. On ``IDENTITY_NOT_FOUND`` the available identities are
returned as actionable guidance (discovery without globbing the filesystem).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ...constants import IDENTITIES_DIR, OUT_ERROR, ROLE_GOVERNOR
from ...core.state._project import _context_candidates
from ...cortex.parse_content import parse_content_entry
from ...cortex_out import CortexOUT
from ...execution import authoritative_execution_key
from ...permissions import PermissionContext, role_for_identity
from ...pulse import record_pulse
from ...session_identity import (
    current_session_ref,
    find_session_for_execution,
    get_session,
)
from ...session_identity import open_session as rebind
from ...state import find_workspace_root, find_write_project_root
from ..session import _context_document, _write_context, context_get, handoff
from .get import get_handler


def _available_identities(start: Path) -> list[str]:
    """Resolve the live identity list across the 3-level chain.

    Scans the same directories ``identity.get`` resolves: project,
    workspace, then packaged identities. Never hardcoded (BLP-011 §7).
    """
    found: set[str] = set()
    candidates: list[Path] = []

    project_arqux = find_write_project_root(start=start)
    if project_arqux is not None:
        candidates.append(project_arqux / "identities")

    workspace_arqux = find_workspace_root(start=start)
    if workspace_arqux is not None:
        candidates.append(workspace_arqux / "identities")

    candidates.append(IDENTITIES_DIR)

    for directory in candidates:
        if directory.is_dir():
            found.update(p.stem for p in directory.glob("*.cortex"))
    return sorted(found)


def _merge_switch_content(
    agent_id: str | None, content: str | None
) -> tuple[str | None, str, str, str]:
    """Merge content CORTEX into the switch params (parsed values win — BLP-010)."""
    summary = ""
    blps = ""
    tasks = ""
    if content:
        parsed = parse_content_entry(content)
        if parsed:
            agent_id = parsed.get("agent_id", agent_id)
            summary = parsed.get("summary", "")
            blps = parsed.get("blps", "")
            tasks = parsed.get("tasks", "")
    return agent_id, summary, blps, tasks


def _resolve_start_path(path: str | None) -> Path:
    """Resolve the starting path (E-2075).

    Without an explicit path, start from the active context pointer of this
    execution before falling back to the process cwd — a server launched
    outside the workspace must still resolve the project the session is
    bound to.
    """
    if path:
        return Path(path).resolve()
    return _context_start() or Path(os.getcwd()).resolve()


def _switch_dry_run_result(
    canonical: str,
    from_agent: str,
    has_context: bool,
    current: dict[str, Any],
    contract: str,
    contract_source: str,
    available: list[str],
) -> CortexOUT:
    """OUT-WORK for ``dry_run=True`` — validate and report, mutate nothing."""
    header = _build_header(canonical, current) if has_context else None
    return CortexOUT.work(
        f"identity.switch dry_run from={from_agent} to={canonical}",
        agent_id=canonical,
        from_agent=from_agent,
        header=header,
        contract=contract,
        contract_source=contract_source,
        available_identities=available,
        context_updated=False,
        dry_run=True,
    )


def _register_handoff(
    canonical: str,
    summary: str,
    blps: str,
    tasks: str,
    from_agent: str,
    current: dict[str, Any],
    start: Path,
    ctx: PermissionContext | None,
) -> tuple[dict[str, Any], CortexOUT | None]:
    """Step 3 — handoff record + PULSE audit (composed, not copied).

    E-2075 follow-up: when the switch starts from the workspace root the
    context pointer already names the project root; handing off to the
    workspace root fails with a bare NOT_FOUND (friction 2.5).

    Returns ``(handoff_out_fields, error)``; ``error`` aborts the switch.
    """
    handoff_root = current.get("project_root") or str(start)
    handoff_out = handoff(
        target_agent=canonical,
        content=(
            f'target_agent:{canonical},summary:"{summary or f"identity switch from {from_agent}"}",'
            f'blps:"{blps}",tasks:"{tasks}"'
        ),
        dry_run=False,
        path=str(handoff_root),
        ctx=ctx,
    )
    if handoff_out.profile == OUT_ERROR:
        return handoff_out.fields, CortexOUT.error(
            f"identity.switch could not record the handoff to "
            f"{handoff_root!r}: {handoff_out.to_text()}",
            code=handoff_out.fields.get("code", "HANDOFF_ERROR"),
            target_agent=canonical,
            handoff_root=str(handoff_root),
            remediation=(
                "pass path=<project root> or bind a session context "
                "(session.context_set) before switching identity"
            ),
        )
    return handoff_out.fields, None


def _publish_workspace_pointer(
    ws_root: Path, canonical: str, current: dict[str, Any]
) -> None:
    """Publish the shared ``WRK:last_touch`` pointer in meta-brain ACTIVE_CONTEXT.

    Canon (GRADIENT-12): the shared workspace pointer lives in meta-brain
    ACTIVE_CONTEXT — context.cortex is retired and must never be recreated
    here. ISSUE wrk-current-slot: the slot is last-write-wins telemetry
    (``WRK:last_touch``), never an "active context"; the legacy
    ``WRK:current`` entry is removed on write and survives only as a read
    fallback. Best effort: the per-execution context is already written.
    """
    try:
        from ..constants import META_BRAIN_CORTEX
        from ..core.state._crud import (
            crud_delete,
            crud_replace_attrs,
            crud_section_id_for_title,
        )
        from ..state import _now_iso, crud_add, crud_read
        meta_brain = ws_root / META_BRAIN_CORTEX
        if meta_brain.exists():
            ac = crud_section_id_for_title(meta_brain, "ACTIVE_CONTEXT", fallback="$7")
            wrk_attrs = {
                "name": "workspace", "agent": canonical,
                "project": current.get("project", ""),
                "scope": current.get("scope", ""),
                "blp": current.get("blp", ""),
                "ses": current.get("ses", ""),
                "project_root": current.get("project_root", ""),
                "updated": _now_iso(),
            }
            if crud_read(str(meta_brain), f"{ac}/WRK:last_touch").get("entries"):
                crud_replace_attrs(str(meta_brain), f"{ac}/WRK:last_touch", wrk_attrs, force=True)
            else:
                crud_add(str(meta_brain), ac, "WRK", "last_touch", wrk_attrs,
                         create_section=True, force=True)
            crud_delete(str(meta_brain), f"{ac}/WRK:current", force=True)
    except Exception:
        pass


def _rebind_open_session(
    canonical: str, current: dict[str, Any], execution: str
) -> bool:
    """Re-attach the caller's OPEN session to the new agent name.

    The session belongs to an execution, not to the workspace pointer.
    Rebinding it from the global pointer would hand another execution's
    session to this caller, so the caller must already be the one bound to
    it; otherwise membership is left untouched. Only an OPEN session is
    re-attached: a closed one belongs to a finished execution — switching
    identity must not reopen it, which would clear its ``closed`` fact and
    append an interval.
    """
    ses = current.get("ses", "")
    if not (ses and execution):
        return False
    project_root = Path(current.get("project_root", ""))
    existing = get_session(project_root, ses)
    if (existing is not None
            and existing.get("execution") == execution
            and existing.get("state") == "open"):
        rebind(
            project_root,
            agent=canonical,
            project=current.get("project", ""),
            execution=execution,
            scope=current.get("scope", ""),
            blp=current.get("blp", ""),
            intent="resumed",
            session_ref=ses,
        )
        return True
    return False


def _context_from_open_session(
    start: Path, ctx: PermissionContext | None
) -> dict[str, str] | None:
    """Rebuild the current context from the OPEN session bound to this execution.

    The per-execution context document is a cache; the session entry is the
    authority on membership. When the document is lost but the session is still
    open under this execution, the switch must not downgrade to limited
    coverage (issue 2026-12-01). A session bound to another execution is never
    borrowed — that case stays uncovered and is reported by the lifecycle.
    """
    project_root = find_write_project_root(start=start)
    if project_root is None:
        return None
    execution = (ctx.execution_key if ctx else None) or authoritative_execution_key()
    session = find_session_for_execution(project_root, execution, state="open")
    if session is None:
        return None
    return {
        "project": session.get("project", ""),
        "scope": session.get("scope", ""),
        "blp": session.get("blp", ""),
        "ses": session.get("session_id", ""),
        "project_root": str(project_root),
        "agent": session.get("agent", ""),
    }


def _apply_identity_context(
    canonical: str,
    current: dict[str, Any],
    has_context: bool,
    start: Path,
    from_agent: str,
    ctx: PermissionContext | None,
) -> tuple[tuple[bool, bool, bool], CortexOUT | None]:
    """Step 4 — update the active context (same store/format as context.set).

    Returns ``((context_updated, context_owned, session_rebound), error)``;
    a non-None ``error`` must be returned by the caller as-is.
    """
    if not has_context:
        # An execution with no context of its own updates nothing: the
        # workspace pointer belongs to whichever execution last bound it.
        return (False, False, False), None
    try:
        ws_root = find_workspace_root(start=start)
        if ws_root is None:
            return (False, False, False), CortexOUT.error(
                "workspace root unavailable for context update",
                code="CONTEXT_UNAVAILABLE",
            )
        execution = (ctx.execution_key if ctx else None) or authoritative_execution_key()
        owner_ses = current.get("ses", "")
        owner_root = current.get("project_root", "")
        owns_context = bool(execution) and _pointer_owned_by(
            Path(owner_root) if owner_root else None, owner_ses, execution
        )
        # CYCLE-14 / BLP-001: the session belongs to the execution, not to
        # the agent name. Switching identity preserves membership; only the
        # agent recorded inside the session entry changes.
        document = _context_document(
            agent=canonical,
            project=current.get("project", ""),
            scope=current.get("scope", ""),
            blp=current.get("blp", ""),
            ses=current.get("ses", ""),
            project_root=current.get("project_root", ""),
        )
        # Only an execution that owns the pointer may publish context. A
        # caller reading another execution's scope/session must not copy it
        # into its own record, and must not republish it as the workspace
        # pointer either: that would keep handing their work to whoever
        # switches identity next.
        if owns_context:
            _write_context(ws_root, execution, document)
            _publish_workspace_pointer(ws_root, canonical, current)
        session_rebound = _rebind_open_session(canonical, current, execution)
        return (True, owns_context, session_rebound), None
    except OSError as exc:
        # Handoff already persisted — report partial state honestly.
        return (False, False, False), CortexOUT.error(
            f"handoff registered but context update failed: {exc}",
            code="CONTEXT_WRITE_ERROR",
            agent_id=canonical,
            from_agent=from_agent,
            handoff_done=True,
        )


def _record_switch_pulse(
    start: Path,
    from_agent: str,
    canonical: str,
    context_updated: bool,
    ctx: PermissionContext | None,
) -> None:
    """PULSE: switch-specific audit event (handoff already logged its own)."""
    try:
        pulse_root = find_write_project_root(start=start)
        if pulse_root is not None:
            record_pulse(
                pulse_root,
                task_id="-",
                kind="identity_switch",
                agent=from_agent,
                payload=(
                    f"[identity.switch] from={from_agent} to={canonical} "
                    f"context_updated={context_updated}"
                ),
                ses_ref=(
                    current_session_ref(
                        pulse_root, (ctx.execution_key if ctx else None) or authoritative_execution_key()
                    ) or None
                ),
            )
    except Exception:  # noqa: BLE001
        pass


def _observe_switch_boundary(
    start: Path, from_agent: str, canonical: str, ctx: PermissionContext | None
) -> Any:
    """CYCLE-14 / BLP-003: a change of identity is an activity boundary on the
    execution's own session; it refreshes evidence, it does not open a block."""
    from ...timelog_capture import observe

    return observe(
        find_write_project_root(start=start) or start, ctx,
        event="boundary",
        operation_ref=f"identity-switch:{from_agent}->{canonical}",
        activity="identity-switch",
    )


def switch(
    agent_id: str | None = None,
    *,
    content: str | None = None,
    dry_run: bool = False,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Switch the active agent identity in one atomic call.

    Args:
        agent_id: Target identity (case-insensitive).
        content: Optional CORTEX content with keys ``agent_id, summary,
            blps, tasks`` — parsed values override params (BLP-010).
        dry_run: If True, validate and report without mutating anything
            (no handoff, no context, no PULSE).
        path: Starting path for resolving the workspace/project root.
        ctx: Permission context (origin agent for PULSE audit).

    Returns ``OUT-WORK`` with ``agent_id``, ``from_agent``, ``header``,
    ``contract`` (raw CORTEX, canal I), ``available_identities`` and the
    mutation report (``handoff_path``, ``context_updated``).
    """
    # Merge content CORTEX (parsed values win — BLP-010 pattern).
    agent_id, summary, blps, tasks = _merge_switch_content(agent_id, content)

    if not agent_id:
        return CortexOUT.error("agent_id is required", code="INVALID_ARGS")

    start = _resolve_start_path(path)
    available = _available_identities(start)
    canonical = agent_id.casefold()

    caller = ctx if ctx is not None else PermissionContext.from_env()
    caller_role = role_for_identity(caller.agent_id) or caller.role
    target_role = role_for_identity(canonical)
    if target_role == ROLE_GOVERNOR and caller_role != ROLE_GOVERNOR:
        return CortexOUT.error(
            "switching to a governor identity requires Architect authorization and an explicit elevation",
            code="PERMISSION_DENIED",
            missing_step="architect_authorization",
            next_command="request Architect authorization for identity elevation",
            manual_ref="handler.how_to(topic='identidad')",
        )

    # Step 1+2 — existence + contract hydration (read-only composition).
    ident = get_handler(agent_id=canonical, path=str(start), ctx=ctx)
    if ident.profile == OUT_ERROR:
        if ident.fields.get("code") in {"INVALID_INTEGRITY", "INVALID_BEHAVIOR"}:
            return ident
        return CortexOUT.error(
            f"identity not found for agent_id={agent_id!r}",
            code="IDENTITY_NOT_FOUND",
            agent_id=agent_id,
            available_identities=available,
        )
    contract = ident.fields.get("content", "")
    contract_source = ident.fields.get("source", "")

    # Read current session context (preserved across the switch).
    ctx_out = context_get(path=str(start), ctx=ctx)
    has_context = ctx_out.profile != OUT_ERROR
    current = ctx_out.fields if has_context else {}
    if not has_context:
        # The session is the authority on membership: a lost per-execution
        # document must not break a session still bound to this execution.
        recovered = _context_from_open_session(start, ctx)
        if recovered is not None:
            current = recovered
            has_context = True

    # BLP-002: from_agent is the previously ACTIVE identity (context pointer
    # or recovered open session), not the stale transport actor. Fall back to
    # the caller's effective/transport identity only when no context exists.
    from_agent = str(current.get("agent") or "").strip() or str(
        caller.effective_agent or caller.agent_id or ""
    ).strip()

    if dry_run:
        return _switch_dry_run_result(
            canonical, from_agent, has_context, current,
            contract, contract_source, available,
        )

    # In workspace STANDBY there is no project to receive a handoff.
    # Keep the conversational selection inside this live execution only.
    from .behavior import note_switch, owner
    from .behavior import summary as behavior_summary
    workspace = find_workspace_root(start=start)
    if (not has_context and workspace and start in (workspace, workspace.parent)
            and not (summary or blps or tasks)):
        from_agent = owner(start,caller)
        if not (caller.execution_key or authoritative_execution_key()):
            return CortexOUT.error("Unbound standby execution",code="SESSION_BINDING_REQUIRED")
        note_switch(start,caller,canonical,False)
        return CortexOUT.work("identity.switch standby", agent_id=canonical, from_agent=from_agent,
                              contract=contract, contract_source=contract_source,
                              available_identities=available, context_updated=False,
                              standby=True, handoff_path="", session_rebound=False, **behavior_summary(contract,limit=3,situation=str(summary or ""),path=str(start)))

    # Step 3 — handoff record + PULSE audit (composed, not copied).
    handoff_fields, handoff_error = _register_handoff(
        canonical, summary, blps, tasks, from_agent, current, start, ctx
    )
    if handoff_error is not None:
        return handoff_error

    # Step 4 — update active context (same store/format as context.set).
    context_state, context_error = _apply_identity_context(
        canonical, current, has_context, start, from_agent, ctx
    )
    if context_error is not None:
        return context_error
    context_updated, owns_context, session_rebound = context_state

    header = _build_header(canonical, current) if has_context else None

    note_switch(start, caller, canonical, has_context)
    _record_switch_pulse(start, from_agent, canonical, context_updated, ctx)
    lifecycle = _observe_switch_boundary(start, from_agent, canonical, ctx)
    from ...timelog_capture import unbound_warning

    warnings = [
        w
        for w in (unbound_warning(lifecycle, action="identity.switch"),)
        if w
    ]

    return CortexOUT.work(
        f"identity.switch ok from={from_agent} to={canonical}"
        + (f' header="{header}"' if header else ""),
        agent_id=canonical,
        from_agent=from_agent,
        header=header,
        contract=contract,
        contract_source=contract_source,
        available_identities=available,
        **behavior_summary(contract,limit=3,situation=str(summary or ""),path=str(start)),
        handoff_path=handoff_fields.get("handoff_ref")
        or handoff_fields.get("handoff_path", ""),
        context_updated=context_updated,
        context_owned=owns_context,
        session_rebound=session_rebound,
        lifecycle=lifecycle,
        warnings=warnings,
        dry_run=False,
    )


def _context_start() -> Path | None:
    """Project root from this execution's context pointer (E-2075).

    Mirrors ``checkpoint._resolve_active_root``: the per-execution pointer
    wins over the shared workspace pointer; both beat the process cwd.
    """
    import re

    ws_root = find_workspace_root()
    if ws_root is None:
        return None
    for ctx_path in _context_candidates(ws_root):
        if not ctx_path.exists():
            continue
        m = re.search(
            r'project_root[=:]"([^"]*)"',
            ctx_path.read_text(encoding="utf-8"),
        )
        if m and Path(m.group(1)).exists():
            return Path(m.group(1))
    return None


def _pointer_owned_by(project_root: Path | None, ses_ref: str, execution: str) -> bool:
    """Does the workspace context pointer describe *this* execution's session?"""
    if not execution or not project_root or not ses_ref:
        # No session recorded: nothing to steal, the pointer is workspace-wide.
        return True
    existing = get_session(project_root, ses_ref)
    return existing is not None and existing.get("execution") == execution


def _build_header(agent: str, current: dict[str, str]) -> str:
    """Build the HCORTEX header preserving project/scope/BLP."""
    header = (
        f"⬡ {agent}"
        f" | {current.get('project', '?')}"
        f" | {current.get('scope', '?')}"
    )
    if current.get("blp"):
        header += f" | {current['blp']}"
    return header
