"""In-process hot reload of the arqux handler runtime (CYCLE-26 / BLP-001).

The MCP shell module (``arqux.server``) stays loaded; every other
``arqux.*`` module (except the execution identity module, whose ContextVar
must survive across reloads) is purged from ``sys.modules`` and reimported
from disk, then the shell dispatch tables are rebuilt in place. The
authoritative execution key is captured before the purge and rebound on the
``arqux.execution`` module so session/timelog identity survives the reload.

Any failure during reimport/rebind rolls the module graph and dispatch
back to the previous state and raises :class:`ReloadError`.
"""

from __future__ import annotations

import importlib
import sys
import threading
from typing import Any

SHELL_MODULES: frozenset[str] = frozenset({"arqux", "arqux.server"})
_POST_IMPORT_MODULES: tuple[str, ...] = (
    "arqux.timelog_store",
    "arqux.handlers.session_context",
)
_EXECUTION_MODULE = "arqux.execution"
_STATE_MODULE = "arqux.runtime_state"
# The execution module is identity state, not handler code: its ContextVar is
# bound in the server's main context at build time and every request task
# inherits that binding from the shared variable object. Purging it creates a
# brand-new ContextVar, so sibling/later request tasks would read None and
# session mutations would fail with SESSION_BINDING_REQUIRED. Keep it loaded.
_KEEP_MODULES: frozenset[str] = SHELL_MODULES | frozenset({_EXECUTION_MODULE})


class ReloadError(RuntimeError):
    """Reload failed; module graph and dispatch were rolled back when possible."""

    def __init__(
        self,
        message: str,
        *,
        before_fingerprint: str = "",
        rollback_ok: bool = False,
    ) -> None:
        super().__init__(message)
        self.before_fingerprint = before_fingerprint
        self.rollback_ok = rollback_ok


def reload_package(
    package_name: str,
    *,
    keep: frozenset[str] = frozenset(),
) -> int:
    """Purge and reimport *package_name* (and its submodules), keeping *keep*."""
    prefix = f"{package_name}."
    names = [
        name
        for name in list(sys.modules)
        if (name == package_name or name.startswith(prefix)) and name not in keep
    ]
    for name in sorted(names, key=lambda item: item.count("."), reverse=True):
        sys.modules.pop(name, None)
    importlib.invalidate_caches()
    importlib.import_module(package_name)
    return len(names)


def _snapshot_modules(keep: frozenset[str]) -> dict[str, Any]:
    return {
        name: module
        for name, module in list(sys.modules.items())
        if (name == "arqux" or name.startswith("arqux.")) and name not in keep
    }


def _rollback(
    shell: Any,
    saved_modules: dict[str, Any],
    saved_key: str | None,
    before: dict[str, Any],
) -> bool:
    try:
        for name in [
            name
            for name in list(sys.modules)
            if (name == "arqux" or name.startswith("arqux."))
            and name not in _KEEP_MODULES
        ]:
            sys.modules.pop(name, None)
        sys.modules.update(saved_modules)
        for name, module in saved_modules.items():
            parent_name, _, child = name.rpartition(".")
            parent = sys.modules.get(parent_name)
            if parent is not None and child:
                setattr(parent, child, module)
        importlib.invalidate_caches()
        shell.rebind_dispatch()
        fresh_exec = importlib.import_module(_EXECUTION_MODULE)
        if saved_key is not None:
            fresh_exec.bind_execution_key(saved_key)
        fresh_state = importlib.import_module(_STATE_MODULE)
        fresh_state.set_loaded(before)
        return True
    except Exception:  # noqa: BLE001 — rollback must never mask the original error
        return False


def _get_reload_lock(shell: Any) -> threading.RLock:
    lock = getattr(shell, "_RUNTIME_RELOAD_LOCK", None)
    if lock is None:
        lock = threading.RLock()
        shell._RUNTIME_RELOAD_LOCK = lock
    return lock


def reload_runtime(
    path: str | None = None,
    ctx: Any = None,
) -> dict[str, Any]:
    """Reload the arqux handler runtime in-process and return its report."""
    shell = importlib.import_module("arqux.server")
    lock = _get_reload_lock(shell)
    with lock:
        state_mod = importlib.import_module(_STATE_MODULE)
        before = state_mod.loaded_snapshot() or state_mod.snapshot()
        before_fp = str(before.get("fingerprint") or "")
        saved_key = importlib.import_module(_EXECUTION_MODULE).authoritative_execution_key()
        saved_modules = _snapshot_modules(_KEEP_MODULES)
        try:
            importlib.invalidate_caches()
            removed = reload_package("arqux", keep=_KEEP_MODULES)
            importlib.import_module("arqux.handlers")
            for extra in _POST_IMPORT_MODULES:
                importlib.import_module(extra)
            rebind = shell.rebind_dispatch()
            fresh_exec = importlib.import_module(_EXECUTION_MODULE)
            if saved_key is not None:
                fresh_exec.bind_execution_key(saved_key)
            fresh_state = importlib.import_module(_STATE_MODULE)
            after = fresh_state.snapshot()
            fresh_state.set_loaded(after)
            return {
                "version": after.get("version", ""),
                "source": after.get("source", ""),
                "fingerprint_before": before_fp,
                "fingerprint_after": after.get("fingerprint", ""),
                "modules_reloaded": removed,
                "changed": before_fp != after.get("fingerprint", ""),
                "rebind": rebind,
            }
        except Exception as exc:
            rollback_ok = _rollback(shell, saved_modules, saved_key, before)
            raise ReloadError(
                f"{type(exc).__name__}: {exc}",
                before_fingerprint=before_fp,
                rollback_ok=rollback_ok,
            ) from exc
