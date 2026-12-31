"""Blueprint handler package.

Split from the original monolithic ``blueprint.py`` into submodules:

- ``lifecycle`` — create, ready, claim
- ``review`` — complete, ac, re_delegate, block_for_architect, fail, cancel
- ``manage`` — update, task
- ``_helpers`` — shared constants, private helpers, read_blueprint, list_blueprints

All public symbols are re-exported here for backward compatibility:
``from arqux.handlers.blueprint import <name>`` still works.

Simplified lifecycle: draft → ready → in_progress → done + cancelled/blocked (BLP-004)
"""

from __future__ import annotations

from ._helpers import (
    BLUEPRINT_TEMPLATE,
    BP_BLOCKED,
    BP_CANCELLED,
    BP_DONE,
    BP_DRAFT,
    BP_IN_PROGRESS,
    BP_READY,
    MAX_VERIFICATION_LOOPS,
    QUALITY_GATES,
    VALID_TRANSITIONS,
    next_blueprint_id_safe,
    scan_markers,
)
from ._read import (
    list_blueprints,
    read_blueprint,
)
from .execute import execute_blueprint
from .lifecycle import (
    claim_blueprint,
    create_blueprint,
    ready_blueprint,
)
from .manage import (
    task_blueprint,
    update_blueprint,
    update_frontmatter,
)
from .review import (
    ac_blueprint,
    block_for_architect,
    cancel_blueprint,
    complete_blueprint,
    fail_blueprint,
    re_delegate_blueprint,
)
from .synthesize import synthesize_blueprint

__all__ = [
    # Constants
    "BLUEPRINT_TEMPLATE",
    "BP_BLOCKED",
    "BP_CANCELLED",
    "BP_DONE",
    "BP_DRAFT",
    "BP_IN_PROGRESS",
    "BP_READY",
    "MAX_VERIFICATION_LOOPS",
    "QUALITY_GATES",
    "VALID_TRANSITIONS",
    # Public helpers
    "list_blueprints",
    "next_blueprint_id_safe",
    "read_blueprint",
    "scan_markers",
    # Lifecycle
    "claim_blueprint",
    "create_blueprint",
    "ready_blueprint",
    # Synthesize (BLP-007)
    "synthesize_blueprint",
    # Execute (BLP-010)
    "execute_blueprint",
    # Manage
    "task_blueprint",
    "update_blueprint",
    "update_frontmatter",
    # Review
    "ac_blueprint",
    "block_for_architect",
    "cancel_blueprint",
    "complete_blueprint",
    "fail_blueprint",
    "re_delegate_blueprint",
    # Schema
    "handler_schemas",
]

