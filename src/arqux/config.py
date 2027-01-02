"""Runtime configuration loader (CYCLE-26 / BLP-024).

Resolves governed runtime parameters from ``.arqux/config.cortex`` with
precedence ``file > env runtime > default``:

- **file** — the ``value`` attribute of a ``CFG:<name>`` entry in the
  workspace ``.arqux/config.cortex`` (sparse overrides; absent ``value``
  means the parameter is not file-set). Falls back to the packaged
  ``templates/config.cortex`` seed when no workspace file exists.
- **env** — the runtime env alias declared in the schema
  (``ARQUX_TELEMETRY_MAX_BYTES``, ``ARQUX_UI_CLIENT_GRACE``, ...), read per
  call so deployment env keeps working during the transition.
- **default** — the code-level default in ``config_schema.PARAMS``.

Fail-mode (BLP §7.10): an invalid value for a *known* parameter is
fail-closed — :class:`ConfigError` is raised and a PULSE event is recorded
once per unique ``(param, layer, raw)``. ``CFG:*`` entries unknown to the
schema are ignored with a warning (forward tolerance across package
versions). Values are cached per resolved file keyed by
``(mtime_ns, size)`` so two writes inside the same second still invalidate.
"""

from __future__ import annotations

import logging
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import config_schema, template_store
from .config_schema import CONFIG_FILENAME, KIND, ConfigSchemaError

logger = logging.getLogger(__name__)

ORIGIN_FILE = "file"
ORIGIN_ENV = "env"
ORIGIN_DEFAULT = "default"


class ConfigError(ConfigSchemaError):
    """Fail-closed resolution error for a known parameter."""


@dataclass(frozen=True)
class Resolution:
    """Effective value of one parameter plus its provenance."""

    name: str
    value: Any
    origin: str
    spec: config_schema.ParamSpec


@dataclass
class _FileState:
    mtime_ns: int
    size: int
    values: dict[str, Any]
    orphans: list[str]
    schema_version: str | None


# Resolved roots per caller path (stable for the process lifetime).
_roots_cache: dict[str, template_store.Roots] = {}
# Parsed file state per resolved file path, validated by (mtime_ns, size).
_file_cache: dict[str, _FileState] = {}
# Dedup for fail-closed PULSE events: (name, layer, raw_repr).
_pulse_emitted: set[tuple[str, str, str]] = set()
_cache_lock = threading.Lock()


def _roots_for(path: str | Path | None) -> template_store.Roots:
    key = os.fspath(path) if path is not None else "<cwd>"
    cached = _roots_cache.get(key)
    if cached is not None:
        return cached
    root = path if path is not None else os.getcwd()
    roots = template_store.roots_from(root=root)
    _roots_cache[key] = roots
    return roots


def config_path(path: str | Path | None = None) -> Path:
    """Resolve the effective config.cortex path (workspace or packaged)."""
    roots = _roots_for(path)
    if roots.workspace_root is not None:
        candidate = roots.workspace_root / ".arqux" / CONFIG_FILENAME
        if candidate.is_file():
            return candidate
    return template_store.resolve(
        KIND, source="packaged",
        workspace_root=roots.workspace_root,
        project_root=roots.project_root,
    ).path


def _parse_file(file_path: Path) -> _FileState:
    from .cortex.reader import cortex_to_dict

    try:
        stat = file_path.stat()
        text = file_path.read_text(encoding="utf-8")
    except OSError as exc:
        logger.warning("config: cannot read %s: %s", file_path, exc)
        return _FileState(-1, -1, {}, [], None)

    try:
        doc = cortex_to_dict(text)
    except Exception as exc:  # noqa: BLE001 — parse failure is data, not crash
        logger.error("config: parse failure in %s: %s", file_path, exc)
        return _FileState(stat.st_mtime_ns, stat.st_size, {}, [], None)

    values: dict[str, Any] = {}
    orphans: list[str] = []
    schema_version: str | None = None
    for section in doc.get("sections", []):
        for entry in section.get("entries", []):
            if entry.get("sigil") != "CFG":
                continue
            name = entry.get("name", "")
            attrs = entry.get("attrs") or {}
            if name == "cfg_contract":
                continue
            if not config_schema.is_known(name):
                orphans.append(name)
                continue
            if "value" in attrs:
                values[name] = attrs["value"]
            # File-declared metadata is advisory; the code schema is the
            # validation authority (file cannot invent parameters).
    for section in doc.get("sections", []):
        for entry in section.get("entries", []):
            if entry.get("sigil") == "IDN" and entry.get("name") == "runtime_config":
                attrs = entry.get("attrs") or {}
                sv = attrs.get("schema_version")
                schema_version = str(sv) if sv is not None else None

    # Load-time warnings (once per file change, not per resolve()).
    for name in orphans:
        logger.warning(
            "config: unknown CFG parameter %r in %s ignored "
            "(forward tolerance)", name, file_path)
    if schema_version is None:
        logger.warning("config: %s declares no schema_version", file_path)
    elif schema_version != config_schema.SCHEMA_VERSION:
        logger.warning(
            "config: %s schema_version %r != supported %r (tolerant load)",
            file_path, schema_version, config_schema.SCHEMA_VERSION)
    return _FileState(stat.st_mtime_ns, stat.st_size, values, orphans,
                      schema_version)


