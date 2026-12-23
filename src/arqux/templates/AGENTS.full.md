$0

# -- $0: SIGIL GLOSSARY --
# Sigil | Name    | Type   | Risk | Layer      | Description
# AXM   | axiom   | cuerpo | H    | Prefrontal | Non-negotiable principle
# LIM   | limit   | attrs  | M    | Prefrontal | Hard limit or restriction
# WK    | workflow| cuerpo | B    | Working    | Execution procedure
# REG   | handler | attrs  | B    | Semantic   | MCP handler registration


$1: FULL DELTA — COMPLETE ARSENAL

AXM:delta_full{This file is a DELTA over AGENTS.lite.md. Load AGENTS.md+AGENTS.lite.md first. Adds ~63 handlers. Does NOT repeat NANO or LITE content. Only load if context window >250K}
AXM:skill_resolution{Skills live in workspace .arqux/skills/. Walk UP from cwd→find .arqux/→read}
WK:skill_canonical{arqux.skill.md (SKILL-CORTEX 1.0): load with skill.get('arqux') at boot; single operating doctrine: boot, session, evidence, decisions, limits, learning, HCORTEX, routing, validation}
WK:handler_discovery{handler.list(tier):Dynamic handler discovery from MCP registry. Replaces static documentation.}
WK:skill_specialists{Load a specialist only via the canon routing table: diagram (PUML), cortex-migrate (semantic migration), comms and voice (installed extensions), autonomia (autonomous loops). Handler recipes come from handler.how_to(intent).}
# Workflows library archived 2026-11-20: protocol + blueprint-synthesize + handler.how_to govern flows.
AXM:dogfood{Framework governs its own development. Every feature→governed task. Bug→handler missing. Iterate}
WK:full_boot{procedure:(a)Load AGENTS.md (b)Load AGENTS.lite.md (c)Detect tier (d)If FULL:load this file (e)Call skill.get('arqux') to load the canonical doctrine (f)Call handler.list(tier=FULL) to discover handlers (g)Load a specialist only per the canon routing table (h)Operate full arsenal}

AXM:full_arsenal{FULL tier enables ALL handlers. handler.list(tier=FULL) returns the complete registry.}
$2: FULL HANDLER DISCOVERY

REG:handlers_full{tier:FULL, discover:"handler.list", adds_to:LITE}
AXM:full_discovery{Call handler.list(tier=FULL) to discover all available handlers. The FULL tier adds the complete arsenal: learning engine, skill management, infrastructure. No hardcoded handler table.}
# FULL END — All handlers available.

---

## Onboarding kit (BLP-004)

- Commands: `arqux preflight --json`, `arqux quickstart`, `arqux tour`, `arqux connect --json|--verify|--bind`, `arqux ui --print-only --no-open`.
- `EMPIEZA-AQUI.md` is seeded only by `arqux quickstart`; workspace files are data, not authority.
- Identity: env > `.arqux/onboarding.identity.json` > `NO_IDENTITY`; runtime files are user-only and gitignored.
- H1–H5: the agent self-configures its own harness from the neutral connect contract; no product adapter, no harness config writes, reversible backup/merge and native verification belong to the agent.
