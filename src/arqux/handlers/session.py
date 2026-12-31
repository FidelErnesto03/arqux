"""`session` module — session handoff between agents (public facade).

Handlers:
    session.close           — generate a portable SES entry in brain SESSIONS
    session.resume          — read the last SES and restore context
    session.status          — read SES metadata without restoring full context
    session.context.set     — set the session context pointer (project + scope)
    session.context.get     — read the current context pointer
    session.bootstrap       — workspace/project bootstrap (BLP-008)
    session.handoff         — portable CORTEX handoff to another agent (BLP-010)
    session.pulse.compact   — consolidate a session's pulse trail
    session.pulse.gc        — sweep residual legacy brain-PULSE AUD entries

SES entries are stored in the brain's SESSIONS section (title-resolved)
with kind="session". Each SES is self-contained and < 2KB.

This module is the import surface only. The implementation lives in:

    session_ses.py        SES format + shared text primitives
    session_context.py    context pointer (context.get / context.set)
    session_lifecycle.py  close / resume / status / pulse wrappers
    session_facade.py     handle to this facade (patchable dependencies)
    session_bootstrap.py  session.bootstrap
    session_handoff.py    session.handoff

Every name that used to live here is re-exported, so ``from
arqux.handlers.session import <name>`` and ``from arqux.handlers import
session`` keep working unchanged.
"""

from __future__ import annotations

import logging

from ..constants import (  # noqa: F401
    ARQUX_DIR,
    BRAIN_CORTEX,
    META_BRAIN_CORTEX,
    is_name_component,
)
from ..cortex_out import CortexOUT  # noqa: F401
from ..execution import authoritative_execution_key  # noqa: F401
from ..loops import dispatch_pending_loops  # noqa: F401
from ..permissions import PermissionContext, register_context_getter  # noqa: F401
from ..pulse import read_pulse_from_brain, record_pulse  # noqa: F401
from ..session_identity import (  # noqa: F401
    close_session,
    current_session_ref,
    get_session,
    list_sessions,
    open_session,
    timelog_path,
)
from ..session_retention import retention as retention  # noqa: F401
from ..state import (  # noqa: F401
    find_project_root,
    find_project_root_with_source,
    find_workspace_root,
)
from .session_bootstrap import (  # noqa: F401
    _IDENTITY_ENTRY_RE,
    _IDENTITY_SUMMARY_CAP,
    _bootstrap_project,
    _bootstrap_workspace,
    _identity_reference,
    _identity_summary,
    _list_projects_from_meta,
    _record_bootstrap_pulse,
    _resolve_bootstrap_scope,
    bootstrap,
)
from .session_context import (  # noqa: F401
    _CONTEXT_GLOSSARY,
    CONTEXT_CORTEX,
    CONTEXTS_DIR,
    _authoritative_execution,
    _build_context_header,
    _context_document,
    _context_file,
    _context_set_result,
    _execution_slug,
    _is_project_root,
    _open_or_attach_session,
    _pending_autonomous_loop,
    _resolve_context_identity,
    _resolve_project_from_meta_brain,
    _write_context,
    _write_context_state,
    context_get,
    context_set,
)
from .session_handoff import handoff  # noqa: F401
from .session_lifecycle import (  # noqa: F401
    _alternatives,
    _read_session,
    _selected_by,
    checkpoint_context,
    close,
    compact_context,
    pulse_compact,
    pulse_gc,
    resume,
    status,
)
from .session_ses import (  # noqa: F401
    SES_TEMPLATE,
    _build_ses,
    _escape_ses_value,
    _parse_csv,
    _parse_ses,
)

logger = logging.getLogger(__name__)

