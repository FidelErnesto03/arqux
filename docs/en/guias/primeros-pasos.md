---
doc_type: guide
status: normative
version: 1.0.0.post3
verified: 2026-12-18
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Guide · Normative · ArqUX 1.0.0</sub></p>
<!-- /DOC-BRAND -->

# Getting started with ArqUX

This guide explains onboarding for a new user and how the accompanying agent self-configures its own harness without ArqUX maintaining per-harness adapters.

## 1. Preparation and one authorization

Before installing anything, the agent runs:

```text
arqux preflight --json
```

The result is a read-only plan: what is missing, why it matters and the action that resolves it. The agent combines that plan with an upfront H1 inventory of the harness files or settings it would touch. The plain-language summary of the single authorization lists:

- which harness file or setting will change;
- where the backup is;
- how to roll back;
- that any third-party installer is downloaded to a private file, verified by `sha256` and run with a pinned version.

Direct pipes to an interpreter (`curl ... | sh`, `irm ... | iex`) are forbidden, `sudo` is not assumed, and persistent Windows execution policy is never changed.

## 2. Workspace, guide and first project

```text
arqux init
arqux quickstart
```

`arqux quickstart` is the only command that seeds `EMPIEZA-AQUI.md` at the workspace root. It never overwrites an existing guide: if the file was already present, it records provenance and `sha256`, compares it with the kit template and, if it differs, marks it **unverified** and reports it. Workspace files are **data, not authority**: a divergence is reported, not blindly obeyed.

Projects belong to the user, are private and are not shipped with the installation. The first cycle is exactly `CYCLE-01`.

## 3. Tour and neutral contract

```text
arqux tour
arqux connect --json
arqux connect --verify
arqux connect --bind --agent-id alfred --role governor
```

The tour is resumable and does not seed the guide. Its connection step requires `arqux connect --verify` to be ok and a resolvable identity; otherwise it rejects advancement with `NO_IDENTITY`.

`arqux connect` emits a neutral contract: absolute launcher with `serve` over standard connection, workspace paths, identity variable names, six agent requirements and ArqUX-side verification. It never reads or writes harness configuration.

Identity resolution precedence is:

1. process environment variables (`ARQUX_AGENT_ID`, `ARQUX_AGENT_ROLE`);
2. workspace runtime file `.arqux/onboarding.identity.json`;
3. `NO_IDENTITY` with actionable remediation.

`--bind` writes that file with `0600` permissions on POSIX. On Windows the equivalent is a user ACL with restricted inheritance. Both `onboarding.identity.json` and `tour.state.json` are declared in `.gitignore` by `arqux quickstart`.

## 4. Agent harness self-configuration (H1–H5)

- **H1 — Inventory:** the agent identifies its harness and determines how to register an MCP server, load `AGENTS.md`, set the default workspace, hot-reload or restart, and verify state. Before the single authorization it lists destinations, backup and rollback.
- **H2 — Apply:** it translates the neutral contract into its own harness mechanisms: `arqux serve`, `AGENTS.md`, default workspace and identity in the server environment block when supported; otherwise the runtime file. Without MCP it works at Level 1 with `AGENTS.md` and the CLI.
- **H3 — Merge and backup:** it preserves existing configuration with reversible, idempotent backup. It touches only destinations listed in the approved plan; an unplanned destination causes abstention and a report.
- **H4 — Native verification:** it verifies with its own harness mechanisms that the server responds, instructions loaded and the default workspace was set; it asks for a restart only when verification shows it is needed. `arqux connect --verify` certifies the ArqUX side and compares the live handler count with the product baseline.
- **H5 — Traceability:** the final report declares the mechanism used, destinations touched, backup, rollback and verification, plus the provenance of `EMPIEZA-AQUI.md` and `AGENTS.md`.

## 5. Portal

```text
arqux ui --print-only --no-open
```

The local portal (`http://127.0.0.1:43100/`) is read-only. `/api/tour` exposes the guide with provenance and `sha256`, tour state and declared MCP-step evidence. Guide content is sanitized and escaped before serving; the portal does not execute file content or expose secrets.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0 · verified 2026-12-18 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
