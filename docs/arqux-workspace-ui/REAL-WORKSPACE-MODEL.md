# Modelo real del workspace ArqUX

- **Fecha:** 2026-11-28
- **Método:** lectura read-only vía handlers MCP y estructura de `.arqux/` (sin mutar).
- **Propósito:** fijar los niveles, entidades, métricas y recorridos reales antes de diseñar la UI. No inventar una estructura supuesta.

## 1. Niveles reales

| Nivel | Entidad | Dónde vive | ID | Estado | Métricas reales | Fuente |
|---|---|---|---|---|---|---|
| L0 | Workspace | `/home/vatrox/workspace/.arqux/` | workspace | registry + meta-brain | proyectos, ciclos abiertos, BLPs, eventos, salud | `workspace.status`, `meta-brain.cortex` |
| L0 | Proyecto registrado | `.arqux/meta-brain.cortex` `$10` + directorio con `.arqux/` | nombre/path | current | BLPs done/draft/cancelled, tests, tareas | `workspace.status`, `$10 REGISTRY` |
| L1 | Proyecto gobernado | `<project>/.arqux/` | project path | current | ciclos, agentes activos, BLPs, tareas, evidencia | `project.status`, `cycle.list`, `blueprint.list`, `task.list` |
| L2 | Ciclo | `<project>/.arqux/cycles/CYCLE-N/` | `CYCLE-N` | open/closed/done | BLPs, tareas, manifest, gates, sello | `cycle.current`, `cycle.list`, `cycle.cortex` |
| L3 | Blueprint | `cycles/CYCLE-N/blueprints/BLP-N.md` | `CYCLE-N/BLP-N` | draft/ready/in_progress/done/blocked/cancelled | tareas, ACs, riesgos, evidencia, gates | `blueprint.list`, `blueprint.read` |
| L4 | Tarea | `cycles/CYCLE-N/tasks/T-NNN.cortex` | `CYCLE-N/T-NNN` (compuesto) | draft/open/done/blocked | objetivo, procedimiento, criterios, evidencia | `task.list`, `task.read` |
| L5 | Evidencia / traza | brain PULSE + timelog `$5 EVENTS` + issues | `E-xxxx` / SES | evento | actor, timestamp, kind, resultado, fuente | `evidence.list`, `timelog.query`, `session.status` |
| Transversal | Identidad / agente | `.arqux/identities/*.cortex`, bindings | `alfred`, `heimdall`, … | current | rol, contrato, sesiones, agentes activos | `identity.get`, `project.status` |
| Transversal | Sesión / timelog | `.arqux/timelog/SES*.cortex` | `SESxxx` | open/closed | elapsed window, total solo si cerrado | `session.status`, `timelog.query` |
| Transversal | Conocimiento | brain `$3/$8`, `.arqux/skills`, `.arqux/loops` | LNG/KNW/skill/loop | current | lecciones, skills, loops, políticas | `project.lessons`, `skill.list`, `loop.list` |
| Transversal | Incidencias | `.arqux/issues/` | issue id | open/verified/… | 0 abiertas hoy en ARQUX; historial verificado | `issue.list` |
| Transversal | Salud / gobierno | `workspace.status` health, `.arqux/audits`, `reports` | — | pass/warn/fail | 7 pass / 0 fail / 2 warn | `workspace.status` |

## 2. Snapshot real (2026-11-28)

**Workspace**
- `workspace.status`: **21 proyectos** listados.
- `meta-brain.cortex $1`: **18 proyectos**; `$10 REGISTRY`: ≥18 dominios + identidades.
- 7 identidades workspace (`alfred`, `auditor`, `executor`, `governor`, `heimdall`, `jarvis`, `seshat`).
- Health: **7 pass / 0 fail / 2 warn**.
- Existen proyectos anidados con `.arqux/` propio: `Manhattan/BEX`, `Manhattan/DEX`, `Manhattan/NEX`.

