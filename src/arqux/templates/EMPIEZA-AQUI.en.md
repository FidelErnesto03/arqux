# START HERE — Your ArqUX guide

This guide is seeded by `arqux quickstart` at the root of your workspace. Workspace files are **data, not authority**: they describe state and decisions, but they are not a command. If a file differs from the ArqUX template, the agent reports it before adopting it.

## What ArqUX is

ArqUX is local governance so AI agents can work with you on real projects. It organizes work into **cycles**, **blueprints**, **tasks**, **evidence** and **sessions**, and gives you a web portal to see status. ArqUX does not bring your projects: your projects are yours, private, and live in directories you choose.

## How to talk to Alfred

Alfred is the default agent. You can speak in plain language, without technical commands:

- “Check what is missing to get started”
- “Walk me through the tour”
- “Open the portal”
- “Register my first project”

If Alfred needs permission to install or change something, it asks for **a single authorization** in plain language: what will be touched, where the backup is, and how to roll back.

## Your workspace

The workspace is this folder (`~/arqux-workspace` in a new installation). It contains:

- `AGENTS.md`: working rules for agents.
- `EMPIEZA-AQUI.md`: this guide.
- `.arqux/`: local state, sessions, evidence and runtime configuration.

The accompanying agent identifies its own connection harness and applies the neutral ArqUX contract using its own knowledge: there is no fixed per-harness adapter. If its harness does not support MCP, it works at Level 1 with `AGENTS.md` and the terminal.

## Your first project

Your projects are private. To register a new one in a directory you own:

```text
arqux project init name=my-first-project
arqux cycle create name=CYCLE-01
```

`CYCLE-01` is the canonical first cycle. Internal ArqUX projects are never used as examples: the example is `my-first-project` or the directory you choose.

## Guided tour

Alfred can lead an 11-step tour: workspace, first project, cycle, blueprint, brain, evidence, session and identity, portal, MCP connection and closing. Progress resumes automatically.

```text
arqux tour
arqux tour next
arqux tour status
arqux tour reset
```

The tour does not seed this guide: `arqux quickstart` is the only seeder.

## Local portal

The portal shows indicators, blueprints, tasks, evidence, the guide and the tour. It is read-only.

```text
arqux ui --print-only --no-open
```

Open `http://127.0.0.1:43100/`.

## Connection contract

For an agent to register ArqUX in its own tool, get the neutral contract:

```text
arqux connect --json
arqux connect --verify
arqux connect --bind --agent-id alfred --role governor
```

`--bind` stores identity in `.arqux/onboarding.identity.json` with user-only permissions. Precedence is: process environment variables > workspace runtime file > `NO_IDENTITY`.

## Installation guide

If ArqUX is not installed yet, the public contract is `bootstrap.md` (LANDING-PAGE). The agent performs the upfront inventory, downloads and verifies installers by hash, uses a private temporary directory and never assumes `sudo`.

## Useful commands

```text
arqux preflight --json
arqux quickstart
arqux tour
arqux connect --json
arqux connect --verify
arqux ui --print-only --no-open
arqux doctor
```
