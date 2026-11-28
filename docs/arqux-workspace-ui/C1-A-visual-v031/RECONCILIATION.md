# RECONCILIATION — Registro de proyectos

- **Fecha:** 2026-11-28T13:10:00Z
- **Fuente:** snapshot read-only de handlers; sin paths ni secretos.
- **Regla:** el conteo se calcula; no se hardcodea 21/23/215.

## Breakdown

| Nivel | Conteo | Fuente |
|---|---:|---|
| Proyectos registrados | 21 | workspace.status |
| Meta-brain | 18 | meta-brain $1 |
| Raíces .arqux gobernadas | 22 | descubrimiento .arqux |
| Proyectos anidados | 3 | Manhattan/BEX, DEX, NEX |
| Sandbox | 1 | UTILS/codec-cortex-local-extras |
| Workspace root | 1 | .arqux del workspace (no es proyecto) |

## Matriz por proyecto

| Proyecto | Registro | Ciclos | BLPs | Tareas open/total | Eventos | Issues | Completitud |
|---|---|---:|---:|---|---:|---:|---|
| ARQUX | registered | 18 | 215 | 9/84 | 665 | 0 | complete |
| Manhattan | registered | 11 | 103 | 15/160 | 706 | 10 | complete |
| CODEC-CORTEX | registered | 4 | 27 | 2/10 | 39 | 0 | complete |
| Conquistadores | registered | 6 | 59 | 0/25 | 181 | 7 | complete |
| ENVX_MCP | registered | 7 | 92 | 7/37 | 52 | 0 | complete |
| EXPERTA | registered | 4 | 30 | 0/16 | 428 | 1 | complete |
| heimdall-arqux-audit | registered | 5 | 92 | 6/8 | 861 | 7 | complete |
| Banco Familiar | registered | 1 | 3 | no disponible | no disponible | no disponible | partial |
| ENVX | registered | 1 | 1 | no disponible | no disponible | no disponible | partial |
| ENVX_INFRA | registered | 1 | 7 | no disponible | no disponible | no disponible | partial |
| ENVX_OPER | registered | 1 | 6 | no disponible | no disponible | no disponible | partial |
| FIDEL | registered | 1 | 3 | no disponible | no disponible | no disponible | partial |
| LOCAL | registered | 1 | 0 | no disponible | no disponible | no disponible | partial |
| mi_club | registered | 0 | 18 | no disponible | no disponible | no disponible | partial |
| Proyecto_X | registered | 2 | 11 | no disponible | no disponible | no disponible | partial |
| WHISHPER | registered | 0 | 0 | no disponible | no disponible | no disponible | partial |
| ENVX_EXEC | registered | 0 | 0 | no disponible | no disponible | no disponible | partial |
| ARQUX-portability-lab | registered | 1 | 0 | no disponible | no disponible | no disponible | partial |
| Moriche | missing | 0 | 0 | no disponible | no disponible | no disponible | missing |
| Prestadores_Conectados | missing | 0 | 0 | no disponible | no disponible | no disponible | missing |
| BEX | nested | 0 | 0 | no disponible | no disponible | no disponible | partial |
| DEX | nested | 1 | 0 | no disponible | no disponible | no disponible | partial |
| NEX | nested | 0 | 0 | no disponible | no disponible | no disponible | partial |
| codec-cortex-local-extras | sandbox | 0 | 0 | no disponible | no disponible | no disponible | partial |

## Deriva

- **D-01** (registry): 21 registered vs 18 meta-brain vs 22 governed roots; 1 sandbox; 3 nested
- **D-02** (metrics): brain ARQUX blueprints_done=1 vs 190 handler
- **D-03** (focus): brain focus CYCLE-17 vs current CYCLE-18
- **D-04** (counts): BLP states 190+1+3+16+1 no reconcilia con total 215
- **D-05** (ids): T-002 existe en CYCLE-02/07/08/12/14/15/16
- **D-06** (attribution): eventos con actor anonymous
- **D-07** (session): SES024 open; total_seconds null; elapsed es ventana
- **D-08** (state): CYCLE-02 done con T-002 open

## Lectura

El workspace no se reduce a un número: hay proyectos registrados, raíces gobernadas, anidados y un sandbox. La UI muestra el desglose y marca lo no disponible. No se inventan proyectos ni conteos.
