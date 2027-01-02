---
doc_type: guide
status: normative
version: 1.4.0
verified: 2027-01-01
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Guide · Normative · ArqUX 1.4.0</sub></p>
<!-- /DOC-BRAND -->

# User profile in ArqUX 1.4.0

The person the agents work with can have their own behavioral contract: `.arqux/users/<user>.cortex`, at the workspace root. The artifact declares `usage:"user-profile"` and a `USR:<user>` descriptor; its `SKL:behavior_<key>` guidelines live in the `$6 LEARNING` section, exactly like an identity. The difference is the subject **and the form**: the identity guides the agent with rules that govern it; the profile **describes the person** — who they are, how they work, what they prefer and how we communicate — in declarative third person. Its entries are not rules for the agent: they are knowledge about the user from which the agent derives conduct — language, style, review protocols, personal-data bounds.

**Guideline semantics:** each `SKL:behavior_*` states a fact or preference **about the person**, in declarative third person and in the agent-artifact language (English by canon): "The user prefers…", "They review every change before it is applied", "She communicates in Spanish". They are not instructions addressed to the agent ("Respond in Spanish", "Always show the exact change"): the imperative belongs to the agent's identity, not to the user's profile. The same rule applies to `when` and `exception`: they describe the situation or the limit of the preference, never an order. Valid example: `The user prefers concise answers led by the result.` Invalid example: `Keep answers concise; lead with the result.`

The profile belongs to **the operating-system user**, keyed 1:1 to the OS login. It lives only in the workspace: never in a project or in packages. The guidelines orient judgment and admit exceptions; they are not canon, they do not raise faculties and they do not replace impact decisions. The review, sealing and audit machinery is the same as [agentic learning](aprendizaje-agente.md); this document covers only what is specific to the profile.

## How the profile is born

`arqux quickstart` offers an optional profile step when initializing a workspace, after preflight:

1. Four curated questions — reply language, preferred style, review protocol and personal-data consent — with closed options. No free text reaches the artifact unvalidated.
2. Each answer selects a deterministic `SKL:behavior_*` template (up to four, the transition batch limit). The whole batch is shown in the terminal and a single confirmation — in the assistant's language — counts as the human review.
3. Confirmation writes through the same sealed plan/commit path as `user_record`: the artifact is created lazily on the first approved write. If the step is skipped — at any question, by answering blank, by cancelling, or in non-interactive mode — init finishes the same and the profile can be completed later with `user_record`.

The step never blocks startup: any failure is reported and execution continues. Without an interactive terminal (stdin without TTY) it is skipped entirely.

## Reading the profile

`user_get` returns the active profile artifact. The subject resolves as follows:

- Explicit `user`, or the operating-system user (`getpass.getuser()`) when omitted.
- Normalization: NFKC, lowercase, and every character outside `[a-z0-9_.-]` becomes a dash; it cannot start with `_`, `.` or `-`. If no valid key remains, `INVALID_USER` is returned. Example: `José.Pérez` → `jos-.p-rez`.
- The path is always `<workspace>/.arqux/users/<subject>.cortex`; there is no project-level resolution.

| View | Returns |
|---|---|
| `contract` (default) | `USR` descriptor (fields `name`, `os_user`, `display_name`, `role`, `status`), full content, size and up to three active guidelines with the complete index |
| `reflection` | The same reflection views as agentic learning — situation matches, interpretation, history, assessments, pending hypotheses — under its own `user-pending/` namespace |

`user_get` is read-only: any role, including the auditor, may call it. If the artifact does not exist it returns `NOT_FOUND`; the profile is born with the first approved proposal.

## Proposing a change

`user_record` uses the same transition vocabulary as `identity_record`:

| Operation | Data |
|---|---|
| Add | `action=add`, new key, guideline, mandatory `cause` and optional `when`/`exception` conditions |
| Correct | `action=replace`, same key, current `revision` and full reformulation |
| Retire | `action=retire`, key, `revision`, exact previous `lesson` and reason in `cause` |
| Hypothesis | `action=defer`/`discard` on the profile's own `pending` |
| Assess | `action=assess` with `outcome` and current `revision` |
| Consolidate | `action=consolidate` with `sources` from two to six own guidelines |

