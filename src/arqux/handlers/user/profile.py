"""User-profile guidance in ``.arqux/users/<os_user>.cortex`` (BLP-023).

Parallel machinery to ``handlers/identity/behavior.py``: the same
preview → human review → locked commit → sealed write → audit receipt
flow, but the guidance owner is the OS user (``subject``), the artifact
lives under ``users/`` with its own ``user-pending/``/``user-audit/``
namespaces, and the proposing agent stays a separate field. ``SKL:
behavior_`` entries in ``users/*.cortex`` change only through this
reviewed transition (``guard_guidance`` in cortex.atomic).
"""

from __future__ import annotations

import getpass
import hashlib
import json
import os
import re
import secrets
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ... import config as runtime_config
from ...concurrency import reentrant_file_lock
from ...cortex.atomic import AtomicWriteError, approved_transition, atomic_write_text
from ...cortex_out import CortexOUT
from ...execution import authoritative_execution_key
from ...permissions import PermissionContext, PermissionDenied, apply_active_identity_role
from ...security import seal_cortex_text, verify_cortex
from ...state import find_project_root, find_workspace_root
from ..identity.behavior import (
    _ID,
    _PREFIX,
    Invalid,
    _ask,
    _check,
    _encode,
    _text,
    capacity,
    entries,
    owner,
)
from ..identity.edit import _section_headers, _sections, _strip_header


def resolve(user: str | None = None) -> str:
    """Resolve the profile subject: explicit ``user`` param, then OS user.

    The result is normalized to the ``_ID`` charset; anything that cannot
    be normalized is rejected (``INVALID_USER``) rather than guessed.
    """
    raw = user if isinstance(user, str) and user.strip() else ""
    if not raw:
        try:
            raw = getpass.getuser()
        except Exception:  # noqa: BLE001 - pwd may be unavailable
            raw = ""
    norm = unicodedata.normalize("NFKC", raw.strip()).casefold()
    norm = re.sub(r"[^a-z0-9_.-]+", "-", norm).lstrip("_-.")
    _check(_ID.fullmatch(norm), "INVALID_USER", "Cannot resolve a valid user profile key")
    return norm


def _base_content(subject: str) -> str:
    """Lazy artifact skeleton, sealed. First approved commit creates it."""
    raw = f"""$0
$0:format{{cortex:1.0, encoding:UTF-8}}

# -- $0: ARQUX USER PROFILE GLOSSARY --
# Sigil | Name    | Type   | Risk | Cognitive Layer | Description
# ARQX  | artifact| attrs  | B    | Semantic        | ArqUX artifact metadata
# USR   | user    | attrs  | M    | Semantic        | User profile descriptor
# SKL   | skill   | attrs  | M    | Semantic        | Declarative knowledge about the user
# status: current, blocked, deprecated, planned
# NOTE: Level-1 user profile contract. Guidance entries only; no live-state sigils (E023).
ARQX:arqx_contract{{type:"attrs", weight:"B", focus:"value", fields:"value:any?", desc:"ArqUX artifact metadata", open:true}}

USR:usr_contract{{type:"attrs", weight:"M", focus:"name", fields:"name:text|os_user:text|display_name:text|role:text|status:text", desc:"User profile descriptor", open:true}}

SKL:skl_contract{{type:"attrs", weight:"M", focus:"name", fields:"name:text|body:text|status:text", desc:"Declarative knowledge about the user", open:true}}


$1: PROFILE

ARQX:artifact{{level:1, name:"{subject}", usage:"user-profile", kind:"native"}}

USR:{subject}{{name:"{subject}", os_user:"{subject}", display_name:"", role:"", status:"current"}}

$6: LEARNING
"""
    return seal_cortex_text(raw)


