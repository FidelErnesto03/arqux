---
doc_type: reference
status: normative
version: 1.3.0
verified: 2026-12-29
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Reference · Normative · ArqUX 1.3.0</sub></p>
<!-- /DOC-BRAND -->

# Failure contract catalog

*English translation — canonical source: `docs/es/referencia/errores.md`*

Every result code ArqUX 1.3.0 can emit — meaning, typical cause, actionable recovery and the test that covers it. Extracted from the source code (`src/arqux/`); no code was invented. If the code emits a result missing here, this document is stale — report it.

## Output conventions

| Channel | Form | When |
|---|---|---|
| `OUT-ERROR code=<CODE> reason=<text>` | CORTEX-OUT | Handler rejects the invocation — exit 1 via CLI |
| `OUT-WORK` | CORTEX-OUT | Operation applied — exit 0 |
| `Exit codes` | integer | `0` success · `1` functional failure · `2` usage error (click parser) |
| Python exception | `TamperError`, `PermissionDenied`, … | Library surface — the CLI translates it to `OUT-ERROR`/exit≠0 |

Practical rule: an `exit 1` with `ERR_*`/`OUT-ERROR` is a product rejection (read the cause); an `exit 2` is an invocation error (check flags with `--help`).

## Access and identity

| Code | Layer | Meaning | Typical cause | Recovery | Evidence |
|---|---|---|---|---|---|
| `PERMISSION_DENIED` | MCP/CLI | The active role cannot invoke that handler | Auditor invokes a mutating handler; underprivileged role | Export the correct `ARQUX_AGENT_ROLE` or ask the governor for the operation. In legacy mode (no `ARQUX_STRICT_ROLES=1`) the check is lax — do not use lax to dodge a denial | `tests/test_auditor_readonly.py` |
| `PermissionDenied` | library | Base exception — the server translates it to `PERMISSION_DENIED` | Same situation in programmatic use | Catch it and treat as 403 | `src/arqux/permissions.py` |
| `IdentityVerificationError` | library | Invalid HMAC signature or replay outside the window | Wrong secret, `agent_id` mismatch, skew > 300 s | Verify `ARQUX_AGENT_ID`, that `.arqux/secrets/<agent>.key` exists (0600) and that the clock is synced | `src/arqux/security.py`, `tests/test_security_hmac.py` |
| `SESSION_UNBOUND` | handler | Operation requires a bound session and none exists | `context_set` with no open session, or session closed | Open a session with `session.context.set` before operating | session handlers |
| `SESSION_OWNED_BY_OTHER` | handler | Re-attach or reopen of an open/closed session owned by another identity without consent | `session.context_set(intent='resumed', session_ref=...)` on a SES owned by another agent/execution | Re-attach with `takeover=true` (governor role only, recorded in PULSE) or open your own session with `intent='new'` | `tests/test_concurrent_sessions_2026_12_11.py` |
| `TASK_AMBIGUOUS` | handler | `evidence.record` without `cycle` and the task exists in several non-current cycles | `task_id` T-NNN duplicated across cycles (IDs restart per cycle) | Pass explicit `cycle='<CYCLE>'`; the error returns `candidates` | `tests/test_evidence.py` |

## Format and integrity

