# METRICS — Workspace real-shape

- **Snapshot:** 2026-11-28T13:10:00Z
- **Fuente:** handlers read-only; brain como advisor.
- **Regla:** cada métrica muestra fuente, completitud y, cuando aplica, numerador/denominador.

## Workspace

| Métrica | Valor | Fuente |
|---|---:|---|
| Proyectos registrados | 21 | workspace.status |
| Raíces .arqux | 22 | descubrimiento |
| Anidados | 3 | descubrimiento |
| Sandbox | 1 | descubrimiento |
| Salud | 7 pass / 2 warn | workspace.status |

## ARQUX

| Métrica | Valor | Fuente |
|---|---:|---|
| Ciclos | 18 (1 abierto) | cycle.list |
| BLPs | 215 (190 done) | blueprint.list |
| Tareas | 84 (9 open) | task.list |
| Eventos | 665 | evidence.list |
| Lecciones | 220 | project.lessons |
| Skills / loops | 7 / 1 | skill.list / loop.list |
| Agentes | 28 | project.status |

## Matriz por proyecto

| Proyecto | BLPs | Tareas | Eventos | Issues | Completitud |
|---|---:|---|---:|---:|---|
| ARQUX | 215 | 9/84 | 665 | 0 | complete |
| Manhattan | 103 | 15/160 | 706 | 10 | complete |
| CODEC-CORTEX | 27 | 2/10 | 39 | 0 | complete |
| Conquistadores | 59 | 0/25 | 181 | 7 | complete |
| ENVX_MCP | 92 | 7/37 | 52 | 0 | complete |
| EXPERTA | 30 | 0/16 | 428 | 1 | complete |
| heimdall-arqux-audit | 92 | 6/8 | 861 | 7 | complete |
| Banco Familiar | 3 | no disponible | no disponible | no disponible | partial |
| ENVX | 1 | no disponible | no disponible | no disponible | partial |
| ENVX_INFRA | 7 | no disponible | no disponible | no disponible | partial |
| ENVX_OPER | 6 | no disponible | no disponible | no disponible | partial |
| FIDEL | 3 | no disponible | no disponible | no disponible | partial |
| LOCAL | 0 | no disponible | no disponible | no disponible | partial |
| mi_club | 18 | no disponible | no disponible | no disponible | partial |
| Proyecto_X | 11 | no disponible | no disponible | no disponible | partial |
| WHISHPER | 0 | no disponible | no disponible | no disponible | partial |
| ENVX_EXEC | 0 | no disponible | no disponible | no disponible | partial |
| ARQUX-portability-lab | 0 | no disponible | no disponible | no disponible | partial |
| Moriche | 0 | no disponible | no disponible | no disponible | missing |
| Prestadores_Conectados | 0 | no disponible | no disponible | no disponible | missing |
| BEX | 0 | no disponible | no disponible | no disponible | partial |
| DEX | 0 | no disponible | no disponible | no disponible | partial |
| NEX | 0 | no disponible | no disponible | no disponible | partial |
| codec-cortex-local-extras | 0 | no disponible | no disponible | no disponible | partial |

## Deriva

- **D-01**: 21 registered vs 18 meta-brain vs 22 governed roots; 1 sandbox; 3 nested
- **D-02**: brain ARQUX blueprints_done=1 vs 190 handler
- **D-03**: brain focus CYCLE-17 vs current CYCLE-18
- **D-04**: BLP states 190+1+3+16+1 no reconcilia con total 215
- **D-05**: T-002 existe en CYCLE-02/07/08/12/14/15/16
- **D-06**: eventos con actor anonymous
- **D-07**: SES024 open; total_seconds null; elapsed es ventana
- **D-08**: CYCLE-02 done con T-002 open

## Lectura

Las métricas del brain que no coinciden con los handlers se muestran como deriva (D-02, D-03). Un cero no reemplaza un desconocido: los proyectos sin tareas/eventos se muestran como “no disponible” con completitud parcial.