Unlike the identity, **`cause` is always mandatory** and the subject travels in `user` while `agent_id` identifies the proposing agent. `changes` accepts up to three additional disjoint operations in a single review. The preview (`review` absent or false) is never permission: human consent arrives through the configured review channel, exactly as in agentic learning.

```json
{
  "user": "vatrox",
  "agent_id": "alfred",
  "action": "add",
  "name": "response_style",
  "lesson": "The user prefers concise answers led by the result.",
  "cause": "quickstart onboarding",
  "when": "Any substantive reply",
  "exception": "When the user explicitly asks for detail",
  "review": true
}
```

Format limits match the contract: key with a lowercase initial and up to 47 `[a-z0-9_]` characters; one line per field; 320 characters for the guideline, 180 for the cause, 160 per condition; the whole contract fits in 12,288 bytes and 200 lines. No content is removed to make room.

## Separation, integrity and anti-bypass

- **Own namespaces**: hypotheses live in `.arqux/user-pending/` and receipts in `.arqux/user-audit/` — never in `behavior-pending/`/`behavior-audit/`, with no collision against the identity.
- **Anti-bypass**: the write guard protects `SKL:behavior_` lines inside `users/*.cortex` on **every** governed path — `cortex.entry.add/update/delete/move`, `cortex.write`, migrations and restores — and only `user_record` may change them, inside an approved transition. A direct attempt returns `AtomicWriteError` with `non_bypassable`.
- **Permissions**: `user_record` is a mutating operation — it requires a write-capable role and HMAC signing; the nominal auditor is denied. `user_get` stays read-only.
- **Strict descriptor**: the `USR` entry requires `name` equal to `os_user`, `status:"current"` and all five contract fields; the validator rejects any other shape with `INVALID_USER_PROFILE`.

## Privacy and exclusions

The profile holds one person's preferences: it follows the same discipline as agentic learning.

- **`arqux backup` excludes** `.arqux/users/`, `.arqux/user-pending/` and `.arqux/user-audit/` from the workspace backup archive — the profile does not travel in backups.
- **Integrity**: `users/` and the `user-*` namespaces are outside `_TRACKED_TOP`, so `governance.integrity.check` neither registers nor reports them as drift.
- **UI and doctor**: `serve_ui` excludes the directories from the state digest; `doctor` recognizes them as legitimate workspace directories and suggests `.arqux/user-pending/` in `.gitignore` alongside `behavior-pending/`.
- **PII opt-in**: the descriptor is born with `display_name` and `role` empty. The onboarding step only asks personal-data consent (yes/no) — never names, emails or documents. Guidelines must not contain secrets, credentials or transcripts, same as identity ones.
- `user-pending/` files are unencrypted local JSON, subject to operating-system permissions — same caveat as `behavior-pending/`.

## Diagnostics and recovery

| Result | Action |
|---|---|
| `INVALID_USER` | The `user` key does not normalize to `[A-Za-z0-9_.-]`; fix the parameter |
| `NOT_FOUND` | The profile does not exist yet; it is born with the first approved proposal |
| `USER_NOT_LOCAL` / `INVALID_USER_PROFILE` / `INVALID_INTEGRITY` | The artifact is not a valid local profile or its seal does not verify; never regenerate seals to hide corruption |
| `IDENTITY_MISMATCH` / `STALE_REVIEW` | Confirm the proposing identity and execution; re-read before a new review |
| `REVIEW_DECLINED` / `HUMAN_REVIEW_UNAVAILABLE` | No change; check the consent channel, never record through another mechanism |
| `AtomicWriteError` (`non_bypassable`) | A governed write tried to touch `SKL:behavior_` outside an approved transition; use `user_record` |
| `WRITE_VERIFY_FAILED` / `RECOVERY_REQUIRED` | Inspect evidence and the previous copy; in the second case stop changes until reconciled |

Each accepted review leaves a receipt in `.arqux/user-audit/<event>.json` with states `approved`, `applied`, `rolled_back` — same as the identity channel.

For the full proposal→review→consolidation→assessment cycle (MCP form, desktop channel, capacity limits, time-boxed hypotheses), see the [agentic learning guide](aprendizaje-agente.md): the user profile shares that machinery and its limits.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verified 2027-01-01 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
