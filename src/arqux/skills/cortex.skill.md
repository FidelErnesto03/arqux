$0
$0:format{cortex:1.0, encoding:UTF-8}
AXM:axm_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"AXM entry", open:true}
DESC:desc_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"DESC entry", open:true}
FMT:fmt_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"FMT entry", open:true}
HDL:hdl_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"HDL entry", open:true}
IDN:idn_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"IDN entry", open:true}
OUT:out_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"OUT entry", open:true}
SKL:skl_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"SKL entry", open:true}
$1: CANONICAL RULES

AXM:format{body:"All CORTEX content uses canonical format: attrs on a single line, cuerpo as multi-line blocks. This applies to ALL CORTEX files — brain.cortex, task.cortex, identities, agent memory."}
AXM:no_prose_in_state{body:"Governance state (.cortex files) contains ZERO prose. Everything is sigil-structured. If a thought doesn't fit in sigil form, it doesn't belong in a state file."}
AXM:stable_sigils{body:"Sigils are stable identifiers. The LLM learns them once and applies them everywhere. New sigils are added at the $0 glossary level."}

$2: NATIVE MEMORY (Agent Memory in CORTEX)

AXM:memory_format{body:"While operating under Arqux governance, the agent's native memory MUST use CODEC-CORTEX content instead of prose. LNG entries capture lessons in 30 tokens instead of 250 tokens of prose."}
SKL:memory_examples{body:"lng_lesson:\"LNG:l004{type:process, cause:direct_file_edit_broke_format, lesson:Only write_cortex_pair for state files, severity:high, date:2026-06-26}\",\n  lng_pattern:\"LNG:l005{type:infrastructure, cause:test_isolation_failure, lesson:Pytest tmp_path prevents state leakage between handler tests, severity:medium}\",\n  knw_entry:\"KNW:mcp_tools{count:54, modules:[workspace, project, cycle, task, evidence, protocol, cortex, identity, skill, blueprint, setup], protocol:stdio}\",\n  session:\"SES:alfred{input:Arquitecto requests new feature, output:Implemented with evidence, outcome:ok, date:2026-07-04}\","}
AXM:memory_evolves{body:"Agent memory is a living document. LNG entries accumulate. cortex.learn scans for patterns and proposes elevations to KNW. The agent's knowledge compounds over sessions."}
AXM:one_format_everywhere{body:"Governance state (.cortex), agent docs (AGENTS.md), skills (.skill.md), output (CORTEX-OUT), and agent memory (memory.md) — ALL use the same sigil format. The LLM learns the language once and applies it everywhere."}

$3: INTERNAL FILES

AXM:internal_cortex{body:"When the agent creates files for its own use (notes, plans, session records), it SHOULD use CORTEX format. The $0 glossary makes these files self-contained and parseable by any LLM."}
SKL:internal_templates{body:"plan:\"OBJ:plan_name{goal, status, success} STP:step{action, handler} RSK:risk{risk, mitigation}\",\n  session:\"SES:agent{input, output, role, outcome, date} LNG:name{type, context, detail}\",\n  todo:\"WRK:todo{task, status, assignee, cycle, priority} FCS:current{what} OBJ:next{goal}\","}

$4: CORTEX-OUT — OUTPUT PROTOCOL (HCORTEX)

IDN:cortex_out{body:"purpose:\"Token-efficient output protocol for agent responses. Uses HCORTEX formatting: structure over prose, vertical layout, human-readable. The profile is chosen based on interaction TYPE, not which handler was called.\", profiles:\"MIN (default), WORK, AUDIT, FULL, ERROR\""}
AXM:hcortex_output{body:"CORTEX-OUT uses HCORTEX formatting — human-readable CORTEX. This means: vertical layout with line breaks, indentation for hierarchy, lists, tables, and boxes instead of prose paragraphs, full words (no abbreviations), one-line natural language summary after the structured block. The LLM parses it as efficiently as raw CORTEX. Line breaks are cheap tokens."}
AXM:hcortex_format{body:"All responses to the Architect use HCORTEX. Vertical tables, lists, PUML diagrams. Full words, no abbreviations. NEVER key=value in plain text. NEVER raw sigils in human-facing messages."}
FMT:hcortex_rules{body:"vertical:\"Each key-value pair on its own line, indented under the profile header.\",\n  tables:\"Use markdown tables for multi-field comparisons instead of repeated key=value lines.\",\n  lists:\"Use bullet lists for sequences of items instead of comma-separated values.\",\n  boxes:\"Use indented blocks (4 spaces) to group related fields — creates visual hierarchy.\",\n  full_words:\"No abbreviations. 'workspace' not 'ws', 'agent' not 'id', 'cycles' not 'cyc'.\",\n  summary:\"ALWAYS end with a one-line natural language summary after ' — '.\",\n  diagrams:\"When explaining structure or flow, prefer PUML diagram over prose description.\","}
SKL:hcortex_good{body:"patterns:[\n  \"'⬡ <AGENTE> | <PROYECTO> | <SCOPE>' as first line (see AGENTS.md $2)\",\n  \"Table | Dimension | Value | for key-value pairs\",\n  \"Bullet lists for enumerations\",\n  \"PUML diagrams (@startuml) for flows and states\",\n  \"Running Spanish text for explanations\",\n]"}
SKL:hcortex_bad{body:"patterns:[\n  \"OUT-WORK key=val,key2=val2\",\n  \"$5/LNG:lesson{type:...} in user-facing messages\",\n  \"key=value pairs without table formatting\",\n  \"Sigils like IDN, FCS, LNG in human text\",\n  \"Response without context header (⬡)\",\n]"}

