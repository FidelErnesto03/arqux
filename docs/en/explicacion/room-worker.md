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

# Harness-agnostic ROOM worker

`arqux room-worker` lets an identity participate in a ROOM from its own process/harness
using ArqUX MCP handlers and the native transcript. It does not use `identity.switch` and
needs neither a broker nor a multi-agent harness: several independent processes produce
real concurrency and the ROOM `seq` fixes the canonical order.

## Operational contract

- **Verified context:** the worker resolves the actor from the execution context
  (MCP/host bridge or active identity) and requires `--identity` to match. It rejects
  `--role` or privilege escalation by flag.
- **Preexisting RUN:** the worker never creates RUNs (`run.create` remains
  governor/Architect authority). It requires `--run-id` of a `requested|active|paused`
  RUN for its identity/session/ROOM; `requested` is activated and `active`/`paused` is
  reused. Missing RUN fails with `RUN_REQUIRED`; another active RUN for the same identity
  fails with `RUN_IDENTITY_BUSY`.
- **Lease and heartbeat:** it renews the lease with `run.heartbeat`; `--lease-seconds`
  must be at least twice `--harness-timeout`. If the lease expired, it does not publish.
- **Cursor:** it persists the last processed `seq` in
  `.arqux/room-workers/<identity>.<room_id>.cursor` (or `--cursor-file`). A restart resumes
  from the cursor without duplicating replies.
- **Harness CLI:** `--harness-cmd` runs through `shlex.split` without a shell
  (`shell=False`) and with a timeout. It receives JSON on `stdin` with identity, ROOM,
  session, `run_id`, rules, cursor, message window and trigger; it writes plain text to
  `stdout`. The worker publishes with `reply_to=trigger.seq` and a deterministic
  `client_msg_id`.

## Example

```bash
arqux room-worker \
  --room ROOM001 --identity jarvis --session SESxxx --run-id RUN001 \
  --harness-cmd "my-harness-cli --mode room" --once
```

For continuous mode pass `--cycles N` (default 1: without it, with or without `--once`,
the worker runs a single iteration and exits); polling uses bounded backoff. A
reproducible pilot may use a stub harness that reads JSON from `stdin` and prints a reply
to `stdout` — the live e2e pilot `tests/test_room_host_pilot.py` uses exactly that
pattern (`tests/room_echo_harness.py`) against the real worker.

## Room rules

The server enforces rules in `room.message_send`: active membership, write roles
(`orchestrator|member` or governor; `auditor`/`observer` read-only), full-payload
idempotency, `addressing`, `max_consecutive`, `max_hops`, `max_msgs_per_min`,
`max_body_chars`, `max_total` and deterministic mediation. In `mediated`, the worker only
answers the `handoff` addressed to its identity while that handoff is the latest message.
See the [coordination canon](../especificacion/coordinacion-canon.md) and
[coordination UI](./coordinacion-ui.md).

## Governed host (`arqux room-host`)

`arqux room-host` starts, supervises and stops workers under prior authority:

```bash
arqux room-host start  --room ROOM001 --identity jarvis --run-id RUN001 \
    --harness-cmd "my-harness --mode room" --lease-seconds 900 --harness-timeout 120 \
    --cycles 60 --poll-interval 0.5
arqux room-host status  --room ROOM001 --identity jarvis
arqux room-host stop    --room ROOM001 --identity jarvis --run-id RUN001
arqux room-host collect --room ROOM001 --identity jarvis
```

- **Authority, never creation:** requires a preexisting `requested|active` `RUN` and a
  verified identity; the host creates no `RUN`s, no `ROOM`s, and grants no roles.
- **Worker lifecycle:** `start` forwards `--cycles`, `--once`, `--poll-interval`,
  `--backoff-max` and `--context-window` to the worker (same defaults as
  `room-worker`). Without `--cycles` the child runs a single iteration and exits:
  the host reports it as `degraded` (dead pid) — honest semantics, not a failure.
- **Isolated child process:** the worker receives `ARQUX_AGENT_ID`/`ARQUX_AGENT_ROLE`
  for its own identity plus a fresh execution key — it never inherits the identity or
  role of the governor that launched it.
- **Delegation envelope:** launch renders the bounded-governance envelope
  (`delegation-envelope.cortex`, 11 mandatory fields); incomplete →
  `DELEGATION_ENVELOPE_INCOMPLETE`. `--envelope` accepts JSON or `@file`.
- **Bounded stop:** `SIGTERM` → grace (`--stop-grace`, 10 s) → `SIGKILL`; preserves
  cursor, `RUN` and anchors, and reports the residual with its `lease_until`
  (expires on its own).
- **State:** `.arqux/room-hosts/<identity>.<room>.state` (dir `0700`, files `0600`);
  `status`/`collect`/`indicators.coordination` (`room_hosts`) never expose PIDs,
  paths or secrets. The portal's Coordination tab shows this list in the **Hosts**
  section, always read-only.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.2 · ROOM worker · verified 2026-12-23 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
