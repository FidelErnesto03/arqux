# BLP-001 — Evidencia C0

- **SHA ARQUX:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Spec v0.3:** `docs/ArqUX_Workspace_UI_Diseno_v0.3_Especificacion_Maestra.md`
- **Fecha:** 2026-11-27T20:27:02.345050-03:00
- **Generado por:** Alfred (ejecución autónoma BLP-001)

> **Referencia normativa vigente (actualizada 2026-11-27):** `docs/ArqUX_Workspace_UI_Diseno_v0.31_Especificacion_Maestra.md` + `docs/ArqUX_ADR_002_Portal_Unico_Multi_Harness.md`. v0.3 se conserva como base histórica.

## Comandos / fuentes

```text
git rev-parse HEAD
handler.list(tier=FULL, limit=50, offset=0|50|100)
PYTHONPATH=src python3 introspection REGISTRY + permissions
Read: HANDLERS.md, PERMISSIONS.md, ARCHITECTURE.md
```

## Resultados

- Handlers registry vivo: 116
- Dominios: 18
- Matriz filas: 116
- Disposiciones: {'cubierta': 41, 'no_expuesta': 8, 'pendiente_bloqueada': 41, 'cubierta_indirecta': 26}
- Artefactos: MATRIX.md, matrix.csv, DISCREPANCIAS.md, DECISIONES-C0.md, EVIDENCIA.md

## Resoluciones Arquitecto (2026-11-27)

- Identidad humana = usuario SO; sin login local explícito.
- UI firma con usuario SO (mecanismo HMAC bridge a detallar en BLP-002).
- Todo pasa por dispatcher común MCP; sin endpoint genérico.
- Concurrencia de agentes, no de usuarios; usuario humano único.
- CortexOUT → DTO estructurado versionado: confirmado.
- Condicionales mutantes: preview/read-only por defecto + gate explícito: confirmado.
- Loops en primera entrega; definibles sin escribir CORTEX (UI/UX).
- Timelog externo: flujo gobernado por etapas confirmado.
- Métricas/estados nativos circunscritos al workspace gobernado.
- Acciones destructivas/admin circunscritas al workspace gobernado con gates de emergencia.

Actualización de artefactos: 2026-11-27T20:40:24.287022-03:00

## Ajuste de superficie humana (2026-11-27)

- Directriz: UI humana = supervisión, aprobación y verificación; no edición/construcción/edición extensiva. MCP orientado a agentes, no superficie 1:1.
- Matriz recalculada: {'cubierta': 25, 'no_expuesta': 65, 'pendiente_bloqueada': 6, 'cubierta_indirecta': 20}
- Actualización: 2026-11-27T20:44:56.114550-03:00
