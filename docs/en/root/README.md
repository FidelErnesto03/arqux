<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<!-- /DOC-BRAND -->

# ⬡ ArqUX

**Project governance with AI agents.**

Your agents change. Your projects evolve. Your judgment remains.

ArqUX is an open-source framework for governing your projects with AI agents. Set limits, preserve decisions and review the evidence.

[![Version](https://img.shields.io/badge/version-1.4.0-167A55?style=flat-square&labelColor=050807)](../../../CHANGELOG.md)
[![UI](https://img.shields.io/badge/UI-v0.10.0-2E9C8B?style=flat-square&labelColor=050807)](../../../src/arqux/ui/static/UI-VERSION.json)
[![Status](https://img.shields.io/badge/status-1.4.0-2EC98D?style=flat-square&labelColor=050807)](../../../CHANGELOG.md)
[![License](https://img.shields.io/badge/license-Apache--2.0-2EC98D?style=flat-square\&labelColor=050807)](../../../LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-8FE3C0?style=flat-square&labelColor=050807)](https://www.python.org/)
[![MCP](https://img.shields.io/badge/MCP-governance%20layer-167A55?style=flat-square&labelColor=050807)](https://github.com/FidelErnesto03/arqux)
[![Getting Started](https://img.shields.io/badge/Getting%20Started-guide-2EC98D?style=flat-square&labelColor=050807)](../tutorial/inicio-rapido.md)
[![Handlers](https://img.shields.io/badge/MCP%20Handlers-187-purple)](../../../HANDLERS.md)
[![Agents](https://img.shields.io/badge/agents-7-red)](https://github.com/FidelErnesto03/arqux)
[![Coverage](https://img.shields.io/badge/coverage-74%25-orange)](https://github.com/FidelErnesto03/arqux)
[![CORTEX](https://img.shields.io/badge/CORTEX-persistent%20memory-2EC98D?style=flat-square&labelColor=050807)](https://github.com/FidelErnesto03/codec-cortex)

**Audit. Replay. Query.**

---

## The problem in three lines

Agents forget, improvise, and nobody can prove what they knew when they acted.
Today's agent memory is statistical: probabilistic recall, no integrity, no trail.
ArqUX solves it at the storage layer — not in the prompt.

One decision today can shape several deliveries; if its reason is not kept with
the work, every handoff depends on you again.

## What it is and what it is not

| ArqUX **is** | ArqUX **is not** |
|---|---|
| An open-source framework for governing projects with AI agents | Another platform — it is the layer that makes yours governable |
| A deterministic memory format, byte-exact certified in 5 runtimes | A prompt cache or a collection of system prompts |
| A hash-chained journal with total write ordering | A model replacement — the model reasons, ArqUX governs |
| Identity contracts with axioms, limits and signed evidence | A personality pack or an interface skin |

**Personal edition.** One operator, several agents, one local workspace. Keep using Git, your tests and your task manager. ArqUX governs the work that passes through its protocol; it does not isolate the OS or prevent direct edits. Centralized management and multiuser collaboration are out of scope. For short queries or instructions that rarely change, your assistant’s built-ins may be enough.

**Evidence and closure.** A task marked complete may leave its proof pending; the plan’s closure checks the recorded evidence. Evidence records who ran the test, when, with what result and where the original is; provenance helps you review it, but the final judgment is yours.

## Quick start

**Linux / macOS** (bash/zsh):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install arqux
arqux --version
```

**Windows** (PowerShell):

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install arqux
arqux --version
```

In `cmd.exe` activation is `.venv\Scripts\activate.bat`.

Define the actor before governed operations:

**Linux / macOS**:

```bash
export ARQUX_AGENT_ID=alfred
export ARQUX_AGENT_ROLE=governor
```

**Windows** (PowerShell):

```powershell
$env:ARQUX_AGENT_ID="alfred"
$env:ARQUX_AGENT_ROLE="governor"
```

Without `ARQUX_AGENT_ID`, `arqux init` stops with `NO_IDENTITY`; if the role
is absent, the first actor is promoted to governor. `arqux project init`
requires `ARQUX_AGENT_ROLE=governor`; with the default role (`executor`) it
returns `PERMISSION_DENIED`.

```bash
mkdir arqux-workspace && cd arqux-workspace
arqux init     # creates .arqux/ + AGENTS.md
```

```text
OUT-MIN workspace=./.arqux governor=alfred workspace.init ok
```

```bash
mkdir my-project && cd my-project
arqux project init name=my-project
```

The commands above install the published line from PyPI (`pip install arqux`);
to work on the source code, clone the repository and run `python -m pip install ./arqux` inside the checkout.

Your agent joins by reading the governance contract — not by guessing:

```bash
opencode --instructions "$(cat ../AGENTS.md)"
```

## What 1.0 does

| Capability | Verifiable fact |
|---|---|
| Governance over MCP | MCP handlers: session, cycle, blueprint, evidence, identity, timelog |
| Protocol | State, blockers and next legal step; a draft plan cannot be claimed and a rejection says what is missing |
| Identity contracts | 7 identities with explicit axioms and limits; `arqux wake --identity` delivers state and rules in <1500 tokens (REQ-08) |
| CORTEX memory | Canonical format byte-exact certified in 5 runtimes |
| Sealed integrity | `seal.cortex` with per-artifact SHA-256; `arqux cortex-verify` detects tampering (REQ-03) |
| Multi-harness | `sync-harnesses` projects to `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.opencode/`; `drift-check` detects manual edits (REQ-07) |
| Exportable evidence | `evidence export` packages spans into `bundle.cortex`; `policy sign/verify` signs pure Ed25519 (REQ-11, REQ-12) |
| Authoritative journal | `push-delta`/`pull-policy` with deterministic ordering and `ERR_CONFLICT_VERSION` on conflict (REQ-13) |
| Measured quality | Full Linux suite in CI (Python 3.10–3.12); Windows/macOS portability smoke + `arqux init` in CI; 2 voice prototype modules skip at import when the extra is absent |

## Local portal

`arqux ui` opens a local read/review surface over the same handler registry the MCP
exposes. The Review desk lets you compare governance entries, discuss a proposed change and verify the result. See the [Spanish guide](../../es/guias/mesa-de-criterio.md). UI v0.10.0 ships in the package and is served by default; `ARQUX_UI_STATIC`
is only an override for a different build.

## Supported agents

- **Level 1 — files (universal):** any agent that can read `AGENTS.md` and write `.cortex`.
- **Level 2 — MCP (full):** any Model Context Protocol client.

Codex, OpenCode, Gemini CLI, z.ai, Qwen, Devin: they share no runtime or model — they share `.arqux/`.

## Documentation

| If you came to… | Start at |
|---|---|
| Evaluate a governed handoff | [Run the version-pinned CLI exercise](../../../examples/handoff-evaluation/README.md#english) · [Cite the tested release](../../../CITATION.cff) |
| See the product | [arqux.ai](https://arqux.ai/) · [Walkthrough](https://arqux.ai/walkthrough/) · [Reference](https://arqux.ai/reference/) |
| Evaluate the product | [`../README.md`](../README.md) — English documentation portal (canonical ES: [`../../es/README.md`](../../es/README.md)) |
| Learn by doing | [`../tutorial/inicio-rapido.md`](../tutorial/inicio-rapido.md) |
| Look up CLI, errors, configuration, formats | [`../referencia/`](../referencia/) |
| Read the CORTEX specification (ES, source corpus) | [`../../es/especificacion/`](../../es/especificacion/) |
| Audit evidence and compliance | [`EVIDENCE.md`](EVIDENCE.md) · [`../../es/guias/evidencia-y-cumplimiento.md`](../../es/guias/evidencia-y-cumplimiento.md) |
| See the full MCP surface | [`../../../HANDLERS.md`](../../../HANDLERS.md) |
| Understand the architecture and the whys | [`ARCHITECTURE.md`](ARCHITECTURE.md) · [`../explicacion/`](../explicacion/) |

## Security · Contributing · License

- Vulnerability reporting: [`SECURITY.md`](SECURITY.md)
- How to contribute: [`CONTRIBUTING.md`](CONTRIBUTING.md)
- **Apache-2.0** license: [`../../../LICENSE`](../../../LICENSE)

---

**⬡ ArqUX** — Audit. Replay. Query.

```text
The file is the protocol.
The Q is the journal.
Your data stays on your ground.
```

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