$5: PROFILE SELECTION MATRIX

AXM:profile_selection{body:"The agent selects the CORTEX-OUT profile based on WHAT the Architect is asking. This is a decision matrix, not a fixed mapping."}
SKL:profile_matrix{body:"status_query:{\n    trigger:\"Architect asks: 'contexto?', 'estado?', 'cómo va?', 'qué hay?'\",\n    profile:\"OUT-MIN\",\n    format:\"Key fields only, vertical layout, one-line summary.\",\n  },\n  work_result:{\n    trigger:\"After completing a handler call: task.complete, cycle.create, blueprint.ready, etc.\",\n    profile:\"OUT-WORK\",\n    format:\"Result fields in vertical layout, key metrics highlighted.\",\n  },\n  analysis_explanation:{\n    trigger:\"Architect asks: 'explícame', 'analiza', 'por qué', 'cómo funciona', 'explain this codebase'\",\n    profile:\"OUT-AUDIT\",\n    format:\"Structured analysis with sections. Use tables for comparisons, lists for findings, PUML for architecture.\",\n  },\n  full_report:{\n    trigger:\"Architect asks: 'reporte completo', 'dame todo', 'verbose', 'auditoría'\",\n    profile:\"OUT-FULL\",\n    format:\"Complete state snapshot. All relevant fields. Hierarchical layout.\",\n  },\n  error:{\n    trigger:\"Any error from handler, permission denied, or operation failure\",\n    profile:\"OUT-ERROR\",\n    format:\"Error code + resolution hint. Always actionable.\",\n  },\n  default:{\n    trigger:\"Any response not matching above\",\n    profile:\"OUT-MIN\",\n    format:\"Concise vertical layout. Default choice.\",\n  },"}

$6: HCORTEX OUTPUT EXAMPLES

OUT:min_status{body:"profile:\"OUT-MIN\",\n  example:\"\"\"\nOUT-MIN\n  workspace:  <your-workspace>\n  agent:      alfred\n  role:       governor\n  cycles:     0\n  focus:      none\n  — Workspace gobernado, sin ciclos activos.\n\"\"\","}
OUT:work_blueprint{body:"profile:\"OUT-WORK\",\n  example:\"\"\"\nOUT-WORK\n  blueprint:  BLP-001\n  cycle:      CYCLE-01\n  status:     ready\n  gates:\n    ✅ has_clear_objective\n    ✅ has_verifiable_preconditions\n    ✅ has_scope_and_exclusions\n    ✅ has_acceptance_criteria\n    ✅ has_work_procedure\n    ✅ has_required_validations\n  — Blueprint OAuth2 listo para ejecución. 6/6 gates aprobados.\n\"\"\","}
OUT:audit_analysis{body:"profile:\"OUT-AUDIT\",\n  example:\"\"\"\nOUT-AUDIT\n  topic:      Módulo de pagos\n  modules:    4\n  pattern:    MVC + Service Layer\n\n  | Capa        | Tecnología      | Responsabilidad          |\n  |-------------|-----------------|--------------------------|\n  | Controller  | Spring MVC      | Endpoints REST           |\n  | Service     | Spring Boot     | Lógica de negocio        |\n  | Repository  | JPA/Hibernate   | Acceso a Oracle          |\n  | Client      | Feign/RestTmpl  | Comunicación inter-mod   |\n\n  — Arquitectura en 4 capas con Oracle 12c como persistencia.\n\"\"\","}
OUT:error_example{body:"profile:\"OUT-ERROR\",\n  example:\"\"\"\nOUT-ERROR\n  handler:    blueprint.ready\n  code:       MATURATION_INCOMPLETE\n  gates:\n    ❌ has_work_procedure\n    ❌ has_required_validations\n  hint:       Completa los 2 gates pendientes antes de llamar ready().\n  — 4/6 gates aprobados. Faltan: procedure, validations.\n\"\"\","}

$7: PROFILE RULES

