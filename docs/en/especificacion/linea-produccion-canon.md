---
doc_type: canon
status: normative
version: 1.4.0
verified: 2026-12-29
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

# Blueprint production line — canon of the governed assembly

**Status:** current canon · first edition, distilled from SERVER-CORE CYCLE-05
(11 blueprints; 10 executed end to end through the full line).
**Folder:** `docs/en/especificacion/` — answers *"how does an agent assembly
execute a complete blueprint without any single part being able to lie
alone?"*. Base coordination in `coordinacion-canon.md`; the learning loop
feeding this canon in `aprendizaje.md`; room workers in
`../explicacion/room-worker.md`.

---

## §0 Provenance — where this canon comes from

This canon does not prescribe a theory: **it codifies a dynamic already
executed and measured**. Every rule rests on evidence from the origin cycle;
corrections adopted at cycle close are marked `[derived]` — new norm, not
observed practice.

Baseline evidence (SERVER-CORE CYCLE-05, session SES023):

| Dimension | Measurement |
|---|---|
| Blueprints through the full line | 10 (BLP-001, BLP-003…BLP-011) + 1 documentary roadmap (BLP-002) |
| Commits on `main` | `128569d … e403e00` — one per blueprint, each after the CA seal |
| Execution window | ~3 h 10 min from first to last commit of the chain |
| Volume | +9,130 / −307 lines across 31 files |
| Battery per seal | 152 → 171/171 unittest + 14/14 browser smoke |
| Review | 27 signed verdicts (9 blueprints × 3 lenses); ~70 rework items |
| Governance | ~500 PULSE events; 9 assignments + 9 runs cleanly closed |
| Cycle close | `would_close=true` with no warnings; seal `37cc24a` |

