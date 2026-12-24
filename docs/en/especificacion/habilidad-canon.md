---
doc_type: canon
status: normative
version: 1.1.0
verified: 2026-12-22
standard: "SKILL-CORTEX 1.1"
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Canon · Normative · ArqUX 1.1.0</sub></p>
<!-- /DOC-BRAND -->

# Canon — SKILL-CORTEX 1.1 (`skills/*.skill.md`)

*English mirror — normative source: `docs/es/especificacion/habilidad-canon.md`*

**Status:** normative canon (ALFRED · CYCLE-24 · BLP-013 + BLP-014 · 2026-12-22).
**Standard:** `SKILL-CORTEX 1.1` (GRADIENT-9) — ArqUX's skill vision, implemented on top
of the CORTEX 1.0 codec.
**Scope:** `<workspace>/.arqux/skills/` and `<project>/.arqux/skills/`
— framework capabilities (level 2).

---

## 1. Scope and definition

A **skill** is a `cortex:1.0` document with a `.md` extension that teaches
the agent a procedure, a domain or a discipline. Level 2: between identity
(who) and the brain (what the project knows).

A skill **is NOT**:

- a handler data sheet (inputs/outputs/schema live in the handler and in
  `guides.cortex` / `handler.how_to`);
- implementation documentation (internal modules, classes, `src/...`);
- live state (brain, timelog, sessions, issues).

ArqUX implements its own skill vision on top of the CODEC-CORTEX codec: the
envelope is CORTEX 1.0, not free-form markdown.

## 2. File contract (MUST)

| Rule | Requirement |
|---|---|
| File name | `<name>.skill.md` under `.arqux/skills/` (relative; no traversal) |
| Name | `^[a-z0-9]+(-[a-z0-9]+)*$`, ≤ 64 chars, equal to file stem and activation `name` |
| Format | First executable declaration: `$0:format{cortex:1.0, encoding:UTF-8}` |
| Sections | `$0` glossary/contracts; `$1`, `$2`, … content blocks |
| Machine validity | Valid CORTEX 1.0 per CODEC-CORTEX (`cortex.verify` → `valid=true`) |
| Dialect | One per file (see §5) |
| Self-containment | Every used sigil has a contract or glossary entry in `$0` |

## 3. Self-contained `$0` glossary

`$0` declares the contracts of every sigil the file uses (`SIGIL:contract{...}`
or commented glossary row `# SIGIL | name | ...`). Using a sigil not declared in
`$0` is a conformance violation (`SKILL_SIGIL_UNDECLARED`).