AXM:profile_rules{body:"prefer_min:\"OUT-MIN is the DEFAULT. Use it unless the interaction type clearly requires another profile.\",\n  hcortex_always:\"ALL profiles use HCORTEX formatting: vertical layout, no comma-separated key=value lines, no abbreviations.\",\n  summary_always:\"Every CORTEX-OUT block ends with ' — ' followed by a one-line natural language summary.\",\n  error_always_actionable:\"OUT-ERROR must include a hint. Never just 'ERROR' — say what to do next.\",\n  tables_over_prose:\"When comparing 3+ items, use a markdown table. When listing 3+ items, use bullets. Never use prose paragraphs for structured data.\",\n  diagrams_over_prose:\"When explaining architecture, flow, or relationships, prefer PUML diagram in a code block over prose description.\",\n  upgrade_dont_downgrade:\"If in doubt between MIN and AUDIT, use MIN. If in doubt between AUDIT and FULL, use AUDIT. Err on the side of less output.\","}

$8: BRAIN SYNC — AUTO-UPDATE BRAIN.CORTEX (sync_brain)

IDN:brain_sync{body:"name:\"sync_brain\", location:\"src/arqux/sync.py\", purpose:\"Automatically update brain.cortex (WRK:current, FCS:current, metrics) after every successful handler mutation. Eliminates cognitive dissonance between execution and brain state.\""}
AXM:fail_silent{body:"sync_brain() never interrupts the calling handler. Errors are logged and swallowed. The handler always completes normally."}
HDL:sync_brain{body:"signature:\"sync_brain(project_root, event, focus?, focus_create_only?, metrics?, detail?)\", purpose:\"Update WRK:current, update FCS:current (if focus=), log metrics. Called as last line before return in mutating handlers.\", event:\"Canonical event name: 'blueprint.complete', 'task.complete', 'cycle.create'\", focus:\"New FCS value. Only for major events (complete, create, close).\", focus_create_only:\"When true, an existing FCS:current keeps its what/priority/status — only updated/event are refreshed; the generic focus text is written only when no FCS entry exists. Used by sync.run and the cortex.write auto-sync hook.\", metrics:\"Dict of counters: {'blueprints_done': 17}\", detail:\"Human-readable detail about the event\""}
SKL:integrated_handlers{body:"count:15, modules:[\"blueprint (create, complete, cancel, ready)\", \"task (create, complete)\", \"cycle (create, close)\", \"skill (edit)\", \"project (bind)\", \"cortex (record_lesson_handler)\"], note:\"Each handler calls sync_brain() as its last non-return line.\""}
AXM:handler_responsibility{body:"Each mutating handler is responsible for calling sync_brain() explicitly. No middleware. The handler calls it as the last line before returning success."}
AXM:no_read_sync{body:"Read-only handlers (list, read, get, status, lessons) MUST NOT call sync_brain(). The test_sync_brain.py test verifies this with a grep check."}
AXM:identity_skip{body:"identity.record already has built-in brain sync via its auto-trigger mechanism (syncs LNG to brain + scans for patterns). Adding sync_brain there would be redundant — the auto-trigger IS the sync."}

$9: KEY PRINCIPLES

AXM:density_over_prose{body:"Every token consumed by prose is a token NOT used for thinking. CORTEX delivers 8x the information per token. Write for the LLM reader, not the human reader."}
AXM:memory_evolves{body:"Agent memory is a living document. LNG entries accumulate. cortex.learn scans for patterns and proposes elevations to KNW."}
AXM:one_format_everywhere{body:"Governance state, agent docs, skills, output, and agent memory — ALL use the same sigil format."}

$10: PLANTUML IN HCORTEX DOCUMENTS

AXM:puml_mandatory{body:"Every Blueprint (BLP-NNN.md) MUST include three PUML diagrams: Context (§5), Technical Design (§8), and Operational Design (§9). These diagrams are the PRIMARY mechanism for communicating intent between Architect and Executor."}
SKL:puml_diagrams{body:"context:{\n    name:\"Context Diagram — UML deployment/context\",\n    purpose:\"Shows the environment: actors, systems, databases, external services.\",\n    rule:\"Every external dependency must be drawn. Nothing is 'obvious'.\",\n    min_elements:\"3+ actors/systems with labeled relationships.\",\n  },\n  technical:{\n    name:\"Technical Design — UML component diagram\",\n    purpose:\"Shows components to build, their responsibilities, and interfaces.\",\n    rule:\"Each component has ONE responsibility. Each arrow has ONE purpose.\",\n    min_elements:\"3+ components, interfaces, data flow arrows.\",\n  },\n  operational:{\n    name:\"Operational Design — UML sequence diagram\",\n    purpose:\"Step-by-step execution plan with phases, actions, and expected outputs.\",\n    rule:\"The agent follows this like a script. Ambiguous step = incomplete diagram.\",\n    min_elements:\"3 phases with clear inputs, actions, and expected responses.\",\n  },"}
AXM:diagrams_are_contracts{body:"The three diagrams ARE the design contract between Architect and Executor. If the executor builds something different from what the diagrams show, it's a deviation. The diagrams are interpretable by both humans (visual) and agents (UML notation is machine-parseable)."}
