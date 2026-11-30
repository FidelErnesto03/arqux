# Inventario de métricas y datos

## 1. Resumen de fuente observada

| Elemento | Valor observado | Evidencia | Confianza |
|---|---|---|---|
| Endpoint agregado | `GET /api/snapshot` | `serve_ui.py`, respuesta 200 | Alta |
| Autenticación | `X-Arqux-Token` o sesión SameSite | `serve_ui.py`, prueba 401 sin token | Alta |
| Modo | `live:true` | snapshot `generated_at 2026-11-30T22:19:51Z` | Alta |
| Proyectos | 24 | snapshot | Alta |
| Ciclos | 19 | snapshot | Alta |
| BLPs | 224 | snapshot | Alta |
| Tareas | 110 | snapshot | Alta |
| Eventos incluidos | 200 | snapshot | Alta |
| Eventos reportados ARQUX | 1181 (`arqUX.events`) | snapshot | Alta |
| Identidades | 7 | snapshot | Alta |
| Sesiones incluidas | 1 en snapshot, 104 reportadas en UI Agentes | snapshot/UI `05-agentes.png` | Media (definiciones distintas) |
| Salud | pass 4 / fail 0 / warn 1 | snapshot workspace.health | Alta |

## 2. Métricas prioritarias

| Métrica | Definición comprobada | Fuente | Período y actualización | Decisión que ayuda a tomar | Riesgo o limitación |
|---|---|---|---|---|---|
| Proyectos registrados/gobernados | Conteos de workspace: `registered_projects`, `meta_brain_projects`, `governed_roots`, `nested_projects` | `/api/snapshot.workspace` | Snapshot generado al momento; live | Entender tamaño y cobertura del workspace | Usuario puede confundir “registrado” vs “gobernado”. |
| Salud del workspace | Pass/Warn/Fail de controles de governance | `workspace.health` | Al generar snapshot | Priorizar riesgos de gobernanza | No muestra detalle de control en tarjeta; requiere drill-down. |
| Ciclos abiertos/cerrados | `arqUX.cycles_open/closed` y por proyecto | snapshot/arqUX/projects | Live snapshot | Ver carga activa y cierre | No indica recencia/cambio temporal. |
| BLPs por estado | Conteos `done/ready/in_progress/draft/blocked/cancelled/total` | snapshot/arqUX/projects | Live snapshot | Ver avance y bloqueos contractuales | Suma por estados puede no reconciliar con total; requiere aviso visible. |
| Tareas por estado | Conteos `done/open/draft/blocked/total` | snapshot | Live snapshot | Detectar ejecución pendiente/bloqueada | Cobertura parcial por proyecto; “sin dato” no es cero. |
| Eventos reportados vs incluidos | ARQUX reporta 1181, snapshot incluye 200 | `arqUX.events`, `events.length` | Live snapshot | Evaluar trazabilidad disponible en UI | Puede interpretarse como pérdida de datos si no se explica. |
| Sesiones/tiempo cerrado | UI agrega sesiones, bloques, tiempo cerrado, ventana abierta | `timelog_summary`/UI Agentes | Live al consultar | Evaluar esfuerzo/actividad por proyecto | “Ventana abierta ≠ tiempo productivo”; definición debe permanecer visible. |
| Incidencias abiertas | `intervention.issues_open_by_project`, issues list | snapshot/`issue_list` | Live | Detectar atención requerida | 0 issues no significa ausencia de bloqueos. |
| Conocimiento (AXM/KNW/LNG/LIM) | Conteos por sigilo | `cortex_entry_list` | Cacheado por sesión/proyecto en UI; refresco manual | Evaluar madurez y deuda de conocimiento | Heurísticas de elevación son sugerencias, no reglas. |

## 3. Métricas con definición no completamente verificada

| Métrica/UI | Observación | Estado | Qué falta verificar |
|---|---|---|---|
| “Atención requerida” agregada | Compuesta por gates/bloqueos/deriva en UI | No verificado completamente | Fórmula exacta y ponderación en código. |
| “Tiempo cerrado” | Definido en UI como unión de intervalos | Parcialmente confirmado por código/nota | Confirmar con dataset de prueba con solapamientos. |
| “Progreso” visual por BLP/ciclo | Barras/iconos de estado | Parcial | Confirmar que no se presenta como % completitud global. |
| Comparación entre proyectos | Barras/counts | Observado | Normalización por tamaño, cobertura y periodo. |

## 4. Recomendaciones de datos

1. **Mostrar definición al hover/click** para toda métrica principal: fuente, periodo, actualización, cobertura.
2. **Separar contado, estimado, desconocido.** Nunca convertir null en 0.
3. **Agregar “última actualización” global y por bloque** con semántica consistente.
4. **Etiquetar métricas derivadas** (“calculado por UI”) vs “reportado por handler”.
5. **Evitar rankings implícitos** salvo normalización explícita.
