---
doc_type: reference
status: normative
version: 1.0.0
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

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0 · verified 2026-12-10 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
