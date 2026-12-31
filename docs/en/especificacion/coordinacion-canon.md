---
doc_type: canon
status: normative
version: 1.3.0
verified: 2026-12-30
standard: "COORDINATION-CORTEX 1.0"
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Canon · Normative · ArqUX 1.3.0</sub></p>
<!-- /DOC-BRAND -->

# Canon — COORDINATION-CORTEX 1.0

**Status:** normative canon (ALFRED · CYCLE-24 · BLP-016 · 2026-12-23).
**Standard:** `COORDINATION-CORTEX 1.0` — ArqUX-owned, harness-agnostic distributed
agent coordination layer.
**Scope:** model and contracts for shared sessions, logical instances (`RUN`),
assignments, leases, rooms/channels (`ROOM`), durable anchors and adapters.
**Authority:** the ES corpus is normative; this file is its EN mirror.

---

## 1. Definition and purpose

Coordination in ArqUX exists from the simple session and its timelog; work rooms are
an additive, optional extension.

COORDINATION-CORTEX defines how ArqUX coordinates collaborating agent identities without
depending on the orchestration features of a specific harness. The harness or channel is
an **execution and transport adapter**; ArqUX owns semantics, work ownership, visibility
and evidence.

Operating principle: **the simplest option that achieves the goal**. Existing sessions,
timelog, handoff, brain and handlers are reused; a new piece is added only when an
invariant, acceptance criterion or security limit requires it.

---

## 2. Guiding principles

0. **Natural coordination before rooms:** the simple session with its timelog and
   evidence is the default form; a room is opened only when the objective requires
   concurrent presence or formal handoff, and it never replaces native evidence.
1. **Harness agnosticism:** the semantic core names no subagent APIs, native chats,
   session formats or harness models.
2. **Plane separation:** identity (contract), coordination (ArqUX), adapter/channel
   (execution and transport), chat (session/channel retention and compression).
3. **Additive shared session:** solo sessions remain the default; new fields have
   defaults and do not break timelog or handoff.
4. **Explicit instance:** an active `RUN` has identity, session, room, lease, adapter and
   heartbeat; without a lease there is no active formal work.
5. **Single room (`ROOM`):** private or group depends only on participant count; there
   are no two chat implementations and no independent visibility field.
6. **Bounded collaboration:** peers may consult each other and propose work in the room;
   formal delegation requires acceptance and permissions; the Architect decides.
7. **Durable evidence:** decisions, assignments, handoffs and evidence are anchored in
   ArqUX; chat does not replace governance.

---

## 3. Conceptual model

**Native base** (exists from the simple session and its timelog):

| Concept | Responsibility | Persistence / owner | Invariant |
|---|---|---|---|
| Solo session + timelog | Current session bound to one execution/agent | Existing SES/timelog | Full compatibility; `kind` defaults to solo |
| Identity | Permanent behavioral contract (IDENTITY-CORTEX) | ArqUX / handlers | Not duplicated; referenced by a RUN |
| Durable anchor | Reference to decision/handoff/evidence/assignment | Brain/PULSE/BLP/coordination | A decision never lives only in chat |

**Additional extension** (only when the objective requires concurrent presence or formal handoff):

| Concept | Responsibility | Persistence / owner | Invariant |
|---|---|---|---|
| Shared session | Work container with participants and attributed activity | Additive SES extension | Append-only activity; actor per block |
| RUN instance | Temporary logical occupant of an identity | ArqUX coordination | Active only with lease and heartbeat |
| Assignment | Formal work with objective, owner, state and evidence | ArqUX coordination | One active owner; acceptance in peer delegation |
| Lease / heartbeat | Temporary exclusive right over an assignment | ArqUX coordination | Expired => stale/lost; no double lease |
| ROOM | Room/channel with participants; privacy = membership | ArqUX reference + channel/harness | Single entity; private/group by cardinality |
| Adapter | Replaceable executor/transport | Local/external implementation | Declares channel capabilities; no semantics |

