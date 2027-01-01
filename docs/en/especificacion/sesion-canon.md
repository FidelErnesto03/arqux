---
doc_type: canon
status: normative
version: 1.4.0
verified: 2026-12-30
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Canon · Normative · ArqUX 1.4.0</sub></p>
<!-- /DOC-BRAND -->

# Canon — session (`SES`) and its lifecycle

*English translation — canonical source: `docs/es/especificacion/sesion-canon.md`*

**Status:** current canon (ARQUX support 2026-12-29, audited by Heimdall).
**Ratification:** the Architect ratified this model on 2026-12-29 (supersedes
the 2026-10-28 one-open-session-per-project policy).
Extends the `$10 SESSIONS` section of `cerebro-canon.md` and the
session↔timelog relation of `timelog-canon.md`.

## 1. Session identity

A session is a `SES:SESNNN` entry in the project brain's `$10 SESSIONS`:

| Field | Meaning |
|---|---|
| `date` | original UTC start (preserved across resume/reopen) |
| `state` | `open` or `closed` |
| `agent` | active identity owning the session |
| `execution` | bound execution/harness (concurrency key) |
| `project`, `scope`, `blp` | work framing |
| `timelog` | canonical timelog name `<SESNNN>_<yyyymmdd_hhmiss>.cortex` |
| `intervals` | `[start/end][...]` intervals |
| `closed`, `summary`, `blps`, `tasks`, `decisions`, `gaps`, `lng_count` | portable close |
| `input`, `output`, `outcome` | CODEC contract of the record |

- `SESxxx` allocation is monotonic and exclusive (`brain_lock`).
- Opening a session is idempotent per *execution*: the same execution recovers
  its own SES with the same `date`.
- Renaming a session is impossible by construction: the timelog name is
  computed once from `date`.

## 2. Lifecycle (handlers)

| Handler | Effect |
|---|---|
| `session.context_set(project, scope, blp?, intent='new')` | opens or recovers THIS execution's SES; the agent is the active identity (`effective_agent`) |
| `session.context_set(intent='resumed', session_ref='SESnnn')` | re-attach: keeps id/date; requires explicit `session_ref` |
| `session.status` | read; returns `open_sessions` with every open session |
| `session.resume` | reads a SES context; never writes or reopens |
| `session.close(summary, ...)` | closes ONLY the selected session; the others stay open |
| `cycle.close` | warns about open sessions; never closes them |

## 3. Concurrency and ownership

- **N open sessions per project**, one per execution/harness. A new harness
  opens its own session; it never fails because another agent holds one.
- Work exclusivity lives at the **BLP/task claim** (`blueprint.claim`,
  `blueprint.task`), never on the session table.
- **Ownership:** a session belongs to its identity and execution.
  - Re-attach from the same execution (`identity.switch` handoff) or the same
    identity (client restart) is allowed.
  - Re-attach or reopen of a session owned by ANOTHER identity/execution
    answers `SESSION_OWNED_BY_OTHER`.
  - Explicit consent is given with `takeover=true`, **only when the
    authenticated actor has governor role** and its active identity does not
    contradict the actor (absent, equal, or a governor switch with a registered
    `identity.switch` handoff), and is recorded as a `session_takeover` PULSE
    event with the authenticated actor and the taken session.
- When a new session opens while the same identity has other open sessions in
  other executions, the handler returns a warning with the exact
  `intent='resumed'` command.
- `session.context_set(intent='new')` without an authoritative execution →
  `SESSION_BINDING_REQUIRED`.

### 3.1 Per-(project, execution) session and multi-project round-trip

- Each execution opens its own SES per project with
  `session.context_set(project=P, scope=S, intent='new')`; the active pointer moves to P
  and the previous session of the other project stays open with its timelog intact (no rebind).
- To return to project P1 in the same execution:
  `session.context_set(project='P1', scope='...', intent='resumed', session_ref='SESxxx')`;
  it does not emit `SESSION_EXECUTION_REBOUND` because the execution does not change and
  both timelogs keep recording. Resuming a SES from ANOTHER execution keeps
  `SESSION_EXECUTION_REBOUND`, and a session owned by another identity requires
  `takeover=true` (governor).