def _file_state(file_path: Path) -> _FileState:
    key = str(file_path)
    try:
        stat = file_path.stat()
        stamp = (stat.st_mtime_ns, stat.st_size)
    except OSError:
        stamp = (-1, -1)
    with _cache_lock:
        cached = _file_cache.get(key)
        if cached is not None and (cached.mtime_ns, cached.size) == stamp:
            return cached
    state = _parse_file(file_path)
    with _cache_lock:
        _file_cache[key] = state
    return state


def _emit_pulse_once(name: str, layer: str, raw: Any, error: str,
                     project_root: Path | None) -> None:
    marker = (name, layer, repr(raw))
    with _cache_lock:
        if marker in _pulse_emitted:
            return
        _pulse_emitted.add(marker)
    if project_root is None:
        return
    try:
        from .pulse import record_pulse

        record_pulse(
            project_root,
            task_id=None,
            kind="config_error",
            agent="config-loader",
            payload=(f"CONFIG_INVALID name={name} layer={layer} "
                     f"value={raw!r} error={error}"),
        )
    except Exception:  # noqa: BLE001 — audit must never break resolution
        logger.debug("config: PULSE emit failed for %s", name, exc_info=True)


def _fail_closed(name: str, layer: str, raw: Any, exc: ConfigSchemaError,
                 project_root: Path | None) -> None:
    msg = f"CONFIG_INVALID name={name} layer={layer} value={raw!r}: {exc}"
    logger.error("config: %s", msg)
    _emit_pulse_once(name, layer, raw, str(exc), project_root)
    raise ConfigError(msg) from exc


def _validate_layer(name: str, spec: config_schema.ParamSpec, raw: Any,
                    layer: str, project_root: Path | None) -> Any:
    try:
        return config_schema.validate_value(name, raw)
    except ConfigSchemaError as exc:
        _fail_closed(name, layer, raw, exc, project_root)
        raise AssertionError("unreachable")  # pragma: no cover


def resolve(name: str, path: str | Path | None = None) -> Resolution:
    """Resolve one parameter to its effective typed value and origin.

    This is the single read API: ``Resolution`` carries the value, where it
    came from (``file``/``env``/``default``) and the schema spec. Use it
    whenever provenance matters (UI panels, diagnostics, docs). Callers that
    only need the value use :func:`get`, which delegates here.
    """
    spec = config_schema.spec_for(name)
    if spec is None:
        raise ConfigError(f"unknown config parameter: {name!r}")

    roots = _roots_for(path)
    file_path = config_path(path)
    state = _file_state(file_path)

    if name in state.values:
        value = _validate_layer(
            name, spec, state.values[name], ORIGIN_FILE, roots.project_root)
        return Resolution(name=name, value=value, origin=ORIGIN_FILE, spec=spec)

    if spec.env:
        env_raw = os.environ.get(spec.env)
        if env_raw is not None and env_raw != "":
            value = _validate_layer(
                name, spec, env_raw, ORIGIN_ENV, roots.project_root)
            return Resolution(name=name, value=value, origin=ORIGIN_ENV,
                              spec=spec)

    return Resolution(name=name, value=spec.default, origin=ORIGIN_DEFAULT,
                      spec=spec)


def get(name: str, path: str | Path | None = None) -> Any:
    """Effective typed value of *name* (file > env > default).

    Thin wrapper over :func:`resolve` for call sites that only need the
    value. When the origin (which layer supplied the value) or the schema
    spec is needed, call ``resolve`` instead — ``get`` never carries logic
    of its own, so both APIs can never disagree.
    """
    return resolve(name, path=path).value


def file_values(path: str | Path | None = None) -> dict[str, Any]:
    """Raw file-layer overrides currently in effect (validated names only)."""
    state = _file_state(config_path(path))
    return dict(state.values)


def orphans(path: str | Path | None = None) -> list[str]:
    """CFG:* entries in the resolved file unknown to the schema."""
    return list(_file_state(config_path(path)).orphans)


def schema_version(path: str | Path | None = None) -> str | None:
    """schema_version declared by the resolved file, if any."""
    return _file_state(config_path(path)).schema_version


def reload() -> None:
    """Drop all cached roots/file state (invoked by server.reload)."""
    with _cache_lock:
        _roots_cache.clear()
        _file_cache.clear()
        _pulse_emitted.clear()
