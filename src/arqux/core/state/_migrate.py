"""Migration utility for BLP-042 — migrate .cortex files to clean CORTEX format.

BLP-005: Replaced CODEC-CORTEX writer with ArqUX's own
write_cortex_from_json + atomic_write_text.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ...cortex.atomic import atomic_write_text

# BLP-005: ArqUX's own writer and atomic writer.
from ...cortex.writer import write_cortex_from_json
from ...newlines import write_text_lf

# BLP-fix (T-005/G-9): _cc_* are defined in core.state.__init__
# (as None when CODEC-CORTEX is absent), so a top-level 'from . import'
# is safe and no longer circular.
from . import _cc_parser, _cc_validator
from ._crud import requires_capability, requires_codec_cortex

#: Canonical section titles (GRADIENT-12). A file carrying one of these
#: headers is already migrated — the legacy rebuild below preserves only the
#: old ``$1..$7`` model and would destroy dialect entries.
_CANON_TITLES = (
    "AXIOMS", "KNOWLEDGE", "RISKS", "FOCUS", "OBJECTIVES",
    "ACTIVE_CONTEXT", "LESSONS", "LOOPS", "SESSIONS", "REGISTRY", "EVENTS",
)

#: Blocking diagnostics that justify a migration (legacy completeness rules).
_BLOCKING_PREFIXES = ("E032", "E034", "E008")

#: Structural diagnostics that make a migrated file unparseable — these
#: force a rollback because they are never acceptable.
_STRUCTURAL_PREFIXES = ("E001", "E002", "E015")

#: Glossary comments (identity-level sigils) emitted into the new ``$0``.
_GLOSSARY_COMMENTS = (
    "# -- $0: ARQUX GOVERNANCE GLOSSARY --",
    "# Sigil | Name | Type | Risk | Cognitive Layer | Description",
    "# ARQX  | artifact  | attrs  | B | Semantic   | ArqUX artifact metadata",
    "# IDN   | identity   | attrs  | B | Semantic   | Agent identity descriptor",
    "# FCS   | focus      | attrs  | H | Working    | Default attention anchor",
    "# OBJ   | objective  | attrs  | H | Working    | Standing objectives",
    "# AXM   | axiom      | cuerpo | H | Prefrontal | Non-negotiable principles",
    "# LIM   | limit      | attrs  | M | Prefrontal | Hard limits and boundaries",
    "# LNG   | lesson     | attrs  | M | Episodic   | Behavioral lessons",
    "# DESC  | description | cuerpo | B | Semantic   | Agent description and style",
    "#",
    "# Types:",
    "# attrs = canonical type",
    "# cuerpo = canonical type",
)


def _needs_migration(text: str, path: Path) -> bool:
    """Whether *text* still carries blocking (pre-migration) diagnostics."""
    # GRADIENT-12 idempotence: a file already carrying canonical section
    # titles IS migrated.
    if re.search(
        r"^\$\d+\s*:\s*(?:" + "|".join(_CANON_TITLES) + r")\b",
        text,
        re.M,
    ):
        return False

    try:
        doc = _cc_parser.parse_cortex(text, path=str(path))
        diags = _cc_validator.validate(doc)
        blocking = [
            d for d in diags
            if d.get("severity") == "error"
            and d.get("code", "").startswith(_BLOCKING_PREFIXES)
        ]
        if not blocking:
            return False  # no blocking errors — skip
    except Exception:
        # Unparseable file — needs migration regardless.
        pass
    return True


def _parse_migration_source(backup: Path) -> Any | None:
    """Parse the backed-up source; ``None`` when it cannot be parsed."""
    try:
        return _cc_parser.parse_cortex(
            backup.read_text(encoding="utf-8"), path=str(backup)
        )
    except Exception:
        return None


def _arqx_metadata(old_doc: Any | None, stem: str) -> dict[str, Any]:
    """Build the ``ARQX:artifact`` payload from the source, with defaults."""
    level_default = 0
    name_default = stem
    usage_default = "config"
    kind_default = "native"

    level = level_default
    name = name_default
    usage = usage_default
    kind = kind_default
    agent_val: str | None = None

    try:
        if old_doc:
            for sec in old_doc.sections:
                for entry in sec.entries:
                    if entry.sigil == "ARQX" and entry.name == "artifact":
                        if isinstance(entry.value, dict):
                            level = entry.value.get("level", level_default)
                            name = entry.value.get("name", name_default)
                            usage = entry.value.get("usage", usage_default)
                            kind = entry.value.get("kind", kind_default)
                            agent_val = entry.value.get("agent")
                        break
    except Exception:
        pass

    meta_value: dict[str, Any] = {
        "level": level, "name": name, "usage": usage, "kind": kind,
    }
    if agent_val:
        meta_value["agent"] = agent_val
    return meta_value


def _entry_to_model(entry: Any) -> dict[str, Any]:
    """Map a parsed entry to the writer's dict model (attrs or cuerpo body)."""
    if isinstance(entry.value, dict):
        return {"sigil": entry.sigil, "name": entry.name, "attrs": entry.value}
    if isinstance(entry.value, str) and entry.value:
        return {"sigil": entry.sigil, "name": entry.name, "body": entry.value}
    # Empty value — attrs with empty dict
    return {"sigil": entry.sigil, "name": entry.name, "attrs": {}}


