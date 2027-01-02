"""Agent guidance in IDENTITY-CORTEX $6. No project, grant or new sigil.

Two boundaries: a tool argument can only propose; the MCP host reviews the
exact transition outside the tool arguments. The write compares the review
to a freshly-built plan under the same lock as other identity writers.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import secrets
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ... import config as runtime_config
from ...concurrency import reentrant_file_lock
from ...cortex.atomic import AtomicWriteError, approved_transition, atomic_write_text
from ...cortex_out import CortexOUT
from ...execution import authoritative_execution_key
from ...permissions import PermissionContext, PermissionDenied, apply_active_identity_role
from ...security import seal_cortex_text, verify_cortex
from ...state import find_project_root, find_workspace_root
from .edit import _sections, _validate_identity

# Standby (workspace, no open project) switches belong to one MCP execution.
# No workspace-wide context or project handoff is created by this selection.
_standby: dict[tuple[str, str, str], str] = {}
_PREFIX = "SKL:behavior_"
_KEY = re.compile(r"[a-z][a-z0-9_]{0,47}")
_ID = re.compile(r"[a-z0-9][a-z0-9_.-]{0,63}")
_FIELDS = re.compile(r'(\w+):("(?:[^"\\]|\\.)*")')


def _key(start: Path, ctx: PermissionContext) -> tuple[str, str, str] | None:
    execution = ctx.execution_key or authoritative_execution_key()
    ws = find_workspace_root(start=start)
    if execution and ws:
        return str(ws.resolve()), execution, ctx.agent_id.casefold()
    return None


def note_switch(start: Path, ctx: PermissionContext, agent: str, bound: bool) -> None:
    key = _key(start, ctx)
    if key:
        if bound:
            _standby.pop(key, None)
        else:
            _standby[key] = agent


def standby(start: Path, ctx: PermissionContext, *, clear: bool = False) -> str | None:
    if not _standby:
        return None
    key = _key(start, ctx)
    if not key:
        return None
    if clear:
        _standby.pop(key, None)
        return None
    return _standby.get(key)


def owner(start: Path, ctx: PermissionContext) -> str:
    key = _key(start, ctx)
    return (
        ctx.active_agent
        or (_standby.get(key) if key else None)
        or getattr(ctx, "artifact_id", None)
        or ctx.agent_id
    ).casefold()


class Invalid(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _check(ok: Any, code: str, message: str) -> None:
    if not ok:
        raise Invalid(code, message)


def _text(value: Any, size: int, label: str, required: bool = True) -> str:
    if value is None and not required:
        return ""
    _check(isinstance(value, str), "INVALID_ARGS", label)
    value = unicodedata.normalize("NFC", value.strip())
    _check(
        (value or not required)
        and len(value) <= size
        and all(c.isprintable() and c not in "{}" for c in value),
        "INVALID_ARGS",
        f"{label}: one plain line, max {size}, no braces or controls",
    )
    _check(
        not re.search(
            r"-----BEGIN .*PRIVATE KEY|/home/|\b(?:sk|ghp|gho|xox[baprs])-[\w-]{12,}", value
        ),
        "PRIVATE_DATA",
        "Remove sensitive content from agent guidance",
    )
    return value


def _encode(name: str, data: dict[str, str]) -> str:
    attrs = ", ".join(f"{k}:{json.dumps(v, ensure_ascii=False)}" for k, v in data.items())
    return f"{_PREFIX}{name}{{{attrs}}}"


def entries(content: str) -> dict[str, dict[str, str]]:
    """Only this reserved namespace in $6 contributes to active guidance."""
    result = {}
    for line in _sections(content).get("6", "").splitlines():
        if not line.startswith(_PREFIX):
            continue
        name, _, attrs = line[len(_PREFIX) :].partition("{")
        d = {k: json.loads(v) for k, v in _FIELDS.findall(attrs)}
        _check(
            _KEY.fullmatch(name)
            and name not in result
            and d.get("name") == "behavior_" + name
            and d.get("status") == "current"
            and d.get("body")
            and d.get("event")
            and _encode(name, d) == line,
            "INVALID_BEHAVIOR",
            "Invalid or duplicate guidance",
        )
        result[name] = d
    return result


def capacity(content, path=None):
    max_bytes = runtime_config.get("identity.max_bytes", path=path)
    max_lines = runtime_config.get("identity.max_lines", path=path)
    free = max_bytes - len(content.encode())
    lines = max_lines - len(content.splitlines())
    return {"bytes_free": free, "lines_free": lines, "capacity_warning": free < 800 or lines < 3}


def summary(content: str, limit: int | None = None, situation: str = "", path=None) -> dict[str, Any]:
    if "\n" + _PREFIX not in content:
        return {}
    if seal_cortex_text(content) != content:
        return {"behavior_error": "INVALID_INTEGRITY"}
    try:
        rows = list(entries(content).items())
    except ValueError:
        return {"behavior_error": "INVALID_BEHAVIOR"}
    from .reflection import ranked

    ordered = ranked(rows, situation)
    selected = ordered[:limit] if limit else ordered
    return {
        "guidance": [
            {
                "name": k,
                "lesson": v["body"],
                "when": v.get("when", ""),
                "exception": v.get("exception", ""),
                "event": v["event"],
            }
            for k, v in selected
        ],
        "guidance_total": len(rows),
        "guidance_index": [k for k, _ in ordered],
        "recall_hint": "Use identity.get(view=reflection, situation=...) for context and counterexamples",
        **capacity(content, path=path),
    }


def _digest(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


@dataclass(frozen=True)
class Plan:
    path: Path
    before: str
    after: str
    agent: str
    actor: str
    event: str
    execution: str
    action: str
    key: str
    message: str
    changes: str
    note: str
    resolved: str
    issued: str

    @property
    def fingerprint(self) -> str:
        return _digest(
            json.dumps(
                [
                    str(self.path),
                    self.before,
                    self.after,
                    self.message,
                    self.execution,
                    self.event,
                    self.changes,
                    self.note,
                    self.resolved,
                    self.issued,
                ],
                ensure_ascii=False,
            )
        )


def _plan(ctx: PermissionContext, args: dict, event: str, issued: str = "") -> Plan:
    start = Path(args.get("path") or ".").resolve()
    ws = find_workspace_root(start=start)
    _check(ws and not ws.is_symlink(), "WORKSPACE_REQUIRED", "Use a governed workspace")
    agent = owner(start, ctx)
    _check(
        _ID.fullmatch(agent) and str(args.get("agent_id") or "").casefold() == agent,
        "IDENTITY_MISMATCH",
        "Specify the active identity's exact id",
    )
    project = find_project_root(start=start)
    _check(
        not (project and (project / "identities" / f"{agent}.cortex").exists()),
        "IDENTITY_SHADOWED",
        "Project override conflicts with workspace identity",
    )
    target = ws / "identities" / f"{agent}.cortex"
    _check(
        target.is_file()
        and not target.is_symlink()
        and not target.parent.is_symlink()
        and target.resolve().parent == ws.resolve() / "identities",
        "IDENTITY_NOT_LOCAL",
        "A local, unambiguous workspace identity is required",
    )
    _check(
        all(not Path(str(target) + s).is_symlink() for s in (".lock", ".bak", ".bak.1")),
        "UNSAFE_PATH",
        "Unexpected linked identity sidecar",
    )
    before = target.read_text(encoding="utf-8")
    _check(
        not any(x.startswith(("# $SIGNATURE:", "# $SIGNER:")) for x in before.splitlines()),
        "SIGNED_IDENTITY",
        "A signed contract requires its authorized signing workflow",
    )
    _check(before == seal_cortex_text(before), "INVALID_INTEGRITY", "Check the identity seal first")
    sec = _sections(before)
    _check(
        not _validate_identity(before, path=str(ws))
        and re.search(rf"^IDN:{re.escape(agent)}\{{", sec.get("1", ""), re.M | re.I)
        and re.search(r'^ARQX:artifact\{[^}]*usage:\s*"identity"', sec["1"], re.M),
        "INVALID_IDENTITY",
        "Expected a conforming named identity, not a role profile",
    )
    identity_line = next(x for x in sec["1"].splitlines() if x.startswith("IDN:"))
    _check(
        re.search(r'\bstatus:\s*"current"', identity_line),
        "INACTIVE_IDENTITY",
        "Only an active agent can record agent guidance",
    )
    _check(
        args.get("kind") in (None, "behavioral") and not args.get("prevention"),
        "INVALID_ARGS",
        "For agentic learning use cause, when and exception",
    )
    from .reflection import _now, transition

    old = entries(before)
    _check(
        before.count("\n" + _PREFIX) == len(old),
        "INVALID_BEHAVIOR",
        "Reserved namespace outside $6",
    )
    issued = issued or _now().isoformat()
    updated, details, changes, note, resolved = transition(args, old, event, ws, agent, issued)
    action = "batch" if args.get("changes") else args.get("action", "add")
    key = args["name"]
    new = before
    for k, row in old.items():
        if updated.get(k) != row:
            new = new.replace(_encode(k, row) + "\n", "", 1)
    additions = [_encode(k, v) for k, v in updated.items() if v != old.get(k)]
    if additions:
        offset = re.search(r"(?m)^\$7:", new).start()
        new = new[:offset].rstrip("\n") + "\n" + "\n".join(additions) + "\n\n" + new[offset:]
    new = seal_cortex_text(new)
    max_bytes = runtime_config.get("identity.max_bytes", path=str(ws))
    max_lines = runtime_config.get("identity.max_lines", path=str(ws))
    _check(
        len(new.encode()) <= max_bytes and len(new.splitlines()) <= max_lines,
        "CAPACITY_REACHED",
        "Review identity.get(view=reflection). Consolidate related sources or retire a criterion before adding.",
    )
    _check(
        not _validate_identity(new, path=str(ws))
        and entries(new) == updated
        and all(_sections(new)[s] == v for s, v in sec.items() if s != "6"),
        "INVALID_IDENTITY",
        "Unverified identity transition",
    )
    from ...core.policy_engine import evaluate_write_hooks

    violations = evaluate_write_hooks(target, "identity.record", new, when="pre")
    if note:
        violations = violations or evaluate_write_hooks(
            ws / "behavior-pending" / f"{agent}.{event}.json", "identity.record", note, when="pre"
        )
    _check(
        not violations, "POLICY_DENIED", "Workspace policy rejected the proposed identity change"
    )
    actor = _text(ctx.agent_id, 100, "actor")
    _check(str(target).isprintable(), "UNSAFE_PATH", "Unprintable target path")
    msg = [
        f"ArqUX · {agent} · {action} · {key}",
        f"Actor: {actor}",
        f"Archivo: {target}",
        "Cambios de esta identidad en todo el workspace. No se conceden permisos.",
        "Solo se aplica lo que figura abajo. Una corrección devuelve la propuesta al diálogo.",
    ]
    if action == "batch":
        msg.append(
            "Decisión conjunta. Para aprobar solo una parte, pedir cambios y volver a revisar."
        )
    msg.extend(details)
    msg.append(f"Revisión: {event}")
    execution = ctx.execution_key or authoritative_execution_key() or ""
    _check(execution, "SESSION_BINDING_REQUIRED", "Missing execution")
    return Plan(
        target,
        before,
        new,
        agent,
        actor,
        event,
        execution,
        action,
        key,
        "\n".join(msg),
        changes,
        note,
        resolved,
        issued,
    )


def preview(ctx: PermissionContext, args: dict) -> CortexOUT:
    try:
        p = _plan(ctx, args, secrets.token_hex(10))
    except Invalid as exc:
        return CortexOUT.error(str(exc), code=exc.code)
    except (ValueError, OSError):
        return CortexOUT.error("Unreadable identity", code="INVALID_IDENTITY")
    return CortexOUT.work(
        "Agent guidance preview only",
        destination="identity",
        agent=p.agent,
        event=p.event,
        issued=p.issued,
        **capacity(p.after, path=args.get("path")),
        written=False,
        preview_hash=p.fingerprint,
        proposal=p.message,
        next_step="Discuss the interpretation and alternatives first. Only request review=true for a final formulation.",
    )


async def _ask(message: str, *, subject: str = "identity") -> str:
    """Only a trusted host can answer. No chat parsing or tool-supplied consent.

    ``subject`` parametrizes the approval field title: ``identity`` (default)
    for agent contracts, ``user`` for user-profile guidance (BLP-023).
    """
    if os.environ.get("ARQUX_BEHAVIOR_REVIEW") == "desktop":
        # An optional, separate local window for hosts without MCP forms.
        # Never fall back from a refusal, a cancelled request or an error.
        from .review_window import desktop_review

        return await desktop_review(message)
    if os.environ.get("ARQUX_BEHAVIOR_REVIEW", "mcp") != "mcp":
        return "unavailable"
    from mcp import types
    from mcp.server.lowlevel.server import request_ctx

    try:
        request = request_ctx.get()
        if not request.session.check_client_capability(
            types.ClientCapabilities(elicitation=types.ElicitationCapability())
        ):
            return "unavailable"
        reply = await asyncio.wait_for(
            request.session.elicit_form(
                message=message,
                requestedSchema={
                    "type": "object",
                    "properties": {
                        "approve": {
                            "type": "boolean",
                            "title": {
                                "identity": "Apruebo este cambio exacto para la identidad indicada",
                                "user": "Apruebo este cambio exacto para el perfil del usuario indicado",
                                "config": "Apruebo este cambio exacto de configuración runtime",
                            }.get(subject, "Apruebo este cambio exacto para la identidad indicada"),
                            "default": False,
                        },
                        "correction": {
                            "type": "string",
                            "title": "Corrección opcional. Si escribes aquí, no se guardará nada.",
                            "maxLength": 320,
                        },
                    },
                    "required": ["approve"],
                },
                related_request_id=request.request_id,
            ),
            timeout=180,
        )
        if reply.action == "accept" and (reply.content or {}).get("correction", "").strip():
            return "correction:" + str(reply.content["correction"])[:320]
        if reply.action == "accept" and (reply.content or {}).get("approve") is True:
            return "approved"
        return "declined"
    except Exception:
        return "unavailable"


def _commit(plan: Plan, args: dict) -> CortexOUT:
    from ...permissions import resolve_effective_identity
    from ...security import verify_transport_hmac

    name = "identity.record"
    with reentrant_file_lock(str(plan.path) + ".lock"):
        _check(
            not plan.path.is_symlink() and not plan.path.parent.is_symlink(),
            "UNSAFE_PATH",
            "Identity target changed",
        )
        fresh = PermissionContext.from_env()
        resolve_effective_identity(fresh, handler=name, path=args.get("path"))
        apply_active_identity_role(fresh, handler=name, path=args.get("path"))
        fresh.check(name, **args)
        if (
            os.environ.get("ARQUX_STRICT_SECURITY") == "1"
            and not verify_transport_hmac(fresh, name, args)[0]
        ):
            raise Invalid("PERMISSION_DENIED", "Transport verification expired")
        if _plan(fresh, args, plan.event, plan.issued) != plan:
            raise Invalid("STALE_REVIEW", "The identity or execution changed during review")
        # Metadata only. No duplicate learning store, no conversation or raw execution key.
        audit = plan.path.parent.parent / "behavior-audit"
        _check(not audit.is_symlink(), "UNSAFE_PATH", "Linked audit directory")
        audit.mkdir(mode=0o700, exist_ok=True)
        receipt = audit / (plan.event + ".json")
        _check(
            not receipt.exists()
            and not receipt.is_symlink()
            and not Path(str(receipt) + ".lock").is_symlink(),
            "REPLAY",
            "Review already used",
        )
        info = {
            "agent": plan.agent,
            "actor": plan.actor,
            "action": plan.action,
            "name": plan.key,
            "changes": json.loads(plan.changes),
            "event": plan.event,
            "previous": args.get("revision") if plan.action != "add" else None,
            "transport": os.environ.get("ARQUX_BEHAVIOR_REVIEW", "mcp"),
            "execution": _digest(plan.execution),
            "review": plan.fingerprint,
            "before": _digest(plan.before),
            "after": _digest(plan.after),
            "utc": datetime.now(timezone.utc).isoformat(),
        }

        from .reflection import remove_pending, save_pending

        if plan.action in ("defer", "discard"):
            info["name"] = "temporary"
            info["changes"][0]["name"] = "temporary"
        if plan.note:
            info.update(expires=json.loads(plan.note)["expires"], note_digest=_digest(plan.note))

        def audit_state(state: str) -> None:
            atomic_write_text(
                json.dumps(dict(info, state=state), sort_keys=True) + "\n",
                str(receipt),
                keep_backup=False,
            )

        audit_state("approved")
        try:
            if plan.note:
                save_pending(plan)
            if plan.before != plan.after:
                with approved_transition(plan.path, plan.before, plan.after):
                    atomic_write_text(plan.after, str(plan.path))
            from ...core.state._crud import cortex_verify

            verify_cortex(plan.path)
            _check(cortex_verify(plan.path).get("valid"), "INVALID_IDENTITY", "Validation failed")
            if plan.path.read_text(encoding="utf-8") != plan.after:
                raise Invalid("WRITE_VERIFY_FAILED", "Identity readback failed")
            audit_state("applied")
        except Exception as exc:
            try:
                if plan.note:
                    remove_pending(plan, plan.event)
                current = plan.path.read_text(encoding="utf-8")
                _check(
                    current in (plan.before, plan.after),
                    "RECOVERY_REQUIRED",
                    "Independent writer detected",
                )
                if current != plan.before:
                    with approved_transition(plan.path, current, plan.before):
                        atomic_write_text(plan.before, str(plan.path), keep_backup=False)
                _check(
                    plan.path.read_text(encoding="utf-8") == plan.before,
                    "RECOVERY_REQUIRED",
                    "Rollback failed",
                )
                audit_state("rolled_back")
            except Exception:
                raise Invalid(
                    "RECOVERY_REQUIRED", f"Reconcile event {plan.event} with the .bak file"
                ) from exc
            raise Invalid("WRITE_VERIFY_FAILED", "Change aborted, original verified") from exc
        cleanup_required = False
        if plan.resolved:
            try:
                remove_pending(plan, plan.resolved)
            except (OSError, Invalid):
                cleanup_required = True
    pulse = None
    try:
        from ...pulse import record_pulse

        project = find_project_root(start=Path(args.get("path") or ".").resolve())
        if project:
            pulse = record_pulse(
                project,
                task_id=None,
                kind="identity_behavior",
                agent=plan.agent,
                payload=f"event={plan.event} action={plan.action}",
            )
    except Exception:
        pulse = None
    return CortexOUT.work(
        "Agent review verified",
        identity_changed=plan.before != plan.after,
        cleanup_required=cleanup_required,
        changes=json.loads(plan.changes),
        **capacity(plan.after, path=args.get("path")),
        agent=plan.agent,
        actor=plan.actor,
        destination="identity",
        event=plan.event,
        written=True,
        verified=True,
        action=plan.action,
        name=plan.key,
        pulse=pulse,
        receipt=str(receipt),
    )


async def review(preview_out: CortexOUT, ctx: PermissionContext, args: dict) -> CortexOUT:
    if preview_out.profile != "OUT-WORK" or args.get("review") is not True:
        return preview_out
    try:
        plan = _plan(ctx, args, preview_out.fields["event"], preview_out.fields["issued"])
        _check(
            plan.fingerprint == preview_out.fields["preview_hash"],
            "STALE_REVIEW",
            "Preview changed",
        )
        decision = await _ask(plan.message)
        if decision.startswith("correction:"):
            return CortexOUT.work(
                "Discuss the correction, then present a new version",
                written=False,
                status="REFORMULATE",
                feedback={"user_comment": decision.partition(":")[2]},
            )
        if decision != "approved":
            return CortexOUT.error(
                "No change was made",
                code="REVIEW_DECLINED" if decision == "declined" else "HUMAN_REVIEW_UNAVAILABLE",
                written=False,
            )
        return _commit(plan, args)
    except Invalid as exc:
        return CortexOUT.error(str(exc), code=exc.code)
    except (OSError, ValueError, AtomicWriteError, PermissionDenied) as exc:
        return CortexOUT.error(type(exc).__name__, code="REVIEW_FAILED")
