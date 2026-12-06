"""Cortex handler package.

Split from the original monolithic ``cortex.py`` into submodules:

- ``read_write`` — read, write, verify, render handlers
- ``entries`` — entry CRUD handlers + file.validate
- ``diagram`` — diagram validation, rendering, PlantUML setup
- ``learning`` — identity.record, cortex.learn, cortex.learn.elevate

All public symbols are re-exported here for backward compatibility:
``from arqux.handlers.cortex import <name>`` still works.
"""

from __future__ import annotations

from .checkpoint import checkpoint_handler
from .diagram import (
    render_diagram_handler,
    render_validate_file_handler,
    setup_plantuml_handler,
)
from .entries import (
    entry_add_handler,
    entry_delete_handler,
    entry_get_handler,
    entry_list_handler,
    entry_move_handler,
    entry_update_handler,
    file_validate_handler,
)
from .format import format_handler
from .gc import gc_handler
from .learning import (
    learn_elevate_handler,
    learn_scan_handler,
    record_lesson_handler,
    record_lesson_handler_legacy,
)
from .migrate import migrate_handler
from .patch import patch_handler
from .read_write import (
    _next_number,
    read_handler,
    render_handler,
    verify_handler,
    write_handler,
)
from .ref import ref_handler
from .restore import restore_backup_handler

__all__ = [
    "_next_number",
    "read_handler",
    "write_handler",
    "verify_handler",
    "render_handler",
    "record_lesson_handler",
    "record_lesson_handler_legacy",
    "entry_get_handler",
    "entry_add_handler",
    "entry_update_handler",
    "entry_delete_handler",
    "entry_move_handler",
    "entry_list_handler",
    "file_validate_handler",
    "render_validate_file_handler",
    "render_diagram_handler",
    "setup_plantuml_handler",
    "learn_scan_handler",
    "learn_elevate_handler",
    "ref_handler",
    "format_handler",
    "gc_handler",
    "patch_handler",
    "migrate_handler",
    "restore_backup_handler",
    "handler_schemas",
]

