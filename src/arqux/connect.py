"""Neutral ArqUX connection contract and runtime identity (BLP-004).

This module never reads or writes harness configuration. It emits the neutral
contract that the current agent translates into its own harness, verifies only
the ArqUX side, and optionally persists runtime identity in the workspace.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .constants import ARQUX_DIR, ARQUX_VERSION, PRODUCT_NAME_UPPER
from .onboarding_i18n import msg, resolve_lang

RUNTIME_IDENTITY_FILE = "onboarding.identity.json"

#: Current product handler budget. The live registry is the invariant; this
#: baseline is the declared product value that tests/test_registry.py pins.
#: A legitimate budget change updates both the registry test and this baseline.
#: CYCLE-26 / BLP-024: +4 config.* handlers (list/get/set/validate).
HANDLER_COUNT_BASELINE = 187

REQUIREMENT_IDS = (
    "mcp_server",
    "agents_md_channel",
    "default_workspace",
    "backup_merge",
    "verification",
    "fallback_level1",
)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def resolve_workspace(path: str | Path | None = None) -> tuple[Path, Path]:
    """Return ``(workspace_root, arqux_dir)`` without requiring governance.

    ``find_workspace_root`` returns the ``.arqux`` directory; callers that only
    have a workspace root (or a not-yet-initialized directory) get the same
    layout back as ``root / .arqux``.
    """

    start = Path(path or os.getcwd()).resolve()
    try:
        from .state import find_workspace_root

        found = find_workspace_root(start=str(start))
    except Exception:  # noqa: BLE001 - state discovery has a safe fallback
        found = None

    if found is not None:
        found_path = Path(found)
        if found_path.name == ARQUX_DIR:
            return found_path.parent, found_path
        return found_path, found_path / ARQUX_DIR

    if (start / ARQUX_DIR).is_dir():
        return start, start / ARQUX_DIR
    return start, start / ARQUX_DIR


def resolve_launcher() -> Path | None:
    """Find an absolute, executable ArqUX launcher. No harness candidates."""

    which = shutil.which("arqux")
    if which:
        candidate = Path(which)
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate

    exe_name = "arqux.exe" if os.name == "nt" else "arqux"
    candidates = [
        Path(sys.executable).parent / exe_name,
        Path(sys.executable).parent / "Scripts" / exe_name,
        Path.home() / ".local" / "bin" / exe_name,
    ]
    for candidate in candidates:
        try:
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return candidate.resolve()
        except OSError:
            continue
    return None


def _read_runtime_identity(arqux_dir: Path) -> dict[str, str] | None:
    path = arqux_dir / RUNTIME_IDENTITY_FILE
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    agent_id = str(data.get("agent_id") or "").strip()
    if not agent_id:
        return None
    return {
        "agent_id": agent_id,
        "role": str(data.get("role") or "").strip(),
        "source": "workspace",
        "runtime_file": str(path),
    }


def resolve_identity(
    root: Path | None = None,
    arqux_dir: Path | None = None,
) -> dict[str, str] | None:
    """Resolve identity with precedence: process env > workspace runtime file."""

    env_id = os.environ.get(f"{PRODUCT_NAME_UPPER}_AGENT_ID", "").strip()
    if env_id and env_id != "anonymous":
        role = os.environ.get(f"{PRODUCT_NAME_UPPER}_AGENT_ROLE", "").strip()
        return {
            "agent_id": env_id,
            "role": role or "governor",
            "source": "env",
        }

    if arqux_dir is None:
        if root is None:
            root, arqux_dir = resolve_workspace(None)
        else:
            arqux_dir = Path(root) / ARQUX_DIR
    runtime = _read_runtime_identity(Path(arqux_dir))
    if runtime:
        return runtime
    return None


def live_handler_count() -> int:
    try:
        from .handlers import handler_count

        return int(handler_count())
    except Exception:  # noqa: BLE001 - verification reports the failure, never raises
        return 0


def _requirements(lang: str) -> list[dict[str, str]]:
    texts = {
        "es": {
            "mcp_server": "Registra el servidor MCP de ArqUX por conexión estándar con el lanzador del campo launcher.",
            "agents_md_channel": "Carga AGENTS.md en cada sesión por el canal de gobierno que tu harness ofrezca; si no existe canal, léelo y adopta sus reglas al iniciar.",
            "default_workspace": "Deja el workspace del campo workspace como lugar de trabajo por defecto de las sesiones nuevas, o entrega un lanzador/instrucción verificable si el harness no puede fijarlo.",
            "backup_merge": "Preserva la configuración existente con copia reversible, merge idempotente y solo en los destinos enumerados en la autorización única.",
            "verification": "Verifica con los mecanismos de tu propio harness que el servidor responde, que las instrucciones cargaron y que la identidad resuelve; arqux connect --verify certifica el lado ArqUX.",
            "fallback_level1": "Si tu harness no soporta MCP, trabaja en Nivel 1 con AGENTS.md y la terminal, y dilo en lenguaje llano.",
        },
        "en": {
            "mcp_server": "Register the ArqUX MCP server over standard connection using the launcher from the launcher field.",
            "agents_md_channel": "Load AGENTS.md in every session through the governance channel your harness provides; if none exists, read and adopt it at session start.",
            "default_workspace": "Set the workspace field path as the default working location for new sessions, or provide a verifiable launcher/instruction if the harness cannot set it.",
            "backup_merge": "Preserve existing configuration with a reversible backup, idempotent merge and only the destinations listed in the single authorization.",
            "verification": "Verify with your own harness mechanisms that the server responds, instructions loaded and identity resolves; arqux connect --verify certifies the ArqUX side.",
            "fallback_level1": "If your harness does not support MCP, work at Level 1 with AGENTS.md and the terminal, and say so in plain language.",
        },
    }
    chosen = texts.get(lang, texts["es"])
    return [{"id": rid, "text": chosen[rid]} for rid in REQUIREMENT_IDS]


def build_contract(path: str | Path | None = None, lang: str | None = None) -> dict[str, Any]:
    lang = resolve_lang(lang)
    root, arqux_dir = resolve_workspace(path)
    launcher = resolve_launcher()
    identity = resolve_identity(root, arqux_dir)
    count = live_handler_count()

    identity_values = {
        f"{PRODUCT_NAME_UPPER}_AGENT_ID": identity["agent_id"] if identity else None,
        f"{PRODUCT_NAME_UPPER}_AGENT_ROLE": identity.get("role") if identity else None,
    }
    return {
        "schema_version": "1",
        "product_version": ARQUX_VERSION,
        "launcher": {
            "path": str(launcher) if launcher else None,
            "args": ["serve"],
            "transport": "stdio",
        },
        "workspace": {
            "path": str(root),
            "agents_md": str(root / "AGENTS.md"),
            "guide": str(root / "EMPIEZA-AQUI.md"),
            "arqux_dir": str(arqux_dir),
        },
        "identity": {
            "env_names": [f"{PRODUCT_NAME_UPPER}_AGENT_ID", f"{PRODUCT_NAME_UPPER}_AGENT_ROLE"],
            "values": identity_values,
            "runtime_file": str(arqux_dir / RUNTIME_IDENTITY_FILE),
            "resolution_order": ["env", "workspace_runtime_file", "none_error"],
            "resolved": identity,
        },
        "requirements": _requirements(lang),
        "verification": {
            "command": "arqux connect --verify",
            "checks": [
                "launcher_executable",
                "workspace_governed",
                "agents_md",
                "guide",
                "serve_ready",
                "identity_resolution",
            ],
            "handler_count": count,
            "handler_count_baseline": HANDLER_COUNT_BASELINE,
            "neutral": True,
        },
        "next_action": msg("connect_next", lang),
    }


def verify_contract(path: str | Path | None = None, lang: str | None = None) -> dict[str, Any]:
    lang = resolve_lang(lang)
    root, arqux_dir = resolve_workspace(path)
    launcher = resolve_launcher()
    identity = resolve_identity(root, arqux_dir)
    count = live_handler_count()

    checks = [
        {
            "id": "launcher_executable",
            "ok": launcher is not None,
            "detail": str(launcher) if launcher else msg("connect_launcher_not_found", lang),
        },
        {
            "id": "workspace_governed",
            "ok": arqux_dir.is_dir(),
            "detail": str(arqux_dir),
        },
        {
            "id": "agents_md",
            "ok": (root / "AGENTS.md").is_file(),
            "detail": str(root / "AGENTS.md"),
        },
        {
            "id": "guide",
            "ok": (root / "EMPIEZA-AQUI.md").is_file(),
            "detail": str(root / "EMPIEZA-AQUI.md"),
        },
        {
            "id": "serve_ready",
            "ok": launcher is not None and count == HANDLER_COUNT_BASELINE,
            "detail": f"handler_count={count} baseline={HANDLER_COUNT_BASELINE}",
        },
        {
            "id": "identity_resolution",
            "ok": identity is not None,
            "detail": identity.get("source") if identity else "NO_IDENTITY",
        },
    ]
    ok = all(check["ok"] for check in checks)
    error_code = None
    if not ok:
        if identity is None:
            error_code = "NO_IDENTITY"
        elif launcher is None:
            error_code = "CONNECT_LAUNCHER_NOT_FOUND"
        else:
            error_code = "CONNECT_VERIFY_FAILED"

    return {
        "ok": ok,
        "error_code": error_code,
        "checks": checks,
        "handler_count": count,
        "handler_count_baseline": HANDLER_COUNT_BASELINE,
        "identity": identity,
        "next_action": msg("connect_next", lang) if ok else msg("connect_verify_failed", lang),
    }


def _atomic_write_0600(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".identity-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        with contextlib.suppress(OSError):
            # Windows ACLs are managed by the user profile; POSIX mode is the
            # documented equivalent and is best-effort off Windows.
            os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, path)
        with contextlib.suppress(OSError):
            os.chmod(path, 0o600)
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(tmp_name)
        raise


def bind_identity(
    agent_id: str,
    role: str,
    path: str | Path | None = None,
    lang: str | None = None,
) -> dict[str, Any]:
    lang = resolve_lang(lang)
    agent_id = (agent_id or "").strip()
    role = (role or "").strip() or "governor"
    if not agent_id:
        return {
            "status": "error",
            "error_code": "NO_IDENTITY",
            "message": msg("connect_no_identity", lang),
        }

    root, arqux_dir = resolve_workspace(path)
    runtime_path = arqux_dir / RUNTIME_IDENTITY_FILE
    payload = {
        "schema_version": "1",
        "agent_id": agent_id,
        "role": role,
        "updated_at": _now(),
        "source": "arqux connect --bind",
    }

    if runtime_path.is_file():
        try:
            existing = json.loads(runtime_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            existing = None
        if existing and all(existing.get(k) == payload[k] for k in ("agent_id", "role")):
            return {
                "status": "unchanged",
                "path": str(runtime_path),
                "identity": payload,
                "message": msg("connect_unchanged", lang),
            }

    _atomic_write_0600(runtime_path, payload)
    return {
        "status": "bound",
        "path": str(runtime_path),
        "identity": payload,
        "message": msg("connect_bound", lang),
    }