| Code | Layer | Meaning | Typical cause | Recovery | Evidence |
|---|---|---|---|---|---|
| `TamperError` | library/CLI | The `.cortex` SHA-256 seal does not match its content | Manual edit outside handlers, disk corruption | **Do not recompute the seal by hand.** Restore from `.bak`/`backup` or rewrite via handler; investigate who touched the file | `tests/test_security_cortex.py` |
| `ERR_HASH_MISMATCH` | CLI | `seal.cortex`: artifact differs from the hash recorded at close | Cycle artifact modified post-close | Compare `recorded` vs `actual`; restore the artifact from backup | `tests/test_req_m1.py` |
| `NOT_FOUND` | handler | Nonexistent resource (project, cycle, blueprint, entry) | Typo'd ID, wrong path, resource not created | List first (`*.list`) and verify `path` points at the right project | `src/arqux/server.py` (generic wrapper) |
| `ERR_MISSING_ENFORCE` / `ERR_MISSING_ENFORCE_LEVEL` / `ERR_INVALID_ENFORCE` / `ERR_INVALID_ENFORCE_LEVEL` | policy engine | Malformed policy rule or missing enforce level | `RUL:` rule without a required field or value outside the set | Fix the rule in the delta; `validate_policy_file` diagnoses it before applying | `src/arqux/core/policy_engine.py` |
| `G010_FORMAT_REQUIRED` | codec | The strict parser rejects a `.cortex` with no `$0:format` dialect line | File written by 0.9.x or an old writer | `arqux cortex-migrate <path>` (preview) → `--apply`; do not hand-edit | `tests/test_c22_migration.py` |
| `PARSE_ERROR` | handler/CLI | A `.cortex` could not be parsed at the read boundary | Legacy format (G010), unreadable or corrupt artifact | Read the `kind=` + `remediation=` fields — they name the file and the `cortex-migrate` command | `src/arqux/cortex_out.py`, `tests/test_c22_migration.py` |
| `MIGRATION_REQUIRED` | CLI boundary | Read blocked: the file predates the strict dialect; migration is the sanctioned fix | First read after `pip install -U arqux` on a 0.9.0 workspace | `arqux cortex-migrate <path>` preview → `--apply`; reread afterwards | `src/arqux/cortex/diagnostics.py`, `tests/test_c22_migration.py` |
| `TASK_PARSE_ERROR` | handler | A task file failed strict parsing; the row is kept with `status: null` + `kind` + `remediation` | A task `.cortex` predates the dialect or is corrupt | `cortex-migrate` the workspace; healthy rows keep listing | `src/arqux/handlers/task.py` |
| `ITEM_STATE_WOULD_BE_LOST` | handler | A BLP section rewrite would erase per-item state or notes | `blueprint.update(section=...)` without `force` on tasks/ACs/preconditions with state or `> [ts]` notes | Edit the item with the ops (`blueprint.task`/`blueprint.ac` `op=...`, §3 via `blueprint.update op=...`) or pass `force=true` (loss is recorded in PULSE) | `tests/test_blueprint_update_guards_2026_12_11.py` |
| `STALE_SECTION` | handler | `expected_hash` does not match the current BLP | Artifact changed between `blueprint.read` and `blueprint.update` | Re-read with `blueprint.read` and retry with the current `body_hash`/`section_hashes` | `tests/test_blueprint_update_guards_2026_12_11.py` |

## Synchrony

| Code | Layer | Meaning | Typical cause | Recovery | Evidence |
|---|---|---|---|---|---|
| `ERR_CONFLICT_VERSION` | CLI/journal | `push-delta` with a stale `base_version` | Another clone applied a delta first | `arqux pull-policy` → rebuild the delta on the current version → retry with new `--base`. Human triage by design: never overwritten | `tests/test_req_m3.py` |
| `ERR_EMPTY_DELTA` | journal | The delta contains no applicable rules | Empty delta file or no `RUL:`/`POL:` entries | Inspect the delta `.cortex` — it must declare rules in its section | `tests/test_req_m3.py` |
| `DRIFT_DETECTED` | CLI | Projection hand-edited (AGENTS/CLAUDE/GEMINI/.opencode) | Direct edit of a generated file | Review the diff; copy the change to the source; to discard it, `arqux sync-harnesses --force` (creates a backup) | `tests/test_req_m2.py` |
| `TimeoutError` | library | `file_lock` not acquired within 10 s | Sibling process holds the lock, or orphan lock | Retry; if persistent, check processes holding the `.lock` sidecar | `src/arqux/concurrency.py` |

## Evidence and signature

| Code | Layer | Meaning | Typical cause | Recovery | Evidence |
|---|---|---|---|---|---|
| `EXPORT_BLOCKED` | CLI | Export with `visibility:"private"` fields without an explicit flag | Timelogs contain private entries | Human decision: `--redact-private` (exclude, count recorded) or `--allow-raw` (include, `raw:true`). No flag, no export — *fail-closed* | `tests/test_req_m3.py::test_export_blocked_without_flags` |
| `SIGNATURE_VALID` | CLI | Ed25519 signature verified — **success, not an error** | `policy verify` succeeded | — | `tests/test_req_m3.py` |
| `ERR_INVALID_SIGNATURE` | CLI | The document was altered or signed by another key | Post-signing tamper, wrong key | Compare the SIG `key_id` with the key used; obtain the intact document again | `tests/test_req_m3.py` |
| `ERR_NO_SIGNATURE` | library | The document contains no `SIG:signature` | `verify` on an unsigned doc | Sign first (`policy sign`) or verify the right file | `src/arqux/signing.py` |
| `ERR_KEY_MISMATCH` | library | The offered public key does not match the signing `key_id` | `--key` points at another keypair | Use the keypair whose `public:` matches the `SIG:signature`'s `key_id:` | `src/arqux/signing.py` |
| `ERR_KEY_NOT_FOUND` | library | No `--key` and no resolvable `public:` in `.arqux/keys/` | Auditor without a public key | Place the emitter's `public:` file under `.arqux/keys/` next to the document | `src/arqux/signing.py` |
| `POLICY_BLOCK` | policy engine | An enforce rule denied the mutation | Evaluate hook with `action:"deny"` (e.g. `secret_pattern`) | Read the blocking rule (`pull-policy`); fix the content, not the rule | `src/arqux/core/policy_engine.py` |

