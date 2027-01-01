---
doc_type: canon
status: normative
version: 1.4.0
verified: 2026-12-23
standard: "IDENTITY-CORTEX 1.0"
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

# Canon — IDENTITY-CORTEX 1.0 (`identities/*.cortex`)

**Status:** normative canon (ALFRED · CYCLE-24 · BLP-015 · 2026-12-23).
**Standard:** `IDENTITY-CORTEX 1.0` — ArqUX's view of agent identity,
implemented on the CORTEX 1.0 codec and aligned with the permanence axis of
`SKILL-CORTEX 1.1` (GRADIENT-9) and the brain.
**Scope:** `<workspace>/.arqux/identities/*.cortex` (and project layer if
present), native identities in `src/arqux/identities/*.cortex`.
**Authority:** the ES corpus is normative; this EN file is its mirror (non-normative).

---

## 1. Definition and level

An **identity** is an agent's behavioral contract: who it is, what it is for,
how it decides, what it does not cross, what it is skilled at, how it learns,
and what personalizable operating profile it offers. It is a **level 1**
CORTEX artifact.

**Identity vs profile** (BLP-010, 2026-12-25): the canon distinguishes two
artifact classes, both using the same IDENTITY-CORTEX layout:

- **`usage:"profile"`** — a **role** contract: what occupying the role means
  (the role's baseline axioms, limits and capabilities). It is a behavioral
  template, **not a persona**: it is not switched to as a primary actor and
  carries no `default_agent`. The native profiles are `governor`, `executor`
  and `auditor` — the latter also doubles as the sealed fallback for
  transports without a declared persona.
- **`usage:"identity"`** — a **persona** instantiating a profile: proper
  name, character, its own `PRF` and a specialized canon that **extends**
  the profile (never contradicts it). It declares the explicit link in `IDN`
  via `profile:"<role>"`. Examples: `alfred` instantiates `governor`,
  `jarvis` instantiates `executor`, `heimdall`/`seshat`/`hypatia` instantiate
  `auditor` plus their scoped write canon.

The chain is: persona → profile (role canon) → ACL permissions role → per-canon allowlist.
Permissions combine the **base role** (GOVERNOR/EXECUTOR/AUDITOR) with the **per-identity allowlist** (`IDENTITY_AUDITOR_ALLOW`), which grants exactly the mutations declared by the `.cortex` contract (every entry justifiable by an AXM/KNW section; e.g. the lifecycle of its own `work_kind=read` assignments); the generic `auditor` profile stays sealed. The effective identity of an operation is the session-active identity (`session.context.set`/`identity.switch`, `ctx.effective_agent`), with the transport actor as fallback; `profile` is the declarative link between contract and role.

An identity **is NOT**:

- a project incident log or transcript store;
- implementation documentation;
- a skill (a skill teaches a procedure; identity defines the agent);
- live state (`FCS`, runtime `LNG`, `WRK` are forbidden by E023).

**Golden rule:** identity is **contract, not storage**. Permanent content
(who it is, what it is for, how it decides, what it does not cross) sits at the
top of the layout; evolving content (capabilities, learning, personalization)
sits in lower layers and changes only through governed channels.

---

## 2. Canonical layout — IDENTITY-CORTEX (8 sections)

Every conformant identity has a self-contained `$0` wrapper and exactly the
following sections, in this order, with the exact title:

| Section | Title | MUST/SHOULD content | Sigils | Permanence |
|---|---|---|---|---|
| `$0` | GLOSSARY | `$0:format{cortex:1.0, encoding:UTF-8}` + contracts for all used sigils | `*_contract` | wrapper |
| `$1` | `IDENTITY` | `ARQX:artifact{level:1, usage:"identity|profile"}` + `IDN` descriptor | ARQX, IDN | contract |
| `$2` | `PURPOSE` | mission, scope, specialization and domain limits | DESC, IDN | contract |
| `$3` | `AXIOMS` | non-negotiable behavioral principles | AXM | contract |
| `$4` | `LIMITS` | hard limits with `scope`, `severity`, `status` | LIM | contract |
| `$5` | `CAPABILITIES` | specialization/expertise domains | KNW | operating |
| `$6` | `LEARNING` | learning policy and supervised elevation | SKL | evolving |
| `$7` | `PERSONALIZATION` | personalizable profile and role efficiency | PRF | evolving |
| `$8` | `VALIDATION` | conformance criteria and verification | SKL | contract |

Form rules:

1. `$0` is the first section; `$0:format{cortex:1.0, encoding:UTF-8}` is the
   first entry (after `$0`).
2. There are no A/B variants or alternative sections (`EXPERTISE`,
   `DESCRIPTION` as separate sections): `KNW` lives in `$5`; description and
   mission in `$2`; style in `PRF` (`$7`).
3. Every section has **at least one real entry**. There is no "N/A", gap or
   placeholder in a conformant identity.
4. Section titles are written exactly as in the table (no `§N:` prefix, no
   extra numbering).

---

## 3. Field contracts

### 3.1 `$0` — self-contained glossary

- Declares `$0:format` and a contract for every sigil used in the body
  (`ARQX`, `IDN`, `AXM`, `LIM`, `DESC`, `KNW`, `SKL`, `PRF`).
- Naming convention is `_contract` (divergent short names such as historical
  `alfred` names are prohibited).
- The identity is copied standalone and must resolve its sigils from its own
  `$0`.
- Glossary comments are allowed; `# status:` declares valid values when used.

### 3.2 `$1 IDENTITY`

First entry: `ARQX:artifact{level:1, name:"<agent>", usage:"identity|profile", kind:"native|project|imported"}`.
Then `IDN:<agent>` with:

- `name` (text), `role` (text), `group` (text, **mandatory**), `purpose`
  (text), `master:"the Architect"`, `version` (semver), `status`
  (`current|blocked|deprecated|planned`);
- `profile:"<role>"` **mandatory on `usage:"identity"`**: the role profile
  the persona instantiates (`governor`, `executor`, `auditor`). Not used on
  `usage:"profile"` artifacts — a profile does not instantiate a profile;
- optional `default_agent:"true|false"`;
- `edit:false` mandatory on read-only identities (e.g. Heimdall).

`IDN` does not embed style or operating profile: that lives in `$7 PRF:profile`.

### 3.3 `$2 PURPOSE`, `$3 AXIOMS`, `$4 LIMITS`

- `$2`: one or more `DESC` entries with mission/scope/specialization; at least
  `DESC:purpose`; `name`, `body`, `status`.
- `$3`: all agent `AXM` entries; `name`, `body`, `status`; always includes
  `architect_first` (the human is "the Architect") plus role-specific conduct.
- `$4`: all `LIM` entries; `name`, `limit`, `scope`, `severity`, `status`.
  Heimdall's canon limits (`canon_writes_only_v2`, `no_plan_mutation`) and
  `edit:false` are invariants.

### 3.4 `$5 CAPABILITIES`

- `KNW:*` entries with `name`, `topic`, `content`, `status`.
- `content` is the **single source** for a capability; historical `dominio` is
  prohibited (it duplicated `content`).
- `KNW` here is a capability contract, not runtime knowledge; it is not
  auto-elevated.

### 3.5 `$6 LEARNING`

- `SKL:learning_policy` (or equivalent `SKL:*`) declaring:
  - which lessons the agent records (`identity.record` → brain `$8` LNG);
  - behavioral/contextual/procedural classification;
  - when it proposes elevation (`identity.elevate` → `AXM`/`LIM`);
  - that elevation requires **human approval** from the Architect and is never
    automatic;
  - that identity `KNW` is not auto-elevated.
- The identity stores no lessons or history.

### 3.6 `$7 PERSONALIZATION`

- `PRF:profile` entry with `name`, `tone`, `language`, `verbosity`,
  `autonomy`, `output_profile`, `escalation`, `skills`, `context_budget`,
  `status`.
- MUST validation values:
  - `language` ∈ `es|en` (interaction language; contract prose remains
    English);
  - `verbosity` ∈ `brief|normal|detailed`;
  - `autonomy` ∈ `standby|governed|delegated`;
  - `output_profile` ∈ `OUT-MIN|OUT-WORK|OUT-AUDIT|OUT-FULL|OUT-ERROR`.
- **Bounded personalization:** `PRF` is the only block personalizable by the
  Architect; `AXM`/`LIM`/`IDN`/`KNW` are governed core. Role efficiency is
  explicit here (language, tone, verbosity, autonomy, output format,
  escalation, preferred skills, context budget).

### 3.7 `$8 VALIDATION`

- `SKL:identity_validation` declaring verifiable criteria: `$0`–`$8` layout,
  self-contained `$0`, dialect/`cortex.verify`, language, budget, prohibitions,
  and mutation channels (`identity.elevate` for `AXM`/`LIM`, `identity.edit`
  for creation/editing and `PRF`).
- The gate runs with `tests/test_identity_cortex_conformance.py`.

---

## 4. Language, budget and prohibited content

- **Language:** prose and titles in English (`AXM:agent_lang`). Citable
  literals (e.g. quoted UI labels or voice commands) are kept
  quoted as data and in the test allowlist. Interaction language is declared in
  `PRF:language`, not by changing contract prose.
- **Budget:** each identity ≤ **12 288 bytes** and ≤ **200 lines**.
  Measure before/after; if it does not fit, trim redundant prose; do not raise
  the budget within the BLP.
- **Prohibited content:** secrets, tokens, private keys, absolute personal
  paths (`/home/...`) and session data. `status` must be canonical
  (`current|blocked|deprecated|planned`).

---

## 5. Evolutionary learning and elevation

1. Every project lesson is recorded in **brain `$8`** via `identity.record` (LNG):
   `lesson`, `kind`, `cause`, `prevention`, `agent`.
2. Identity keeps its policy and approved, revisable personal guidance in `$6 LEARNING`. Use `identity.record(destination=identity)` for focused `SKL:behavior_<key>` proposals. Only the service commits the exact user-reviewed addition, replacement, consolidation, retirement or group of changes, even on sealed personas. Guidance grants no authority and leaves the edit seal and other sections unchanged.
3. `identity.elevate` turns an approved lesson into `AXM` (`$3 AXIOMS`) or
   `LIM` (`$4 LIMITS`); it requires human approval from the Architect.
4. `KNW`, `PRF` and the rest of the contract change through the governed
   creation/editing path (`identity.edit`) with authorization, validation and
   evidence; never by automatic elevation.
5. `identity.elevate` must inject `AXM` into `$3 AXIOMS` and `LIM` into
   `$4 LIMITS` (IDENTITY-CORTEX mapping), not legacy `$2`/`$3`.

**Conceptual flow:** `lesson (brain $8)` → `identity.record` → `candidate` →
`identity.elevate` (Architect approval) → `AXM`/`LIM` in identity.

---

## 6. Creation, editing and write governance

- **Reading:** `identity.get` / `identity.switch` (always through handlers).
- **Creation/editing:** `identity.edit` (or equivalent governed path approved
  in CP-01) with IDENTITY-CORTEX + `cortex.verify` validation, atomic write with
  `.bak`, PULSE evidence and Architect authorization.
- **`identity.edit` guards:**
  - `AXM`/`LIM` are not edited through this path (only `identity.elevate` with
    approval);
  - identities with `edit:false` reject mutations;
  - `identity.edit` edits `$1`/`$2` metadata (`name`, `role`, `group`,
    `purpose`) and `$7` (`PRF:profile`); `AXM`/`LIM`/`KNW` stay governed and
    are not edited through this path;
  - **archival:** retiring an identity moves the contract to
    `.arqux/archive/identities-<date>/` with metadata, hash and evidence; there
    is no destructive delete. Packaged identities, `default_agent` and
    `edit:false` cannot be archived;
  - the server derives the path; the client never sends an arbitrary `path`.
- **UI:** the App UI reads identity/contract through handlers and reflects
  `PRF`/capabilities/learning/conformance; its PRF editing and creation go
  through the same governed path. Inline editing of `AXM`/`LIM` is not allowed.
- **Protection:** every write records evidence; no commit/push without
  authorization; `governance.integrity.check` must stay `in_sync=true`.

---

## 7. Migration and preservation

Normalizing existing identities is a **lossless** operation:

1. Full copy of the 7 identities (package + workspace) in
   `.arqux/archive/identity-cortex-<date>/` before touching anything, with
   hashes and before/after inventory.
2. Every prior entry is preserved or moved/renamed/merged with a recorded
   disposition (`preserved|renamed|merged|removed+reason`); 0 MISSING.
3. Semantic content is preserved; English translation keeps citable literals
   and is reviewed.
4. `src/arqux/identities/*.cortex` and `<workspace>/.arqux/identities/*.cortex`
   stay identical byte for byte (SHA-256 8/8).
5. Sealed identities (Heimdall) keep `edit:false` and their canon limits
   (`canon_writes_only_v2`, `no_plan_mutation`).

---

## 8. Executable conformance

`tests/test_identity_cortex_conformance.py` is the machine gate for the
standard. Codes:

| Code | Meaning |
|---|---|
| `IDENTITY_STRUCTURE` | missing/out of order/duplicate/wrong title/extra section/empty section; invalid `$0`; missing `ARQX`/`IDN`; missing expected `PRF`/`SKL`/`KNW`; `dominio` present |
| `IDENTITY_SIGIL_UNDECLARED` | used sigil without contract/glossary in `$0` |
| `IDENTITY_LANGUAGE` | Spanish prose outside quoted literals/allowlist |
| `IDENTITY_BUDGET` | >12 288 bytes or >200 lines |
| `IDENTITY_CODEC_INVALID` | invalid CODEC-CORTEX or ArqUX `cortex.verify` |
| `IDENTITY_PROHIBITED` | absolute personal path, private key or token literal |

The gate runs over the 8 packaged identities and conformant/non-conformant
vectors; the full suite and `tests/test_template_validation.py` must also pass.

---

## 9. Integration and relationship to other levels

- **Level 0 — kernel:** `AGENTS.md` (immutable), instantiates the canonical skill.
- **Level 1 — identity:** this canon; defines who the agent is.
- **Level 2 — skills:** `SKILL-CORTEX 1.1` (habilidad-canon.md); defines
  procedures/domains.
- **Project brain:** knowledge and lessons (`cerebro-canon.md`); receives
  `identity.record` and feeds elevations.

Identity does not duplicate skill doctrine or store project knowledge; each
layer has one owner.

---

## 10. Per-rule rationale

| Rule | Rationale |
|---|---|
| Fixed layout `$0`–`$8` | structural homogeneity and comparability; removes A/B variants |
| Self-contained `$0` | identity is copied standalone and must resolve its sigils |
| `PRF:profile` in `$7` | separates personalization/efficiency from immutable core |
| `KNW` without `dominio` | removes duplication (`dominio == content`) and drift source |
| `SKL:learning_policy` | makes evolutionary learning and human approval explicit |
| English prose | `AXM:agent_lang` and interoperability; interaction language is data (`PRF`) |
| 12 KiB/200-line budget | identity loads at boot; controls context and drift |
| `AXM`/`LIM` only via `identity.elevate` | traceable, approved behavioral learning |
| Package/workspace parity | prevents runtime executing a different contract than shipped |
| Prior backup and lossless map | migration must not change behavior by accident |

---

## 11. References

- `docs/es/especificacion/habilidad-canon.md` — SKILL-CORTEX 1.1 (GRADIENT-9)
- `docs/es/especificacion/cerebro-canon.md` — brain sections
- `docs/es/especificacion/aprendizaje.md` — router and elevation
- `src/arqux/templates/identity.cortex` — official template
- `tests/test_identity_cortex_conformance.py` — executable gate

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verified 2026-12-23 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
