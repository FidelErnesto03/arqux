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
VAULT_DIR = "vault"
VAULT_FILE = "vault.enc"
VAULT_INDEX = "vault.index"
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

#: Credential shapes (BLP-010). Each field is encrypted inside the same entry;
#: only the field *names* reach the index.
CREDENTIAL_KINDS: dict[str, dict[str, Any]] = {
    "token": {
        "required": ("token",),
        "optional": (),
        "env": {"token": "{name}"},
    },
    "user_password": {
        "required": ("username", "password"),
        "optional": (),
        "env": {"username": "{name}_USER", "password": "{name}_PASS"},
    },
    "client_secret": {
        "required": ("client_id", "client_secret"),
        "optional": (),
        "env": {"client_id": "{name}_CLIENT_ID", "client_secret": "{name}_CLIENT_SECRET"},
    },
    "private_key": {
        "required": ("private_key",),
        "optional": ("passphrase",),
        "env": {"private_key": "{name}_PRIVATE_KEY", "passphrase": "{name}_PASSPHRASE"},
    },
    "connection_string": {
        "required": ("dsn",),
        "optional": (),
        "env": {"dsn": "{name}"},
    },
}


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


def _normalize_entry(name: str, entry: dict[str, Any]) -> dict[str, Any]:
    """Upgrade a v1 entry (``value``) to the typed v2 shape in memory.

    The encrypted envelope version is unchanged (AAD compatibility); the entry
    gains ``kind``/``fields``/``env_map`` and keeps ``value`` for token entries
    so BLP-009 readers and tests continue to work.
    """
    if not isinstance(entry, dict):
        raise VaultError("VAULT_CORRUPT", f"credential {name} is malformed")
    kind = str(entry.get("kind") or "token").lower()
    if kind not in CREDENTIAL_KINDS:
        raise VaultError("VAULT_KIND_INVALID", f"credential {name} has unknown kind {kind!r}")
    fields = entry.get("fields")
    if not isinstance(fields, dict) or not fields:
        value = entry.get("value")
        fields = {"token": str(value)} if value is not None else {}
    fields = {str(k): str(v) for k, v in fields.items()}
    env_map = entry.get("env_map")
    if not isinstance(env_map, dict) or not env_map:
        env_map = _default_env_map(name, kind)
    entry["kind"] = kind
    entry["fields"] = fields
    entry["env_map"] = env_map
    entry["version"] = 2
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
    for field, env_name in env_map.items():
        if field in fields:
            out[str(env_name)] = str(fields[field])
    return out


def _primary_value(name: str, entry: dict[str, Any]) -> str:
    entry = _normalize_entry(name, entry)
    fields = entry["fields"]
    if "token" in fields:
        return str(fields["token"])
    if "password" in fields:
        return str(fields["password"])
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


def _grant_expired(grant: dict[str, Any]) -> bool:
    expires = str(grant.get("expires_at") or "")
    return bool(expires) and expires < _now()


def _validate_grant_binary(binary: str) -> str:
    if not binary:
        return ""
    real = _binary_real(binary)
    if not real:
        raise VaultError("VAULT_BINARY_DENIED", f"binary {binary!r} not found")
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
        "expires_at": (now + timedelta(minutes=ttl)).isoformat().replace("+00:00", "Z"),
        "status": "active",
    }
    grants = load_grants(project_root)
    grants.append(grant)
    save_grants(project_root, grants)
    _audit(project_root, "vault_grant", actor,
           f"grant={grant['id']} name={credential} agent={agent} ttl={ttl}m")
    return grant


