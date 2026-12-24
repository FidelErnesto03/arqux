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
  governor/Architect authority). It requires `--run-id` of a `requested|active` RUN for
  its identity/session/ROOM; `requested` is activated and `active` is reused. Missing RUN
  fails with `RUN_REQUIRED`; another active RUN for the same identity fails with
  `RUN_IDENTITY_BUSY`.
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

For continuous mode use `--cycles` or omit `--once`; polling uses bounded backoff. A
reproducible pilot may use a stub harness that reads JSON from `stdin` and prints a reply
to `stdout`.

## Room rules

The server enforces rules in `room.message_send`: active membership, write roles
(`orchestrator|member` or governor; `auditor`/`observer` read-only), full-payload
idempotency, `addressing`, `max_consecutive`, `max_hops`, `max_msgs_per_min`,
`max_body_chars`, `max_total` and deterministic mediation. In `mediated`, the worker only
answers the `handoff` addressed to its identity while that handoff is the latest message.
See the [coordination canon](../especificacion/coordinacion-canon.md) and
[coordination UI](./coordinacion-ui.md).

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.2 · ROOM worker · verified 2026-12-23 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
