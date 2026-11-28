# BLP-001 — Decisiones Bloqueantes C0 (input para BLP-002)

- **SHA:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Spec:** `docs/ArqUX_Workspace_UI_Diseno_v0.3_Especificacion_Maestra.md` §10.1, §9.4, §9.6, §12 C0, §14

> **Referencia normativa vigente (actualizada 2026-11-27):** `docs/ArqUX_Workspace_UI_Diseno_v0.31_Especificacion_Maestra.md` + `docs/ArqUX_ADR_002_Portal_Unico_Multi_Harness.md`. v0.3 se conserva como base histórica.

| # | Decisión | Severidad | Detalle | Refs | Resolución Arquitecto (2026-11-27) |
|---:|---|---|---|---|---|
| 1 | ADR-002 Identidad humana / principal UI | Critico | Definir principal humano, autenticación local, sesión web, mapeo a autorización ArqUX, separación humano vs agente/harness. Bloquea toda mutación privilegiada. | §10.1, §9.4, AC-05, AC-06 | **Resuelto:** no hay login local distinto al del SO; framework personal, sin login explícito. La identidad humana se asocia al usuario del sistema operativo. |
| 2 | Estrategia HMAC en UI | Critico | `blueprint.re_delegate`, `evidence.record`, `identity.record` exigen HMAC. Decidir si UI firma con credencial humana gobernada, si se crea capability específica, o si permanecen no expuestas. | §6.1, §10.1, PERMISSIONS.md | **Resuelto:** la UI firma con usuario del sistema operativo. Detalle de mecanismo (credencial local/HMAC bridge) a especificar en BLP-002. |
| 3 | Dispatcher común y allowlist | Alto | Toda mutación UI debe pasar por dispatcher gobernado compartido con MCP stdio; sin endpoint genérico de ejecución arbitraria. Definir contrato de capability allowlisted. | §9.2, §9.5, §10.2 | **Resuelto:** todo pasa por el despachador común del MCP. |
| 4 | Concurrencia y revisiones | Alto | Definir expected_revision/hash, serialización de mutaciones, comportamiento ante 409/conflicto, y no-retry en resultado desconocido. | §9.6, AC-07 | **Resuelto:** puede haber concurrencia de agentes, no de usuarios; siempre un solo usuario humano. |
| 5 | CortexOUT → DTO estructurado | Alto | Definir proyección estructurada para respuestas textuales; evitar parsing ad-hoc en frontend. Versionado de DTO. | §8.12, §9.5, §9.8 | **Resuelto:** de acuerdo. |
| 6 | Exposición de handlers condicionales | Alto | Handlers con flags mutantes (`fix`, `force`, `apply`, `content`, `action!=preview`, `!preview`) deben tener modo preview/read-only por defecto y gate explícito para mutación. | §6.1, §10.3 | **Resuelto:** de acuerdo. |
| 7 | Loops / automatización | Medio | Definir si loops entran en primera entrega; su semántica operativa requiere UX de riesgo, auditoría y límites. | §5(UI-11), §14 | **Resuelto:** loops entran en primera entrega; deben poder definirse sin requerir escribir CORTEX (UI/UX). |
| 8 | Proyección timelog externa | Medio | `timelog.project` tiene side effects externos y flujo preview/prepare/send/reconcile. Mantener fuera de C2/C3 inicial salvo ADR. | §5, §14 | **Resuelto:** correcto (mantener flujo gobernado por etapas; alcance según plan). |
| 9 | Métricas y estados nativos | Medio | Extraer enums/estados desde código/registry antes de DTO; prohibir métricas inventadas. | §7.1, §8.3, §8.12 | **Resuelto:** se circunscriben al workspace gobernado. |
| 10 | Acciones destructivas/administrativas | Medio | `workspace.init`, `project.init`, `blueprint.cancel`, `timelog.purge`, `cortex.write/patch/restore_backup` no exponer en UI general o requerir flujo de emergencia gobernado. | §6.1, §10.2 | **Resuelto:** se circunscriben al workspace gobernado; mantener controles/gates de emergencia según riesgo. |
