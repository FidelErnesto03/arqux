$0
$0:format{cortex:1.0, encoding:UTF-8}
AXM:axm_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"AXM entry", open:true}
DESC:desc_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"DESC entry", open:true}
HDL:hdl_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"HDL entry", open:true}
IDN:idn_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"IDN entry", open:true}
POL:policy_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"Policy", open:true}
SKL:skl_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"SKL entry", open:true}
# -- IDN   | identity   | attrs-pos  | B | Semantic       | Concept definition --

$1: IDN   | identity   | attrs-pos  | B | Semantic       | Concept definition

DESC:section_1_p1{body:"$0\n\n# AXM   | axiom      | cuerpo     | H | Prefrontal     | Principle\n# STP   | step       | attrs      | M | Working        | Procedure step\n# POL   | policy     | attrs      | M | Prefrontal     | Policy / rule\n# HDL   | handler    | attrs-pos  | M | Semantic       | MCP handler ref\n# LNG   | lesson     | attrs      | M | Episodic       | Learned lesson\n# SES   | session    | attrs      | M | Episodic       | Session episode\n# KNW   | knowledge  | attrs      | B | Semantic       | Elevated knowledge"}

IDN:learning_framework{body:"name:\"ARQUX Learning Engine\",\n  purpose:\"3-level learning: conductual → contextual → procedimental. Each level auto-feeds the next.\",\n  scope:\"All governed projects. Lessons and knowledge are project-local unless elevated to meta-brain.\""}

$2: ARCHITECTURE — 3-level learning

SKL:levels{body:"1_conductual:\"identity.record(kind=behavioral) → archiva LNG en la sección BEHAVIORAL LESSONS del contrato de identidad (usage:identity, nivel 1) — contenido curado del contrato per BLP-020 (política del Arquitecto 2026-11-02). Registro explícito y curado, NUNCA automático ni indiscriminado.\",\n  2_contextual:\"identity.record(kind!=behavioral) archiva LNG en $7 del brain.cortex del proyecto; cortex.entry.add agrega KNW en $10. Conocimiento estable del proyecto — permanece project-local salvo elevación al meta-brain.\",\n  3_procedimental:\"skill.edit → actualiza SKILL en .arqux/skills/. Para procedimientos repetibles que guian al agente.\","}
HDL:levels{body:"identity.record, cortex.entry.add, skill.edit"}
AXM:elevation_compounds{body:"Los 3 niveles se alimentan entre sí: (1) conductual repetido se eleva a contextual, (2) contextual validado por el Arquitecto se eleva a procedimental."}
AXM:identity_is_curated{body:"El espacio de identidad solo recibe lecciones CONDUCTUALES duraderas sobre la interacción agente-Arquitecto. Lo que se establece en un proyecto NO va a la identidad — permanece en el brain del proyecto. La guarda de destino y el filtro E023 están exentos ÚNICAMENTE para LNG kind=behavioral en la sección titulada BEHAVIORAL LESSONS de artefactos usage:identity (BLP-020)."}

$3: CLASSIFICATION — Inmediato

SKL:classify_inmediato{body:"1:\"Al encontrar un patron o error: clasificar INMEDIATAMENTE en el nivel correcto:\",\n  \"   CONDUCTUAL → identity.record(kind=behavioral) → identidad, sección BEHAVIORAL LESSONS (BLP-020)\",\n  \"   CONTEXTUAL → cortex.entry.add → brain.cortex del proyecto (LNG $7 / KNW $10); identity.record(kind!=behavioral) también archiva en brain $7\",\n  \"   PROCEDIMENTAL → skill.edit (workflow o procedimiento)\",\n  2:\"NO esperar a tener los 3 niveles. Guardar donde corresponda ahora.\",\n  3:\"La elevación (SES→LNG→KNW→SKILL) es POSTERIOR — no detener el trabajo actual para elevacion.\","}
HDL:classify{body:"identity.record, skill.edit"}
AXM:classify_now{body:"Clasificar inmediatamente al detectar. NO guardar como memoria ni esperar a tener los 3 niveles completos."}
AXM:knw_self_contained{body:"Al consolidar LNG → KNW, eliminar los LNG fuente. El KNW debe ser auto-suficiente: contener toda la informacion que los LNG individuales cubrian, sin requerir que el lector recurra a los entries originales. Mantener LNG detallados + KNW compacto = inflacion de tokens. KNW reemplaza, no complementa."}

$4: ELEVATION — SES → LNG → KNW

SKL:elevation_pipeline{body:"1:\"SES → LNG (auto): cierre de sesion via session.close() genera LNG candidate.\",\n  2:\"LNG → KNW (propuesta): cortex.learn escanea y propone cuando promotion_score >= 8.\",\n  3:\"KNW → SKILL (manual): Arquitecto decide si conocimiento consolidado merece skill propio.\",\n  4:\"LNG → KNW manual (alternativa): CortexWrite directo para consolidacion inmediata. Siempre eliminar LNG fuente tras consolidar.\""}
HDL:elevation{body:"cortex.learn.elevate"}
AXM:elevation_auto{body:"La elevacion automatica requiere recurrencia entre sesiones. Lecciones de una sola sesion NO son candidatas hasta que reaparezcan."}
POL:promotion_thresholds{body:"ses:1, lng:3, knw:8, auto_knw:13"}
POL:cooling{body:"half_life_days:7, min_score_to_survive:1"}
POL:detection{body:"same_sigil_in_window:3, window_hours:72, cross_session:true"}
POL:auto_ses_to_lng{body:"when:\"promotion_score>=8|user_validated=true\", action:\"apply\""}
POL:auto_lng_to_knw{body:"when:\"promotion_score>=13|user_validated=true|risk_weight>=8\", action:\"apply\", requires:\"admin_policy\""}

$5: EXCEPTIONS — Elevation from placeholders

AXM:no_elevate_placeholders{body:"NO elevar entries con campos placeholder o default (risk=pending, mitigation=pending, cause=not_specified, prevention=not_applicable). La elevacion desde datos genericos produce KNW sin valor semantico. Solo entries con contenido real y recurrencia entre sesiones merecen elevation."}
SKL:elevation_placeholders{body:"type:\"contextual\", cause:\"cand_001/002 rejected by Architect — RSK/WRK placeholders produjeron CNST/SES generica sin valor\", lesson:\"No elevar entries con valores placeholder. La elevacion desde datos semanticamente vacios produce conocimiento vacio. Verificar contenido real antes de proponer.\""}

$6: CONSOLIDATION — LNG → KNW manual

SKL:consolidate_manual{body:"1:\"Identificar LNGs relacionados por topico (revisar brain.cortex $7)\",\n  2:\"Agrupar en clusters semanticos (handler rules, architect comm, infra, etc.)\",\n  3:\"Redactar KNW auto-suficiente que resuma TODOS los LNGs del cluster\",\n  4:\"ESCRIBIR KNW en brain.cortex $10 via cortex.entry.add o write directo\",\n  5:\"ELIMINAR los LNGs fuente de $7 (ya no son necesarios)\",\n  6:\"Verificar: el KNW cubre la informacion sin requerir los LNG originales\",\n  key_rule:\"KNW auto-suficiente: no mantener LNG detallados como 'respaldo'. KNW reemplaza, no complementa. Reduccion de tokens es el objetivo.\","}
