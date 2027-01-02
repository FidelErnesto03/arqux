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

# Agentic learning in ArqUX 1.4.0

An identity can keep what it learns from a conversation, even when there was no task, project or error. Each active guideline lives in the workspace identity contract, in `.arqux/identities/<id>.cortex`, section `$6 LEARNING`. Its `SKL:behavior_<key>` entry accompanies the identity across projects. The guidelines orient judgment and admit exceptions. Faculties, limits and impact decisions keep their usual governance.

## Talk, propose and decide

1. When starting, resuming or switching identity, query `identity.get` with the explicit active identifier. Review `guidance`, the contract content and the exceptions. Discard the previous interlocutor's guidelines. Reading another identity allows inspecting its contract and does not confer its authorship.
2. When a meaningful experience occurs, explain what was observed, what is inferred and what is proposed to do differently. If several identities participated, each one formulates its own interpretation. It is valid to conclude there is nothing worth keeping yet.
3. Consult the active history before choosing a key. Request a preview of the change. Review it with the user in their language. If there is a misunderstanding, reformulate. Avoid transcripts, secrets, biases attributed to the user and data exclusive to one project.
4. Request review through MCP. The person must see the exact text, the reason, the identity, the conditions, the exceptions and the scope. A preview, a compliment, silence, the governor role and a general request to learn never constitute consent.
5. After acceptance, verify the event and re-read `identity.get`. Communicate what changed and what remains pending per identity. On rejection or cancellation, stop. To correct, present the complete proposal again only when appropriate.
6. In a later experience, contrast the result with the hypothesis. If it loses usefulness, propose narrowing it, replacing it or retiring it. Avoid a permanent rule for every incident.

## A reproducible example

Fictional example for Alfred in an initialized workspace. MCP tool names use underscores. Handler notation uses dots. The contract prose follows the English convention of IDENTITY-CORTEX. The agent explains the interpretation in the person's language before presenting the text that will be kept.

```json
{
  "destination": "identity",
  "agent_id": "alfred",
  "action": "add",
  "name": "celebrations",
  "lesson": "Acknowledge the celebration before discussing pending work.",
  "cause": "A shared greeting was meaningful in its own right.",
  "when": "A personal greeting or a shared milestone",
  "exception": "Address an explicit urgent request first.",
  "review": false
}
```

Send it to `identity_record`. The result shows the proposal with `written=false`. To request consent, resend the content with `review=true`. The second request generates its own event and presents its own complete content to the user. The preview code is never a permission. The form is created on the server. The client must ask for an explicit human response, with the checkbox initially unchecked. Only save when the independent channel returns affirmative acceptance.

| Operation | Data |
|---|---|
| Add | Active identity, unpublished key, guideline, reason and optional conditions |
| Correction | `action=replace`, same key, `revision` equal to the current event and a complete new formulation, including conditions to keep |
| Retire | `action=retire`, key, `revision`, exact previous `lesson` and `cause` with the reason for retirement. Omit `when` and `exception` |
| Read | `identity_get` with explicit `agent_id` returns guidelines and events. The complete contract includes the reason |
| Project | Omitting `destination` keeps the previous LNG path. Requires `lesson`, `cause` and `prevention` |

The key accepts one lowercase initial letter and up to 47 additional characters among lowercase English letters, digits and underscores. One line per field. Maximums of 320 characters for the guideline, 180 for the reason and 160 for each condition. Braces and control characters are not accepted. Do not include private information even if it passes format controls. The complete proposal must fit within the contract of 12 288 bytes and 200 lines. Content is not removed to make room.

## Consent channel and limits

- In the MCP server environment, `ARQUX_BEHAVIOR_REVIEW=mcp` is the default option. It requires a trusted client with MCP elicitation forms that show the message in full and leave the decision to the person. If the client delegates the response to the model or accepts automatically, do not use that channel.
- For a local server with a graphical session and Python with Tk, explicitly set `ARQUX_BEHAVIOR_REVIEW=desktop` when starting the server. The review process uses the same installed Python in isolated mode and opens on the server's desktop. Do not use it on remote servers without the person having access to that screen. If the chosen channel fails, the operation is cancelled. There is no automatic substitution by another channel.
- The limit is 180 seconds per review. The CLI returns only an agent proposal. No tool argument accepts the change on behalf of the person. Closing the window, rejecting and exhausting time preserve the identity.
- The review service is authorized exclusively for the person's own guideline. Nominal auditors keep their write restrictions, including Heimdall's seal. The generic role profile is not a person. When `session.bootstrap` is restricted because PULSE must be recorded, use `identity.get`.
- The review process trusts the client or desktop and the local operating system. The record proves the response received by the server. It does not biometrically authenticate the user nor protect against a process with unrestricted access to the same directory. Keep the deployment protections and authentication. The review of this flow does not replace the review of the preexisting editing or contractual elevation paths.
- The pending identity change, without project and without handoff content, lasts for the current MCP execution. After a restart, select the identity again. The saved guideline does survive a restart. Project-bound sessions keep using the existing handoff.

## Diagnostics and recovery

