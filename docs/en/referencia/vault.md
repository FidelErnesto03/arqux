---
doc_type: reference
status: normative
version: 1.0.0.post2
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

Creates or reuses the master key `~/.config/arqux/vault.key` (32 bytes, 0600),
an empty vault and index, a deny-all policy, and records policy/usage integrity.
Re-running over a non-empty vault is refused unless `--reinit-empty` is
confirmed on a TTY. `arqux vault verify` must return `ok`, `entries=0` and
`key_mode=0600`.

## Adding and using

```bash
arqux vault set JENKINS_PASS --note "deploy tst"
arqux vault import .config/credentials
arqux vault exec --only JENKINS_ -- jenkins-cli build ARTVERT/job
arqux vault request JIRA_TOKEN --reason "LAB-311 lookup"
arqux vault fulfill VRQ-...
```

`--only`/`--keys` are mandatory. Shells and unauthorized binaries are denied.
`get --reveal` is human-only and requires a TTY.

### Execution-channel identity

`vault exec` requires a verified actor. When an MCP client launches its
terminal outside the server process, that terminal inherits neither
`ARQUX_AGENT_ID` nor `ARQUX_EXECUTION_KEY`. The agent must request the binding
from the read-only handler:

```text
secret.exec_env({path:"EXPERTA"})
```

It returns `agent`, `project`, `scope`, `session`, `execution` and a `shell`
line; it never returns values or executes commands. Then, in the terminal:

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
daily quota, expiry, human-only reveal, kill switch (`disable`) and PULSE audit
by key name.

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

`secret.list` and `secret.verify` are in `READ_ALLOWLIST`: project management
consumes them through the portal bridge with `schema_version:1`, pagination,
counts and no values. The **Credentials** tab supports human add, edit and
delete through a same-origin token-guarded `POST`; the value travels only in
the body, is never returned, logged, or kept in UI state. This is the
Architect's surface, not an agent channel: policy and `vault exec` are
unchanged. Portal writes do not require a TTY because the local browser is the
human interface; the residual risk is still the same OS user. The portal reads
metadata as an auditor; MCP agents still need a `read_metadata` rule to list.

## Limits

The master key and the same OS user are the boundary. A process running as that
user can read the key; policy is cooperative. No per-user/container isolation is
in scope. Rotation is local: it does not revoke the secret in the external
system.

## Typed credentials (v2)

Each credential declares its shape and keeps every field encrypted inside the same entry:

| `kind` | Fields |
|---|---|
| `token` | `token` |
| `user_password` | `username`, `password` |
| `client_secret` | `client_id`, `client_secret` |
| `private_key` | `private_key`, `passphrase?` |
| `connection_string` | `dsn` |

The index (`vault.index`, `schema_version=2`) exposes `kind` and field **names**; never values. `secret.list` keeps v1 read compatibility (`compatible_schema_versions=[1,2]`).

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

`arqux vault migrate` converts legacy entries (`value`) to `kind=token`/`fields.token` idempotently, rotates `.bak` and leaves the index at `schema_version=2`. The encrypted envelope version and its AAD are unchanged (backward compatibility).

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0 · verified 2026-12-10 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
