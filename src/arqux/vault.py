"""Governed per-project credential vault (BLP-009).

Design rules:
- The encrypted vault is the only place a value lives. The plaintext index holds
  names and timestamps, never values or value-derived hashes.
- MCP handlers read the index only; they never load the master key or decrypt.
- Writes require a TTY. Agents request a credential and the human fulfills it.
- Policy is deny-by-default and is evaluated before decryption.
"""

from __future__ import annotations

import base64
import contextlib
import fnmatch
import getpass
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .constants import ARQUX_DIR, BRAIN_CORTEX
from .core.primitives import parse_attrs
from .state import find_project_root, find_workspace_root

try:  # optional dependency: the rest of ArqUX keeps working without it
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    _HAS_CRYPTO = True
except ImportError:  # pragma: no cover - exercised only without the extra
    AESGCM = None  # type: ignore[assignment]
    _HAS_CRYPTO = False

VAULT_VERSION = 1
SCHEMA_VERSION = 3
VAULT_DIR = "vault"
VAULT_FILE = "vault.enc"
VAULT_INDEX = "vault.index"
BINDINGS_FILE = "bindings.cortex"
POLICY_FILE = "vault-policy.cortex"
USAGE_FILE = "usage.json"
USAGE_CORTEX = "usage.cortex"
REQUESTS_DIR = "requests"
IMPORTS_DIR = "imports"
USED_DIR = "used"
KEY_ENV = "ARQUX_VAULT_KEY_FILE"
AGENT_ENV = "ARQUX_AGENT_ID"
EXECUTION_ENV = "ARQUX_EXECUTION_KEY"

_KEY_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
_ENV_NAME_RE = re.compile(r"^[A-Z_][A-Z0-9_]*$")
_KIND_ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_FIELD_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_BINDING_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]*$")
_POL_RE = re.compile(r"^POL:([\w.-]+)\{([^}\n]*)\}", re.MULTILINE)
_CTX_RE = re.compile(r"CTX:([^{}\n]+)\{([^}\n]*)\}")
_SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "fish", "env", "xargs", "find"}
_FORBIDDEN_BINARIES = {
    "sh", "bash", "zsh", "dash", "ksh", "fish", "env", "xargs",
    "find", "busybox",
}
_IS_POSIX = os.name == "posix"


def _current_uid() -> int:
    """Return the effective uid on POSIX; Windows has no uid model."""
    geteuid = getattr(os, "geteuid", None)
    return int(geteuid()) if callable(geteuid) else 0


GRANTS_FILE = "grants.cortex"
_GRANT_ID_RE = re.compile(r"^GRT-[0-9a-f]{12}$")
#: Wildcard grant sentinel: authorizes exec for any non-shell binary.
_OPEN_BINARY = "*"

#: Token slot marker for `vault proxy --header` templates.
_PROXY_SECRET_TOKEN = "{SECRET}"
_PROXY_HOST_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?(:\d{1,5})?$")
_PROXY_HEADER_NAME_RE = re.compile(r"^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$")
_PROXY_HOP_BY_HOP = frozenset({
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailer", "transfer-encoding", "upgrade", "host",
})
_PROXY_FIELD_PREFERENCE = (
    "token", "api_key", "key", "secret", "password", "client_secret", "dsn",
)

#: Environment variables that env_map/bindings may never inject or override.
_FORBIDDEN_ENV_NAMES = frozenset({
    "PATH", "LD_PRELOAD", "LD_LIBRARY_PATH", "PYTHONPATH", "NODE_OPTIONS",
    "HOME", "SHELL", "BASH_ENV", "ENV", "CDPATH",
})
_FORBIDDEN_ENV_PREFIXES = ("ARQUX_", "DYLD_")


def validate_env_name(env_name: str) -> str:
    """Validate an environment variable name against syntax and the denylist."""
    name = str(env_name or "").strip()
    if not _ENV_NAME_RE.match(name):
        raise VaultError(
            "VAULT_ENV_INVALID",
            f"invalid environment variable name {name!r}",
        )
    if name in _FORBIDDEN_ENV_NAMES or name.startswith(_FORBIDDEN_ENV_PREFIXES):
        raise VaultError(
            "VAULT_ENV_FORBIDDEN",
            f"environment variable {name!r} is reserved and cannot be injected",
        )
    return name


def _canonical_value(value: Any, *, multiline: bool) -> str:
    text = str(value)
    if multiline:
        return text.replace("\r\n", "\n").replace("\r", "\n")
    return text


#: Credential shapes (BLP-010, v3 in BLP-001 CYCLE-24). Each field is
#: encrypted inside the same entry; only the field *names* reach the index.
CREDENTIAL_KINDS: dict[str, dict[str, Any]] = {
    "token": {
        "description": "API key or single token",
        "required": ("token",),
        "optional": (),
        "env": {"token": "{name}"},
        "fields": {"token": {"secret": True, "multiline": False}},
    },
    "user_password": {
        "description": "Username and password pair",
        "required": ("username", "password"),
        "optional": (),
        "env": {"username": "{name}_USER", "password": "{name}_PASS"},
        "fields": {
            "username": {"secret": False, "multiline": False},
            "password": {"secret": True, "multiline": False},
        },
    },
    "client_secret": {
        "description": "OAuth client id and secret",
        "required": ("client_id", "client_secret"),
        "optional": (),
        "env": {"client_id": "{name}_CLIENT_ID", "client_secret": "{name}_CLIENT_SECRET"},
        "fields": {
            "client_id": {"secret": False, "multiline": False},
            "client_secret": {"secret": True, "multiline": False},
        },
    },
    "private_key": {
        "description": "Private key (PEM/SSH) with optional passphrase",
        "required": ("private_key",),
        "optional": ("passphrase",),
        "env": {"private_key": "{name}_PRIVATE_KEY", "passphrase": "{name}_PASSPHRASE"},
        "fields": {
            "private_key": {"secret": True, "multiline": True},
            "passphrase": {"secret": True, "multiline": False},
        },
    },
    "certificate": {
        "description": "X.509 certificate bundle (PEM), optional key and chain",
        "required": ("certificate",),
        "optional": ("private_key", "chain", "passphrase"),
        "env": {
            "certificate": "{name}_CERT",
            "private_key": "{name}_KEY",
            "chain": "{name}_CHAIN",
            "passphrase": "{name}_PASSPHRASE",
        },
        "fields": {
            "certificate": {"secret": True, "multiline": True},
            "private_key": {"secret": True, "multiline": True},
            "chain": {"secret": False, "multiline": True},
            "passphrase": {"secret": True, "multiline": False},
        },
    },
    "connection_string": {
        "description": "Connection string or DSN",
        "required": ("dsn",),
        "optional": (),
        "env": {"dsn": "{name}"},
        "fields": {"dsn": {"secret": True, "multiline": False}},
    },
}


def _kind_catalog_entry(kind: str) -> dict[str, Any]:
    spec = CREDENTIAL_KINDS[kind]
    fields: list[dict[str, Any]] = []
    for field in list(spec["required"]) + list(spec["optional"]):
        meta = dict((spec.get("fields") or {}).get(field, {}))
        fields.append({
            "name": field,
            "required": field in spec["required"],
            "secret": bool(meta.get("secret", False)),
            "multiline": bool(meta.get("multiline", False)),
        })
    return {
        "id": kind,
        "description": spec.get("description", ""),
        "fields": fields,
        "env_map_default": dict(spec.get("env") or {}),
    }


def kind_catalog() -> dict[str, Any]:
    """Return the read-only credential kind catalog (no values)."""
    return {
        "schema_version": 1,
        "kinds": [_kind_catalog_entry(kind) for kind in sorted(CREDENTIAL_KINDS)],
    }


def register_kind(
    kind_id: str,
    *,
    fields: list[dict[str, Any]] | tuple[dict[str, Any], ...],
    env_map_default: dict[str, str] | None = None,
    description: str = "",
) -> dict[str, Any]:
    """Register an extensible credential kind (metadata only).

    Each field declares ``name`` plus optional ``required`` (default True),
    ``secret`` and ``multiline`` booleans. ``env_map_default`` maps field names
    to env variable templates; missing templates default to ``{name}`` (single
    field) or ``{name}_<FIELD>``.
    """
    kind = str(kind_id or "").strip().lower()
    if not _KIND_ID_RE.match(kind):
        raise VaultError("VAULT_KIND_INVALID", f"invalid kind id {kind_id!r}")
    if kind in CREDENTIAL_KINDS:
        raise VaultError("VAULT_KIND_INVALID", f"credential kind {kind!r} already registered")
    if not isinstance(fields, (list, tuple)) or not fields:
        raise VaultError("VAULT_KIND_INVALID", "register_kind requires a non-empty fields list")
    required: list[str] = []
    optional: list[str] = []
    metadata: dict[str, dict[str, bool]] = {}
    for raw in fields:
        if not isinstance(raw, dict) or not raw.get("name"):
            raise VaultError("VAULT_KIND_INVALID", "each field requires a name")
        fname = str(raw["name"]).strip()
        if not _FIELD_NAME_RE.match(fname) or fname in metadata:
            raise VaultError("VAULT_KIND_INVALID", f"invalid or duplicate field {fname!r}")
        metadata[fname] = {
            "secret": bool(raw.get("secret", False)),
            "multiline": bool(raw.get("multiline", False)),
        }
        is_required = bool(raw.get("required", True))
        (required if is_required else optional).append(fname)
    all_fields = required + optional
    defaults: dict[str, str] = {}
    provided = dict(env_map_default or {})
    unknown_env = sorted(set(provided) - set(all_fields))
    if unknown_env:
        raise VaultError("VAULT_ENV_INVALID", f"env_map_default has unknown fields: {unknown_env}")
    for fname in all_fields:
        template = provided.get(fname)
        if not template:
            template = "{name}" if len(all_fields) == 1 else "{name}_" + fname.upper()
        template = str(template)
        try:
            sample = template.format(name="CREDENTIAL") if "{" in template else template
        except (KeyError, IndexError, ValueError) as exc:
            raise VaultError("VAULT_ENV_INVALID", f"invalid env template for {fname!r}: {template}") from exc
        validate_env_name(sample)
        defaults[fname] = template
    CREDENTIAL_KINDS[kind] = {
        "description": description,
        "required": tuple(required),
        "optional": tuple(optional),
        "env": defaults,
        "fields": metadata,
    }
    return _kind_catalog_entry(kind)


def _validate_kind(kind: str) -> str:
    kind = (kind or "token").strip().lower()
    if kind not in CREDENTIAL_KINDS:
        raise VaultError(
            "VAULT_KIND_INVALID",
            f"unknown credential kind {kind!r}; valid: {sorted(CREDENTIAL_KINDS)}",
        )
    return kind


def _default_env_map(name: str, kind: str) -> dict[str, str]:
    spec = CREDENTIAL_KINDS[kind]
    return {field: template.format(name=name) for field, template in spec["env"].items()}


def _validate_env_map(
    name: str, kind: str, env_map: dict[str, Any] | None
) -> dict[str, str]:
    spec = CREDENTIAL_KINDS[kind]
    allowed = set(spec["required"]) | set(spec["optional"])
    merged = _default_env_map(name, kind)
    if env_map is not None:
        if not isinstance(env_map, dict):
            raise VaultError("VAULT_ENV_INVALID", "env_map must be an object of field->env var")
        for field, env_name in env_map.items():
            field = str(field)
            if field not in allowed:
                raise VaultError(
                    "VAULT_ENV_INVALID",
                    f"env_map references field {field!r} not declared for kind {kind!r}",
                )
            merged[field] = validate_env_name(str(env_name))
    seen: dict[str, str] = {}
    result: dict[str, str] = {}
    for field, env_name in merged.items():
        if field not in allowed:
            continue
        validate_env_name(env_name)
        if env_name in seen and seen[env_name] != field:
            raise VaultError(
                "VAULT_ENV_COLLISION",
                f"environment variable {env_name!r} is mapped twice: {seen[env_name]} and {field}",
            )
        seen[env_name] = field
        result[field] = env_name
    return result


def _normalize_entry(name: str, entry: dict[str, Any]) -> dict[str, Any]:
    """Upgrade a v1/v2 entry to the typed v3 shape in memory.

    The encrypted envelope version is unchanged (AAD compatibility); the entry
    gains ``kind``/``fields``/``env_map``/``version:3`` and keeps ``value`` for
    token entries so BLP-009 readers and tests continue to work.
    """
    if not isinstance(entry, dict):
        raise VaultError("VAULT_CORRUPT", f"credential {name} is malformed")
    kind = str(entry.get("kind") or "token").lower()
    if kind not in CREDENTIAL_KINDS:
        raise VaultError("VAULT_KIND_INVALID", f"credential {name} has unknown kind {kind!r}")
    spec = CREDENTIAL_KINDS[kind]
    meta_fields = spec.get("fields") or {}
    fields = entry.get("fields")
    if not isinstance(fields, dict) or not fields:
        value = entry.get("value")
        fields = {"token": str(value)} if value is not None else {}
    fields = {
        str(k): _canonical_value(
            v, multiline=bool((meta_fields.get(str(k)) or {}).get("multiline"))
        )
        for k, v in fields.items()
    }
    env_map = entry.get("env_map")
    if not isinstance(env_map, dict) or not env_map:
        env_map = _default_env_map(name, kind)
    else:
        env_map = {str(k): str(v) for k, v in env_map.items()}
    entry["kind"] = kind
    entry["fields"] = fields
    entry["env_map"] = env_map
    entry["version"] = SCHEMA_VERSION
    if kind == "token" and "value" not in entry:
        entry["value"] = fields.get("token", "")
    return entry


def _entry_fields(name: str, entry: dict[str, Any]) -> dict[str, str]:
    return _normalize_entry(name, entry)["fields"]


def _entry_env(name: str, entry: dict[str, Any]) -> dict[str, str]:
    """Map a typed entry to ``ENV_VAR -> value`` without ever logging values."""
    entry = _normalize_entry(name, entry)
    fields = entry["fields"]
    env_map = entry["env_map"]
    out: dict[str, str] = {}
    seen: dict[str, str] = {}
    for field, env_name in env_map.items():
        env_name = validate_env_name(str(env_name))
        if field not in fields:
            continue
        if env_name in seen and seen[env_name] != field:
            raise VaultError(
                "VAULT_ENV_COLLISION",
                f"environment variable {env_name!r} is mapped twice: {seen[env_name]} and {field}",
            )
        seen[env_name] = field
        out[env_name] = str(fields[field])
    return out


def _primary_value(name: str, entry: dict[str, Any]) -> str:
    entry = _normalize_entry(name, entry)
    fields = entry["fields"]
    for candidate in ("token", "password", "client_secret", "private_key", "certificate", "dsn"):
        if candidate in fields:
            return str(fields[candidate])
    return str(next(iter(fields.values()), ""))