handler_schemas = [
    {
        "name": "cortex.read",
        "fn": read_handler,
        "description": (
            "Read and parse a .cortex file. mode='cortex' (default) returns "
            "raw CORTEX entries as dict (canal I); mode='hcortex' renders "
            "human-readable markdown (canal E). Supports section filter and offset/limit pagination for large brains."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "REQUIRED. Path to the .cortex file to read (e.g. /ws/PROY/.arqux/brain.cortex).",
                },
                "mode": {
                    "type": "string",
                    "enum": ["cortex", "hcortex"],
                    "default": "cortex",
                    "description": "Output format: cortex (raw dict, canal I) or hcortex (markdown, canal E).",
                },
                "section": {
                    "type": "string",
                    "description": "Optional section filter (e.g. '$5' or '5').",
                },
                "limit": {
                    "type": "integer",
                    "description": "Optional max chars to return (pagination window).",
                },
                "offset": {
                    "type": "integer",
                    "description": "Char offset for pagination window (default 0).",
                },
                "profile": {
                    "type": "string",
                    "enum": ["MIN", "RECOVERY", "WORK", "FULL"],
                    "description": "HCORTEX reading profile for mode='hcortex'. WORK (default) omits every P3-P5 entry; FULL projects the complete content.",
                },
            },
            "required": ["path"],
        },
    },
    {
        "name": "cortex.ref",
        "fn": ref_handler,
        "description": (
            "Return the definition of a CORTEX sigil (name, type, risk, "
            "layer, description). Reads from local sigil cache. "
            "sections=true returns the standard brain.cortex section map "
            "(section id → title → sigils) instead."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sigil": {
                    "type": "string",
                    "description": "Sigil identifier (case-insensitive), e.g. 'WRK', 'lng'.",
                },
                "sections": {
                    "type": "boolean",
                    "default": False,
                    "description": "Return the standard brain.cortex section map ($N → title → sigils) instead of a sigil definition.",
                },
                "path": {"type": "string"},
            },
        },
    },
    {
        "name": "cortex.format",
        "fn": format_handler,
        "description": (
            "Transform content between CORTEX (machine) and HCORTEX "
            "(human-readable). target='hcortex' (default) renders sigils "
            "as readable headers; target='cortex' parses headers back."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "content": {"type": "string", "description": "Source text to transform. If omitted, reads from path."},
                "target": {
                    "type": "string",
                    "enum": ["hcortex", "cortex"],
                    "default": "hcortex",
                },
                "path": {"type": "string"},
            },
        },
    },
    {
        "name": "cortex.write",
        "fn": write_handler,
        "description": (
            "Write (atomically) a .cortex file from CORTEX source text. "
            "Output metrics: bytes_written/file_bytes = whole file size "
            "written (the mutation is the full file)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "content": {"type": "string"},
                "force": {"type": "boolean", "default": False},
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "cortex.verify",
        "fn": verify_handler,
        "description": "Verify a .cortex file's structure using CODEC-CORTEX.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "cortex.restore_backup",
        "fn": restore_backup_handler,
        "description": (
            "Restore a .cortex file from its .bak (generation=0) or "
            ".bak.1 (generation=1) backup — the ONLY sanctioned restore path "
            "(manual copy/rename is forbidden, AXM:no_direct_edit). A "
            ".bak/.bak.1 suffix in path selects the generation and overrides "
            "the parameter (conflicts are rejected). Validates and hashes the "
            "backup inside the writer lock; dry_run=True (default) previews "
            "without mutating and reports source_sha256 — pass it back as "
            "expected_sha256 to bind the apply to the reviewed bytes "
            "(PREVIEW_MISMATCH on drift). Applying requires dry_run=False and "
            "force=True; role checks run inside the handler, not only at "
            "dispatch. The pre-restore state is rotated into the backup "
            "chain only after the atomic swap succeeds — a failed restore is "
            "a no-op. Backups are a safety net for the last write, not "
            "history — for history use PULSE/timelog or arqux backup tarballs."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the .cortex file (or to its .bak/.bak.1 — the suffix then picks the generation).",
                },
                "generation": {
                    "type": "integer",
                    "enum": [0, 1],
                    "description": "0 = .bak (most recent), 1 = .bak.1. Derived from a .bak/.bak.1 path suffix when present; a conflicting explicit value is rejected.",
                },
                "dry_run": {
                    "type": "boolean",
                    "default": True,
                    "description": "Preview without mutating (default true).",
                },
                "force": {
                    "type": "boolean",
                    "default": False,
                    "description": "Required (with dry_run=False) to apply the restore.",
                },
                "expected_sha256": {
                    "type": "string",
                    "description": "Optional sha256 of the backup bytes from a prior preview — apply aborts with PREVIEW_MISMATCH if the backup changed.",
                },
            },
            "required": ["path"],
        },
    },
    {
        "name": "cortex.render",
        "fn": render_handler,
        "description": "Render a .cortex file to HCORTEX READ markdown. profile=FULL projects the complete content.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "profile": {
                    "type": "string",
                    "enum": ["MIN", "RECOVERY", "WORK", "FULL"],
                    "description": "HCORTEX reading profile. WORK (default) omits every P3-P5 entry; FULL projects the complete content.",
                },
            },
            "required": ["path"],
        },
    },
    {
        "name": "cortex.render.validate_file",
        "fn": render_validate_file_handler,
        "description": "Validate all PUML blocks in a file. Returns D1-D5 checklist.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "cortex.render.diagram",
        "fn": render_diagram_handler,
        "description": "Render a PlantUML diagram to SVG/PNG. Requires plantuml.jar.",
        "input_schema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "PUML source text (@startuml block)"},
                "format": {"type": "string", "enum": ["svg", "png"], "default": "svg"},
                "path": {"type": "string"},
            },
            "required": ["source"],
        },
    },
    {
        "name": "cortex.file.validate",
        "fn": file_validate_handler,
        "description": "Scan a .cortex file for duplicate entry names and optionally fix them.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to .cortex file or directory containing .cortex files"},
                "fix": {"type": "boolean", "default": False, "description": "If true, rename duplicates with _XXXX suffix"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "setup.plantuml",
        "fn": setup_plantuml_handler,
        "description": "Download and install plantuml.jar to ~/.arqux/bin/.",
        "input_schema": {
            "type": "object",
            "properties": {
                "force": {"type": "boolean", "default": False},
                "path": {"type": "string"},
            },
        },
    },
    {
        "name": "identity.record",
        "fn": record_lesson_handler,
        "description": "Record a behavioral lesson into the authenticated agent's identity file; explicit agent_id must match the caller (BLP-002).",
        "input_schema": {
            "type": "object",
            "properties": {
                "lesson": {"type": "string", "description": "Lesson text"},
                "kind": {"type": "string", "description": "Lesson kind: behavioral/process/format/rule/infrastructure", "default": "behavioral"},
                "cause": {"type": "string", "description": "What caused this lesson", "default": ""},
                "prevention": {"type": "string", "description": "How to prevent this lesson from recurring. Required for LNG entries."},
                "name": {"type": "string", "description": "Explicit LNG entry name. Recommended: without it the name is derived from the first word of the lesson, which collides on common articles (LNG:al, LNG:en, ...)."},
                "agent_id": {"type": "string", "description": "Agent identifier (default: current agent)"},
                "path": {"type": "string", "description": "Path to search up from for .arqux/identities/"},
            },
            "required": ["lesson"],
        },
    },
    {
        "name": "cortex.learn",
        "fn": learn_scan_handler,
        "description": "Scan a project brain through the CODEC-CORTEX Learning Engine.\n"
        "Returns scored entries and elevation candidates.",
        "input_schema": {
            "type": "object",
            "properties": {
                "scope": {"type": "string", "enum": ["project", "workspace"], "default": "project"},
                "path": {"type": "string", "description": "Path to project root. Defaults to cwd."},
                "content": {"type": "string", "description": "CORTEX content with keys scope, path (optional; overrides individual params)."},
            },
        },
    },
    {
        "name": "cortex.learn.elevate",
        "fn": learn_elevate_handler,
        "description": "Elevate a learning candidate (SES->LNG or LNG->KNW).\n"
        "Default is dry-run (shows diff without applying).\n"
        "Pass apply=true with confirm_hash from a reviewed dry-run to write the elevation to brain.cortex.",
        "input_schema": {
            "type": "object",
            "properties": {
                "candidate_id": {"type": "string", "description": "Candidate ID from cortex.learn output"},
                "apply": {"type": "boolean", "default": False, "description": "If true, apply the elevation. Default is dry-run."},
                "confirm_hash": {"type": "string", "description": "Preview hash from a reviewed dry-run. Required when apply=true."},
                "path": {"type": "string", "description": "Path to project root. Defaults to cwd."},
            },
            "required": ["candidate_id"],
        },
    },
    {
        "name": "cortex.entry.get",
        "fn": entry_get_handler,
        "description": (
            "Read entries matching a CORTEX selector from a .cortex file. "
            "format='cortex' returns raw CORTEX entries (canal I); "
            "format='hcortex' (default) returns parsed dicts (canal E)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to .cortex file"},
                "selector": {"type": "string", "description": "CORTEX selector e.g. $2/FCS:current or LNG:*"},
                "format": {
                    "type": "string",
                    "enum": ["cortex", "hcortex"],
                    "default": "hcortex",
                    "description": "Output format: cortex (raw entry strings, canal I) or hcortex (parsed dicts, canal E).",
                },
            },
            "required": ["path", "selector"],
        },
    },
    {
        "name": "cortex.entry.add",
        "fn": entry_add_handler,
        "description": (
            "Add a new entry to a .cortex file. Accepts a 'content' CORTEX "
            "entry string (BLP-005, canal I) — when provided, fields "
            "extracted from content override individual params. "
            "Output metrics: bytes_written/entry_bytes = size of the "
            "serialized entry as written on disk (writer's form, quoting "
            "included); file_bytes = whole file size after the write."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to .cortex file"},
                "section": {"type": "string", "description": "Section ID e.g. $5"},
                "sigil": {"type": "string", "description": "Sigil e.g. LNG"},
                "name": {"type": "string", "description": "Entry name"},
                "value": {"type": "string", "description": "Entry value (attrs body or plain text). Optional when content parses as CORTEX."},
                "content": {"type": "string", "description": "CORTEX entry string 'sigil:name{key:val,...}' — overrides sigil/name/value when present (canal I)."},
                "create_section": {"type": "boolean", "default": False},
                "force": {"type": "boolean", "default": False},
            },
            "required": ["path"],
        },
    },
    {
        "name": "cortex.entry.update",
        "fn": entry_update_handler,
        "description": (
            "Update an entry selected by a CORTEX selector. "
            "Output metrics: bytes_written/file_bytes = whole file size "
            "after the rewrite (unlike entry.add, where bytes_written is "
            "the serialized entry size)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to .cortex file"},
                "selector": {"type": "string", "description": "CORTEX selector e.g. $5/LNG:lesson"},
                "set_": {"type": "string", "description": "Key:value pairs to merge (attrs entries). Not JSON — raw 'key:val,key2:val2'"},
                "replace_body": {"type": "string", "description": "New body text (cuerpo/bloque entries)"},
                "append": {"type": "boolean", "default": False, "description": "Append to existing body"},
                "force": {"type": "boolean", "default": False},
            },
            "required": ["path", "selector"],
        },
    },
    {
        "name": "cortex.entry.delete",
        "fn": entry_delete_handler,
        "description": (
            "Delete an entry matching a CORTEX selector from a .cortex "
            "file. Output metrics: bytes_written/file_bytes = whole file "
            "size after the rewrite (unlike entry.add, where "
            "bytes_written is the serialized entry size)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to .cortex file"},
                "selector": {"type": "string", "description": "CORTEX selector"},
                "force": {"type": "boolean", "default": False},
            },
            "required": ["path", "selector"],
        },
    },
    {
        "name": "cortex.entry.move",
        "fn": entry_move_handler,
        "description": (
            "Move an entry between sections in a .cortex file. "
            "Output metrics: bytes_written/file_bytes = whole file size "
            "after the rewrite (unlike entry.add, where bytes_written is "
            "the serialized entry size)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to .cortex file"},
                "selector": {"type": "string", "description": "CORTEX selector"},
                "to_section": {"type": "string", "description": "Target section ID e.g. $7"},
            },
            "required": ["path", "selector", "to_section"],
        },
    },
    {
        "name": "cortex.entry.list",
        "fn": entry_list_handler,
        "description": (
            "List entries in a .cortex file, optionally filtered. "
            "Filters: section/sigil params, or a 'selector' in the "
            "cortex.entry.get vocabulary ('$N', '$N/SIGIL', "
            "'$N/SIGIL:name' or 'SIGIL[:name]'); explicit section/sigil "
            "params override the selector-derived components. "
            "format='cortex' returns raw CORTEX entries (canal I); "
            "format='hcortex' (default) returns parsed dicts (canal E); "
            "format='compact' returns one raw entry per line. "
            "Paginated: limit (default 50) + offset; fields total, "
            "returned, offset, next_offset report the pagination state."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to .cortex file"},
                "section": {"type": "string", "description": "Filter by section ID"},
                "sigil": {"type": "string", "description": "Filter by sigil"},
                "selector": {
                    "type": "string",
                    "description": (
                        "CORTEX selector filter: '$N', '$N/SIGIL', "
                        "'$N/SIGIL:name' or 'SIGIL[:name]'. Explicit "
                        "section/sigil params override selector-derived "
                        "components."
                    ),
                },
                "query": {
                    "type": "string",
                    "description": "Case-insensitive text search over name, sigil and attributes.",
                },
                "format": {
                    "type": "string",
                    "enum": ["cortex", "hcortex", "compact"],
                    "default": "hcortex",
                    "description": "Output format: cortex (raw entry strings, canal I), hcortex (parsed dicts, canal E) or compact (one raw entry per line).",
                },
                "limit": {"type": "integer", "default": 50, "description": "Max entries per page."},
                "offset": {"type": "integer", "default": 0, "description": "Entries to skip before the page."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "cortex.patch",
        "fn": patch_handler,
        "description": (
            "Patch multiple entries in a .cortex file from a CORTEX content "
            "payload (BLP-010 meta-handler). Accepts content as "
            "'$SELECTOR:{new_body}'. Supports dry_run mode."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to .cortex file."},
                "content": {"type": "string", "description": "CORTEX content with selectors and new bodies."},
                "dry_run": {"type": "boolean", "default": False},
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "cortex.migrate",
        "fn": migrate_handler,
        "description": (
            "Migrate a .cortex file by applying a named transform "
            "(reseccionar|resigilar|legacy_task|add-dialect). add-dialect "
            "repairs G010 artifacts (adds $0:format + missing sigil "
            "declarations, byte-preserving). Writes atomically. Supports "
            "dry_run mode."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "source_path": {"type": "string"},
                "target_path": {"type": "string"},
                "transform": {
                    "type": "string",
                    "enum": ["reseccionar", "resigilar", "legacy_task", "add-dialect"],
                },
                "content": {"type": "string", "description": "CORTEX content with keys source_path, target_path, transform."},
                "dry_run": {"type": "boolean", "default": False},
            },
            "required": ["source_path", "target_path", "transform"],
        },
    },
    {
        "name": "cortex.gc",
        "fn": gc_handler,
        "description": (
            "Garbage-collect or repair duplicate entries in a .cortex "
            "file. Duplicates share the same (section, sigil, name). "
            "Optional section/sigil/name filters restrict which "
            "duplicate groups are affected (all provided filters must "
            "match; unfiltered affects every duplicate group). "
            "keep='first' (default) conserves the first first_kept "
            "occurrences in file order; keep='last' conserves the last "
            "ones (metrics: retains the most recent values). "
            "mode='dedupe' (default) removes extra occurrences; "
            "mode='rename' preserves every occurrence and renames extras "
            "to the next sequential numeric id in the (section, sigil) "
            "namespace — global max numeric suffix + 1, incremented per "
            "rename (e.g. E_0157 extras -> E_0343, E_0344...); names "
            "without a numeric suffix get _001, _002... appended. "
            "Embedded event/id attrs are updated consistently (storage "
            "uses E_0157, API/event attr uses E-0157). "
            "dry_run=True (default) previews removals and the new names "
            "that would be assigned without mutating; force=True "
            "applies the mutation in a single atomic rewrite. "
            "Output metrics: bytes_written/file_bytes = whole file size "
            "after the rewrite (unlike entry.add, where bytes_written is "
            "the serialized entry size)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to .cortex file."},
                "dry_run": {"type": "boolean", "default": True, "description": "Preview affected occurrences without mutating."},
                "force": {"type": "boolean", "default": False, "description": "Required to perform the mutation."},
                "first_kept": {"type": "integer", "default": 1, "description": "Number of occurrences to keep per duplicate group."},
                "section": {"type": "string", "description": "Only affect duplicate groups in this section (e.g. '$6'; '6' also accepted)."},
                "sigil": {"type": "string", "description": "Only affect duplicate groups with this sigil (e.g. 'AUD')."},
                "name": {"type": "string", "description": "Only affect duplicate groups with this entry name (e.g. 'E_0157')."},
                "keep": {"type": "string", "enum": ["first", "last"], "default": "first", "description": "Which occurrences keep the original name: first or last in file order."},
                "mode": {"type": "string", "enum": ["dedupe", "rename", "purge_dialect"], "default": "dedupe", "description": "dedupe removes extra occurrences; rename preserves all and assigns unique sequential names; purge_dialect removes rc.1 artifacts injected into $0 (BUG-1 residual: $0:format line + generated sigil-schema declarations unreachable via entry CRUD)."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "cortex.checkpoint",
        "fn": checkpoint_handler,
        "description": (
            "Persist the agent's working state (WRK:current) as a single "
            "CORTEX line in brain.cortex §8. Accepts content as key:value "
            "pairs (fcs:,obj:,tasks:,state:)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "CORTEX content: fcs:...,obj:...,tasks:...,state:...",
                },
                "path": {"type": "string", "description": "Path to project root."},
            },
            "required": ["content"],
        },
    },
]
