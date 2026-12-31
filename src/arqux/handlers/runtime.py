"""Runtime diagnostics and hot-reload handlers (CYCLE-26 / BLP-001).

``server.info``   — read-only freshness report: loaded vs disk code identity
                    (version, source, fingerprint, files hashed over modules +
                    governed assets). Tri-state freshness contract: ``primed``
                    says whether the process registered loaded code, ``stale``
                    is nullable (``null`` while unprimed, never ``false``) and
                    the warnings are ``CODE_STATE_UNPRIMED`` / ``CODE_STALE``.
``server.reload`` — governor-only controlled hot reload of the ``arqux``
                    handler runtime in-process: purges/reimports ``arqux.*``
                    modules (keeping the MCP shell), rebinds dispatch, keeps
                    the execution key and records PULSE ``runtime_reload``.
                    The stdio MCP connection is never cut or recreated.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..constants import ARQUX_DIR, BRAIN_CORTEX
from ..cortex_out import CortexOUT
from ..permissions import PermissionContext


def _installed_version(fallback: str) -> str:
    try:
        from importlib import metadata

        return metadata.version("arqux")
    except Exception:  # noqa: BLE001 — metadata absent in editable/snapshot runs
        try:
            from ..constants import ARQUX_VERSION

            return ARQUX_VERSION
        except Exception:  # noqa: BLE001
            return fallback


def _audit_root(path: str | None, ctx: PermissionContext | None) -> Path | None:
    """Resolve the project the reload audit event belongs to.

    Rule (BLP-001 §7): the execution's context pointer project_root first,
    then ``find_write_project_root(start=path)``; never invent a project.
    """
    try:
        from .session_context import context_get

        out = context_get(path=path, ctx=ctx)
        fields = getattr(out, "fields", {}) or {}
        root_raw = str(fields.get("project_root") or "").strip()
        if root_raw:
            root = Path(root_raw)
            if (root / ARQUX_DIR / BRAIN_CORTEX).is_file():
                return root
    except Exception:  # noqa: BLE001 — pointer resolution is best-effort
        pass
    if path:
        try:
            from ..state import find_write_project_root

            found = find_write_project_root(start=path)
            if found is not None:
                root = Path(found)
                if root.name == ARQUX_DIR:
                    root = root.parent
                if (root / ARQUX_DIR / BRAIN_CORTEX).is_file():
                    return root
        except Exception:  # noqa: BLE001
            return None
    return None


def server_info(
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Read-only code-freshness report: loaded runtime vs disk package.

    Tri-state contract (BLP-010): absence of evidence is not evidence of
    freshness. Field ``primed`` says whether this process ever recorded the
    loaded code identity (``server.build_server`` / ``server.reload``).

    * ``primed=false`` — no loaded snapshot (or an empty fingerprint): the
      report carries ``stale=null`` and the warning ``CODE_STATE_UNPRIMED``.
      Clients must read ``primed`` before ``stale`` and must never treat a
      non-primed report as fresh.
    * ``primed=true`` — ``stale`` is a boolean: ``false`` when the loaded
      fingerprint equals the disk fingerprint, ``true`` with ``CODE_STALE``
      when they differ.

    Never primes and never mutates state (read-only NANO handler): a CLI/one-off
    call without ``build_server`` is honestly reported as unprimed.
    """
    from ..runtime_state import loaded_snapshot, snapshot

    loaded = loaded_snapshot()
    disk = snapshot()
    fp_loaded = str(loaded.get("fingerprint") or "")
    fp_disk = str(disk.get("fingerprint") or "")
    primed = bool(loaded) and bool(fp_loaded)
    warnings: list[str] = []
    stale: bool | None
    if not primed:
        stale = None
        warnings.append(
            "CODE_STATE_UNPRIMED: no hay codigo cargado registrado en este "
            "proceso (fingerprint_loaded vacio): el estado de frescura es "
            "desconocido, stale=null. Construye el server (build_server) o "
            "recarga con server.reload antes de comparar."
        )
    else:
        stale = bool(fp_disk and fp_loaded != fp_disk)
        if stale:
            warnings.append(
                "CODE_STALE: el codigo cargado difiere del disco "
                f"({fp_loaded[:12]} != {fp_disk[:12]}). Usa server.reload con rol "
                "governor (o reinicia el MCP) para tomar la version vigente."
            )
    return CortexOUT.work(
        "server.info ok",
        version_loaded=str(loaded.get("version") or ""),
        version_installed=_installed_version(str(loaded.get("version") or "")),
        source=str(loaded.get("source") or ""),
        fingerprint_loaded=fp_loaded,
        fingerprint_disk=fp_disk,
        files_loaded=int(loaded.get("files") or 0),
        files_disk=int(disk.get("files") or 0),
        primed=primed,
        stale=stale,
        warnings=warnings,
    )


def server_reload(
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Governor-only controlled hot reload of the arqux handler runtime."""
    from ..pulse import record_pulse
    from ..runtime_reload import ReloadError, reload_runtime

    try:
        result: dict[str, Any] = reload_runtime(path=path, ctx=ctx)
    except ReloadError as exc:
        return CortexOUT.error(
            str(exc),
            code="RELOAD_FAILED",
            fingerprint_before=exc.before_fingerprint,
            rollback=exc.rollback_ok,
        )

    agent = (ctx or PermissionContext.from_env()).effective_agent
    warnings: list[str] = []
    pulse_event = ""
    root = _audit_root(path, ctx)
    if root is None:
        warnings.append(
            "PULSE_NOT_RECORDED: no se pudo resolver un proyecto desde el "
            "context pointer ni desde path; la recarga se aplico sin evento PULSE."
        )
    else:
        try:
            pulse_event = record_pulse(
                root,
                task_id="-",
                kind="runtime_reload",
                agent=agent,
                payload=(
                    f"server.reload version={result.get('version', '')} "
                    f"fingerprint={str(result.get('fingerprint_before', ''))[:12]}"
                    f"->{str(result.get('fingerprint_after', ''))[:12]} "
                    f"modules={result.get('modules_reloaded', 0)} "
                    f"changed={result.get('changed', False)}"
                ),
            )
        except Exception as exc:  # noqa: BLE001 — audit failure never undoes reload
            warnings.append(f"PULSE_NOT_RECORDED: {exc}")

    return CortexOUT.work(
        "server.reload ok",
        version=str(result.get("version") or ""),
        source=str(result.get("source") or ""),
        fingerprint_before=str(result.get("fingerprint_before") or ""),
        fingerprint_after=str(result.get("fingerprint_after") or ""),
        modules_reloaded=int(result.get("modules_reloaded") or 0),
        changed=bool(result.get("changed")),
        rebind=result.get("rebind") or {},
        pulse_event=pulse_event,
        warnings=warnings,
    )


handler_schemas = [
    {
        "name": "server.info",
        "fn": server_info,
        "description": (
            "Read-only runtime freshness: loaded vs disk arqux code identity "
            "(version, source, fingerprint), stale flag and CODE_STALE warning. "
            "Never mutates."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Optional path to resolve context (unused, read-only).",
                },
            },
        },
    },
    {
        "name": "server.reload",
        "fn": server_reload,
        "description": (
            "Governor-only controlled hot reload of the arqux handler runtime "
            "in-process: purges/reimports arqux modules (keeping the MCP shell), "
            "rebinds dispatch, preserves the execution key and records PULSE "
            "runtime_reload. Does not restart the MCP stdio connection."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Optional path to resolve the PULSE audit project.",
                },
            },
        },
    },
]