def grants_path(project_root: Path) -> Path:
    return vault_dir(project_root) / GRANTS_FILE


def load_grants(project_root: Path) -> list[dict[str, Any]]:
    path = grants_path(project_root)
    if not path.exists():
        return []
    try:
        from .cortex.reader import cortex_to_dict

        doc = cortex_to_dict(_secure_read(path).decode())
    except VaultError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise VaultError("VAULT_GRANT_INVALID", f"grants file is unreadable: {exc}") from exc
    grants: list[dict[str, Any]] = []
    for section in doc.get("sections", []):
        for entry in section.get("entries", []):
            if entry.get("sigil") != "GRT":
                continue
            attrs = entry.get("attrs")
            if isinstance(attrs, dict):
                grants.append({str(k): v for k, v in attrs.items()})
    return grants


def save_grants(project_root: Path, grants: list[dict[str, Any]]) -> None:
    from .cortex.writer import write_cortex_from_json

    entries = []
    for grant in grants:
        attrs = {k: v for k, v in grant.items() if v not in ("", None)}
        entries.append({"sigil": "GRT", "name": str(grant["id"]), "attrs": attrs})
    doc = {"sections": [{"id": "$1", "title": "GRANTS", "entries": entries, "comments": []}]}
    path = grants_path(project_root)
    _secure_write(path, write_cortex_from_json(doc).encode())
    try:
        from .integrity import record_governance_write

        record_governance_write(path, force=True)
    except Exception:  # noqa: BLE001
        pass


def _session_state(project_root: Path, ses_ref: str) -> str:
    """'open'|'closed'|'' for a session ref, read from its timelog record."""
    from .session_identity import SESSION_ID_RE

    if not SESSION_ID_RE.match(str(ses_ref or "").strip()):
        # Session refs are SES<digits>. Anything else would be a glob/traversal
        # pattern, never a session record: fail closed.
        return ""
    timelog_dir = project_root / ARQUX_DIR / "timelog"
    try:
        for timelog in sorted(timelog_dir.glob(f"{ses_ref}_*.cortex")):
            try:
                text = timelog.read_text(encoding="utf-8", errors="replace")
            except OSError:
                return ""
            match = re.search(r'ACT:session_\w+\{[^}]*state:"(open|closed)"', text)
            return match.group(1) if match else ""
    except (OSError, ValueError):
        pass
    return ""


def _associated_projects(project_root: Path) -> list[tuple[str, Path]]:
    """``(name, root)`` pairs sharing one credential scope.

    The project plus its registered subprojects (a parent's credentials
    authorize its subprojects — Architect decision, EXPERTA 2026-12-29), so a
    session boundary or an execution context may live in the project or in a
    registered project nested under it. The identity is the REGISTERED project
    name — what execution contexts, handlers and grants record — never the
    directory basename (a registry name may differ from the folder and two
    subprojects can share a basename).
    """
    root = project_root.resolve()
    projects: list[tuple[str, Path]] = [(root.name, root)]
    ws_gov = find_workspace_root(start=str(root))
    if ws_gov is None:
        return projects
    try:
        from .state import list_registered_projects

        entries = list_registered_projects(ws_gov)
    except Exception:  # noqa: BLE001 - registry read must not break the vault check
        return projects
    for entry in entries:
        raw = str(entry.get("path") or "").strip()
        name = str(entry.get("name") or "").strip()
        if not raw or not name:
            continue
        candidate = Path(raw).resolve()
        if candidate == root:
            projects[0] = (name, root)
            continue
        if root not in candidate.parents:
            continue
        if not (candidate / ARQUX_DIR / BRAIN_CORTEX).is_file():
            continue
        if all(existing != candidate for _, existing in projects):
            projects.append((name, candidate))
    return projects


def _associated_project_roots(project_root: Path) -> list[Path]:
    return [root for _, root in _associated_projects(project_root)]


def project_in_scope(project_root: Path, project_name: str) -> bool:
    """True when *project_name* is the project or one of its subprojects."""
    wanted = str(project_name or "").strip().casefold()
    if not wanted:
        return False
    return any(
        name.casefold() == wanted for name, _ in _associated_projects(project_root)
    )


def open_sessions_in_scope(project_root: Path) -> list[dict[str, str]]:
    """Open sessions of the project and its associated subprojects.

    State comes from the timelog record (the same source ``_session_state``
    consults); metadata comes from the owning project's brain SESSIONS entry.
    """
    from .session_identity import list_sessions

    sessions: list[dict[str, str]] = []
    for project_name, root in _associated_projects(project_root):
        try:
            metas = {s["session_id"]: s for s in list_sessions(root)}
        except Exception:  # noqa: BLE001 - metadata is optional, the timelog decides
            metas = {}
        timelog_dir = root / ARQUX_DIR / "timelog"
        try:
            timelogs = sorted(timelog_dir.glob("SES*_*.cortex"))
        except OSError:
            timelogs = []
        seen: set[str] = set()
        for timelog in timelogs:
            ses_id = timelog.name.split("_", 1)[0]
            if ses_id in seen:
                continue
            seen.add(ses_id)
            if _session_state(root, ses_id) != "open":
                continue
            meta = metas.get(ses_id, {})
            # BLP-006: the brain SES entry is a second authority. A session
            # whose brain entry is closed is not listed even when a pending
            # close left the timelog open; a legacy timelog without an entry
            # keeps the historical timelog verdict.
            if meta and str(meta.get("state") or "") != "open":
                continue
            sessions.append({
                "id": ses_id,
                "project": project_name,
                "agent": str(meta.get("agent") or ""),
                "opened_at": str(meta.get("date") or ""),
                "scope": str(meta.get("scope") or ""),
                "execution": str(meta.get("execution") or ""),
            })
    return sessions


def _locate_session(
    project_root: Path, ses_ref: str, session_project: str = ""
) -> tuple[str, str]:
    """Find the scope project holding *ses_ref* and its timelog state.

    Returns ``(project_name, state)`` where state is ``open``, ``closed`` or
    ``""`` (unknown). Several open matches without *session_project* fail safe
    as ``("", "ambiguous")`` so the grant never binds to another session.
    """
    projects = _associated_projects(project_root)
    wanted = str(session_project or "").strip().casefold()
    if wanted:
        for name, root in projects:
            if name.casefold() == wanted:
                return name, _session_state(root, ses_ref)
        return str(session_project).strip(), ""
    found: list[tuple[str, str]] = []
    for name, root in projects:
        state = _session_state(root, ses_ref)
        if state:
            found.append((name, state))
    opens = [name for name, state in found if state == "open"]
    if len(opens) == 1:
        return opens[0], "open"
    if len(opens) > 1:
        return "", "ambiguous"
    return found[0] if found else ("", "")


def _open_session_ref(project_root: Path, execution: str = "") -> tuple[str, str]:
    """Open ``(session_ref, session_project)`` to bind a ``session_end`` grant.

    Searches the project and its associated subprojects (the parent's
    credentials cover them). With *execution* known the grant binds to that
    execution's single open session; without it, only a single open session in
    the whole scope is auto-resolved. Several candidates fail closed so the
    grant never binds to another agent's or another project's session.
    """
    sessions = open_sessions_in_scope(project_root)
    if execution:
        sessions = [s for s in sessions if s.get("execution") == execution]
    if len(sessions) == 1:
        return sessions[0]["id"], sessions[0]["project"]
    return "", ""


def _session_brain_closed(
    project_root: Path, ses_ref: str, session_project: str = ""
) -> bool:
    """True when the brain SES entry of *ses_ref* explicitly says closed.

    BLP-006 fail-closed authority (composed with the timelog verdict): when a
    close left the timelog annotation pending, the brain SES entry still marks
    the real boundary, so a ``session_end`` grant must expire. A missing SES
    entry (legacy timelog-only projects) returns ``False`` so the historical
    timelog rule applies unchanged.
    """
    from .session_identity import SESSION_ID_RE, get_session

    if not SESSION_ID_RE.match(str(ses_ref or "").strip()):
        return False
    wanted = str(session_project or "").strip().casefold()
    for name, root in _associated_projects(project_root):
        if wanted and name.casefold() != wanted:
            continue
        try:
            session = get_session(root, ses_ref)
        except Exception:  # noqa: BLE001 - unreadable brain never authorizes
            continue
        if session is not None and str(session.get("state") or "") != "open":
            return True
    return False


def _grant_expired(grant: dict[str, Any], project_root: Path | None = None) -> bool:
    if str(grant.get("until") or "") == "session_end":
        ses = str(grant.get("session_ref") or "")
        if not ses or project_root is None:
            return True  # fail closed: the session boundary cannot be evaluated
        ses_project = str(grant.get("session_project") or "")
        # BLP-006: brain SES closed => expired even if the timelog annotation
        # stayed pending/open; the timelog remains the legacy fallback.
        if _session_brain_closed(project_root, ses, ses_project):
            return True
        if ses_project:
            _, state = _locate_session(project_root, ses, ses_project)
            return state != "open"
        return _session_state(project_root, ses) != "open"
    expires = str(grant.get("expires_at") or "")
    return bool(expires) and expires < _now()


def grant_status(grant: dict[str, Any], project_root: Path | None = None) -> str:
    """Effective grant state: revoked, expired or active (metadata only)."""
    raw = str(grant.get("status") or "active")
    if raw == "revoked":
        return "revoked"
    if raw != "active":
        return raw
    if _grant_expired(grant, project_root):
        return "expired"
    return "active"


def _validate_grant_binary(binary: str) -> str:
    raw = str(binary or "").strip()
    if raw == _OPEN_BINARY:
        return _OPEN_BINARY
    if not raw:
        return ""
    if re.search(r"\s", raw):
        raise VaultError(
            "VAULT_BINARY_INVALID",
            "binary must not contain whitespace (paste artifacts corrupt grants)",
        )
    real = _binary_real(raw)
    if not real:
        raise VaultError("VAULT_BINARY_DENIED", f"binary {raw!r} not found")
    if os.path.basename(real) in _FORBIDDEN_BINARIES:
        raise VaultError("VAULT_GRANT_SHELL_DENIED", "a grant cannot authorize a shell")
    return real


def add_grant(
    project_root: Path,
    credential: str,
    agent: str,
    *,
    purpose: str,
    ttl_minutes: int = 60,
    execution: str = "",
    binary: str = "",
    actor: str = "architect",
    require_tty: bool = True,
    until: str = "",
    session_ref: str = "",
    session_project: str = "",
) -> dict[str, Any]:
    if require_tty:
        _require_tty("vault grant")
    credential = _validate_name(credential)
    agent = (agent or "").strip()
    if not agent:
        raise VaultError("VAULT_GRANT_INVALID", "grant requires an agent")
    if not (purpose or "").strip():
        raise VaultError("VAULT_GRANT_INVALID", "grant requires a purpose")
    data = load_vault(project_root)
    if credential not in data.get("entries", {}):
        raise VaultError("VAULT_SECRET_NOT_FOUND", f"credential {credential} not found")
    real_binary = _validate_grant_binary(binary)
    try:
        ttl = max(1, int(ttl_minutes))
    except (TypeError, ValueError):
        raise VaultError("VAULT_GRANT_INVALID", "ttl_minutes must be an integer") from None
    until = str(until or "").strip().lower()
    if until == "session":
        until = "session_end"
    if until and until != "session_end":
        raise VaultError("VAULT_GRANT_INVALID", f"unknown until value {until!r}")
    session_ref = str(session_ref or "").strip()
    session_project = str(session_project or "").strip()
    if session_ref:
        from .session_identity import SESSION_ID_RE

        if not SESSION_ID_RE.match(session_ref):
            raise VaultError(
                "VAULT_GRANT_INVALID",
                f"invalid session_ref {session_ref!r} — expected SES<digits>",
            )
    now = datetime.now(timezone.utc).replace(microsecond=0)
    grant = {
        "id": "GRT-" + secrets.token_hex(6),
        "project": project_root.name,
        "credential": credential,
        "agent": agent,
        "execution": execution,
        "purpose": purpose,
        "binary": real_binary,
        "granted_by": actor,
        "granted_at": now.isoformat().replace("+00:00", "Z"),
        "status": "active",
    }
    if until == "session_end":
        if session_ref:
            ses_project, state = _locate_session(project_root, session_ref, session_project)
            if state == "ambiguous":
                raise VaultError(
                    "VAULT_GRANT_INVALID",
                    f"until=session_end: {session_ref} is open in several scope "
                    "projects (the project and its subprojects); pass session_project "
                    "to disambiguate",
                )
            if state != "open":
                scope_label = ses_project or session_project
                raise VaultError(
                    "VAULT_GRANT_INVALID",
                    f"until=session_end requires an open session; "
                    f"{session_ref}{f' ({scope_label})' if scope_label else ''} "
                    f"is {state or 'unknown'}",
                )
            if _session_brain_closed(project_root, session_ref, ses_project):
                scope_label = ses_project or session_project
                raise VaultError(
                    "VAULT_GRANT_INVALID",
                    f"until=session_end requires an open session; "
                    f"{session_ref}{f' ({scope_label})' if scope_label else ''} "
                    "is closed in the project brain",
                )
            ses = session_ref
        else:
            ses, ses_project = _open_session_ref(project_root, execution)
            if not ses:
                raise VaultError(
                    "VAULT_GRANT_INVALID",
                    "until=session_end requires an open session or an explicit "
                    "session_ref (with several open sessions in the project or "
                    "its subprojects pass session_ref, session_project or execution)",
                )
        grant["until"] = "session_end"
        grant["session_ref"] = ses
        grant["session_project"] = ses_project
    else:
        grant["expires_at"] = (now + timedelta(minutes=ttl)).isoformat().replace("+00:00", "Z")
    grants = load_grants(project_root)
    grants.append(grant)
    save_grants(project_root, grants)
    _audit(project_root, "vault_grant", actor,
           f"grant={grant['id']} name={credential} agent={agent} "
           f"binary={real_binary or '-'} "
           + (f"until=session_end ses={ses} project={ses_project}"
              if until == "session_end" else f"ttl={ttl}m"))
    return grant


def revoke_grant(
    project_root: Path, grant_id: str, *, actor: str = "architect",
    require_tty: bool = True,
) -> dict[str, Any]:
    if require_tty:
        _require_tty("vault grant revoke")
    grant_id = (grant_id or "").strip()
    if not _GRANT_ID_RE.match(grant_id):
        raise VaultError("VAULT_GRANT_INVALID", "invalid grant id")
    grants = load_grants(project_root)
    for grant in grants:
        if grant.get("id") == grant_id:
            if grant.get("status") == "revoked":
                raise VaultError("VAULT_GRANT_INVALID", "grant already revoked")
            grant["status"] = "revoked"
            grant["revoked_at"] = _now()
            save_grants(project_root, grants)
            _audit(project_root, "vault_grant_revoked", actor,
                   f"grant={grant_id} name={grant.get('credential')}")
            return grant
    raise VaultError("VAULT_GRANT_INVALID", f"grant {grant_id} not found")