handler_schemas = [
    {"name": "blueprint.create", "fn": create_blueprint, "description": "Create a new Blueprint from BLP_TEMPLATE.md in draft state. objective=CYC-OBJ-N links it to the cycle objective it serves (T-025: one objective per blueprint).", "input_schema": {"type": "object", "properties": {"obj": {"type": "string", "description": "Blueprint objective"}, "cycle": {"type": "string", "description": "Cycle ID. Uses most recent if omitted."}, "objective": {"type": "string", "description": "Cycle objective this blueprint serves (CYC-OBJ-N)."}, "path": {"type": "string"}}, "required": ["obj"]}},
    {"name": "blueprint.ready", "fn": ready_blueprint, "description": "Architect declares Blueprint ready for execution. draft → ready.", "input_schema": {"type": "object", "properties": {"bp_id": {"type": "string"}, "cycle": {"type": "string"}, "path": {"type": "string"}}, "required": ["bp_id"]}},
    {"name": "blueprint.claim", "fn": claim_blueprint, "description": "Executor claims the Blueprint: ready → in_progress + implicit executor assignment. Precondition: status ready (blueprint.ready done); must precede blueprint.task (which requires in_progress); no claimed state exists. Executor resolved from: agent_id param (governor) > declared executor > active session context > authenticated agent.", "input_schema": {"type": "object", "properties": {"bp_id": {"type": "string"}, "cycle": {"type": "string"}, "path": {"type": "string"}, "agent_id": {"type": "string", "description": "Explicit executor assignment (governor-only)."}, "scope": {"type": "string", "default": "sequential", "description": "sequential (whole BLP, one live claim) or task:T-N.N (only that task; parallel claims allowed)."}}, "required": ["bp_id"]}},
    {"name": "blueprint.task", "fn": task_blueprint, "description": "Claim or close ONE task in §14. Precondition: blueprint.claim done (status in_progress; draft/ready/blocked/done rejected INVALID_STATE with missing_step/next_command); no claimed status exists. in_progress writes a claim (agent, timestamp, scope) to disk BEFORE the work runs; completed requires evidence and writes it under the task. The blueprint is the resume map. op=add|edit|remove edits ONE task item atomically (title) without touching other items, state or notes; op requires draft|ready|in_progress.", "input_schema": {"type": "object", "properties": {"bp_id": {"type": "string"}, "cycle": {"type": "string", "description": "Cycle to resolve the id in; required when the id exists in several cycles."}, "task_id": {"type": "string", "description": "Task ID like T-1.1"}, "status": {"type": "string", "enum": ["in_progress", "completed"], "description": "Required unless op is given."}, "evidence": {"type": "string", "description": "Required when status=completed: what the task achieved."}, "op": {"type": "string", "enum": ["add", "edit", "remove"], "description": "Atomic item operation on ONE task line."}, "title": {"type": "string", "description": "Task title text for op=add|edit."}, "path": {"type": "string"}}, "required": ["bp_id", "task_id"]}},
    {"name": "blueprint.ac", "fn": ac_blueprint, "description": "Verify one AC in §12. op=add|edit|remove edits ONE acceptance criterion atomically without touching other items, state or notes.", "input_schema": {"type": "object", "properties": {"bp_id": {"type": "string"}, "cycle": {"type": "string"}, "ac_id": {"type": "string", "description": "AC ID like AC-01"}, "status": {"type": "string", "enum": ["verified", "failed"], "description": "Required unless op is given."}, "evidence": {"type": "string", "description": "Evidence if verified"}, "reason": {"type": "string", "description": "Reason if failed"}, "op": {"type": "string", "enum": ["add", "edit", "remove"], "description": "Atomic item operation on ONE AC."}, "title": {"type": "string", "description": "AC text for op=add|edit."}, "path": {"type": "string"}}, "required": ["bp_id", "ac_id"]}},
    {"name": "blueprint.update", "fn": update_blueprint, "description": "Update Blueprint progress with a note or refine a single section. Guards: a section rewrite that would erase task/AC/precondition state or notes is refused (ITEM_STATE_WOULD_BE_LOST) unless force=true; a cross-agent edit while in_progress is flagged as a CROSS_AGENT_EDIT warning (and pulse); expected_hash rejects a stale write (STALE_SECTION). op=add|edit|check|uncheck|remove edits ONE §3 precondition atomically (item_id, title).", "input_schema": {"type": "object", "properties": {"bp_id": {"type": "string"}, "note": {"type": "string", "description": "Progress note to append"}, "section": {"type": "string", "description": "Section number like '§3' or '3'"}, "content": {"type": "string", "description": "Section content (text or markdown)"}, "puml": {"type": "string", "description": "PlantUML source for diagram sections"}, "force": {"type": "boolean", "default": False, "description": "Allow an otherwise refused state-losing write (recorded in PULSE)."}, "expected_hash": {"type": "string", "description": "body_hash or section hash from blueprint.read; stale writes are rejected (STALE_SECTION)."}, "op": {"type": "string", "enum": ["add", "edit", "check", "uncheck", "remove"], "description": "Atomic item operation on ONE §3 precondition."}, "item_id": {"type": "string", "description": "Precondition text/needle to locate for op=edit|check|uncheck|remove."}, "title": {"type": "string", "description": "Precondition text for op=add|edit."}, "cycle": {"type": "string"}, "path": {"type": "string"}}, "required": ["bp_id"]}},
    {"name": "blueprint.complete", "fn": complete_blueprint, "description": "Declare execution complete. in_progress → done (completado + aprobado en 1 paso).", "input_schema": {"type": "object", "properties": {"bp_id": {"type": "string"}, "evidence": {"type": "string"}, "cycle": {"type": "string"}, "path": {"type": "string"}}, "required": ["bp_id"]}},
    {"name": "blueprint.cancel", "fn": cancel_blueprint, "description": "Cancel a Blueprint. Governor-only. State → cancelled.", "input_schema": {"type": "object", "properties": {"bp_id": {"type": "string"}, "reason": {"type": "string"}, "cycle": {"type": "string"}, "path": {"type": "string"}}, "required": ["bp_id"]}},
    {"name": "blueprint.fail", "fn": fail_blueprint, "description": "Blueprint hit an obstacle. State → blocked.", "input_schema": {"type": "object", "properties": {"bp_id": {"type": "string"}, "reason": {"type": "string"}, "cycle": {"type": "string"}, "path": {"type": "string"}}, "required": ["bp_id", "reason"]}},
    {"name": "blueprint.re_delegate", "fn": re_delegate_blueprint, "description": "Re-delegate after verification failure. Re-opens a done/blocked blueprint.", "input_schema": {"type": "object", "properties": {"bp_id": {"type": "string"}, "cycle": {"type": "string"}, "path": {"type": "string"}}, "required": ["bp_id"]}},
    {"name": "blueprint.block_for_architect", "fn": block_for_architect, "description": "Block for Architect manual review.", "input_schema": {"type": "object", "properties": {"bp_id": {"type": "string"}, "cycle": {"type": "string"}, "path": {"type": "string"}}, "required": ["bp_id"]}},
    {"name": "blueprint.read", "fn": read_blueprint, "description": "Read a full Blueprint (HCORTEX or CORTEX format). lint=true adds a one-call structural lint: sections present/once, marker pairs and balance, placeholders, quality gates marked/pending, tasks by state and PUML validation (D1/D2/D3/D5 automated; D4 flow is human).", "input_schema": {"type": "object", "properties": {"bp_id": {"type": "string"}, "format": {"type": "string", "enum": ["hcortex", "cortex"], "default": "hcortex"}, "cycle": {"type": "string"}, "lint": {"type": "boolean", "default": False, "description": "Add the one-call structural lint (read-only)."}, "path": {"type": "string"}}, "required": ["bp_id"]}},
    {"name": "blueprint.list", "fn": list_blueprints, "description": "List Blueprints with optional filters. Paginated: limit + offset; fields total, returned, offset, next_offset report the pagination state.", "input_schema": {"type": "object", "properties": {"cycle": {"type": "string"}, "status": {"type": "string"}, "path": {"type": "string"}, "limit": {"type": "integer", "description": "Max blueprints per page (default: all)."}, "offset": {"type": "integer", "default": 0, "description": "Blueprints to skip before the page."}}}},
    {"name": "blueprint.synthesize", "fn": synthesize_blueprint, "description": "GUIDE MODE: creates or finds the BLP and returns the next pending section (section_id, template, markers, format_contract — the exact markdown shape the lifecycle handlers require). Agent writes sections via blueprint.update(). Bulk content is deprecated and ignored (CONTENT_DEPRECATED). Creates and persists the BLP file when it does not exist. The write cycle is the explicit cycle= or the context cycle; a closed cycle is refused (BLP-022).", "input_schema": {"type": "object", "properties": {"bp_id": {"type": "string", "description": "Blueprint ID e.g. 'BLP-007'. Created with status=draft if not exists."}, "title": {"type": "string", "description": "Optional title for a NEW blueprint — written to the '# BLP-NNN:' heading and frontmatter title (default 'Synthesized'). Ignored when the BLP already exists."}, "content": {"type": "string", "description": "Deprecated: ignored. Bulk content is no longer written; synthesize always returns GUIDE MODE. Use blueprint.update() per section."}, "cycle": {"type": "string", "description": "Cycle to write to. Defaults to the context cycle; a closed cycle is refused without creating a file."}, "path": {"type": "string"}}, "required": ["bp_id"]}},
    {"name": "blueprint.execute", "fn": execute_blueprint, "description": "Execute a Blueprint: verify §3 preconditions, run §14 tasks sequentially, verify §12 ACs, mark complete (BLP-010 meta-handler). Supports dry_run mode.", "input_schema": {"type": "object", "properties": {"bp_id": {"type": "string", "description": "Blueprint ID."}, "cycle": {"type": "string"}, "content": {"type": "string", "description": "CORTEX content with keys bp_id, evidence, fail_reason."}, "dry_run": {"type": "boolean", "default": False, "description": "If true, report what would happen without modifying state."}, "path": {"type": "string"}}, "required": ["bp_id"]}},
    {"name": "blueprint.frontmatter.update", "fn": update_frontmatter, "description": "Set/repair Blueprint frontmatter scalars (title, cycle, priority, complexity, objective, quality_gates). Derives title from the body marker/heading when omitted. objective=CYC-OBJ-N links the blueprint to its cycle objective (T-025: every blueprint is directed by exactly one). quality_gates sets frontmatter and §18 atomically (bool for all, or dict gate->bool).", "input_schema": {"type": "object", "properties": {"bp_id": {"type": "string"}, "title": {"type": "string", "description": "New title (optional; derived from body if omitted)."}, "cycle": {"type": "string", "description": "New cycle VALUE to write (optional)."}, "priority": {"type": "string", "description": "New priority (e.g. low/medium/high/critical)."}, "complexity": {"type": "string", "description": "New complexity (e.g. low/medium/high)."}, "objective": {"type": "string", "description": "Cycle objective the blueprint serves (CYC-OBJ-N)."}, "quality_gates": {"description": "Set quality gates atomically (true/false for all, or object mapping gate name to bool). Updates frontmatter quality_gates@ and §18 table."}, "gate_evidence": {"type": "object", "description": "Per-gate evidence (gate name -> reference). Required for every gate set to true; persisted as quality_gates_evidence@.", "additionalProperties": {"type": "string"}}, "target_cycle": {"type": "string", "description": "Cycle to LOOK the blueprint up in — not the value written."}, "path": {"type": "string"}}, "required": ["bp_id"]}},
]
