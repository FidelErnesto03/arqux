"""``session.handoff`` — portable CORTEX context for the receiving agent.

BLP-010 meta-handler. A pending handoff is state, not a file: it lives as
``HND:<target>`` in the brain ACTIVE_CONTEXT (GRADIENT-12 retired the
``handoffs/`` directory), so the receiver finds it on bootstrap.

``HND:<to>`` is a fixed address: a second handoff to the same agent updates the
existing entry instead of adding a twin under the same name, which would block
every later write with I002_DUPLICATE_IDEA_ADDRESS (AXM:silent_corruption). The
write is verified afterwards and reverted when it introduced new error
diagnostics — a brain that was already malformed does not make handoffs
impossible.
"""

from __future__ import annotations

import re
from collections import Counter
from contextlib import suppress

from ..constants import BRAIN_CORTEX, is_name_component
from ..cortex_out import CortexOUT
from ..execution import authoritative_execution_key
from ..permissions import PermissionContext
from ..pulse import record_pulse
from ..session_identity import current_session_ref
from ..state import find_project_root
from .session_ses import _escape_ses_value

# Trailing " (line N)" / " (line ?)" suffix on cortex_verify diagnostics.
_DIAG_LINE_RE = re.compile(r"\s*\(line[^)]*\)\s*$")


def _diagnostic_counts(diags: list[str]) -> Counter[str]:
    """Multiset of normalized error diagnostics for before/after diff.

    Input is already error-severity-only (``cortex_error_diagnostics``).
    Line numbers are stripped so a pre-existing diagnostic that moved
    lines is not a false positive, but the Counter keeps occurrences: a
    SECOND instance of a pre-existing message still counts as new
    (issue 2026-11-20 — the old set-based _error_codes masked exactly
    that, and its "[I" prefix filter hid codec I-code errors).
    """
    counts: Counter[str] = Counter()
    for d in diags:
        counts[_DIAG_LINE_RE.sub("", d.strip())] += 1
    return counts