> **Honest count note:** 10 blueprints published, but 9 ASNs/RUNs and 27
> verdicts — **BLP-001 ran before the room machinery and the triple-lens
> protocol existed** (the cycle's bootstrap blueprint); the formal line covers
> BLP-003…BLP-011. BLP-002 was a documentary roadmap with no code slice.

The cycle's mother lesson was elevated to identity axiom
(`AXM:service_complete_not_cableable`, in alfred and jarvis, with
`evidence_ref` to the source lesson): *a completed domain service is not a
cableable contract* — missing read contracts are declared as explicit
blueprint deliverables, not discovered at execution time.

## §1 Anatomy of the production line

**Norm:** every blueprint executed by the assembly runs the full line. No
stage is optional; the order does not change; each stage produces a
verifiable artifact consumed by the next. The **§2a** gates cited below are a
blueprint-format convention: authority decisions marked in its section 2 that
halt the line until the Architect resolves them.

```puml
@startuml activity
' @name: linea_produccion_s1_pipeline
' @description: Stages of the blueprint production line
' @category: process
' @tags: blueprint,assembly,governance
' @version: 1.0.1

|Governor|
start
:blueprint read and mapping;
:create assignment ASN;
|Arm|
:accept assignment (ASN open);
|Governor|
:create and activate RUN with lease;
|Arm|
:implements the slice;
note right: report with tests, deviations, residuals
|Governor|
:verify-before-done;
note right: battery re-run, diff verified, freshness checked
|Arm|
:task sign-off with evidence;
|Governor|
:CONTEXT.md corpus;
fork
  :Heimdall: threats and CA gate;
fork again
  :Hypatia: coherence and fidelity;
fork again
  :Seshat: artifact consilium;
end fork
:verdict registration;
:adjudication: single rework list;
|Arm|
:apply rework;
|Governor|
:re-verify diff and battery;
:blueprint fold-in;
:CA seal citing verdict PULSE event;
:complete, commit, push;
:machinery close;
stop
@enduml
```

| # | Stage | Actor | Input | Verifiable output |
|---|---|---|---|---|
| 1 | Read and map | Governor | blueprint (lint) | shorthand→real contract map; §2a gates detected |
| 2 | Machinery | Governor + Arm | blueprint scope | ASN `open`; RUN active with lease |
| 3 | Execution | Arm | brief + real checkout | slice + battery + contractual report |
| 4 | Verify-before-done | Governor | arm's report | battery physically re-run + diff cross-checked |
| 5 | Task sign-off | Arm | blueprint §14 | each task `completed` with evidence |
| 6 | Corpus | Governor | diff + report | review-cycle `CONTEXT.md` |
| 7 | Triple lens | 3 reviewers | corpus + per-lens brief | 3 signed verdicts |
| 8 | Registration | Governor | verdicts | PULSE events under each lens's identity |
| 9 | Adjudication | Governor | verdicts | single consolidated rework list |
| 10 | Rework | Arm | adjudicated list | rework diff + battery intact |
| 11 | Fold-in | Governor | fold-in list (Seshat) | blueprint sections at observed state |
| 12 | CA seal | Governor | security lens verdict | ACs `verified` with evidence |
| 13 | Publication | Governor | seal | `blueprint.complete` → commit → push |
| 14 | Machinery close | Arm + Governor | push confirmed | ASN `done`; RUN `closed` |

### Hard rules of the line

- **L-01 Separation of powers.** Whoever implements does not publish; whoever
  publishes does not implement; whoever judges does not touch code. The roles
  are held by **distinct principals** — separate agents or executions:
  reusing or switching a single identity across roles within a blueprint
  **voids the seal** (role-label separation without principal separation is
  self-authorization). No exceptions.
- **L-02 Verify-before-done.** No task is signed against the arm's report: it
  is signed against the battery re-run by the governor on the real checkout,
  including a **freshness check on the test artifact** `[derived]` (§7.1).
- **L-03 CA gate.** Only the security lens's verdict seals acceptance
  criteria. The other lenses inform; they do not seal.
- **L-04 Single rework.** All notes from all lenses are consolidated into one
  adjudicated list. Rework is never returned piecemeal.
- **L-05 Mandatory fold-in.** The blueprint ends describing what was built
  (observed), not what was proposed. Every deviation is written into the
  contract.
- **L-06 Post-seal commit.** `blueprint.complete` only after the CA seal;
  commit immediately after complete; push after commit. The chain
  verdict→seal→complete→commit→push is never broken or reordered. The CA seal
  **cites the PULSE event of the security lens's verdict**: verdict
  registration precedes the seal (§4) — a seal without a prior verdict event
  is no seal.
- **L-07 One commit per blueprint.** The arm's working tree ships as a unit;
  no commit mixes two blueprints.

## §2 Roles and their canons

**Boundary detection:** each role's "does not" is instrumented by
attribution — the working-tree diff is cross-checked at verify-before-done,
the commit is signed by the governing identity, and every verdict is recorded
in PULSE under the identity of the lens that issued it.

### §2.1 Governor

The governing identity of the session (e.g. alfred).

- **Does:** blueprint read and mapping, §2a gate detection, arm dispatch,
  verify-before-done, corpus construction, verdict registration,
  adjudication, fold-in, CA seal, complete, commit, push, machinery closes,
  status reports to the Architect.
- **Does not:** implement the blueprint slice. In CYCLE-05 the governor
  touched the working tree only for physical verification — zero
  implementation.
- **Authority:** adjudicates shorthand→real deviations, decides which lens
  notes enter rework (every MED+ enters; LOW/INFO by documented criterion),
  escalates gates to the Architect.

### §2.2 Arm (executor)

The executor identity (e.g. jarvis), embodied in a persistent subagent that
lasts the cycle — persistence brings speed and accumulated context.

- **Does:** implement the slice, run the battery, apply rework, sign its
  tasks.
- **Does not:** commit, push, seal ACs, complete blueprints.
- **Report contract** (mandatory on every delivery): battery count and how it
  was run; touched files; **declared shorthand→real deviations**; **declared
  residuals**; per-criterion coverage.

### §2.3 Lenses (reviewers)

Each lens reviews the same corpus under its own brief and signs its verdict
**under its own identity and canon** — every opinion has auditable
provenance.

| Lens | Canon | Verdict shape |
|---|---|---|
| Heimdall | Threat first: data exfiltration, per-request authz, untrusted input, criteria gate | `SHIP` / `SHIP-WITH-NOTES` / `NO-SHIP` + per-AC verdict (`PASS`/`FAIL`) |
| Hypatia | Fidelity: is the render a faithful projection of the contract? Does the document say what the code does? | `COHERENT` / `COHERENT-WITH-NOTES` / `INCOHERENT` + numbered notes |
| Seshat | Artifact consilium: document genre, proposal→observed drift, fold-in list | `CLEAN` / `CLEAN-WITH-NOTES` / `DIRTY` + explicit fold-in list |

Verdicts are recorded in PULSE under the lens's identity and the cycle's task
anchor — never under the governor's identity. Independent lenses converging
on the same defect (observed at least three times in the origin cycle) is the
signal of real review, not noise.

### §2.4 Room machinery

Optional, proven extension over the simple session
(`coordinacion-esencial.md`): the governor creates the `ASN`
(`assignment.create {session_ref, title, objective, owner_agent}`); the arm's
identity accepts it (`assignment.accept` → `open`). The `RUN` is the
lease-bound execution unit: `run.create {session_ref, identity_id,
assignment_id}` requires the ASN already `open`; `run.activate` binds the
lease and `run.heartbeat` renews it during long stages (triple-lens review
exceeds the typical lease). Close: `assignment.complete {evidence}` by the
arm after push; `run.close` by the governor afterwards.

### §2.5 Architect

- **Authority gates:** any decision marked §2a in the blueprint (e.g. is this
  surface customer-facing?) halts the line until the recorded decision. The
  line chooses to ask rather than guess.
- **Learning elevations:** LNG→KNW/AXM only with explicit approval.
- Last-instance adjudication on what the governor cannot resolve.

## §3 Honesty grammar — specification

**Norm:** the delivered surface never claims more than the contract sustains.
The dialect emerged during the cycle through consistent micro-decisions; it
is codified here as contract.

### Lexicon

| Mark | Semantics | Required use |
|---|---|---|
| `pendiente` | capability or contract not yet delivered | honest label — never error, never affordance |
| `service-only` | domain service exists but has no wired read contract | the view/listing declares the state |
| `entregado · sink sintético` | local delivery with no real sink configured | every `delivered` mention in render |
| `Certificación: no` | standards are practice references, not certification | permanent, **outside every state branch** — rendered even on error/empty/denied |
| `sin cabeza válida` | local chain with no verifiable head | honest state, not an error |
| `ref-<sha256[:16]>` | opaque reference to evidence | never a raw path/URL in render |
| `UNVERIFIABLE` | not verifiable with what is available → fail-closed | never rendered as error, never as success |
| `verificación inválida` + `pill bad` | integrity mismatch (hash/signature) | red — deliberate divergence from `warn`: integrity mismatch is a red signal |

### State rules

- **E-1 Mandatory typed states:** loading / empty / error / denied /
  session-expired, plus the blueprint's domain states.
- **E-2 Capability-off:** typed denial (e.g. `CAPABILITY_DENIED`) or
  `pendiente`, as declared by the blueprint's contract; the view always
  carries a defensive pending branch.
- **E-3 Zero false affordances:** unwired mutation ⇒ POST→404; no form,
  button or link that promises a nonexistent action.
- **E-4 The unverifiable is stated:** explicit, permanent
  `certification=false`; honest publish time (no invented `verified_at`); a
  state the domain cannot prove is made structurally unrenderable (e.g.
  `verified` downgrades to `unverifiable` in the service, not only in the
  view).
- **E-5 Render parity:** admin views share helpers/tables with member views —
  the same data is shown identically on both surfaces (byte-identical parity
  proven in the origin cycle).
- **E-6 Propagation `[derived]`:** honesty marks survive every projection of
  the same datum — render, export, feed, API payload. A synthetic or pending
  state serialized without its mark claims more than the contract: the
  export's consumer would read what the view never says.

## §4 Review protocol — corpus and verdicts

**Norm:** review runs over an explicit corpus, not over the whole repo or the
arm's memory.

### Corpus contract (living `CONTEXT.md`, rewritten per blueprint)

1. Repo + base commit + how to obtain the exact diff.
2. Declared battery: count and **how to run it** (environment, container,
   service, file pattern).
3. Delivered slice, file by file, with line ranges.
4. Blueprint hard rules — the contract's literal rules.
5. Decision context (resolved §2a gates, non-obvious data semantics).
6. Deviations declared by the arm.
7. Declared residuals.

### Verdict shape

Each lens returns: (a) global verdict; (b) per-acceptance-criterion verdict
where applicable; (c) numbered findings with severity
(`BLOCKER/HIGH/MED/LOW/INFO`) and `file:line`; (d) for Seshat, the fold-in
list. The governor records the three verdicts in PULSE.

### Freshness rule `[derived]`

The corpus declares the battery count and its origin; the governor
cross-checks it against its own run before signing. The 139≠171 discrepancy
of the origin cycle (stale test image) is the precedent: a green output on an
old artifact is not verification — it is decoration.

## §5 Adjudication and fold-in

**Adjudication:** the governor resolves every divergence and every lens note
with explicit rationale.

- **Shorthand→real** (the blueprint names something the real checkout names
  differently): always declared in the arm's report, always reflected in the
  fold-in. Cycle examples: `time`→`created_at`,
  `get_conformance`→`list_instance_conformance`.
- **Justified divergence** (`pill bad` vs `warn`; `CAPABILITY_DENIED` vs
  `pendiente`): accepted with documented reason; the reason stays in the
  blueprint.
- **LOW/INFO notes:** enter rework if the cost is zero or they improve
  honesty; otherwise they are documented as residuals in blueprint §10/§11.

**Fold-in:** after rework, blueprint sections are rewritten to the observed
state — §1/§3 if scope changed; §5/§6 with the real contract names; §8 with
the observed tables; §9 with the real operational design; §10/§11 with risks
and residuals. Seshat's fold-in list is the authoritative source for which
sections to touch.

## §6 Operational machinery — proven schema

Naming convention: handlers are cited in registry notation (`run.create`,
`assignment.complete`); the MCP tool surface exposes them in snake_case
(`run_create` ≡ `run.create`).

Per blueprint:

1. `blueprint.claim` — the blueprint moves from `ready` to `in_progress`;
   without this step `blueprint.task` cannot sign.
2. `assignment.create {session_ref, title, objective, owner_agent}` by the
   governor → `assignment.accept` by the arm's identity → `open`.
3. `run.create {session_ref, identity_id, assignment_id}` — requires the ASN
   already `open` → `run.activate` binds the lease.
4. §2a gates resolved **before** claiming the first task; `blueprint.task` to
   `in_progress`/`completed` (the only valid states); `completed` requires
   evidence.
5. Lease: `run.heartbeat` renews during stages exceeding the TTL — the
   triple-lens review is the longest.
6. Close: `assignment.complete {evidence}` by the arm after confirmed push;
   `run.close` by the governor afterwards.

Observed room rules: `client_msg_id` on every message, mentions where
appropriate, turn order respected. Mandatory preflight `[derived]` before the
first use of an unproven handler: `handler.how_to` (or `handler.list` to
discover it) — never assume the signature.

## §7 Incidents and self-repair — catalogue

**Norm:** every process incident ends in (a) applied correction and
(b) documented convention — never a silent workaround.

| # | Incident | Detection | Repair | Standing convention |
|---|---|---|---|---|
| 7.1 | Stale test image: verification reported 139 tests from an old build; the real count was 171 | Discrepancy between the arm's report and the governor's run | Image rebuild + re-verification | `[derived]` L-02 includes freshness check: expected vs observed count and artifact age |
| 7.2 | Docker network pool exhausted (each network consumed a /16) | Compose failed to come up | `/tmp` override with a free /24 | Lab overrides live in `/tmp`, never committed |
| 7.3 | MCP schema friction (dozens of `INVALID_ARGS`) | Repeated errors on enums/params | Hot correction per handler | `[derived]` `handler.how_to` preflight before first use |
| 7.4 | Room rules (client_msg_id, mentions, turn order) | Protocol rejections | Practice adjustment | §6 records the proven rule |
| 7.5 | Working-tree boundary between blueprints | Risk of mixing two BLPs in one commit | Documented A/B resolution | L-07: one commit per blueprint |
| 7.6 | §2a gate: customer-facing yes/no | Scope ambiguity | Line halted → Architect decision (E0117) | Escalate rather than guess; stage 1 detects gates |
| 7.7 | Learning engine proposes elevations with placeholders its own validator rejects | `rejected` dry-runs | Governed manual elevation via `identity.elevate` | Elevations carry `evidence_ref` to the mother lesson and Architect approval |

## §8 Distilled SWOT and corrections matrix

The corrections in the final matrix are **standing norm** of this canon; the
SWOT is their evidence, not a free retrospective section.

| Strengths | Opportunities |
|---|---|
| Reproducible pipeline with independent verification at every stage | This canon: the proven ceremony turned into a portable contract |
| Effective separation of powers (implementer ≠ publisher ≠ judge) | Extraction into an operational skill once the canon is validated in a real cycle |
| Honesty grammar consistent across 9 surfaces | Propagate the §3 lexicon to mutating surfaces once V-02 exists |
| Review that changes code (~70 items, security MEDs pre-merge) | The `CONTEXT.md` corpus as institutional template (§10.2) |

| Weaknesses | Threats |
|---|---|
| Verification nearly poisoned by stale artifact | Mutation debt: every future write requires V-02 double control |
| Schema and room-protocol friction | Synthetic↔real divergence in consumers who over-read the label |
| Context concentrated in a single arm | Lab fragility (local Docker; no proven CI) |
| Serial choreography (~40–50 % of the time) | Scope overselling if the cycle name is read without its exclusions |

| Weakness or threat | Correction adopted in this canon |
|---|---|
| Stale test artifact | Freshness rule in L-02 and §4 |
| Schema friction | `handler.how_to` preflight (§6, §7.3) |
| Context concentration | Contractual report §2.2 + corpus §4 — knowledge lives in artifacts, not in the agent |
| Serial choreography | Accepted as the cost of the seal; parallelism only in lenses and reads |
| Mutation debt | Every deferred mutation declares its dependency in the blueprint itself |
| Fragile lab | Infra failure = evidence limitation, never falsehood (standing rule) |
| Authority bottleneck | §2a gates are detected in stage 1, not mid-line |
| Boilerplate elevations | Manual `identity.elevate` with evidence and approval (§7.7) |
| Synthetic↔real divergence | Honesty marks propagate to every projection of the datum (E-6) |
| Scope overselling | Explicit exclusions in §11 and declared in the cycle manifest — the cycle's name never substitutes for its exclusions |

## §9 Operational checklists

### Governor — before dispatching the arm

- [ ] Blueprint fully read (lint); §2a gates listed and resolved or
      escalated.
- [ ] Shorthand→real map built against the real checkout (service
      signatures, field names, capabilities).
- [ ] Missing read contracts declared as §6 deliverables
      (`service_complete_not_cableable`).
- [ ] `blueprint.claim` done; ASN created and accepted (`open`);
      `run.create` + `run.activate` with an active lease.

### Governor — verify-before-done

- [ ] Working-tree diff stat cross-checked against the arm's report.
- [ ] Battery physically re-run **and** count cross-checked against the
      expected (freshness: does the current build run?).
- [ ] Declared deviations understood and pre-adjudicated.
- [ ] No task is signed without that cross-check.

### Arm — report contract

- [ ] Battery count and the exact command used to run it.
- [ ] Touched files with ranges.
- [ ] Numbered shorthand→real deviations.
- [ ] Declared residuals (what remains honestly pending).
- [ ] Per-acceptance-criterion coverage.

### Lenses — minimum brief

- [ ] Path to the `CONTEXT.md` corpus + diff command.
- [ ] The lens's own canon + expected verdict format.
- [ ] Blueprint hard rules quoted literally.
- [ ] Constraint: review over the corpus; no code changes.

### Governor — closure

- [ ] Single consolidated rework list returned to the arm (never piecemeal).
- [ ] Rework diff re-verified; battery still green.
- [ ] Fold-in applied per Seshat's list.
- [ ] ACs sealed only on the security lens's green verdict, citing its PULSE
      event.
- [ ] `complete` → commit (`CYCLE-NN BLP-NNN:` convention) → push →
      `assignment.complete` → `run.close`.

## §10 Literal annexes

### §10.1 Verdict→commit chain (real extract from the origin cycle)

| Blueprint | Verdicts (PULSE) | Rework | Commit |
|---|---|---|---|
| BLP-009 audit+SIEM | Heimdall SHIP-WITH-NOTES 7/7 CA (E0405) · Hypatia (E0408) · Seshat (E0411) | 7/7 | `1f8860d` |
| BLP-010 trust/F13 | Heimdall SHIP 7/7 CA (E0450) · Hypatia (E0453) · Seshat (E0456) | 5/5 | `6fddc6f` |
| BLP-011 conformance | Heimdall SHIP-WITH-NOTES 7/7 CA (E0495) · Hypatia (E0498) · Seshat (E0501) | 8/8 | `e403e00` |

Full cycle chain: `128569d` BLP-001 · `ba7bb1c` BLP-003 · `2ea5ff1` BLP-004 ·
`9e1b826` BLP-005 · `f3c6a32` BLP-006 · `e8cc6ba` BLP-007 · `af7ce1e` BLP-008 ·
`1f8860d` BLP-009 · `6fddc6f` BLP-010 · `e403e00` BLP-011.

### §10.2 Review-corpus template

```markdown
# BLP-NNN review corpus — <slice title>

Repo: <absolute path>
Base: <sha> (<context>). Diff: <how to obtain it>
Battery: <count> (<origin>) — <how it runs: environment, service, pattern>

## Slice delivered
- <file> <+lines> (<ranges>): <real contract delivered>
- …

## Blueprint hard rules (from contract)
- <literal blueprint rules>

## Decision context
- <resolved gates, non-obvious data semantics>

## Deviations declared (arm report — for fold-in adjudication)
1. <shorthand → real, with reason>

## Declared residuals
- <what remains honestly pending>
```

### §10.3 Verdict PULSE entry — literal shape

Lens verdicts are recorded with `evidence.record` (`kind=note`, `task_id` =
cycle anchor, session identity = the lens). Real shape from the origin cycle:

```text
E0450 | task:BLP-010 | lens:heimdall | verdict:SHIP | CA:7/7 PASS
E0498 | task:BLP-011 | lens:hypatia  | verdict:COHERENT-WITH-NOTES
```

Events E-0382/E-0383/E-0384 in this project's PULSE are the immediate
precedent: three lenses, three identities, one anchor (T-001, CYCLE-26).

## §11 Exceptions and limits

- **Proven scope:** the line ran over read-only surfaces. The mutating path
  (writes with V-02 double control) is an open dependency — this canon does
  not cover mutation execution.
- **Lab:** the battery ran on local Docker; CI is unproven. The freshness
  rule mitigates, does not eliminate.
- **One arm per cycle:** executor persistence brings speed and accumulated
  context but concentrates knowledge — mitigated by the contractual report
  and the corpus, not eliminated.
- **Line compression:** only with Architect authorization and **never** below
  verify-before-done + **security lens** + CA seal + fold-in. Fewer lenses is
  a declared degradation, not a free variant; without the security lens the
  CA gate does not exist (L-03).
- **The canon does not replace acceptance criteria:** it is the process that
  makes them verifiable; the blueprint remains the contract.

## Links

- [Coordination canon](./coordinacion-canon.md) · [Essential coordination](../explicacion/coordinacion-esencial.md)
- [Learning engine](./aprendizaje.md) · [ROOM worker](../explicacion/room-worker.md)
- [Brain canon](./cerebro-canon.md) · [Versión en español](../../es/especificacion/linea-produccion-canon.md)
- [Documentation index](../README.md)

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verified 2026-12-29 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