```puml
@startuml component
' @name: coordinacion_canon_context
' @description: Planos de COORDINATION-CORTEX en ArqUX
' @category: architecture
' @tags: coordination,agents,harness-agnostic
' @version: 1.0.0
!theme plain
title COORDINATION-CORTEX 1.0 - Planos
skinparam backgroundColor #FFFFFF

package "ArqUX coordination" {
  component "Identidades\\nIDENTITY-CORTEX" as Id
  component "Sesiones\\nsolo|shared" as Ses
  component "RUN\\nlease + heartbeat" as Run
  component "Asignaciones\\nowner + evidence" as Asn
  component "ROOM\\nparticipantes + modos" as Room
}
package "Adaptador / canal" {
  component "Subagente harness" as A1
  component "Handoff / canal actual" as A2
  component "CLI / MCP client" as A3
}
package "Harness / canal" {
  component "Chat\\ntransporte + retencion" as Chat
}
Ses --> Run : convoca
Id --> Run : ocupa
Run --> Asn : posee
Run --> Room : participa
Room --> Chat : messages with header
A1 --> Chat : publica
A2 --> Chat : publica
A3 --> Chat : publica
@enduml
```

---

## 4. Shared session

Additive `SES` extension:

| Field | Type | Required | Description |
|---|---|---|---|
| session_id | SESxxx | yes | Existing session identity |
| kind | solo\|shared | yes (default solo) | Session type |
| state | open\|closed | yes | Existing state |
| participants | list | yes in shared | agent, role, status, joined_at, left_at?, execution_ref? |
| roles | orchestrator\|member\|auditor\|observer | yes | Per-participant role; one main orchestrator |
| activity | ACT blocks | yes | Append-only; each block includes agent and run_id |
| assignments | ASN references | no | Session assignments |
| context_ref | reference | no | Participant context/execution pointer |

Compatibility: an existing session is read as `kind=solo` with one participant agent;
timelog, handoff and current queries are not rewritten.

---

## 5. Logical instances (`RUN`) and leases

| Field | Type | Description |
|---|---|---|
| run_id | RUNxxx | Logical instance identifier |
| identity_id | IDN | Homologated identity |
| session_id | SESxxx | Linked session |
| room_id | ROOMxxx | Conversation room/channel |
| role | orchestrator\|member\|auditor\|observer | Operating role |
| assignment_id | ASNxxx? | Active assignment |
| adapter | text | Adapter type (harness-subagent, handoff, cli, mcp) |
| scope | text | Authorized scope |
| status | requested\|active\|paused\|closed\|stale\|lost | State |
| lease_until | UTC timestamp | Lease validity |
| heartbeat_at | UTC timestamp | Last observed heartbeat |
| started_at / ended_at | UTC timestamp | Life bounds |
| context_ref | text | Opaque execution context |
| capabilities | list | Allowed tools/handlers |

Lifecycle: `requested -> active -> paused -> active -> closed`; `active -> stale` (expired
heartbeat) `-> lost` or recovered. `closed` does not return to active; a new RUN is created.

Rules:
- An identity has at most **one active RUN per room/session**; parallel RUNs of the same
  identity require explicit Architect authorization and distinct leases/assignments.
- Releasing a RUN ("te libero", "thanks, you can rest" or equivalent) closes the RUN,
  marks the participant `left` and releases the lease; the identity remains.
- A RUN with an active assignment/open lease cannot be released without transfer via
  handoff, cancellation or return to `open` with partial evidence recorded.
- Participant mapping: `active` while the RUN is `active` or `paused`; `left` when closed;
  `stale/lost` keeps membership until explicit release.

---

## 6. Assignments and formal delegation

| Field | Type | Description |
|---|---|---|
| assignment_id | ASNxxx | Identifier |
| session_id | SESxxx | Session |
| title / objective | text | Expected outcome |
| scope | text | Action limits |
| owner_agent / owner_run | IDN / RUN | Single current owner |
| requested_by | actor | Who proposes/creates |
| status | requested\|open\|active\|blocked\|done\|cancelled | State |
| lease_until | UTC timestamp | Active lease validity |
| blueprint_ref / task_ref | optional reference | Link to formal governance |
| evidence_refs | list | Durable evidence/anchors |
| created_by / closed_by | actor | Traceability |

