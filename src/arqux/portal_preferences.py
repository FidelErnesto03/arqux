"""Versioned, conditional persistence for the local Workbench. No governance writes."""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Any

from . import config as runtime_config

# The listener already owns ServeLock. Also serialize concurrent HTTP threads.
_LOCK = threading.RLock()
_TOP = {"schema_version", "tabs", "active", "next", "favorites", "recent", "compare", "showHidden", "prefs", "saved_at"}
_PREF = {"palette", "accent", "scale", "family", "ink", "muted", "theme", "workbench"}
_ENUMS = {
    "density": ("compact", "comfortable"),
    "motion": ("system", "reduce"), "interval": (0, 15000, 30000, 60000, 300000),
}
# BLP-009: locale accepts any short BCP-47-like pack code (i18n/<code>.mjs);
# the registry, not this validator, knows the available languages.
_LOCALE = re.compile(r"[a-z]{2,3}(-[a-zA-Z0-9]{2,8}){0,2}")
_ROUTES = {"id", "project", "view", "filter", "scroll", "page", "tracePage", "traceTab", "knowledgeTab", "selCycle", "issueProject", "issueStatus", "issueSeverity", "selIssue", "traceEvent", "traceIssue", "compare", "brainMode", "contractViewMode", "identityMode", "knowledgeCapMode", "portfolioMode", "portfolioId", "portfolioMetric", "portfolioLimit", "sourceOpen"}


def _key(value: Any) -> bool:
    return isinstance(value, str) and bool(re.fullmatch(r"[a-z][a-z0-9.-]{0,86}", value))


def _workbench(w: Any) -> bool:
    if not isinstance(w, dict) or set(w) - {*_ENUMS, "locale", "groups", "version"}:
        return False
    if type(w.get("version")) is not int or w["version"] != 1:
        return False
    for name, allowed in _ENUMS.items():
        if name in w and (type(w[name]) is not type(allowed[0]) or w[name] not in allowed):
            return False
    if "locale" in w and not (
        isinstance(w["locale"], str) and _LOCALE.fullmatch(w["locale"])
    ):
        return False
    groups = w.get("groups", {})
    if not isinstance(groups, dict) or len(groups) > 96:
        return False
    for name, group in groups.items():
        if not _key(name) or not isinstance(group, dict) or set(group) - {"order", "hidden", "collapsed", "wide"}:
            return False
        for ids in group.values():
            if not isinstance(ids, list) or len(ids) > 128 or not all(map(_key, ids)) or len(set(ids)) != len(ids):
                return False
    return True


def _strings(items: Any) -> bool:
    return isinstance(items, list) and all(isinstance(s, str) and 0 < len(s) <= 4096 for s in items)


def _validate(data: Any) -> bool:
    if not isinstance(data, dict) or set(data) - _TOP:
        return False
    if type(data.get("schema_version", 1)) is not int or data.get("schema_version", 1) != 1:
        return False
    prefs = data.get("prefs", {})
    if not isinstance(prefs, dict):
        return False
    if "workbench" not in prefs:
        return True  # Existing V7 documents remain readable and migratable.
    if set(prefs) - _PREF or not _workbench(prefs["workbench"]):
        return False
    for k in ("ink", "muted", "accent"):
        if k in prefs and (not isinstance(prefs[k], str) or not re.fullmatch(r"(?:#[0-9A-Fa-f]{6})?", prefs[k])):
            return False
    if prefs.get("scale", 100) not in (90, 100, 110, 125):
        return False
    for k in ("palette", "family", "theme"):
        if k in prefs and not _key(prefs[k]):
            return False
    for k in ("favorites", "recent", "compare"):
        if k in data and data[k] is not None and not _strings(data[k]):
            return False
    if "showHidden" in data and type(data["showHidden"]) is not bool:
        return False
    if "saved_at" in data and (not isinstance(data["saved_at"], str) or len(data["saved_at"]) > 48):
        return False
    tabs = data.get("tabs", [])
    if not isinstance(tabs, list):
        return False
    known = set()
    for tab in tabs:
        if not isinstance(tab, dict) or set(tab) != {"id", "pos", "stack"}:
            return False
        if type(tab["id"]) is not int or tab["id"] < 1 or tab["id"] in known:
            return False
        known.add(tab["id"])
        stack = tab["stack"]
        if not isinstance(stack, list) or type(tab["pos"]) is not int or not 0 <= tab["pos"] < len(stack):
            return False
        for row in stack:
            if not isinstance(row, dict) or set(row) - _ROUTES or not _strings([row.get("id")]):
                return False
            for k, v in row.items():
                if k == "compare":
                    if not _strings(v) or len(v) != 2:
                        return False
                elif k in {"scroll","page","tracePage","portfolioLimit"}:
                    if type(v) is not int or not 0 <= v < 2**31:
                        return False
                elif k == "sourceOpen":
                    if type(v) is not bool:
                        return False
                elif not isinstance(v, str) or len(v) > 4096:
                    return False
    return not (
        known
        and (
            type(data.get("active")) is not int
            or data["active"] not in known
            or type(data.get("next")) is not int
            or data["next"] <= max(known)
        )
    )