def revoke_grant(project_root: Path, grant_id: str, *, actor: str = "architect") -> dict[str, Any]:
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
        grants = [g for g in grants if g.get("status") == "active" and not _grant_expired(g)]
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
        if grant.get("status") != "active" or _grant_expired(grant):
            continue
        if str(grant.get("project") or project_root.name) != project_root.name:
            continue
        if str(grant.get("agent") or "").casefold() != str(actor).casefold():
            continue
        if key and grant.get("credential") != key:
            continue
        if grant.get("execution") and execution and grant.get("execution") != execution:
            continue
        grant_binary = str(grant.get("binary") or "")
        if binary and grant_binary and _binary_real(binary) != grant_binary:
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
        "schema_version": 2,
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
    """Upgrade entries to the typed v2 shape in place, idempotently.

    The encrypted envelope version and AAD stay unchanged (BLP-009
    compatibility); ``value`` becomes ``fields.token`` with ``kind=token``.
    A pre-existing vault is rotated to ``.bak`` before the write.
    """
    path = vault_path(project_root)
    if not path.exists():
        raise VaultError("VAULT_SECRET_NOT_FOUND", "vault is not initialized")
    raw = _unseal(_secure_read(path), _load_key(), project_root.name)
    entries = raw.get("entries", {})
    legacy = sum(
        1
        for entry in entries.values()
        if isinstance(entry, dict) and ("kind" not in entry or "fields" not in entry)
    )
    index_schema = 0
    try:
        index_schema = int(read_index(project_root).get("schema_version") or 0)
    except VaultError:
        index_schema = 0
    if not legacy and index_schema >= 2:
        return {"migrated": 0, "entries": len(entries), "index_schema": index_schema}
    data = load_vault(project_root)
    save_vault(project_root, data)
    backup = vault_path(project_root).with_name(vault_path(project_root).name + ".bak")
    return {
        "migrated": legacy,
        "entries": len(data.get("entries", {})),
        "index_schema": 2,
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
    if attrs.get("project") and attrs["project"] != project_root.name:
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


def _rule_matches(rule: dict[str, str], actor: str, project: str) -> bool:
    if rule.get("status", "current") != "current":
        return False
    rule_agent = str(rule.get("agent", "*")).strip()
    if rule_agent not in ("*",) and rule_agent.casefold() != str(actor).strip().casefold():
        return False
    return rule.get("project", "*") in ("*", project)


def _key_matches(patterns: str, key: str) -> bool:
    return any(fnmatch.fnmatchcase(key, pattern) for pattern in _split(patterns))


def _binary_real(path: str) -> str:
    found = shutil.which(path) if not os.path.isabs(path) else path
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
        if rule.get("status", "current") != "current":
            continue
        try:
            if _binary_allowed(rule, real):
                return True
        except VaultError:
            continue
    return False


def authorize(
    project_root: Path,
    actor: str,
    key: str | None,
    action: str,
    *,
    binary: str | None = None,
) -> dict[str, str]:
    project = project_root.name
    for rule in load_policy(project_root):
        if not _rule_matches(rule, actor, project):
            continue
        if action not in _split(rule.get("allow", "")):
            continue
        if key and rule.get("keys") and not _key_matches(rule.get("keys", ""), key):
            continue
        if action == "reveal" and str(rule.get("human_only", "")).lower() not in ("true", "1", "yes"):
            continue
        if action == "exec":
            if not binary:
                raise VaultError("VAULT_POLICY_DENIED", "exec requires a binary")
            if not _binary_allowed(rule, binary):
                raise VaultError("VAULT_BINARY_DENIED", f"binary {binary!r} is not allowed by policy")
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
    """Explain the policy decision without raising or revealing values.

    Returns the matching rule on allow, or the per-rule reasons on deny. Names,
    key patterns and binary paths are policy metadata, not credential values.
    """
    project = project_root.name
    reasons: list[dict[str, str]] = []
    for rule in load_policy(project_root):
        name = str(rule.get("name") or "rule")
        if rule.get("status", "current") != "current":
            reasons.append({"rule": name, "reason": "status is not current"})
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
                  kind: str = "token", fields: dict[str, Any] | None = None,
                  env_map: dict[str, str] | None = None,
                  note: str = "", tags: list[str] | None = None,
                  rotation_days: int | None = None, expires_at: str = "") -> None:
    kind = _validate_kind(kind)
    data = load_vault(project_root)
    entries = data.setdefault("entries", {})
    now = _now()
    existing = entries.get(name, {})
    if fields is None:
        if value is not None:
            if kind == "token":
                fields = {"token": value}
            else:
                raise VaultError(
                    "VAULT_FIELD_MISSING",
                    f"credential kind {kind!r} requires fields, not a single value",
                )
        elif existing.get("kind") == kind and existing.get("fields"):
            fields = dict(existing.get("fields") or {})
        else:
            fields = {}
    fields = {str(k): str(v) for k, v in fields.items()}
    spec = CREDENTIAL_KINDS[kind]
    missing = [field for field in spec["required"] if not str(fields.get(field, ""))]
    if missing:
        raise VaultError(
            "VAULT_FIELD_MISSING",
            f"credential kind {kind!r} requires non-empty fields: {missing}",
        )
    unknown = set(fields) - set(spec["required"]) - set(spec["optional"])
    if unknown:
        raise VaultError("VAULT_KIND_INVALID", f"fields not valid for {kind!r}: {sorted(unknown)}")
    entry = {
        "kind": kind,
        "fields": fields,
        "env_map": {str(k): str(v) for k, v in (env_map or _default_env_map(name, kind)).items()},
        "version": 2,
        "created": existing.get("created", now),
        "updated": now,
        "note": note or existing.get("note", ""),
        "tags": tags or existing.get("tags", []),
        "rotation_days": int(rotation_days or existing.get("rotation_days", 0) or 0),
        "expires_at": expires_at or existing.get("expires_at", ""),
        "disabled": bool(existing.get("disabled", False)),
    }
    if kind == "token":
        entry["value"] = fields.get("token", "")
    entries[name] = entry
    save_vault(project_root, data)