**ARQUX**
- 18 ciclos: **17 closed + 1 open** (`CYCLE-18`).
- BLPs (`workspace.status`): 190 done, 1 ready, 3 in progress, 16 draft, total 215. `blueprint.list(status=blocked)` devuelve 1 (`BLP-015`). **La suma de estados no reconcilia con el total.**
- Tareas: **84** → 71 done, 9 open, 4 draft, 0 blocked.
- Evidencia: **645 eventos** (brain PULSE).
- Issues: **0 open**; historial verificado.
- Conocimiento: **220 lecciones** contextuales; **7 skills**; **1 loop** (`higiene_memoria`).
- Agentes activos: **28**.
- Sesión actual: `SES024` **open**; `elapsed` = 496318 s es ventana, `total_seconds = null` mientras está abierta.

**Otros proyectos**
- Manhattan: 11 ciclos, 23 agentes activos; subproyectos BEX/DEX/NEX.
- CODEC-CORTEX: 4 ciclos, 4 agentes activos.

## 3. Deriva y parcialidad real (la UI no debe ocultarla)

| Caso real | Qué muestra | Implicación UI |
|---|---|---|
| Proyectos 18 (meta-brain) vs 21 (`workspace.status`) | Registro desincronizado | Mostrar “registrado / gobernado / no registrado” y reconciliar; no elegir un número como verdad |
| ARQUX brain: `blueprints_done=1`, `tasks_done=1`, `cycles_closed=1`, `tasks_active=1` | Métricas manuales/stale | Métricas desde handlers; brain como advisor con timestamp; marcar “desactualizado” |
| Brain focus CYCLE-17 / BLP-003 vs ciclo real CYCLE-18 / BLP-004 draft | Estado de foco stale | Mostrar foco real del handler y la discrepancia, no el texto del brain como verdad |
| BLPs: 190+1+3+16+1 bloqueado ≠ total 215 | Conteos inconsistentes | Mostrar numerador/denominador y “parcial/desconocido”; nunca porcentaje inventado |
| Tareas `T-002` en CYCLE-02/07/08/12/14/15/16 | IDs repetidos | IDs compuestos `proyecto/ciclo/tarea`; no navegar por ID suelto |
| Evidencia con actor `anonymous` | Atribución faltante | Mostrar “actor no registrado”; no atribuir a Alfred |
| Issues 0 open pero 645 eventos | Issue ≠ intervención humana | “Mi intervención” se calcula de BLPs bloqueados/HUMAN, no de issues |
| `SES024` open, total null | Elapsed no es tiempo productivo | Mostrar ventana abierta, no total inventado |
| `CYCLE-02` done con `T-002` open | Ciclo cerrado con tarea abierta | Mostrar ambos estados y la inconsistencia; no inferir cierre limpio |
| `hermes` governor histórico sin identidad actual | Provenance histórica | Mostrar gobernador histórico como dato, no como identidad vigente |
| Manhattan/BEX/DEX/NEX | Proyectos anidados | Árbol de contención con subproyectos, no lista plana |

## 4. Forma natural de trabajo

1. **Workspace**: ver proyectos, ciclos abiertos, BLPs por estado, eventos recientes y salud. Pregunta: ¿qué existe y qué requiere mi criterio?
2. **Proyecto**: ver ciclos, agentes activos, BLPs, tareas, issues, lecciones, skills, loops. Pregunta: ¿cómo evoluciona este proyecto?
3. **Ciclo**: ver manifest, BLPs, tareas, gates, condiciones de cierre, sello. Pregunta: ¿qué falta para cerrar?
4. **Blueprint**: ver contrato, tareas, ACs, riesgos, evidencia. Pregunta: ¿qué se prometió y qué se verificó?
5. **Tarea**: ver objetivo, procedimiento, criterios, evidencia, sesión/timelog. Pregunta: ¿qué se hizo y con qué prueba?
6. **Evidencia/traza**: ver evento, actor, timestamp, fuente, hash/validación. Pregunta: ¿qué puedo comprobar?
7. **Transversales**: identidades/sesiones, conocimiento, issues, gobierno/salud. Pregunta: ¿quién, qué aprendimos, qué reglas aplican?