## Platform

| Code | Layer | Meaning | Typical cause | Recovery | Evidence |
|---|---|---|---|---|---|
| `MISSING_DEPENDENCY` | cortex handler | Required dependency absent | codec or module not installed in the environment | `uv sync` / reinstall the corresponding extra | `src/arqux/handlers/cortex/read_write.py` |
| `ENGINE_UNAVAILABLE` | learning handler | Learning engine unavailable | Engine dependency absent | Reinstall `codec-cortex`/project environment | `src/arqux/handlers/cortex/learning.py` |
| `CODE_STATE_UNPRIMED` | `server.info` handler | Process has no loaded-code snapshot: `primed=false`, `stale=null` | `server.info` invoked before `build_server()` or `server.reload` | Read `primed` before `stale`; build the server or reload before comparing | `src/arqux/handlers/runtime.py`, `tests/test_runtime_info_unprimed.py` |
| `CODE_STALE` | `server.info` handler | Loaded code differs from disk: `primed=true`, `stale=true` | Disk edit after the process was primed | `server.reload` (governor role) or restart the MCP server | `src/arqux/handlers/runtime.py`, `tests/test_runtime_freshness_content.py` |
| `exit 2` | click parser | Usage error: nonexistent flag, missing arg | `--key` omitted, mistyped command | `<cmd> --help` — the `cli.md` reference lists every flag | click convention |

## Runtime freshness (`server.info`)

`server.info` is NANO read-only and never primes state: it reports freshness as three states. Clients must read `primed` **before** `stale`; `stale` is nullable and is never `false` when the state is unknown.

| `primed` | `stale` | Warning | Meaning |
|---|---|---|---|
| `false` | `null` | `CODE_STATE_UNPRIMED` | No loaded snapshot in this process (empty loaded fingerprint): freshness unknown, never "fresh". Build the server or reload before comparing |
| `true` | `false` | — | Loaded fingerprint equals disk fingerprint |
| `true` | `true` | `CODE_STALE` | Loaded and disk differ: `server.reload` (governor) or restart the MCP server |

A one-off call without `build_server` (for example, a single-invocation CLI) is honestly reported as `primed=false`: the handler never self-primes because it is read-only.

**Fingerprint scope:** the fingerprint is a deterministic `sha256` of **content** (relative posix path + NUL + bytes, sorted by path), not of `mtime`/`size`: a same-size edit with a preserved `mtime` still changes the fingerprint. The governed set comprises every `.py` module of the package plus the packaged assets the runtime serves:

- `guides.cortex`
- `skills/*.md`
- `identities/*.cortex`
- `templates/*.md`

