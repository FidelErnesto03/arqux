"""Read-only vault handlers for the portal and MCP (BLP-009)."""

from __future__ import annotations

import os
import shlex
from datetime import datetime, timezone
from pathlib import Path

from ..constants import ROLE_AUDITOR, ROLE_GOVERNOR
from ..cortex_out import CortexOUT
from ..execution import authoritative_execution_key
from ..permissions import PermissionContext
from ..state import find_project_root
from ..vault import (
    VaultError,
    execution_binding,
    explain_authorization,
    index_path,
    load_policy,
    policy_path,
    read_index,
    read_metadata_allowed,
    read_policy_document,
    usage_cortex_path,
)


def _root(path: str | None) -> Path | None:
    from ..constants import ARQUX_DIR

    root = find_project_root(start=path)
    if root is not None and root.name == ARQUX_DIR:
        return root.parent
    return root


def _metadata_allowed(root: Path, ctx: PermissionContext | None) -> bool:
    context = ctx or PermissionContext.from_env()
    role = getattr(context, "role", "")
    if role in (ROLE_GOVERNOR, ROLE_AUDITOR):
        return True
    return read_metadata_allowed(root, getattr(context, "agent_id", "") or "")


def _counts(entries: list[dict]) -> dict[str, int]:
    today = datetime.now(timezone.utc).date().isoformat()
    expiring = 0
    rotation_due = 0
    for row in entries:
        expires = str(row.get("expires_at") or "")
        if expires and expires <= today:
            expiring += 1
        if row.get("rotation_due"):
            rotation_due += 1
    return {
        "total": len(entries),
        "disabled": sum(1 for row in entries if row.get("disabled")),
        "expiring": expiring,
        "rotation_due": rotation_due,
    }