def _validate_user(text: str, path: str | Path | None = None) -> list[str]:
    """Structural validation for ``usage:"user-profile"`` artifacts."""
    errors: list[str] = []
    stripped = _strip_header(text)
    lines = [ln.strip() for ln in stripped.splitlines() if ln.strip()]
    if not lines or lines[0] != "$0":
        errors.append("$0 must be the first line")
    elif len(lines) < 2 or not lines[1].startswith("$0:format{"):
        errors.append("$0:format must follow $0")
    if _section_headers(stripped) != [("1", "PROFILE"), ("6", "LEARNING")]:
        errors.append("sections must be exactly $1: PROFILE and $6: LEARNING")
    secs = _sections(stripped)
    if not re.search(r"^[A-Z][A-Z0-9_]*:[A-Za-z0-9_.-]+\{", secs.get("1", ""), re.M):
        errors.append("section $1 has no real entry")
    if not re.search(r"\blevel:\s*1\b", secs.get("1", "")):
        errors.append("ARQX artifact level 1 missing")
    if not re.search(r'usage:\s*"user-profile"', secs.get("1", "")):
        errors.append("ARQX usage user-profile missing")
    usr = re.search(r"USR:([A-Za-z0-9_.-]+)\{([^}]*)\}", secs.get("1", ""))
    if not usr:
        errors.append("USR descriptor missing")
    else:
        name, attrs = usr.group(1), usr.group(2)
        for field in ("name", "os_user", "display_name", "role", "status"):
            if not re.search(rf"\b{field}:\s*\"", attrs):
                errors.append(f"USR {field} missing")
        if not re.search(r'\bos_user:\s*"' + re.escape(name) + r'"', attrs):
            errors.append("USR os_user must equal the entry name")
        if not re.search(r'\bstatus:\s*"current"', attrs):
            errors.append("USR status must be current")
    max_bytes = runtime_config.get("identity.max_bytes", path=path)
    max_lines = runtime_config.get("identity.max_lines", path=path)
    if len(text.encode("utf-8")) > max_bytes or len(text.splitlines()) > max_lines:
        errors.append("capacity exceeded")
    return errors


@dataclass(frozen=True)
class PlanUser:
    path: Path
    before: str
    after: str
    agent: str
    subject: str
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
        return hashlib.sha256(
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
                    self.subject,
                ],
                ensure_ascii=False,
            ).encode()
        ).hexdigest()