def _read(path: Path) -> tuple[dict[str, Any] | None, str]:
    if path.is_symlink():
        raise ValueError("invalid file")
    try:
        with path.open("rb") as stream:
            body = stream.read(int(runtime_config.get("portal.max_prefs_bytes", path=path)) + 1)
    except FileNotFoundError:
        return None, '"empty"'
    if len(body) > int(runtime_config.get("portal.max_prefs_bytes", path=path)):
        raise ValueError("state too large")
    value = json.loads(body.decode("utf-8"))
    if not _validate(value):
        raise ValueError("unknown format")
    return value, '"' + hashlib.sha256(body).hexdigest() + '"'


def portal_state(path: Path, body: bytes | None = None, match: str | None = None) -> tuple[int, dict, str]:
    """Atomic compare and replace. A malformed or future document is never overwritten."""
    with _LOCK:
        try:
            old, tag = _read(path)
        except (OSError, ValueError, RecursionError):
            return 409, {"error": "state-unreadable"}, ""
        if body is None:
            return 200, {"ok": True, "state": old, "etag": tag}, tag
        if not 0 < len(body) <= int(runtime_config.get("portal.max_prefs_bytes", path=path)):
            return 413, {"error": "state-size"}, tag
        try:
            new = json.loads(body.decode("utf-8"))
            if isinstance(new, dict) and set(new) - _TOP:
                return 400, {"error": "unknown state keys"}, tag
            if isinstance(new, dict):
                version = new.get("schema_version", 1)
                if type(version) is not int or version != 1:
                    return 400, {"error": "unsupported schema_version"}, tag
            if not _validate(new):
                raise ValueError
            new["schema_version"] = 1
            raw = json.dumps(new, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
        except (ValueError, RecursionError):
            return 400, {"error": "invalid-state"}, tag
        if len(raw) > int(runtime_config.get("portal.max_prefs_bytes", path=path)):
            return 413, {"error": "state-size"}, tag
        if match is None and any("workbench" in (d or {}).get("prefs", {}) for d in (old, new)):
            return 428, {"error": "revision-required"}, tag
        if match is not None and match != tag:
            return 412, {"error": "state-changed"}, tag
        if old and "workbench" in old.get("prefs", {}) and "workbench" not in new.get("prefs", {}):
            return 409, {"error": "state-downgrade"}, tag
        tmp = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".portal-state.", delete=False) as f:
                tmp = Path(f.name)
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            os.chmod(tmp, 0o600)
            os.replace(tmp, path)
        except OSError:
            return 500, {"error": "state-write-failed"}, tag
        finally:
            if tmp is not None:
                with contextlib.suppress(OSError):
                    tmp.unlink(missing_ok=True)
        tag = '"' + hashlib.sha256(raw).hexdigest() + '"'
        return 200, {"ok": True, "saved": True, "etag": tag}, tag