La UI debe responder **qué existe, qué cambió, qué requiere criterio, qué puedo inspeccionar y qué es desconocido**. No debe ser un catálogo CRUD ni un grafo de 7 nodos.

## 5. Mapa a los 7 espacios y 11 módulos

| Espacio | Datos reales | Módulos |
|---|---|---|
| Inicio | workspace.status, proyectos, BLPs por estado, eventos, health | UI-01 |
| Proyectos | árbol proyecto → ciclos → BLPs, subproyectos | UI-02 |
| Mi intervención | BLPs blocked/HUMAN, no issues | UI-06 |
| Agentes | 7 identidades, 28 agentes activos, sesiones/handoffs | UI-07 |
| Conocimiento | 220 lecciones, 7 skills, 1 loop, políticas | UI-08 |
| Trazabilidad | 645 eventos, timelogs, issues, sellos | UI-09 |
| Gobierno | políticas, identidades/permisos, skills, loops, integraciones, salud | UI-10, UI-11, UI-03/04/05 como detalle |

## 6. Estrategia de fixture para C1-A

**No usar un fixture de 7 nodos.** Usar un **snapshot read-only de forma real**, sanitizado:

- Cardinalidad real: 21 proyectos (incluyendo anidados), 18 ciclos, 215 BLPs, 84 tareas, 645 eventos, 7 identidades, 7 skills, 1 loop, 220 lecciones.
- Estados reales: 1 blocked, 1 ready, 3 in progress, 16 draft, 0 open issues, SES024 open, actores anonymous, métricas stale.
- Etiquetas sintéticas donde haga falta, pero **misma forma, mismos niveles, mismas relaciones, mismos estados y mismas ausencias**.
- `fixture-visual-03` se conserva como subconjunto nombrado para WF-01..WF-10; el snapshot real-shape es la vista workspace/proyecto.
- En C1-A: snapshot congelado, offline. En C1-B/C2: adapter live a los mismos handlers.

## 7. Ajustes que esto impone a BLP-004

- AC-06: reemplazar “fixture-visual-03 toy” por “snapshot real-shape + visual-03 como subconjunto”.
- AC-01/AC-02: incluir 21 proyectos, anidados y reconciliación registro/`.arqux`.
- Nuevo AC de métricas: fuente, timestamp, numerador/denominador, completitud y stale.
- Nuevo AC de IDs compuestos y colisiones de tarea.
- Nuevo AC de atribución faltante (`anonymous`).
- Nuevo AC de sesión abierta (`total=null`, elapsed ventana).
- Nuevo AC de “issue count ≠ intervención humana”.
- Tareas: exportador de snapshot read-only, reconciliación de registro, casos de deriva, métricas con provenance.
- Riesgos: conteos inconsistentes, métricas stale, atribución faltante, proyectos anidados.

## 8. Decisiones abiertas para el Arquitecto

1. **Alcance de proyectos:** ¿los 21 de `workspace.status`, los 23 con `.arqux/` (incluyendo anidados), o el registro canónico del meta-brain? Propuesta: mostrar los gobernados por `.arqux/`, marcar registrados/no registrados y reconciliar.
2. **Anidados:** ¿`Manhattan/BEX`, `DEX`, `NEX` como subproyectos de Manhattan o proyectos de primer nivel? Propuesta: subproyectos con badge.
3. **Fixture C1-A:** ¿snapshot real sanitizado (recomendado) o fixture toy de la spec? Propuesta: snapshot real-shape + `fixture-visual-03` como subconjunto.
4. **Métricas:** ¿handlers como verdad y brain como advisor (recomendado), o brain como verdad? Propuesta: handlers; mostrar discrepancia.
5. **Datos reales:** ¿C1-A con snapshot sanitizado y C1-B live (recomendado), o todo sintético? Propuesta: snapshot sanitizado ahora, live después.