| Result | Conduct |
|---|---|
| `REVIEW_DECLINED` | Do not insist. There is no change |
| `HUMAN_REVIEW_UNAVAILABLE` | Review client or desktop capabilities. Do not register the guideline by another mechanism |
| `IDENTITY_MISMATCH` or `STALE_REVIEW` | Confirm identity and execution. Re-read before requesting a new review |
| `ALREADY_CURRENT`, `NAME_CONFLICT` or `STALE_REVISION` | Consult the current entry. An identical repetition does not duplicate the result |
| `CAPACITY_REACHED` | Propose a consolidation or retirement with approval, without increasing the budget |
| `IDENTITY_SHADOWED` | The project has a homonymous contract. Clarify which contract is loaded before continuing |
| `SIGNED_IDENTITY`, `INVALID_INTEGRITY` or `INVALID_IDENTITY` | Review signature, structure, ID, state and seal. Do not regenerate seals to hide corruption |
| `WRITE_VERIFY_FAILED` or `RECOVERY_REQUIRED` | Inspect evidence and previous copy. In the second case stop changes until reconciling state |

Each accepted review leaves a technical receipt in `.arqux/behavior-audit/<event>.json`, without the conversation body. It stores identifiers, operation, fingerprints of the versions, channel and date. The states are `approved`, `applied` and `rolled_back`. With a project it attempts to emit additional PULSE. Check `pulse` if that evidence is required. When an interruption leaves only `approved`, contrast the contract fingerprint with `before` and `after` before retrying. A discrepancy requires human review. Backup copies may contain retired guidelines and must respect the workspace retention policy. If `cortex.restore_backup` restores an identity whose backup changes `SKL:behavior_` guidelines, it requires the governor role, `approve_behavior=true`, `behavior_reason` and `authorization_ref`, and leaves a receipt in `.arqux/behavior-audit/`; do not use it to learn, only to recover a known contract.

## Update from 1.3.0

Installation does not overwrite user identities nor import old lessons. Valid local contracts admit the new path without replacing their `learning_policy`. Review customized local instructions if they still say every experience belongs to a project. Compare the distributed skill with the installed one and reconcile changes through the governed skill path. If there is an explicit institutional prohibition, resolve it before requesting the guideline. Do not copy templates over evolved identities. When it is an old LNG with doubtful attribution, review the evidence and propose the correct learning individually without deleting the original.

## How to learn without interrupting the conversation

Reflection begins when there is something to explain. A correction, an unexpected success, an objection that changes the course of work or a repeated exception are good opportunities. In a routine task, continuing to work may be enough. In each case distinguish the observed fact, one's own interpretation, another plausible explanation and an action that allows checking the difference. The identity proposes the synthesis. ArqUX provides the context and processes the decisions.

**Example dialogue**

> Alfred — When you asked me why I chose that solution, I started modifying it. I think I interpreted your question as an order. Would it help if I first explained my decision?
>
> User — Yes, and if you still have reasons to defend it, I want to hear them.
>
> Alfred — I will distinguish a question from an order. When you question a decision, I will explain the evidence, review my position and keep the criterion if it still holds. If you ask for an explicit change, I will treat it as such.

In this exchange the user's contribution changes the criterion. The final proposal incorporates the possibility of sustaining a disagreement. Explain in the conversation's language how it will be reflected in the contract. Show the exact final text only when closing that deliberation. If there is an objection to the form, the person can write a correction and submit it. In MCP complete the correction field and submit the form response. On the desktop use «Return for correction». A correction present even with the checkbox marked returns `REFORMULATE` and `written=false`. Cancelling the form discards the response. Return to the dialogue before formulating a new review.

### Query, compare and communicate

Run `identity_get` in the workspace or the project with the active identifier. If you want to review the general evolution, omit the two optional phrases.

```json
{
  "agent_id": "alfred",
  "view": "reflection",
  "situation": "A design decision was questioned.",
  "interpretation": "Never change a decision when asked to explain it."
}
```

- This query does not archive the situation or the interpretation. It accepts 360 and 320 characters respectively. The identity can keep the hypothesis in the current conversation without registering anything in ArqUX. Chat retention depends on its client.
- `active_matches` shows up to five matches and points out possible exceptions and tensions. `active_index` lists the keys. `compare` shows up to six pairs worth reviewing. The algorithm compares normalized words and gives more weight to application conditions. Negation differences are clues. A paraphrase, a translation or irony can escape those criteria. Read the complete contract when assessing meaning and contradictions.
- When starting in a project its focus is prioritized. When resuming or switching identity the available summary is used. The summary presents up to three guidelines and an index of all. Ties keep file order. In a conversation without focus, provide the topic when querying the reflection view.
- To talk about evolution, describe what changed, what experience motivated the change and what remains unchecked. `history` summarizes up to twelve applied operations with events and sources. `history_total` indicates the total count. `outcomes` counts evaluations by current review. `reconsider` shows which received some mixed or contrary result. Do not attribute intentions, reconstruct absent conversations or claim improvement by the number of approvals.

### Keep an uncertainty only when it is worth it

If the next session needs to resume a hypothesis, first agree with the person on the minimum content and the deadline. Example of `identity_record` to keep for seven days a question about one's own performance.