def set_secret(project_root: Path, name: str, value: str | None = None, *, kind: str = "token",
               fields: dict[str, Any] | None = None, env_map: dict[str, str] | None = None,
               note: str = "", tags: list[str] | None = None,
               rotation_days: int | None = None, expires_at: str = "") -> None:
    _require_tty("vault set")
    name = _validate_name(name)
    _scan_metadata(note)
    _scan_metadata(" ".join(tags or []))
    _write_secret(project_root, name, value, kind=kind, fields=fields, env_map=env_map,
                  note=note, tags=tags, rotation_days=rotation_days, expires_at=expires_at)
    _audit(project_root, "vault_write", "architect", f"name={name} kind={kind}")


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
    note: str = "",
    tags: list[str] | str | None = None,
    rotation_days: int | None = None,
    expires_at: str = "",
) -> str:
    """Human portal write: add or edit, preserving fields when blank.

    The portal is the Architect's local human surface (token + same-site), not
    an agent transport; it never returns values and audit records only the
    credential name.
    """
    name = _validate_name(name)
    if isinstance(tags, str):
        tags = [item.strip() for item in tags.split(",") if item.strip()]
    current: dict[str, Any] | None = None
    if fields is None and not value:
        data = load_vault(project_root)
        current = data.get("entries", {}).get(name)
        if not current:
            raise VaultError("VAULT_VALUE_EMPTY", "new credentials require a value or fields")
        fields = dict(current.get("fields") or {})
        if not fields and current.get("value"):
            fields = {"token": str(current.get("value"))}
        kind = kind or str(current.get("kind") or "token")
        env_map = env_map or current.get("env_map")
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
    _write_secret(
        project_root,
        name,
        value,
        kind=kind or "token",
        fields=fields,
        env_map=env_map,
        note=note,
        tags=tags,
        rotation_days=rotation,
        expires_at=expires_at,
    )
    _audit(project_root, "vault_write", "portal", f"name={name} action=set")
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


def rotate_secret(project_root: Path, name: str, value: str | None = None) -> str:
    _require_tty("vault rotate")
    name = _validate_name(name)
    data = load_vault(project_root)
    if name not in data.get("entries", {}):
        raise VaultError("VAULT_SECRET_NOT_FOUND", f"credential {name} not found")
    new_value = value if value is not None else secrets.token_hex(32)
    if not new_value:
        raise VaultError("VAULT_VALUE_EMPTY", "credential value cannot be empty")
    _write_secret(project_root, name, new_value)
    _audit(project_root, "vault_write", "architect", f"name={name} action=rotate")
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


def get_secret(project_root: Path, name: str) -> str:
    name = _validate_name(name)
    data = load_vault(project_root)
    entry = data.get("entries", {}).get(name)
    if entry is None:
        raise VaultError("VAULT_SECRET_NOT_FOUND", f"credential {name} not found")
    if entry.get("disabled"):
        raise VaultError("VAULT_KEY_DISABLED", f"credential {name} is disabled")
    if _entry_expired(entry):
        raise VaultError("VAULT_EXPIRED", f"credential {name} is expired")
    return _primary_value(name, entry)


def reveal_secret(project_root: Path, name: str) -> str:
    if not _is_tty():
        raise VaultError("VAULT_REVEAL_REQUIRES_TTY", "reveal requires a TTY")
    actor, is_human = resolve_exec_actor(project_root)
    if not is_human:
        raise VaultError("VAULT_REVEAL_DENIED", "reveal is human-only")
    authorize(project_root, actor, name, "reveal")
    return get_secret(project_root, name)


