---
doc_type: explanation
status: informative
version: 1.0.0.post3
verified: 2026-11-23
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Explicación · Informativo · ArqUX 1.0.0</sub></p>
<!-- /DOC-BRAND -->

# Handler aliases and overlaps (ADR)

Decision on handler pairs that overlap or alias each other. Verified by
`tests/test_guide_coverage.py` and the `pares_handlers` GDE
(`handler.how_to(intent='pairs')`).

## True aliases (same handler)

| Pair | Canonical | The other is |
|---|---|---|
| `protocol.adopt` / `protocol.onboard` | `protocol.adopt` | a literal alias (same function); `onboard` kept for w06 compatibility |

## Distinct pairs (same verb, different scope)

These are NOT aliases: confusing them yields incomplete reads.

| Pair | Distinction |
|---|---|
| `session.context.get` / `session.status` | `context.get` reads the current context POINTER (project/scope/BLP + header); `session.status` reads SESSION metadata (by `session_ref`). Pointer ≠ session. |
| `project.status` / `workspace.status` | `project.status` covers ONE project (cycles, tasks, agents); `workspace.status` the container (projects, governor, skills). |
| `evidence.list` / `evidence.read` | `list` is a paginated filtered query (task_id, cycle, since); `read` returns ONE event by id. `list` for timelines, `read` for the citable detail. |
| `task.list` / `task.read` | `list` enumerates tasks (cycle/status/assignee filters); `read` returns the full artifact (CORTEX or HCORTEX). |
| `blueprint.read` / `blueprint.list` | `read` the full BLP; `list` the paginated BLP page with filters. |
| `blueprint.create` / `blueprint.synthesize` | `create` makes a draft BLP from `BLP_TEMPLATE.md`; `synthesize` creates-or-finds and returns the NEXT pending section (guide mode, written via `blueprint.update`). Write sections with synthesize+update, never create+manual edit. |

## Usage rule

1. When a documented alias exists, use the canonical name in new artifacts.
2. list/read pairs follow the same convention across ALL modules: `list` queries, `read` fetches one.
3. An undocumented alias is a defect: report it via `issue.create`.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0 · verificado 2026-11-23 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
