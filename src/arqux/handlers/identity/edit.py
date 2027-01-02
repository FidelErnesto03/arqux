"""identity.edit — governed read/create/edit for identity contracts (BLP-015).

Mirrors the ergonomics of ``skill.edit`` while enforcing IDENTITY-CORTEX 1.0:
- reads an identity by agent_id;
- creates from ``src/arqux/templates/identity.cortex``;
- edits metadata sections (``$1``/``$2``) and the personalizable PRF section
  (``$7``) on an existing identity;
- archives (never hard-deletes) non-default workspace/project identities;
- rejects AXM/LIM/KNW core changes (use identity.elevate with approval);
- rejects identities with ``edit:false`` (e.g. Heimdall);
- validates the candidate with CODEC-CORTEX before persisting;
- writes atomically with backup and records governance integrity.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ... import config as runtime_config
from ... import template_store
from ...constants import ROLE_GOVERNOR
from ...cortex.atomic import atomic_write_text
from ...cortex.codec_compat import verify_text
from ...cortex_out import CortexOUT
from ...permissions import PermissionContext
from ...state import find_project_root, find_workspace_root
from .get import DEFAULT_AGENT, get_handler

EXPECTED_SECTIONS = [
    ("1", "IDENTITY"),
    ("2", "PURPOSE"),
    ("3", "AXIOMS"),
    ("4", "LIMITS"),
    ("5", "CAPABILITIES"),
    ("6", "LEARNING"),
    ("7", "PERSONALIZATION"),
    ("8", "VALIDATION"),
]
ALLOWED_MUTABLE_SECTIONS = {"1", "2", "5", "7"}
ENTRY_EDITABLE_SIGILS = {"IDN", "DESC", "KNW", "PRF"}
PRF_ENUMS = {
    "language": {"es", "en"},
    "verbosity": {"brief", "normal", "detailed"},
    "autonomy": {"standby", "governed", "delegated"},
    "output_profile": {"OUT-MIN", "OUT-WORK", "OUT-AUDIT", "OUT-FULL", "OUT-ERROR"},
}


def _sections(text: str) -> dict[str, str]:
    matches = [
        m for m in re.finditer(r"^\$(\d+)\s*:\s*(.*)$", text, re.M)
        if m.group(1) != "0"
    ]
    out: dict[str, str] = {}
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        out[m.group(1)] = text[m.end() : end].strip("\n")
    return out


def _section_headers(text: str) -> list[tuple[str, str]]:
    return [
        (m.group(1), m.group(2).strip())
        for m in re.finditer(r"^\$(\d+)\s*:\s*(.*)$", text, re.M)
        if m.group(1) != "0"
    ]


def _strip_header(text: str) -> str:
    return re.sub(r"\A# \$INTEGRITY:[^\n]*\n?", "", text)


def _validate_identity(text: str, path: str | Path | None = None) -> list[str]:
    errors: list[str] = []
    text = _strip_header(text)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines or lines[0] != "$0":
        errors.append("$0 must be the first line")
    elif len(lines) < 2 or not lines[1].startswith("$0:format{"):
        errors.append("$0:format must follow $0")
    if _section_headers(text) != EXPECTED_SECTIONS:
        errors.append("sections must be exactly $1..$8 with canonical titles")
    secs = _sections(text)
    for sid in ("1", "2", "3", "4", "5", "6", "7", "8"):
        if not secs.get(sid, "").strip() or not re.search(
            r"^[A-Z][A-Z0-9_]*:[A-Za-z0-9_.-]+\{", secs.get(sid, ""), re.M
        ):
            errors.append(f"section ${sid} has no real entry")
    if not re.search(r"ARQX:artifact\{[^}]*\blevel:\s*1\b", text):
        errors.append("ARQX artifact level 1 missing")
    # BLP-010: role baseline contracts declare usage:"profile" — same
    # IDENTITY-CORTEX structure, different artifact kind (agent vs role).
    if not re.search(r'usage:\s*"(identity|profile)"', text):
        errors.append("ARQX usage identity/profile missing")
    idn = re.search(r"IDN:[A-Za-z0-9_.-]+\{([^}]*)\}", secs.get("1", ""))
    if not idn or not re.search(r'\bgroup:\s*"', idn.group(1)):
        errors.append("IDN group missing")
    if "SKL:learning_policy{" not in secs.get("6", ""):
        errors.append("SKL:learning_policy missing")
    if "SKL:identity_validation{" not in secs.get("8", ""):
        errors.append("SKL:identity_validation missing")
    if re.search(r"\bdominio:\s*", text):
        errors.append("dominio is prohibited")
    prf = re.search(r"PRF:profile\{([^}]*)\}", secs.get("7", ""))
    if not prf:
        errors.append("PRF:profile missing")
    else:
        attrs = prf.group(1)
        for key in (
            "name", "tone", "language", "verbosity", "autonomy",
            "output_profile", "escalation", "skills", "context_budget", "status",
        ):
            if not re.search(rf"\b{key}:\s*", attrs):
                errors.append(f"PRF.{key} missing")
        for key, allowed in PRF_ENUMS.items():
            m = re.search(rf'\b{key}:\s*"([^"]+)"', attrs)
            if not m or m.group(1) not in allowed:
                errors.append(f"PRF.{key} invalid")
    max_bytes = runtime_config.get("identity.max_bytes", path=path)
    max_lines = runtime_config.get("identity.max_lines", path=path)
    if len(text.encode("utf-8")) > max_bytes or len(text.splitlines()) > max_lines:
        errors.append(f"identity exceeds {max_bytes} bytes / {max_lines} lines")
    if not verify_text(text).get("valid"):
        errors.append("CODEC-CORTEX validation failed")
    return errors


def _is_read_only(text: str) -> bool:
    body = text.split("$1:", 1)[1] if "$1:" in text else text
    m = re.search(r"IDN:[A-Za-z0-9_.-]+\{([^}]*)\}", body)
    return bool(m and re.search(r"\bedit:\s*false\b", m.group(1)))


def _governor_seal_override(ctx: PermissionContext | None) -> bool:
    """BLP-010: GOVERNOR may edit a sealed (``edit:false``) identity.

    The seal keeps vetting executor/auditor roles; only the governor role —
    already scoped by the permissions layer and recorded in the PULSE
    evidence of the write — may override it. This is the sanctioned path
    for updating sealed contracts (e.g. heimdall's canon strengthening).
    """
    return bool(ctx is not None and getattr(ctx, "role", None) == ROLE_GOVERNOR)


def _apply_metadata(text: str, metadata: dict[str, Any]) -> str:
    """Update allowed IDN metadata fields (name, role, group, purpose)."""
    allowed = ("name", "role", "group", "purpose")
    vals = {
        k: str(metadata.get(k)).strip()
        for k in allowed
        if metadata.get(k) is not None and str(metadata.get(k)).strip()
    }
    if not vals:
        return text
    split = text.find("$1:")
    head, body = (text[:split], text[split:]) if split != -1 else ("", text)
    m = re.search(r"^(IDN:[A-Za-z0-9_.-]+\{)([^}]*)\}(\s*)$", body, re.M)
    if not m:
        return text
    attrs = m.group(2)
    for key, value in vals.items():
        q = '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
        if re.search(rf"\b{key}:\s*", attrs):
            attrs = re.sub(
                rf"\b{key}:\s*(?:\"(?:[^\"\\]|\\.)*\"|'[^']*'|[^,}}\s]+)",
                f"{key}:{q}", attrs, count=1,
            )
        else:
            attrs = (attrs.rstrip() + f", {key}:{q}") if attrs.strip() else f"{key}:{q}"
    return head + body[: m.start()] + m.group(1) + attrs + "}" + m.group(3) + body[m.end():]


def _archive_identity(agent_id: str, path: Path, content: str, base: Path, ctx: PermissionContext | None) -> dict[str, Any]:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    archive_dir = base / "archive" / f"identities-{stamp}"
    archive_dir.mkdir(parents=True, exist_ok=True)
    dest = archive_dir / f"{agent_id}.cortex"
    n = 1
    while dest.exists():
        dest = archive_dir / f"{agent_id}.{n}.cortex"
        n += 1
    atomic_write_text(content, str(dest))
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    meta = {
        "agent_id": agent_id,
        "archived_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "archived_by": (ctx.agent_id if ctx else "alfred"),
        "original_path": str(path),
        "archive_path": str(dest),
        "sha256": digest,
    }
    dest.with_suffix(".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    path.unlink()
    event_id = None
    try:
        from ...pulse import record_pulse
        root = find_project_root(start=base) or find_project_root(start=path)
        if root is not None:
            event_id = record_pulse(
                root,
                task_id="BLP-015",
                kind="identity_archive",
                agent=(ctx.agent_id if ctx else "alfred"),
                payload=f"identity.archive agent={agent_id} archive={dest}",
            )
    except Exception:  # noqa: BLE001
        event_id = None
    return {"archive_path": str(dest), "sha256": digest, "event_id": event_id}


def _replace_section(text: str, section: str, new_body: str) -> str | None:
    sid = section.lstrip("$")
    matches = [
        m for m in re.finditer(r"^\$(\d+)\s*:\s*(.*)$", text, re.M)
        if m.group(1) == sid
    ]
    if not matches:
        return None
    m = matches[0]
    nxt = re.search(r"^\$(\d+)\s*:\s*(.*)$", text[m.end():], re.M)
    end = m.end() + nxt.start() if nxt else len(text)
    header = m.group(0)
    replacement = header + "\n\n" + new_body.strip() + "\n\n"
    return text[:m.start()] + replacement + text[end:]


def _template_text(agent_id: str, *, root: str | Path | None = None) -> str:
    resolved = template_store.resolve("identity", root=root)
    text = resolved.content
    token = re.sub(r"[^a-z0-9_-]", "-", agent_id.casefold())
    return (
        text.replace("agent-template", token)
        .replace("agent_template", token.replace("-", "_"))
        .replace("Agent Template", agent_id)
    )


def edit_identity(
    agent_id: str | None = None,
    content: str | None = None,
    section: str | None = None,
    path: str | None = None,
    create: bool = False,
    metadata: dict[str, Any] | None = None,
    entry: dict[str, Any] | None = None,
    archive: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Read, create, edit or archive an identity contract through governed validation."""
    if agent_id is None or not agent_id:
        agent_id = DEFAULT_AGENT
    agent_id = agent_id.casefold().strip()
    start = Path(path or os.getcwd()).resolve()

    existing = get_handler(agent_id, path=path, ctx=ctx)
    existing_fields = getattr(existing, "fields", {}) or {}
    existing_path: Path | None = (
        Path(existing_fields["path"])
        if existing_fields.get("path") and existing_fields.get("content") is not None
        else None
    )
    existing_content: str | None = existing_fields.get("content")

    if archive:
        if existing_path is None:
            return CortexOUT.error(
                f"identity not found for agent_id={agent_id!r}", code="NOT_FOUND"
            )
        current = existing_content or existing_path.read_text(encoding="utf-8")
        if existing_fields.get("source") == "package":
            return CortexOUT.error(
                "native packaged identity is protected; archive only workspace/project identities",
                code="IDENTITY_PROTECTED",
            )
        if _is_read_only(current) and not _governor_seal_override(ctx):
            return CortexOUT.error(
                f"identity {agent_id!r} is read-only (edit:false)", code="IDENTITY_READ_ONLY"
            )
        idn = re.search(r"IDN:[A-Za-z0-9_.-]+\{([^}]*)\}", _sections(current).get("1", ""))
        if idn and re.search(r'\bdefault_agent:\s*"true"', idn.group(1)):
            return CortexOUT.error(
                "default identity cannot be archived", code="IDENTITY_PROTECTED"
            )
        base = find_workspace_root(start=start) or find_project_root(start=start)
        if base is None:
            return CortexOUT.error("no .arqux root found for archive", code="NOT_FOUND")
        archived = _archive_identity(agent_id, existing_path, current, base, ctx)
        fields = {
            "agent_id": agent_id,
            "status": "archived",
            "path": archived["archive_path"],
            "archive_path": archived["archive_path"],
            "sha256": archived["sha256"],
        }
        if archived.get("event_id"):
            fields["event_id"] = archived["event_id"]
        return CortexOUT.work(
            f"identity.edit ok agent={agent_id} status=archived archive={archived['archive_path']}",
            **fields,
        )

    meta = metadata if isinstance(metadata, dict) else None

    if existing_path is None and not create:
        return CortexOUT.error(
            f"identity not found for agent_id={agent_id!r}",
            code="NOT_FOUND",
            hint="Use create=true to create it from the identity template.",
        )

    if content is None and section is None and not create and not meta and entry is None:
        if existing_path is None:
            return CortexOUT.error("identity not found", code="NOT_FOUND")
        return CortexOUT.work(
            f"identity.edit read agent={agent_id} size={len(existing_content or '')}",
            agent_id=agent_id,
            path=str(existing_path),
            content=existing_content,
            size=len(existing_content or ""),
        )

    if create:
        if existing_path is not None:
            return CortexOUT.error(
                f"identity already exists for agent_id={agent_id!r}",
                code="ALREADY_EXISTS",
            )
        if not content:
            try:
                content = _template_text(agent_id, root=start)
            except template_store.TemplateStoreError as exc:
                return CortexOUT.error(
                    f"identity template unavailable: {exc.message}. Inspect with "
                    "template.get(kind='identity') and preview materialization "
                    "with template.refresh(dry_run=true).",
                    code=exc.code,
                    hint="template.get(kind='identity', path=<project>)",
                    next_command=f"template.get(kind='identity', path='{start}')",
                )
        workspace_arqux = find_workspace_root(start=start)
        project_arqux = find_project_root(start=start)
        base = workspace_arqux or project_arqux
        if base is None:
            return CortexOUT.error(
                "no .arqux root found for identity creation", code="NOT_FOUND"
            )
        target = base / "identities" / f"{agent_id}.cortex"
        candidate = _apply_metadata(content, meta) if meta else content
    else:
        if existing_path is None:
            return CortexOUT.error("identity not found", code="NOT_FOUND")
        target = existing_path
        current = existing_content or target.read_text(encoding="utf-8")
        if _is_read_only(current) and not _governor_seal_override(ctx):
            return CortexOUT.error(
                f"identity {agent_id!r} is read-only (edit:false)",
                code="IDENTITY_READ_ONLY",
            )
        if entry is not None and not isinstance(entry, dict):
            return CortexOUT.error("entry must be an object", code="INVALID_ARGS")
        if entry is not None and (meta or section):
            return CortexOUT.error(
                "use entry alone, not combined with metadata or section", code="INVALID_ARGS"
            )
        if entry is not None:
            sig = str(entry.get("sigil") or "").strip().upper()
            ename = str(entry.get("name") or "").strip()
            etext = str(entry.get("text") or "").strip()
            if sig not in ENTRY_EDITABLE_SIGILS:
                return CortexOUT.error(
                    f"entry {sig}:{ename} is protected; edit AXM/LIM via identity.elevate and SKL/ARQX via governed contract changes",
                    code="IDENTITY_PROTECTED",
                )
            m = re.match(r"^([A-Z][A-Z0-9_]*):([A-Za-z0-9_.-]+)\{.*\}$", etext)
            if not m or m.group(1) != sig or m.group(2) != ename or "\n" in etext:
                return CortexOUT.error(
                    "entry.text must be one CORTEX line matching sigil and name",
                    code="INVALID_ARGS",
                )
            lines = current.splitlines()
            found = False
            replaced = []
            for line in lines:
                if re.match(rf"^{sig}:{re.escape(ename)}\{{", line):
                    replaced.append(etext)
                    found = True
                else:
                    replaced.append(line)
            if not found:
                return CortexOUT.error(f"entry {sig}:{ename} not found", code="NOT_FOUND")
            candidate = "\n".join(replaced) + ("\n" if current.endswith("\n") else "")
        elif meta and section:
            return CortexOUT.error(
                "use either metadata or section, not both", code="INVALID_ARGS"
            )
        elif meta:
            candidate = _apply_metadata(current, meta)
        elif section:
            sid = section.lstrip("$")
            if sid not in ALLOWED_MUTABLE_SECTIONS:
                return CortexOUT.error(
                    f"section ${sid} is protected; only metadata/purpose/capabilities/PRF sections are editable via identity.edit",
                    code="IDENTITY_PROTECTED",
                    hint="Use identity.elevate with approval for AXM/LIM; create or archive identities for structural changes.",
                )
            updated = _replace_section(current, sid, content)
            if updated is None:
                return CortexOUT.error(
                    f"section ${sid} not found", code="NOT_FOUND"
                )
            candidate = updated
        else:
            candidate = content
        old_sections = _sections(current)
        new_sections = _sections(candidate)
        changed = {
            sid for sid in set(old_sections) | set(new_sections)
            if old_sections.get(sid) != new_sections.get(sid)
        }
        if not changed.issubset(ALLOWED_MUTABLE_SECTIONS):
            return CortexOUT.error(
                f"protected identity sections changed: {sorted(changed - ALLOWED_MUTABLE_SECTIONS)}",
                code="IDENTITY_PROTECTED",
                hint="Only IDN/DESC/KNW/PRF entries and $1/$2/$5/$7 sections are editable via identity.edit; use identity.elevate for AXM/LIM.",
            )
    if create and re.search(r"^SKL:behavior_", candidate, re.M):
        return CortexOUT.error("Create guidance separately after review",code="IDENTITY_PROTECTED")
    errors = _validate_identity(candidate, path=str(start))
    if errors:
        return CortexOUT.error(
            "identity candidate is not IDENTITY-CORTEX conformant",
            code="IDENTITY_INVALID",
            errors=errors,
        )

    target.parent.mkdir(parents=True, exist_ok=True)
    from ...cortex.atomic import AtomicWriteError
    try:
        atomic_write_text(candidate, str(target))
    except AtomicWriteError as exc:
        return CortexOUT.error(str(exc),code="IDENTITY_WRITE_FAILED")
    written = target.read_text(encoding="utf-8")
    if _strip_header(written) != _strip_header(candidate):
        return CortexOUT.error(
            "post-write verification failed; identity not persisted as expected",
            code="WRITE_VERIFY_FAILED",
        )
    event_id = None
    seal_overridden = existing_path is not None and _is_read_only(current)
    try:
        from ...pulse import record_pulse
        from ...state import find_project_root as _fpr
        root = _fpr(start=target) or _fpr(start=start)
        if root is not None:
            event_id = record_pulse(
                root,
                task_id="BLP-015",
                kind="identity_edit",
                agent=(ctx.agent_id if ctx else "alfred"),
                payload=(
                    f"identity.edit agent={agent_id} section=${section or 'full'} "
                    f"bytes={len(candidate)}"
                    + (" seal_override=governor" if seal_overridden else "")
                ),
            )
    except Exception:  # noqa: BLE001 - pulse is best-effort evidence
        event_id = None
    fields: dict[str, Any] = {
        "agent_id": agent_id,
        "path": str(target),
        "size": len(candidate),
        "status": "created" if create else ("section_written" if section else "written"),
        "backup": str(target) + ".bak",
    }
    if section:
        fields["section"] = f"${section.lstrip('$')}"
    if meta:
        fields["metadata_applied"] = True
    if event_id:
        fields["event_id"] = event_id
    return CortexOUT.work(
        f"identity.edit ok agent={agent_id} status={fields['status']} size={len(candidate)}",
        **fields,
    )
