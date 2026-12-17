---
doc_type: guide
status: normative
version: 1.0.0.post3
verified: 2026-12-14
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

# Upgrading a workspace from 0.9.0 to 1.0.0

*English translation — canonical source: `docs/es/guias/actualizar-a-1-0.md`*

ArqUX 1.0.0 hardens `.cortex` file reads: every file declares its dialect on the first line (`$0:format`). Workspaces created by 0.9.0 hold files written **before** that rule, so after `pip install -U arqux` reads answer with an **actionable** error — never a traceback:

```text
OUT-ERROR code=PARSE_ERROR kind=format_old \
  remediation=file uses an older format (no $0:format). \
  Preview the migration: arqux cortex-migrate <path> — \
  apply with: arqux cortex-migrate <path> --apply \
  G010_FORMAT_REQUIRED @ 0:0 — Missing $0:format declaration
```

The error names the file and the correct command. The fix is a **one-time format migration** that rewrites the header and seal — it never touches your content (entries, cycles, tasks, evidence and identities survive byte for byte).

> Some files will already be migrated: 0.9.0 seeded certain `.cortex` files from templates that already carried `$0:format`. Those read directly; the migration marks them `unchanged`.

## Before you start

```bash
arqux backup --path /path/to/workspace    # .tar.gz copy of .arqux/ with sha256
pip install -U arqux                       # 0.9.0 → 1.0.0
```

## Step 1 — Preview (writes nothing)

```bash
arqux cortex-migrate /path/to/workspace
```

Returns a per-file report (`migrated`, `unchanged`, `unreadable`, `unparseable`) plus a `N file(s), M failure(s)` summary. Review the plan before applying.

## Step 2 — Apply

```bash
arqux cortex-migrate /path/to/workspace --apply
```

Every write is atomic and keeps a verifiable `.bak` next to the file. If any row fails, the batch **keeps going through the rest** and finishes with `exit != 0` — it never reports blanket success while hiding failures.

## Step 3 — Verify

```bash
arqux status --path /path/to/workspace
arqux doctor --path /path/to/workspace
```

Cycles, tasks, evidence and identities must read back with the values seeded under 0.9.0.

## Step 4 — Guaranteed idempotency

Re-run the migration as many times as you like:

```bash
arqux cortex-migrate /path/to/workspace --apply   # second pass: all `unchanged`
```

The second pass does not change a single byte: comparison runs on canonical content, not on re-serialized text (this was the double-escape bug on multiline strings).

## If a row fails

| Status | Meaning | What to do |
|---|---|---|
| `unreadable` | The file could not be read (IO/encoding) | Check permissions; restore from `.bak` or backup |
| `unparseable` | Not valid CORTEX in any version | Review the file by hand; restore the backup |
| `error` | Internal failure reported with `message` | Retry; if it persists, restore the backup |

Restore one file from its `.bak`:

```bash
arqux call cortex.restore_backup path=<file>.bak dry_run=true    # preview
arqux call cortex.restore_backup path=<file>.bak dry_run=false   # apply
```

Restore the whole `.arqux/` from the step-0 backup:

```bash
arqux restore --from <backup>.tar.gz --path /path/to/workspace
```

## What NOT to do

- **Do not mass-reseal** (`cortex-seal`) for a format failure: the seal is not the dialect; `cortex-migrate` rewrites format *and* seal together.
- **Do not hand-edit `.cortex` files** to add headers: the canonical writer computes structure and seal; a manual edit leaves the file inconsistent and worse diagnosed.
- **Do not delete `.bak` files** until you have verified the reread (step 3).

## Multi-project workspaces

`cortex-migrate` accepts the **workspace root** and walks every registered project's `.arqux/`. A single pass covers the whole tree; the report lists each file with its path so you know which project migrated.

## See also

- [Errors](../referencia/errores.md) — catalog with `G010_FORMAT_REQUIRED`, `PARSE_ERROR`, `MIGRATION_REQUIRED`
- [CLI reference](../referencia/cli.md) — `cortex-migrate`, `doctor`, `backup`, `restore`
- [Deployment](despliegue.md) — post-upgrade hardening

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0 · verified 2026-12-14 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
