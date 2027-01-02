"""``config.*`` handlers — governed runtime configuration (CYCLE-26 / BLP-024).

Four handlers over ``.arqux/config.cortex``:

- ``config.list`` / ``config.get`` / ``config.validate`` — read-only
  (effective value + origin file/env/default, schema spec, file health).
- ``config.set`` — governed write: schema validation, sparse ``value``
  override (``reset=true`` removes it), retroactive-limit guard
  (``override=true``), PULSE ``config_set`` evidence, atomic write under
  ``reentrant_file_lock`` via ``_read_and_mutate`` (which also re-seals
  ``$INTEGRITY`` and rotates ``.bak``).

Locked or non-editable parameters (``security.max_clock_skew_s``) never
write directly: they require the governor role AND the reviewed-transition
transport — the handler returns a non-writing preview and ``review()``
(committed via the ``server.py`` intercept, same machinery as
``user.record``/``identity.record``) asks the human before applying.
``review=true`` on an editable parameter opts into the same preview flow.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ...config import (
    ConfigError,
    config_path,
    file_values,
    orphans,
)
from ...config import (
    reload as config_reload,
)
from ...config import (
    resolve as config_resolve,
)
from ...config import (
    schema_version as config_file_schema_version,
)
from ...config_schema import (
    CONFIG_FILENAME,
    KIND,
    PARAMS,
    ConfigSchemaError,
    param_names,
    spec_for,
    validate_value,
)
from ...constants import ARQUX_DIR, ROLE_GOVERNOR
from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from ...state import find_project_root
from ...template_store import resolve as template_resolve
from ...template_store import roots_from
from ..identity.behavior import Invalid, _check

# ---------------------------------------------------------------------------
# Shared resolution helpers
# ---------------------------------------------------------------------------


def _roots(path: str | None):
    return roots_from(root=path if path is not None else os.getcwd())


def _live_target(path: str | None) -> tuple[Path, Any]:
    """Workspace ``.arqux/config.cortex`` plus its roots.

    Config is workspace-global (T-1.2): writes always land in the
    workspace file, never in a project overlay or the packaged seed.
    """
    roots = _roots(path)
    ws = roots.workspace_root
    if ws is None:
        raise Invalid(
            "NO_WORKSPACE",
            "config writes require a workspace root "
            "(.arqux/meta-brain.cortex not found)",
        )
    return ws / ARQUX_DIR / CONFIG_FILENAME, roots


def _ensure_live_file(target: Path, path: str | None) -> None:
    """Materialize ``<ws>/.arqux/config.cortex`` from the packaged seed.

    First governed write on a workspace that never seeded the file copies
    the packaged template (already sealed; ``atomic_write_text`` re-seals
    idempotently) so subsequent writes have a live governed artifact.
    """
    if target.exists():
        return
    from ...cortex.atomic import atomic_write_text, config_write_scope

    packaged = template_resolve(KIND, root=path, source="packaged")
    with config_write_scope(target):
        atomic_write_text(packaged.content, str(target))


def _inherited_value(spec: Any) -> Any:
    """Effective value with the file layer removed (env > default)."""
    if spec.env:
        raw = os.environ.get(spec.env)
        if raw not in (None, ""):
            try:
                return validate_value(spec.name, raw)
            except ConfigSchemaError:
                return spec.default
    return spec.default


# ---------------------------------------------------------------------------
# Retroactive-limit guard (CA-12)
#
# A set that lowers a limit below what existing artifacts already occupy
# would make the next write to those artifacts fail (e.g. CAPACITY_REACHED
# on identities). Coverage is best-effort per resolved project; identity.*
# is workspace-universal. Params without a measurable artifact (thresholds,
# TTLs, pagination) have no retroactive surface and return None.
# ---------------------------------------------------------------------------


def _pulse_entries(project: Path) -> list[dict[str, str]]:
    try:
        from ...pulse import read_pulse_from_brain

        return read_pulse_from_brain(project, limit=None) or []
    except Exception:  # noqa: BLE001 — audit must never block a set
        return []


def _oldest_pulse_age_days(project: Path) -> float | None:
    oldest: str | None = None
    for entry in _pulse_entries(project):
        ts = str(entry.get("ts") or "")
        if ts and (oldest is None or ts < oldest):
            oldest = ts
    if not oldest:
        return None
    try:
        dt = datetime.fromisoformat(oldest.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (datetime.now(timezone.utc) - dt).total_seconds() / 86400.0


def _oldest_timelog_age_days(project: Path) -> float | None:
    timelog_dir = project / ARQUX_DIR / "timelog"
    if not timelog_dir.is_dir():
        return None
    oldest_mtime: float | None = None
    try:
        for p in timelog_dir.glob("SES*.cortex"):
            if not p.is_file():
                continue
            mtime = p.stat().st_mtime
            oldest_mtime = mtime if oldest_mtime is None else min(oldest_mtime, mtime)
    except OSError:
        return None
    if oldest_mtime is None:
        return None
    import time as _time

    return (_time.time() - oldest_mtime) / 86400.0


def _retroactive_violation(
    name: str,
    new_effective: Any,
    roots: Any,
    path: str | None,
) -> str | None:
    """Describe why *new_effective* would undercut existing artifacts."""
    if not isinstance(new_effective, (int, float)) or isinstance(new_effective, bool):
        return None
    ws = roots.workspace_root
    if name in ("identity.max_bytes", "identity.max_lines"):
        if ws is None:
            return None
        id_dir = ws / ARQUX_DIR / "identities"
        if not id_dir.is_dir():
            return None
        unit = "bytes" if name.endswith("bytes") else "lines"
        over = 0
        worst = 0
        try:
            files = sorted(id_dir.glob("*.cortex"))
        except OSError:
            return None
        for p in files:
            if not p.is_file():
                continue
            try:
                if name.endswith("bytes"):
                    metric = p.stat().st_size
                else:
                    metric = len(
                        p.read_text(encoding="utf-8", errors="replace").splitlines()
                    )
            except OSError:
                continue
            if metric > new_effective:
                over += 1
            worst = max(worst, metric)
        if over:
            return (
                f"{over} identity file(s) exceed {name}={new_effective} {unit} "
                f"(largest={worst})"
            )
        return None

    project = find_project_root(start=Path(path).resolve() if path else Path.cwd())
    if project is None:
        return None
    if name == "pulse.sweep_at":
        count = len(_pulse_entries(project))
        if count >= new_effective:
            return (
                f"project PULSE already holds {count} AUD entries >= "
                f"new sweep_at={new_effective}"
            )
    elif name == "pulse.keep_count":
        count = len(_pulse_entries(project))
        if count > new_effective:
            return (
                f"project PULSE holds {count} AUD entries > "
                f"new keep_count={new_effective}"
            )
    elif name == "pulse.keep_days":
        age = _oldest_pulse_age_days(project)
        if age is not None and age > new_effective:
            return (
                f"oldest PULSE entry is {age:.1f}d old > "
                f"new keep_days={new_effective}"
            )
    elif name == "session.retention_older_than_days":
        age = _oldest_timelog_age_days(project)
        if age is not None and age > new_effective:
            return (
                f"oldest timelog entry is {age:.1f}d old > "
                f"new retention={new_effective}d"
            )
    return None


# ---------------------------------------------------------------------------
# Plan / preview / commit (reviewed-transition machinery)
# ---------------------------------------------------------------------------


@dataclass
class _Plan:
    name: str
    spec: Any
    typed: Any
    reset: bool
    gated: bool
    override: bool
    retro: str
    path_arg: str | None
    file_path: str
    file_sha: str
    before_value: Any
    before_origin: str
    fingerprint: str
    event: str
    issued: str
    message: str


def _build_plan(ctx: PermissionContext, args: dict, event: str | None = None,
                issued: str | None = None) -> _Plan:
    """Validate args and snapshot state for a config.set proposal."""
    name = args.get("name")
    _check(isinstance(name, str) and name.strip(), "INVALID_ARGS", "name is required")
    name = name.strip()
    spec = spec_for(name)
    _check(spec is not None, "UNKNOWN_PARAM", f"unknown config parameter: {name!r}")
    reset = bool(args.get("reset"))
    has_value = args.get("value") is not None
    _check(
        reset != has_value,
        "INVALID_ARGS",
        "pass exactly one of value=<new> or reset=true",
    )
    typed: Any = None
    if not reset:
        try:
            typed = validate_value(name, args.get("value"))
        except ConfigSchemaError as exc:
            raise Invalid("INVALID_VALUE", str(exc)) from exc

    gated = bool(spec.locked or not spec.editable)
    if gated:
        _check(
            ctx.role == ROLE_GOVERNOR,
            "PERMISSION_DENIED",
            "locked/non-editable config parameters require the governor role",
        )

    effective_after = _inherited_value(spec) if reset else typed
    roots = _roots(args.get("path"))
    retro = _retroactive_violation(name, effective_after, roots, args.get("path"))
    override = bool(args.get("override"))
    if retro and not override:
        raise Invalid(
            "RETROACTIVE_LIMIT",
            f"{retro}; pass override=true to proceed anyway",
        )

    target, _ = _live_target(args.get("path"))
    file_sha = ""
    if target.exists():
        try:
            file_sha = hashlib.sha256(target.read_bytes()).hexdigest()
        except OSError:
            file_sha = ""
    try:
        before = config_resolve(name, path=args.get("path"))
        before_value, before_origin = before.value, before.origin
    except ConfigError:
        before_value, before_origin = None, "unresolved"

    event = event or f"CFG-{secrets.token_hex(8)}"
    issued = issued or datetime.now(timezone.utc).isoformat()
    fingerprint = hashlib.sha256(
        json.dumps(
            {
                "name": name,
                "value": typed,
                "reset": reset,
                "override": override,
                "retro": retro or "",
                "file": str(target),
                "file_sha": file_sha,
                "schema": config_file_schema_version(args.get("path")),
                "before": before_value,
                "before_origin": before_origin,
            },
            sort_keys=True,
            default=str,
        ).encode("utf-8")
    ).hexdigest()
    actor = ctx.effective_agent or ctx.agent_id
    lines = [
        f"ArqUX · config.set · {name}",
        f"Actor: {actor}",
        f"Parámetro: {name} ({spec.domain})",
        f"Actual: {before_value!r} (origen: {before_origin})",
        f"Nuevo: {'<reset a env/default>' if reset else repr(typed)}",
        f"Archivo: {target}",
    ]
    if gated:
        lines.append(
            "Parámetro bloqueado: exige rol governor y revisión humana "
            "(transport review=true)."
        )
    if retro:
        lines.append(
            f"Advertencia retroactiva: {retro} — override explícito aceptado."
        )
    lines.append(
        "Solo se aplica lo que figura arriba. Una corrección devuelve la "
        "propuesta al diálogo."
    )
    return _Plan(
        name=name,
        spec=spec,
        typed=typed,
        reset=reset,
        gated=gated,
        override=override,
        retro=retro or "",
        path_arg=args.get("path"),
        file_path=str(target),
        file_sha=file_sha,
        before_value=before_value,
        before_origin=before_origin,
        fingerprint=fingerprint,
        event=event,
        issued=issued,
        message="\n".join(lines),
    )


def _apply_override(target: Path, name: str, typed: Any, reset: bool) -> dict:
    """Write/remove the ``value`` attr of ``CFG:<name>`` under the file lock."""
    from ...core.state._crud import _read_and_mutate
    from ...cortex.atomic import config_write_scope

    def _mutate(doc: dict) -> dict:
        found = False
        for sec in doc.get("sections", []):
            for entry in sec.get("entries", []):
                if entry.get("sigil") != "CFG" or entry.get("name") != name:
                    continue
                attrs = entry.get("attrs")
                if not isinstance(attrs, dict):
                    attrs = {}
                    entry["attrs"] = attrs
                if reset:
                    attrs.pop("value", None)
                else:
                    attrs["value"] = typed
                found = True
        if not found:
            raise ValueError(f"config entry CFG:{name} not found in {target}")
        return doc

    with config_write_scope(target):
        return _read_and_mutate(target, _mutate)


def _emit_config_pulse(
    *,
    path_arg: str | None,
    name: str,
    typed: Any,
    reset: bool,
    override: bool,
    retro: str,
    actor: str,
    review_event: str,
) -> str:
    """PULSE ``config_set`` evidence; best-effort, never fails the write."""
    try:
        project = find_project_root(
            start=Path(path_arg).resolve() if path_arg else Path.cwd()
        )
        if project is None:
            return ""
        from ...pulse import record_pulse

        value_repr = "<reset>" if reset else repr(typed)
        if len(value_repr) > 120:
            value_repr = value_repr[:117] + "..."
        payload = (
            f"config_set name={name} value={value_repr} "
            f"reset={str(reset).lower()} override={str(override).lower()} "
            f"retro={retro or '-'} review={review_event or '-'}"
        )
        return record_pulse(
            project,
            task_id=None,
            kind="config_set",
            agent=actor,
            payload=payload,
        )
    except Exception:  # noqa: BLE001 — audit must never break a governed write
        return ""


def _write_change(plan: _Plan, args: dict, ctx: PermissionContext) -> dict:
    """Materialize + mutate + verify + pulse. Caller holds any needed lock."""
    from ...cortex.atomic import AtomicWriteError  # noqa: F401 — typing clarity

    target = Path(plan.file_path)
    _ensure_live_file(target, plan.path_arg)
    result = _apply_override(target, plan.name, plan.typed, plan.reset)
    if isinstance(result, dict) and result.get("error"):
        raise Invalid("WRITE_FAILED", str(result["error"]))
    config_reload()

    # silent_corruption guard: never report ok before verifying what was
    # written. set → file origin with the typed value; reset → the param no
    # longer carries a file override.
    if plan.reset:
        if plan.name in file_values(plan.path_arg):
            raise Invalid(
                "WRITE_VERIFY_FAILED",
                f"{plan.name} still carries a file override after reset",
            )
        origin_after = "env/default"
        value_after = _inherited_value(plan.spec)
    else:
        try:
            res = config_resolve(plan.name, path=plan.path_arg)
        except ConfigError as exc:
            raise Invalid("WRITE_VERIFY_FAILED", str(exc)) from exc
        if res.origin != "file" or res.value != plan.typed:
            raise Invalid(
                "WRITE_VERIFY_FAILED",
                f"readback mismatch for {plan.name}: "
                f"origin={res.origin} value={res.value!r}",
            )
        origin_after = res.origin
        value_after = res.value

    actor = ctx.effective_agent or ctx.agent_id
    pulse = _emit_config_pulse(
        path_arg=plan.path_arg,
        name=plan.name,
        typed=plan.typed,
        reset=plan.reset,
        override=plan.override,
        retro=plan.retro,
        actor=actor,
        review_event=plan.event if plan.gated or args.get("review") else "",
    )
    return {
        "name": plan.name,
        "value": value_after,
        "origin": origin_after,
        "file": str(target),
        "pulse": pulse,
        "bytes_written": result.get("bytes_written") if isinstance(result, dict) else None,
    }


def _commit_review(plan: _Plan, args: dict) -> CortexOUT:
    """Commit a reviewed proposal: fresh permissions + stale check + write."""
    from ...concurrency import reentrant_file_lock
    from ...permissions import (
        apply_active_identity_role,
        resolve_effective_identity,
    )

    handler_name = "config.set"
    with reentrant_file_lock(str(plan.file_path) + ".lock"):
        fresh = PermissionContext.from_env()
        resolve_effective_identity(fresh, handler=handler_name, path=args.get("path"))
        apply_active_identity_role(fresh, handler=handler_name, path=args.get("path"))
        fresh.check(handler_name, **args)
        if plan.gated and fresh.role != ROLE_GOVERNOR:
            raise Invalid(
                "PERMISSION_DENIED",
                "locked/non-editable config parameters require the governor role",
            )
        rebuilt = _build_plan(fresh, args, plan.event, plan.issued)
        if rebuilt.fingerprint != plan.fingerprint:
            raise Invalid(
                "STALE_REVIEW", "The config file or arguments changed during review"
            )
        fields = _write_change(rebuilt, args, fresh)
    return CortexOUT.work(
        "Runtime config change verified",
        written=True,
        verified=True,
        review=plan.event,
        retro_warning=plan.retro,
        **fields,
    )


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------


def config_list(domain: str | None = None, path: str | None = None,
                ctx: PermissionContext | None = None) -> CortexOUT:
    """List runtime config parameters with effective value and origin."""
    agent_ctx = ctx or PermissionContext.from_env()
    agent_ctx.check("config.list")
    want = domain.strip().casefold() if isinstance(domain, str) and domain.strip() else None
    rows: list[dict[str, Any]] = []
    for name in param_names():
        spec = spec_for(name)
        if want and spec.domain != want:
            continue
        try:
            res = config_resolve(name, path=path)
            value: Any = res.value
            origin = res.origin
            error = ""
        except ConfigError as exc:
            value = None
            origin = "error"
            error = str(exc)
        rows.append(
            {
                "name": name,
                "value": value,
                "origin": origin,
                "type": spec.type,
                "default": spec.default,
                "editable": spec.editable,
                "locked": spec.locked,
                "hot_reload": spec.hot_reload,
                "env": spec.env,
                "description": spec.description,
                **({"min": spec.minimum} if spec.minimum is not None else {}),
                **({"max": spec.maximum} if spec.maximum is not None else {}),
                **({"error": error} if error else {}),
            }
        )
    roots = _roots(path)
    return CortexOUT.work(
        f"config.list ok count={len(rows)}",
        params=rows,
        count=len(rows),
        file_overrides=sorted(file_values(path)),
        orphans=orphans(path),
        schema_version=config_file_schema_version(path),
        config_file=str(config_path(path)),
        workspace_root=str(roots.workspace_root) if roots.workspace_root else "",
    )


def config_get(name: str | None = None, path: str | None = None,
               ctx: PermissionContext | None = None) -> CortexOUT:
    """Return one runtime config parameter with its effective value."""
    agent_ctx = ctx or PermissionContext.from_env()
    agent_ctx.check("config.get")
    try:
        _check(isinstance(name, str) and name.strip(), "INVALID_ARGS", "name is required")
    except Invalid as exc:
        return CortexOUT.error(str(exc), code=exc.code)
    name = name.strip()
    spec = spec_for(name)
    if spec is None:
        return CortexOUT.error(
            f"unknown config parameter: {name!r}", code="UNKNOWN_PARAM"
        )
    try:
        res = config_resolve(name, path=path)
    except ConfigError as exc:
        return CortexOUT.error(str(exc), code="CONFIG_INVALID")
    return CortexOUT.work(
        "config.get ok",
        name=name,
        value=res.value,
        origin=res.origin,
        type=spec.type,
        default=spec.default,
        editable=spec.editable,
        locked=spec.locked,
        hot_reload=spec.hot_reload,
        env=spec.env,
        description=spec.description,
        file_override=name in file_values(path),
    )


def config_set(name: str | None = None, value: Any = None, reset: bool = False,
               override: bool = False, review: bool = False,
               path: str | None = None,
               ctx: PermissionContext | None = None) -> CortexOUT:
    """Set or reset one runtime config parameter (governed write)."""
    from ...cortex.atomic import AtomicWriteError
    from ...permissions import PermissionDenied

    agent_ctx = ctx or PermissionContext.from_env()
    call_args = {
        "name": name,
        "value": value,
        "reset": reset,
        "override": override,
        "review": review,
        "path": path,
    }
    try:
        agent_ctx.check("config.set", **call_args)
    except PermissionDenied as exc:
        return CortexOUT.error(
            f"permission denied: {exc.reason}", code="PERMISSION_DENIED"
        )
    try:
        plan = _build_plan(agent_ctx, call_args)
    except Invalid as exc:
        return CortexOUT.error(str(exc), code=exc.code)
    if review or plan.gated:
        return CortexOUT.work(
            "Runtime config preview only",
            name=plan.name,
            destination="config",
            event=plan.event,
            issued=plan.issued,
            written=False,
            preview_hash=plan.fingerprint,
            requires_review=plan.gated,
            current={"value": plan.before_value, "origin": plan.before_origin},
            proposed={"value": plan.typed, "reset": plan.reset},
            retro_warning=plan.retro,
            proposal=plan.message,
            next_step=(
                "Locked parameter: call again with review=true so the host "
                "asks the human before applying."
                if plan.gated and not review
                else "Review requested: the host asks the human; only "
                "written=true means applied."
            ),
        )
    try:
        fields = _write_change(plan, call_args, agent_ctx)
    except Invalid as exc:
        return CortexOUT.error(str(exc), code=exc.code)
    except (OSError, ValueError, AtomicWriteError, PermissionDenied) as exc:
        return CortexOUT.error(type(exc).__name__, code="WRITE_FAILED")
    return CortexOUT.work(
        "Runtime config change verified",
        written=True,
        verified=True,
        retro_warning=plan.retro,
        **fields,
    )


async def review(preview_out: CortexOUT, ctx: PermissionContext,
                 args: dict) -> CortexOUT:
    """Reviewed-transition commit for ``config.set`` (server.py intercept).

    No-op unless the call asked ``review=true`` and produced a preview.
    """
    if preview_out.profile != "OUT-WORK" or args.get("review") is not True:
        return preview_out
    from ...cortex.atomic import AtomicWriteError
    from ...permissions import PermissionDenied

    try:
        plan = _build_plan(
            ctx,
            {
                "name": args.get("name"),
                "value": args.get("value"),
                "reset": bool(args.get("reset")),
                "override": bool(args.get("override")),
                "review": True,
                "path": args.get("path"),
            },
            preview_out.fields.get("event"),
            preview_out.fields.get("issued"),
        )
        if plan.fingerprint != preview_out.fields.get("preview_hash"):
            return CortexOUT.error(
                "Preview changed", code="STALE_REVIEW", written=False
            )
        from ..identity.behavior import _ask

        decision = await _ask(plan.message, subject="config")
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
                code="REVIEW_DECLINED"
                if decision == "declined"
                else "HUMAN_REVIEW_UNAVAILABLE",
                written=False,
            )
        return _commit_review(plan, args)
    except Invalid as exc:
        return CortexOUT.error(str(exc), code=exc.code)
    except (OSError, ValueError, AtomicWriteError, PermissionDenied) as exc:
        return CortexOUT.error(type(exc).__name__, code="REVIEW_FAILED")


def config_validate(path: str | None = None,
                    ctx: PermissionContext | None = None) -> CortexOUT:
    """Validate the resolved ``config.cortex`` against the code schema.

    Read-only dry-run: parses every ``CFG:*`` entry, checks each file
    ``value`` against ``config_schema``, and reports orphans, missing
    entries and ``schema_version`` drift. Never writes.
    """
    from ...cortex.reader import cortex_to_dict

    agent_ctx = ctx or PermissionContext.from_env()
    agent_ctx.check("config.validate")
    target = config_path(path)
    report: dict[str, Any] = {
        "file": str(target),
        "exists": target.is_file(),
        "params_total": len(PARAMS),
        "entries": 0,
        "known": 0,
        "orphans": orphans(path),
        "schema_version": config_file_schema_version(path),
        "schema_supported": None,
        "missing_entries": [],
        "errors": [],
        "warnings": [],
        "valid": True,
    }
    sv = report["schema_version"]
    if sv is not None:
        from ...config_schema import SCHEMA_VERSION

        report["schema_supported"] = sv == SCHEMA_VERSION
        if sv != SCHEMA_VERSION:
            report["warnings"].append(
                f"schema_version {sv!r} != supported {SCHEMA_VERSION!r} "
                "(tolerant load)"
            )
    seen: set[str] = set()
    if target.is_file():
        try:
            doc = cortex_to_dict(target.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001 — report, never crash
            report["errors"].append(f"parse failure: {exc}")
            report["valid"] = False
            return CortexOUT.work("config.validate FAILED", **report)
        for sec in doc.get("sections", []):
            for entry in sec.get("entries", []):
                if entry.get("sigil") != "CFG":
                    continue
                name = entry.get("name", "")
                if name == "cfg_contract":
                    continue
                report["entries"] += 1
                spec = spec_for(name)
                if spec is None:
                    continue
                report["known"] += 1
                seen.add(name)
                attrs = entry.get("attrs") or {}
                if "value" in attrs:
                    try:
                        validate_value(name, attrs["value"])
                    except ConfigSchemaError as exc:
                        report["errors"].append(f"{name}: {exc}")
        missing = [n for n in param_names() if n not in seen]
        if missing:
            report["missing_entries"] = missing
            report["warnings"].append(
                f"{len(missing)} schema parameter(s) absent from file "
                "(resolve via env>default)"
            )
    else:
        report["warnings"].append(
            "no workspace config.cortex; packaged seed in effect"
        )
    report["valid"] = not report["errors"]
    return CortexOUT.work(
        "config.validate ok" if report["valid"] else "config.validate FAILED",
        **report,
    )