Rules:
- Consulting or giving an opinion in the room **does not** create an assignment or lease.
- Delegating formal work creates an assignment in `requested` state; the proposed owner
  accepts or rejects; on acceptance the lease/assignment is activated; Alfred/Architect
  are notified.
- If the assignment requires mutation, role permissions apply: Heimdall read-only never
  accepts mutating work. An auditor-profile owner may accept, reject and complete its
  own `work_kind=read` assignments; `assignment.create` rejects `mutate` work whose
  owner is an auditor profile.
- An active assignment has one `owner_run` with a valid lease. Expired lease =>
  `stale/lost`; the governor/Architect decides to recover or reassign.
- No silent self-assignment and no silent close.

### 6.1 Operative machinery sequence and preconditions

Normative order: `assignment.create` (requested) → `assignment.accept` by the proposed owner (open) → `run.create` (requested; when `assignment_id` is given it requires an open assignment without `owner_run`, otherwise `ASN_NOT_OPEN` with `missing_step=assignment.accept` and `next_command`) → `run.activate` (active; lease/heartbeat; binds the open ASN; a RUN without `assignment_id` may activate without ASN, current behavior) → `run.heartbeat`. In formal governance, `blueprint.claim` (ready→in_progress) precedes `blueprint.task` (requires in_progress; otherwise `INVALID_STATE` with `missing_step=blueprint.claim` and `next_command`). No `claimed` state exists. The operational doctrine for the sequence and the per-project/execution session lives in the specialized SKILL `team` (`skill.get('team')`); the canonical `arqux` SKILL keeps the `SKL:machinery_session_scope` pointer.

```puml
@startuml sequence
' @name: coordinacion_canon_machinery_sequence
' @description: Operative order assignment accept run activate heartbeat and claim task
' @category: process
' @tags: coordination,machinery,blueprint,sequence
' @version: 1.0.0
actor "Agent" as A
participant "assignment" as ASN
participant "RUN" as RUN
participant "blueprint" as BP
A -> ASN: create (requested)
A -> ASN: accept by owner (open)
ASN -> A: open
A -> RUN: create with open assignment_id
RUN -> A: requested
A -> RUN: activate (lease + bind ASN)
RUN -> A: active
A -> RUN: heartbeat
A -> BP: claim (ready->in_progress)
BP -> A: in_progress
A -> BP: task (requires in_progress)
note right of ASN: ASN_NOT_OPEN -> missing_step=assignment.accept
note right of BP: INVALID_STATE -> missing_step=blueprint.claim; no claimed state
@enduml
```

---

## 7. ROOM, participants and conversation

**Canonical ROOM contract (unified names):**

| Field | Type | Description |
|---|---|---|
| room_id | ROOMxxx | Room/channel identifier |
| session_id | SESxxx | Linked shared session |
| topic | text | Conversation topic |
| participants | list | agent, role, status (active\|left), joined_at, left_at? |
| roles | orchestrator\|member\|auditor\|observer | Roles |
| conversation_mode | collaborative\|mediated | Initiative mode (default collaborative) |
| state | open\|closed | Room state |
| channel_ref | opaque text | Reference to harness channel/session |
| anchors | reference list | Durable anchors (ASN, evidence, handoff, decision) |
| addressing | mention_or_reply\|open | Addressing rule (default mention_or_reply) |
| max_consecutive | integer 1..10 | Max consecutive messages from the same sender (default 1) |
| max_hops | integer 1..10 | Max reply_to depth (default 2) |
| max_msgs_per_min | integer 1..120 | Message rate limit per minute (default 12) |
| max_body_chars | integer 50..8000 | Max normalized body characters (default 4000) |
| quiet_after_s | integer 1..3600 | Worker quiet hint (default 90) |
| max_total | integer 1..1000 | Max total ROOM messages (default 200) |
| created_by / created_at / closed_at | actor / timestamps | Traceability |