def list_metadata(project_root: Path) -> dict[str, Any]:
    return read_index(project_root)


def init_vault(project_root: Path, *, reinit_empty: bool = False) -> dict[str, Any]:
    _require_tty("vault init")
    if not (_archx(project_root) / BRAIN_CORTEX).is_file():
        raise VaultError("VAULT_PROJECT_MISMATCH", "not a governed project (missing brain.cortex)")
    ensure_master_key()
    _ensure_dir(vault_dir(project_root))
    _ensure_dir(requests_dir(project_root))
    _ensure_dir(imports_dir(project_root))
    exists = vault_path(project_root).exists()
    if exists:
        current = load_vault(project_root)
        if current.get("entries") and not reinit_empty:
            raise VaultError(
                "VAULT_ALREADY_INITIALIZED",
                "vault already has entries; use --reinit-empty explicitly to reset it",
            )
    data = _empty_vault(project_root.name)
    save_vault(project_root, data)
    if not policy_path(project_root).exists():
        _ensure_dir(policy_path(project_root).parent)
        _secure_write(policy_path(project_root), _default_policy().encode())
    if not usage_path(project_root).exists():
        _write_usage(project_root, _usage_default())
    try:
        from .integrity import record_governance_write

        record_governance_write(policy_path(project_root), force=True)
    except Exception:  # noqa: BLE001
        pass
    _audit(project_root, "vault_init", "architect", f"project={project_root.name} entries=0 v={VAULT_VERSION}")
    return {
        "project": project_root.name,
        "vault": str(vault_path(project_root)),
        "key": str(key_path()),
        "index": str(index_path(project_root)),
        "policy": str(policy_path(project_root)),
        "entries": 0,
        "version": VAULT_VERSION,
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
                  overwrite: bool = False) -> dict[str, Any]:
    _require_tty("vault import")
    if not source.is_file():
        raise VaultError("VAULT_SECRET_NOT_FOUND", f"{source} does not exist")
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
        _write_secret(project_root, name, value)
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
    value = getpass.getpass(f"Value for {data['key']}: ")
    if not value:
        raise VaultError("VAULT_VALUE_EMPTY", "credential value cannot be empty")
    _write_secret(project_root, data["key"], value)
    data["state"] = "used"
    data["fulfilled"] = _now()
    _ensure_dir(requests_dir(project_root) / USED_DIR)
    _atomic_json(_vrq_path(project_root, vrq, used=True), data)
    _vrq_path(project_root, vrq).unlink(missing_ok=True)
    _audit(project_root, "vault_grant", data.get("actor", "architect"), f"name={data['key']} vrq={vrq}")
    return {"key": data["key"], "actor": data.get("actor"), "state": "used"}


def exec_with_secrets(project_root: Path, keys: list[str], command: list[str]) -> int:
    if not keys:
        raise VaultError("VAULT_POLICY_DENIED", "exec is deny-by-default: pass --only or --keys")
    if not command:
        raise VaultError("VAULT_POLICY_DENIED", "exec requires a command")
    actor, _ = resolve_exec_actor(project_root)
    data = load_vault(project_root)
    entries = data.get("entries", {})
    selected: dict[str, str] = {}
    for name in keys:
        entry = entries.get(name)
        if entry is None:
            raise VaultError("VAULT_SECRET_NOT_FOUND", f"credential {name} not found")
        if entry.get("disabled"):
            raise VaultError("VAULT_KEY_DISABLED", f"credential {name} is disabled")
        if _entry_expired(entry):
            raise VaultError("VAULT_EXPIRED", f"credential {name} is expired")
        rule = authorize(project_root, actor, name, "exec", binary=command[0])
        _check_quota(project_root, actor, [name], rule)
        selected[name] = str(entry.get("value", ""))
    env = os.environ.copy()
    env.update(selected)
    _increment_usage(project_root, actor, list(selected))
    _audit(project_root, "vault_access", actor,
           f"keys={','.join(sorted(selected))} bin={os.path.basename(command[0])} "
           f"hash={hashlib.sha256(' '.join(command).encode()).hexdigest()[:12]}")
    return subprocess.run(command, env=env).returncode


def expand_key_selection(project_root: Path, *, only: str | None, keys: str | None) -> list[str]:
    data = load_vault(project_root)
    available = sorted(data.get("entries", {}))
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
