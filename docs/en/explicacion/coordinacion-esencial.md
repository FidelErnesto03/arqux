---
doc_type: explanation
status: informative
version: 1.0.2
verified: 2026-12-24
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Explanation · Informative · ArqUX 1.0.2</sub></p>
<!-- /DOC-BRAND -->

# Essential coordination: simple session, timelog and evidence

ArqUX coordinates one person's work with agents **from day one**, without opening
rooms, hiring a service or configuring extra orchestration. The native unit is the
`SES` session: it holds identity, activity, decisions and verifiable evidence in
governed local files. Work rooms (`ROOM`, `RUN`, assignments and workers) are an
**additional, optional extension** built on that same foundation, never a
requirement for coordination.

## What ArqUX does in every session, from day one

| Element | Real handler or command | What it guarantees |
|---|---|---|
| `SES` session | `session.status`, `session.resume`, `session.close` | One active session reference per execution, with verifiable state, governed resumption and closure; closing never erases history. |
| Native timelog | `SESxxx_*.cortex` with `TLG/ACT/RCV/PRJ` blocks; `timelog.query` | A single canonical file per session, written by handlers: `TLG` identity, `ACT` intervals, `RCV` receipts and `PRJ` projections. Activity and time queries without an external stopwatch or database. |
| Agent identity | `identity.get` | The behavioral contract and role are resolved from the active session; transport identity is only a declared fallback. No impersonation and no authority taken from a flag. |
| Cycle, blueprint and task | `cycle.read`, `blueprint.read`, `task.read` | Work is framed by a cycle objective, a blueprint with verifiable criteria and tasks carrying concrete evidence before completion. |
| Working memory | `cortex.checkpoint` / `WRK:current` | Persists working state to `brain.cortex` at the end of each turn so work resumes exactly where it stopped, across sessions and agents. |
| Verifiable evidence | `evidence.list`, `evidence.read` via MCP; `arqux evidence export` via CLI; `seal_sha256` | Query and read evidence events through MCP handlers; for an exportable bundle use `arqux evidence export --out bundle.cortex` on the command line, **not an MCP handler**. The command requires `--out`; when `visibility:private` fields exist it also requires `--redact-private` or `--allow-raw` (mutually exclusive) and blocks export without one of them. The `seal_sha256` seal checks the integrity of the sealed bundle. |
| Retention | `session.retention` (`preview` by default) | Selects only `closed` sessions and previews what would be archived before applying; the timelog stays intact and resolvable, with no automatic pruning. |

Evidence export is a gated CLI action, not an unconditional operation and not a
handler MCP. It is never offered as a free action inside a read-only view.

## How to check it in five minutes

1. **Resume or start your session**: `session.status` shows the active reference,
   the agent and the timelog file; if no session is open, `session.resume`
   resumes the current session under its corresponding identity.
2. **Read the recorded activity**: `timelog.query` returns the `TLG`, `ACT`,
   `RCV` and `PRJ` blocks for that session, with start, end and state.
3. **Inspect evidence**: `evidence.list` enumerates verifiable events and
   `evidence.read` opens one by its identifier.
4. **If you need an exportable bundle**, run
   `arqux evidence export --out bundle.cortex` in a terminal. If the bundle
   contains `visibility:private` fields, choose `--redact-private` (strip them)
   or `--allow-raw` (include them verbatim for audit); the two options are
   mutually exclusive and the command blocks without either one.
5. **Close the session** with `session.close` when the work is done; to review
   archival of older sessions use `session.retention` in `preview` mode.

After closure the timelog `SESxxx_*.cortex`, the evidence events, `brain.cortex`
with `WRK:current` and the governance anchors remain intact. Closing a session
does not delete or rewrite activity: it only marks the end of the session.

## When to add a work room

**Golden rule: if the simple session already solves the goal, do not open a room.**

| Goal | Recommended form | Evidence that controls it | When to escalate to a room |
|---|---|---|---|
| Direct an agent on a project, resume the next day | **Simple session** | `SES`, timelog `TLG/ACT/RCV/PRJ`, `WRK:current`, `session.close` | Do not escalate |
| Verify what the agent did and preserve the decision | **Simple session** | `evidence.list`/`evidence.read`, `arqux evidence export --out` (CLI, with privacy gate), `seal_sha256`, `cortex.checkpoint` | Do not escalate |
| Archive or retire old sessions without losing the timelog | **Simple session** | `session.retention` (`preview` → `apply`) | Do not escalate |
| Several people or agents conversing with a visible actor | **Room (additional)** | `ROOM`, `room.message_send`/`room.message_list`, `seq`, ⬡ header | Only when concurrent presence is required |
| Formal handover with owner, lease and external worker | **Room (additional)** | `RUN`, `assignment.*`, `arqux room-worker` with a pre-existing RUN | Only with authorization and a pre-existing RUN |

A `ROOM` adds conversation with participants and `seq` ordering; it does not
replace the timelog or native evidence. `arqux room-worker` requires a
pre-existing RUN created by the governing authority and a verified actor context.

## What does NOT change when you open a room

- **Identity** stays the same: it is resolved in ArqUX, never from a message or a
  client flag.
- **Durable anchors** stay the same: decisions, handoffs, assignments and
  evidence remain in ArqUX; no decision lives only in chat.
- **The timelog and native evidence** do not change: a room creates no second
  time record and does not replace `evidence.list`/`evidence.read`.
- **No secrets in chat or in the room**: never write keys, tokens or private
  paths there. The harness channel transcript stays in the harness; the canonical
  room transcript lives in ArqUX.

## Links

- [Coordination canon](./../especificacion/coordinacion-canon.md) · [Canon en español](../../es/especificacion/coordinacion-canon.md)
- [Coordination in the portal and session retention](./coordinacion-ui.md) · [Coordinación en el portal](../../es/explicacion/coordinacion-ui.md)
- [Harness-agnostic ROOM worker](./room-worker.md) · [Worker de ROOM](../../es/explicacion/room-worker.md)
- [Spanish version of this explanation](../../es/explicacion/coordinacion-esencial.md) · [Documentation index](../README.md) · [Índice de documentación](../../es/README.md)

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.2 · Essential coordination · verified 2026-12-24 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
