---
doc_type: reference
status: informative
version: 1.4.0
verified: 2027-01-01
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="./docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Referencia · Informativo · ArqUX 1.4.0</sub></p>
<!-- /DOC-BRAND -->

# Referencia de handlers MCP

Total: **187** handlers en 29 dominios.

Generado del registro real. No editar a mano: regenerar con `python scripts/generate_handlers_md.py`.

## Índice por dominio

- [Adapter](#adapter) — 1 handlers
- [Assignment](#assignment) — 8 handlers
- [Blueprints](#blueprints) — 16 handlers
- [Ciclos](#ciclos) — 8 handlers
- [Config](#config) — 4 handlers
- [Contexto](#contexto) — 2 handlers
- [Cortex / memoria](#cortex--memoria) — 29 handlers
- [Evidencia](#evidencia) — 3 handlers
- [Governance](#governance) — 3 handlers
- [Identidades](#identidades) — 5 handlers
- [Indicators](#indicators) — 6 handlers
- [Issue](#issue) — 4 handlers
- [Loop VAMOS](#loop-vamos) — 9 handlers
- [Protocol](#protocol) — 5 handlers
- [Proyectos](#proyectos) — 6 handlers
- [Registro MCP](#registro-mcp) — 2 handlers
- [Room](#room) — 7 handlers
- [Run](#run) — 10 handlers
- [Secret](#secret) — 9 handlers
- [Server](#server) — 2 handlers
- [Sesiones](#sesiones) — 14 handlers
- [Setup / PlantUML](#setup--plantuml) — 1 handlers
- [Sincronía](#sincronía) — 2 handlers
- [Skills](#skills) — 8 handlers
- [Tareas](#tareas) — 9 handlers
- [Template](#template) — 3 handlers
- [Timelog](#timelog) — 5 handlers
- [User](#user) — 2 handlers
- [Workspace](#workspace) — 4 handlers

## Adapter

### `adapter.list`

List available coordination adapters with capabilities and restricted flag (read-only).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

## Assignment

### `assignment.accept`

Proposed owner accepts a requested assignment after active-membership and role validation (requested->open). Next step: run.create with assignment_id requires this open assignment; run.activate then binds it (active) when the RUN references assignment_id.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `assignment_ref` | `string` | **sí** | — |  |
| `evidence` | `string` | no | — |  |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado (allowlist por canon: heimdall, hypatia, seshat)

---

### `assignment.cancel`

Cancel a requested/open assignment by requester, owner, governor or Architect.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `assignment_ref` | `string` | **sí** | — |  |
| `authorization_ref` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `reason` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `assignment.complete`

Complete an open/active assignment with required evidence by owner, governor or Architect.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `assignment_ref` | `string` | **sí** | — |  |
| `evidence` | `string` | **sí** | — |  |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado (allowlist por canon: heimdall, hypatia, seshat)

---

### `assignment.create`

Create a formal assignment in requested state for an active participant owner. Preconditions: owner is an active participant of the shared session; next step is assignment.accept(assignment_ref) by that owner to move requested->open. A RUN with assignment_id requires the assignment open (ASN_NOT_OPEN otherwise).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `objective` | `string` | **sí** | — |  |
| `operation_ref` | `string` | no | — |  |
| `owner_agent` | `string` | **sí** | — |  |
| `path` | `string` | no | — |  |
| `scope` | `string` | no | — |  |
| `session_ref` | `string` | **sí** | — |  |
| `title` | `string` | **sí** | — |  |
| `work_kind` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `assignment.list`

List formal assignments with optional filters.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `owner_agent` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `session_ref` | `string` | no | — |  |
| `status` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `assignment.read`

Read one formal assignment.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `assignment_ref` | `string` | **sí** | — |  |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `assignment.reject`

Proposed owner rejects a requested assignment with reason.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `assignment_ref` | `string` | **sí** | — |  |
| `path` | `string` | no | — |  |
| `reason` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado (allowlist por canon: heimdall, hypatia, seshat)

---

### `assignment.transfer`

Propose transfer to another active participant; new owner must accept.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `assignment_ref` | `string` | **sí** | — |  |
| `new_agent` | `string` | **sí** | — |  |
| `path` | `string` | no | — |  |
| `reason` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

## Blueprints

### `blueprint.ac`

Verify one AC in §12. op=add|edit|remove edits ONE acceptance criterion atomically without touching other items, state or notes.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `ac_id` | `string` | **sí** | — | AC ID like AC-01 |
| `bp_id` | `string` | **sí** | — |  |
| `cycle` | `string` | no | — |  |
| `evidence` | `string` | no | — | Evidence if verified |
| `op` | `string` | no | — | Atomic item operation on ONE AC. |
| `path` | `string` | no | — |  |
| `reason` | `string` | no | — | Reason if failed |
| `status` | `string` | no | — | Required unless op is given. |
| `title` | `string` | no | — | AC text for op=add|edit. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `blueprint.block_for_architect`

Block for Architect manual review.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `bp_id` | `string` | **sí** | — |  |
| `cycle` | `string` | no | — |  |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `blueprint.cancel`

Cancel a Blueprint. Governor-only. State → cancelled.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `bp_id` | `string` | **sí** | — |  |
| `cycle` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `reason` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: governor únicamente

---

### `blueprint.claim`

Executor claims the Blueprint: ready → in_progress + implicit executor assignment. Precondition: status ready (blueprint.ready done); must precede blueprint.task (which requires in_progress); no claimed state exists. Executor resolved from: agent_id param (governor) > declared executor > active session context > authenticated agent.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `agent_id` | `string` | no | — | Explicit executor assignment (governor-only). |
| `bp_id` | `string` | **sí** | — |  |
| `cycle` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `scope` | `string` | no | sequential | sequential (whole BLP, one live claim) or task:T-N.N (only that task; parallel claims allowed). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `blueprint.complete`

Declare execution complete. in_progress → done (completado + aprobado en 1 paso).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `bp_id` | `string` | **sí** | — |  |
| `cycle` | `string` | no | — |  |
| `evidence` | `string` | no | — |  |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `blueprint.create`

Create a new Blueprint from BLP_TEMPLATE.md in draft state. objective=CYC-OBJ-N links it to the cycle objective it serves (T-025: one objective per blueprint).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `cycle` | `string` | no | — | Cycle ID. Uses most recent if omitted. |
| `obj` | `string` | **sí** | — | Blueprint objective |
| `objective` | `string` | no | — | Cycle objective this blueprint serves (CYC-OBJ-N). |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `blueprint.execute`

Execute a Blueprint: verify §3 preconditions, run §14 tasks sequentially, verify §12 ACs, mark complete (BLP-010 meta-handler). Supports dry_run mode.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `bp_id` | `string` | **sí** | — | Blueprint ID. |
| `content` | `string` | no | — | CORTEX content with keys bp_id, evidence, fail_reason. |
| `cycle` | `string` | no | — |  |
| `dry_run` | `boolean` | no | False | If true, report what would happen without modifying state. |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `blueprint.fail`

Blueprint hit an obstacle. State → blocked.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `bp_id` | `string` | **sí** | — |  |
| `cycle` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `reason` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `blueprint.frontmatter.update`

Set/repair Blueprint frontmatter scalars (title, cycle, priority, complexity, objective, quality_gates). Derives title from the body marker/heading when omitted. objective=CYC-OBJ-N links the blueprint to its cycle objective (T-025: every blueprint is directed by exactly one). quality_gates sets frontmatter and §18 atomically (bool for all, or dict gate->bool).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `bp_id` | `string` | **sí** | — |  |
| `complexity` | `string` | no | — | New complexity (e.g. low/medium/high). |
| `cycle` | `string` | no | — | New cycle VALUE to write (optional). |
| `gate_evidence` | `object` | no | — | Per-gate evidence (gate name -> reference). Required for every gate set to true; persisted as quality_gates_evidence@. |
| `objective` | `string` | no | — | Cycle objective the blueprint serves (CYC-OBJ-N). |
| `path` | `string` | no | — |  |
| `priority` | `string` | no | — | New priority (e.g. low/medium/high/critical). |
| `quality_gates` | `?` | no | — | Set quality gates atomically (true/false for all, or object mapping gate name to bool). Updates frontmatter quality_gates@ and §18 table. |
| `target_cycle` | `string` | no | — | Cycle to LOOK the blueprint up in — not the value written. |
| `title` | `string` | no | — | New title (optional; derived from body if omitted). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `blueprint.list`

List Blueprints with optional filters. Paginated: limit + offset; fields total, returned, offset, next_offset report the pagination state.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `cycle` | `string` | no | — |  |
| `limit` | `integer` | no | — | Max blueprints per page (default: all). |
| `offset` | `integer` | no | 0 | Blueprints to skip before the page. |
| `path` | `string` | no | — |  |
| `status` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `blueprint.re_delegate`

Re-delegate after verification failure. Re-opens a done/blocked blueprint.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `bp_id` | `string` | **sí** | — |  |
| `cycle` | `string` | no | — |  |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `blueprint.read`

Read a full Blueprint (HCORTEX or CORTEX format). lint=true adds a one-call structural lint: sections present/once, marker pairs and balance, placeholders, quality gates marked/pending, tasks by state and PUML validation (D1/D2/D3/D5 automated; D4 flow is human).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `bp_id` | `string` | **sí** | — |  |
| `cycle` | `string` | no | — |  |
| `format` | `string` | no | hcortex |  |
| `lint` | `boolean` | no | False | Add the one-call structural lint (read-only). |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `blueprint.ready`

Architect declares Blueprint ready for execution. draft → ready.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `bp_id` | `string` | **sí** | — |  |
| `cycle` | `string` | no | — |  |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `blueprint.synthesize`

GUIDE MODE: creates or finds the BLP and returns the next pending section (section_id, template, markers, format_contract — the exact markdown shape the lifecycle handlers require). Agent writes sections via blueprint.update(). Bulk content is deprecated and ignored (CONTENT_DEPRECATED). Creates and persists the BLP file when it does not exist. The write cycle is the explicit cycle= or the context cycle; a closed cycle is refused (BLP-022).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `bp_id` | `string` | **sí** | — | Blueprint ID e.g. 'BLP-007'. Created with status=draft if not exists. |
| `content` | `string` | no | — | Deprecated: ignored. Bulk content is no longer written; synthesize always returns GUIDE MODE. Use blueprint.update() per section. |
| `cycle` | `string` | no | — | Cycle to write to. Defaults to the context cycle; a closed cycle is refused without creating a file. |
| `path` | `string` | no | — |  |
| `title` | `string` | no | — | Optional title for a NEW blueprint — written to the '# BLP-NNN:' heading and frontmatter title (default 'Synthesized'). Ignored when the BLP already exists. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `blueprint.task`

Claim or close ONE task in §14. Precondition: blueprint.claim done (status in_progress; draft/ready/blocked/done rejected INVALID_STATE with missing_step/next_command); no claimed status exists. in_progress writes a claim (agent, timestamp, scope) to disk BEFORE the work runs; completed requires evidence and writes it under the task. The blueprint is the resume map. op=add|edit|remove edits ONE task item atomically (title) without touching other items, state or notes; op requires draft|ready|in_progress.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `bp_id` | `string` | **sí** | — |  |
| `cycle` | `string` | no | — | Cycle to resolve the id in; required when the id exists in several cycles. |
| `evidence` | `string` | no | — | Required when status=completed: what the task achieved. |
| `op` | `string` | no | — | Atomic item operation on ONE task line. |
| `path` | `string` | no | — |  |
| `status` | `string` | no | — | Required unless op is given. |
| `task_id` | `string` | **sí** | — | Task ID like T-1.1 |
| `title` | `string` | no | — | Task title text for op=add|edit. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`, `POLICY_BLOCK`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `blueprint.update`

Update Blueprint progress with a note or refine a single section. Guards: a section rewrite that would erase task/AC/precondition state or notes is refused (ITEM_STATE_WOULD_BE_LOST) unless force=true; a cross-agent edit while in_progress is flagged as a CROSS_AGENT_EDIT warning (and pulse); expected_hash rejects a stale write (STALE_SECTION). op=add|edit|check|uncheck|remove edits ONE §3 precondition atomically (item_id, title).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `bp_id` | `string` | **sí** | — |  |
| `content` | `string` | no | — | Section content (text or markdown) |
| `cycle` | `string` | no | — |  |
| `expected_hash` | `string` | no | — | body_hash or section hash from blueprint.read; stale writes are rejected (STALE_SECTION). |
| `force` | `boolean` | no | False | Allow an otherwise refused state-losing write (recorded in PULSE). |
| `item_id` | `string` | no | — | Precondition text/needle to locate for op=edit|check|uncheck|remove. |
| `note` | `string` | no | — | Progress note to append |
| `op` | `string` | no | — | Atomic item operation on ONE §3 precondition. |
| `path` | `string` | no | — |  |
| `puml` | `string` | no | — | PlantUML source for diagram sections |
| `section` | `string` | no | — | Section number like '§3' or '3' |
| `title` | `string` | no | — | Precondition text for op=add|edit. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`, `POLICY_BLOCK`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

## Ciclos

### `cycle.close`

Close a cycle. The cycle closes by OBJECTIVES (T-025): every §3 objective must be terminal ([x] fulfilled / [>] superseded / [-] abandoned) and every blueprint must declare its objective; placeholders and unsatisfied §9 gates also block. dry_run=true returns the verdict without writing.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `cycle_id` | `string` | **sí** | — |  |
| `dry_run` | `boolean` | no | False | Return the preflight verdict (would_close, errors, warnings) without writing. |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `summary` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `cycle.create`

Open a new cycle in the active project.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `description` | `string` | no | — |  |
| `name` | `string` | no | — |  |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `cycle.current`

Get the currently active cycle.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cycle.list`

List cycles in the active project.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `status` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cycle.read`

Read a cycle's MANIFEST.md: frontmatter, body, per-section content and marker balance — read-only. lint=true adds sections/markers/placeholders/gates/blueprint counts in one call.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `cycle_id` | `string` | **sí** | — |  |
| `lint` | `boolean` | no | False | Add the one-call structural lint (read-only). |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cycle.reopen`

Reopen a closed cycle so its manifest can be amended.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `cycle_id` | `string` | **sí** | — |  |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `cycle.synthesize`

GUIDE MODE: returns next_section (section_id, template, pending_markers, format_contract — the exact markdown shape the lifecycle requires) plus sections_pending; $6/$7 are auto-populated by reconcile and §9 carries the quality gates. Write ONE section per call via cycle.update(section=N). Bulk $1..$9 content still writes for compatibility but is DEPRECATED (CONTENT_DEPRECATED).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | no | — | Deprecated bulk $N:{...} sections. Prefer cycle.update(section=N) per section. |
| `cycle_id` | `string` | **sí** | — |  |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `cycle.update`

Write ONE MANIFEST.md section deterministically (BLP parity): replaces the body inside its <!-- CYCLE:N --> markers (or under its ## §N: header), refuses marker literals/section headers in the content, re-checks marker parity/balance, and persists atomically under the manifest lock. Content is the section BODY only.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | **sí** | — | Section body (no ## §N: header, no CYCLE markers). |
| `cycle_id` | `string` | **sí** | — |  |
| `path` | `string` | no | — |  |
| `section` | `integer` | **sí** | — | Section number 1..9 (accepts '§N'/'$N'). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`, `POLICY_BLOCK`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

## Config

### `config.get`

Return one runtime config parameter: effective typed value, origin (file/env/default), full schema spec (type, default, bounds, editable/locked/hot_reload, env alias, description) and whether a file override is active. Read-only.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `name` | `string` | **sí** | — | Dotted parameter name, e.g. identity.max_bytes. |
| `path` | `string` | no | — | Start path for resolving workspace/project roots. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `config.list`

List runtime configuration parameters (CYCLE-26 / BLP-024): effective value, origin (file/env/default), type, bounds, editable/locked/hot_reload flags, env alias and description for every CFG:* in the schema. Optional domain filter. Also reports file overrides, orphan CFG:* entries unknown to the schema and the declared schema_version. Read-only; never writes or emits PULSE.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `domain` | `string` | no | — | Optional domain filter: identity, session, learning, loops, pagination, pulse, remote, rooms, bootstrap, issues, timelog, server, portal, security, telemetry, onboarding. |
| `path` | `string` | no | — | Start path for resolving workspace/project roots. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `config.set`

Set or reset one runtime config parameter (governed write, CYCLE-26 / BLP-024). Validates type/bounds against the declarative schema, persists the value as the CFG:<name> value attr in .arqux/config.cortex under reentrant_file_lock, verifies readback and records PULSE config_set. Editable parameters write directly; locked/non-editable parameters require the governor role AND review=true (preview first, written=true only after human approval — same machinery as user.record/identity.record). reset=true removes the file override so the parameter returns to env>default. override=true is required when the new limit would sit below an existing artifact (identity sizes, PULSE/timelog retention) and emits a PULSE warning. Pass exactly one of value or reset=true.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `name` | `string` | **sí** | — | Dotted parameter name, e.g. loops.claim_ttl_s. |
| `override` | `boolean` | no | False | Required to lower a limit below existing artifacts (retroactive guard). |
| `path` | `string` | no | — | Start path for resolving workspace/project roots. |
| `reset` | `boolean` | no | False | Remove the file override; parameter returns to env>default. |
| `review` | `boolean` | no | False | Request the human review transport; mandatory for locked parameters. |
| `value` | `?` | no | — | New value matching the parameter type (string/number/boolean). Omit when reset=true. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `config.validate`

Validate the resolved .arqux/config.cortex against the code schema (dry-run, auditor-safe): parses every CFG:* entry, checks each file value against type/bounds, and reports orphans (CFG:* unknown to the schema), missing schema entries and schema_version drift. Never writes.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Start path for resolving workspace/project roots. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

## Contexto

### `context.detect`

Scan upward from a path for a .arqux/ directory. Returns {found: bool, path: str|null, kind: 'project'|'workspace'|null}.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Starting path. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `context.full`

Return the full project context: project name, available cycles, current cycle, agents bound, skills available.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Starting path. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

## Cortex / memoria

### `cortex.archive`

Move a selection of entries to an integral historical .cortex file and remove them from the brain, in one governed operation. At least one filter is required. dry_run=True (default) returns the plan, per-entry sha256 and preview_hash; apply needs dry_run=False plus confirm_hash. The archive copy is verified (per-entry sha256) BEFORE the brain is touched; any failure leaves the brain identical. Writes one AUD:archive event.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `archive_to` | `string` | no | — | Historical .cortex path (default .arqux/archive/brain-<date>.cortex). |
| `confirm_hash` | `string` | no | — | preview_hash from a reviewed dry-run; required to apply. |
| `date_from` | `string` | no | — | Inclusive lower bound YYYY-MM-DD over date/updated/closed. |
| `date_to` | `string` | no | — | Inclusive upper bound YYYY-MM-DD. |
| `dry_run` | `boolean` | no | True | Preview only (default true). |
| `names` | `string` | no | — | Comma-separated exact entry names (SIGIL:name or name). |
| `path` | `string` | **sí** | — | Project root, .arqux dir or brain.cortex path. |
| `section` | `string` | no | — | Filter by section id (e.g. '$7'). |
| `sigil` | `string` | no | — | Filter by sigil (e.g. 'AUD'). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante (gate interno); auditor solo lectura

---

### `cortex.brain.stats`

Report brain size and entry distribution: bytes and entries per section, counts per sigil, oldest entry per family, and archive candidates by age (age_days) and family size (max_entries).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `age_days` | `integer` | no | 30 | Age threshold for archive candidates. |
| `max_entries` | `integer` | no | 200 | Family size threshold for archive candidates. |
| `path` | `string` | **sí** | — | Project root, .arqux dir or brain.cortex path. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.checkpoint`

Persist the agent's working state (WRK:current) as a single CORTEX line in brain.cortex §8. Accepts content as key:value pairs (fcs:,obj:,tasks:,state:).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | **sí** | — | CORTEX content: fcs:...,obj:...,tasks:...,state:... |
| `path` | `string` | no | — | Path to project root. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `cortex.corpus.list`

List .cortex files in a corpus/root directory.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Root path to scan (default cwd). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.corpus.query`

Query corpus .cortex files by path substring/pattern.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Root path to scan (default cwd). |
| `pattern` | `string` | **sí** | — | Substring to match in file paths. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.entry.add`

Add a new entry to a .cortex file. Accepts a 'content' CORTEX entry string (BLP-005, canal I) — when provided, fields extracted from content override individual params. Output metrics: bytes_written/entry_bytes = size of the serialized entry as written on disk (writer's form, quoting included); file_bytes = whole file size after the write.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | no | — | CORTEX entry string 'sigil:name{key:val,...}' — overrides sigil/name/value when present (canal I). |
| `create_section` | `boolean` | no | False |  |
| `force` | `boolean` | no | False |  |
| `name` | `string` | no | — | Entry name |
| `path` | `string` | **sí** | — | Path to .cortex file |
| `section` | `string` | no | — | Section ID e.g. $5 |
| `sigil` | `string` | no | — | Sigil e.g. LNG |
| `value` | `string` | no | — | Entry value (attrs body or plain text). Optional when content parses as CORTEX. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado (allowlist por canon: hypatia, seshat)

---

### `cortex.entry.delete`

Delete an entry matching a CORTEX selector from a .cortex file. Output metrics: bytes_written/file_bytes = whole file size after the rewrite (unlike entry.add, where bytes_written is the serialized entry size).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `force` | `boolean` | no | False |  |
| `path` | `string` | **sí** | — | Path to .cortex file |
| `selector` | `string` | **sí** | — | CORTEX selector |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `cortex.entry.get`

Read entries matching a CORTEX selector from a .cortex file. format='cortex' returns raw CORTEX entries (canal I); format='hcortex' (default) returns parsed dicts (canal E).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `format` | `string` | no | hcortex | Output format: cortex (raw entry strings, canal I) or hcortex (parsed dicts, canal E). |
| `path` | `string` | **sí** | — | Path to .cortex file |
| `selector` | `string` | **sí** | — | CORTEX selector e.g. $2/FCS:current or LNG:* |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.entry.list`

List entries in a .cortex file, optionally filtered. Filters: section/sigil params, or a 'selector' in the cortex.entry.get vocabulary ('$N', '$N/SIGIL', '$N/SIGIL:name' or 'SIGIL[:name]'); explicit section/sigil params override the selector-derived components. format='cortex' returns raw CORTEX entries (canal I); format='hcortex' (default) returns parsed dicts (canal E); format='compact' returns one raw entry per line. Paginated: limit (default 50) + offset; fields total, returned, offset, next_offset report the pagination state.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `date_from` | `string` | no | — | Inclusive lower bound YYYY-MM-DD over date/updated/closed/created. |
| `date_to` | `string` | no | — | Inclusive upper bound YYYY-MM-DD. |
| `format` | `string` | no | hcortex | Output format: cortex (raw entry strings, canal I), hcortex (parsed dicts, canal E) or compact (one raw entry per line). |
| `limit` | `integer` | no | 50 | Max entries per page. |
| `offset` | `integer` | no | 0 | Entries to skip before the page. |
| `path` | `string` | **sí** | — | Path to .cortex file |
| `query` | `string` | no | — | Case-insensitive text search over name, sigil and attributes. |
| `section` | `string` | no | — | Filter by section ID |
| `selector` | `string` | no | — | CORTEX selector filter: '$N', '$N/SIGIL', '$N/SIGIL:name' or 'SIGIL[:name]'. Explicit section/sigil params override selector-derived components. |
| `sigil` | `string` | no | — | Filter by sigil |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.entry.move`

Move an entry between sections in a .cortex file. Output metrics: bytes_written/file_bytes = whole file size after the rewrite (unlike entry.add, where bytes_written is the serialized entry size).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | **sí** | — | Path to .cortex file |
| `selector` | `string` | **sí** | — | CORTEX selector |
| `to_section` | `string` | **sí** | — | Target section ID e.g. $7 |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `cortex.entry.update`

Update an entry selected by a CORTEX selector. Output metrics: bytes_written/file_bytes = whole file size after the rewrite (unlike entry.add, where bytes_written is the serialized entry size).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `append` | `boolean` | no | False | Append to existing body |
| `force` | `boolean` | no | False |  |
| `path` | `string` | **sí** | — | Path to .cortex file |
| `replace_body` | `string` | no | — | New body text (cuerpo/bloque entries) |
| `selector` | `string` | **sí** | — | CORTEX selector e.g. $5/LNG:lesson |
| `set_` | `string` | no | — | Key:value pairs to merge (attrs entries). Not JSON — raw 'key:val,key2:val2' |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `cortex.file.validate`

Scan a .cortex file for duplicate entry names and optionally fix them.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `fix` | `boolean` | no | False | If true, rename duplicates with _XXXX suffix |
| `path` | `string` | **sí** | — | Path to .cortex file or directory containing .cortex files |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante solo con `--fix`; lectura permite auditor

---

### `cortex.format`

Transform content between CORTEX (machine) and HCORTEX (human-readable). target='hcortex' (default) renders sigils as readable headers; target='cortex' parses headers back.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | no | — | Source text to transform. If omitted, reads from path. |
| `path` | `string` | no | — |  |
| `target` | `string` | no | hcortex |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.gc`

Garbage-collect or repair duplicate entries in a .cortex file. Duplicates share the same (section, sigil, name). Optional section/sigil/name filters restrict which duplicate groups are affected (all provided filters must match; unfiltered affects every duplicate group). keep='first' (default) conserves the first first_kept occurrences in file order; keep='last' conserves the last ones (metrics: retains the most recent values). mode='dedupe' (default) removes extra occurrences; mode='rename' preserves every occurrence and renames extras to the next sequential numeric id in the (section, sigil) namespace — global max numeric suffix + 1, incremented per rename (e.g. E_0157 extras -> E_0343, E_0344...); names without a numeric suffix get _001, _002... appended. Embedded event/id attrs are updated consistently (storage uses E_0157, API/event attr uses E-0157). dry_run=True (default) previews removals and the new names that would be assigned without mutating; force=True applies the mutation in a single atomic rewrite. Output metrics: bytes_written/file_bytes = whole file size after the rewrite (unlike entry.add, where bytes_written is the serialized entry size).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `dry_run` | `boolean` | no | True | Preview affected occurrences without mutating. |
| `first_kept` | `integer` | no | 1 | Number of occurrences to keep per duplicate group. |
| `force` | `boolean` | no | False | Required to perform the mutation. |
| `keep` | `string` | no | first | Which occurrences keep the original name: first or last in file order. |
| `mode` | `string` | no | dedupe | dedupe removes extra occurrences; rename preserves all and assigns unique sequential names; purge_dialect removes rc.1 artifacts injected into $0 (BUG-1 residual: $0:format line + generated sigil-schema declarations unreachable via entry CRUD). |
| `name` | `string` | no | — | Only affect duplicate groups with this entry name (e.g. 'E_0157'). |
| `path` | `string` | **sí** | — | Path to .cortex file. |
| `section` | `string` | no | — | Only affect duplicate groups in this section (e.g. '$6'; '6' also accepted). |
| `sigil` | `string` | no | — | Only affect duplicate groups with this sigil (e.g. 'AUD'). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante solo con `--force`; lectura permite auditor

---

### `cortex.learn`

Scan a project brain through the CODEC-CORTEX Learning Engine.
Returns scored entries and elevation candidates.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | no | — | CORTEX content with keys scope, path (optional; overrides individual params). |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `scope` | `string` | no | project |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `ENGINE_UNAVAILABLE`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.learn.consolidate`

Atomically consolidate LNG lessons into one self-contained KNW. The agent supplies name, content and source_lng (the semantic grouping is the agent's judgement). dry_run=True (default) returns plan + coverage + preview_hash; apply needs the hash. Writes KNW and removes sources in ONE atomic operation with post-write verification and rollback; optional archive_to copies the sources to a historical file first.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `apply` | `boolean` | no | False | Apply the consolidation (default dry-run). |
| `archive_to` | `string` | no | — | Optional historical .cortex path for the sources. |
| `confirm_hash` | `string` | no | — | preview_hash from a reviewed dry-run. |
| `content` | `string` | **sí** | — | Self-contained KNW content authored by the agent. |
| `name` | `string` | **sí** | — | Target KNW entry name. |
| `path` | `string` | **sí** | — | Project root. |
| `section` | `string` | no | — | Target section (default the KNOWLEDGE section). |
| `source_lng` | `string` | **sí** | — | Comma-separated LNG names to consolidate. |
| `topic` | `string` | no | — | Optional KNW topic (defaults to name). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante solo con `--apply`; lectura permite auditor

---

### `cortex.learn.coverage`

Omission report for a consolidation: given the target KNW content (or knw_name) and source LNG names, list ticket ids, dates, numbers, handler names, paths and distinctive terms present in each source but absent from the target. No semantic verdict.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | no | — | Target KNW text to check. |
| `knw_name` | `string` | no | — | Existing KNW name (used when content is absent). |
| `path` | `string` | **sí** | — | Project root. |
| `source_lng` | `string` | **sí** | — | Comma-separated source lesson names. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.learn.elevate`

Elevate a learning candidate (SES->LNG or LNG->KNW).
Default is dry-run (shows diff without applying).
Optional overrides lesson/cause/prevention/topic/content are merged into the patch BEFORE validation, diff and preview_hash; empty/placeholder overrides are rejected.
scope=workspace elevates a project LNG candidate into the workspace meta-brain $3 KNOWLEDGE KNW with provenance/dedup/PULSE (fail-closed if meta-brain missing); target=AXM apply requires governor/Architect role + confirm_axm=true.
Pass apply=true with confirm_hash from a reviewed dry-run to write the elevation.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `apply` | `boolean` | no | False | If true, apply the elevation. Default is dry-run. |
| `candidate_id` | `string` | **sí** | — | Candidate ID from cortex.learn output |
| `cause` | `string` | no | — | Override cause text. |
| `confirm_axm` | `boolean` | no | False | Explicit governor/Architect confirmation required when applying target=AXM. |
| `confirm_hash` | `string` | no | — | Preview hash from a reviewed dry-run. Required when apply=true. |
| `content` | `string` | no | — | Override content text (e.g. KNW content). |
| `lesson` | `string` | no | — | Override lesson text (validator still rejects empty/placeholder values). |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `prevention` | `string` | no | — | Override prevention text. |
| `scope` | `string` | no | project | project (project brain) or workspace (meta-brain $3 KNW with provenance/dedup/PULSE; apply governor-only). |
| `target` | `string` | no | — | Workspace target sigil; default KNW. AXM apply requires governor/Architect role and confirm_axm=true. |
| `topic` | `string` | no | — | Override topic text (e.g. KNW topic). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`, `PERMISSION_DENIED`

**Permiso mínimo**: mutante solo con `--apply`; lectura permite auditor

---

### `cortex.learn.inventory`

Compact, paginated inventory of a sigil family (default LNG) with normalized fields and deterministic hints (ticket references, superseded flags via status, Jaccard overlap pairs). Respects a character budget (max_chars, default 30000) and reports next_page.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `max_chars` | `integer` | no | 30000 |  |
| `offset` | `integer` | no | — | Canonical continuation cursor (takes precedence over page). |
| `overlap_threshold` | `number` | no | 0.35 |  |
| `page` | `integer` | no | 1 |  |
| `page_size` | `integer` | no | 30 |  |
| `path` | `string` | **sí** | — | Project root. |
| `sigil` | `string` | no | LNG |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.migrate`

Migrate a .cortex file by applying a named transform (reseccionar|resigilar|legacy_task|add-dialect). add-dialect repairs G010 artifacts (adds $0:format + missing sigil declarations, byte-preserving). Writes atomically. Supports dry_run mode.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | no | — | CORTEX content with keys source_path, target_path, transform. |
| `dry_run` | `boolean` | no | False |  |
| `source_path` | `string` | **sí** | — |  |
| `target_path` | `string` | **sí** | — |  |
| `transform` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`, `POLICY_BLOCK`

**Permiso mínimo**: mutante (gate interno); auditor solo lectura

---

### `cortex.patch`

Patch multiple entries in a .cortex file from a CORTEX content payload (BLP-010 meta-handler). Accepts content as '$SELECTOR:{new_body}'. Supports dry_run mode.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | **sí** | — | CORTEX content with selectors and new bodies. |
| `dry_run` | `boolean` | no | False |  |
| `path` | `string` | **sí** | — | Path to .cortex file. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante (gate interno); auditor solo lectura

---

### `cortex.read`

Read and parse a .cortex file. mode='cortex' (default) returns raw CORTEX entries as dict (canal I); mode='hcortex' renders human-readable markdown (canal E). Supports section filter and offset/limit pagination for large brains.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `limit` | `integer` | no | — | Optional max chars to return (pagination window). |
| `mode` | `string` | no | cortex | Output format: cortex (raw dict, canal I) or hcortex (markdown, canal E). |
| `offset` | `integer` | no | — | Char offset for pagination window (default 0). |
| `path` | `string` | **sí** | — | REQUIRED. Path to the .cortex file to read (e.g. /ws/PROY/.arqux/brain.cortex). |
| `profile` | `string` | no | — | HCORTEX reading profile for mode='hcortex'. WORK (default) omits every P3-P5 entry; FULL projects the complete content. |
| `section` | `string` | no | — | Optional section filter (e.g. '$5' or '5'). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `MISSING_DEPENDENCY`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.ref`

Return the definition of a CORTEX sigil (name, type, risk, layer, description). Reads from local sigil cache. sections=true returns the standard brain.cortex section map (section id → title → sigils) instead.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — |  |
| `sections` | `boolean` | no | False | Return the standard brain.cortex section map ($N → title → sigils) instead of a sigil definition. |
| `sigil` | `string` | no | — | Sigil identifier (case-insensitive), e.g. 'WRK', 'lng'. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.render`

Render a .cortex file to HCORTEX READ markdown. profile=FULL projects the complete content.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | **sí** | — |  |
| `profile` | `string` | no | — | HCORTEX reading profile. WORK (default) omits every P3-P5 entry; FULL projects the complete content. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `MISSING_DEPENDENCY`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.render.diagram`

Render a PlantUML diagram to SVG/PNG. Requires plantuml.jar.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `format` | `string` | no | svg |  |
| `path` | `string` | no | — |  |
| `source` | `string` | **sí** | — | PUML source text (@startuml block) |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.render.validate_file`

Validate all PUML blocks in a file. Returns D1-D5 checklist.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.restore_backup`

Restore a .cortex file from its .bak (generation=0) or .bak.1 (generation=1) backup — the ONLY sanctioned restore path (manual copy/rename is forbidden, AXM:no_direct_edit). A .bak/.bak.1 suffix in path selects the generation and overrides the parameter (conflicts are rejected). Validates and hashes the backup inside the writer lock; dry_run=True (default) previews without mutating and reports source_sha256 — pass it back as expected_sha256 to bind the apply to the reviewed bytes (PREVIEW_MISMATCH on drift). Applying requires dry_run=False and force=True; role checks run inside the handler, not only at dispatch. The pre-restore state is rotated into the backup chain only after the atomic swap succeeds — a failed restore is a no-op. Backups are a safety net for the last write, not history — for history use PULSE/timelog or arqux backup tarballs. Restoring an identity .cortex whose SKL:behavior_ guidance changes additionally requires governor role plus approve_behavior=true, behavior_reason and authorization_ref; the transition is audited under .arqux/behavior-audit/.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `approve_behavior` | `boolean` | no | False | Required (with governor role) when restoring an identity .cortex changes SKL:behavior_ guidance. |
| `authorization_ref` | `string` | no | — | Required with approve_behavior: reference authorizing the guidance restore (one line, max 120). |
| `behavior_reason` | `string` | no | — | Required with approve_behavior: why this guidance state is being restored (one line, max 180). |
| `dry_run` | `boolean` | no | True | Preview without mutating (default true). |
| `expected_sha256` | `string` | no | — | Optional sha256 of the backup bytes from a prior preview — apply aborts with PREVIEW_MISMATCH if the backup changed. |
| `force` | `boolean` | no | False | Required (with dry_run=False) to apply the restore. |
| `generation` | `integer` | no | — | 0 = .bak (most recent), 1 = .bak.1. Derived from a .bak/.bak.1 path suffix when present; a conflicting explicit value is rejected. |
| `path` | `string` | **sí** | — | Path to the .cortex file (or to its .bak/.bak.1 — the suffix then picks the generation). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante solo con `--force`; lectura permite auditor

---

### `cortex.verify`

Verify a .cortex file's structure using CODEC-CORTEX.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `MISSING_DEPENDENCY`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `cortex.write`

Write (atomically) a .cortex file from CORTEX source text. Output metrics: bytes_written/file_bytes = whole file size written (the mutation is the full file).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | **sí** | — |  |
| `force` | `boolean` | no | False |  |
| `path` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `MISSING_DEPENDENCY`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

## Evidencia

### `evidence.list`

Query the evidence trail. Paginated: limit (default 100) + offset; fields total, returned, offset, next_offset report the pagination state.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `cycle` | `string` | no | — |  |
| `limit` | `integer` | no | 100 | Max events per page. |
| `offset` | `integer` | no | 0 | Events to skip before the page. |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `since` | `string` | no | — |  |
| `task_id` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `evidence.read`

Read a single evidence event by ID.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `event_id` | `string` | **sí** | — |  |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `evidence.record`

Append an evidence entry to the brain's PULSE section. Cycle attribution is deterministic: explicit cycle must contain the task (else NOT_FOUND); without cycle the current cycle wins if it contains the task, then a unique containing cycle, else TASK_AMBIGUOUS with candidates.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `cycle` | `string` | no | — | Explicit owning cycle ID (e.g. CYCLE-26). Must contain task_id; if omitted, the current cycle wins when it contains the task, then a unique cycle, else TASK_AMBIGUOUS. |
| `kind` | `string` | **sí** | — |  |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `payload` | `string` | **sí** | — |  |
| `task_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado (allowlist por canon: heimdall, hypatia, seshat)

---

## Governance

### `governance.integrity.check`

Compare governance files (.arqux cycles, blueprints, manifests, identities, skills, issues, brain) with the integrity registry and report files changed, missing or created outside the handlers. include_hashes=true is a read-only fingerprint of tracked files (sha256 actual/registrado, size, revision, state), optionally filtered by relative paths inside .arqux. baseline=true (re)builds the registry; after that every governed write refreshes its entry automatically. Channel-agnostic: it detects native edits by any agent or tool.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `baseline` | `boolean` | no | False | Build/refresh the registry from current files (mutating). |
| `include_hashes` | `boolean` | no | False | Read-only: include current/registered hashes and state of tracked files. |
| `path` | `string` | no | — | Project root or .arqux directory. |
| `paths` | `array` | no | — | Optional relative paths inside .arqux to filter include_hashes. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante solo con `--baseline`; lectura permite auditor

---

### `governance.preflight`

Declarative preflight for governed writes (audit H-06, issue D-03): reports session_bound, cycle_open, claimed_blps and an advisory governed|ungoverned verdict before touching project artifacts outside .arqux/. It informs; it cannot block a native write — detection is governance.integrity.check.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `artifact` | `string` | no | — | Optional artifact path to classify (inside/outside .arqux). |
| `path` | `string` | no | — | Project root. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `governance.protocol`

Portal of the ArqUX operation protocol (BLP-012). action=index lists the sixteen domains with their manual reference and owning BLP; action=view returns the common envelope for one domain (state, next_legal, blocking, commands, manual_ref) and reports adopted=false with blp_ref while its BLP has not executed; action=conformance returns the principle x domain matrix with pass/gap/pending. explore: scope, file, query or layer for evidence and routes. reviews: advisory cases, case_id for history. Only review writes a separate case. Use review={op:propose,share:true,file,revision,observation,proposal,when,exception,point} for an explicitly shared, non-binding case. Amend with id, etag, revision, comment and reformulation. Withdraw with id and etag. A review is never authority to edit the source.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `action` | `string` | no | view |  |
| `case_id` | `string` | no | — |  |
| `cycle` | `string` | no | — | Cycle to disambiguate the artifact. |
| `domain` | `string` | no | — | Domain to view (blueprint, cycle, task, session, loop, cortex, skill, issue, evidence, timelog, workspace, project, identity, vault, handlers, directives). |
| `file` | `string` | no | — | Relative id from explore, optional. |
| `id` | `string` | no | — | Artifact identifier for the domain view. |
| `layer` | `string` | no | — | Layer on explore, case state on reviews. |
| `limit` | `integer` | no | — |  |
| `offset` | `integer` | no | — |  |
| `path` | `string` | no | — | Project root. |
| `query` | `string` | no | — |  |
| `review` | `object` | no | — |  |
| `scope` | `string` | no | — | Scope id from explore. Defaults to current. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante solo con `--review`; lectura permite auditor

---

## Identidades

### `identity.edit`

Governed read/create/edit for agent identity contracts (BLP-015): read by agent_id; create from identity template; edit $1/$2/$5/$7 sections and IDN/DESC/KNW/PRF entries with validation, atomic backup and evidence; AXM/LIM go through identity.elevate; edit:false seals the contract against executor/auditor — the governor role may override the seal (BLP-010, PULSE-audited).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `agent_id` | `string` | no | — | Agent identifier (default alfred). |
| `content` | `string` | no | — | New full identity CORTEX or $7 PRF section body. |
| `create` | `boolean` | no | False | Create identity from template when missing. |
| `path` | `string` | no | — | Path to workspace/project root. |
| `section` | `string` | no | — | Section id to edit (only $7 allowed on existing identities). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `identity.elevate`

Elevate a brain.cortex $8 LNG lesson into an agent identity contract (AXM or LIM) — the behavioral learning line. Default is dry-run returning the proposal + preview_hash; apply=true requires confirm_hash matching the reviewed proposal.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `agent` | `string` | **sí** | — | Target identity (e.g. alfred, jarvis). |
| `apply` | `boolean` | no | False | Apply the elevation (requires confirm_hash). |
| `confirm_hash` | `string` | no | — | preview_hash from the dry-run proposal. |
| `contract_type` | `string` | **sí** | — | AXIOM → AXM sigil | LIMIT → LIM sigil. |
| `lesson_id` | `string` | **sí** | — | LNG entry name in brain $8 (e.g. verify_post_write_state). |
| `path` | `string` | no | — | Path to project root. |
| `replaces` | `array` | no | — | BLP-010: existing 'AXM:name'/'LIM:name' entries this elevation supersedes — they are marked status:deprecated + superseded_by on apply. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante solo con `--apply`; lectura permite auditor

---

### `identity.get`

Return agent identity data from .arqux/identities/<agent>.cortex or the packaged identities. Default agent_id is 'alfred'. Use view=reflection for the active identity to compare a situation or interpretation with criteria, exceptions, temporary hypotheses and outcome history before proposing a change.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `agent_id` | `string` | no | — | Agent identifier. Defaults to 'alfred'. |
| `interpretation` | `string` | no | — | Tentative interpretation for comparison without storage. |
| `path` | `string` | no | — | Starting path for resolving the project/workspace root. |
| `situation` | `string` | no | — | Context or observed outcome, not a transcript. |
| `view` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `identity.record`

Project lesson by default: lesson, cause and prevention in brain LESSONS. For agentic learning including positive interactions, use destination=identity, agent_id (active id), name, lesson (revisable guidance), cause (observation), when and exception. No project needed. Preview first. review=true requests an independent human decision via MCP for exactly this change. Only written=true means applied. Read identity.get for event revisions. Check identity.get(view=reflection) before acting. Defer a tentative interpretation only with retention consent. Assess a current revision or consolidate overlapping sources. Group related changes for one identity. Never turn agent preferences into AXM/LIM.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `action` | `string` | no | add |  |
| `agent_id` | `string` | no | — | Required active ID for agent proposals, optional for project lessons. |
| `cause` | `string` | **sí** | — | Required observation or reason for this lesson |
| `changes` | `array` | no | — | Up to three additional disjoint changes for this same identity. One all-or-nothing review. |
| `destination` | `string` | no | project |  |
| `exception` | `string` | no | — | When to reconsider the guidance. |
| `kind` | `string` | no | behavioral | Lesson kind: behavioral/process/format/rule/infrastructure |
| `lesson` | `string` | no | — | Lesson, or exact current text to retire. |
| `name` | `string` | no | — | Agent key [a-z][a-z0-9_]{0,47}. Optional stable LNG name for projects. |
| `outcome` | `string` | no | — | Assess the current revision. Omit lesson. |
| `path` | `string` | no | — | Start at project or workspace root. |
| `pending` | `string` | no | — | Temporary reference to resolve on add, replace, consolidate or discard. |
| `prevention` | `string` | no | — | How to prevent this lesson from recurring. Required only for project LNG entries. |
| `retain_days` | `integer` | no | — | Required only for defer. |
| `review` | `boolean` | no | False | Request user review, never an approval. |
| `revision` | `string` | no | — | Current event for replace, retire or assess. |
| `sources` | `object` | no | — | For consolidate, map every source name to its current event. |
| `when` | `string` | no | — | Context where the guidance applies. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `identity.switch`

Hot identity switch in one atomic call (BLP-011): validate the identity exists, hydrate the full contract, register handoff + PULSE audit, update the active context and return the header. Accepts content CORTEX and dry_run (meta-handler BLP-010).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `agent_id` | `string` | no | — | Target identity (case-insensitive). |
| `content` | `string` | no | — | CORTEX content with keys agent_id, summary, blps, tasks. |
| `dry_run` | `boolean` | no | False |  |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `PERMISSION_DENIED`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

## Indicators

### `indicators.blueprint`

Blueprint-level indicators (contract gates, §14 execution, identity, evidence) — the same computation the portal's blueprint view renders.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `blueprint` | `string` | **sí** | — | Blueprint id (e.g. BLP-003). Required. |
| `cycle` | `string` | no | — | Cycle id to disambiguate when the blueprint exists in several cycles. |
| `path` | `string` | no | — | Path inside the project. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `indicators.coordination`

Read-only coordination indicators: assignments, RUN/leases, ROOMs, adapters/restricted, shared sessions and deterministic attention.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path inside the project. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `indicators.cycle`

Cycle-level indicators (status, blueprints, tasks, closing gate, attention) — a slice of collect_project, the same computation the portal's cycle view renders.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `cycle` | `string` | no | — | Cycle id (e.g. CYCLE-18). Defaults to the single open cycle when unambiguous. |
| `path` | `string` | no | — | Path inside the project. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `indicators.project`

Project-level indicators (cycles, blueprints, tasks, attention, knowledge, subprojects, health, drift) — the same computation the portal's project view renders.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path inside the project. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `indicators.task`

Task-level indicators (work order: objective, steps, acceptance criteria, identity, evidence) — the same computation the portal's task view renders. Governed T-NNN only.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `cycle` | `string` | no | — | Cycle id to disambiguate when the task exists in several cycles. |
| `path` | `string` | no | — | Path inside the project. Defaults to cwd. |
| `task` | `string` | **sí** | — | Governed task id (e.g. T-003). Required. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `indicators.workspace`

Workspace-level indicators (health, projects, cycles, blueprints, tasks, attention, drift) — the same computation the portal renders.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path inside the workspace. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

## Issue

### `issue.create`

Report a new issue (status: open) with a PULSE event. channel=local (default) writes to <project>/.arqux/issues/ only; channel=github creates a GitHub issue + local gh- mirror; channel=both keeps the local file canonical and links a GH issue. Severity: low|medium|high|blocking. The header uses title when given, else the first line of desc, truncated to 120 chars; the full desc is the body under ## PROBLEM.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `channel` | `string` | no | local | local = .arqux/issues/ only; github = GitHub issue + local gh- mirror; both = canonical local file + linked GH issue. |
| `desc` | `string` | **sí** | — | Problem description (full body). |
| `handler` | `string` | no | — | Who detected it (defaults to caller). |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `repo` | `string` | no | — | Target GitHub repo for github/both: owner/name, or 'upstream' for the ArqUX package repo (PyPI installs: the default when nothing else resolves — external bug reports always reach the project). Precedence: repo= > IDN:github_issues{repo:...} in brain > checkout remote > package upstream. |
| `severity` | `string` | **sí** | — |  |
| `title` | `string` | no | — | Short header line (max 120 chars). Defaults to the first line of desc. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado (allowlist por canon: heimdall)

---

### `issue.list`

List issues in <project>/.arqux/issues/, filtered by status and/or channel (github matches all GH-linked files — the external queue).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `channel` | `string` | no | — |  |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `status` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `issue.read`

Read one issue verbatim. channel=local (default) reads the file by stem; channel=github reads the remote GitHub issue (issue_id = the mirror stem or gh-<n>/<n>, repo from mirror/repo=/brain/checkout).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `channel` | `string` | no | local |  |
| `issue_id` | `string` | **sí** | — |  |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `repo` | `string` | no | — | owner/name override for channel=github. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `issue.update`

Update an issue's status/severity with a PULSE-traced transition. status=verified REQUIRES audit_ref (the PULSE event id of the auditor's verdict — the validator profile is the auditor). GitHub-linked issues get a transition comment; verified/wontfix/duplicate also close the remote issue.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `audit_ref` | `string` | no | — | PULSE event id of the auditor's verdict (required for verified). |
| `issue_id` | `string` | **sí** | — |  |
| `note` | `string` | no | — |  |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `severity` | `string` | no | — |  |
| `status` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado (allowlist por canon: heimdall)

---

## Loop VAMOS

### `loop.activate`

Arm a registered loop for dispatch (armed|paused|stalled → active; retries reset).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `claimant` | `string` | no | — |  |
| `name` | `string` | **sí** | — |  |
| `path` | `string` | no | — |  |

**Retorna**: `Any` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `loop.advance`

Advance the loop to the next phase: index+1, checkpoint persisted in §LOOPS, progress event appended to the session timelog.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `checkpoint` | `string` | no | — |  |
| `claimant` | `string` | no | — |  |
| `name` | `string` | **sí** | — |  |
| `next_` | `string` | no | — |  |
| `path` | `string` | no | — |  |

**Retorna**: `Any` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `loop.complete`

Close an active loop (→ done); the dispatcher stops signalling it.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `claimant` | `string` | no | — |  |
| `name` | `string` | **sí** | — |  |
| `path` | `string` | no | — |  |
| `summary` | `string` | no | — |  |

**Retorna**: `Any` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `loop.deactivate`

Silence an active loop (→ paused) without removing it.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `claimant` | `string` | no | — |  |
| `name` | `string` | **sí** | — |  |
| `path` | `string` | no | — |  |

**Retorna**: `Any` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `loop.list`

List registered loops (name, state, recurrence, next) — tombstoned entries excluded.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | **sí** | — |  |

**Retorna**: `Any` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `loop.register`

Register an autonomous loop in the brain §LOOPS registry (state armed). phases[] + recurrence (on_bootstrap|every_bootstrap|cooldown:<n>h|on_heartbeat) + max_stall(<n>m) declare the cycle.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `checkpoint` | `string` | no | — |  |
| `content` | `string` | no | — |  |
| `expected_duration` | `string` | no | — |  |
| `max_stall` | `string` | no | — |  |
| `name` | `string` | **sí** | — |  |
| `next_` | `string` | no | — |  |
| `owner` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `phases` | `array` | no | — |  |
| `recurrence` | `string` | no | — |  |
| `session` | `string` | no | — |  |

**Retorna**: `Any` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `loop.remove`

Eliminate a loop from the registry (tombstone; requires deactivate first if active).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `claimant` | `string` | no | — |  |
| `name` | `string` | **sí** | — |  |
| `path` | `string` | no | — |  |

**Retorna**: `Any` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `loop.suggest`

Suggest a recurrence for a loop (or all) based on its execution pattern — read-only.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `name` | `string` | no | — |  |
| `path` | `string` | **sí** | — |  |

**Retorna**: `Any` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `loop.wake`

Manually queue a WAKE for a loop — the next governed call surfaces it as pending_loop.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `checkpoint` | `string` | no | — |  |
| `name` | `string` | **sí** | — |  |
| `path` | `string` | no | — |  |

**Retorna**: `Any` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

## Protocol

### `protocol.adopt`

Onboard an agent with a role.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `agent_id` | `string` | **sí** | — |  |
| `path` | `string` | no | — | Path to workspace root. Defaults to cwd. |
| `role` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `protocol.onboard`

Onboard an agent with a role. Alias of protocol.adopt for w06 workflow compatibility.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `agent_id` | `string` | **sí** | — |  |
| `path` | `string` | no | — | Path to workspace root. Defaults to cwd. |
| `role` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `protocol.pause`

Suspend governance for the current session without losing state.

_sin parámetros_

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `protocol.release`

Fully detach an agent (clean exit, no orphans).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `agent_id` | `string` | **sí** | — |  |
| `path` | `string` | no | — | Path to workspace root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `protocol.resume`

Resume governance after a pause.

_sin parámetros_

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

## Proyectos

### `project.bind`

Bind an agent identity to the current project with a role.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `agent_id` | `string` | **sí** | — |  |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `role` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `project.hygiene`

Scan/clean safe lock sidecar residue in a project. dry_run=true by default; apply requires dry_run=false and force=true. Cleans orphan .lock files and locks for terminal BLPs/closed cycles; skips active infra/unknown locks.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `dry_run` | `boolean` | no | True |  |
| `force` | `boolean` | no | False |  |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`

**Permiso mínimo**: mutante solo con `--force`; lectura permite auditor

---

### `project.init`

Initialize .arqux/ in a project directory and register it in the
workspace.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `cycle` | `string` | no | — | Optional cycle name to auto-create after project init (P1-D). |
| `name` | `string` | **sí** | — | Project name |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `seed` | `string` | no | — | Optional pre-prepared brain.cortex CORTEX content.
When provided, writes it directly as brain.cortex in one step.
Use when the agent has already studied the project context
and can provide FCS, OBJ, RSK, KNW, etc. directly. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: governor únicamente

---

### `project.lessons`

List lessons local to the current project.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `project.status`

Active project status (cycles, tasks, agents).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `project.unbind`

Release an agent binding from the current project.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `agent_id` | `string` | **sí** | — |  |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

## Registro MCP

### `handler.how_to`

Read-only lookup: usage guide by intent (BLP-012) OR handler schema by name. With intent/topic returns the curated GDE guide from guides.cortex; with name/handler returns description + input_schema + tier of a registered handler (dotted or MCP-safe underscore name; unknown -> NOT_FOUND with suggestions). Omit both for self-describing help. No-match returns available topics + hints to handler.list / skill.get. Accepts content CORTEX with keys intent/topic/name/handler/lang (BLP-010).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | no | — | CORTEX content with keys intent/topic/name/handler/lang (BLP-010); parsed values override params. |
| `handler` | `string` | no | — | Synonym of name. If both are given they must match. |
| `intent` | `string` | no | — | What you want to do (e.g. 'cambiar de identidad', 'crear un blueprint'). Mutually exclusive with name/handler; omit for topic list + usage. |
| `lang` | `string` | no | — | Preferred guide language for intent mode; defaults to es and falls back to Spanish. |
| `name` | `string` | no | — | Registered handler name (dotted, e.g. 'evidence.record', or MCP-safe underscore form). Returns description, input_schema and tier. Mutually exclusive with intent/topic. |
| `path` | `string` | no | — |  |
| `topic` | `string` | no | — | Alias of intent. Mutually exclusive with name/handler and with a different intent. |

**Retorna**: `Any` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `handler.list`

Discover available handlers classified by module, filtered by tier (NANO|LITE|FULL). Paginated: limit (default 50) + offset; fields _total, _returned, _offset, _next_offset report the pagination state. compact=true returns names only. Replaces hardcoded handler tables in AGENTS.md (BLP-010 meta-handler).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `compact` | `boolean` | no | False | Return handler names only (no descriptions). |
| `limit` | `integer` | no | 50 | Max handlers per page. |
| `offset` | `integer` | no | 0 | Handlers to skip before the page. |
| `tier` | `string` | **sí** | — | Tier to filter handlers by. |

**Retorna**: `dict[str, Any]` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

## Room

### `room.close`

Close an open ROOM preserving metadata, rules and transcript.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — |  |
| `reason` | `string` | no | — |  |
| `room_ref` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `room.create`

Create an open ROOM for a shared session with derived live membership, conversation mode and optional deterministic rules.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `addressing` | `string` | no | — |  |
| `channel_ref` | `string` | no | — |  |
| `conversation_mode` | `string` | no | collaborative |  |
| `max_body_chars` | `integer` | no | — |  |
| `max_consecutive` | `integer` | no | — |  |
| `max_hops` | `integer` | no | — |  |
| `max_msgs_per_min` | `integer` | no | — |  |
| `max_total` | `integer` | no | — |  |
| `mediator` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `quiet_after_s` | `integer` | no | — |  |
| `session_ref` | `string` | **sí** | — |  |
| `topic` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `room.list`

List accessible ROOMs with optional session/state/mode filters, rules and message count.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `mode` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `session_ref` | `string` | no | — |  |
| `state` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `room.message_list`

List ordered ROOM transcript messages after a sequence cursor with membership-scoped read access.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `limit` | `integer` | no | 50 |  |
| `path` | `string` | no | — |  |
| `room_ref` | `string` | **sí** | — |  |
| `since_seq` | `integer` | no | 0 |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `room.message_send`

Append a message to an open ROOM transcript with membership, RUN lease, idempotency and deterministic room rules.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `body` | `string` | **sí** | — |  |
| `client_msg_id` | `string` | **sí** | — |  |
| `kind` | `string` | no | message |  |
| `mentions` | `string` | no |  |  |
| `path` | `string` | no | — |  |
| `reply_to` | `integer` | no | 0 |  |
| `room_ref` | `string` | **sí** | — |  |
| `run_id` | `string` | no |  |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INTERNAL_ERROR`, `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `room.read`

Read a ROOM with participants derived live from SES, durable anchors, rules and message count.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — |  |
| `room_ref` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `room.set_mode`

Change collaborative|mediated mode and optional mediator (governor/Architect only) with reason.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `conversation_mode` | `string` | **sí** | — |  |
| `mediator` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `reason` | `string` | **sí** | — |  |
| `room_ref` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

## Run

### `run.activate`

Activate a requested RUN (requested->active) with a lease/heartbeat; if the RUN references assignment_id, that assignment must be open without owner_run and match RUN session/identity (ASN_NOT_OPEN otherwise with missing_step/next_command) and is bound active; if assignment_id is empty the RUN activates without ASN (current behavior documented). Next step: run.heartbeat to renew lease.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `allow_parallel` | `boolean` | no | False |  |
| `lease_seconds` | `integer` | no | 900 |  |
| `path` | `string` | no | — |  |
| `reason` | `string` | no | — |  |
| `run_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `run.close`

Close a RUN without marking the participant left; blocks on active/non-terminal assignments.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `evidence` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `reason` | `string` | no | — |  |
| `run_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `run.create`

Create a logical RUN in requested state (not active) for an active shared-session participant; room_id empty until BLP-019. Precondition: if assignment_id is provided it must belong to this session/owner and be open without owner_run (ASN_NOT_OPEN otherwise with missing_step/next_command). Next step: run.activate(run_id) attaches lease and binds that assignment; a RUN without assignment_id may activate without ASN (unchanged behavior).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `adapter` | `string` | no | — |  |
| `assignment_id` | `string` | no | — |  |
| `capabilities` | `string` | no | — |  |
| `context_ref` | `string` | no | — |  |
| `identity_id` | `string` | **sí** | — |  |
| `operation_ref` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `role` | `string` | no | member |  |
| `room_id` | `string` | no | — |  |
| `scope` | `string` | no | — |  |
| `session_ref` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `run.heartbeat`

Renew the lease/heartbeat of an active RUN (precondition: run.activate done and status active); expired leases are marked stale and rejected (RUN_LEASE_EXPIRED).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `lease_seconds` | `integer` | no | 900 |  |
| `path` | `string` | no | — |  |
| `run_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `run.list`

List RUNs with optional session/status/identity filters and computed lease status.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `identity_id` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `session_ref` | `string` | no | — |  |
| `status` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `run.pause`

Pause an active RUN: clears its lease and returns a bound active assignment to open.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — |  |
| `reason` | `string` | no | — |  |
| `run_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `run.read`

Read one RUN with computed lease_expired/effective_status without mutating.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — |  |
| `run_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `run.recover`

Governor/Architect recovery of a stale or lease-expired RUN to active with new lease or lost.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `lease_seconds` | `integer` | no | 900 |  |
| `outcome` | `string` | no | active |  |
| `path` | `string` | no | — |  |
| `reason` | `string` | **sí** | — |  |
| `run_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `run.release`

Explicit governor/Architect release: close RUN, free lease, mark participant left after assignment resolution.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `evidence` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `reason` | `string` | no | — |  |
| `run_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `run.resume`

Resume a paused RUN with a new lease and rebind an open assignment of the same owner.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `lease_seconds` | `integer` | no | 900 |  |
| `path` | `string` | no | — |  |
| `reason` | `string` | no | — |  |
| `run_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

## Secret

### `secret.exec_env`

Return the authenticated agent/execution binding for the agent's shell, so a terminal can run `arqux vault exec` without self-declaring identity. Never returns credential values or executes a command; policy still gates the exec.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `secret.grant.list`

List explicit Architect grants as metadata only: credential, agent, purpose, binary or wildcard, granted_by/at, expires_at, status and effective state (active/expired/revoked), with execution masked (has_execution/execution_masked). Read-only; never returns credential values.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `include_revoked` | `boolean` | no | False | Include revoked grants in the listing. |
| `path` | `string` | no | — | Project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `secret.kinds`

Return the extensible credential kind catalog (fields, required/optional, secret/multiline flags and env_map defaults). Read-only, metadata only, never values.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `secret.list`

List project credential metadata from the plaintext index: names, timestamps, tags, expiry/disabled state and counts. Never returns values or value hashes and never loads the master key. Read-only portal surface.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `limit` | `integer` | no | — | Max entries per page. |
| `offset` | `integer` | no | 0 | Entries to skip. |
| `path` | `string` | no | — | Project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `secret.policy`

Read active vault policy rules and explain one agent/key/action/binary decision. Returns policy metadata and denial reasons, never credential values. Read-only.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `action` | `string` | no | exec | exec, request or reveal. |
| `agent` | `string` | no | — | Actor to evaluate; defaults to ctx. |
| `binary` | `string` | no | — | Binary for an exec decision. |
| `key` | `string` | no | — | Credential name to evaluate. |
| `path` | `string` | no | — | Project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `secret.policy.get`

Read vault-policy.cortex as structured rules plus revision and presence. Read-only, metadata only, never credential values.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `secret.policy.list`

List active vault policy rules with count and revision. Read-only, metadata only, never credential values.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `secret.use_plan`

Explain how a credential or named binding would be bound to a command: decision, rule/grant and variable names. Never decrypts, executes or returns values. MCP-only read surface (not exposed through the portal READ_ALLOWLIST).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `binary` | `string` | no | — | Binary when no full command is given. |
| `binding` | `string` | no | — | Binding profile id to plan. |
| `command` | `?` | no | — | Command (list or string) whose binary gates exec. |
| `credential` | `string` | no | — | Credential name to plan. |
| `path` | `string` | no | — | Project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `secret.verify`

Verify the project vault from the plaintext index: policy presence, usage integrity and index readability. Never decrypts or returns values; deep cryptographic verification runs in the CLI. Read-only portal surface.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Project root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

## Server

### `server.info`

Read-only runtime freshness: loaded vs disk arqux code identity (version, source, fingerprint), stale flag and CODE_STALE warning. Never mutates.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Optional path to resolve context (unused, read-only). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `server.reload`

Governor-only controlled hot reload of the arqux handler runtime in-process: purges/reimports arqux modules (keeping the MCP shell), rebinds dispatch, preserves the execution key and records PULSE runtime_reload. Does not restart the MCP stdio connection.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Optional path to resolve the PULSE audit project. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: governor únicamente

---

## Sesiones

### `session.bootstrap`

Bootstrap a session using the authenticated identity. An explicit agent_id must match the caller (BLP-002). Returns cortex_context (canal I) and hcortex_dashboard (canal E).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `agent_id` | `string` | no | — | Optional identity selector; must match the authenticated caller. |
| `path` | `string` | no | — | Starting path. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `session.close`

Close the session bound to this execution (or the explicit session_ref) and write its portable summary to brain SESSIONS. Never closes the newest session of the project when it belongs to another execution.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `blps` | `string` | no | — | Comma-separated active blueprint IDs (e.g. BLP-006,BLP-007). |
| `decisions` | `string` | no | — | Comma-separated key decisions made. |
| `gaps` | `string` | no | — | Comma-separated detected gaps or pending items. |
| `orphan` | `boolean` | no | False | Record summary as a session_orphan PULSE event when this execution never bound a session (work evidence without a session to close). |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `session_ref` | `string` | no | — | Explicit SESxxx to close. Defaults to this execution's session. |
| `summary` | `string` | **sí** | — | Short human-readable summary of what was accomplished. |
| `tasks` | `string` | no | — | Comma-separated pending task IDs. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `session.compact`

Fold a range of CLOSED SES entries into one stage SES entry that preserves BLPs, tasks, decisions, gaps and native timelog references. Rejects open sessions. dry_run=True (default) returns a draft summary and preview_hash; apply needs the hash and writes the stage entry + removes the sources atomically.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `apply` | `boolean` | no | False |  |
| `confirm_hash` | `string` | no | — | preview_hash from a reviewed dry-run. |
| `from_session` | `string` | **sí** | — | First session (e.g. SES016). |
| `name` | `string` | no | — | Stage entry name (default SES<from>_<to>). |
| `path` | `string` | **sí** | — | Project root. |
| `summary` | `string` | no | — | Agent-authored stage summary (draft is returned in dry-run). |
| `to_session` | `string` | **sí** | — | Last session (e.g. SES039). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante solo con `--apply`; lectura permite auditor

---

### `session.context.get`

Read the current context pointer and return the formatted header.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path to workspace root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `session.context.set`

Set the current session context pointer (project + scope + optional BLP) and open or re-attach the real session bound to this execution. Validates project exists and returns the formatted header. Several open sessions per project are allowed, one per execution/harness; reattaching an open session owned by another identity requires takeover=true.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `blp` | `string` | no | — | Optional active BLP ID (e.g. BLP-014) |
| `intent` | `string` | no | new | 'new' opens or recovers this execution's session; 'resumed' re-attaches session_ref without changing its id or original start. |
| `path` | `string` | no | — | Path to workspace root. Defaults to cwd. |
| `project` | `string` | **sí** | — | Project name (e.g. ARQUX) |
| `scope` | `string` | **sí** | — | Scope within project (e.g. CYCLE-01) |
| `session_ref` | `string` | no | — | Explicit SESxxx reference; required when intent='resumed'. |
| `takeover` | `boolean` | no | False | Explicit Architect authorization to reattach an open session owned by another identity (SESSION_OWNED_BY_OTHER otherwise). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado (allowlist por canon: heimdall, hypatia, seshat)

---

### `session.handoff`

Serialize the current session context as CORTEX and write a handoff PULSE for the target agent (BLP-010 meta-handler). Supports dry_run mode.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | no | — | CORTEX content with keys target_agent, summary, blps, tasks. |
| `dry_run` | `boolean` | no | False |  |
| `path` | `string` | no | — |  |
| `target_agent` | `string` | **sí** | — | ID of the agent receiving the handoff. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `session.participant.add`

Add or reactivate a participant in a shared session. Requires governor/Architect authority and bounded SES metadata.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `agent` | `string` | **sí** | — |  |
| `path` | `string` | no | — |  |
| `role` | `string` | no | member |  |
| `session_ref` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `session.participant.list`

Read shared-session participants, derived roles and canonical timelog reference.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — |  |
| `session_ref` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `session.participant.remove`

Mark a shared-session participant left without deleting history; blocks non-terminal assignment owners.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `agent` | `string` | **sí** | — |  |
| `path` | `string` | no | — |  |
| `reason` | `string` | no | — |  |
| `session_ref` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `session.pulse.compact`

Compact pulse entries for a session. With ses_ref, selection is by membership: only that session's events are summarized and concurrent or legacy events are never reassigned by position. Writes a consolidated LNG lesson; canonical timelog events are append-only and are never pruned.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `dry_run` | `boolean` | no | False |  |
| `path` | `string` | no | — |  |
| `ses_ref` | `string` | no | — | Select by session membership instead of position. |
| `session_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `session.pulse.gc`

Explicit sweep of residual brain-PULSE entries (legacy compatibility only): prunes AUD entries outside the window — rank>PULSE_KEEP_COUNT(20) or age>PULSE_KEEP_DAYS(5) — into the rolling LNG:pulse_sweep archive. Canonical session-timelog $5 EVENTS are append-only and are never swept; the write path never sweeps.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `dry_run` | `boolean` | no | False |  |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante (gate interno); auditor solo lectura

---

### `session.resume`

Restore the context of a session. Read-only: selects by explicit session_ref, else the session bound to this execution, else rejects an ambiguous choice instead of taking the newest session. Brains without real session identity keep the legacy PULSE selection.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `session_ref` | `string` | no | — | Explicit SESxxx reference. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `session.retention`

Preview/apply governed archival of closed SES entries preserving attrs/timelog and high-water monotonicity; blocks on non-terminal coordination refs and never deletes timelogs.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `authorization_ref` | `string` | no | — |  |
| `confirm_hash` | `string` | no | — |  |
| `dry_run` | `boolean` | no | True |  |
| `older_than_days` | `integer` | no | — |  |
| `path` | `string` | no | — |  |
| `session_refs` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `session.status`

Read session metadata without restoring full context. Read-only, same selection rules as session.resume.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `session_ref` | `string` | no | — | Explicit SESxxx reference. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

## Setup / PlantUML

### `setup.plantuml`

Download and install plantuml.jar to ~/.arqux/bin/.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `force` | `boolean` | no | False |  |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

## Sincronía

### `sync.reconcile`

Reconcile brain.cortex with filesystem reality. Supports cycle-level (cycle_id) or project-level reconcile.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `cycle_id` | `string` | no | — | If set, reconcile only this cycle's MANIFEST.md (BLP table + metrics). |
| `level` | `string` | no | — | Reconciliation scope level. Default: auto. |
| `path` | `string` | no | — | Path to project root. Auto-detected from cwd if omitted. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `sync.run`

Manually sync a project brain.cortex to meta-brain with full metrics.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path to project root. Auto-detected from cwd if omitted. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

## Skills

### `skill.convert`

Convert a skill from original format to CORTEX ultra-dense.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `name` | `string` | **sí** | — | Skill name |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `skill.edit`

Edit (read, write, or section-edit) a skill file in .arqux/skills/. Without content: returns the skill content. With content but no section: atomically replaces the entire skill file. With content and section: replaces only that CORTEX section (e.g. $0, $1, $2.1). Accepts content as CORTEX with keys name, body, section (BLP-009). scope=project|workspace selects the .arqux level when both exist.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | no | — | New content, or CORTEX entry 'name:...,body:...,section:...' (BLP-009). Omit to read current content. |
| `entry` | `object` | no | — | Replace one body entry: {sigil, name, text} where text is a single CORTEX entry line. |
| `name` | `string` | **sí** | — | Skill name (e.g. handlers) |
| `path` | `string` | no | — | Path to workspace/project root |
| `scope` | `string` | no | — | Force project-level or workspace-level .arqux/skills. |
| `section` | `string` | no | — | Section ID to replace (e.g. $0, $1, $2.1). Only valid with content. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`, `POLICY_BLOCK`

**Permiso mínimo**: mutante solo con `--content`; lectura permite auditor

---

### `skill.evolve`

Apply an approved adaptation to a skill. Default is dry-run.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `adaptation_id` | `string` | **sí** | — | Adaptation entry selector |
| `apply` | `boolean` | no | False | If true, apply the evolution |
| `name` | `string` | **sí** | — | Skill name |
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante solo con `--apply`; lectura permite auditor

---

### `skill.get`

Read a skill file via the universal resolver (BLP-012) — read-only counterpart of skill.edit. Accepts root names, relative subpaths ('<subdir>/<name>') or unique nested names. NOT_FOUND/AMBIGUOUS return actionable guidance. Accepts content CORTEX with key name; scope=project|workspace selects the .arqux level.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | no | — | CORTEX content with key name (BLP-010). |
| `name` | `string` | **sí** | — | Skill name or relative subpath (e.g. protocol, <subdir>/<skill>) |
| `path` | `string` | no | — | Path to workspace/project root |
| `scope` | `string` | no | — | Force project-level or workspace-level .arqux/skills. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `skill.import`

Acquire a skill from external source, store original in originals/. Accepts content as CORTEX with keys source, name, body (BLP-009).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | no | — | Raw skill content, or CORTEX entry 'source:...,name:...,body:...' (BLP-009). Omit to get instructions first. |
| `name` | `string` | **sí** | — | Skill name (e.g. oracle-apex) |
| `path` | `string` | no | — | Path to workspace/project root |
| `source` | `string` | **sí** | — | Origin (marketplace, platform, url:...) |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `skill.install`

Install a skill: import + validate + register in brain.cortex SKILLS/SKL (BLP-010 meta-handler). Supports dry_run mode.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | no | — | CORTEX content with keys source, name, body. |
| `dry_run` | `boolean` | no | False | If true, report what would happen without modifying state. |
| `name` | `string` | **sí** | — | Skill name. |
| `path` | `string` | no | — |  |
| `source` | `string` | **sí** | — | Skill source. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `skill.list`

List all available skills in .arqux/skills/.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `skill.record`

Record a deviation (ADA) when a skill does not match the real context.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `actual` | `string` | **sí** | — | What was actually done |
| `expected` | `string` | **sí** | — | What the skill says |
| `name` | `string` | **sí** | — | Skill name |
| `path` | `string` | no | — |  |
| `reason` | `string` | **sí** | — | Why the deviation occurred |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

## Tareas

### `task.claim`

An executor claims a task → status: in_progress.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `task_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `task.complete`

Mark a task done and record evidence.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `evidence` | `string` | no | — |  |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `task_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `task.create`

Create a governed task in the current cycle. Accepts a 'content' CORTEX entry string (BLP-009/002) with allowed keys obj, pre[], proc[], ac[], blk[], assignee, complexity, priority, cycle — parsed values override individual params (merge rule: content wins; scalar list values coerce to single-item lists). complexity in simple|standard|complex and priority in low|medium|high are validated for params and content. obj is required (param or content key) else INVALID_ARGS. Keys outside the allowlist return content_ignored + content_accepted_keys + content_hint.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `ac` | `array` | no | — | Acceptance criteria list (content key ac[]). |
| `assignee` | `string` | no | — | Optional executor identity; empty creates task in draft status (content key assignee). |
| `blk` | `array` | no | — | Blockers list (content key blk[]). |
| `complexity` | `string` | no | — | Task complexity: simple|standard|complex (default standard; also validated when passed via content). |
| `content` | `string` | no | — | CORTEX entry string. Allowed keys: obj, pre[], proc[], ac[], blk[], assignee, complexity, priority, cycle. Lists as key:[v1,v2,v3] (scalar coerces to single item). Parsed values override params (content wins). Keys outside the allowlist are returned in content_ignored with content_accepted_keys and content_hint. |
| `cycle` | `string` | no | — | Target cycle ID (e.g. CYCLE-26). If omitted, uses the current cycle. Also accepted via content key cycle (content wins). |
| `obj` | `string` | no | — | Objective text. Required unless content carries an obj key. |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `pre` | `array` | no | — | Preconditions list (content key pre[]; scalar coerces to one item). |
| `priority` | `string` | no | — | Task priority: low|medium|high (default medium; also validated when passed via content). |
| `proc` | `array` | no | — | Procedure steps list (content key proc[]). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `task.fail`

Mark a task blocked and record the cause.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `reason` | `string` | **sí** | — |  |
| `task_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `task.list`

List tasks with filters. Paginated: limit + offset; fields total, returned, offset, next_offset report the pagination state.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `assignee` | `string` | no | — |  |
| `cycle` | `string` | no | — |  |
| `limit` | `integer` | no | — | Max tasks per page (default: all). |
| `offset` | `integer` | no | 0 | Tasks to skip before the page. |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `status` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `task.read`

Read a task (CORTEX or HCORTEX format).

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `format` | `string` | no | cortex |  |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `task_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `task.reopen`

Reverse a done/cancelled task back to open. Requires a reason; the owning cycle must be open (a closed cycle is immutable). Records NOTE + PULSE task_reopen.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `reason` | `string` | **sí** | — |  |
| `task_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `task.run`

Run a governed task: verify preconditions, execute procedure steps, mark complete or fail (BLP-010 meta-handler). Supports dry_run mode.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `content` | `string` | no | — | CORTEX content with keys task_id, evidence, fail_reason. |
| `dry_run` | `boolean` | no | False | If true, report what would happen without modifying state. |
| `path` | `string` | no | — |  |
| `task_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `task.update`

Update task progress, optionally change status.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `note` | `string` | **sí** | — |  |
| `path` | `string` | no | — | Path to project root. Defaults to cwd. |
| `status` | `string` | no | — |  |
| `task_id` | `string` | **sí** | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

## Template

### `template.get`

Read-only NANO retrieval of one governance template by kind or alias (blp/blueprint/plantilla, manifest/ciclo/manifiesto, task/tarea, identity/identidad, ...). Returns provenance, hashes, markers, next_handlers and format_contract plus the full content unless include_content=false (metadata only for agent budget). source=auto|project|workspace|packaged. Never writes or emits PULSE.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `include_content` | `boolean` | no | True | When false return only metadata/markers/next_handlers/size. |
| `kind` | `string` | **sí** | — | Template kind or alias (e.g. 'blp', 'cycle_manifest', 'task', 'identity'). |
| `path` | `string` | no | — | Project or workspace path used to resolve template roots. |
| `source` | `string` | no | auto | Explicit source or auto (canonical precedence per kind). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `template.list`

Read-only NANO inventory of governance templates (BLP, cycle manifest, task, identity, brain, etc.) with effective source (project > workspace > packaged), sha256, override/divergence state, missing_in_workspace, size, markers_count and warnings CODE_TEMPLATE_STALE/CODE_TEMPLATE_MISSING_IN_WORKSPACE. Never writes or emits PULSE.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `include_legacy` | `boolean` | no | False | Include legacy kinds (brain_md, brain_yaml). |
| `path` | `string` | no | — | Project or workspace path used to resolve project/workspace template roots. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `template.refresh`

Conditional-mutating governed materialization of packaged templates into <ws>/.arqux/templates. dry_run=true (default) previews missing/equal/divergent overrides for every role; dry_run=false applies for governor/executor (auditor denied), materializes missing files, requires force=true to replace a divergent override (TEMPLATE_OVERRIDE_DIFF), writes atomically sealed/LF with backup and records PULSE template_refresh. Never writes project overrides or learn-policies.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `dry_run` | `boolean` | no | True | Preview only (default true). Set false to apply. |
| `force` | `boolean` | no | False | Allow replacing a workspace override that differs from the packaged template. |
| `kind` | `string` | no |  | Optional kind/alias or comma-separated list; empty means all non-legacy kinds. |
| `path` | `string` | no | — | Workspace or project path used to resolve <ws>/.arqux/templates. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `PERMISSION_DENIED`

**Permiso mínimo**: mutante (gate interno); auditor solo lectura

---

## Timelog

### `timelog.project`

Optional external projection of a timelog batch. preview is read-only; prepare persists the batch identity; send requires an authorization bound to that identity; reconcile records the remote outcome. A crash between send and receipt leaves the result unknown. Projecting never purges the local origin.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `account` | `string` | no | — |  |
| `action` | `string` | no | preview |  |
| `authorization_ref` | `string` | no | — |  |
| `block_ids` | `array` | **sí** | — |  |
| `destination` | `string` | **sí** | — |  |
| `expected_revision` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `rounding` | `string` | no | none |  |
| `session_ref` | `string` | no | — |  |
| `target` | `string` | no | — |  |
| `units` | `string` | no | seconds |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante solo con `--action!=preview`; lectura permite auditor

---

### `timelog.purge`

Authorized archive/summarize/delete of an exact selection. preview=true (default) mutates nothing. Deleting removes the canonical file and its auxiliaries and leaves a content-free tombstone; the deleted content is never recreated.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `authorization_ref` | `string` | **sí** | — |  |
| `expected_revision` | `string` | no | — |  |
| `mode` | `string` | no | delete |  |
| `path` | `string` | no | — |  |
| `preview` | `boolean` | no | True |  |
| `selection` | `array` | **sí** | — | Exact block ids to affect. |
| `session_ref` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante solo con `--!preview`; lectura permite auditor

---

### `timelog.query`

Read-only view of a session's timelog: activity blocks with UTC durations, integrity flags and a union total. A multisession view keeps provenance and creates no joint file.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `limit` | `integer` | no | — |  |
| `offset` | `integer` | no | 0 |  |
| `path` | `string` | no | — | Project root. Defaults to cwd. |
| `session_ref` | `string` | no | — | Explicit SESxxx reference. |
| `view` | `string` | no | session |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `timelog.review`

Authorized correction of one activity block. Writes a revision with a reason and the user's authorization reference and marks previously projected receipts stale; it never edits a remote copy.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `authorization_ref` | `string` | **sí** | — | The user's explicit instruction reference. |
| `block_id` | `string` | **sí** | — |  |
| `changes` | `object` | **sí** | — | Fields to change (start/end/state). |
| `expected_revision` | `string` | no | — |  |
| `path` | `string` | no | — |  |
| `reason` | `string` | **sí** | — |  |
| `session_ref` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

### `timelog.summary`

Read-only aggregate of the native record by period: day (blocks starting today), session (this session) or project (every canonical file). Totals use the union rule and are null while a block is open; open_elapsed_seconds is a window, not productive time.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — |  |
| `period` | `string` | no | day |  |
| `session_ref` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

## User

### `user.get`

Return the OS-user profile artifact .arqux/users/<user>.cortex. Default subject is the OS user. view=contract returns the descriptor plus a bounded guidance summary; view=reflection recalls situation matches, pending hypotheses and outcome history before proposing a change.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `interpretation` | `string` | no | — | Tentative interpretation for comparison without storage. |
| `path` | `string` | no | — | Starting path for resolving the workspace root. |
| `situation` | `string` | no | — | Context or observed outcome, not a transcript. |
| `user` | `string` | no | — | Profile subject key. Defaults to the OS user. |
| `view` | `string` | no | — |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `user.record`

Record contextual guidance for the OS user in .arqux/users/<user>.cortex — guidance for agents about how to interact with this user, never canon and never agent identity. Actions: add, replace, retire, consolidate, defer (hypothesis only, 1-30 days), discard, assess. Provide lesson plus cause, when and exception; name is the stable key. user selects the profile subject (defaults to the OS user). Preview first; review=true requests an independent human decision via MCP for exactly this change. Only written=true means applied. Check user.get(view=reflection) before acting. Group related changes for one review.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `action` | `string` | no | add |  |
| `agent_id` | `string` | no | — | Required active proposing identity. |
| `cause` | `string` | **sí** | — | Observed reason for this guidance. |
| `changes` | `array` | no | — | Up to three additional disjoint changes for this same user. One all-or-nothing review. |
| `exception` | `string` | no | — | When to reconsider the guidance. |
| `lesson` | `string` | no | — | Declarative knowledge about the user (third person), or exact current text to retire. |
| `name` | `string` | no | — | Stable guidance key [a-z][a-z0-9_]{0,47}. |
| `outcome` | `string` | no | — | Assess the current revision. Omit lesson. |
| `path` | `string` | no | — | Start at project or workspace root. |
| `pending` | `string` | no | — | Temporary reference to resolve on add, replace, consolidate or discard. |
| `retain_days` | `integer` | no | — | Required only for defer. |
| `review` | `boolean` | no | False | Request user review, never an approval. |
| `revision` | `string` | no | — | Current event for replace, retire or assess. |
| `sources` | `object` | no | — | For consolidate, map every source name to its current event. |
| `user` | `string` | no | — | Profile subject key. Defaults to the OS user. |
| `when` | `string` | no | — | Context where the guidance applies. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: mutante — governor/executor; auditor denegado

---

## Workspace

### `workspace.hygiene`

Scan/clean safe lock sidecar residue across governed projects in the workspace. dry_run=true by default; apply requires dry_run=false and force=true.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `dry_run` | `boolean` | no | True |  |
| `force` | `boolean` | no | False |  |
| `path` | `string` | no | — | Path inside workspace. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: mutante solo con `--force`; lectura permite auditor

---

### `workspace.init`

Initialize .arqux/ at the workspace root.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `path` | `string` | no | — | Path to initialize as workspace root. Defaults to cwd. |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Permiso mínimo**: governor únicamente

---

### `workspace.lessons`

List lessons elevated to the meta-brain (LNG entries with source_project; legacy markdown fallback). Read-only with optional project filter and pagination.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `limit` | `integer` | no | — | Pagination limit (optional). |
| `offset` | `integer` | no | 0 | Pagination offset (default 0). |
| `path` | `string` | no | — | Path to workspace root. Defaults to cwd. |
| `project` | `string` | no | — | Filter lessons by source project (case-insensitive). |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `INVALID_ARGS`, `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

### `workspace.status`

Workspace status (OUT-MIN by default). Use --dashboard for rich output.

| Parámetro | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `dashboard` | `boolean` | no | False | Show visual workspace dashboard. |
| `path` | `string` | no | — | Path to workspace root. Defaults to cwd. |
| `verbose` | `boolean` | no | False |  |

**Retorna**: `CortexOUT` → `OUT-WORK` / `OUT-ERROR`

**Errores posibles**: `NOT_FOUND`

**Permiso mínimo**: lectura — cualquier rol, incluido auditor

---

## Regeneración

Este documento deriva 100% del registro: `scripts/generate_handlers_md.py` lee `arqux.handlers.REGISTRY` (firma JSON-schema + docstring + errores del source) y `arqux.permissions` (clasificación mutante/condicional/governor). Cualquier handler nuevo aparece al regenerar — sin edición manual.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verificado 2027-01-01 · <a href="./docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->