def list_grants(project_root: Path, *, include_revoked: bool = False) -> list[dict[str, Any]]:
    grants = load_grants(project_root)
    if not include_revoked:
        grants = [g for g in grants if g.get("status") == "active" and not _grant_expired(g, project_root)]
    return grants


def find_grant(
    project_root: Path,
    actor: str,
    key: str | None,
    *,
    binary: str | None = None,
    execution: str = "",
) -> dict[str, Any] | None:
    for grant in load_grants(project_root):
        if grant.get("status") != "active" or _grant_expired(grant, project_root):
            continue
        if str(grant.get("project") or project_root.name) != project_root.name:
            continue
        if str(grant.get("agent") or "").casefold() != str(actor).casefold():
            continue
        if key and grant.get("credential") != key:
            continue
        if grant.get("execution") and str(grant.get("execution")) != str(execution or ""):
            continue
        grant_binary = str(grant.get("binary") or "")
        if (
            binary
            and grant_binary
            and grant_binary != _OPEN_BINARY
            and _binary_real(binary) != grant_binary
        ):
            continue
        return grant
    return None


def policy_revision(project_root: Path) -> str:
    path = policy_path(project_root)
    if not path.exists():
        return ""
    return hashlib.sha256(_secure_read(path)).hexdigest()


def _validate_policy_text(text: str) -> list[dict[str, str]]:
    if "$0:format" not in text:
        raise VaultError("VAULT_POLICY_INVALID", "policy requires $0:format{cortex:1.0}")
    rules: list[dict[str, str]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("$0:"):
            continue
        match = _POL_RE.match(stripped)
        if not match:
            raise VaultError("VAULT_POLICY_INVALID", f"invalid policy line: {stripped[:60]!r}")
        attrs = {k: str(v) for k, v in parse_attrs(match.group(2)).items()}
        rules.append(attrs)
    if not rules:
        raise VaultError("VAULT_POLICY_INVALID", "policy has no POL rules")
    return rules


def update_policy(
    project_root: Path,
    content: str,
    *,
    expected_revision: str = "",
    actor: str = "architect",
    require_tty: bool = True,
) -> dict[str, Any]:
    """Validate and write vault-policy.cortex with optimistic concurrency."""
    if require_tty:
        _require_tty("vault policy edit")
    current = policy_revision(project_root)
    if expected_revision and expected_revision != current:
        raise VaultError("VAULT_POLICY_CONFLICT", "policy changed since it was read")
    rules = _validate_policy_text(content)
    path = policy_path(project_root)
    if path.exists():
        _secure_write(path.with_name(path.name + ".bak"), _secure_read(path))
    _secure_write(path, content.encode())
    try:
        from .integrity import record_governance_write

        record_governance_write(path, force=True)
    except Exception:  # noqa: BLE001
        pass
    _audit(project_root, "vault_policy_change", actor,
           f"revision={policy_revision(project_root)[:12]} rules={len(rules)}")
    return {
        "revision": policy_revision(project_root),
        "rules": rules,
        "previous_revision": current,
    }


def read_policy_document(project_root: Path) -> dict[str, Any]:
    path = policy_path(project_root)
    return {
        "path": str(path),
        "present": path.exists(),
        "revision": policy_revision(project_root),
        "rules": load_policy(project_root),
    }



class VaultError(Exception):
    """A governed vault failure with a stable code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.code}: {self.message}"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _is_tty() -> bool:
    try:
        return sys.stdin.isatty()
    except (AttributeError, OSError):
        return False


def _require_tty(action: str) -> None:
    if not _is_tty():
        raise VaultError(
            "VAULT_WRITE_DENIED",
            f"{action} requires an interactive TTY; agents must request and the Architect fulfills",
        )


def _require_crypto() -> None:
    if not _HAS_CRYPTO:
        raise VaultError(
            "VAULT_DEPENDENCY_MISSING",
            "cryptography is required: install the [crypto] extra",
        )


def _archx(project_root: Path) -> Path:
    return project_root / ARQUX_DIR


def vault_dir(project_root: Path) -> Path:
    return _archx(project_root) / VAULT_DIR


def vault_path(project_root: Path) -> Path:
    return vault_dir(project_root) / VAULT_FILE


def index_path(project_root: Path) -> Path:
    return vault_dir(project_root) / VAULT_INDEX


def policy_path(project_root: Path) -> Path:
    return _archx(project_root) / POLICY_FILE


def usage_path(project_root: Path) -> Path:
    return vault_dir(project_root) / USAGE_FILE


def usage_cortex_path(project_root: Path) -> Path:
    return vault_dir(project_root) / USAGE_CORTEX


def requests_dir(project_root: Path) -> Path:
    return vault_dir(project_root) / REQUESTS_DIR


def imports_dir(project_root: Path) -> Path:
    return vault_dir(project_root) / IMPORTS_DIR


def key_path() -> Path:
    override = os.environ.get(KEY_ENV, "").strip()
    if override:
        return Path(override).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "arqux" / "vault.key"


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise VaultError("VAULT_KEY_SYMLINK", f"{path} is a symlink")
    if not _IS_POSIX:
        # Windows has no POSIX permission bits to tighten.
        return
    if path.name == ARQUX_DIR:
        # Never change the project's governance directory permissions.
        return
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o077:
        try:
            path.chmod(0o700)
        except OSError as exc:  # pragma: no cover - permissions
            raise VaultError("VAULT_KEY_PERMISSIONS", f"cannot secure {path}: {exc}") from exc


def _secure_read(path: Path, *, check_mode: bool = True) -> bytes:
    try:
        info = path.lstat()
    except FileNotFoundError as exc:
        raise VaultError("VAULT_SECRET_NOT_FOUND", f"{path} does not exist") from exc
    if stat.S_ISLNK(info.st_mode):
        raise VaultError("VAULT_KEY_SYMLINK", f"{path} is a symlink")
    if _IS_POSIX and info.st_uid != _current_uid():
        raise VaultError("VAULT_OWNER_MISMATCH", f"{path} is not owned by this user")
    if _IS_POSIX and check_mode and stat.S_IMODE(info.st_mode) & 0o077:
        raise VaultError("VAULT_KEY_PERMISSIONS", f"{path} must be mode 0600")
    return path.read_bytes()


def _secure_write(path: Path, data: bytes, *, mode: int = 0o600) -> None:
    _ensure_dir(path.parent)
    fd, tmp = tempfile.mkstemp(prefix=".vault-", dir=str(path.parent))
    try:
        if hasattr(os, "fchmod"):
            os.fchmod(fd, mode)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)


def _atomic_json(path: Path, payload: Any) -> None:
    _secure_write(path, (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode())


def ensure_master_key() -> Path:
    """Create the single workspace master key or validate the existing one."""
    _require_crypto()
    path = key_path()
    if path.exists():
        raw = _secure_read(path)
        try:
            key = base64.b64decode(raw.strip())
        except Exception as exc:  # noqa: BLE001
            raise VaultError("VAULT_CORRUPT", f"invalid master key at {path}") from exc
        if len(key) != 32:
            raise VaultError("VAULT_CORRUPT", f"master key at {path} must be 32 bytes")
        return path
    _ensure_dir(path.parent)
    key = secrets.token_bytes(32)
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(str(path), flags, 0o600)
    try:
        os.write(fd, base64.b64encode(key) + b"\n")
        os.fsync(fd)
    finally:
        os.close(fd)
    path.chmod(0o600)
    return path


def _load_key() -> bytes:
    _require_crypto()
    path = key_path()
    if not path.exists():
        raise VaultError("VAULT_KEY_MISSING", f"master key not found at {path}; run 'arqux vault init'")
    raw = _secure_read(path)
    try:
        key = base64.b64decode(raw.strip())
    except Exception as exc:  # noqa: BLE001
        raise VaultError("VAULT_CORRUPT", f"invalid master key at {path}") from exc
    if len(key) != 32:
        raise VaultError("VAULT_CORRUPT", f"master key at {path} must be 32 bytes")
    return key


def _aad(project: str) -> bytes:
    return f"project:{project}|v:{VAULT_VERSION}".encode()


def _seal(payload: Any, key: bytes, project: str) -> bytes:
    _require_crypto()
    nonce = secrets.token_bytes(12)
    plain = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()
    cipher = AESGCM(key).encrypt(nonce, plain, _aad(project))
    envelope = {
        "version": VAULT_VERSION,
        "nonce": base64.b64encode(nonce).decode(),
        "ciphertext": base64.b64encode(cipher).decode(),
    }
    return (json.dumps(envelope, sort_keys=True) + "\n").encode()


def _unseal(raw: bytes, key: bytes, project: str) -> dict[str, Any]:
    _require_crypto()
    try:
        envelope = json.loads(raw.decode())
        if int(envelope.get("version", 0)) != VAULT_VERSION:
            raise VaultError("VAULT_VERSION_DOWNGRADE", "unsupported vault version")
        nonce = base64.b64decode(envelope["nonce"])
        cipher = base64.b64decode(envelope["ciphertext"])
        plain = AESGCM(key).decrypt(nonce, cipher, _aad(project))
        data = json.loads(plain.decode())
    except VaultError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise VaultError("VAULT_CORRUPT", "vault cannot be decrypted or is from another project") from exc
    if data.get("project") not in (None, project):
        raise VaultError("VAULT_PROJECT_MISMATCH", "vault belongs to another project")
    return data


def _empty_vault(project: str) -> dict[str, Any]:
    return {"version": VAULT_VERSION, "project": project, "entries": {}}


def load_vault(project_root: Path) -> dict[str, Any]:
    path = vault_path(project_root)
    if not path.exists():
        return _empty_vault(project_root.name)
    data = _unseal(_secure_read(path), _load_key(), project_root.name)
    entries = data.get("entries", {})
    if isinstance(entries, dict):
        for name, entry in entries.items():
            _normalize_entry(str(name), entry)
    return data


def _index_from_entries(project: str, entries: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for name, entry in sorted(entries.items()):
        rotation_days = int(entry.get("rotation_days", 0) or 0)
        updated = str(entry.get("updated", "") or "")
        rotation_due = False
        if rotation_days and updated:
            try:
                rotation_due = (
                    date.fromisoformat(updated[:10]) + timedelta(days=rotation_days)
                ).isoformat() <= _today()
            except ValueError:
                rotation_due = False
        rows.append({
            "name": name,
            "kind": entry.get("kind", "token"),
            "fields": sorted((entry.get("fields") or {}).keys()),
            "env_map": {
                str(k): str(v)
                for k, v in (entry.get("env_map") or {}).items()
            },
            "created": entry.get("created", ""),
            "updated": entry.get("updated", ""),
            "tags": entry.get("tags", []),
            "expires_at": entry.get("expires_at", ""),
            "rotation_days": rotation_days,
            "rotation_due": rotation_due,
            "disabled": bool(entry.get("disabled", False)),
            "note": entry.get("note", ""),
        })
    return {
        "version": VAULT_VERSION,
        "schema_version": SCHEMA_VERSION,
        "project": project,
        "generated_at": _now(),
        "entries": rows,
    }


def save_vault(project_root: Path, data: dict[str, Any]) -> None:
    key = _load_key()
    path = vault_path(project_root)
    for name, entry in data.get("entries", {}).items():
        _normalize_entry(str(name), entry)
    if path.exists():
        raw = _secure_read(path)
        _secure_write(path.with_name(path.name + ".bak"), raw)
    _secure_write(path, _seal(data, key, project_root.name))
    _atomic_json(index_path(project_root), _index_from_entries(project_root.name, data.get("entries", {})))


def read_index(project_root: Path) -> dict[str, Any]:
    path = index_path(project_root)
    if not path.exists():
        raise VaultError("VAULT_INDEX_MISSING", f"vault index not found at {path}; run 'arqux vault verify'")
    try:
        data = json.loads(_secure_read(path).decode())
    except VaultError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise VaultError("VAULT_INDEX_MISSING", f"vault index is unreadable: {exc}") from exc
    if data.get("project") not in (None, project_root.name):
        raise VaultError("VAULT_INDEX_MISMATCH", "vault index belongs to another project")
    return data


def migrate_vault(project_root: Path) -> dict[str, Any]:
    """Upgrade entries to the typed v3 shape in place, idempotently.

    The encrypted envelope version and AAD stay unchanged (BLP-009
    compatibility); legacy ``value`` becomes ``fields.token`` with
    ``kind=token`` and entry/index versions move to 3. A pre-existing vault
    is rotated to ``.bak`` before the write.
    """
    path = vault_path(project_root)
    if not path.exists():
        raise VaultError("VAULT_SECRET_NOT_FOUND", "vault is not initialized")
    raw = _unseal(_secure_read(path), _load_key(), project_root.name)
    entries = raw.get("entries", {})
    legacy = sum(
        1
        for entry in entries.values()
        if isinstance(entry, dict) and (
            "kind" not in entry
            or "fields" not in entry
            or int(entry.get("version", 0) or 0) < SCHEMA_VERSION
        )
    )
    index_schema = 0
    try:
        index_schema = int(read_index(project_root).get("schema_version") or 0)
    except VaultError:
        index_schema = 0
    if not legacy and index_schema >= SCHEMA_VERSION:
        return {"migrated": 0, "entries": len(entries), "index_schema": index_schema}
    data = load_vault(project_root)
    save_vault(project_root, data)
    backup = vault_path(project_root).with_name(vault_path(project_root).name + ".bak")
    return {
        "migrated": legacy,
        "entries": len(data.get("entries", {})),
        "index_schema": SCHEMA_VERSION,
        "backup": str(backup) if backup.exists() else "",
    }


def _validate_name(name: str) -> str:
    name = (name or "").strip()
    if not _KEY_NAME_RE.match(name):
        raise VaultError("VAULT_INVALID_NAME", f"invalid credential name: {name!r}")
    return name


def _scan_metadata(text: str) -> None:
    if not text:
        return
    try:
        from .core.policy_engine import _check_secret_pattern

        findings = _check_secret_pattern(text)
    except Exception:  # noqa: BLE001
        findings = []
    try:
        from .cortex.level_policy import _SECRET_PATTERNS

        findings += [label for pattern, label in _SECRET_PATTERNS if pattern.search(text)]
    except Exception:  # noqa: BLE001
        pass
    if findings:
        raise VaultError("VAULT_METADATA_SECRET", "metadata looks like a secret; use the value field instead")


def _usage_default() -> dict[str, Any]:
    return {"date": _today(), "counts": {}}


def _load_usage(project_root: Path) -> dict[str, Any]:
    path = usage_path(project_root)
    if not path.exists():
        return _usage_default()
    try:
        data = json.loads(_secure_read(path).decode())
    except VaultError:
        raise
    except Exception:
        data = {}
    if data.get("date") != _today():
        return _usage_default()
    if not isinstance(data.get("counts"), dict):
        data["counts"] = {}
    return data


def _write_usage(project_root: Path, usage: dict[str, Any]) -> None:
    _atomic_json(usage_path(project_root), usage)
    digest = hashlib.sha256(json.dumps(usage, sort_keys=True).encode()).hexdigest()
    body = (
        "$0:format{cortex:1.0, encoding:UTF-8}\n\n"
        f"AUD:usage_integrity{{sha256:\"{digest}\", updated:\"{_now()}\"}}\n"
    )
    _secure_write(usage_cortex_path(project_root), body.encode())
    try:
        from .integrity import record_governance_write

        record_governance_write(usage_cortex_path(project_root), force=True)
    except Exception:  # noqa: BLE001
        pass


def _usage_count(project_root: Path, actor: str, key: str) -> int:
    usage = _load_usage(project_root)
    return int(usage.get("counts", {}).get(actor, {}).get(key, 0))


def _increment_usage(project_root: Path, actor: str, keys: list[str]) -> None:
    usage = _load_usage(project_root)
    counts = usage.setdefault("counts", {}).setdefault(actor, {})
    for key in keys:
        counts[key] = int(counts.get(key, 0)) + 1
    _write_usage(project_root, usage)


def _audit(project_root: Path, kind: str, actor: str, payload: str) -> None:
    try:
        from .pulse import record_pulse

        record_pulse(
            project_root, task_id="-", kind=kind, agent=actor or "architect",
            payload=payload,
        )
    except Exception:  # noqa: BLE001 - audit must not break the action
        pass


def _ctx_attrs(project_root: Path, execution: str) -> dict[str, str] | None:
    candidates: list[Path] = []
    root = find_workspace_root(start=project_root)
    if root is not None:
        base = root if root.name == ARQUX_DIR else root / ARQUX_DIR
        candidates.append(base / "contexts")
    candidates.append(_archx(project_root) / "contexts")
    # Context files are written as exec-<execution-key>-<digest>.cortex.
    # The key may already carry the "exec-" prefix (the server mints it that
    # way), so a second "exec-" must not be prepended blindly. Sanitize the
    # key before it becomes a glob: it comes from the environment/transport.
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", execution).strip("._")[:64] or "exec"
    patterns = [f"exec-{safe}-*.cortex"]
    if safe.startswith("exec-"):
        patterns.append(f"{safe}-*.cortex")
    seen: set[Path] = set()
    for base in candidates:
        if not base.is_dir():
            continue
        for pattern in patterns:
            for file in base.glob(pattern):
                if file in seen:
                    continue
                seen.add(file)
                try:
                    text = file.read_text(encoding="utf-8")
                except OSError:
                    continue
                # Skip the $0 glossary contract (ctx_contract/arqx_contract) and
                # read the real CTX:<agent> entry that carries agent/project.
                for match in _CTX_RE.finditer(text):
                    name = match.group(1).strip()
                    if name.endswith("_contract"):
                        continue
                    attrs = {k: str(v) for k, v in parse_attrs(match.group(2)).items()}
                    if attrs.get("agent") or attrs.get("project"):
                        return attrs
    return None


def execution_binding(project_root: Path, execution: str) -> dict[str, str] | None:
    """Public read-only view of the execution->agent/project binding."""
    return _ctx_attrs(project_root, execution)


def resolve_exec_actor(project_root: Path) -> tuple[str, bool]:
    """Return (actor, is_human) or fail closed for agent execution."""
    agent = os.environ.get(AGENT_ENV, "").strip()
    if not agent:
        if _is_tty():
            return "architect", True
        raise VaultError(
            "VAULT_IDENTITY_REQUIRED",
            "no agent identity and no TTY: execution requires a verified actor",
        )
    execution = os.environ.get(EXECUTION_ENV, "").strip()
    if not execution:
        raise VaultError(
            "VAULT_IDENTITY_REQUIRED",
            f"{AGENT_ENV} requires {EXECUTION_ENV} bound to this execution",
        )
    attrs = _ctx_attrs(project_root, execution)
    if attrs is None:
        raise VaultError("VAULT_IDENTITY_REQUIRED", "execution context not found for this project")
    if not attrs.get("agent") or not attrs.get("project"):
        raise VaultError(
            "VAULT_IDENTITY_UNVERIFIED",
            "execution context lacks agent/project binding",
        )
    if attrs.get("agent") and attrs["agent"].casefold() != agent.casefold():
        raise VaultError("VAULT_IDENTITY_MISMATCH", "agent does not match the execution context")
    if attrs.get("project") and not project_in_scope(project_root, attrs["project"]):
        raise VaultError("VAULT_IDENTITY_MISMATCH", "execution context belongs to another project")
    if os.environ.get("ARQUX_STRICT_SECURITY", "0") == "1":
        signature = os.environ.get("ARQUX_AGENT_SIGNATURE", "").strip()
        timestamp = os.environ.get("ARQUX_AGENT_TIMESTAMP", "").strip()
        if not signature or not timestamp:
            raise VaultError("VAULT_IDENTITY_UNVERIFIED", "strict security requires agent HMAC")
        try:
            from .security import verify_request

            verify_request(
                agent,
                "vault.exec",
                b"",
                signature,
                int(timestamp),
                secret_store=_archx(project_root) / "secrets",
            )
        except Exception as exc:  # noqa: BLE001
            raise VaultError("VAULT_IDENTITY_UNVERIFIED", f"agent HMAC invalid: {exc}") from exc
    return agent, False


def _default_policy() -> str:
    return (
        "$0:format{cortex:1.0, encoding:UTF-8}\n\n"
        "# VAULT POLICY — deny by default. Add one POL rule per agent/project.\n"
        "POL:policy_contract{name:\"policy_contract\", type:\"attrs\", status:\"current\"}\n"
        "POL:default{name:\"default\", effect:\"deny\", status:\"current\"}\n"
    )


def load_policy(project_root: Path) -> list[dict[str, str]]:
    path = policy_path(project_root)
    if not path.exists():
        return []
    try:
        text = _secure_read(path).decode()
    except VaultError:
        raise
    except Exception:
        return []
    rules: list[dict[str, str]] = []
    for match in _POL_RE.finditer(text):
        attrs = {k: str(v) for k, v in parse_attrs(match.group(2)).items()}
        if attrs.get("type") or attrs.get("effect") == "deny":
            continue
        rules.append(attrs)
    return rules


def _split(value: str) -> list[str]:
    return [item.strip() for item in str(value or "").split(",") if item.strip()]


def _rule_active(rule: dict[str, str]) -> bool:
    if rule.get("status", "current") != "current":
        return False
    expires = str(rule.get("expires_at", "") or "").strip()
    if expires:
        try:
            if date.fromisoformat(expires).isoformat() < _today():
                return False
        except ValueError:
            return False
    return True


def _rule_matches(rule: dict[str, str], actor: str, project: str) -> bool:
    if not _rule_active(rule):
        return False
    rule_agent = str(rule.get("agent", "*")).strip()
    if rule_agent not in ("*",) and rule_agent.casefold() != str(actor).strip().casefold():
        return False
    return rule.get("project", "*") in ("*", project)


def _key_matches(patterns: str, key: str) -> bool:
    return any(fnmatch.fnmatchcase(key, pattern) for pattern in _split(patterns))


def _binary_real(path: str) -> str:
    raw = str(path or "").strip()
    if not raw:
        return ""
    found = shutil.which(raw) if not os.path.isabs(raw) else raw
    if not found:
        return ""
    return os.path.realpath(found)


def _binary_allowed(rule: dict[str, str], binary: str) -> bool:
    real = _binary_real(binary)
    if not real:
        return False
    if os.path.basename(real) in _FORBIDDEN_BINARIES:
        raise VaultError("VAULT_BINARY_UNSAFE", f"binary {os.path.basename(real)!r} is forbidden")
    allowed = {_binary_real(item) for item in _split(rule.get("binaries", ""))}
    return real in allowed


def _binary_in_any_policy(project_root: Path, binary: str) -> bool:
    try:
        real = _binary_real(binary)
    except Exception:  # noqa: BLE001
        return False
    if not real:
        return False
    for rule in load_policy(project_root):
        if not _rule_active(rule):
            continue
        try:
            if _binary_allowed(rule, real):
                return True
        except VaultError:
            continue
    return False


def available_actions(
    project_root: Path, actor: str, key: str, *, disabled: bool = False
) -> list[str]:
    """Compute real actions for a credential from policy and grants (metadata only)."""
    if disabled:
        return ["disabled"]
    project = project_root.name
    actions: set[str] = set()
    for rule in load_policy(project_root):
        if not _rule_matches(rule, actor, project):
            continue
        if rule.get("keys") and not _key_matches(rule.get("keys", ""), key):
            continue
        for item in _split(rule.get("allow", "")):
            if item in ("exec", "request"):
                actions.add(item)
    execution = str(os.environ.get(EXECUTION_ENV, "") or "")
    grant = find_grant(project_root, actor, key, execution=execution)
    if grant is not None:
        actions.add("exec")
        actions.add("request")
    if not actions:
        actions.add("needs_grant")
    return sorted(actions)


def authorize(
    project_root: Path,
    actor: str,
    key: str | None,
    action: str,
    *,
    binary: str | None = None,
) -> dict[str, str]:
    project = project_root.name
    if action == "exec" and not binary:
        raise VaultError("VAULT_POLICY_DENIED", "exec requires a binary")
    for rule in load_policy(project_root):
        if not _rule_matches(rule, actor, project):
            continue
        if action not in _split(rule.get("allow", "")):
            continue
        if key and rule.get("keys") and not _key_matches(rule.get("keys", ""), key):
            continue
        if action == "reveal" and str(rule.get("human_only", "")).lower() not in ("true", "1", "yes"):
            continue
        if action == "exec" and not _binary_allowed(rule, binary or ""):
            # A rule that matches the actor/key but not the binary must not cut
            # the evaluation short: later rules or an explicit grant may allow it.
            continue
        return rule

    # BLP-010: an explicit Architect grant prevails over the agent/key allowlist.
    # Invariants still apply: the value never leaves the process, and the binary
    # allowlist — including the shell prohibition — cannot be bypassed.
    if action in ("exec", "request") and key:
        execution = str(os.environ.get(EXECUTION_ENV, "") or "")
        grant = find_grant(project_root, actor, key, binary=binary, execution=execution)
        if grant is not None:
            if action == "exec":
                if not binary:
                    raise VaultError("VAULT_POLICY_DENIED", "exec requires a binary")
                real = _binary_real(binary)
                if not real:
                    raise VaultError("VAULT_BINARY_DENIED", f"binary {binary!r} not found")
                if os.path.basename(real) in _FORBIDDEN_BINARIES:
                    raise VaultError("VAULT_GRANT_SHELL_DENIED", "a grant cannot authorize a shell")
                grant_binary = str(grant.get("binary") or "")
                if grant_binary != _OPEN_BINARY:
                    if grant_binary and grant_binary != real:
                        raise VaultError("VAULT_GRANT_DENIED", "binary does not match the grant")
                    if not _binary_in_any_policy(project_root, real):
                        raise VaultError("VAULT_BINARY_DENIED", f"binary {binary!r} is not allowed by policy")
            return {
                "name": f"grant:{grant.get('id')}",
                "grant_id": str(grant.get("id") or ""),
                "effect": "allow",
            }
    raise VaultError("VAULT_POLICY_DENIED", f"policy denies {action} for {actor} on {key or 'vault'}")


def explain_authorization(
    project_root: Path,
    actor: str,
    key: str | None,
    action: str,
    *,
    binary: str | None = None,
) -> dict[str, Any]:
    """Explain the policy decision (including grants) without revealing values.

    Returns the matching rule/grant on allow, or the per-rule reasons on deny.
    Names, key patterns and binary paths are policy metadata, not credential values.
    """
    project = project_root.name
    reasons: list[dict[str, str]] = []
    for rule in load_policy(project_root):
        name = str(rule.get("name") or "rule")
        if not _rule_active(rule):
            reasons.append({"rule": name, "reason": "status is not current or rule expired"})
            continue
        rule_agent = str(rule.get("agent", "*")).strip()
        if rule_agent not in ("*",) and rule_agent.casefold() != str(actor).strip().casefold():
            reasons.append(
                {"rule": name, "reason": f"agent mismatch (rule={rule_agent}, actor={actor})"}
            )
            continue
        if rule.get("project", "*") not in ("*", project):
            reasons.append(
                {
                    "rule": name,
                    "reason": f"project mismatch (rule={rule.get('project')}, project={project})",
                }
            )
            continue
        if action not in _split(rule.get("allow", "")):
            reasons.append(
                {"rule": name, "reason": f"action '{action}' not in allow list"}
            )
            continue
        if key and rule.get("keys") and not _key_matches(rule.get("keys", ""), key):
            reasons.append(
                {"rule": name, "reason": f"key '{key}' does not match '{rule.get('keys')}'"}
            )
            continue
        if action == "reveal" and str(rule.get("human_only", "")).lower() not in (
            "true",
            "1",
            "yes",
        ):
            reasons.append({"rule": name, "reason": "reveal requires human_only"})
            continue
        if action == "exec":
            if not binary:
                reasons.append({"rule": name, "reason": "exec requires a binary"})
                continue
            try:
                allowed = _binary_allowed(rule, binary)
            except VaultError as exc:
                reasons.append({"rule": name, "reason": f"{exc.code}: {exc.message}"})
                continue
            if not allowed:
                reasons.append(
                    {"rule": name, "reason": f"binary '{binary}' not in allow list"}
                )
                continue
        return {"decision": "allow", "rule": rule, "reasons": reasons}

    if action in ("exec", "request") and key:
        execution = str(os.environ.get(EXECUTION_ENV, "") or "")
        grant = find_grant(project_root, actor, key, binary=binary, execution=execution)
        if grant is not None:
            grant_id = str(grant.get("id") or "")
            if action == "exec":
                if not binary:
                    reasons.append({"rule": f"grant:{grant_id}", "reason": "exec requires a binary"})
                else:
                    real = _binary_real(binary)
                    if not real:
                        reasons.append({"rule": f"grant:{grant_id}", "reason": f"binary {binary!r} not found"})
                    elif os.path.basename(real) in _FORBIDDEN_BINARIES:
                        reasons.append({"rule": f"grant:{grant_id}", "reason": "a grant cannot authorize a shell"})
                    elif str(grant.get("binary") or "") == _OPEN_BINARY:
                        return {
                            "decision": "allow",
                            "rule": {
                                "name": f"grant:{grant_id}",
                                "grant_id": grant_id,
                                "effect": "allow",
                            },
                            "grant_id": grant_id,
                            "reasons": reasons,
                        }
                    elif not _binary_in_any_policy(project_root, real):
                        reasons.append({"rule": f"grant:{grant_id}", "reason": f"binary {binary!r} is not allowed by policy"})
                    else:
                        return {
                            "decision": "allow",
                            "rule": {
                                "name": f"grant:{grant_id}",
                                "grant_id": grant_id,
                                "effect": "allow",
                            },
                            "grant_id": grant_id,
                            "reasons": reasons,
                        }
            else:
                return {
                    "decision": "allow",
                    "rule": {
                        "name": f"grant:{grant_id}",
                        "grant_id": grant_id,
                        "effect": "allow",
                    },
                    "grant_id": grant_id,
                    "reasons": reasons,
                }
        else:
            reasons.append({"rule": "grant", "reason": "no active grant for actor/credential/execution"})

    if not reasons:
        reasons.append({"rule": "-", "reason": "no active policy rules"})
    return {"decision": "deny", "rule": None, "reasons": reasons}


def add_policy_rule(
    project_root: Path,
    *,
    name: str,
    agent: str,
    project: str | None = None,
    allow: str,
    keys: str = "",
    binaries: str = "",
    max_per_day: int = 0,
    expires_at: str = "",
    human_only: bool = False,
    read_metadata: bool = False,
) -> dict[str, Any]:
    """Add or replace one policy rule (Architect TTY only).

    Binaries are resolved with realpath and stored absolute; forbidden
    interpreters/shells are rejected. The rule is written atomically and the
    policy integrity baseline is refreshed.
    """
    if not _is_tty():
        raise VaultError("VAULT_WRITE_DENIED", "policy changes require the Architect's TTY")
    name = str(name).strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        raise VaultError("VAULT_POLICY_INVALID", "rule name must be [A-Za-z0-9_.-]+")
    agent = str(agent).strip()
    if not agent:
        raise VaultError("VAULT_POLICY_INVALID", "agent is required")
    project_name = str(project or project_root.name).strip()
    actions = list(dict.fromkeys(_split(allow)))
    allowed_actions = {"exec", "request", "reveal", "set", "rotate", "remove", "disable"}
    invalid = [item for item in actions if item not in allowed_actions]
    if not actions or invalid:
        raise VaultError(
            "VAULT_POLICY_INVALID",
            f"allow must be a non-empty subset of {','.join(sorted(allowed_actions))}",
        )
    try:
        quota = int(max_per_day)
    except (TypeError, ValueError):
        raise VaultError("VAULT_POLICY_INVALID", "max_per_day must be an integer") from None
    if quota < 0:
        raise VaultError("VAULT_POLICY_INVALID", "max_per_day must be >= 0")
    if expires_at:
        try:
            expiry = date.fromisoformat(expires_at)
        except ValueError:
            raise VaultError("VAULT_POLICY_INVALID", "expires_at must be YYYY-MM-DD") from None
        if expiry.isoformat() < _today():
            raise VaultError("VAULT_POLICY_INVALID", "expires_at is in the past")
    allowed_binaries: list[str] = []
    for binary in _split(binaries):
        real = _binary_real(binary)
        if not real:
            raise VaultError("VAULT_POLICY_INVALID", f"binary not found: {binary}")
        if os.path.basename(real) in _FORBIDDEN_BINARIES:
            raise VaultError("VAULT_BINARY_UNSAFE", f"binary {os.path.basename(real)!r} is forbidden")
        allowed_binaries.append(real)

    def q(value: str) -> str:
        return str(value).replace("\\", "\\\\").replace('"', '\\"')

    attrs = [
        f'name:"{q(name)}"',
        f'agent:"{q(agent)}"',
        f'project:"{q(project_name)}"',
        f'allow:"{q(",".join(actions))}"',
    ]
    if keys:
        attrs.append(f'keys:"{q(keys)}"')
    if allowed_binaries:
        attrs.append(f'binaries:"{q(",".join(allowed_binaries))}"')
    if quota:
        attrs.append(f'max_per_day:"{quota}"')
    if expires_at:
        attrs.append(f'expires_at:"{q(expires_at)}"')
    if human_only:
        attrs.append('human_only:"true"')
    if read_metadata:
        attrs.append('read_metadata:"true"')
    attrs.append('status:"current"')
    line = f"POL:{name}{{{', '.join(attrs)}}}"

    path = policy_path(project_root)
    _ensure_dir(path.parent)
    text = path.read_text(encoding="utf-8") if path.exists() else _default_policy()
    pattern = re.compile(rf"^POL:{re.escape(name)}\s*\{{.*\}}\s*$")
    lines = text.splitlines()
    for index, current in enumerate(lines):
        if pattern.match(current):
            lines[index] = line
            break
    else:
        lines.append(line)
    _secure_write(path, ("\n".join(lines).rstrip("\n") + "\n").encode("utf-8"))
    try:
        from .integrity import record_governance_write

        record_governance_write(path, force=True)
    except Exception:  # noqa: BLE001
        pass
    _audit(project_root, "vault_policy", "architect", f"rule={name} actions={','.join(actions)}")
    return {"name": name, "rules": len(load_policy(project_root))}


def read_metadata_allowed(project_root: Path, actor: str) -> bool:
    project = project_root.name
    for rule in load_policy(project_root):
        if not _rule_matches(rule, actor, project):
            continue
        if str(rule.get("read_metadata", "")).lower() in ("true", "1", "yes"):
            return True
    return False


def _check_quota(project_root: Path, actor: str, keys: list[str], rule: dict[str, str]) -> None:
    try:
        maximum = int(rule.get("max_per_day", "0") or 0)
    except ValueError:
        maximum = 0
    if maximum <= 0:
        return
    for key in keys:
        if _usage_count(project_root, actor, key) >= maximum:
            raise VaultError("VAULT_QUOTA_EXCEEDED", f"daily quota exceeded for {key}")


def _entry_expired(entry: dict[str, Any]) -> bool:
    expires = str(entry.get("expires_at", "") or "")
    return bool(expires) and expires < _today()


def _write_secret(project_root: Path, name: str, value: str | None = None, *,
                  kind: str | None = None,
                  fields: dict[str, Any] | None = None,
                  env_map: dict[str, str] | None = None,
                  clear_fields: list[str] | tuple[str, ...] | None = None,
                  note: str = "", tags: list[str] | None = None,
                  rotation_days: int | None = None, expires_at: str = "") -> str:
    """Single governed write path for credentials (LifecycleGuard v3).

    Preserves ``kind``/fields/env_map not provided, refuses kind changes on
    existing credentials, canonicalizes multiline fields to LF and validates
    env_map against the denylist and collisions.
    """
    data = load_vault(project_root)
    entries = data.setdefault("entries", {})
    now = _now()
    raw_existing = entries.get(name)
    existing = _normalize_entry(name, raw_existing) if isinstance(raw_existing, dict) else None
    if existing and kind is not None:
        requested = _validate_kind(kind)
        if requested != existing["kind"]:
            raise VaultError(
                "VAULT_KIND_IMMUTABLE",
                f"credential {name} is {existing['kind']!r}; changing kind to "
                f"{requested!r} is not allowed (remove and recreate)",
            )
    effective_kind = _validate_kind(
        kind if kind is not None else (existing["kind"] if existing else "token")
    )
    spec = CREDENTIAL_KINDS[effective_kind]
    field_meta = spec.get("fields") or {}
    allowed = set(spec["required"]) | set(spec["optional"])
    base: dict[str, str] = (
        dict(existing["fields"]) if existing and existing["kind"] == effective_kind else {}
    )
    if fields is None:
        if value:
            if effective_kind == "token":
                base["token"] = str(value)
            else:
                raise VaultError(
                    "VAULT_FIELD_MISSING",
                    f"credential kind {effective_kind!r} requires fields, not a single value",
                )
    elif not isinstance(fields, dict):
        raise VaultError("VAULT_FIELD_MISSING", "fields must be an object of field->value")
    else:
        for field, raw_value in fields.items():
            fname = str(field)
            if fname not in allowed:
                raise VaultError(
                    "VAULT_KIND_INVALID",
                    f"fields not valid for {effective_kind!r}: {[fname]}",
                )
            if raw_value is None:
                continue
            meta = field_meta.get(fname) or {}
            text = _canonical_value(raw_value, multiline=bool(meta.get("multiline")))
            if text == "" and existing:
                continue
            base[fname] = text
    clear_list = [str(f) for f in (clear_fields or [])]
    for cfield in clear_list:
        if cfield not in allowed:
            raise VaultError(
                "VAULT_FIELD_INVALID",
                f"clear_fields references unknown field {cfield!r} for kind {effective_kind!r}",
            )
        if cfield in spec["required"]:
            raise VaultError(
                "VAULT_FIELD_INVALID",
                f"cannot clear required field {cfield!r} of kind {effective_kind!r}",
            )
        base.pop(cfield, None)
    fields_out: dict[str, str] = {}
    for fname, raw_value in base.items():
        meta = field_meta.get(fname) or {}
        fields_out[fname] = _canonical_value(
            raw_value, multiline=bool(meta.get("multiline"))
        )
    missing = [field for field in spec["required"] if not str(fields_out.get(field, ""))]
    if missing:
        raise VaultError(
            "VAULT_FIELD_MISSING",
            f"credential kind {effective_kind!r} requires non-empty fields: {missing}",
        )
    unknown = set(fields_out) - allowed
    if unknown:
        raise VaultError(
            "VAULT_KIND_INVALID",
            f"fields not valid for {effective_kind!r}: {sorted(unknown)}",
        )
    existing_env = (
        existing.get("env_map")
        if existing and existing.get("kind") == effective_kind
        else None
    )
    if env_map is not None:
        effective_env = _validate_env_map(name, effective_kind, env_map)
    else:
        effective_env = _validate_env_map(name, effective_kind, existing_env)
    for cfield in clear_list:
        effective_env.pop(cfield, None)
    entry = {
        "kind": effective_kind,
        "fields": fields_out,
        "env_map": effective_env,
        "version": SCHEMA_VERSION,
        "created": existing.get("created", now) if existing else now,
        "updated": now,
        "note": note or (existing.get("note", "") if existing else ""),
        "tags": tags or (existing.get("tags", []) if existing else []),
        "rotation_days": int(
            rotation_days
            if rotation_days not in (None, "")
            else (existing.get("rotation_days", 0) if existing else 0)
            or 0
        ),
        "expires_at": expires_at or (existing.get("expires_at", "") if existing else ""),
        "disabled": bool(existing.get("disabled", False)) if existing else False,
    }
    if effective_kind == "token":
        entry["value"] = fields_out.get("token", "")
    entries[name] = entry
    save_vault(project_root, data)
    return effective_kind


def set_secret(project_root: Path, name: str, value: str | None = None, *, kind: str | None = None,
               fields: dict[str, Any] | None = None, env_map: dict[str, str] | None = None,
               clear_fields: list[str] | tuple[str, ...] | None = None,
               note: str = "", tags: list[str] | None = None,
               rotation_days: int | None = None, expires_at: str = "") -> None:
    _require_tty("vault set")
    name = _validate_name(name)
    _scan_metadata(note)
    _scan_metadata(" ".join(tags or []))
    actual_kind = _write_secret(
        project_root, name, value, kind=kind, fields=fields, env_map=env_map,
        clear_fields=clear_fields, note=note, tags=tags,
        rotation_days=rotation_days, expires_at=expires_at,
    )
    _audit(project_root, "vault_write", "architect", f"name={name} kind={actual_kind}")


def remove_secret(project_root: Path, name: str) -> None:
    _require_tty("vault remove")
    name = _validate_name(name)
    data = load_vault(project_root)
    if name not in data.get("entries", {}):
        raise VaultError("VAULT_SECRET_NOT_FOUND", f"credential {name} not found")
    data["entries"].pop(name)
    save_vault(project_root, data)
    _audit(project_root, "vault_write", "architect", f"name={name} action=remove")


def set_secret_from_portal(
    project_root: Path,
    name: str,
    value: str | None,
    *,
    kind: str | None = None,
    fields: dict[str, Any] | None = None,
    env_map: dict[str, str] | None = None,
    clear_fields: list[str] | tuple[str, ...] | None = None,
    note: str = "",
    tags: list[str] | str | None = None,
    rotation_days: int | None = None,
    expires_at: str = "",
) -> str:
    """Human portal write: add or edit, preserving fields when blank.

    The portal is the Architect's local human surface (token + same-site), not
    an agent transport; it never returns values and audit records only the
    credential name. Editing merges provided fields, refuses kind changes and
    uses ``clear_fields`` to remove optional fields explicitly.
    """
    name = _validate_name(name)
    if isinstance(tags, str):
        tags = [item.strip() for item in tags.split(",") if item.strip()]
    if fields is not None and not isinstance(fields, dict):
        raise VaultError("VAULT_FIELD_MISSING", "fields must be an object of field->value")
    if fields is None and not value:
        data = load_vault(project_root)
        if name not in data.get("entries", {}):
            raise VaultError("VAULT_VALUE_EMPTY", "new credentials require a value or fields")
    _scan_metadata(note)
    _scan_metadata(" ".join(tags or []))
    if expires_at:
        try:
            date.fromisoformat(expires_at)
        except ValueError:
            raise VaultError("VAULT_POLICY_INVALID", "expires_at must be YYYY-MM-DD") from None
    try:
        rotation = int(rotation_days) if rotation_days not in (None, "") else None
    except (TypeError, ValueError):
        raise VaultError("VAULT_POLICY_INVALID", "rotation_days must be an integer") from None
    if rotation is not None and rotation < 0:
        raise VaultError("VAULT_POLICY_INVALID", "rotation_days must be >= 0")
    effective_kind = _write_secret(
        project_root,
        name,
        value,
        kind=kind,
        fields=fields,
        env_map=env_map,
        clear_fields=clear_fields,
        note=note,
        tags=tags,
        rotation_days=rotation,
        expires_at=expires_at,
    )
    _audit(project_root, "vault_write", "portal", f"name={name} action=set kind={effective_kind}")
    return name


def remove_secret_from_portal(project_root: Path, name: str) -> str:
    """Human portal delete; never returns data and records only the name."""
    name = _validate_name(name)
    data = load_vault(project_root)
    if name not in data.get("entries", {}):
        raise VaultError("VAULT_SECRET_NOT_FOUND", f"credential {name} not found")
    data["entries"].pop(name)
    save_vault(project_root, data)
    _audit(project_root, "vault_write", "portal", f"name={name} action=remove")
    return name


def rotate_secret(
    project_root: Path,
    name: str,
    value: str | None = None,
    *,
    fields: dict[str, Any] | None = None,
) -> str:
    """Rotate secret material without degrading type or non-secret fields.

    For ``token`` credentials a value is accepted or generated. For typed
    credentials, callers pass explicit secret ``fields`` (non-secret fields
    are immutable during rotation and preserved).
    """
    _require_tty("vault rotate")
    name = _validate_name(name)
    data = load_vault(project_root)
    if name not in data.get("entries", {}):
        raise VaultError("VAULT_SECRET_NOT_FOUND", f"credential {name} not found")
    existing = _normalize_entry(name, data["entries"][name])
    kind = existing["kind"]
    spec = CREDENTIAL_KINDS[kind]
    field_meta = spec.get("fields") or {}
    secret_fields = [
        field
        for field in list(spec["required"]) + list(spec["optional"])
        if bool((field_meta.get(field) or {}).get("secret"))
    ]
    if fields is not None:
        if not isinstance(fields, dict) or not fields:
            raise VaultError("VAULT_FIELD_MISSING", "rotate fields must be a non-empty object")
        unknown = sorted({str(k) for k in fields} - set(spec["required"]) - set(spec["optional"]))
        if unknown:
            raise VaultError("VAULT_KIND_INVALID", f"fields not valid for {kind!r}: {unknown}")
        non_secret = sorted(
            str(k) for k in fields
            if str(k) not in secret_fields
        )
        if non_secret:
            raise VaultError(
                "VAULT_KIND_INVALID",
                f"rotate only replaces secret fields; non-secret fields are preserved: {non_secret}",
            )
        _write_secret(
            project_root,
            name,
            fields={str(k): v for k, v in fields.items() if v is not None},
        )
        _audit(project_root, "vault_rotate", "architect", f"name={name} fields={','.join(sorted(map(str, fields)))}")
        return ""
    if kind != "token":
        raise VaultError(
            "VAULT_FIELD_MISSING",
            f"rotating {kind!r} requires explicit secret fields (use --stdin-json)",
        )
    if value is not None and not str(value):
        raise VaultError("VAULT_VALUE_EMPTY", "credential value cannot be empty")
    new_value = value if value is not None else secrets.token_hex(32)
    _write_secret(project_root, name, new_value)
    _audit(project_root, "vault_rotate", "architect", f"name={name} fields=token")
    return new_value


def disable_secret(project_root: Path, name: str, disabled: bool = True) -> None:
    _require_tty("vault disable")
    name = _validate_name(name)
    data = load_vault(project_root)
    entries = data.get("entries", {})
    if name not in entries:
        raise VaultError("VAULT_SECRET_NOT_FOUND", f"credential {name} not found")
    entries[name]["disabled"] = bool(disabled)
    entries[name]["updated"] = _now()
    save_vault(project_root, data)
    _audit(project_root, "vault_write", "architect", f"name={name} disabled={disabled}")


def get_secret(project_root: Path, name: str, field: str | None = None) -> str:
    name = _validate_name(name)
    data = load_vault(project_root)
    entry = data.get("entries", {}).get(name)
    if entry is None:
        raise VaultError("VAULT_SECRET_NOT_FOUND", f"credential {name} not found")
    if entry.get("disabled"):
        raise VaultError("VAULT_KEY_DISABLED", f"credential {name} is disabled")
    if _entry_expired(entry):
        raise VaultError("VAULT_EXPIRED", f"credential {name} is expired")
    if field is not None:
        fields = _entry_fields(name, entry)
        if field not in fields:
            raise VaultError(
                "VAULT_FIELD_INVALID",
                f"credential {name} has no field {field!r}",
            )
        return fields[field]
    return _primary_value(name, entry)


def reveal_secret(project_root: Path, name: str, field: str | None = None) -> str:
    if not _is_tty():
        raise VaultError("VAULT_REVEAL_REQUIRES_TTY", "reveal requires a TTY")
    actor, is_human = resolve_exec_actor(project_root)
    if not is_human:
        raise VaultError("VAULT_REVEAL_DENIED", "reveal is human-only")
    authorize(project_root, actor, name, "reveal")
    return get_secret(project_root, name, field=field)


def list_metadata(project_root: Path) -> dict[str, Any]:
    return read_index(project_root)


def init_vault(project_root: Path, *, reinit_empty: bool = False,
               require_tty: bool = True, actor: str = "architect") -> dict[str, Any]:
    """Initialize the vault fail-closed: never regenerate a key for existing data.

    ``require_tty=False`` is reserved for the portal's authenticated human
    same-site surface; the master key never travels over HTTP.
    """
    if require_tty:
        _require_tty("vault init")
    if not (_archx(project_root) / BRAIN_CORTEX).is_file():
        raise VaultError("VAULT_PROJECT_MISMATCH", "not a governed project (missing brain.cortex)")
    exists = vault_path(project_root).exists()
    key_existed = key_path().exists()
    if exists:
        if not key_existed:
            raise VaultError(
                "VAULT_KEY_MISSING",
                "vault.enc exists without a master key; refusing to regenerate a key "
                "and orphan existing data",
            )
        _load_key()
        current = load_vault(project_root)
        if current.get("entries") and not reinit_empty:
            raise VaultError(
                "VAULT_ALREADY_INITIALIZED",
                "vault already has entries; use --reinit-empty explicitly to reset it",
            )
    ensure_master_key()
    _ensure_dir(vault_dir(project_root))
    _ensure_dir(requests_dir(project_root))
    _ensure_dir(imports_dir(project_root))
    data = _empty_vault(project_root.name)
    save_vault(project_root, data)
    policy_created = False
    if not policy_path(project_root).exists():
        _ensure_dir(policy_path(project_root).parent)
        _secure_write(policy_path(project_root), _default_policy().encode())
        policy_created = True
    if not usage_path(project_root).exists():
        _write_usage(project_root, _usage_default())
    if policy_created:
        try:
            from .integrity import record_governance_write

            record_governance_write(policy_path(project_root), force=True)
        except Exception:  # noqa: BLE001
            pass
    _audit(project_root, "vault_init", actor,
           f"project={project_root.name} entries=0 v={VAULT_VERSION} key_created={not key_existed}")
    return {
        "project": project_root.name,
        "vault": str(vault_path(project_root)),
        "key": str(key_path()),
        "key_created": not key_existed,
        "index": str(index_path(project_root)),
        "policy": str(policy_path(project_root)),
        "entries": 0,
        "version": VAULT_VERSION,
        "schema_version": SCHEMA_VERSION,
    }


def verify_vault(project_root: Path) -> dict[str, Any]:
    warnings: list[str] = []
    result: dict[str, Any] = {
        "ok": True, "project": project_root.name, "entries": 0,
        "crypto_verified": True, "requires_cli": True,
        "key_mode": None, "policy_present": policy_path(project_root).exists(),
        "integrity": "unknown", "warnings": warnings,
    }
    try:
        key_file = key_path()
        if key_file.exists() and _IS_POSIX:
            result["key_mode"] = oct(stat.S_IMODE(key_file.stat().st_mode))
        data = load_vault(project_root)
        entries = data.get("entries", {})
        result["entries"] = len(entries)
        index = read_index(project_root)
        if {row.get("name") for row in index.get("entries", [])} != set(entries):
            raise VaultError("VAULT_INDEX_MISMATCH", "index and vault entries differ")
        for name, entry in entries.items():
            if entry.get("disabled"):
                warnings.append(f"{name}: disabled")
            if _entry_expired(entry):
                warnings.append(f"{name}: expired")
        usage_file = usage_path(project_root)
        if usage_file.exists():
            usage = json.loads(_secure_read(usage_file).decode())
            digest = hashlib.sha256(json.dumps(usage, sort_keys=True).encode()).hexdigest()
            cortex = usage_cortex_path(project_root)
            if not cortex.exists() or digest not in cortex.read_text(encoding="utf-8"):
                raise VaultError("VAULT_USAGE_TAMPERED", "usage hash does not match")
        load_policy(project_root)
        try:
            from .integrity import check_integrity

            check = check_integrity(project_root)
            changed = {item.get("path") for item in check.get("changed", [])}
            missing = {item.get("path") for item in check.get("missing", [])}
            relevant_changed = bool(changed & {POLICY_FILE, f"vault/{USAGE_CORTEX}"})
            if check.get("registry_present") and (relevant_changed or missing & {POLICY_FILE, f"vault/{USAGE_CORTEX}"}):
                raise VaultError("VAULT_POLICY_TAMPERED", "policy or usage changed outside the handler")
            result["integrity"] = "in_sync" if not changed and not missing else "drift"
        except VaultError:
            raise
        except Exception:
            result["integrity"] = "unavailable"
    except VaultError as exc:
        result["ok"] = False
        result["error"] = exc.code
        result["message"] = exc.message
    return result


def parse_dotenv(text: str) -> tuple[dict[str, str], list[dict[str, Any]]]:
    values: dict[str, str] = {}
    problems: list[dict[str, Any]] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("- "):
            line = line[2:].strip()
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            problems.append({"line": number, "key": "", "reason": "missing '='"})
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if not _KEY_NAME_RE.match(name):
            problems.append({"line": number, "key": name[:40], "reason": "invalid name"})
            continue
        values[name] = value
    return values, problems


def import_dotenv(project_root: Path, source: Path, *, keep_original: bool = False,
                  overwrite: bool = False, kind: str | None = None) -> dict[str, Any]:
    _require_tty("vault import")
    if not source.is_file():
        raise VaultError("VAULT_SECRET_NOT_FOUND", f"{source} does not exist")
    if kind is not None and _validate_kind(kind) != "token":
        raise VaultError(
            "VAULT_KIND_INVALID",
            "dotenv import only supports token credentials; use 'arqux vault set --stdin-json' "
            "for multi-field bundles",
        )
    text = source.read_text(encoding="utf-8")
    values, problems = parse_dotenv(text)
    data = load_vault(project_root)
    entries = data.setdefault("entries", {})
    imported: list[str] = []
    skipped: list[str] = []
    for name, value in values.items():
        if name in entries and not overwrite:
            skipped.append(name)
            continue
        _scan_metadata("")
        _write_secret(project_root, name, value, kind="token")
        imported.append(name)
    key = _load_key()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raw = source.read_bytes()
    envelope = _seal(
        {"source": source.name, "content_b64": base64.b64encode(raw).decode()},
        key,
        f"{project_root.name}:import",
    )
    _secure_write(imports_dir(project_root) / f"credentials-{stamp}.enc", envelope)
    if not keep_original:
        source.unlink()
    _audit(project_root, "vault_import", "architect",
           f"imported={len(imported)} skipped={len(skipped)} problems={len(problems)}")
    return {
        "imported": imported, "skipped": skipped, "problems": problems,
        "archive": str(imports_dir(project_root) / f"credentials-{stamp}.enc"),
        "original_kept": keep_original,
    }


def _vrq_path(project_root: Path, vrq: str, *, used: bool = False) -> Path:
    base = requests_dir(project_root) / (USED_DIR if used else "")
    return base / f"{vrq}.json"


def request_secret(project_root: Path, name: str, *, reason: str = "", ttl_minutes: int = 10) -> dict[str, Any]:
    name = _validate_name(name)
    actor, is_human = resolve_exec_actor(project_root)
    if is_human:
        raise VaultError("VAULT_IDENTITY_REQUIRED", "requests are created by agents; humans use vault set")
    authorize(project_root, actor, name, "request")
    pending = list(requests_dir(project_root).glob("VRQ-*.json"))
    same = [p for p in pending if _request_matches(p, actor, name)]
    if len(same) >= 3:
        raise VaultError("VAULT_REQUEST_LIMIT", "too many pending requests for this key")
    vrq = "VRQ-" + secrets.token_hex(16)
    created = datetime.now(timezone.utc)
    payload = {
        "id": vrq, "project": project_root.name, "key": name,
        "actor": actor, "uid": _current_uid(), "reason": reason,
        "created": created.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "expires": (created + timedelta(minutes=max(1, ttl_minutes))).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "state": "pending",
    }
    _ensure_dir(requests_dir(project_root))
    _atomic_json(_vrq_path(project_root, vrq), payload)
    _audit(project_root, "vault_request", actor, f"name={name} vrq={vrq}")
    return payload


def _request_matches(path: Path, actor: str, name: str) -> bool:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return False
    return data.get("actor") == actor and data.get("key") == name and data.get("state") == "pending"


def _load_request(project_root: Path, vrq: str) -> tuple[dict[str, Any], bool]:
    pending = _vrq_path(project_root, vrq)
    used = _vrq_path(project_root, vrq, used=True)
    if pending.exists():
        return json.loads(_secure_read(pending).decode()), False
    if used.exists():
        return json.loads(_secure_read(used).decode()), True
    raise VaultError("VAULT_REQUEST_NOT_FOUND", f"request {vrq} not found")


def fulfill_request(project_root: Path, vrq: str) -> dict[str, Any]:
    _require_tty("vault fulfill")
    if not re.fullmatch(r"VRQ-[0-9a-f]{32}", vrq):
        raise VaultError("VAULT_REQUEST_NOT_FOUND", "invalid request id")
    data, used = _load_request(project_root, vrq)
    if used:
        raise VaultError("VAULT_REQUEST_USED", "request already fulfilled")
    if data.get("state") != "pending":
        raise VaultError("VAULT_REQUEST_USED", "request is not pending")
    # Windows has no uid ownership model: the project binding is the only
    # enforceable check there (documented residual in THREAT_MODEL).
    uid_matches = (not _IS_POSIX) or data.get("uid") == _current_uid()
    if data.get("project") != project_root.name or not uid_matches:
        raise VaultError("VAULT_REQUEST_NOT_FOUND", "request does not belong to this project/user")
    expires = str(data.get("expires", ""))
    if expires and expires < _now():
        raise VaultError("VAULT_REQUEST_EXPIRED", "request expired")
    key = str(data["key"])
    vault_data = load_vault(project_root)
    existing_raw = vault_data.get("entries", {}).get(key)
    existing = _normalize_entry(key, existing_raw) if isinstance(existing_raw, dict) else None
    kind = existing["kind"] if existing else "token"
    if kind == "token":
        value = getpass.getpass(f"Value for {key}: ")
        if not value:
            raise VaultError("VAULT_VALUE_EMPTY", "credential value cannot be empty")
        _write_secret(project_root, key, value)
    else:
        spec = CREDENTIAL_KINDS[kind]
        field_meta = spec.get("fields") or {}
        fields: dict[str, str] = {}
        for field in list(spec["required"]) + list(spec["optional"]):
            entered = getpass.getpass(f"{field} for {key}: ")
            if entered:
                fields[field] = _canonical_value(
                    entered, multiline=bool((field_meta.get(field) or {}).get("multiline"))
                )
            elif field in spec["required"]:
                raise VaultError("VAULT_FIELD_MISSING", f"fulfill requires non-empty field {field!r}")
        _write_secret(project_root, key, fields=fields)
    data["state"] = "used"
    data["fulfilled"] = _now()
    _ensure_dir(requests_dir(project_root) / USED_DIR)
    _atomic_json(_vrq_path(project_root, vrq, used=True), data)
    _vrq_path(project_root, vrq).unlink(missing_ok=True)
    _audit(project_root, "vault_grant", data.get("actor", "architect"), f"name={data['key']} vrq={vrq}")
    return {"key": data["key"], "actor": data.get("actor"), "state": "used"}


def bindings_path(project_root: Path) -> Path:
    return vault_dir(project_root) / BINDINGS_FILE


def load_bindings(project_root: Path) -> list[dict[str, Any]]:
    path = bindings_path(project_root)
    if not path.exists():
        return []
    try:
        from .cortex.reader import cortex_to_dict

        doc = cortex_to_dict(_secure_read(path).decode())
    except VaultError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise VaultError("VAULT_BINDING_INVALID", f"bindings file is unreadable: {exc}") from exc
    bindings: list[dict[str, Any]] = []
    for section in doc.get("sections", []):
        for entry in section.get("entries", []):
            if entry.get("sigil") != "BND":
                continue
            attrs = entry.get("attrs")
            if not isinstance(attrs, dict):
                continue
            raw_creds = attrs.get("credentials")
            if isinstance(raw_creds, str):
                try:
                    creds = json.loads(raw_creds)
                except Exception:  # noqa: BLE001
                    raise VaultError("VAULT_BINDING_INVALID", "bindings credentials payload is invalid") from None
            else:
                creds = raw_creds or []
            bindings.append({
                "id": str(attrs.get("name") or entry.get("name") or ""),
                "project": str(attrs.get("project") or project_root.name),
                "credentials": creds if isinstance(creds, list) else [],
                "updated": str(attrs.get("updated") or ""),
            })
    return bindings


def save_bindings(project_root: Path, bindings: list[dict[str, Any]]) -> None:
    from .cortex.writer import write_cortex_from_json

    entries = []
    for binding in bindings:
        attrs = {
            "name": str(binding["id"]),
            "project": str(binding.get("project") or project_root.name),
            "credentials": json.dumps(
                binding.get("credentials") or [], ensure_ascii=False, sort_keys=True
            ),
            "updated": str(binding.get("updated") or _now()),
        }
        entries.append({"sigil": "BND", "name": str(binding["id"]), "attrs": attrs})
    doc = {"sections": [{"id": "$1", "title": "BINDINGS", "entries": entries, "comments": []}]}
    path = bindings_path(project_root)
    _secure_write(path, write_cortex_from_json(doc).encode())
    try:
        from .integrity import record_governance_write

        record_governance_write(path, force=True)
    except Exception:  # noqa: BLE001
        pass


def _validate_binding_credentials(
    project_root: Path, credentials: Any
) -> list[dict[str, Any]]:
    if not isinstance(credentials, list) or not credentials:
        raise VaultError("VAULT_BINDING_INVALID", "binding requires a non-empty credentials list")
    try:
        index = read_index(project_root)
    except VaultError:
        raise
    rows = {str(row.get("name")): row for row in index.get("entries", [])}
    cleaned: list[dict[str, Any]] = []
    seen_creds: set[str] = set()
    env_owner: dict[str, str] = {}
    for item in credentials:
        if not isinstance(item, dict):
            raise VaultError("VAULT_BINDING_INVALID", "each binding credential must be an object")
        cred = _validate_name(str(item.get("credential") or item.get("name") or ""))
        if cred in seen_creds:
            raise VaultError("VAULT_BINDING_INVALID", f"duplicate credential {cred} in binding")
        seen_creds.add(cred)
        field_map = item.get("fields")
        if not isinstance(field_map, dict) or not field_map:
            raise VaultError("VAULT_BINDING_INVALID", f"binding for {cred} requires a fields mapping")
        row = rows.get(cred)
        allowed: set[str] | None = None
        if row is not None:
            kind = str(row.get("kind") or "token")
            spec = CREDENTIAL_KINDS.get(kind)
            if spec is not None:
                allowed = set(spec["required"]) | set(spec["optional"])
        cleaned_fields: dict[str, str] = {}
        for field, raw_env in field_map.items():
            fname = str(field).strip().lower()
            if not _FIELD_NAME_RE.match(fname):
                raise VaultError("VAULT_BINDING_INVALID", f"invalid field name {field!r} in binding for {cred}")
            if allowed is not None and fname not in allowed:
                raise VaultError("VAULT_BINDING_INVALID", f"field {fname!r} is not declared for {cred}")
            env_name = validate_env_name(str(raw_env))
            owner = f"{cred}:{fname}"
            if env_name in env_owner and env_owner[env_name] != owner:
                raise VaultError(
                    "VAULT_ENV_COLLISION",
                    f"environment variable {env_name!r} is mapped twice in the binding",
                )
            env_owner[env_name] = owner
            cleaned_fields[fname] = env_name
        cleaned.append({"credential": cred, "fields": cleaned_fields})
    return cleaned


def set_binding(
    project_root: Path,
    binding_id: str,
    credentials: list[dict[str, Any]],
    *,
    require_tty: bool = True,
    actor: str = "architect",
) -> dict[str, Any]:
    if require_tty:
        _require_tty("vault binding")
    binding_id = str(binding_id or "").strip()
    if not _BINDING_ID_RE.match(binding_id):
        raise VaultError("VAULT_BINDING_INVALID", f"invalid binding id: {binding_id!r}")
    cleaned = _validate_binding_credentials(project_root, credentials)
    bindings = load_bindings(project_root)
    now = _now()
    record = {
        "id": binding_id,
        "project": project_root.name,
        "credentials": cleaned,
        "updated": now,
    }
    for index, current in enumerate(bindings):
        if current.get("id") == binding_id:
            bindings[index] = record
            break
    else:
        bindings.append(record)
    save_bindings(project_root, bindings)
    _audit(project_root, "vault_binding_change", actor,
           f"binding={binding_id} credentials={','.join(c['credential'] for c in cleaned)} action=set")
    return record


def remove_binding(
    project_root: Path, binding_id: str, *, require_tty: bool = True, actor: str = "architect"
) -> dict[str, Any]:
    if require_tty:
        _require_tty("vault binding")
    binding_id = str(binding_id or "").strip()
    if not _BINDING_ID_RE.match(binding_id):
        raise VaultError("VAULT_BINDING_INVALID", f"invalid binding id: {binding_id!r}")
    bindings = load_bindings(project_root)
    remaining = [b for b in bindings if b.get("id") != binding_id]
    if len(remaining) == len(bindings):
        raise VaultError("VAULT_BINDING_INVALID", f"binding {binding_id} not found")
    save_bindings(project_root, remaining)
    _audit(project_root, "vault_binding_change", actor, f"binding={binding_id} action=remove")
    return {"id": binding_id, "removed": True}


def list_bindings(project_root: Path) -> list[dict[str, Any]]:
    return load_bindings(project_root)


def parse_bind_spec(spec: str) -> dict[str, Any]:
    """Parse an inline binding spec: ``NAME`` or ``NAME:FIELD=VAR,...``."""
    text = str(spec or "").strip()
    if not text:
        raise VaultError("VAULT_BINDING_INVALID", "empty --bind specification")
    if ":" not in text:
        return {"credential": _validate_name(text), "fields": None, "source": "bind"}
    name, _, raw_map = text.partition(":")
    cred = _validate_name(name)
    fields: dict[str, str] = {}
    for raw_item in raw_map.split(","):
        item = raw_item.strip()
        if not item:
            continue
        field, sep, raw_env = item.partition("=")
        if not sep:
            raise VaultError(
                "VAULT_BINDING_INVALID",
                f"invalid bind mapping {item!r}; expected FIELD=ENV_VAR",
            )
        fname = field.strip().lower()
        if not _FIELD_NAME_RE.match(fname):
            raise VaultError("VAULT_BINDING_INVALID", f"invalid field name {field!r} in bind spec")
        fields[fname] = validate_env_name(raw_env.strip())
    if not fields:
        raise VaultError("VAULT_BINDING_INVALID", "bind spec with ':' requires FIELD=ENV mappings")
    return {"credential": cred, "fields": fields, "source": "bind"}


def _execution_specs(
    project_root: Path,
    *,
    keys: list[str] | None = None,
    bind_specs: list[str] | tuple[str, ...] | None = None,
    binding: str | None = None,
) -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []
    for name in keys or []:
        cred = _validate_name(str(name))
        specs.append({"credential": cred, "fields": None, "source": "keys"})
    for raw_spec in bind_specs or []:
        specs.append(parse_bind_spec(raw_spec))
    if binding:
        binding_id = str(binding).strip()
        matches = [b for b in load_bindings(project_root) if b.get("id") == binding_id]
        if not matches:
            raise VaultError("VAULT_BINDING_INVALID", f"binding {binding_id} not found")
        profile = matches[0]
        if str(profile.get("project") or project_root.name) != project_root.name:
            raise VaultError("VAULT_BINDING_INVALID", "binding belongs to another project")
        for item in profile.get("credentials", []):
            specs.append({
                "credential": _validate_name(str(item.get("credential") or "")),
                "fields": dict(item.get("fields") or {}),
                "source": "binding",
            })
    if not specs:
        raise VaultError(
            "VAULT_POLICY_DENIED",
            "exec is deny-by-default: pass --only, --keys, --bind or --binding",
        )
    return specs


def _build_exec_plan(
    project_root: Path,
    *,
    actor: str,
    command_binary: str,
    keys: list[str] | None = None,
    bind_specs: list[str] | tuple[str, ...] | None = None,
    binding: str | None = None,
) -> list[dict[str, Any]]:
    """Resolve credentials/env maps and authorize from the index (no decryption)."""
    specs = _execution_specs(project_root, keys=keys, bind_specs=bind_specs, binding=binding)
    index = read_index(project_root)
    rows = {str(row.get("name")): row for row in index.get("entries", [])}
    env_owner: dict[str, str] = {}
    plan: list[dict[str, Any]] = []
    for spec in specs:
        cred = spec["credential"]
        row = rows.get(cred)
        denial: tuple[str, str] | None = None
        kind = ""
        variables: dict[str, str] = {}
        if row is None:
            denial = (
                "VAULT_BINDING_CREDENTIAL_MISSING" if spec.get("source") == "binding" else "VAULT_SECRET_NOT_FOUND",
                f"credential {cred} not found",
            )
        else:
            kind = str(row.get("kind") or "token")
            spec_meta = CREDENTIAL_KINDS.get(kind)
            if spec_meta is None:
                raise VaultError("VAULT_KIND_INVALID", f"credential {cred} has unknown kind {kind!r}")
            required = tuple(spec_meta["required"])
            optional = tuple(spec_meta["optional"])
            allowed = set(required) | set(optional)
            actual_fields = set(row.get("fields") or [])
            if spec["fields"] is None:
                env_map = row.get("env_map") or _default_env_map(cred, kind)
                for field, raw_env in env_map.items():
                    field = str(field)
                    if field not in actual_fields:
                        continue
                    env_name = validate_env_name(str(raw_env))
                    if env_name in env_owner:
                        raise VaultError(
                            "VAULT_ENV_COLLISION",
                            f"environment variable {env_name!r} is mapped by {env_owner[env_name]} and {cred}",
                        )
                    env_owner[env_name] = cred
                    variables[env_name] = field
            else:
                for raw_field, raw_env in spec["fields"].items():
                    field = str(raw_field).strip().lower()
                    if field not in allowed:
                        raise VaultError(
                            "VAULT_BINDING_INVALID",
                            f"bind references field {field!r} not declared for {kind!r}",
                        )
                    if field not in actual_fields:
                        raise VaultError(
                            "VAULT_BINDING_INVALID",
                            f"bind references field {field!r} missing in credential {cred}",
                        )
                    env_name = validate_env_name(str(raw_env))
                    owner = f"{cred}:{field}"
                    if env_name in env_owner and env_owner[env_name] != owner:
                        raise VaultError(
                            "VAULT_ENV_COLLISION",
                            f"environment variable {env_name!r} is mapped by {env_owner[env_name]} and {owner}",
                        )
                    env_owner[env_name] = owner
                    variables[env_name] = field
        rule: dict[str, Any] = {}
        if denial is None:
            if row.get("disabled"):
                denial = ("VAULT_KEY_DISABLED", f"credential {cred} is disabled")
            elif row.get("expires_at") and str(row["expires_at"]) < _today():
                denial = ("VAULT_EXPIRED", f"credential {cred} is expired")
        if denial is None:
            try:
                rule = authorize(project_root, actor, cred, "exec", binary=command_binary)
            except VaultError as exc:
                denial = (exc.code, exc.message)
        entry: dict[str, Any] = {
            "credential": cred,
            "kind": kind,
            "variables": variables,
            "_rule": rule,
        }
        if denial is not None:
            entry.update({
                "decision": "denied",
                "error": {"code": denial[0], "message": denial[1]},
                "missing_step": "grant_or_policy",
                "next_command": (
                    f"arqux vault grant add {cred} --agent {actor} "
                    f"--purpose '<reason>' --binary {command_binary}"
                ),
                "hint": (
                    "effective consumers for env-injected tokens: (1) 'arqux "
                    f"vault proxy --bind {cred} --allow-host <api.host>' — the "
                    "token never reaches argv/env; (2) {ENV_NAME} placeholders "
                    "in args (expanded post-authorization; argv[0] never "
                    "expands). A non-'*' grant only authorizes binaries "
                    "allowlisted by policy — '--binary '*' for an open grant, "
                    "'--until session' to tie it to the session."
                ),
                "manual_ref": "handler.how_to(topic='vault')",
            })
        else:
            entry.update({
                "decision": "allowed",
                "rule": str(rule.get("name") or ""),
                "grant_id": str(rule.get("grant_id") or ""),
            })
        plan.append(entry)
    return plan


def _public_plan(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {k: v for k, v in entry.items() if not str(k).startswith("_")}
        for entry in entries
    ]


_ARG_PLACEHOLDER_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _expand_injected_argv(argv: list[str], injected: dict[str, str]) -> list[str]:
    """Substitute ``{ENV_NAME}`` placeholders with vault-injected values only.

    Expansion runs post-authorization and post-decryption. argv[0] is never
    expanded: policy and grants validated the unexpanded binary, so expanding
    it would let a placeholder launder the checked binary into a different
    one. Placeholders for names absent from ``injected`` stay literal — the
    process environment is never read.
    """
    if not injected or len(argv) < 2:
        return argv
    return [
        argv[0],
        *(
            _ARG_PLACEHOLDER_RE.sub(lambda m: injected.get(m.group(1), m.group(0)), arg)
            for arg in argv[1:]
        ),
    ]


def explain_execution(
    project_root: Path,
    command: list[str],
    *,
    keys: list[str] | None = None,
    bind_specs: list[str] | tuple[str, ...] | None = None,
    binding: str | None = None,
    actor: str | None = None,
) -> dict[str, Any]:
    """Return the execution plan without decrypting the vault or running anything."""
    if not command:
        raise VaultError("VAULT_POLICY_DENIED", "exec requires a command")
    if actor is None:
        resolved, _ = resolve_exec_actor(project_root)
        actor = resolved
    plan = _build_exec_plan(
        project_root,
        actor=actor,
        command_binary=command[0],
        keys=keys,
        bind_specs=bind_specs,
        binding=binding,
    )
    public = _public_plan(plan)
    decision = "allowed" if public and all(p["decision"] == "allowed" for p in public) else "denied"
    denied = [p for p in public if p["decision"] == "denied"]
    return {
        "schema_version": 1,
        "project": project_root.name,
        "actor": actor,
        "binding": binding or None,
        "binary": os.path.basename(command[0]),
        "decision": decision,
        "credentials": public,
        "next_command": denied[0].get("next_command") if denied else "",
        "missing_step": denied[0].get("missing_step") if denied else "",
        "hint": denied[0].get("hint") if denied else "",
        "manual_ref": "handler.how_to(topic='vault')",
    }


def exec_with_secrets(
    project_root: Path,
    keys: list[str] | None,
    command: list[str],
    *,
    bind_specs: list[str] | tuple[str, ...] | None = None,
    binding: str | None = None,
) -> int:
    selection = list(keys or [])
    if not selection and not bind_specs and not binding:
        raise VaultError(
            "VAULT_POLICY_DENIED",
            "exec is deny-by-default: pass --only, --keys, --bind or --binding",
        )
    if not command:
        raise VaultError("VAULT_POLICY_DENIED", "exec requires a command")
    actor, _ = resolve_exec_actor(project_root)
    plan = _build_exec_plan(
        project_root,
        actor=actor,
        command_binary=command[0],
        keys=selection or None,
        bind_specs=bind_specs,
        binding=binding,
    )
    denied = [entry for entry in plan if entry["decision"] != "allowed"]
    if denied:
        first = denied[0]
        error = first.get("error") or {}
        exc = VaultError(
            str(error.get("code") or "VAULT_POLICY_DENIED"),
            str(error.get("message") or "credential exec denied"),
        )
        for attr in ("missing_step", "next_command", "manual_ref", "hint"):
            if first.get(attr):
                setattr(exc, attr, first[attr])
        raise exc
    # Decryption happens only after every credential in the plan was authorized.
    data = load_vault(project_root)
    entries = data.get("entries", {})
    injected: dict[str, str] = {}
    used_grants: list[str] = []
    used_credentials: list[str] = []
    for entry_plan in plan:
        cred = entry_plan["credential"]
        if cred not in entries:
            raise VaultError("VAULT_SECRET_NOT_FOUND", f"credential {cred} not found")
        entry = _normalize_entry(cred, entries[cred])
        if entry.get("disabled"):
            raise VaultError("VAULT_KEY_DISABLED", f"credential {cred} is disabled")
        if _entry_expired(entry):
            raise VaultError("VAULT_EXPIRED", f"credential {cred} is expired")
        fields = entry["fields"]
        for env_name, field in entry_plan["variables"].items():
            if field not in fields:
                raise VaultError(
                    "VAULT_BINDING_INVALID",
                    f"bind references field {field!r} missing in credential {cred}",
                )
            if env_name in os.environ:
                raise VaultError(
                    "VAULT_ENV_COLLISION",
                    f"environment variable {env_name!r} already exists in the process environment",
                )
            if env_name in injected:
                raise VaultError(
                    "VAULT_ENV_COLLISION",
                    f"environment variable {env_name!r} is injected by more than one credential",
                )
            injected[env_name] = str(fields[field])
        rule = entry_plan.get("_rule") or {}
        _check_quota(project_root, actor, [cred], rule)
        if entry_plan.get("grant_id"):
            used_grants.append(str(entry_plan["grant_id"]))
        if cred not in used_credentials:
            used_credentials.append(cred)
    env = os.environ.copy()
    env.update(injected)
    command = _expand_injected_argv(command, injected)
    _increment_usage(project_root, actor, used_credentials)
    grant_field = f" grants={','.join(sorted(set(used_grants)))}" if used_grants else ""
    _audit(
        project_root,
        "vault_access",
        actor,
        f"keys={','.join(sorted(used_credentials))} bin={os.path.basename(command[0])} "
        f"hash={hashlib.sha256(' '.join(command).encode()).hexdigest()[:12]}"
        f"{grant_field}",
    )
    return subprocess.run(command, env=env).returncode


def _proxy_binary() -> str:
    """Effective binary path the proxy authorizes as: the arqux CLI itself."""
    found = shutil.which("arqux")
    if found:
        return os.path.realpath(found)
    return os.path.realpath(sys.argv[0] or "arqux")


def _proxy_field(fields: dict[str, Any], requested: str) -> str:
    if requested:
        name = str(requested).strip().lower()
        if name not in fields:
            raise VaultError(
                "VAULT_BINDING_INVALID",
                f"field {name!r} missing in credential",
            )
        return name
    for candidate in _PROXY_FIELD_PREFERENCE:
        if candidate in fields:
            return candidate
    available = sorted(fields)
    if not available:
        raise VaultError("VAULT_BINDING_INVALID", "credential has no fields")
    return available[0]


def run_secret_proxy(
    project_root: Path,
    credential: str,
    *,
    allow_host: str,
    field: str = "",
    header_templates: list[str] | tuple[str, ...] | None = None,
    port: int = 0,
    scheme: str = "https",
    reauth_interval: float = 15.0,
) -> int:
    """Run a localhost secret broker forwarding to one allowlisted host.

    The token lives only inside this process: it is rendered into the header
    templates once and injected per upstream request. Clients call
    ``http://127.0.0.1:<port>/<path>`` with plain tools. Authorization is the
    same gate as ``vault exec`` (binary = the arqux CLI) and is re-evaluated on
    every request plus on a watchdog interval, so a revoked grant, a closed
    session or a policy edit take effect without a restart.
    """
    import http.client
    import http.server
    import threading

    credential = _validate_name(credential)
    host = str(allow_host or "").strip()
    if not _PROXY_HOST_RE.match(host):
        raise VaultError("VAULT_PROXY_INVALID", f"invalid --allow-host {allow_host!r}")
    upstream_host, _, raw_port = host.partition(":")
    scheme = str(scheme or "https").strip().lower()
    if scheme not in ("http", "https"):
        raise VaultError("VAULT_PROXY_INVALID", f"invalid scheme {scheme!r}")
    upstream_port = int(raw_port) if raw_port else (443 if scheme == "https" else 80)
    try:
        port = int(port or 0)
    except (TypeError, ValueError):
        raise VaultError("VAULT_PROXY_INVALID", "port must be an integer") from None
    if not 0 <= port <= 65535:
        raise VaultError("VAULT_PROXY_INVALID", "port out of range")
    templates = list(header_templates or []) or [
        f"Authorization: Bearer {_PROXY_SECRET_TOKEN}"
    ]
    rendered: list[tuple[str, str]] = []
    has_secret_slot = False
    for raw_template in templates:
        hname, sep, hvalue = str(raw_template).partition(":")
        hname = hname.strip()
        if not sep or not _PROXY_HEADER_NAME_RE.match(hname):
            raise VaultError(
                "VAULT_PROXY_INVALID",
                f"invalid --header {raw_template!r}; expected 'Name: value'",
            )
        if "\n" in hvalue or "\r" in hvalue:
            raise VaultError("VAULT_PROXY_INVALID", "--header must not contain newlines")
        if _PROXY_SECRET_TOKEN in hvalue:
            has_secret_slot = True
        rendered.append((hname, hvalue.strip()))
    if not has_secret_slot:
        raise VaultError(
            "VAULT_PROXY_INVALID",
            f"at least one --header must contain {_PROXY_SECRET_TOKEN}",
        )

    actor, _ = resolve_exec_actor(project_root)
    binary = _proxy_binary()

    def _reauthorize() -> None:
        authorize(project_root, actor, credential, "exec", binary=binary)

    try:
        rule = _reauthorize()
    except VaultError as exc:
        exc.missing_step = "grant_or_policy"
        exc.next_command = (
            f"arqux vault grant add {credential} --agent {actor} "
            f"--purpose '<reason>' --binary '{binary}'"
        )
        exc.manual_ref = "handler.how_to(topic='vault')"
        raise
    data = load_vault(project_root)
    entries = data.get("entries", {})
    if credential not in entries:
        raise VaultError("VAULT_SECRET_NOT_FOUND", f"credential {credential} not found")
    entry = _normalize_entry(credential, entries[credential])
    if entry.get("disabled"):
        raise VaultError("VAULT_KEY_DISABLED", f"credential {credential} is disabled")
    if _entry_expired(entry):
        raise VaultError("VAULT_EXPIRED", f"credential {credential} is expired")
    fname = _proxy_field(entry["fields"], field)
    secret_value = str(entry["fields"][fname])
    injected_headers = [
        (n, v.replace(_PROXY_SECRET_TOKEN, secret_value)) for n, v in rendered
    ]
    injected_names = {n.lower() for n, _ in injected_headers}
    _check_quota(project_root, actor, [credential], rule or {})
    _increment_usage(project_root, actor, [credential])

    conn_cls = (
        http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
    )
    state: dict[str, Any] = {"requests": 0, "shutdown_reason": ""}

    class _Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "ArqUXVaultProxy/1.0"

        def log_message(self, *args: Any) -> None:  # request lines may carry tokens
            return

        def _reply(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _handle(self) -> None:
            if self.path.rstrip("/") == "/__vault_proxy/health":
                self._reply(200, {"status": "ok", "upstream": f"{scheme}://{host}"})
                return
            if (
                self.path.rstrip("/") == "/__vault_proxy/shutdown"
                and self.command == "POST"
            ):
                self._reply(200, {"status": "stopping"})
                state["shutdown_reason"] = "shutdown endpoint"
                threading.Thread(target=server.shutdown, daemon=True).start()
                return
            if not self.path.startswith("/"):
                self._reply(400, {
                    "error": "VAULT_PROXY_INVALID",
                    "message": "origin-form path required",
                })
                return
            try:
                _reauthorize()
            except VaultError as exc:
                self._reply(403, {"error": exc.code, "message": exc.message})
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            body = self.rfile.read(length) if length > 0 else None
            upstream = conn_cls(upstream_host, upstream_port, timeout=60)
            try:
                upstream.putrequest(
                    self.command, self.path, skip_host=True, skip_accept_encoding=True
                )
                upstream.putheader("Host", host)
                for hname, hvalue in self.headers.items():
                    lname = hname.lower()
                    if (
                        lname in _PROXY_HOP_BY_HOP
                        or lname in injected_names
                        or lname == "content-length"
                    ):
                        continue
                    upstream.putheader(hname, hvalue)
                for hname, hvalue in injected_headers:
                    upstream.putheader(hname, hvalue)
                if body is not None:
                    upstream.putheader("Content-Length", str(len(body)))
                upstream.endheaders(body)
                resp = upstream.getresponse()
                payload = resp.read()
                self.send_response(resp.status)
                for hname, hvalue in resp.getheaders():
                    lname = hname.lower()
                    if lname in _PROXY_HOP_BY_HOP or lname == "content-length":
                        continue
                    self.send_header(hname, hvalue)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                state["requests"] += 1
                _audit(
                    project_root,
                    "vault_proxy_req",
                    actor,
                    f"cred={credential} method={self.command} "
                    f"path={self.path.split('?', 1)[0]} status={resp.status}",
                )
            except Exception:
                self._reply(502, {
                    "error": "VAULT_PROXY_UPSTREAM",
                    "message": "upstream request failed",
                })
            finally:
                upstream.close()

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = _handle  # noqa: N815

    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    bound_port = server.server_address[1]
    stop = threading.Event()

    def _watchdog() -> None:
        interval = max(5.0, float(reauth_interval or 15.0))
        while not stop.wait(interval):
            try:
                _reauthorize()
            except Exception:  # noqa: BLE001 — any lost auth closes the window
                state["shutdown_reason"] = "authorization lost"
                server.shutdown()
                return

    watchdog = threading.Thread(
        target=_watchdog, name="vault-proxy-watchdog", daemon=True
    )
    watchdog.start()
    _audit(
        project_root,
        "vault_proxy_start",
        actor,
        f"cred={credential} field={fname} upstream={scheme}://{host} "
        f"port={bound_port} bin={os.path.basename(binary)}",
    )
    print(f"VAULT_PROXY_ADDR=http://127.0.0.1:{bound_port}", flush=True)
    print(
        f"vault proxy: {credential}:{fname} -> {scheme}://{host} "
        "(authorization re-checked per request; Ctrl-C to stop)",
        file=sys.stderr,
        flush=True,
    )
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
        _audit(
            project_root,
            "vault_proxy_stop",
            actor,
            f"cred={credential} requests={state['requests']} "
            f"reason={state['shutdown_reason'] or 'stopped'}",
        )
    return 0


def expand_key_selection(project_root: Path, *, only: str | None, keys: str | None) -> list[str]:
    index = read_index(project_root)
    available = sorted(str(row.get("name")) for row in index.get("entries", []))
    if keys:
        names = [item.strip() for item in keys.split(",") if item.strip()]
        return [name for name in names if name in available]
    if only:
        prefixes = [item.strip() for item in only.split(",") if item.strip()]
        return [name for name in available if any(name.startswith(p) for p in prefixes)]
    raise VaultError("VAULT_POLICY_DENIED", "exec is deny-by-default: pass --only or --keys")


def project_root(path: str | None = None) -> Path:
    root = find_project_root(start=path or os.getcwd())
    if root is None:
        raise VaultError("VAULT_PROJECT_MISMATCH", "no governed project found")
    if root.name == ARQUX_DIR:
        root = root.parent
    return root
