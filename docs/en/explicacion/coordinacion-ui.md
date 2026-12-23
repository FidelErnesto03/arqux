---
doc_type: explanation
status: informative
version: 1.0.2
verified: 2026-12-23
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

# Coordination in the portal and session retention

The **Coordination** view exposes COORDINATION-CORTEX 1.0 state (shared sessions,
assignments, RUN/leases, ROOM and adapters) without duplicating business logic: it
reads `indicators.coordination` and handler listings, and runs governed actions via
`POST /api/coordination_action` with a closed allowlist.

## Security and refresh

- GET is read-only; POST is same-site with token, Origin/Referer and `Sec-Fetch-Site`;
  actor and role are resolved server-side, never from the payload.
- The endpoint filters only parameters allowed by the handler schema, validates IDs,
  escapes all user fields against XSS and sanitizes errors without internal paths,
  stack traces or secrets.
- Natural refresh preserves scroll, focus, editing and dialogs; volatile files stay
  out of `/api/rev` to avoid loops.
- The auditor/read-only can read, but any mutating action returns `ROLE_READ_ONLY`.

## Attention indicators

`indicators.coordination` is read-only and reports: assignments `requested/open/active/blocked`;
RUNs `stale/lost` or `active` with expired lease; open ROOMs in `mediated` mode without
`mediator`; `restricted` adapters; and counts of assignments/runs/rooms/adapters/shared sessions.

## Session retention and archival

`session.retention` (preview by default) selects only `closed` SES by age or `session_refs`.
Before applying it checks non-terminal coordination references (`SESSION_HAS_COORDINATION_REFS`).
`confirm_hash` is deterministic over SESSIONS revision/hash, selection and target path;
apply requires governor/Architect authorization and confirmation, creates a unique historical
copy with backup, updates the index/high-water and removes only the SES from the brain.

The timelog remains intact and resolvable; `next_session_id` never reuses archived IDs;
`session.status` for an archived SES returns read-only `archived=true`; `session.resume`
returns `SESSION_ARCHIVED`. There is no automatic pruning or retention job.

## Canonical errors

`SESSION_RETENTION_PREVIEW_REQUIRED`, `SESSION_RETENTION_CONFIRM_MISMATCH`,
`SESSION_NOT_CLOSED`, `SESSION_NOT_FOUND`, `SESSION_ARCHIVED`,
`SESSION_HAS_COORDINATION_REFS`, `SESSION_RETENTION_UNSAFE_PATH`, `NOT_AUTHORIZED`,
`ROLE_READ_ONLY`, `INVALID_ACTION`, `INVALID_ARGS`.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.2 · Coordination UI and retention · verified 2026-12-23 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
