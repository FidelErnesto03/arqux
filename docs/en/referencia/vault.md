---
doc_type: reference
status: normative
version: 1.0.0.post3
verified: 2026-12-10
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Reference · Normative · ArqUX 1.0.0</sub></p>
<!-- /DOC-BRAND -->

# Per-project credential vault

Encrypted safe for a project's credentials. Values live only in
`<project>/.arqux/vault/vault.enc`; the index (`vault.index`) and MCP handlers
expose metadata, never values.

## Initialization

```bash
cd <project>
arqux vault init
```

Creates or reuses the master key `~/.config/arqux/vault.key` (32 bytes, 0600,
`O_CREAT|O_EXCL|O_NOFOLLOW`), an empty vault and index (`schema_version=3`), a
deny-all policy when missing, and records integrity. Re-running over a non-empty
vault is refused unless `--reinit-empty` is confirmed on a TTY. If `vault.enc`
exists without a master key, initialization **fails closed** with
`VAULT_KEY_MISSING` and never regenerates the key. The portal offers the same
onboarding from the same-site human UI (`POST /api/vault_init` with confirmation);
the key never crosses HTTP. `arqux vault verify` must return `ok`, `entries=0`
and `key_mode=0600`.

## Adding and using

```bash
arqux vault set JENKINS_PASS --note "deploy tst"
arqux vault import .config/credentials
arqux vault exec --only JENKINS_ -- jenkins-cli build ARTVERT/job
arqux vault request JIRA_TOKEN --reason "LAB-311 lookup"
arqux vault fulfill VRQ-...
```

`--only`/`--keys`, `--bind` or `--binding` select credentials. The executor
injects **all** fields per `kind` and `env_map`, validates variable names against
the denylist (`VAULT_ENV_FORBIDDEN`), rejects collisions (`VAULT_ENV_COLLISION`)
and authorizes via policy/grant **before decrypting**. Shells and unauthorized
binaries are denied. `get --reveal [--field F]` is human-only and requires a TTY.

### Bindings and agent ergonomics

A binding declares which credentials and variables an execution needs; it never
contains values or identity:

```bash
# Kind-driven: inject the fields with their effective env_map
arqux vault exec --bind JIRA -- python deploy.py

# Explicit per-field alias (repeatable)
arqux vault exec --bind JIRA:username=JU,password=JP -- python deploy.py

# Persisted profile (bindings.cortex, BND sigil) created by CLI TTY or portal
arqux vault binding add JIRA_DEPLOY --credential TEST_JIRA=username:JU,password:JP
arqux vault exec --binding JIRA_DEPLOY -- python deploy.py

# Plan without decrypting or executing (decision, rule/grant and variable names)
arqux vault exec --binding JIRA_DEPLOY --explain -- python deploy.py
```

`secret.use_plan({credential|binding, command})` returns the same plan over MCP
(read-only, metadata-only, outside `READ_ALLOWLIST`); `secret.exec_env` adds
`ready_invocation` to the binding line. The execution capability is not persisted
in history, logs or PULSE. `secret.kinds` / `GET /api/secret_kinds` publish the
kind catalog (fields, secret/multiline flags and `env_map` defaults).

### Execution-channel identity

`vault exec` requires a verified actor. When an MCP client launches its
terminal outside the server process, that terminal inherits neither
`ARQUX_AGENT_ID` nor `ARQUX_EXECUTION_KEY`. The agent must request the binding
from the read-only handler:

```text
secret.exec_env({path:"EXPERTA"})
```

It returns `agent`, `project`, `scope`, `session`, `execution`, `shell` and
`ready_invocation`; it never returns values or executes commands. Then, in the
terminal (or copying `ready_invocation` without persisting it to history):

```bash
export ARQUX_AGENT_ID=... ARQUX_EXECUTION_KEY=exec-...
arqux vault exec --path . --only JENKINS_ -- jenkins-cli build ARTVERT/job
```

On Windows PowerShell the binding is set with
`$env:ARQUX_AGENT_ID="..."; $env:ARQUX_EXECUTION_KEY="exec-..."`; the `shell`
field returned by `secret.exec_env` already uses the active OS syntax.

The handler requires the `exec-<key>-<digest>.cortex` context to exist and the
agent/project to match; otherwise it fails with `VAULT_IDENTITY_REQUIRED` or
`VAULT_IDENTITY_MISMATCH`. Policy still decides keys, binaries and quota. Do
not reuse another session's or project's binding.

## Policy

`.arqux/vault-policy.cortex` is deny-by-default:

```cortex
POL:agent{name:"agent", agent:"jarvis", project:"EXPERTA",
  allow:"exec,request", keys:"JENKINS_*,GITLAB_*",
  binaries:"/usr/bin/jenkins-cli,/usr/bin/python3",
  max_per_day:"20", expires_at:"2027-01-31", status:"current"}
```

Controls: per-agent/project key prefixes, absolute binaries via `realpath`,
daily quota, effective expiry (`expires_at`), human-only reveal, kill switch
(`disable`) and PULSE audit by key name. **All** applicable rules are evaluated: a
rule whose binary is not allowed does not cut evaluation short before trying other
rules or the grant. `--explain` and `secret.policy` include the grant used
(`grant_id`).

The agent name is matched case-insensitively (`Alfred` matches
`agent:"alfred"`); the project is matched exactly. A metadata-only rule does
not authorize `exec`: `policy check` counts active rules, not permissions.

Add or replace a rule (Architect TTY only; resolves real binaries and refreshes
the integrity baseline):

```bash
arqux vault policy add --path . --name agent --agent alfred \
  --allow exec,request --keys 'JENKINS_*,GITLAB_*' \
  --binaries /usr/bin/curl --max-per-day 20 --expires-at 2027-01-31
```