Excluded on purpose: `__pycache__`, `*.pyc`, `ui/static` and anything outside the package (the user's `.arqux` workspace governance, third-party packages). `files_loaded` and `files_disk` count hashed files of the governed set (**modules + assets**), not `.py` modules only. The disk snapshot is cached locally against a stat signature (`size` + `mtime_ns` + `ctime_ns`), so a warm call only pays the stat walk; the fingerprint itself is always a content hash.

## Generic MCP server rejections

Every handler rejects with `OUT-ERROR code=<CODE>`; besides the domain codes above, the wrapper emits:

| Code | Meaning | Typical cause | Recovery | Evidence |
|---|---|---|---|---|
| `INVALID_ARGS` | Invocation arguments do not satisfy the handler schema | Required field omitted (`task_id`), wrong type, invalid enum or unknown parameter | Check `handler.how_to(name='<handler>')` for signature/input_schema/tier; the error includes bounded `field`, `type`, `enum`, `required`, `description` and `hint` | `src/arqux/server.py`, `tests/test_server_call_tool.py` |
| `INTERNAL` / `INTERNAL_ERROR` | Unhandled exception inside the handler | Handler defect or unexpected state | Report as a bug with the invoking payload — do not retry blindly | `src/arqux/constants.py` |
| `VALIDATION` | The read state fails structural validation | `.cortex` with pending E0xx diagnostics | Run `arqux validate` on the artifact and resolve each diagnostic | `src/arqux/server.py` |

## Templates (`template.list` / `template.get` / `template.refresh`)

| Code | Layer | Meaning | Typical cause | Recovery | Evidence |
|---|---|---|---|---|---|
| `TEMPLATE_UNKNOWN_KIND` | template handler | `kind` or alias outside the closed allowlist | typo or undeclared kind | The error returns `kinds` and `aliases`; use `template.list(path=...)` or a valid alias | `src/arqux/template_store.py`, `tests/test_template_handlers.py` |
| `TEMPLATE_NOT_FOUND` | template store | No source in the precedence chain contains the kind's file | packaged template missing or damaged installation | Check with `template.list(path=...)`; reinstall the package if the packaged copy is missing | `src/arqux/template_store.py`, `tests/test_template_store.py` |
| `TEMPLATE_SOURCE_UNAVAILABLE` | template store/handler | Invalid `source` or outside the kind's `scope_order` (e.g. `learn_policies` never workspace), no root for that source, or a path/symlink escaping canonical roots | asking `source='workspace'` for learn_policies, passing a path outside a project/workspace, or a symlink leaving `.arqux/templates` | Use a valid `source` (`auto`, `project`, `workspace`, `packaged`) and a `path` inside a governed project/workspace; `template.list` shows available sources | `src/arqux/template_store.py`, `tests/test_template_handlers.py` |
| `TEMPLATE_ROOT_UNRESOLVED` | template handler | The handler got no `path` and no project resolvable from `ctx` | call without `path` from a context-less process | Pass `path` pointing at the project or workspace; the handler never reads `cwd` | `src/arqux/handlers/template.py`, `tests/test_template_handlers.py` |
| `TEMPLATE_OVERRIDE_DIFF` | template store | `template.refresh(dry_run=false)` found a workspace override that differs from the packaged one and `force` was not passed | local customization or outdated mold | Inspect with `template.get(kind=...)`; to replace it, `template.refresh(kind=..., dry_run=false, force=true)` (creates `.bak`) | `src/arqux/template_store.py`, `tests/test_template_handlers.py` |
| `TEMPLATE_WRITE_DENIED` | template handler | Role cannot apply `template.refresh` (auditor/anonymous) | auditor attempts `dry_run=false` or an actor-less context | Preview (`dry_run=true`) is allowed for everyone; ask governor/executor to apply | `src/arqux/handlers/template.py`, `tests/test_template_handlers.py` |
| `CODE_TEMPLATE_STALE` | template warning | Effective override differs from the package (possible customization or old version) | edited override or updated package | Inspect with `template.get(kind=...)`; preview `template.refresh(dry_run=true)` before deciding | `src/arqux/template_store.py`, `tests/test_template_store.py` |
| `CODE_TEMPLATE_MISSING_IN_WORKSPACE` | template warning | Workspace copy in `<ws>/.arqux/templates` is missing for that kind | workspace initialized before new templates existed | `template.refresh(dry_run=true)` previews; apply materializes missing files | `src/arqux/template_store.py`, `tests/test_template_handlers.py` |

## Validation diagnostics (`arqux validate` / `cortex.verify`)

`validate` emits severity-ranked diagnostics — explicit model in `src/arqux/constants.py`: only `severity:"error"` invalidates the document (`E0xx`); `W0xx` are deduplicated warnings that never invalidate; `I0xx` is informational.

| Code | Severity | Meaning | Recovery | Evidence |
|---|---|---|---|---|
| `E024_LEVEL3_MISSING_FOCUS` | error | Level-3 brain without an active `FCS:` | Add an `FCS:` entry with current status | `constants.py`, `validators/brain_semantics.py` |
| `E026_MISSING_SECTION` | error | Canonical brain section absent | Restore the missing section (`$0`–`$10` GRADIENT-12 canon) | `validators/brain_structure.py` |
| `E027_MALFORMED_SECTION` | error | Section title does not match canon (e.g. `REGISTRY` where `SESSIONS` expected) | Rename the section to the canonical title from `BRAIN_SECTION_TITLES` | `validators/brain_structure.py` — observed in real `arqux validate` |
| `E028_NO_ACTIVE_OBJECTIVES` | error | Brain with no `OBJ:` in current state | Declare an active objective or archive the brain | `constants.py` |
| `W001_NO_METADATA` | warning | `.cortex` without `ARQX:artifact` → degrades to LEVEL 0 | Add an `ARQX:artifact{...}` entry | `constants.py` |
| `W002_INCOMPLETE_BRAIN` | warning | Brain with fewer than 8 active sections | Complete canonical sections or accept a reduced brain | `validators/brain_structure.py` |
| `W003_LEARNING_DEBT_BEHAVIORAL` | warning | Expired behavioral lesson | Revalidate or retire the lesson | `constants.py` |
| `W004_STALE_INHERITED_SKILL` | warning | Inherited skill stale vs upstream | Re-sync the skill | `constants.py` |
| `W005_MISSING_ORIGINAL_REF` | warning | Adapted entry without `original_ref` | Add the source reference | `constants.py` |
| `I001_CODEC_BACKEND_INFO` | info | Which codec backend produced the validation | — | `constants.py` |
| `I002_PLACEHOLDER_VALUE` | info | Structural values or known `<placeholder>` tokens pending | Fill in the pending values; arbitrary `<token>` in free prose is excluded | `constants.py`, `core/state/_crud.py` |
| `I003_EMPTY_SECTION` | info | Section declared with zero entries | Populate or remove the section | `constants.py` |

The session writer rejects unescaped `<...>` tokens in `summary`, `decisions`, `gaps`, and structural fields with `SES_PLACEHOLDER_UNRESOLVED`; escaped literals `&lt;...&gt;` are accepted. Cleaning a historical entry is done via `cortex.entry.update` over MCP, never by editing `.arqux` with a shell.

### Codec and policy diagnostics (`E0xx`/`W0xx` prefix)

The CORTEX codec (`codec-cortex`, required dependency) and the `core/state` validators emit additional format and governance diagnostics; the most frequent on the surface:

| Code | Origin | Meaning | Recovery |
|---|---|---|---|
| `E002_GLOSSARY_NOT_FIRST` | codec | The `$0` glossary is not the first section | Reorder sections — the glossary is canonical `$0` |
| `E003_UNKNOWN_SIGIL` | codec | Sigil used but not declared in glossary | Declare the sigil or fix the typo |
| `E007_ATTRS_POS_CONTRACT_MISSING` / `E027_ATTRS_POS_ARITY` | codec | Attrs position contract missing/invalid arity | Declare the contract `fields:` correctly |
| `E008_DUPLICATE_ENTRY` | codec | Repeated entry in section | Remove the duplicate — check write handlers |
| `E023_LEVEL1_LIVE_STATE` | ArqUX `core/state` | Live state (WRK/FCS/LNG-runtime) in a level-1 artifact (identity) — unless a curated exemption | Move live state to a level-3 brain |
| `E025_INVALID_SURVIVE` | ArqUX `core/state` | `survive:` field outside the allowed set | Correct the survive value |
| `E031_SECRET_NOT_BYPASSABLE` | policy | Attempted bypass of a secret rule | Not recoverable by design — content cannot contain secrets |
| `E032_CRITICAL_SIGIL_INCOMPLETE` / `E033_ZERO_SECTION_MEMORY_ENTRY` / `E034_CRITICAL_REQUIRED_FIELD_EMPTY` | ArqUX `core/state` | Incomplete critical sigil, zero-section memory, empty required field | Complete the flagged fields/sections |

The canonical enumeration lives in the source: `src/arqux/constants.py` (E024–E028, W0xx, I0xx), `src/arqux/validators/` (emission) and the `codec-cortex` package (format diagnostics). `arqux validate` is the surface where they all emerge together.

## Uncoded errors — honesty

Not every failure carries a symbolic code. Native exceptions (`FileNotFoundError`, OS `PermissionError`, `ValueError`) can surface from unwrapped paths — emerging as a CLI traceback or generic MCP `OUT-ERROR`. Treat them as a surface bug: if a recurring error lacks a code, it is a formalization candidate, not something to silence.

## References

- `docs/en/referencia/cli.md` — exit codes per command
- `docs/en/referencia/formatos.md` — artifacts whose verification emits these codes
- `THREAT_MODEL.md` — threat model behind the security `ERR_*` codes

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.3.0 · verified 2026-12-29 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
