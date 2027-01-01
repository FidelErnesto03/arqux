---
doc_type: explanation
status: informative
version: 1.4.0
verified: 2026-12-24
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Explanation · Informative · ArqUX 1.4.0</sub></p>
<!-- /DOC-BRAND -->

# Coordination in the portal and session retention

## 1. Native coordination: session, timelog and evidence

Coordination exists from the simple `SES` session and its native timelog:
`session.status`, `session.resume`, `timelog.query`, `evidence.list`,
`evidence.read`, `cortex.checkpoint` and `session.close` sustain continuity,
verifiable activity and closure without loss of history. The full walkthrough
from day one and the decision matrix are in
[essential coordination](./coordinacion-esencial.md).

## 2. Work rooms (additional)

Rooms are an additive, optional extension over that foundation. The
**Coordination** view lives inside each **project** detail (Coordination tab)
because coordination is project-scoped. It exposes COORDINATION-CORTEX 1.0 state
(shared sessions, assignments, RUN/leases, ROOM and adapters) without duplicating
business logic: it reads `indicators.coordination` and handler listings, and runs
governed actions via `POST /api/coordination_action` with a closed allowlist using
the active project's `scope`.

The view also shows `room_messages` for each accessible ROOM (latest 50 messages, with
`seq`, identity, `run_id`, `reply_to` and body escaped against XSS). Per-ROOM read errors
are isolated so an inaccessible room does not break the global state; the MVP includes no
composer or message mutation from the portal. The harness-agnostic worker is documented in
[room-worker.md](./room-worker.md).

The **Hosts** section projects `indicators.room_hosts`: a total metric plus a read-only
table per host (`room_id`, identity, `run_id`, derived state, `lease_until`,
`cursor_seq`, `last_error`). There are no host actions in the portal because no
`room-host.*` handlers exist over the API: the lifecycle is governed with
`arqux room-host` from the CLI.

## 3. Security and refresh

- GET is read-only; POST is same-site with token, Origin/Referer and `Sec-Fetch-Site`;
  actor and role are resolved server-side, never from the payload.
- The endpoint filters only parameters allowed by the handler schema, validates IDs,
  escapes all user fields against XSS and sanitizes errors without internal paths,
  stack traces or secrets.
- Natural refresh preserves scroll, focus, editing and dialogs; volatile files stay
  out of `/api/rev` to avoid loops.
- The auditor/read-only can read and operate its per-canon allowlist; any other
  mutating action returns `ROLE_READ_ONLY`.

## 4. Attention indicators

`indicators.coordination` is read-only and reports: assignments `requested/open/active/blocked`;
RUNs `stale/lost` or `active` with expired lease; open ROOMs in `mediated` mode without
`mediator`; `restricted` adapters; and counts of assignments/runs/rooms/adapters/room_hosts/shared sessions.

## 5. Session retention and archival

`session.retention` (preview by default) selects only `closed` SES by age or `session_refs`.
Before applying it checks non-terminal coordination references (`SESSION_HAS_COORDINATION_REFS`).
`confirm_hash` is deterministic over SESSIONS revision/hash, selection and target path;
apply requires governor/Architect authorization and confirmation, creates a unique historical
copy with backup, updates the index/high-water and removes only the SES from the brain.

The timelog remains intact and resolvable; `next_session_id` never reuses archived IDs;
`session.status` for an archived SES returns read-only `archived=true`; `session.resume`
returns `SESSION_ARCHIVED`. There is no automatic pruning or retention job.

## 6. Canonical errors

`SESSION_RETENTION_PREVIEW_REQUIRED`, `SESSION_RETENTION_CONFIRM_MISMATCH`,
`SESSION_NOT_CLOSED`, `SESSION_NOT_FOUND`, `SESSION_ARCHIVED`,
`SESSION_HAS_COORDINATION_REFS`, `SESSION_RETENTION_UNSAFE_PATH`, `NOT_AUTHORIZED`,
`ROLE_READ_ONLY`, `INVALID_ACTION`, `INVALID_ARGS`.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verified 2026-12-24 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