```json
{
  "destination": "identity",
  "agent_id": "alfred",
  "action": "defer",
  "name": "explain_choices",
  "lesson": "I may treat questions about my decisions as edit requests.",
  "cause": "I revised a design before explaining the evidence.",
  "retain_days": 7,
  "review": true
}
```

The maximum is eight pending hypotheses per identity. The deadline is chosen between 1 and 30 days. Hypotheses appear exclusively in `pending_not_guidance` of the owner's reflection view within this flow. They do not participate in active guidelines or their order. When resuming the conversation query them once and choose only those related. Keeping a doubt does not authorize its application.

The provisional text resides in an unencrypted local file in `.arqux/behavior-pending/`, subject to system permissions. `arqux backup` excludes this folder and the doctor check suggests `.arqux/behavior-pending/` in `.gitignore`; keep the same exclusion in external synchronizations so expiration is local. The deadline is calculated in UTC from review preparation. Once expired, it stops being recovered. Physical deletion is performed on the next reflection query of that identity. There is no background service. The technical receipt remains. Do not introduce sensitive data or transcripts. On a shared machine, review directory isolation beforehand.

To discard it, use `action=discard`, its same key, `pending` with the reference and the reason in `cause`. To transform it into a guideline, send a new proposal with the same key, `pending` and the final text. The form shows the hypothesis that will be deleted. Each resolution requires consent. If `cleanup_required=true` appears, query again and review file deletion. The applied receipt prevents it from being used again. An expired, resolved or foreign reference is not accepted.

### Contrast results

When a later opportunity arises, compare the action performed, what was expected and the observed result. The mere use of a guideline does not prove its effectiveness. To keep an evaluation use the current review returned by the contract. Replace the sample identifiers in the examples with the current events.

```json
{
  "destination": "identity",
  "agent_id": "alfred",
  "action": "assess",
  "name": "explain_choices",
  "revision": "current_event",
  "outcome": "mixed",
  "cause": "Explaining helped, but I kept explaining after an explicit change request.",
  "review": true
}
```

`helped`, `mixed` and `contradicted` indicate a favorable, mixed or contrary result. The reason is shown to the person and only the category linked to the review is stored with metadata. Each confirmation represents an observation, so avoid resubmitting an already confirmed one. A contrary result invites reviewing the guideline without deactivating it. If the interpretation changed, propose a correction of the guideline and its exceptions. The new review starts without attributed evaluations. Previous history continues in the receipts.

### Consolidate with limited space

`bytes_free` and `lines_free` show the remaining space. `capacity_warning` activates below 800 bytes or three free lines. Two experiences can support a single criterion. Keep relevant exceptions and mentally rehearse the proposal over each original situation before presenting it. If the situations are incompatible, keep them separate.

```json
{
  "destination": "identity",
  "agent_id": "alfred",
  "action": "consolidate",
  "name": "explain_choices",
  "sources": {
    "explain_choices": "explain_choices_event",
    "listen_first": "listen_first_event"
  },
  "lesson": "Listen first. Explain the evidence, reconsider it, and defend a choice if it still holds.",
  "cause": "Both experiences concerned how I respond to a challenge.",
  "when": "A decision is questioned.",
  "exception": "Act on explicit change requests within delegated authority.",
  "review": true
}
```

The review shows the two to six original guidelines and the new one. A key included can be reused or another free one chosen. The service checks all reviews and calculates the space of the final result before writing. If a source changed, re-read. The original guidelines stop being current only after approval and verification of the set.

### A single decision for related changes

Up to three additional operations can be attached through `changes` to an add, replace, retire, assess or consolidate. Each element provides its own data and omits destination, actor, identity, path and human review. All operations belong to one identity and must use disjoint keys. Hypotheses and their resolution are reviewed individually. If the form becomes too long `REVIEW_TOO_LONG` is returned. The proposal can be corrected, separated or discarded. There is no silent partial acceptance.

```json
{
  "destination": "identity",
  "agent_id": "alfred",
  "action": "add",
  "name": "questions",
  "lesson": "Explain my choice when asked why.",
  "cause": "A question was mistaken for an edit request.",
  "changes": [
    {
      "action": "add",
      "name": "disagreement",
      "lesson": "State the remaining disagreement and supporting evidence.",
      "cause": "The user wants to hear a defensible alternative."
    }
  ],
  "review": true
}
```

Check `written`, `verified`, `identity_changed` and `cleanup_required`. An approved assessment or hypothesis can return `written=true` and `identity_changed=false`. Report precisely what became current and what remains open. The mechanism does not modify model weights nor observes conversations on its own. Initiative and interpretation belong to the active identity using the protocol.

## The user profile

The same guidelines can describe the person being worked with, not only the agent. The `.arqux/users/<user>.cortex` artifact (`usage:"user-profile"`) keeps the operating-system user's preferences and protocols with identical human review, sealing and separate namespaces (`user-pending/`, `user-audit/`); `arqux quickstart` can seed it with a minimal set of questions when initializing a workspace. The details are in the [user profile guide](perfil-usuario.md).

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verified 2027-01-01 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