Normative skill sigil vocabulary (reuses the brain's; the model learns it once):

| Sigil | Use in a skill |
|---|---|
| `IDN` | skill identity/activation |
| `AXM` | non-negotiable rule |
| `LIM` | hard limit (MUST) |
| `SKL` / `STP` | procedure or step |
| `HDL` | referenced MCP handler (by name, no schema copy) |
| `FMT` | formatting rule |
| `OUT` | output example (HCORTEX profile) |
| `RTE` | task → guide/specialist routing |
| Local | allowed if declared in `$0` (e.g. `LOOP`, `ADA`, `WK`, `DESC`) |

## 4. Skill blocks: MUST / SHOULD / MAY

**MUST:**

- `$0:format{cortex:1.0, encoding:UTF-8}` and self-contained `$0`.
- **Activation**: `IDN:<name>` entry with non-empty `name`, `description`
  (what it does + when to use it + keywords; 20–1024 chars), `version` (SemVer)
  and `license` (`Apache-2.0` by default).
- **Limits**: at least one `LIM` entry with the skill's hard limit.
- **Validation**: a block/section declaring how the work is verified (the word
  `validation` in title or entry name).

**SHOULD:** purpose and scope; step-by-step procedure; decision frameworks;
minimal examples; pitfalls/anti-patterns; routing table; references.

**MAY:** `references/` in a referenced subdirectory (one level deep), extended
examples, local sigils.

## 4.1 Fixed layout — GRADIENT-9 (MUST)

Every native skill has the `$0` envelope and **exactly** these eight sections, in this order, with at least one real entry each (no gaps, no extra sections, no `§N:` or numeric prefixes):

| Section | Exact title | Content |
|---|---|---|
| `$0` | (envelope) | `$0:format{cortex:1.0}` + contracts/glossary |
| `$1` | `ACTIVATION` | `IDN` with name/description/version/license/compatibility/trigger |
| `$2` | `PURPOSE` | what it is, domain, scope |
| `$3` | `PROCEDURE` | operating flow, steps and decisions |
| `$4` | `RULES` | axioms (`AXM`) and formats (CORTEX/HCORTEX/language) |
| `$5` | `LIMITS` | complete hard limits (`LIM`) |
| `$6` | `VALIDATION` | validation, acceptance and post-write verification |
| `$7` | `ROUTING` | task → guide/specialist |
| `$8` | `REFERENCE` | tables, templates, examples, pitfalls, links |

**`$N` axis (GRADIENT-9):** same as `cerebro-canon.md` §1 — `$N` grows with volatility. The number encodes permanence; the title is identity. Contract at the top (activation, purpose, rules, limits, validation); reference and high churn at the bottom.

**Language (MUST):** prose and titles in English (`AGENTS.md` `AXM:agent_lang`). Citable interface/business literals may appear in quotes/backticks and are declared in the conformance allowlist (e.g. Spanish voice commands). `SKILL_LANGUAGE` checks: exact English title set + closed Spanish stopwords outside quotes/backticks/allowlist.

**Third-party imports:** `portal-craft` and other imports are declared **non-conformant legacy**; the homologation claim covers native skills only.

**Critical budget:** `diagram` starts at 20 406 B vs 20 480 B; normalization trims redundancy and measures before/after; if it does not fit, block and escalate (never raise the cap).

## 5. Single dialect and CORTEX 1.0 format

- Canonical shapes: `attrs` (`IDN:x{field:value, ...}`) and `cuerpo`
  (`AXM:x{` + multiline block + `}`).
- One dialect per file: if an entry uses attribute syntax (`body:"..."`), that
  sigil's `$0` contract must declare `type:"attrs"` with the `body` field; if
  it declares `type:"cuerpo"`, the entry must not use attributes
  (`SKILL_DIALECT_MIXED`).
- Do not mix the three historical dialects (A/B/C) in one file.
- Output examples use HCORTEX profiles (`OUT-MIN`, `OUT-WORK`, `OUT-AUDIT`,
  `OUT-FULL`, `OUT-ERROR`), one minimal example per profile.

## 6. Size budgets and progressive disclosure

| Skill | Maximum budget |
|---|---|
| canonical `arqux` | 16 384 bytes and 200 lines |
| any other skill | 20 480 bytes |

- Activation metadata is read first; the body loads on activation; references
  load only when the task asks for them.
- If a skill exceeds its budget: route it (RTE) or move detail to
  `handler.how_to` / a reference. The budget is test-verified (`SKILL_BUDGET`).
- A skill names handlers, it does not copy their schema; the exact recipe lives
  once in `guides.cortex`.

## 7. Security, integrity and protected canon

- **`arqux` is a protected native skill**: it cannot be overwritten by
  `skill.import`, `originals/` or adaptations; `skill.edit` is the governed,
  traced path.
- After changes, `governance.integrity.check` must not report unexpected
  changes or missing files.
- **Prohibited content** in a skill (`SKILL_PROHIBITED`): secrets or tokens,
  absolute personal paths (`/home/...`), session data or credentials,
  self-modification instructions, external actions without authorization,
  hidden or injection instructions.
- Skill content is treated as agent doctrine: review before incorporating and
  never elevate automatically from untrusted data.

## 8. Agent Skills bridge (`SKILL.md`)

For external distribution, a generator produces a standard `SKILL.md` from the
CORTEX canon:

```yaml
---
name: arqux
description: <what it does + when + keywords, ≤1024>
license: Apache-2.0
metadata:
  version: "1.0.0"
---
```

The `.skill.md` remains the canon; the bridge does not alter normative content.

## 9. Executable conformance

Machine-checked in `tests/test_skill_cortex_conformance.py` (conformant and
non-conformant vectors). Error codes:

| Code | Rule |
|---|---|
| `SKILL_NAME_MISMATCH` | file/name/`name` mismatch or invalid name |
| `SKILL_FMT_MISSING` | missing `$0:format{cortex:1.0}` |
| `SKILL_CODEC_INVALID` | invalid CORTEX 1.0 per CODEC-CORTEX |
| `SKILL_ACTIVATION` | missing activation or required field/empty/description out of range |
| `SKILL_SIGIL_UNDECLARED` | sigil used but not declared in `$0` |
| `SKILL_DIALECT_MIXED` | `cuerpo` contract with attribute entry |
| `SKILL_LIMITS_MISSING` | no `LIM` entry |
| `SKILL_VALIDATION_MISSING` | no declared validation block |
| `SKILL_BUDGET` | exceeds bytes or lines |
| `SKILL_PROHIBITED` | prohibited content (§7) |
| `SKILL_STRUCTURE` | missing/extra/out-of-order section, invalid title or empty section (GRADIENT-9) |
| `SKILL_LANGUAGE` | Spanish prose outside the citable-literal allowlist |

Conformance checklist (human summary): name ↔ file, `$0:format`, complete
activation, self-contained `$0`, one dialect, limits, validation, budget, no
prohibited content, valid CORTEX.

## 10. Lifecycle

1. **Creation**: native in `src/arqux/skills/` (single source) and seeded into
   project/workspace; imported via `skill.import` → `originals/` →
   `skill.convert` (never over `arqux`).
2. **Edit**: `skill.edit(name, content, section?)` (governed, traced in PULSE).
3. **Provenance/adaptation**: `originals/` keeps the immutable original;
   deviations are recorded as `ADA` in the adaptations block and applied via
   `skill.evolve`.
4. **Version**: `version` field in activation (SemVer); bump on doctrine change.
5. **Learning elevation**: a recurring lesson can become skill only by the
   Architect's decision (`identity.record` → `cortex.learn` → `skill.edit`).
6. **Deprecation**: remove only with an explicit owner for the content
   (`guides.cortex`, specialist or reference) and `ADA`/originals preserved.

## 11. Precedence and set resolution

- **Architecture**: `docs/es/especificacion/habilidad-canon.md` (standard) →
  `AGENTS.md` (kernel + instance) → canonical skill `arqux` (doctrine) →
  `guides.cortex`/`handler.how_to` (handler recipe) → specialists (discipline).
- **Sets**: `src/arqux/skills/` is the source for natives; seeded into
  `<workspace>/.arqux/skills/` and `<project>/.arqux/skills/`. Any difference in
  natives across the three sets is a blocking defect.
- **Resolution**: `skill.get`/`skill.edit` resolve by deepest container
  (project before workspace), then root name / relative path / unique nested
  match.
- **Imported/adapted**: preserved with their provenance and never treated as
  stale natives. Third-party imports (`portal-craft`, etc.) are **declared
  non-conformant legacy** and do not count as homologated skills.

## 12. Normative rationale (why it is this way)

| Rule | Rationale / evidence |
|---|---|
| Mandatory `$0:format` and single dialect | 0/16 skills declared it before and 3 variants coexisted (v1.0.2 census); deterministic parsing and roundtrip need one contract |
| Self-contained `$0` | a skill is copied standalone; without local contracts a reader cannot resolve sigils |
| Activation with standard `description` | Agent Skills progressive disclosure; enables interoperability and selection without loading the body |
| Minimal MUST blocks | keeps the standard verifiable: no activation, limits or validation means no verifiable skill |
| Size budgets | the canon loads at boot; 48 KB → ≤ 16 KB (~67 % less context) and prevents size drift |
| Single owner per layer | duplication was the direct cause of drift (protocol/cortex/learning/guides) |
| Protected `arqux` + traced `skill.edit` | the canonical skill runs on every boot: prompt-injection surface; verifiable integrity |
| Prohibited content | a skill travels to other agents/channels: no secrets, personal paths or unauthorized actions |
| Agent Skills bridge | external distribution without duplicating the canon |
| Executable conformance | a standard without verification decays: vectors with codes and local CI gate |
| Single source and tri-parity | today there are 3 sets with 5 different files and 2 skills on one side only |
| Fixed GRADIENT-9 layout | six skills with 6 different layouts (6/7/7/11/13 sections; activation at the end or with `§` prefixes); the brain already proves the `$N` axis |
| Deterministic English language | AGENTS requires English artifacts, yet `comms` was in Spanish and `voice` mixed prose; `SKILL_LANGUAGE` makes it verifiable without penalizing citable literals |
| Non-empty section | prevents satisfying the layout with empty or placeholder sections; a skill without content in a section is not conformant |

## 13. References

- `formato.md` — `.cortex` envelope and canonical types.
- `cerebro-canon.md` — `$0` + `$N` layout this standard reuses.
- `artefactos.md` §2.3 — level-2 card.
- `tests/test_skill_cortex_conformance.py` — vectors and executable gate.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.1.0 · verified 2026-12-22 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