def _plan_user(ctx: PermissionContext, args: dict, event: str, issued: str = "") -> PlanUser:
    start = Path(args.get("path") or ".").resolve()
    ws = find_workspace_root(start=start)
    _check(ws and not ws.is_symlink(), "WORKSPACE_REQUIRED", "Use a governed workspace")
    agent = owner(start, ctx)
    _check(
        _ID.fullmatch(agent) and str(args.get("agent_id") or "").casefold() == agent,
        "IDENTITY_MISMATCH",
        "Specify the active identity's exact id",
    )
    subject = resolve(args.get("user"))
    target = ws / "users" / f"{subject}.cortex"
    _check(
        not target.exists()
        or (
            target.is_file()
            and not target.is_symlink()
            and not target.parent.is_symlink()
            and target.resolve().parent == ws.resolve() / "users"
        ),
        "INVALID_USER_TARGET",
        "Expected a local, unambiguous workspace user profile",
    )
    _check(
        all(not Path(str(target) + s).is_symlink() for s in (".lock", ".bak", ".bak.1")),
        "UNSAFE_PATH",
        "Unexpected linked user profile sidecar",
    )
    before = target.read_text(encoding="utf-8") if target.is_file() else _base_content(subject)
    _check(
        not any(x.startswith(("# $SIGNATURE:", "# $SIGNER:")) for x in before.splitlines()),
        "SIGNED_IDENTITY",
        "A signed contract requires its authorized signing workflow",
    )
    _check(before == seal_cortex_text(before), "INVALID_INTEGRITY", "Check the user profile seal first")
    sec = _sections(before)
    _check(
        not _validate_user(before, path=str(ws))
        and re.search(rf"^USR:{re.escape(subject)}\{{", sec.get("1", ""), re.M),
        "INVALID_USER_PROFILE",
        "Expected a conforming user profile for this subject",
    )
    _check(
        args.get("kind") in (None, "behavioral") and not args.get("prevention"),
        "INVALID_ARGS",
        "For user guidance use cause, when and exception",
    )
    from ..identity.reflection import _now, transition

    old = entries(before)
    _check(
        before.count("\n" + _PREFIX) == len(old),
        "INVALID_BEHAVIOR",
        "Reserved namespace outside $6",
    )
    issued = issued or _now().isoformat()
    updated, details, changes, note, resolved = transition(
        args, old, event, ws, subject, issued, prefix="user", owner_key="subject"
    )
    action = "batch" if args.get("changes") else args.get("action", "add")
    key = args["name"]
    new = before
    for k, row in old.items():
        if updated.get(k) != row:
            new = new.replace(_encode(k, row) + "\n", "", 1)
    additions = [_encode(k, v) for k, v in updated.items() if v != old.get(k)]
    if additions:
        # $6: LEARNING is always the last section of a user profile.
        new = new.rstrip("\n") + "\n" + "\n".join(additions) + "\n"
    new = seal_cortex_text(new)
    max_bytes = runtime_config.get("identity.max_bytes", path=str(ws))
    max_lines = runtime_config.get("identity.max_lines", path=str(ws))
    _check(
        len(new.encode()) <= max_bytes and len(new.splitlines()) <= max_lines,
        "CAPACITY_REACHED",
        "Review user.get(view=reflection). Consolidate related sources or retire guidance before adding.",
    )
    _check(
        not _validate_user(new, path=str(ws))
        and entries(new) == updated
        and all(_sections(new)[s] == v for s, v in sec.items() if s != "6"),
        "INVALID_USER_PROFILE",
        "Unverified user profile transition",
    )
    from ...core.policy_engine import evaluate_write_hooks

    violations = evaluate_write_hooks(target, "user.record", new, when="pre")
    if note:
        violations = violations or evaluate_write_hooks(
            ws / "user-pending" / f"{subject}.{event}.json", "user.record", note, when="pre"
        )
    _check(
        not violations, "POLICY_DENIED", "Workspace policy rejected the proposed user profile change"
    )
    actor = _text(ctx.agent_id, 100, "actor")
    _check(str(target).isprintable(), "UNSAFE_PATH", "Unprintable target path")
    msg = [
        f"ArqUX · user:{subject} · {action} · {key}",
        f"Actor: {actor}",
        f"Archivo: {target}",
        "Guía contextual para el usuario indicado. No concede permisos ni se persiste en identidades.",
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
    return PlanUser(
        target,
        before,
        new,
        agent,
        subject,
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
        p = _plan_user(ctx, args, secrets.token_hex(10))
    except Invalid as exc:
        return CortexOUT.error(str(exc), code=exc.code)
    except (ValueError, OSError):
        return CortexOUT.error("Unreadable user profile", code="INVALID_USER_PROFILE")
    return CortexOUT.work(
        "User guidance preview only",
        destination="user",
        user=p.subject,
        agent=p.agent,
        event=p.event,
        issued=p.issued,
        **capacity(p.after, path=args.get("path")),
        written=False,
        preview_hash=p.fingerprint,
        proposal=p.message,
        next_step="Discuss the interpretation and alternatives first. Only request review=true for a final formulation.",
    )


def _commit_user(plan: PlanUser, args: dict) -> CortexOUT:
    from ...permissions import resolve_effective_identity
    from ...security import verify_transport_hmac

    name = "user.record"
    with reentrant_file_lock(str(plan.path) + ".lock"):
        _check(
            not plan.path.is_symlink() and not plan.path.parent.is_symlink(),
            "UNSAFE_PATH",
            "User profile target changed",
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
        if _plan_user(fresh, args, plan.event, plan.issued) != plan:
            raise Invalid("STALE_REVIEW", "The user profile or execution changed during review")
        # Metadata only. No duplicate learning store, no conversation or raw execution key.
        audit = plan.path.parent.parent / "user-audit"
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
            "subject": plan.subject,
            "actor": plan.actor,
            "action": plan.action,
            "name": plan.key,
            "changes": json.loads(plan.changes),
            "event": plan.event,
            "previous": args.get("revision") if plan.action != "add" else None,
            "transport": os.environ.get("ARQUX_BEHAVIOR_REVIEW", "mcp"),
            "execution": hashlib.sha256(plan.execution.encode()).hexdigest(),
            "review": plan.fingerprint,
            "before": hashlib.sha256(plan.before.encode()).hexdigest(),
            "after": hashlib.sha256(plan.after.encode()).hexdigest(),
            "utc": datetime.now(timezone.utc).isoformat(),
        }

        from ..identity.reflection import remove_pending, save_pending

        if plan.action in ("defer", "discard"):
            info["name"] = "temporary"
            info["changes"][0]["name"] = "temporary"
        if plan.note:
            info.update(expires=json.loads(plan.note)["expires"], note_digest=hashlib.sha256(plan.note.encode()).hexdigest())

        def audit_state(state: str) -> None:
            atomic_write_text(
                json.dumps(dict(info, state=state), sort_keys=True) + "\n",
                str(receipt),
                keep_backup=False,
            )

        audit_state("approved")
        try:
            plan.path.parent.mkdir(mode=0o700, exist_ok=True)
            if plan.note:
                save_pending(plan, prefix="user", owner=plan.subject)
            if plan.before != plan.after or not plan.path.exists():
                expected = plan.before if plan.path.exists() else ""
                with approved_transition(plan.path, expected, plan.after):
                    atomic_write_text(plan.after, str(plan.path))
            from ...core.state._crud import cortex_verify

            verify_cortex(plan.path)
            _check(cortex_verify(plan.path).get("valid"), "INVALID_USER_PROFILE", "Validation failed")
            if plan.path.read_text(encoding="utf-8") != plan.after:
                raise Invalid("WRITE_VERIFY_FAILED", "User profile readback failed")
            audit_state("applied")
        except Exception as exc:
            try:
                if plan.note:
                    remove_pending(plan, plan.event, prefix="user", owner=plan.subject)
                current = plan.path.read_text(encoding="utf-8") if plan.path.exists() else ""
                _check(
                    current in (plan.before, plan.after, ""),
                    "RECOVERY_REQUIRED",
                    "Independent writer detected",
                )
                if current == plan.after:
                    # Restoring plan.before also covers lazy creation: the
                    # sealed base skeleton is the valid empty-profile state.
                    with approved_transition(plan.path, current, plan.before):
                        atomic_write_text(plan.before, str(plan.path), keep_backup=False)
                _check(
                    (plan.path.read_text(encoding="utf-8") if plan.path.exists() else "")
                    in (plan.before, ""),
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
                remove_pending(plan, plan.resolved, prefix="user", owner=plan.subject)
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
                kind="user_behavior",
                agent=plan.agent,
                payload=f"event={plan.event} subject={plan.subject} action={plan.action}",
            )
    except Exception:
        pulse = None
    return CortexOUT.work(
        "User review verified",
        identity_changed=plan.before != plan.after,
        cleanup_required=cleanup_required,
        changes=json.loads(plan.changes),
        **capacity(plan.after, path=args.get("path")),
        agent=plan.agent,
        subject=plan.subject,
        actor=plan.actor,
        destination="user",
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
        plan = _plan_user(ctx, args, preview_out.fields["event"], preview_out.fields["issued"])
        _check(
            plan.fingerprint == preview_out.fields["preview_hash"],
            "STALE_REVIEW",
            "Preview changed",
        )
        decision = await _ask(plan.message, subject="user")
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
        return _commit_user(plan, args)
    except Invalid as exc:
        return CortexOUT.error(str(exc), code=exc.code)
    except (OSError, ValueError, AtomicWriteError, PermissionDenied) as exc:
        return CortexOUT.error(type(exc).__name__, code="REVIEW_FAILED")