def _build_metadata_entries(
    old_doc: Any | None, meta_value: dict[str, Any]
) -> list[dict[str, Any]]:
    """Preserve every ``$19`` entry, ensuring ``ARQX:artifact`` exists.

    OBS-002 fix: Preserve ALL entries from the original $19 section, not
    just ARQX:artifact. We copy every entry from the old $19, then ensure
    ARQX:artifact exists (add if missing).
    """
    preserved: list[dict[str, Any]] = []
    arqx_artifact_found = False
    if old_doc:
        for sec in old_doc.sections:
            if sec.id != "$19":
                continue
            for entry in sec.entries:
                if entry.sigil == "ARQX" and entry.name == "artifact":
                    arqx_artifact_found = True
                    # Use the completed meta_value (with defaults filled in).
                    preserved.append({
                        "sigil": "ARQX",
                        "name": "artifact",
                        "attrs": meta_value,
                    })
                else:
                    preserved.append(_entry_to_model(entry))
            break  # only one $19 section

    if not arqx_artifact_found:
        preserved.insert(0, {
            "sigil": "ARQX",
            "name": "artifact",
            "attrs": meta_value,
        })
    return preserved


def _copy_sections(old_doc: Any | None) -> list[dict[str, Any]]:
    """Copy sections ``$1``..``$7`` (and any others) from the source.

    ``$0`` and ``$19`` are skipped — they were rebuilt by the caller.
    """
    sections: list[dict[str, Any]] = []
    if not old_doc:
        return sections
    for sec in old_doc.sections:
        if sec.id in ("$0", "$19"):
            continue  # skip — we rebuilt these
        sections.append({
            "id": sec.id,
            "title": sec.title,
            "comments": list(getattr(sec, "comments", []) or []),
            "entries": [_entry_to_model(entry) for entry in sec.entries],
        })
    return sections


def _build_migration_document(
    old_doc: Any | None, meta_value: dict[str, Any]
) -> dict[str, Any]:
    """Assemble the clean dict model: rebuilt ``$19`` plus copied sections."""
    return {
        "glossary": {
            "header": "$0",
            "comments": list(_GLOSSARY_COMMENTS),
        },
        "sections": [
            {
                "id": "$19",
                "title": "ARQUX METADATA",
                "comments": [],
                "entries": _build_metadata_entries(old_doc, meta_value),
            },
            *_copy_sections(old_doc),
        ],
    }


def _revert_from_backup(path: Path, backup: Path) -> None:
    """Restore *path* from *backup* and drop the backup file."""
    if backup.exists():
        write_text_lf(path, backup.read_text(encoding="utf-8"))
        backup.unlink()


def _verify_migration(path: Path, backup: Path) -> None:
    """Re-parse the migrated file, reverting on an unusable result.

    Entries with historical incompleteness (E032/E034/E008) are acceptable
    during migration — the handler fix prevents new ones. Revert only on
    structural errors that make the file unparseable.
    """
    try:
        final_text = path.read_text(encoding="utf-8")
        final_doc = _cc_parser.parse_cortex(final_text, path=str(path))
        final_diags = _cc_validator.validate(final_doc)
        final_errors = [
            d for d in final_diags
            if d.get("severity") == "error"
            and d.get("code", "").startswith(_BLOCKING_PREFIXES)
        ]
        if final_errors:
            structural = [
                d for d in final_diags
                if d.get("severity") == "error"
                and d.get("code", "").startswith(_STRUCTURAL_PREFIXES)
            ]
            if structural:
                _revert_from_backup(path, backup)
                raise RuntimeError(
                    f"migrate_cortex_file produced {len(structural)} structural errors — reverted"
                )
    except RuntimeError:
        raise
    except Exception as exc:
        _revert_from_backup(path, backup)
        raise RuntimeError(f"migrate_cortex_file verify failed: {exc} — reverted") from exc


def migrate_cortex_file(path: Path, *, dry_run: bool = False) -> bool:
    """Migrate a .cortex file to clean CORTEX format.

    Protocol (BLP-042):
      1. BACKUP   -> mv archivo.cortex -> archivo.cortex.bck
      2. LECTURA  -> extraer datos del .bck
      3. REESCRITURA -> escribir archivo.cortex NUEVO usando
         write_cortex_from_json() con entries completos
         (LNG con prevention, todos con name)

    BLP-005: Uses ArqUX's own reader/writer instead of CODEC-CORTEX
    AST builder + writer.

    Returns True if migration was performed, False if not needed.
    """
    if not path.exists():
        return False
    if path.suffix == ".bck":
        return False

    requires_codec_cortex()
    requires_capability("validate")

    # 1. Check if migration is needed (has blocking errors).
    text = path.read_text(encoding="utf-8")
    if not _needs_migration(text, path):
        return False

    # 2. Dry-run check — BEFORE any filesystem modification (OBS-001 fix).
    #     In dry-run mode we must NOT rename/move the original file.
    if dry_run:
        return True  # would migrate

    # 3. Backup.
    backup = path.with_suffix(".cortex.bck")
    if not backup.exists():
        path.rename(backup)

    # 4. Read data from backup, build clean document.
    old_doc = _parse_migration_source(backup)
    meta_value = _arqx_metadata(old_doc, path.stem)
    new_doc = _build_migration_document(old_doc, meta_value)

    # 5. Write clean file via ArqUX writer + atomic write.
    cortex_text = write_cortex_from_json(new_doc, strict=True)
    atomic_write_text(cortex_text, str(path))

    # 6. Verify.
    _verify_migration(path, backup)

    return True