- `SESSION_UNBOUND` remediation distinguishes: `intent='new'` for a project without a SES
  for this execution; `intent='resumed', session_ref='SESxxx'` for continuity of a SES of
  the same identity in another execution; `takeover=true` governor-only for another
  identity. The `TIMELOG_UNBOUND` gate is never weakened.
- Machinery sequence and compact diagram: see `coordinacion-canon.md` §6.1; operational
  doctrine in the specialized SKILL `team` (`skill.get('team')`) and
  `SKL:machinery_session_scope` pointer in the canonical `arqux` SKILL.

## 4. Timelog, evidence and session warnings

- Each SES has its timelog at `<project>/.arqux/timelog/SESNNN_<ts>.cortex`,
  created and written by the lifecycle handlers (never by hand).
- PULSE (AUD) events carry the `ses_ref` of the session bound to the
  execution; `evidence.list` returns the unified stream ordered by `ts`.
- Every mutating handler that writes PULSE observes the lifecycle and returns
  `TIMELOG_UNBOUND` (with remediation) when no session is bound to the
  execution.
- `session.context_set`/`session.close` observe the session block's natural
  boundary (open/close); the agent does not start timers.
- **Coherent reopen (BLP-006):** reopening a closed session
  (`intent='resumed'` / `reopen_session`) writes the brain SES and reopens the
  timelog `ACT:session_<SES>` block in the same transition (lock order
  brain → timelog) and verifies `state:open` in both; if the timelog does not
  reopen, the brain entry is rolled back to `closed` and the operation fails
  with `SESSION_TIMELOG_REOPEN_FAILED`. The block preserves previous intervals
  in the additive `intervals` attribute (`[start/end][start/]` notation, same as
  `SES.intervals`); `start`/`end` describe the current segment. Totals and
  hygiene sum the segments, falling back to the historical `start`/`end` pair.
- **Pending close fail-closed (BLP-006):** when the close annotation stays
  `pending` (timelog error), the handler emits a `TIMELOG_PENDING` warning and
  `vault` evaluates `until=session_end` fail-closed: if the brain SES is
  `closed`, the grant is treated as expired even while the timelog still says
  `open` (a legacy project without an SES entry keeps the timelog rule).
- **Hygiene scoped to the execution (BLP-007):** the session hygiene gate
  (`TIMELOG_HYGIENE_BLOCKED`) feeds `exclude_session_refs` with the current
  execution's open sessions and the explicit target session; an orphan open
  block belonging to another execution still blocks with the documented
  `timelog.review` remediation (never auto-healed).

## 5. Errors

| Code | Meaning |
|---|---|
| `SESSION_BINDING_REQUIRED` | no authoritative execution to bind the session |
| `SESSION_NOT_FOUND` | unknown `session_ref` |
| `SESSION_SELECTION_REQUIRED` | `intent='resumed'` without `session_ref` |
| `SESSION_OWNED_BY_OTHER` | re-attach/reopen of another identity's session without `takeover` |
| `SESSION_IN_USE` | session-use conflict reported by the lifecycle |
| `SESSION_TIMELOG_REOPEN_FAILED` | reopen could not reopen the timelog block; the brain entry was rolled back to `closed` |
| `SESSION_UNBOUND` | the project has session identity and the execution has no bound session |
| `PERMISSION_DENIED` | `takeover=true` without an authenticated governor actor or with an incoherent effective identity |

The domain only emits the codes in the table: there are no retired session
codes or compatibility classes that the real flow never produces.

## 6. Implementation and verification

| Component | File |
|---|---|
| SES identity / open / close | `src/arqux/session_identity.py` |
| context_set / context_get | `src/arqux/handlers/session_context.py` |
| status / resume / close | `src/arqux/handlers/session_lifecycle.py` |
| timelog capture | `src/arqux/timelog_capture.py` |
| timelog reopen / intervals | `src/arqux/timelog_store.py` (`reopen_block`) |
| vault `session_end` | `src/arqux/vault.py` (`_open_session_ref`, `_session_brain_closed`) |

Tests: `tests/test_t039_session_reentry.py`,
`tests/test_concurrent_sessions_2026_12_11.py`,
`tests/test_c14_blp001_session_identity.py`,
`tests/test_c14_blp001_session_lifecycle.py`,
`tests/test_session_reopen_consistency.py`,
`tests/test_session_hygiene_scope.py`.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verified 2026-12-30 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
