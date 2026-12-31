"""cortex.checkpoint handler (BLP-014 / CYCLE-05).

Persists the agent's working state (WRK:current) as a single CORTEX
line in the brain's ACTIVE_CONTEXT section.  session.bootstrap reads it
back so the agent can resume exactly where it left off between turns.

Format:  WRK:current{fcs:, obj:, tasks:, state:, last_turn:}
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ...constants import ARQUX_DIR, BRAIN_CORTEX
from ...core.state import find_workspace_root
from ...core.state._crud import crud_section_id_for_title
from ...core.timeutil import now_iso as _now_iso
from ...cortex_out import CortexOUT
from ...execution import authoritative_execution_key
from ...permissions import PermissionContext
from ...pulse import record_pulse
from ...state import crud_read, crud_update, find_project_root

_KEY_COLON_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\s*:")


def _resolve_active_root(path: str | None) -> Path | None:
    """Resolution order (T-023): explicit path > session context > cwd walk.

    Without this, omitting ``path`` resolves to the SERVER process cwd and
    the checkpoint silently lands in an unrelated project brain (issue
    2026-09-29, defect B).  The session context file (``context.cortex``,
    written by ``session.context.set``) is the authoritative pointer for
    "the project the current work belongs to".
    """
    if path:
        return find_project_root(start=path)
    ws_root = find_workspace_root()
    if ws_root is not None:
        from ...core.state._project import _context_candidates

        # The per-execution pointer wins: the shared context.cortex slot can be
        # overwritten by another client, and this checkpoint would land in the
        # wrong brain (2026-10-28, ARQUX -> Manhattan).
        for ctx_path in _context_candidates(ws_root):
            if not ctx_path.exists():
                continue
            m = re.search(r'project_root[=:]"([^"]*)"', ctx_path.read_text(encoding="utf-8"))
            if not m:
                continue
            cand = Path(m.group(1)) / ARQUX_DIR
            if (cand / BRAIN_CORTEX).exists():
                return cand
    return find_project_root(start=None)


def _resolve_writer_identity(
    root: Path, ctx: PermissionContext | None
) -> tuple[str, str]:
    """Return ``(agent, ses)`` for the call that is writing the checkpoint.

    BLP-006: the identity was already known (``agent``) and thrown away; the
    session was never resolved. A shared working-memory slot that cannot say
    who wrote it lets one session silently inherit another's state — so both
    are resolved here and persisted with the value.

    ``ses`` is ``""`` when no session is resolvable. That is an honest
    "not attributable", never a guess: ``current_session_ref`` is designed to
    return "" rather than invent a membership.
    """
    from ...execution import authoritative_execution_key
    from ...session_identity import current_session_ref

    agent = (ctx or PermissionContext.from_env()).effective_agent
    execution = (ctx.execution_key if ctx else None) or authoritative_execution_key()
    try:
        ses = current_session_ref(root, execution) or ""
    except Exception:  # noqa: BLE001 - identity must never block a checkpoint
        ses = ""
    return agent, ses


def _verify_written(
    brain_path: Path, ac_section: str, agent: str, ses: str, updated: str
) -> bool:
    """True when the stored ``WRK:current`` carries this call's authorship.

    BLP-006: ``ok`` from the writer is a claim about intent. Reading the entry
    back is the only evidence that the state on disk belongs to this call and
    not to whatever wrote before it.
    """
    try:
        stored = crud_read(brain_path, f"{ac_section}/WRK:current")
    except Exception:  # noqa: BLE001 - an unreadable entry is not verified
        return False
    entries = stored.get("entries") or []
    if not entries:
        return False
    value = entries[0].get("value")
    if not isinstance(value, dict):
        return False
    stored_agent = str(value.get("agent", "") or "")
    stored_ses = str(value.get("ses", "") or "")
    stored_updated = str(value.get("updated", "") or "")
    if stored_agent != agent:
        return False
    # When a session is known on both sides they must match; when none is
    # resolvable, "" == "" is the honest comparison (no invented identity).
    if stored_ses != ses:
        return False
    return stored_updated == updated


def checkpoint_handler(
    content: str,
    *,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Persist WRK:current in the brain's ACTIVE_CONTEXT section.

    Accepts ``content`` as a CORTEX entry string:
        fcs:..., obj:..., tasks:..., state:..., last_turn:...
    or a raw CORTEX line:
        WRK:current{fcs:..., obj:..., tasks:..., state:..., last_turn:...}

    If the brain has an existing WRK:current entry it is replaced
    (cortex.patch semantics — single-line replacement).  If it does
    not exist a new entry is created.
    """
    root = _resolve_active_root(path)
    if root is None:
        return CortexOUT.error(
            "no active project: pass path explicitly (T-023)", code="NOT_FOUND"
        )

    brain_path = root / "brain.cortex"
    if not brain_path.exists():
        return CortexOUT.error("brain.cortex not found", code="NOT_FOUND")

    agent = (ctx or PermissionContext.from_env()).effective_agent

    # Normalise content — accept both raw WRK:current{...} and key:value
    body = content.strip()
    if body.startswith("WRK:current{"):
        body = body[len("WRK:current{"):]
        if body.endswith("}"):
            body = body[:-1]
    body = body.strip()

    # E-2072: an empty checkpoint overwrote WRK:current with blank
    # fcs/obj/tasks/state and silently erased the working memory
    # (six events on 2026-11-01, E_0108-E_0113).
    if not body:
        return CortexOUT.error(
            "checkpoint content is empty — refusing to overwrite WRK:current",
            code="INVALID_ARGS",
        )

    # Parse key:value pairs — ',' or newline separators only, ignoring
    # separators inside [...] list values (a closing ']' also ends the
    # value: the next key: starts a new entry).
    # ';' is NOT a separator: values may legitimately contain it;
    # glued keys are caught by the hint below instead.
    parts: dict[str, str] = {}
    try:
        entries = _split_entries(body)
    except ValueError as exc:
        return CortexOUT.error(str(exc), code="INVALID_ARGS")
    for pair in entries:
        pair = pair.strip()
        if not pair:
            continue
        if ":" not in pair:
            # A top-level comma split a value that was not quoted: silently
            # dropping the remainder wrote a truncated field with ok+verified
            # (issue 2026-12-11, Mesa_de_entrada_AI). Reject explicitly.
            return CortexOUT.error(
                "unquoted separator in checkpoint content — a value contains a "
                f"comma not wrapped in double quotes (fragment: {pair[:80]!r}). "
                "Quote every value with commas, e.g. tasks:\"...\"; refusing to "
                "write a truncated value",
                code="INVALID_ARGS",
            )
        k, _, v = pair.partition(":")
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in ('"', "'"):
            v = v[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        parts[k.strip()] = v.strip()

    # Detect glued known keys left inside values (e.g. wrong separator).
    # E-2072: unparsed keys are a hard error now — writing them would
    # either drop real state or corrupt values.
    glued = [
        k for k in ("fcs", "obj", "tasks", "state", "last_turn")
        if k not in parts and re.search(rf"\b{k}\s*:", body)
    ]
    if glued:
        return CortexOUT.error(
            f"unparsed key(s) {glued} — expected format "
            "fcs:...,obj:...,tasks:...,state:... (separators: ',' or newline; "
            "';' is kept inside the value, not treated as a separator)",
            code="INVALID_ARGS",
        )
    # A fragment that splits with a ':' but is not a known checkpoint key is
    # the same truncation in disguise (an unquoted "luego: probar" inside a
    # value). Known extras (agent/blp/cycle/...) stay accepted; anything else
    # is rejected explicitly instead of silently dropped.
    allowed_keys = {
        "fcs", "obj", "tasks", "state", "last_turn",
        "blp", "cycle", "agent", "phase", "blocked", "survive",
        "current", "updated", "event", "ses",
    }
    unknown = sorted(k for k in parts if k not in allowed_keys)
    if unknown:
        return CortexOUT.error(
            f"unrecognized key(s) {unknown} — a value likely contains an "
            "unquoted comma; wrap every value with commas in double quotes "
            '(e.g. tasks:"...")',
            code="INVALID_ARGS",
        )

    # A checkpoint written from prose carries no working memory. Accepting it
    # kept the PREVIOUS fcs/obj, signed the entry with the new session and
    # reported verified=true — silent corruption (issue 2026-12-09, SES034).
    recognized = [k for k in ("fcs", "obj", "tasks", "state", "last_turn") if k in parts]
    if not recognized:
        return CortexOUT.error(
            "content has none of the recognized keys (fcs, obj, tasks, state, "
            "last_turn) — refusing to write prose over WRK:current",
            code="INVALID_ARGS",
            received=sorted(parts)[:10],
        )

    # GRADIENT-12: WRK:current lives in ACTIVE_CONTEXT — resolve by title,
    # not a hard-coded slot ($9 legacy / $7 canon).
    ac_section = crud_section_id_for_title(brain_path, "ACTIVE_CONTEXT", fallback="$7")

    # E-2072: merge with the existing WRK:current — keys absent from the
    # input keep their current values instead of being wiped.
    existing_values: dict = {}
    try:
        existing = crud_read(brain_path, f"{ac_section}/WRK:current")
        if existing.get("entries"):
            ev = existing["entries"][0].get("value")
            if isinstance(ev, dict):
                existing_values = ev
    except Exception:
        existing_values = {}

    fcs = parts.get("fcs") or str(existing_values.get("fcs", ""))
    obj = parts.get("obj") or str(existing_values.get("obj", ""))
    tasks = parts.get("tasks") or str(existing_values.get("tasks", ""))
    state = parts.get("state") or str(existing_values.get("state", "")) or "active"

    # A checkpoint must leave a usable working memory behind: without a
    # focus and an objective the next bootstrap resumes from nothing.
    if not fcs.strip() or not obj.strip():
        return CortexOUT.error(
            "checkpoint requires non-empty fcs and obj — an empty WRK:current "
            "erases the agent's working memory",
            code="INVALID_ARGS",
        )

    now = _now_iso()
    # BLP-006: sign the entry. The identity is known here; discarding it is
    # what let one session inherit another's working memory.
    writer_agent, writer_ses = _resolve_writer_identity(root, ctx)
    previous_owner = str(existing_values.get("ses", "") or "")
    previous_updated = str(existing_values.get("updated", "") or "")
    displaced = bool(previous_owner) and previous_owner != writer_ses

    value = {
        "fcs": fcs,
        "obj": obj,
        "tasks": tasks,
        "state": state,
        "last_turn": now,
        # A checkpoint IS the current event. Leaving these three from the last
        # lifecycle handler made one entry show two focuses and two dates
        # (issue 2026-10-28, EXPERTA).
        "event": "cortex.checkpoint",
        "updated": now,
        "current": _summary(fcs),
        "agent": writer_agent,
        "ses": writer_ses,
    }

    # Try crud_update first (if entry exists), fall back to crud_add-like write
    write_error = ""
    try:
        existing = crud_read(brain_path, f"{ac_section}/WRK:current")
        if existing.get("entries"):
            crud_update(
                brain_path, f"{ac_section}/WRK:current",
                set_={
                    "fcs": value["fcs"], "obj": value["obj"],
                    "tasks": value["tasks"], "state": value["state"],
                    "last_turn": now, "event": value["event"],
                    "updated": now, "current": value["current"],
                    "agent": writer_agent, "ses": writer_ses,
                },
                force=True,
            )
        else:
            # Write as raw CORTEX line
            _result = _write_wrk_entry(brain_path, value, ac_section)
            write_error = str((_result or {}).get("error", "") or "")
    except Exception:
        _result = _write_wrk_entry(brain_path, value, ac_section)
        write_error = str((_result or {}).get("error", "") or "")

    # BLP-006: prove the effect instead of trusting the write. A success flag
    # from the writer says intent; only a re-read shows the stored authorship.
    verified = _verify_written(brain_path, ac_section, writer_agent, writer_ses, now)
    if not verified:
        # Surface the writer's own reason when it had one: "not verified" alone
        # sends the caller hunting for a cause the writer already knew.
        return CortexOUT.error(
            "checkpoint write not verified: the stored WRK:current does not "
            "carry this call's authorship"
            + (f" (writer reported: {write_error})" if write_error else ""),
            code="WRK_NOT_VERIFIED",
            expected_agent=writer_agent,
            expected_ses=writer_ses,
            writer_error=write_error,
            brain=str(brain_path),
        )

    # Heartbeat: the checkpoint is the most frequent governed boundary, so it is
    # where an open session's last_activity is stamped. Without it the record
    # cannot say when the work was last alive (issue 2026-10-26, BLP-025).
    lifecycle: dict[str, Any] = {}
    try:
        from ...timelog_capture import observe

        lifecycle = observe(root, ctx, event="update", operation_ref="checkpoint",
                            activity="session")
    except Exception:
        pass

    # Record meta-event
    try:
        from ...session_identity import current_session_ref

        record_pulse(
            root, task_id="-",
            kind="checkpoint", agent=agent,
            payload=f"cortex.checkpoint ok fcs={value['fcs'][:40]} obj={value['obj'][:40]}",
            ses_ref=current_session_ref(
                root, (ctx.execution_key if ctx else None) or authoritative_execution_key()
            ) or None,
        )
    except Exception:
        pass

    from ...timelog_capture import unbound_warning

    warnings = [w for w in (unbound_warning(lifecycle, action="cortex.checkpoint"),) if w]
    fields = {
        "fcs": value["fcs"][:60],
        "obj": value["obj"][:60],
        "tasks": value["tasks"][:60],
        "state": value["state"],
        "brain": str(brain_path),
        "agent": writer_agent,
        "ses": writer_ses,
        "verified": True,
        "warnings": warnings,
    }
    # BLP-006: displace warn, do not forbid. Two legitimate sessions on one
    # project is a valid scenario; inheriting another session's state without
    # being told is not.
    if displaced:
        fields.update({
            "previous_owner": previous_owner,
            "previous_updated": previous_updated,
            "warning": (
                f"WRK:current belonged to session {previous_owner} "
                f"(updated {previous_updated}); it is now signed by {writer_ses or writer_agent}"
            ),
        })
    return CortexOUT.work("cortex.checkpoint ok", **fields)


def _split_entries(body: str) -> list[str]:
    """Split checkpoint body on top-level ','/'\n', respecting quotes and [...].

    A comma inside an unclosed '[' does not split; a closing ']' returns to
    depth 0 and the next ``key:`` starts a new entry even without a separator.
    A comma inside a quoted string never splits either: ``state:"a,b,c"`` is one
    value (issue 2026-10-28, EXPERTA — the field was silently truncated at the
    first comma and the handler still answered ok).

    Raises ``ValueError`` when a quoted string never closes: a truncated value
    must be reported, not written.
    """
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    in_str = False
    i = 0
    while i < len(body):
        c = body[i]
        if c in ('"', "'"):
            if not _is_escaped(body, i):
                in_str = not in_str
            buf.append(c)
            i += 1
        elif in_str:
            buf.append(c)
            i += 1
        elif c == "[":
            depth += 1
            buf.append(c)
            i += 1
        elif c == "]" and depth:
            depth -= 1
            buf.append(c)
            i += 1
            if depth == 0:
                j = i
                while j < len(body) and body[j].isspace():
                    j += 1
                if _KEY_COLON_RE.match(body, j):
                    parts.append("".join(buf))
                    buf = []
                    i = j
        elif c in ",\n" and depth == 0:
            parts.append("".join(buf))
            buf = []
            i += 1
        else:
            buf.append(c)
            i += 1
    if in_str:
        raise ValueError("unterminated quoted value in checkpoint content")
    if buf:
        parts.append("".join(buf))
    return parts


def _is_escaped(text: str, pos: int) -> bool:
    """True when ``text[pos]`` is preceded by an odd number of backslashes."""
    backslashes = 0
    i = pos - 1
    while i >= 0 and text[i] == "\\":
        backslashes += 1
        i -= 1
    return backslashes % 2 == 1


def _summary(fcs: str, limit: int = 120) -> str:
    """The checkpoint's own one-line focus, derived from ``fcs``."""
    text = " ".join((fcs or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _write_wrk_entry(brain_path: Path, value: dict[str, str], ac_section: str = "$7") -> dict:
    """Write WRK:current via cortex.patch (CODEC-CORTEX).

    Returns the ``cortex_write`` result. BLP-006: the result used to be
    discarded, so a rejected write (schema validation, unparseable content)
    left the brain untouched while the caller believed it had written. The
    caller now inspects ``error`` and the post-write verifier confirms.
    """
    from ...formats import _escape_attr_string
    from ...state import cortex_write

    def _q(v: str) -> str:
        return '"' + _escape_attr_string(v) + '"'

    line = (
        # BLP-006 (H-01, Heimdall audit): this raw path is the third writer of
        # WRK:current. It was missing the fields the schema requires (phase,
        # blocked) AND the authorship — so cortex_write rejected it, the error
        # was discarded, and the handler reported a write that never happened.
        f"WRK:current{{phase:{_q('current')},blocked:{_q('no')},survive:{_q('work')},"
        f"fcs:{_q(value['fcs'])},obj:{_q(value['obj'])},"
        f"tasks:{_q(value['tasks'])},state:{_q(value['state'])},"
        f"last_turn:{_q(value['last_turn'])},"
        f"event:{_q(value.get('event', 'cortex.checkpoint'))},"
        f"updated:{_q(value.get('updated', value['last_turn']))},"
        f"current:{_q(value.get('current', ''))},"
        f"agent:{_q(value.get('agent', ''))},"
        f"ses:{_q(value.get('ses', ''))}}}\n"
    )
    text = brain_path.read_text(encoding="utf-8")

    # Locate the ACTIVE_CONTEXT section by title — the slot legitimately
    # differs between layouts ($9 legacy, $7 GRADIENT-12). Never append a
    # phantom second ACTIVE_CONTEXT at a hard-coded id.
    ac_header = re.compile(rf"^{re.escape(ac_section)}\s*:\s*ACTIVE_CONTEXT\s*$", re.M)
    if ac_header.search(text) or "ACTIVE_CONTEXT" in text:
        # Replace existing WRK:current line
        lines = text.splitlines()
        new_lines = []
        replaced = False
        for ln in lines:
            if ln.strip().startswith("WRK:current"):
                new_lines.append(line.rstrip())
                replaced = True
            else:
                new_lines.append(ln)
        if not replaced:
            # BLP-006 (H-01): appending at the END of the file put the entry
            # outside ACTIVE_CONTEXT. Every reader resolves it by section, so
            # the write "succeeded" while being invisible — and the post-write
            # verifier then could not find it. Insert into the section instead.
            insert_at = None
            for idx, ln in enumerate(new_lines):
                if re.match(rf"^{re.escape(ac_section)}\s*:\s*ACTIVE_CONTEXT\s*$", ln):
                    insert_at = idx + 1
                    break
            if insert_at is None:
                # Section header not on its own line: place after the first
                # line that mentions ACTIVE_CONTEXT.
                for idx, ln in enumerate(new_lines):
                    if "ACTIVE_CONTEXT" in ln:
                        insert_at = idx + 1
                        break
            if insert_at is None:
                new_lines.extend(["", line.rstrip()])
            else:
                new_lines.insert(insert_at, line.rstrip())
        return cortex_write(path=str(brain_path), content="\n".join(new_lines) + "\n")
    return cortex_write(path=str(brain_path), content=text.rstrip() + f"\n\n{ac_section}: ACTIVE_CONTEXT\n\n{line}")


handler_schemas = [
    {
        "name": "cortex.checkpoint",
        "fn": checkpoint_handler,
        "description": (
            "Persist the agent's working state (WRK:current) as a single "
            "CORTEX line in brain.cortex ACTIVE_CONTEXT. session.bootstrap reads it "
            "back so the agent can resume where it left off. "
            "Accepts content as key:value pairs (fcs:,obj:,tasks:,state:)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "CORTEX content: fcs:...,obj:...,tasks:...,state:... or WRK:current{...}",
                },
                "path": {"type": "string", "description": "Path to project root."},
            },
            "required": ["content"],
        },
    },
]
