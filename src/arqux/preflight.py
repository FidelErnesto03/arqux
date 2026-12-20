"""Read-only machine/product preflight for the ArqUX onboarding kit (BLP-004).

The plan is data, not execution: this module never installs, downloads,
elevates or writes. The bootstrap agent combines it with its own H1 harness
inventory and requests one authorization for the whole remediation plan.
"""

from __future__ import annotations

import importlib.util
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Any

from .connect import (
    HANDLER_COUNT_BASELINE,
    live_handler_count,
    resolve_identity,
    resolve_launcher,
    resolve_workspace,
)
from .onboarding_i18n import msg, resolve_lang

CHECK_IDS = (
    "python",
    "pip",
    "ensurepip",
    "venv",
    "uv",
    "git",
    "arqux_in_path",
    "workspace_governed",
    "workspace_guide",
    "identity_resolution",
    "launcher_resolved",
    "serve_ready",
)

_MIN_PYTHON = (3, 10)


def _spec(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _os_name() -> str:
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def _shell_name() -> str:
    if os.name == "nt":
        return "pwsh" if shutil.which("pwsh") else "cmd"
    shell = os.environ.get("SHELL", "")
    if "zsh" in shell:
        return "zsh"
    if "bash" in shell:
        return "bash"
    return "unknown"


def _check(
    check_id: str, status: str, detail: str, why: str, remediation: str | None = None
) -> dict[str, Any]:
    return {
        "id": check_id,
        "status": status,
        "detail": detail,
        "why": why,
        "remediation": remediation,
    }


def run_preflight(path: str | Path | None = None, lang: str | None = None) -> dict[str, Any]:
    lang = resolve_lang(lang)
    root, arqux_dir = resolve_workspace(path)
    identity = resolve_identity(root, arqux_dir)
    launcher = resolve_launcher()
    count = live_handler_count()

    py_ok = sys.version_info >= _MIN_PYTHON
    checks: list[dict[str, Any]] = [
        _check(
            "python",
            "ok" if py_ok else "missing",
            platform.python_version(),
            msg("preflight_all_ok", lang) if py_ok else msg("preflight_missing", lang),
            None if py_ok else "install_python_3_10_or_newer",
        ),
        _check(
            "pip",
            "ok" if _spec("pip") else "missing",
            "pip" if _spec("pip") else "not available",
            msg("preflight_all_ok" if _spec("pip") else "preflight_missing", lang),
            None if _spec("pip") else "use_uv_user_space",
        ),
        _check(
            "ensurepip",
            "ok" if _spec("ensurepip") else "missing",
            "ensurepip" if _spec("ensurepip") else "not available",
            msg("preflight_all_ok" if _spec("ensurepip") else "preflight_missing", lang),
            None if _spec("ensurepip") else "use_uv_user_space",
        ),
        _check(
            "venv",
            "ok" if _spec("venv") else "missing",
            "venv" if _spec("venv") else "not available",
            msg("preflight_all_ok" if _spec("venv") else "preflight_missing", lang),
            None if _spec("venv") else "skip_venv_ladder_use_uv",
        ),
        _check(
            "uv",
            "ok" if shutil.which("uv") else "missing",
            shutil.which("uv") or "uv not found",
            msg("preflight_all_ok" if shutil.which("uv") else "preflight_missing", lang),
            None if shutil.which("uv") else "install_uv_user_space_verified_bootstrap",
        ),
        _check(
            "git",
            "ok" if shutil.which("git") else "missing",
            shutil.which("git") or "git not found",
            msg("preflight_all_ok" if shutil.which("git") else "preflight_missing", lang),
            None if shutil.which("git") else "install_git_user_or_system",
        ),
        _check(
            "arqux_in_path",
            "ok" if shutil.which("arqux") else "missing",
            shutil.which("arqux") or "arqux not on user program path",
            msg("preflight_all_ok" if shutil.which("arqux") else "preflight_missing", lang),
            None if shutil.which("arqux") else "uv_tool_install_arqux_pinned",
        ),
        _check(
            "workspace_governed",
            "ok" if arqux_dir.is_dir() else "missing",
            str(arqux_dir),
            msg("preflight_all_ok" if arqux_dir.is_dir() else "preflight_missing", lang),
            None if arqux_dir.is_dir() else "arqux_init_workspace",
        ),
        _check(
            "workspace_guide",
            "ok" if (root / "EMPIEZA-AQUI.md").is_file() else "missing",
            str(root / "EMPIEZA-AQUI.md"),
            msg(
                "preflight_all_ok" if (root / "EMPIEZA-AQUI.md").is_file() else "preflight_missing",
                lang,
            ),
            None if (root / "EMPIEZA-AQUI.md").is_file() else "arqux_quickstart_seeds_guide",
        ),
        _check(
            "identity_resolution",
            "ok" if identity else "missing",
            identity.get("source") if identity else "NO_IDENTITY",
            msg("preflight_all_ok" if identity else "connect_no_identity", lang),
            None if identity else "arqux_connect_bind_or_env",
        ),
        _check(
            "launcher_resolved",
            "ok" if launcher else "missing",
            str(launcher) if launcher else "launcher not found",
            msg("preflight_all_ok" if launcher else "connect_launcher_not_found", lang),
            None if launcher else "install_arqux_or_activate_environment",
        ),
        _check(
            "serve_ready",
            "ok" if launcher and count == HANDLER_COUNT_BASELINE else "warn",
            f"handler_count={count} baseline={HANDLER_COUNT_BASELINE}",
            msg(
                "preflight_all_ok"
                if launcher and count == HANDLER_COUNT_BASELINE
                else "connect_verify_failed",
                lang,
            ),
            None if launcher and count == HANDLER_COUNT_BASELINE else "arqux_connect_verify",
        ),
    ]

    by_id = {c["id"]: c for c in checks}
    missing = [c["id"] for c in checks if c["status"] == "missing"]
    remediation_plan: list[dict[str, Any]] = []
    for check_id in missing:
        check = by_id[check_id]
        remediation_plan.append(
            {
                "id": check_id,
                "action": check.get("remediation") or "review_and_prepare",
                "requires_authorization": check_id
                in {
                    "python",
                    "pip",
                    "ensurepip",
                    "venv",
                    "uv",
                    "git",
                    "arqux_in_path",
                    "launcher_resolved",
                },
                "executed_by_product": False,
                "fallback": "single_copyable_command_for_the_user",
            }
        )

    workspace_ready = arqux_dir.is_dir() and (root / "EMPIEZA-AQUI.md").is_file()
    next_command = "arqux connect --json" if workspace_ready and identity else "arqux quickstart"
    return {
        "schema_version": "1",
        "context": {
            "path": str(root),
            "os": _os_name(),
            "arch": platform.machine(),
            "shell": _shell_name(),
            "lang": lang,
        },
        "checks": checks,
        "missing": missing,
        "remediation_plan": remediation_plan,
        "authorization_required": bool(missing),
        "idempotent": True,
        "next": {
            "command": next_command,
            "why": msg("preflight_next", lang),
        },
    }


def format_human(report: dict[str, Any], lang: str | None = None) -> str:
    lang = resolve_lang(lang)
    lines = [msg("preflight_title", lang), ""]
    status_label = {
        "ok": msg("status_ok", lang),
        "missing": msg("status_missing", lang),
        "warn": msg("status_warn", lang),
        "unknown": msg("status_unknown", lang),
    }
    for check in report.get("checks", []):
        label = status_label.get(check.get("status"), check.get("status"))
        lines.append(f"- [{label}] {check['id']}: {check.get('detail', '')}")
    if report.get("missing"):
        lines.extend(["", msg("preflight_missing", lang), ", ".join(report["missing"])])
        lines.append(msg("preflight_authorization", lang))
    else:
        lines.extend(["", msg("preflight_all_ok", lang)])
    lines.extend(["", f"{msg('next_action', lang)}: {report.get('next', {}).get('command', '')}"])
    return "\n".join(lines)
