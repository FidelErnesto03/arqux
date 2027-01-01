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

# Criteria board · ArqUX 1.4.0

## One subject from two perspectives

Alfred observes that a delivery guideline and an identity's review practice lead to different decisions. It can find both, contrast scope and exceptions, raise the disagreement and ask for the person's intervention. The person can start the same path in the portal. Agreeing on a criterion leaves a verifiable intent. Applying it belongs to the artifact's governance flow. When the source changes, the result can be reviewed and the later experience evaluated.

Proposals are information pending judgment. Do not execute them as orders. Project thresholds, authorizations and policies remain in force. A discrepancy with a human decision can also be the subject of a proposal. It is valid to keep a reasoned disagreement or to record nothing. The framework does not observe conversations autonomously or modify model weights.

## For the person

1. Open `arqux ui` and choose **Criteria board** in the main navigation. On mobile open the menu first. Select the space or one of the local projects. The scope is always shown in the header.
2. Choose a source or search terms from the text. Filters separate conduct, context, operation, norms and evidence. Labels indicate the file or entry family. They do not define legal precedence. In identities with prior receipts, evolution can be expanded. Private hypotheses stay out of the explorer.
3. Open a point and use **Pin for comparison**. Choose another entry in the same scope. Compare meaning and exceptions with the person. If an excerpt is pinned, it keeps that moment's version. Consult the source again before deciding. Copying the reference yields a JSON query descriptor to share with the agent in that same scope. It includes no credentials and grants no authorization.
4. Propose on the file or the entry. Write the observed fact, the criterion and, when applicable, the conditions and exceptions. Each field accepts one line of up to 600 characters. Reviews persist in the shared space. Exclude personal data, secrets and transcripts.
5. Open **Reviews**. Compare the previous wording with the proposal and its provenance. Request adjustments, discard or agree on the criterion. A concurrent change forces a reload and a fresh comparison of the version. If the source changed before agreement, request adjustments and resubmit the proposal on the new version.
6. To apply, refer the agreement to the responsible owner through the source's procedure. A personal rule requires its specific consent in MCP or on the desktop. Shared agreement never replaces that review. For templates and institutional norms, evaluate propagation and local exceptions before modifying derived contracts.
7. Refresh the board. If the selected point changed, compare its new content with what was agreed, explain what was verified and confirm. If only another section changed, the action stays pending. A deletion or rename may lose the anchor. Close the case with the explanation and reference the new point in a separate proposal.
8. After another relevant experience, record whether it helped, produced a mixed result or contradicted the rule. If adverse evidence appears before closing, return to reformulation. Once evaluated, open a new review if needed. Previous versions remain in the history.

## For the identity

Use `governance.protocol` in the CLI and `governance_protocol` in MCP. The initial directory determines the default scope. Open the usual session before working in a project. Examples of queries from a governed root.

```bash
arqux call governance.protocol action=explore
arqux call governance.protocol action=explore layer=operational
arqux call governance.protocol action=explore file=.arqux/identities/alfred.cortex
arqux call governance.protocol action=reviews
```

In MCP, consult the inventory first. Take the scope and file identifier from the response. Use the full revision in every proposal. The `scope` value depends on the starting point. When changing roots, resolve it again. The interface uses the local server root.

```json
{"action":"explore","scope":"current","query":"review","limit":15,"offset":0}
```

In the example below the identifiers must be replaced with real data. `share=true` declares that you want to register the shared proposal. To deliberate privately, stay in the conversation or in the [personal reflection](aprendizaje-personal.md).

```json
{
  "action":"review",
  "scope":"current",
  "review":{
    "op":"propose",
    "share":true,
    "file":".arqux/identities/alfred.cortex",
    "point":"entry_id",
    "revision":"file_revision",
    "observation":"A review question was interpreted as an order to modify.",
    "proposal":"Explain the criterion and reconsider the evidence before editing.",
    "when":"When asked why a decision was made.",
    "exception":"The person explicitly asked to correct the result."
  }
}
```

Omit `point` for a whole-file proposal. In that case any file modification is detected and semantic verification belongs to the person. A shortened excerpt only guides reading. Consult the full source before modifying it. The `source_written=false` response confirms that only the deliberation was recorded.

| Need | Operation and data |
|---|---|
| See pending changes | `action=reviews`, optionally `layer=open`, `returned`, `agreed`, `verified`, `evaluated`, `withdrawn`, `dismissed` or `unreadable` |
| Read full history | `action=reviews`, `case_id` obtained from the listing. The general list only shows the latest event per case |
| Reformulate | `action=review`, `review.op=amend`. Use `id`, `etag`, the source's current `revision`, `comment` and the full wording with its conditions |
| Withdraw own proposal | `review.op=withdraw`, `id`, `etag`. Possible while open or returned |
| Review authority | The agent can present, reformulate or withdraw within its permissions. Board decisions are received through the portal. The auditor keeps read access and its own authorized personal flow |
| Resume session | Startup shows pending counts in `review_counts` and, when applicable, `workspace_reviews`. Query only relevant cases. Do not repeat requests every turn |

The `next_step` field indicates whether to read again, reformulate, review together, apply through the governance path, compare the change or evaluate the result. The path is orienting and must be validated against the manual and current policies. When the conversation generates its own experience, follow the personal cycle. When it is project learning, use the project's LNG path. A reusable operational rule may belong to a skill. An axiom, limit or institutional rule requires its own authorization path.

## Coverage and technical limits

- The inventory recognizes entry instructions AGENTS, CLAUDE and GEMINI, central brain files, context, policies and manifests, and the identity, skill, template, cycle, blueprint, task, procedure, decision, evidence and other directories declared in `src/arqux/deliberation.py`. Numbered sections, CORTEX entries and Markdown headers are identified. Other admitted formats, such as YAML templates, are reviewed at file level.
- Recognized text files and registered local projects inside the space are enumerated. For external or standalone projects use their governed root directly. Arbitrary paths sent from the browser, symbolic links, vaults, credentials, historical files, backups, private hypotheses and binary data are not traversed. Files over 512 KiB or unreadable are marked unavailable. The inventory does not replace an audit of files outside these categories.
- Queries are local, with no embeddings, external services or a second persistent content index. Pages contain 30 items by default and up to 80. Search requires literal matches of the terms in path, title or visible excerpt. Excerpts are limited to 320 characters. Evidence files expose references without body. Sensitive-content detection is heuristic. Shared titles, names and texts require user review.
- Records live in `.arqux/reviews/<id>.json` under the chosen scope. Each case contains operational author, channel, dates, versions, excerpts and decisions. A lock, source review, etag and atomic write guard against concurrent changes. An altered record may appear unreadable. Fingerprints check consistency and do not prove human identity. These records follow the space retention policy and do not expire by themselves.
- The local API requires the portal session and the server origin check. The portal channel records the configured operational actor. It does not independently authenticate a person. Protect the machine and its credentials. Do not publish the server on a network. The board grants no permissions over the contract, nor does it automatically modify axioms, limits, policies, identities, procedures or evidence.
- `sealed` indicates the internal fingerprint matches, `registered` that the local registry matches, `untracked` that the reference is missing and `mismatch` that the discrepancy must be investigated. Never reseal to hide a divergence. A missing or incoherent source prevents agreeing or verifying.

## Recovery

On a version conflict, keep the reasoning in the dialogue, reload and compare with the real state. On a write error, consult the case before retrying. Do not edit the JSON to force an approval. When removing the software, keep the reviews directory and identities according to the space policy. Resolve hypotheses that require deletion before returning to 1.3.0.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verified 2027-01-01 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
