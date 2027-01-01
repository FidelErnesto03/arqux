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
from .maintenance import (
    archive_handler,
    brain_stats_handler,
    compact_sessions_handler,
    consolidate_handler,
    coverage_handler,
    inventory_handler,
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
    "inventory_handler",
    "coverage_handler",
    "consolidate_handler",
    "archive_handler",
    "brain_stats_handler",
    "compact_sessions_handler",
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
            "history — for history use PULSE/timelog or arqux backup tarballs. "
            "Restoring an identity .cortex whose SKL:behavior_ guidance "
            "changes additionally requires governor role plus "
            "approve_behavior=true, behavior_reason and authorization_ref; "
            "the transition is audited under .arqux/behavior-audit/."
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
                "approve_behavior": {
                    "type": "boolean",
                    "default": False,
                    "description": "Required (with governor role) when restoring an identity .cortex changes SKL:behavior_ guidance.",
                },
                "behavior_reason": {
                    "type": "string",
                    "description": "Required with approve_behavior: why this guidance state is being restored (one line, max 180).",
                },
                "authorization_ref": {
                    "type": "string",
                    "description": "Required with approve_behavior: reference authorizing the guidance restore (one line, max 120).",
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
        "description": "Project lesson by default: lesson, cause and prevention in brain LESSONS. For personal learning including positive interactions, use destination=identity, agent_id (active id), name, lesson (revisable guidance), cause (observation), when and exception. No project needed. Preview first. review=true requests an independent human decision via MCP for exactly this change. Only written=true means applied. Read identity.get for event revisions. Check identity.get(view=reflection) before acting. Defer a tentative interpretation only with retention consent. Assess a current revision or consolidate overlapping sources. Group related changes for one identity. Never turn personal preferences into AXM/LIM.",
        "input_schema": {
            "type": "object",
            "properties": {
                "lesson": {"type": "string", "description": "Lesson, or exact current text to retire."},
                "destination":{"type":"string","enum":["project","identity"],"default":"project"},
                "action":{"type":"string","enum":["add","replace","retire","defer","discard","consolidate","assess"],"default":"add"},
                "revision":{"type":"string","description":"Current event for replace, retire or assess."},
                "sources":{"type":"object","minProperties":2,"maxProperties":6,"additionalProperties":{"type":"string"},"description":"For consolidate, map every source name to its current event."},
                "changes":{"type":"array","minItems":1,"maxItems":3,"items":{"type":"object"},"description":"Up to three additional disjoint changes for this same identity. One all-or-nothing review."},
                "retain_days":{"type":"integer","minimum":1,"maximum":30,"description":"Required only for defer."},
                "pending":{"type":"string","description":"Temporary reference to resolve on add, replace, consolidate or discard."},
                "outcome":{"type":"string","enum":["helped","mixed","contradicted"],"description":"Assess the current revision. Omit lesson."},
                "when":{"type":"string","description":"Context where the guidance applies."},
                "exception":{"type":"string","description":"When to reconsider the guidance."},
                "review":{"type":"boolean","default":False,"description":"Request user review, never an approval."},
                "kind": {"type": "string", "description": "Lesson kind: behavioral/process/format/rule/infrastructure", "default": "behavioral"},
                "cause": {"type": "string", "description": "Required observation or reason for this lesson"},
                "prevention": {"type": "string", "description": "How to prevent this lesson from recurring. Required only for project LNG entries."},
                "name": {"type": "string", "description": "Personal key [a-z][a-z0-9_]{0,47}. Optional stable LNG name for projects."},
                "agent_id": {"type": "string", "description": "Required active ID for personal proposals, optional for project lessons."},
                "path": {"type": "string", "description": "Start at project or workspace root."},
            },
            "required": ["cause"],
            "if": {"required":["destination"],"properties":{"destination":{"const":"identity"}}},
            "then": {"required":["agent_id","name"],"if":{"required":["action"],"properties":{"action":{"enum":["assess","discard"]}}},"else":{"required":["lesson"]}},
            "else": {"required":["lesson","prevention"]},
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
        "Optional overrides lesson/cause/prevention/topic/content are merged into the patch BEFORE validation, diff and preview_hash; empty/placeholder overrides are rejected.\n"
        "scope=workspace elevates a project LNG candidate into the workspace meta-brain $3 KNOWLEDGE KNW with provenance/dedup/PULSE (fail-closed if meta-brain missing); target=AXM apply requires governor/Architect role + confirm_axm=true.\n"
        "Pass apply=true with confirm_hash from a reviewed dry-run to write the elevation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "candidate_id": {"type": "string", "description": "Candidate ID from cortex.learn output"},
                "apply": {"type": "boolean", "default": False, "description": "If true, apply the elevation. Default is dry-run."},
                "confirm_hash": {"type": "string", "description": "Preview hash from a reviewed dry-run. Required when apply=true."},
                "lesson": {"type": "string", "description": "Override lesson text (validator still rejects empty/placeholder values)."},
                "cause": {"type": "string", "description": "Override cause text."},
                "prevention": {"type": "string", "description": "Override prevention text."},
                "topic": {"type": "string", "description": "Override topic text (e.g. KNW topic)."},
                "content": {"type": "string", "description": "Override content text (e.g. KNW content)."},
                "scope": {"type": "string", "enum": ["project", "workspace"], "default": "project", "description": "project (project brain) or workspace (meta-brain $3 KNW with provenance/dedup/PULSE; apply governor-only)."},
                "target": {"type": "string", "enum": ["KNW", "AXM"], "description": "Workspace target sigil; default KNW. AXM apply requires governor/Architect role and confirm_axm=true."},
                "confirm_axm": {"type": "boolean", "default": False, "description": "Explicit governor/Architect confirmation required when applying target=AXM."},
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
                "date_from": {"type": "string", "description": "Inclusive lower bound YYYY-MM-DD over date/updated/closed/created."},
                "date_to": {"type": "string", "description": "Inclusive upper bound YYYY-MM-DD."},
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
    {
        "name": "cortex.archive",
        "fn": archive_handler,
        "description": (
            "Move a selection of entries to an integral historical .cortex "
            "file and remove them from the brain, in one governed operation. "
            "At least one filter is required. dry_run=True (default) returns "
            "the plan, per-entry sha256 and preview_hash; apply needs "
            "dry_run=False plus confirm_hash. The archive copy is verified "
            "(per-entry sha256) BEFORE the brain is touched; any failure "
            "leaves the brain identical. Writes one AUD:archive event."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root, .arqux dir or brain.cortex path."},
                "section": {"type": "string", "description": "Filter by section id (e.g. '$7')."},
                "sigil": {"type": "string", "description": "Filter by sigil (e.g. 'AUD')."},
                "names": {"type": "string", "description": "Comma-separated exact entry names (SIGIL:name or name)."},
                "date_from": {"type": "string", "description": "Inclusive lower bound YYYY-MM-DD over date/updated/closed."},
                "date_to": {"type": "string", "description": "Inclusive upper bound YYYY-MM-DD."},
                "archive_to": {"type": "string", "description": "Historical .cortex path (default .arqux/archive/brain-<date>.cortex)."},
                "dry_run": {"type": "boolean", "default": True, "description": "Preview only (default true)."},
                "confirm_hash": {"type": "string", "description": "preview_hash from a reviewed dry-run; required to apply."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "cortex.brain.stats",
        "fn": brain_stats_handler,
        "description": (
            "Report brain size and entry distribution: bytes and entries per "
            "section, counts per sigil, oldest entry per family, and archive "
            "candidates by age (age_days) and family size (max_entries)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root, .arqux dir or brain.cortex path."},
                "age_days": {"type": "integer", "default": 30, "description": "Age threshold for archive candidates."},
                "max_entries": {"type": "integer", "default": 200, "description": "Family size threshold for archive candidates."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "cortex.learn.inventory",
        "fn": inventory_handler,
        "description": (
            "Compact, paginated inventory of a sigil family (default LNG) with "
            "normalized fields and deterministic hints (ticket references, "
            "superseded flags via status, Jaccard overlap pairs). Respects a "
            "character budget (max_chars, default 30000) and reports next_page."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root."},
                "sigil": {"type": "string", "default": "LNG"},
                "page": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 30},
                "offset": {"type": "integer", "description": "Canonical continuation cursor (takes precedence over page)."},
                "overlap_threshold": {"type": "number", "default": 0.35},
                "max_chars": {"type": "integer", "default": 30000},
            },
            "required": ["path"],
        },
    },
    {
        "name": "cortex.learn.coverage",
        "fn": coverage_handler,
        "description": (
            "Omission report for a consolidation: given the target KNW content "
            "(or knw_name) and source LNG names, list ticket ids, dates, "
            "numbers, handler names, paths and distinctive terms present in "
            "each source but absent from the target. No semantic verdict."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root."},
                "content": {"type": "string", "description": "Target KNW text to check."},
                "knw_name": {"type": "string", "description": "Existing KNW name (used when content is absent)."},
                "source_lng": {"type": "string", "description": "Comma-separated source lesson names."},
            },
            "required": ["path", "source_lng"],
        },
    },
    {
        "name": "cortex.learn.consolidate",
        "fn": consolidate_handler,
        "description": (
            "Atomically consolidate LNG lessons into one self-contained KNW. "
            "The agent supplies name, content and source_lng (the semantic "
            "grouping is the agent's judgement). dry_run=True (default) returns "
            "plan + coverage + preview_hash; apply needs the hash. Writes KNW "
            "and removes sources in ONE atomic operation with post-write "
            "verification and rollback; optional archive_to copies the sources "
            "to a historical file first."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root."},
                "name": {"type": "string", "description": "Target KNW entry name."},
                "content": {"type": "string", "description": "Self-contained KNW content authored by the agent."},
                "topic": {"type": "string", "description": "Optional KNW topic (defaults to name)."},
                "section": {"type": "string", "description": "Target section (default the KNOWLEDGE section)."},
                "source_lng": {"type": "string", "description": "Comma-separated LNG names to consolidate."},
                "archive_to": {"type": "string", "description": "Optional historical .cortex path for the sources."},
                "apply": {"type": "boolean", "default": False, "description": "Apply the consolidation (default dry-run)."},
                "confirm_hash": {"type": "string", "description": "preview_hash from a reviewed dry-run."},
            },
            "required": ["path", "name", "content", "source_lng"],
        },
    },
    {
        "name": "session.compact",
        "fn": compact_sessions_handler,
        "description": (
            "Fold a range of CLOSED SES entries into one stage SES entry that "
            "preserves BLPs, tasks, decisions, gaps and native timelog "
            "references. Rejects open sessions. dry_run=True (default) returns "
            "a draft summary and preview_hash; apply needs the hash and writes "
            "the stage entry + removes the sources atomically."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root."},
                "from_session": {"type": "string", "description": "First session (e.g. SES016)."},
                "to_session": {"type": "string", "description": "Last session (e.g. SES039)."},
                "name": {"type": "string", "description": "Stage entry name (default SES<from>_<to>)."},
                "summary": {"type": "string", "description": "Agent-authored stage summary (draft is returned in dry-run)."},
                "apply": {"type": "boolean", "default": False},
                "confirm_hash": {"type": "string", "description": "preview_hash from a reviewed dry-run."},
            },
            "required": ["path", "from_session", "to_session"],
        },
    },
]