### Policy diagnostics

To see why a rule does not apply without reading the governance file:

```text
secret.policy({path:"EXPERTA", agent:"Alfred", action:"exec",
               key:"JENKINS_USER", binary:"/usr/bin/curl"})
```

It returns `rules`, `decision`, `matching_rule` and per-rule `reasons` (agent,
project, action, key or binary), never values. From the CLI:

```bash
arqux vault policy check --path . --explain --agent Alfred \
  --action exec --key JENKINS_USER --binary /usr/bin/curl
```

## Portal

`secret.list` (v3), `secret.verify` and `secret.kinds` are in `READ_ALLOWLIST`:
project management consumes them through the portal bridge with the current
`schema_version`, pagination, counts and no values. When the vault is not
initialized, the **Credentials** tab shows an actionable onboarding card
(`POST /api/vault_init`, same-site human with confirmation) and retry; it never
gets stuck without "+ New". The UI chooses the kind from `secret.kinds`, builds
dynamic per-field forms (secret and multiline inputs), edits `env_map` and shows
`kind`/fields/variables without values; editing merges without degrading the
kind and `clear_fields` clears only optional fields. `POST /api/secret_set`,
`POST /api/secret_remove` and `POST /api/secret_bindings` are same-origin
token-guarded human writes; the value travels only in the body, is never
returned, logged, or kept in UI state. This is the Architect's surface, not an
agent channel: policy and `vault exec` are unchanged. Portal writes do not
require a TTY because the local browser is the human interface; the residual risk
is still the same OS user. The portal reads metadata as an auditor; MCP agents
still need a `read_metadata` rule to list or plan.

## Limits

The master key and the same OS user are the boundary. A process running as that
user can read the key; policy is cooperative. No per-user/container isolation is
in scope. Rotation is local: it does not revoke the secret in the external
system.

## Typed credentials (v3)

Each credential declares its shape and keeps every field encrypted inside the same entry:

| `kind` | Fields |
|---|---|
| `token` | `token` |
| `user_password` | `username`, `password` |
| `client_secret` | `client_id`, `client_secret` |
| `private_key` | `private_key` (multiline), `passphrase?` |
| `certificate` | `certificate` (multiline), `private_key?` (multiline), `chain?` (multiline), `passphrase?` |
| `connection_string` | `dsn` |

Kinds declare per-field `secret` and `multiline` (canonical LF, tolerates CRLF).
`register_kind(kind_id, fields=[...], env_map_default=...)` extends the catalog
and the UI consumes it dynamically (`secret.kinds`). Multiline fields preserve LF.
The index (`vault.index`, `schema_version=3`) exposes `kind`, field **names** and
`env_map` (variable names only); never values. `secret.list` keeps v1/v2 reading
(`compatible_schema_versions=[1,2,3]`).

`env_map` and bindings validate names (`^[A-Z_][A-Z0-9_]*$`) and reject the
denylist: `ARQUX_*` (identity/security), `DYLD_*`, `PATH`, `LD_PRELOAD`,
`LD_LIBRARY_PATH`, `PYTHONPATH`, `NODE_OPTIONS`, `HOME`, `SHELL`, `BASH_ENV`,
`ENV`, `CDPATH` (`VAULT_ENV_FORBIDDEN`), plus collisions (`VAULT_ENV_COLLISION`).
An existing credential's kind is immutable (`VAULT_KIND_IMMUTABLE`); rotation
replaces only secret fields and preserves the rest. Flat dotenv `import` only
creates `token` (it never infers bundles).

```bash
# Fields via stdin JSON (values never travel in argv)
arqux vault set JIRA --kind user_password --stdin-json <<'JSON'
{"username": "alfred", "password": "..."}
JSON

# Explicit field -> environment mapping for exec
arqux vault set JIRA --kind user_password --stdin-json \
  --env-map username=JIRA_USER --env-map password=JIRA_PASS <<'JSON'
{"username": "alfred", "password": "..."}
JSON

arqux vault exec --only JIRA_ -- some-command
```

## Explicit grants

An Architect grant authorizes use of a project credential and prevails over the agent/key/quota allowlist. It is bound to project+credential+agent+execution+purpose+TTL and, optionally, an absolute binary; it is audited without values.

```bash
arqux vault grant add JIRA --agent alfred --purpose "log hours" --ttl-minutes 60
arqux vault grant list
arqux vault grant revoke GRT-...
```

Precedence: **invariants > grant > policy guardrails > deny**. A grant never authorizes shells (`sh`, `bash`, `env`, `xargs`, `find -exec`), never bypasses the binary allowlist, and never re-enables `disabled`, extends `expires_at`, or skips audit/tamper/0600. From the app it is created via `POST /api/secret_grant` (human same-site).

## Observable and editable policy

- `secret.policy.get` / `secret.policy.list`: structured read with `revision`, no values; require governor/auditor or `read_metadata`.
- CLI: `arqux vault policy get`, `diff --file`, `edit --file` (TTY, `--expected-revision`).
- Portal: `POST /api/secret_policy_update` with `content`, `expected_revision` and `diff`; validates the schema, writes atomically and audits `vault_policy_change`. Invalid, tampered or stale-revision policies fail closed.

## Migration

`arqux vault migrate` converts legacy entries (`value`) to `kind=token`/`fields.token` and v2 entries to v3 idempotently, rotates `.bak` and leaves the index at `schema_version=3`. The encrypted envelope (`VAULT_VERSION=1`) and its AAD (`project:<name>|v:1`) are unchanged (backward compatibility); v3 only adds entry/index version, `env_map` in the index, kind catalog/validation and LF normalization.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0 · verified 2026-12-10 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
