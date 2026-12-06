$0
$0:format{cortex:1.0, encoding:UTF-8}
DESC:desc_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"DESC entry", open:true}
IDN:idn_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"IDN entry", open:true}
# -- Skill: blueprint.synthesize --

$1: Skill: blueprint.synthesize

DESC:section_1_body{body:"<!-- metadata -->\nskill_id: blueprint-synthesize\nname: blueprint.synthesize\nversion: \"1.0.0\"\nstatus: planned\nkind: native\nusage: skill\nlayer: 2\nblp_ref: BLP-007"}

$2: IDENTITY

IDN:synthesize{body:"name:\"blueprint.synthesize\", purpose:\"Write a Blueprint's content sections in a single call from a CORTEX content payload\", version:\"1.0.0\", status:\"planned\""}

$3: DESCRIPTION

DESC:section_3_body{body:"`blueprint.synthesize` accepts a CORTEX content payload containing all 18\nsections (or any subset) of a Blueprint and writes them to the BLP `.md`\nfile in one atomic operation.\n\nThis replaces the previous pattern of `blueprint.create` followed by 18\n`blueprint.update` calls. With synthesize, the Architect can produce a\ncomplete BLP from a single CORTEX message (canal I).\n\nThe handler uses `parse_blp_template()` from `arqux.blueprint.template`\nto validate that each section ID in the content matches a marker in\n`BLP_TEMPLATE.md`. Unknown section IDs are rejected with `INVALID_ARGS`."}

$4: INPUTS

DESC:section_4_body{body:"| Name      | Type   | Required | Description |\n|-----------|--------|----------|-------------|\n| bp_id     | string | yes      | Blueprint ID (e.g. \"BLP-007\"). If the BLP file does not exist, it is created with status=draft. |\n| content   | string | yes      | CORTEX content payload. Format: `$N:{...}` per section, or a single `$0:{...}` body containing all sections. |\n| path      | string | no       | Starting path for resolving the project root. Defaults to cwd. |\n| ctx       | object | no       | Permission context (auto-injected by the MCP runtime). |\n\n### Content format\n\nThe `content` parameter is a CORTEX string. Two forms are accepted:\n\n**Per-section form (recommended):**\n\n```"}

$5: SECTION 1

DESC:section_5_body{body:"Planteamiento del problema..."}

$6: SECTION 2

DESC:section_6_body{body:"Objetivo..."}

$7: SECTION 3

DESC:section_7_body{body:"- [ ] Precondición 1\n..."}

$8: SECTION 18

DESC:section_8_body{body:"| Compuerta | Estado |...\n```\n\n**Single-body form (legacy):**\n\n```"}

$9: {

DESC:section_9_body{body:"1: \"Planteamiento...\",\n  2: \"Objetivo...\",\n  ...\n}\n```\n\nIn the per-section form, the section ID is the part after `$` and\nbefore `:`. The body is everything between `{` and the matching `}`."}

$10: OUTPUTS

DESC:section_10_body{body:"Returns `OUT-WORK` with:\n\n- `blueprint_id` (str) — the BLP ID\n- `path` (str) — path to the written BLP `.md` file\n- `sections_written` (list[str]) — list of section IDs written\n- `sections_skipped` (list[str]) — list of section IDs in content but\n  not in the template (rejected)\n- `bytes_written` (int)\n- `created` (bool) — true if the BLP file was created (vs. updated)"}

$11: VALIDATION RULES

DESC:section_11_body{body:"1. **bp_id must match `BLP-NNN`** — 3-digit zero-padded number.\n2. **content must be non-empty** — `INVALID_ARGS` otherwise.\n3. **Section IDs must match template markers** — any section ID in\n   content that does not match a `<!-- BLP:N -->` marker in\n   `BLP_TEMPLATE.md` is rejected with `INVALID_ARGS`. The list of valid\n   IDs is discovered dynamically via `parse_blp_template()`.\n4. **Atomic write** — the BLP file is written to a temp file first,\n   then renamed. A crash mid-write never leaves a half-written BLP.\n5. **No status change** — synthesize does NOT change the BLP status.\n   If the BLP was `draft`, it stays `draft`. Synthesize only writes content.\n6. **Frontmatter preserved** — when updating an existing BLP, the\n   frontmatter (status, governor, executor, quality_gates, etc.) is\n   preserved. Only the body sections are replaced.\n7. **PULSE** — a PULSE event is appended to brain.cortex on success."}

$12: USAGE

DESC:section_12_body{body:"```\nblueprint.synthesize(\n  bp_id=\"BLP-007\",\n  content='''"}

$13: SECTION 1

DESC:section_13_body{body:"Implementar cortex.ref handler que devuelve definición de sigilo."}

$14: SECTION 2

DESC:section_14_body{body:"cortex.ref operativo y testeado."}

$15: SECTION 3

DESC:section_15_body{body:"- [ ] CODEC-CORTEX disponible"}

$16: {

DESC:section_16_body{body:"- [ ] **AC-01:** cortex.ref(\"WRK\") returns OUT-WORK\n- [ ] **AC-02:** cortex.ref(\"XYZQ\") returns OUT-ERROR NOT_FOUND\n}\n''',\n  path=\"/path/to/project\"\n)\n```"}

$17: RELATIONSHIPS

DESC:section_17_body{body:"- **Depends on:** `arqux.blueprint.template.parse_blp_template` (BLP-013)\n- **Replaces:** `blueprint.create` + N× `blueprint.update` for programmatic BLP authoring\n- **Does NOT replace:** `blueprint.update` (one section at a time)\n- **Used by:** `blueprint.execute` (BLP-010) for re-writing sections during execution"}

$18: WORKFLOW UPDATES

DESC:section_18_body{body:"The former `workflows.skill.md` w08 was archived on 2026-11-20. The\nprogrammatic authoring flow lives here: `blueprint.synthesize` replaces\n`blueprint.create` + 18× `blueprint.update` for programmatic authoring.\nThe human-in-the-loop maturation flow (define → mature → ready) is unchanged."}
