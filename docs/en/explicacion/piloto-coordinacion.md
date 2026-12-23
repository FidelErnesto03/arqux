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

# Coordination pilot — ROOM, adapter and RUN

This pilot reproduces the COORDINATION-CORTEX 1.0 phase 3 flow over the current
handoff/channel without native group chat or transcript stored in ArqUX.

## Participants

The flow uses **generic roles**: a governor/orchestrator identity, a member identity and an
auditor/read-only identity. Concrete identities are examples; the pilot also includes a
temporary custom identity (`hypatia_fixture`) created as a test fixture in `tmp_path`, without
modifying packaged or workspace identities. Authority comes from `PermissionContext.role`,
membership and the IDENTITY-CORTEX contract, never from the name.

## Reproducible flow

1. A shared session is opened and active participants are added (`session.participant.add`).
2. `room.create` creates an open `ROOM` with `conversation_mode: collaborative`; membership is
   derived live from SES and `channel_ref` is an opaque reference.
3. `assignment.create` and `assignment.accept` agree the work; `run.create`/`run.activate`
   bind the assignment to a `RUN` with lease and `room_id`.
4. `HandoffAdapter.convoke` validates RUN/ROOM/members and returns the brief with header
   `⬡ agent | project | scope`; `deliver` delivers the message.
5. The owner identity publishes with `HandoffAdapter.publish` using its header and `run_id`;
   the adapter validates header↔RUN↔identity binding and records a durable anchor, not the
   transcript.
6. `report` returns evidence/anchors; `assignment.complete`, `run.release` and `room.close`
   close the cycle while preserving the identity and anchors.

## Capabilities and restricted mode

`HandoffAdapter` declares `channel_read_members=true`, `channel_read_audit=false`,
`channel_retention=harness` and `restricted=true` by default. `restricted` limits
channel/transcript reads; durable ROOM metadata and anchors remain available per role.
An operation requiring a missing capability returns `ADAPTER_CAPABILITY_RESTRICTED`.

## Verification

`tests/test_coordination_room.py`, `tests/test_coordination_adapter.py` and
`tests/test_coordination_pilot.py` cover live membership, modes/mediator, header binding,
restricted mode, custom identity and `cortex.verify` of the coordination store.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.2 · Coordination pilot · verified 2026-12-23 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