- **Native ROOM transcript:** `coordination.cortex` stores messages in
  `$4 ROOM_MESSAGES` (glossary `MSG`), with `message_id`, monotonic per-ROOM `seq`,
  `ts`, `identity_id`, `session_id`, `run_id`, `scope`, `kind` (`message|note|handoff`),
  `body`, `mentions`, `reply_to` and `client_msg_id`. `header` and `reply_header` are
  derived from the message and session. Canonical order is `seq`, never `ts`.
- **Message handlers:** `room.message_send` and `room.message_list`. All mutable checks
  (ROOM open, membership/role, RUN/lease, full-payload idempotency, rules,
  mentions/reply and `seq`) run under the same atomic store lock; the lock never covers
  harness execution. `auditor` and `observer` are read-only; active `orchestrator|member`
  participants or `governor` may write. `room.message_send` emits no PULSE per message.
- **Addressing and limits:** `mention_or_reply` requires a mention or `reply_to` except
  for the first message or a `handoff`; `max_consecutive`, `max_hops`,
  `max_msgs_per_min`, `max_body_chars` and `max_total` are enforced. Mentions are
  normalized to canonical active identities (casefold, deduplicated); the body is
  normalized to one line and CORTEX-escaped.
- **Deterministic mediation:** the effective mediator is the active identity in
  `room.mediator`; if empty or an authority alias (`governor`/`arquitecto`), authority is
  `governor` resolved from verified context. In `mediated` only the effective mediator or
  governor publishes; a `handoff` requires exactly one active recipient and no `reply_to`;
  the recipient may answer once with `reply_to` pointing to the handoff `seq` while that
  handoff is the latest message.
- **Privacy by membership:** there is no independent visibility field and no second chat
  implementation. "Private" or "group" derives from participant count/membership.
  Validation happens in the handler, never in the client.
- **Access:** the Architect is always a member; Alfred (steward/right hand) reads
  everything with audit; Heimdall has read-only access; non-member agents cannot access;
  secrets, tokens or credentials are never written into the room.
- **Conversation modes:** `conversation_mode: collaborative | mediated`. In
  `collaborative` (default) participants may address each other, ask for opinions and
  propose/bounded-delegate work without going through Alfred; in `mediated` only the
  Architect or Alfred calls turns. The Architect can change the mode; Alfred may suggest
  and moderate.
- **Bounded initiative:** no infinite loops, no turn monopoly and no uncontrolled noise;
  Alfred or the Architect may mute, moderate or release a participant. Autonomy is
  conversational, never authority.
- **Contextual header:** every agent reply in the channel includes its header
  (`⬡ agent | project | scope`) and `run_id`; the Architect has no header.
- **Conversation vs formal work:** consulting/opining is conversation; delegating formal
  work requires a `requested` assignment, acceptance and lease.
- **Release:** "te libero", "thanks, you can rest" or equivalent closes the RUN, marks the
  participant `left`, releases the lease and preserves the identity; open
  assignments/leases must be resolved.

---

## 8. Channel, adapter and capabilities

The adapter delivers messages to the instance and publishes replies in the same channel;
no native harness group chat is required. Current handoff is a valid adapter.

| Operation / capability | Direction | Purpose |
|---|---|---|
| convoke(run, identity, session, assignment, scope, mode, channel_ref?) | ArqUX -> adapter | Deliver contract/brief and room context |
| activate(run_id, context_ref) | adapter -> ArqUX | Confirm start and context |
| heartbeat(run_id, lease_until) | adapter -> ArqUX | Renew presence and lease |
| deliver(run_id, message) | ArqUX/channel -> adapter | Deliver message to instance/member |
| publish(run_id, text, header, target?) | adapter -> channel/ArqUX | Publish reply in same channel with header |
| report(run_id, result, evidence_anchors, handoff?) | adapter -> ArqUX | Return result and durable anchors |
| close(run_id, status) | adapter -> ArqUX | Close/fail; release lease and mark left |
| capability: channel_read_members | adapter declares | Allows Alfred to read full membership/content |
| capability: channel_read_audit | adapter declares | Allows Heimdall read-only audit |
| capability: channel_retention | adapter declares | Harness/channel retention/compression policy |