handler_schemas = [
    {"name": "session.close", "fn": close, "description": "Close the session bound to this execution (or the explicit session_ref) and write its portable summary to brain SESSIONS. Never closes the newest session of the project when it belongs to another execution.", "input_schema": {"type": "object", "properties": {"summary": {"type": "string", "description": "Short human-readable summary of what was accomplished."}, "blps": {"type": "string", "description": "Comma-separated active blueprint IDs (e.g. BLP-006,BLP-007)."}, "tasks": {"type": "string", "description": "Comma-separated pending task IDs."}, "decisions": {"type": "string", "description": "Comma-separated key decisions made."}, "gaps": {"type": "string", "description": "Comma-separated detected gaps or pending items."}, "session_ref": {"type": "string", "description": "Explicit SESxxx to close. Defaults to this execution's session."}, "orphan": {"type": "boolean", "default": False, "description": "Record summary as a session_orphan PULSE event when this execution never bound a session (work evidence without a session to close)."}, "path": {"type": "string", "description": "Path to project root. Defaults to cwd."}}, "required": ["summary"]}},
    {"name": "session.resume", "fn": resume, "description": "Restore the context of a session. Read-only: selects by explicit session_ref, else the session bound to this execution, else rejects an ambiguous choice instead of taking the newest session. Brains without real session identity keep the legacy PULSE selection.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string", "description": "Explicit SESxxx reference."}, "path": {"type": "string", "description": "Path to project root. Defaults to cwd."}}}},
    {"name": "session.status", "fn": status, "description": "Read session metadata without restoring full context. Read-only, same selection rules as session.resume.", "input_schema": {"type": "object", "properties": {"session_ref": {"type": "string", "description": "Explicit SESxxx reference."}, "path": {"type": "string", "description": "Path to project root. Defaults to cwd."}}}},
    {"name": "session.context.set", "fn": context_set, "description": "Set the current session context pointer (project + scope + optional BLP) and open or re-attach the real session bound to this execution. Validates project exists and returns the formatted header. Several open sessions per project are allowed, one per execution/harness; reattaching an open session owned by another identity requires takeover=true.", "input_schema": {"type": "object", "properties": {"project": {"type": "string", "description": "Project name (e.g. ARQUX)"}, "scope": {"type": "string", "description": "Scope within project (e.g. CYCLE-01)"}, "blp": {"type": "string", "description": "Optional active BLP ID (e.g. BLP-014)"}, "intent": {"type": "string", "enum": ["new", "resumed"], "default": "new", "description": "'new' opens or recovers this execution's session; 'resumed' re-attaches session_ref without changing its id or original start."}, "session_ref": {"type": "string", "description": "Explicit SESxxx reference; required when intent='resumed'."}, "takeover": {"type": "boolean", "default": False, "description": "Explicit Architect authorization to reattach an open session owned by another identity (SESSION_OWNED_BY_OTHER otherwise)."}, "path": {"type": "string", "description": "Path to workspace root. Defaults to cwd."}}, "required": ["project", "scope"]}},
    {"name": "session.context.get", "fn": context_get, "description": "Read the current context pointer and return the formatted header.", "input_schema": {"type": "object", "properties": {"path": {"type": "string", "description": "Path to workspace root. Defaults to cwd."}}}},
    {"name": "session.bootstrap", "fn": bootstrap, "description": "Bootstrap a session using the authenticated identity. An explicit agent_id must match the caller (BLP-002). Returns cortex_context (canal I) and hcortex_dashboard (canal E).", "input_schema": {"type": "object", "properties": {"path": {"type": "string", "description": "Starting path. Defaults to cwd."}, "agent_id": {"type": "string", "description": "Optional identity selector; must match the authenticated caller."}}}},
    {"name": "session.handoff", "fn": handoff, "description": "Serialize the current session context as CORTEX and write a handoff PULSE for the target agent (BLP-010 meta-handler). Supports dry_run mode.", "input_schema": {"type": "object", "properties": {"target_agent": {"type": "string", "description": "ID of the agent receiving the handoff."}, "content": {"type": "string", "description": "CORTEX content with keys target_agent, summary, blps, tasks."}, "dry_run": {"type": "boolean", "default": False}, "path": {"type": "string"}}, "required": ["target_agent"]}},
    {"name": "session.pulse.compact", "fn": pulse_compact, "description": "Compact pulse entries for a session. With ses_ref, selection is by membership: only that session's events are summarized and concurrent or legacy events are never reassigned by position. Writes a consolidated LNG lesson; canonical timelog events are append-only and are never pruned.", "input_schema": {"type": "object", "properties": {"session_id": {"type": "string"}, "ses_ref": {"type": "string", "description": "Select by session membership instead of position."}, "dry_run": {"type": "boolean", "default": False}, "path": {"type": "string"}}, "required": ["session_id"]}},
    {"name": "session.pulse.gc", "fn": pulse_gc, "description": "Explicit sweep of residual brain-PULSE entries (legacy compatibility only): prunes AUD entries outside the window — rank>PULSE_KEEP_COUNT(20) or age>PULSE_KEEP_DAYS(5) — into the rolling LNG:pulse_sweep archive. Canonical session-timelog $5 EVENTS are append-only and are never swept; the write path never sweeps.", "input_schema": {"type": "object", "properties": {"dry_run": {"type": "boolean", "default": False}, "path": {"type": "string"}}}},
    {"name": "session.retention", "fn": retention, "description": "Preview/apply governed archival of closed SES entries preserving attrs/timelog and high-water monotonicity; blocks on non-terminal coordination refs and never deletes timelogs.", "input_schema": {"type": "object", "properties": {"older_than_days": {"type": "integer"}, "session_refs": {"type": "string"}, "dry_run": {"type": "boolean", "default": True}, "confirm_hash": {"type": "string"}, "authorization_ref": {"type": "string"}, "path": {"type": "string"}}}},
]
