---
doc_type: tutorial
status: informative
version: 1.0.0
verified: 2026-12-12
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Tutorial · Informative · ArqUX 1.0.0</sub></p>
<!-- /DOC-BRAND -->

# Quick start — your first governed workspace in ~10 minutes

*English translation — canonical source: `docs/es/tutorial/inicio-rapido.md`*

You will build an ArqUX workspace from scratch: install the package, initialize governance, register a project with its first cycle and blueprint, and connect a real agent over MCP. At the end, the agent answers questions it can only know by reading the project brain.

## What you need

- Python 3.10+ and ~10 minutes.
- An MCP client (Claude Desktop in the example; any stdio client works).
- Linux or macOS — commands verified on Linux (ArqUX 1.0.0 from source; PyPI may still serve 0.9.x).

## Step 1 — Install ArqUX

```bash
git clone https://github.com/FidelErnesto03/arqux.git
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ./arqux
arqux --version   # 1.0.0
```

You will see version `1.0.0` on the last line.

## Step 2 — Define your identity and initialize the workspace

```bash
export ARQUX_AGENT_ID=alfred
export ARQUX_AGENT_ROLE=governor
mkdir mi-espacio && cd mi-espacio
arqux init
```

You will see:

```text
OUT-MIN workspace=./.arqux governor=Alfred workspace.init ok
```

`arqux init` requires `ARQUX_AGENT_ID`; without it, it stops with
`NO_IDENTITY`. If the role is absent, the first actor is promoted to governor.
`arqux project init` requires `ARQUX_AGENT_ROLE=governor`; with the default
role (`executor`) it returns `PERMISSION_DENIED`.

You just created `AGENTS.md` and `.arqux/`:

```text
mi-espacio/
├── AGENTS.md
└── .arqux/
    ├── meta-brain.cortex   # workspace memory + project registry
    ├── identities/         # 7 role contracts
    └── skills/
```

The project registry lives in `meta-brain.cortex` (`$10 REGISTRY`); no
`projects.cortex` file is created.

> The *agent's* identity comes from its reading of `AGENTS.md`; `ARQUX_AGENT_ID` identifies the operator running governed operations.

## Step 3 — Register a project

```bash
mkdir mi-proyecto && cd mi-proyecto
arqux project init name=mi-proyecto
```

The project is registered as `DOM:mi-proyecto` in
`../.arqux/meta-brain.cortex` and creates `.arqux/brain.cortex` — the project's
governed memory.

## Step 4 — Create the first cycle and its manifest

```bash
arqux cycle create name=CICLO-01
```

You will see:

```text
OUT-WORK cycle_id=CYCLE-01 status=draft ... cycle.create ok id=CYCLE-01 status=draft
```

The cycle is born in `draft`: the template manifest demands real content before hosting blueprints. Use the `cycle_id` returned by the previous command, not the name. Fill it in with one call:

```bash
arqux call cycle.synthesize cycle_id=CYCLE-01 content='$1:{Purpose: validate the governed flow end to end.} $2:{Inside: first cycle and test blueprint. Outside: real work.} $3:{Goal: one blueprint created under governance.} $4:{Rule: writes only via handlers.} $5:{Checkpoints: create cycle, create blueprint. Dates: today.} $6:{Index of cycle blueprints.} $7:{Status: test. Metrics: blueprints created.} $8:{Rule: mutations only via handlers. Rule: close with evidence.} $9:{Quality: real verified outputs.}'
```

You will see:

```text
OUT-WORK cycle_id=CYCLE-01 sections_written=1,2,3,4,5,6,7,8,9 cycle.synthesize ok
```

## Step 5 — Create the first blueprint

```bash
arqux call blueprint.create obj="First test blueprint"
```

You will see:

```text
OUT-WORK blueprint_id=BLP-001 cycle=CYCLE-01 status=draft markers=BLP:TITLE,BLP:1,...,BLP:18 blueprint.create ok
```

The blueprint is an 18-section decision document at `.arqux/cycles/CYCLE-01/blueprints/BLP-001.md` — it exists before anything executes. That is the central idea: architecture is thought before it mutates.

## Step 6 — Connect an agent over MCP

`arqux serve` exposes the governance handlers over stdio. Add the server to your client:

**Claude Desktop** — `claude_desktop_config.json`
(macOS: `~/Library/Application Support/Claude/` · Linux: `~/.config/Claude/`)

```json
{
  "mcpServers": {
    "arqux": {
      "command": "/absolute/path/to/arqux/.venv/bin/arqux",
      "args": ["serve"],
      "cwd": "/absolute/path/to/mi-espacio",
      "env": {
        "ARQUX_AGENT_ID": "alfred",
        "ARQUX_AGENT_ROLE": "governor"
      }
    }
  }
}
```

Replace both paths with the absolute paths of your installation and
`mi-espacio`. UI v0.6 ships in the package and is served by default; add
`"ARQUX_UI_STATIC": "/absolute/path/to/another/build"` only to replace it.

**Any stdio client** must launch `arqux serve` with `cwd` set to `mi-espacio`
and the identity/role variables in `env`. If you run it by hand from
`mi-espacio/mi-proyecto`, go back first:

```bash
cd .. && arqux serve
```

## Step 7 — Governed verification

Restart the client and ask the agent something it **can only know from the brain**:

> What project lives in this workspace, which cycle is open and which blueprint exists?

The agent queries the handlers (`project.status`, `cycle.current`, `blueprint.list`) and answers: project `mi-proyecto`, cycle `CYCLE-01`, blueprint `BLP-001` in draft. That answer is the proof: real context, not guessing.

## It worked if…

- [ ] `arqux init` created `AGENTS.md` and `.arqux/` (exit 0)
- [ ] `.arqux/meta-brain.cortex` registers `DOM:mi-proyecto`
- [ ] `arqux project init` created `.arqux/brain.cortex` in the project
- [ ] `cycle.synthesize` returned `sections_written=1..9`
- [ ] `blueprint.create` returned `blueprint_id=BLP-001`
- [ ] The MCP client lists `arqux` tools and the agent answers with brain data

## What you just learned

- Governance is a directory: `AGENTS.md` + `.arqux/`, no server, no SDK.
- Work is thought before it executes: cycle → manifest → blueprint.
- The agent does not guess: it reads the contract and queries MCP handlers.

## Where to go next

| If you are… | Continue with |
|---|---|
| Exact command reference | [`../referencia/cli.md`](../referencia/cli.md) |
| Error contract | [`../referencia/errores.md`](../referencia/errores.md) |
| Configuration (env vars, paths, permissions) | [`../referencia/configuracion.md`](../referencia/configuracion.md) |
| CORTEX format specification | [`../especificacion/`](../especificacion/) |
| Architecture and decisions | [`ARCHITECTURE.md`](../../../ARCHITECTURE.md) · [`../explicacion/`](../explicacion/) |

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0 · UI v0.6 · verified 2026-12-12 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
