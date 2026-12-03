# diagram.skill.md — PlantUML Diagram Production Protocol

**Version:** 2.0.0 · **Engine:** PlantUML 1.2024.5 (`~/.arqux/bin/plantuml.jar`, Java 17)
**Purpose:** Produce correct, validated PUML diagrams for ArqUX standard documents — fast, agent-first.
**Scope:** All `.puml` files and embedded ` ```puml ` blocks in governed documents (BLP, MANIFEST, task docs, HCORTEX, audits).

---

## 1. DECISION TABLE — pick the type in 10 seconds

| You need to show… | Type | Template | Typical ArqUX use |
|---|---|---|---|
| Who calls whom, protocol flow, request/response | **sequence** | §5.1 | Handler flows, MCP call chains, session lifecycle |
| Process, workflow, algorithm, steps with decisions | **activity** | §5.2 | BLP §5/§8 flows, pipelines, gate logic |
| System parts and their connections | **component** | §5.3 | Architecture, module maps, portal dataflow |
| Lifecycle / status of one entity | **state** | §5.4 | BLP status machine, task states, session states |
| Actors ↔ system features (requirements view) | **usecase** | §5.5 | Permissions model, role capabilities |
| Software deployed on hardware/nodes | **deployment** | §5.6 | Infra topology, environment maps |
| Code structure: classes, types, relations | **class** | §5.7 | Data models, contract shapes |

Rules of thumb:
- One diagram = one question. If you need "and also…", split it.
- Prefer **sequence** for agent/human interactions, **activity** for governed processes, **component** for static architecture.
- Prohibited types: mindmap, gantt, wireframe, ditaa, nwdiag (not renderable by our pipeline guarantees).

---

## 2. RENDER PIPELINE — how diagrams actually render here

| Path | Command / call | Notes |
|---|---|---|
| MCP validate+render | `cortex.render.diagram(source, format="svg")` | **Primary.** Auto-wraps `@startuml/@enduml` if absent. Returns SVG/PNG or error detail. |
| MCP batch validate | `cortex.render.validate_file(path)` | Validates every PUML block in a file → D1–D5 checklist. |
| CLI | `arqux render-diagram file.puml --format svg` | Fallback without MCP. `arqux setup-plantuml` installs the jar. |
| Portal | `POST /api/plantuml/{svg\|png}` body `{"source": "…"}` or `GET /api/plantuml/{fmt}/{base64}` | serve-ui strips or wraps delimiters automatically. |

**Version anchor:** everything MUST render on **PlantUML 1.2024.5**. See §7 for gated syntax.
**Golden rule:** `AXM:validate_before_embed` — NEVER embed a PUML block in a document without a successful `cortex.render.diagram` (or `validate_file`) first. Unvalidated diagrams block document review.

---

## 3. TWO MODES — ATOMIC vs EMBEDDED

### 3.1 ATOMIC — standalone `.puml` file

Use when: the diagram is a reusable asset, too big for inline, or rendered to `.svg` alongside.

- **Location:** `<doc-dir>/diagrams/` (audit convention) or next to the document.
- **Naming:** `NN-kebab-name.puml` inside `diagrams/` (e.g. `01-context.puml`), or `<doc>_NN_<name>.puml` beside a doc.
- **Required:** `@startuml` / `@enduml` delimiters, metadata comments (§3.3).
- **Render:** `arqux render-diagram x.puml --format svg` → keep `.svg` next to source when the doc references the image.

### 3.2 EMBEDDED — fenced block inside `.md` / `.cortex`

Use when: the diagram lives inside a governed document (BLP §5/§8/§9, MANIFEST, task docs).

- **Fence:** ` ```puml ` (portal + GitHub + PlantUML server all recognize it). ` ```plantuml ` also works.
- **Delimiters:** ALWAYS write `@startuml` / `@enduml` — required by `validate_file` extraction and portability. The render pipeline tolerates their absence; do not rely on it.
- **Force the type** when the content is ambiguous: `@startuml sequence`, `@startuml activity`, `@startuml component`, etc.
- **Size:** one screen. If it needs scrolling, split into two diagrams or go atomic.

### 3.3 METADATA HEADER (mandatory in both modes)

Immediately after `@startuml`, before any element:

```puml
@startuml sequence
' @name: blp_006_s5_session_close
' @description: Session close handler sequence
' @category: architecture
' @tags: session,handlers
' @version: 1.0.0
```

- `@name` format: `<doc>_<section>_<short_desc>` (e.g. `blp_001_s5_create_flow`). Bump `@version` on every revision.

---

## 4. CANONICAL ARQUX STYLE — copy-paste preamble

Optional but recommended for polished diagrams (proven in `docs/internal/arqux-product-audit-2026-12-02/diagrams/`). Place right after the metadata comments:

```puml
!theme plain
title <Diagram title — replace me>
skinparam backgroundColor #FFFFFF
skinparam defaultFontName "SansSerif"
skinparam rectangle { BackgroundColor #F7FAF8 BorderColor #167A55 FontColor #12211B }
skinparam actor { BackgroundColor #EAF5EF BorderColor #167A55 }
```

- `!theme plain` works on our jar (bundled theme). Do NOT use `!theme` names that require stdlib downloads (`!include` of remote themes is not available offline).
- Keep diagrams monochrome-friendly: color only for meaning (errors, external systems, gates).

---

## 5. TEMPLATES — validated skeletons (plantuml 1.2024.5)

Replace `<…>` placeholders. Delete what you don't need — never leave empty placeholders in shipped diagrams.

### 5.1 SEQUENCE — interactions, protocols, handler flows

```puml
@startuml sequence
' @name: tpl_sequence_flow
' @description: <one line>
' @category: architecture
' @tags: <tags>
' @version: 1.0.0

participant "Caller" as C
participant "Handler" as H
participant "Store" as S

C -> H : request <what>
activate H
H -> S : read/write <what>
S --> H : result
H --> C : response <what>
deactivate H

note right of H : <key invariant or side effect>
@enduml
```

Essentials: participants auto-declare on first use; explicit `participant/actor/boundary/control/entity/database/collections/queue X as A`; groups `alt/else`, `opt`, `loop`, `par`, `break`, `critical`, `group label [sub]` … `end`; activation `activate/deactivate`, shortcuts `++` `--` `**` `!!`, `autoactivate on`, `return`; notes `note left/right/over [of] X` … `end note`; divider `== text ==`; delay `...`; arrows `->` solid, `-->` dotted, `<-`/`<--` reverse-read, `->x` lost, `->o`/`o->` async, `<->` bidir, `-[#red]>` colored, `\n` inside message text OK.

### 5.2 ACTIVITY — processes, workflows, algorithms

```puml
@startuml activity
' @name: tpl_activity_flow
' @description: <one line>
' @category: process
' @tags: <tags>
' @version: 1.0.0

start
:Receive request;
if (Valid?) then (yes)
  :Process item;
  fork
    :Notify channel A;
  fork again
    :Update ledger;
  end fork
else (no)
  :Reject with reason;
  stop
endif
:Emit result;
stop
@enduml
```

Essentials (beta syntax — the only one to write): actions `:label;` auto-sequence in order; `start`/`stop`/`end`; conditionals `if (…) then (…) … else (…) … endif`, `elseif`, `switch/case/endswitch`; loops `repeat … repeat while (…) is (…) not (…)`, `while (…) … endwhile` (both verified on 1.2024.5); parallel `fork`/`fork again`/`end fork` or `end merge` (`{or}`/`{and}` labels); `split`; backward path `backward:` inside repeat/while; `break`; connectors `(A)` + `detach`/`kill`; groups `group`/`partition`/`package`/`rectangle`/`card` `{ … }` (braces!); swimlanes `|Lane| … |Other|`; notes `note left/right/floating … end note`; action color `<<#palegreen>>`; arrows can carry text `-> label` and color `-[#blue,dashed]->`.

### 5.3 COMPONENT — architecture, modules, connections

```puml
@startuml component
' @name: tpl_component_map
' @description: <one line>
' @category: architecture
' @tags: <tags>
' @version: 1.0.0

package "ArqUX" {
  [Portal UI] as UI
  [serve-ui API] as API
  [MCP Registry] as MCP
  database ".arqux/ state" as ST
}

UI --> API : GET /api/*
API --> MCP : handlers
API --> ST : reads

note right of MCP : 123 handlers · read-only surface for portal
@enduml
```

Essentials: elements `[name]`, `component name`, `() "iface"`, `interface`, plus `node`, `package { }`, `folder`, `frame`, `cloud`, `database`, `agent`, `entity`, `control`, `boundary`, `collections`, `queue`, `rectangle`; links `--` association, `..`/`-->`/`..>` dependency family — add `left to right direction` for horizontal layout; direction keywords `-left->` `-right->` `-up->` `-down->` (use sparingly); notes `note top/left/right/bottom of X` or floating `note as N … end note` + `X .. N`; colors `#Color` after declaration; `skinparam componentStyle uml2|uml1|rectangle` (uml2 is default since 1.2020.13).

### 5.4 STATE — lifecycles, status machines

```puml
@startuml state
' @name: tpl_state_machine
' @description: <one line>
' @category: lifecycle
' @tags: <tags>
' @version: 1.0.0

[*] --> Draft
Draft --> Ready : declare ready
Ready --> InProgress : claim
InProgress --> Done : verify ACs
InProgress --> Blocked : obstacle
Blocked --> InProgress : re-delegate
Done --> [*]
Blocked --> [*] : cancel

note right of Blocked : requires Architect review or re-delegation
@enduml
```

Essentials: `[*]` pseudo-states; `state "Long Name" as alias`, `state Name { … }` composite (nested `A.B` refs, `[H]`/`[H*]` history, `--`/`||` concurrent regions); stereotypes `<<choice>>`, `<<fork>>`, `<<join>>`, `<<start>>`, `<<end>>`, `<<entryPoint>>`, `<<exitPoint>>`, `<<history>>`, `<<history*>>`, `<<inputPin>>`, `<<outputPin>>`, `<<expansionInput>>`, `<<expansionOutput>>`, `<<sdlreceive>>`, `<<sdlsend>>`; arrows `-->`/`->` with `-down-> -left-> -right-> -up->`; `hide empty description`; transition labels `: event`; notes anywhere.

### 5.5 USECASE — actors ↔ features

```puml
@startuml usecase
' @name: tpl_usecase_scope
' @description: <one line>
' @category: requirements
' @tags: <tags>
' @version: 1.0.0

left to right direction
actor "Architect" as ARCH
actor "Executor agent" as EXE

rectangle "ArqUX governance" {
  usecase "Manage cycles & BLPs" as UC1
  usecase "Verify & audit" as UC2
  usecase "Close session" as UC3
}

ARCH --> UC1 : governs
EXE --> UC1 : executes
EXE --> UC2 : verifies
EXE --> UC3
UC1 ..> UC2 : includes
@enduml
```

Essentials: actors `:Name:` or `actor Name as A`; usecases `(name)` or `usecase name as (alias)`; links `-->` association, `..>` include, `<|--` extend; group with `package`/`rectangle { }`; stereotypes `<<Human>>` etc.; multi-line descriptions inside `"…"` with `--` `..` `==` `__` separators; `left to right direction` almost always wanted.

### 5.6 DEPLOYMENT — software on nodes/hardware

```puml
@startuml deployment
' @name: tpl_deployment_env
' @description: <one line>
' @category: infrastructure
' @tags: <tags>
' @version: 1.0.0

node "Workstation" {
  artifact "ARQUX .venv" as VENV
  node "serve-ui :43100" {
    artifact "portal dist" as DIST
  }
  database ".arqux/ brains" as BRAIN
  VENV --> DIST
  VENV --> BRAIN
}

cloud "External" {
  artifact "GitHub / Jira" as EXT
}
DIST ..> EXT : optional sync
@enduml
```

Essentials: elements `node`, `artifact`, `database`, `cloud`, `folder`, `frame`, `rectangle`, `agent`, `component`, `usecase`, `card` (verified on 1.2024.5), `stack`, `storage`, `person`, `file`, `label`, `hexagon`, `circle`, `boundary`, `collections`, `queue`, `control`, `entity`, `interface`, `package`, `process`; long descriptions `element name [ … ]` (multi-line, `----`/`====`/`....` separators); nest elements inside `node { }` to show deployment; links `--` `..` `~~` `==` plus typed `--*` `--o` `--+` `--#` `-->>` `--0` `--^` `--(0` and bidirectional `-0-` `-0)` `-(0-` `-(0)`; `left to right direction`.

### 5.7 CLASS — code structure, types, relations

```puml
@startuml class
' @name: tpl_class_model
' @description: <one line>
' @category: design
' @tags: <tags>
' @version: 1.0.0

class "CortexOUT" {
  +ok: bool
  +fields: dict
  +{static} error(msg): CortexOUT
}

interface "Handler" {
  +run(ctx): CortexOUT
}

CortexOUT ..|> Handler
package "arqux.handlers" {
  class "blueprint.read" <<handler>>
  class "cycle.close" <<handler>>
}
blueprint.read --> CortexOUT : returns
@enduml
```

Essentials: `class X { +field : type \n +method() }` — visibility `+ - # ~`, `{static}`/`{abstract}` modifiers, `<<stereotype>>`; also `interface`, `enum`, `package { }`, `note`, `abstract class`; relations `<|--` extends, `<|..` implements, `*--` composition, `o--` aggregation, `-->` dependency, `..>` weak dependency — dotted variants with `..`; cardinality `"1" *-- "many"`; generics `List~T~`; non-letter names → `as` alias or `"quotes"`; `hide empty members`; `left to right direction`.

---

## 6. CROSS-TYPE CHEATSHEET

| Need | Syntax |
|---|---|
| Title | `title Text` (after `@startuml`) |
| Header/footer | `header Text` / `footer Text` |
| Force diagram type | `@startuml sequence` (or activity/component/state/usecase/deployment/class) |
| Direction | `left to right direction` (structural types only) |
| Comment | `' text` — anywhere, own line preferred |
| Bold/italic/mono (creole) | `**b**` `__u__` `//i//` `""mono""` — inside labels/notes |
| HTML in labels | `<b>…</b>` `<color:red>…</color>` — works in most labels |
| Scale | `scale 1.5` / `scale width 400` |
| Hide element | `hide name` / `show name` / `remove name` |
| New page | `newpage` — **PROHIBITED** (breaks single-image embed) |
| Autonumber | `autonumber` — **PROHIBITED** (style rule) |
| Global skin | `skinparam global …` — **PROHIBITED**; style per-element or via §4 preamble |

---

## 7. VERSION ANCHOR — PlantUML 1.2024.5 (verified on local jar)

**Verified working:** all §5 templates; `!theme plain`; creole (`**b** //i// ""m"" __u__`); activity `partition`/`group`/`swimlanes`/`fork`/`end merge`/`repeat … repeat while`/`while … endwhile`/connectors `(A)`/`backward`; `card` element in deployment; `' @name:` metadata comments after `@startuml`; typed `@startuml <type>` headers.

**Verified FAILING — do not use:**
- Emoji icons `<:white_check_mark:>` / `<<icon>>` actions — parse error on 1.2024.5.

**Gated — verify before use:**
- `label`/`goto` in activity — experimental upstream; avoid.
- JSON data blocks on component/deployment — recent feature; avoid unless verified.
- `allowmixing`/`allow_mixing` directive — recent; avoid.
- `!include` / remote `!pragma` resources — no network guarantee; avoid.
- `teoz` pragma (`!pragma teoz true`) — works, but changes layout engine behavior; use only if needed.

**Prohibited regardless of version:** `skinparam global`, `box`, `newpage`, `autonumber`, `skinparam monochrome`, mindmap/gantt/wireframe/diitaa/nwdiag types.

---

## 8. VALIDATION LOOP — the agent path

1. **Draft** from the §5 template of the chosen type (decision table §1).
2. **Write** to target: `.puml` file (atomic) or fenced block (embedded).
3. **Validate:** `cortex.render.validate_file(path=<file>)` for files; for a snippet use `cortex.render.diagram(source=<puml>, format="svg")`.
4. **Fix** every reported error; re-validate. Do not proceed on warnings you don't understand.
5. **Checklist D1–D5:**
   - D1 delimiters `@startuml`/`@enduml` present and matching
   - D2 metadata header present (@name/@description/@category/@tags/@version)
   - D3 `cortex.render.diagram` returns OK
   - D4 arrows/decisions express the complete flow — no dead ends unexplained
   - D5 no prohibited directives/types (§6, §7)
6. **Extra T-checks:** text outside PUML ≤10% of the section; no prose duplicating what the diagram already specifies (the diagram IS the spec).
7. **Embed** per §3 mode rules.

---

## 9. PITFALLS — field-tested failures

| # | Error | Fix |
|---|---|---|
| P1 | `note` on the SAME line as an action/message | Put the note on its OWN line after the action (safest across versions) |
| P2 | Multi-line note without `end note` on PlantUML <1.2025 | Single-line notes, or open `note …` and close with `end note` |
| P3 | Unicode arrows/dashes (`→`, `—`, `¿`) in labels | ASCII only: `->`, `-`, plain words |
| P4 | Literal `\n` inside participant/state names | Names: ASCII, ≤30 chars, no `\n`, no parens — detail goes in messages/notes |
| P5 | Message text split across lines | One message per line; shorten or use `\n` inside the text |
| P6 | `repeat` nested 3+ deep | Max 2 levels; restructure or split diagram |
| P7 | Bullets (`-`, `*`) inside notes | Commas: `item1, item2, item3` |
| P8 | Special chars `():` in participant names | Quote the name `"Bob()"` or use a simple alias |
| P9 | Standalone text line in sequence diagram | Everything must be a message, note, or `==` divider |
| P10 | Missing `end` for groups (`alt`, `loop`, `fork`…) | Every opener needs `end`/`endif`/`endwhile`/`end fork`/`endswitch` |
| P11 | `{` `}` unbalanced in partition/state/package | Braces must pair inside the block |
| P12 | Wrong fence tag ` ```plantuml ` vs ` ```puml ` inconsistencies across docs | Standardize on ` ```puml ` |
| P13 | `@enduml` missing → whole doc render fails | Delimiters always, both modes |
| P14 | Emoji icon actions `<:name:>` / `<<icon>>` | Parse error on 1.2024.5 — use text labels instead |

---

## 10. STANDARD-DOCUMENT RULES — where PUML is mandatory

Per `cortex.skill.md` (`AXM:puml_mandatory`): every **BLP-NNN.md** MUST carry three PUML diagrams — **Context (§5)**, **Technical Design (§8)**, **Operational Design (§9)** — as the primary intent channel between Architect and Executor.

- BLP diagrams: embedded ` ```puml ` blocks inside the BLP body sections.
- MANIFEST.md / cycle docs: embedded blocks for gate evidence.
- Standalone architecture/audit docs: atomic `.puml` + `.svg` under `diagrams/`.
- All of the above governed by THIS skill: decision table → template → validate → embed.

---

## 11. CANONICAL REFERENCES

- ArqUX canonical diagrams: `BLP-001` §5a/§5b/§8/§9 (create_flow, execute_flow, operational, technical).
- Audit diagram set (style reference): `docs/internal/arqux-product-audit-2026-12-02/diagrams/*.puml` — 12 atomic diagrams using the §4 preamble.
- Official syntax: https://plantuml.com (sequence, activity-diagram-beta, component, state, use-case, deployment, class pages) — this skill mirrors those pages, pinned to engine 1.2024.5.