def secret_list(
    path: str | None = None,
    limit: int | None = None,
    offset: int = 0,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return CortexOUT.error("no governed project found", code="VAULT_PROJECT_MISMATCH")
    if not _metadata_allowed(root, ctx):
        return CortexOUT.error(
            "read_metadata is required for this identity",
            code="VAULT_METADATA_DENIED",
        )
    try:
        index = read_index(root)
    except VaultError as exc:
        return CortexOUT.error(exc.message, code=exc.code)
    rows = list(index.get("entries", []))
    counts = _counts(rows)
    try:
        start = int(offset)
        size = int(limit) if limit is not None else None
    except (TypeError, ValueError):
        return CortexOUT.error("limit and offset must be integers", code="INVALID_ARGS")
    if start < 0 or (size is not None and size < 1):
        return CortexOUT.error("limit must be >= 1 and offset must be >= 0", code="INVALID_ARGS")
    total = len(rows)
    page = rows[start:] if size is None else rows[start:start + size]
    next_offset = start + size if size is not None and start + size < total else None
    for row in page:
        row["actions"] = ["request", "reveal_cli"]
    return CortexOUT.work(
        f"secret.list ok entries={len(page)}",
        schema_version=2,
        compatible_schema_versions=[1, 2],
        project=root.name,
        total=total,
        returned=len(page),
        offset=start,
        next_offset=next_offset,
        counts=counts,
        entries=page,
        warnings=[],
    )


def secret_verify(
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    root = _root(path)
    if root is None:
        return CortexOUT.error("no governed project found", code="VAULT_PROJECT_MISMATCH")
    if not _metadata_allowed(root, ctx):
        return CortexOUT.error(
            "read_metadata is required for this identity",
            code="VAULT_METADATA_DENIED",
        )
    try:
        index = read_index(root)
    except VaultError as exc:
        return CortexOUT.error(exc.message, code=exc.code)
    warnings: list[str] = []
    policy_present = policy_path(root).exists()
    try:
        load_policy(root)
    except VaultError as exc:
        warnings.append(f"policy: {exc.code}")
    if not usage_cortex_path(root).exists():
        warnings.append("usage integrity file missing")
    integrity = "unknown"
    try:
        from ..integrity import check_integrity

        check = check_integrity(root)
        changed = check.get("changed", [])
        missing = check.get("missing", [])
        integrity = "in_sync" if not changed and not missing else "drift"
    except Exception:  # noqa: BLE001
        integrity = "unavailable"
    return CortexOUT.work(
        "secret.verify ok",
        schema_version=1,
        ok=True,
        source="index",
        crypto_verified=False,
        requires_cli=True,
        project=root.name,
        entries=len(index.get("entries", [])),
        malformed=[],
        policy_present=policy_present,
        integrity=integrity,
        warnings=warnings,
        index=str(index_path(root)),
    )


def exec_env(
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Return the execution binding the agent's shell needs for `vault exec`.

    This is a read-only bridge, not an executor: it returns the agent id and
    the execution key already bound by the transport, never a credential value
    and never a command result. The shell can then set:

        ARQUX_AGENT_ID=... ARQUX_EXECUTION_KEY=... arqux vault exec ...

    The context must already exist and must match the authenticated agent and
    project; a mismatch fails closed.
    """
    root = _root(path)
    if root is None:
        return CortexOUT.error("no governed project found", code="VAULT_PROJECT_MISMATCH")
    context = ctx or PermissionContext.from_env()
    agent = str(getattr(context, "agent_id", "") or "").strip()
    execution = str(
        getattr(context, "execution_key", None) or authoritative_execution_key() or ""
    ).strip()
    if not agent or not execution:
        return CortexOUT.error(
            "an authenticated agent and execution binding are required",
            code="VAULT_IDENTITY_REQUIRED",
        )
    try:
        attrs = execution_binding(root, execution)
    except VaultError as exc:
        return CortexOUT.error(exc.message, code=exc.code)
    if attrs is None:
        return CortexOUT.error(
            "execution context not found for this project",
            code="VAULT_CONTEXT_MISSING",
        )
    if str(attrs.get("agent", "")).casefold() != agent.casefold():
        return CortexOUT.error(
            "agent does not match the execution context",
            code="VAULT_IDENTITY_MISMATCH",
        )
    if attrs.get("project") != root.name:
        return CortexOUT.error(
            "execution context belongs to another project",
            code="VAULT_IDENTITY_MISMATCH",
        )
    if os.name == "nt":
        # PowerShell syntax (cmd.exe callers must adapt the snippet).
        def _ps_quote(value: str) -> str:
            return "'" + value.replace("'", "''") + "'"

        shell = (
            f"$env:ARQUX_AGENT_ID={_ps_quote(agent)}; "
            f"$env:ARQUX_EXECUTION_KEY={_ps_quote(execution)}"
        )
    else:
        shell = (
            f"export ARQUX_AGENT_ID={shlex.quote(agent)} "
            f"ARQUX_EXECUTION_KEY={shlex.quote(execution)}"
        )
    return CortexOUT.work(
        "vault.exec_env ok",
        schema_version=1,
        agent=agent,
        project=root.name,
        scope=attrs.get("scope"),
        session=attrs.get("ses"),
        execution=execution,
        shell=shell,
        warning="The shell binding only proves this execution; the vault policy still decides keys and binaries.",
    )


def secret_policy(
    path: str | None = None,
    agent: str | None = None,
    action: str = "exec",
    key: str | None = None,
    binary: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Read the active policy and explain one decision without values."""
    root = _root(path)
    if root is None:
        return CortexOUT.error("no governed project found", code="VAULT_PROJECT_MISMATCH")
    if not _metadata_allowed(root, ctx):
        return CortexOUT.error(
            "read_metadata is required for this identity",
            code="VAULT_METADATA_DENIED",
        )
    context = ctx or PermissionContext.from_env()
    actor = str(agent or getattr(context, "agent_id", "") or "").strip()
    try:
        rules = load_policy(root)
        decision = explain_authorization(root, actor, key, action, binary=binary)
    except VaultError as exc:
        return CortexOUT.error(exc.message, code=exc.code)
    return CortexOUT.work(
        "secret.policy ok",
        schema_version=1,
        project=root.name,
        actor=actor,
        action=action,
        key=key,
        binary=binary,
        policy_present=policy_path(root).exists(),
        rules=rules,
        decision=decision.get("decision"),
        matching_rule=decision.get("rule"),
        reasons=decision.get("reasons", []),
    )


def secret_policy_get(
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Read the vault policy as structured metadata plus its revision."""
    root = _root(path)
    if root is None:
        return CortexOUT.error("no governed project found", code="VAULT_PROJECT_MISMATCH")
    if not _metadata_allowed(root, ctx):
        return CortexOUT.error(
            "read_metadata is required for this identity",
            code="VAULT_METADATA_DENIED",
        )
    try:
        document = read_policy_document(root)
    except VaultError as exc:
        return CortexOUT.error(exc.message, code=exc.code)
    return CortexOUT.work(
        "secret.policy.get ok",
        schema_version=1,
        project=root.name,
        source="vault-policy.cortex",
        **document,
    )


def secret_policy_list(
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """List the active policy rules (metadata only, no values)."""
    root = _root(path)
    if root is None:
        return CortexOUT.error("no governed project found", code="VAULT_PROJECT_MISMATCH")
    if not _metadata_allowed(root, ctx):
        return CortexOUT.error(
            "read_metadata is required for this identity",
            code="VAULT_METADATA_DENIED",
        )
    try:
        document = read_policy_document(root)
    except VaultError as exc:
        return CortexOUT.error(exc.message, code=exc.code)
    rules = document.get("rules", [])
    return CortexOUT.work(
        f"secret.policy.list ok rules={len(rules)}",
        schema_version=1,
        project=root.name,
        source="vault-policy.cortex",
        revision=document.get("revision"),
        present=document.get("present"),
        rules=rules,
        count=len(rules),
    )


handler_schemas = [
    {
        "name": "secret.list",
        "fn": secret_list,
        "description": (
            "List project credential metadata from the plaintext index: names, timestamps, "
            "tags, expiry/disabled state and counts. Never returns values or value hashes and "
            "never loads the master key. Read-only portal surface."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root. Defaults to cwd."},
                "limit": {"type": "integer", "description": "Max entries per page."},
                "offset": {"type": "integer", "default": 0, "description": "Entries to skip."},
            },
        },
    },
    {
        "name": "secret.verify",
        "fn": secret_verify,
        "description": (
            "Verify the project vault from the plaintext index: policy presence, usage "
            "integrity and index readability. Never decrypts or returns values; deep "
            "cryptographic verification runs in the CLI. Read-only portal surface."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root. Defaults to cwd."},
            },
        },
    },
    {
        "name": "secret.exec_env",
        "fn": exec_env,
        "description": (
            "Return the authenticated agent/execution binding for the agent's shell, so a "
            "terminal can run `arqux vault exec` without self-declaring identity. Never "
            "returns credential values or executes a command; policy still gates the exec."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root. Defaults to cwd."},
            },
        },
    },
    {
        "name": "secret.policy",
        "fn": secret_policy,
        "description": (
            "Read active vault policy rules and explain one agent/key/action/binary decision. "
            "Returns policy metadata and denial reasons, never credential values. Read-only."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root. Defaults to cwd."},
                "agent": {"type": "string", "description": "Actor to evaluate; defaults to ctx."},
                "action": {"type": "string", "default": "exec", "description": "exec, request or reveal."},
                "key": {"type": "string", "description": "Credential name to evaluate."},
                "binary": {"type": "string", "description": "Binary for an exec decision."},
            },
        },
    },
    {
        "name": "secret.policy.get",
        "fn": secret_policy_get,
        "description": (
            "Read vault-policy.cortex as structured rules plus revision and presence. "
            "Read-only, metadata only, never credential values."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root. Defaults to cwd."},
            },
        },
    },
    {
        "name": "secret.policy.list",
        "fn": secret_policy_list,
        "description": (
            "List active vault policy rules with count and revision. "
            "Read-only, metadata only, never credential values."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root. Defaults to cwd."},
            },
        },
    },
]