If the adapter cannot expose full/audit read (for example a harness without that
capability), a **restricted mode** is declared and the guarantee is not promised. The
native ROOM transcript (`$4 ROOM_MESSAGES`) lives in ArqUX and is the source of truth for
the conversation; `channel_ref` remains for optional transport adapters.

The harness-agnostic worker (`arqux room-worker`, `src/arqux/room_worker.py`) lets each
identity participate from its own process/harness using MCP and the ROOM transcript,
without `identity.switch` or a broker. It requires a verified actor context matching
`--identity`, a preexisting `requested|active` RUN created by governor/Architect (it never
creates RUNs), heartbeat/lease, persistent cursor
`.arqux/room-workers/<identity>.<room_id>.cursor`, CLI harness execution over `stdin`
JSON / `stdout` text without a shell (`shell=False`), timeout and deterministic publishing
with `reply_to`/`run_id`.

---

## 9. Security, privacy and retention

- All governance state reads/writes go through MCP handlers; no direct file edits.
- Authenticated identity; actor resolved from session context.
- The native ROOM transcript lives in the project's `coordination.cortex`; external
  channel transport, retention and compression live in the harness/channel when used.
- Workers require a verified context and a preexisting RUN; roles and RUNs cannot be
  created by flag; the harness command runs without a shell and with a timeout.
- Decisions, assignments, handoffs and evidence are recorded in ArqUX; **no decision or
  commitment may exist only in chat**.
- No secrets/tokens/credentials in messages, anchors or coordination plans.
- Alfred reads everything with audit; Heimdall is read-only; membership visibility is
  enforced in handlers.
- External actions, commits, publications or governance changes require explicit
  Architect authorization.

---

## 10. Roles and delegation

| Role | Pattern identity | Responsibility | Limit |
|---|---|---|---|
| Orchestrator/governor | Alfred | Moderates, integrates, convokes, assigns, guards session/evidence | Does not decide for the Architect; declared exception outside role |
| Technical executor | Jarvis | Code, tests, debugging, integration | No governance creation |
| Documentation | Seshat | Docs, diagrams, presentations | No governance mutation; may consult peers in collaborative |
| Research | Hypatia | Research, source verification, synthesis, recommendations | Independent; reports uncertainty; no governance mutation |
| Audit | Heimdall | Independent review, security, CAs | Read-only; never executes; never accepts mutating work |
| Generic roles | auditor/executor/governor | Role capabilities | Per current permissions |

One explicit owner per task; peers may consult each other and propose bounded work in the
room; formal work requires an accepted request and lives in ArqUX; the Architect keeps the
final decision.

---

## 11. Compatibility, versioning and roadmap

- `COORDINATION-CORTEX 1.0` is a documentary standard; it does not modify SES, timelog,
  brain or handlers in BLP-016.
- Extensions are additive with defaults; current solo sessions remain intact.
- Incremental implementation: **BLP-017** shared sessions and assignments; **BLP-018**
  RUN instances and leases; **BLP-019** harness-agnostic adapters and pilot; **BLP-020**
  UI, observability and hardening; **BLP-021** native ROOM transcript, deterministic rules
  and harness-agnostic worker.
- Any deviation requires an explicit canon update before code changes.
- Actual references: `src/arqux/session_identity.py`,
  `src/arqux/handlers/session_handoff.py`, `src/arqux/coordination_store.py`,
  `src/arqux/handlers/coordination.py`, `src/arqux/room_worker.py`,
  `src/arqux/timelog_store.py`, `IDENTITY-CORTEX 1.0`, and `SKILL-CORTEX 1.1`.

---

## 12. Validation

- `docs/es/especificacion/README.md` and the EN mirror link this canon.
- Docs contract and docs consistency pass.
- PUML diagrams pass D1–D5.
- `scripts/check_surfaces.py` reports no drift.
- Independent Heimdall review and Architect CP-01 before `ready`/implementation.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.3.0 · verified 2026-12-30 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