def handoff(
    target_agent: str,
    *,
    content: str | None = None,
    dry_run: bool = False,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Serialize the current session context as CORTEX and write a handoff PULSE.

    BLP-010 meta-handler. Wraps:

    1. Read the current session context (identity, cycle, last pulse).
    2. Serialize it as a CORTEX string.
    3. Write a PULSE event for the outgoing session.
    4. Make the context accessible for the target agent (``HND:<target>``
       entry in the brain ACTIVE_CONTEXT).

    Args:
        target_agent: ID of the agent receiving the handoff.
        content: Optional CORTEX content with keys:
            ``target_agent, summary, blps, tasks``.
        dry_run: If True, report what would happen without writing.
        path: Path to project root.
        ctx: Permission context.
    """
    from ..cortex.parse_content import parse_content_entry

    # Merge content CORTEX.
    summary: str = ""
    blps: str = ""
    tasks: str = ""
    if content:
        parsed = parse_content_entry(content)
        if parsed:
            target_agent = parsed.get("target_agent", target_agent)
            summary = parsed.get("summary", "")
            blps = parsed.get("blps", "")
            tasks = parsed.get("tasks", "")

    if not target_agent:
        return CortexOUT.error("target_agent is required", code="INVALID_ARGS")
    if not is_name_component(target_agent):
        return CortexOUT.error(
            f"target_agent must be a single agent id (slug), got {target_agent!r} "
            "— it becomes the HND:<to> entry name in brain ACTIVE_CONTEXT",
            code="INVALID_ARGS",
        )

    root = find_project_root(start=path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    # Read current context.
    from ..state import read_brain
    try:
        fm, sections, raw = read_brain(root.parent)
    except Exception as exc:
        return CortexOUT.error(
            f"cannot read brain for handoff: {exc}", code="PARSE_ERROR"
        )
    project_name = fm.get("project", "") or root.parent.name
    # BLP-fix (T-004 / Heimdall audit): respect explicit ctx.agent_id;
    # never silently mask the active identity with the default fallback.
    # BLP-002: prefer the resolved active identity (effective_agent) over the
    # static transport actor so handoffs do not report stale provenance.
    handoff_ctx = ctx if ctx is not None else PermissionContext.from_env()
    agent_id = str(
        getattr(handoff_ctx, "effective_agent", "") or handoff_ctx.agent_id or ""
    ).strip()

    # Build CORTEX handoff payload — the same shape migrated handoffs carry:
    # executable sigil declarations + $0:format (I001/G010) + $19 metadata.
    handoff_lines = [
        "$0",
        "",
        'HOF:hof_contract{type:"attrs", weight:"M", focus:"value", '
        'fields:"value:any?", desc:"ArqUX HOF entry", open:true}',
        'ARQX:arqx_contract{type:"attrs", weight:"M", focus:"value", '
        'fields:"value:any?", desc:"ArqUX ARQX entry", open:true}',
        "$0:format{cortex:1.0, encoding:UTF-8}",
        "",
        "$1: HANDOFF",
        "",
        'HOF:handoff{'
        f'from:"{_escape_ses_value(agent_id)}", '
        f'to:"{_escape_ses_value(target_agent)}", '
        f'project:"{_escape_ses_value(project_name)}", '
        f'summary:"{_escape_ses_value(summary)}", '
        f'blps:"{_escape_ses_value(blps)}", '
        f'tasks:"{_escape_ses_value(tasks)}"'
        '}',
        "",
        "$19: ARQUX METADATA",
        "",
        f'ARQX:artifact{{level:0, name:"handoff-{target_agent}", usage:"state", kind:"native"}}',
        "",
    ]
    handoff_cortex = "\n".join(handoff_lines)

    if dry_run:
        return CortexOUT.work(
            f"session.handoff dry_run from={agent_id} to={target_agent}",
            target_agent=target_agent,
            from_agent=agent_id,
            dry_run=True,
            handoff_cortex=handoff_cortex,
        )

    # Canon (GRADIENT-12): a pending handoff is state, not a file — it lives
    # as HND:<to> in the brain's ACTIVE_CONTEXT. The handoffs/ directory is
    # retired; the receiver finds the entry on bootstrap.
    # I002: HND:<to> is a fixed address. A second handoff to the same agent
    # must UPDATE the pending entry, never add a second one under the same
    # name — a duplicate blocks every later write to the brain with
    # I002_DUPLICATE_IDEA_ADDRESS (AXM:silent_corruption).
    brain_path = root / BRAIN_CORTEX
    handoff_ref = ""
    from ..concurrency import reentrant_file_lock
    from ..core.state._crud import (
        cortex_error_diagnostics,
        crud_read,
        crud_section_id_for_title,
        crud_update,
    )
    from ..cortex.atomic import atomic_write_text
    from ..state import _now_iso, crud_add
    handoff_attrs = {
        "date": _now_iso(), "from": agent_id, "to": target_agent,
        "project": project_name, "summary": summary, "blps": blps,
        "tasks": tasks,
    }
    try:
        # Check-then-act under the brain sidecar lock: crud_* acquire the
        # same reentrant lock internally, so read→mutate→verify→rollback is
        # one critical section across processes. Without it two concurrent
        # handoffs to the same target both saw "no existing" and both
        # crud_add'ed — duplicate HND:<to> → I002/I006 (issue 2026-11-20).
        with reentrant_file_lock(brain_path.with_name(brain_path.name + ".lock")):
            ac = crud_section_id_for_title(brain_path, "ACTIVE_CONTEXT", fallback="$7")
            previous = (
                brain_path.read_text(encoding="utf-8")
                if brain_path.exists() else None
            )
            # AXM:silent_corruption — no ok before validating what was
            # written. Only NEW error diagnostics introduced by this write
            # abort and roll back: a brain that was already malformed before
            # the handoff must not make handoffs impossible. The diff runs
            # on error-severity diagnostics only — info/warning content
            # legitimately shifts and must not roll back a valid write.
            try:
                before_diags = (
                    cortex_error_diagnostics(brain_path)
                    if previous is not None else []
                )
            except Exception as exc:
                return CortexOUT.error(
                    f"brain failed verification before handoff write: {exc}",
                    code="PARSE_ERROR",
                )
            existing: dict | None = None
            with suppress(Exception):
                existing = crud_read(brain_path, f"{ac}/HND:{target_agent}")
            if existing and existing.get("entries"):
                write_result = crud_update(
                    brain_path, f"{ac}/HND:{target_agent}",
                    set_=handoff_attrs, force=True,
                )
            else:
                write_result = crud_add(
                    brain_path, ac, "HND", target_agent, handoff_attrs,
                    create_section=True, force=True,
                )
            # crud_* report an atomic-write failure as a dict, not an
            # exception — without this check a failed write returned ok
            # (AXM:silent_corruption).
            if isinstance(write_result, dict) and write_result.get("error"):
                return CortexOUT.error(
                    f"handoff write failed: {write_result['error']}",
                    code="WRITE_ERROR",
                )
            # The codec may RAISE (ParseError) on a malformed write instead
            # of reporting diagnostics — that branch must roll back too.
            try:
                after_diags = cortex_error_diagnostics(brain_path)
            except Exception as exc:
                if previous is not None:
                    atomic_write_text(
                        previous, str(brain_path), keep_backup=False
                    )
                return CortexOUT.error(
                    "handoff write left the brain unreadable; reverted",
                    code="WRITE_ERROR",
                    diagnostics=[f"cortex_error_diagnostics raised: {exc}"],
                )
            new_errors = _diagnostic_counts(after_diags) - _diagnostic_counts(
                before_diags
            )
            if new_errors:
                if previous is not None:
                    atomic_write_text(
                        previous, str(brain_path), keep_backup=False
                    )
                return CortexOUT.error(
                    "handoff write produced a malformed brain; reverted",
                    code="WRITE_ERROR",
                    diagnostics=sorted(new_errors),
                )
            handoff_ref = f"{ac}/HND:{target_agent}"
    except Exception as exc:
        return CortexOUT.error(f"handoff write failed: {exc}", code="WRITE_ERROR")

    # Write PULSE for outgoing session — telemetry never blocks the handoff.
    with suppress(Exception):
        record_pulse(
            root,
            task_id="-",
            kind="session_handoff",
            agent=agent_id,
            payload=f"[session.handoff] from={agent_id} to={target_agent} summary={summary[:60]}",
            ses_ref=current_session_ref(
                root, (ctx.execution_key if ctx else None) or authoritative_execution_key()
            ) or None,
        )

    return CortexOUT.work(
        f"session.handoff ok from={agent_id} to={target_agent}",
        target_agent=target_agent,
        from_agent=agent_id,
        handoff_ref=handoff_ref,
        dry_run=False,
    )
