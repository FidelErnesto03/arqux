# BLP-004 — Revisión Heimdall del modelo real y del BLP

- **Fecha:** 2026-11-28
- **Revisor:** Heimdall
- **Ejecutor:** Alfred
- **BLP:** BLP-004 (CYCLE-18) — C1-A Visual Prototype v0.31
- **Refs:** v0.31, ADR-002, ADR-003, ADR-005, `REAL-WORKSPACE-MODEL.md`, `GAP-v0.31.md`.
- **Veredicto:** **Aprobado para `ready`.** Sin hallazgos bloqueantes.

## Ronda 1 — hallazgos y disposición

| ID | Severidad | Hallazgo | Disposición |
|---|---|---|---|
| H-01 | Alta | El BLP mezclaba niveles: workspace (21/18/23), ARQUX (18 ciclos/215 BLPs/84 tareas/645 eventos/220 lecciones) e identidades (7) como si fueran un solo conteo. | Se separó **workspace breakdown**, **matriz por proyecto** y **detalle ARQUX**; cada cifra tiene nivel y fuente. |
| H-02 | Alta | “23 proyectos con .arqux” era impreciso: incluye workspace root, un sandbox y proyectos anidados. | Se reemplazó por **política de inclusión** registered/governed/nested/sandbox/workspaceRoot y conteo calculado, sin hardcodear 21/23. |
| M-01 | Media | Faltaba matriz por proyecto; el workspace no se podía comprender solo con ARQUX. | AC-27 + T-3.9: matriz por proyecto con ciclos, BLPs, tareas, eventos, agentes, health y registry status. |
| M-02 | Media | No había regla de reconciliación registro vs descubrimiento. | Política de inclusión en §6/§7; AC-21 y T-1.6. |
| M-03 | Media | “Handlers verdad, brain advisor” sin mostrar discrepancia. | AC-22 y T-2.7: delta handler vs brain, timestamp y stale. |
| M-04 | Media | “Sanitizado” sin definir qué se preserva y qué se reemplaza. | AC-28 y T-1.7: preservar IDs/estado/conteos/relaciones; reemplazar nombres/paths; sin secretos. |
| M-05 | Media | Atribución faltante (`anonymous`) no estaba en el snapshot. | AC-24 y casos de deriva. |
| M-06 | Media | SES open con `total=null` podía leerse como tiempo productivo. | AC-24: elapsed window vs total null. |
| M-07 | Media | CYCLE done con task open no estaba en los casos de deriva. | AC-24 y DERIVA.md. |
| M-08 | Media | Nested BEX/DEX/NEX no estaban en la matriz. | AC-25 y T-1.6. |
| M-09 | Media | Issue count podía confundirse con intervención humana. | AC-26: intervención desde BLPs blocked/HUMAN. |
| M-10 | Baja | Riesgo de hardcodear 21/23/215. | Regla 19 + nota de snapshot de referencia + AC-21. |

## Ronda 2 — verificación final

| Control | Resultado |
|---|---|
| ACs | 28 |
| Tareas | 30 |
| Riesgos | 21 |
| Placeholders | 0 |
| AC/tareas fuera de sección | 0 |
| “23 proyectos” hardcodeado | 0 |
| “21/18/23” hardcodeado | 0 |
| Diagramas §5/§8/§9 | PASS 3/3, D1-D5 en `true` |
| Quality gates §18 | 7/7 ✅ |
| Snapshot de referencia | Nota explícita: recalcular en implementación |

## Condiciones

- C1-A offline con snapshot sanitizado; live en C1-B/C2.
- Sin MCP real, mutaciones, HMAC-required, auth C1-B ni datos productivos.
- Métricas desde handlers; brain como advisor con timestamp.
- Conteos calculados; nunca 21/23/215 hardcodeados.
- Proyectos anidados con badge; sandbox excluido por defecto.
- Deriva visible: anonymous, SES open, CYCLE/task, governor histórico.

## Veredicto

**BLP-004 queda idóneo para `ready`.** El modelo real está incorporado: workspace → proyectos → ciclos → BLPs → tareas → evidencia, con matriz por proyecto, reconciliación, provenance y deriva explícita. No hay hallazgos bloqueantes.
