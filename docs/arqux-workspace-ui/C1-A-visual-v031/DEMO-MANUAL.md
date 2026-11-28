# DEMO-MANUAL — C1-A v0.31 (workbench UX v4)

> Guion de recorrido manual para el Arquitecto. **No es una autoevaluación**: cada ítem lo observás vos.
> Demo local: `http://127.0.0.1:<puerto>/` (la imprime `npm run demo`) · refrescá con `Ctrl+Shift+R` antes de empezar.
> Base normativa: `docs/ArqUX_UX_Prototype_v4.html`. Sin mutaciones, sin MCP real, sin auth C1-B.
> Si algo parece roto, anotalo antes de corregirlo.

---

## 0. Antes de empezar

| Comprobación | Esperado |
|---|---|
| badge visible en la barra superior | `C1-A v0.31` |
| pie del sidebar | `Local · snapshot documental` |
| sidebar | grupos: Espacio personal (Inicio, Mi intervención, Proyectos), Proyectos (ARQUX, Manhattan, CODEC-CORTEX), Conocimiento y control (Agentes, Conocimiento, Trazabilidad, Gobierno) |
| barra de pestañas | una pestaña `Workspace local` |
| consola del navegador | sin errores |

---

## 1. Recorridos WF-01…WF-10

| # | Entrada | Acción | Observar |Tu juicio |
|---|---|---|---|---|
| WF-01 | `#/inicio` | abrir | «Tu atención, primero» (BLP-015 + discrepancias), métricas con fuente debajo de cada número, línea `Snapshot documental · Sin conexión a MCP` | ☐ PASS ☐ PARTIAL ☐ FAIL |
| WF-02 | sidebar **Proyectos** | clic | métricas 21/18/22 + nota «Correspondencia individual no disponible» + tabla jerárquica con anidados (↳ BEX/DEX/NEX) | ☐ |
| WF-03 | fila **ARQUX** | clic | detalle de proyecto con métricas; crumb `Workspace / Proyectos / ARQUX` | ☐ |
| WF-03b | botón **←** de la barra | clic | vuelve exactamente a Proyectos (pila de la pestaña), no al inicio | ☐ |
| WF-04 | `#/ciclo/CYCLE-18` | abrir | ciclo con `Manifest/Gates/Sello: No suministrado` y entidades documentadas (BLP-004) | ☐ |
| WF-05 | `#/blp/BLP-004` | abrir | BLP-004 con contrato/ACs marcados «No suministrado»; vistas Resumen/Relaciones/Fuente | ☐ |
| WF-06 | `#/tarea/CYCLE-02/T-002` | abrir | tarea open; en su ciclo el aviso «Cierre inconsistente» (closed con tarea open) | ☐ |
| WF-07 | sidebar **Mi intervención** | abrir | bloqueo BLP-015 + calidad/consistencia + panel «Decisión simulada — sin autoridad real» | ☐ |
| WF-07b | `Aprobar (simulado)` sin motivo | clic | exige escribir el motivo; con motivo: toast «Decisión simulada registrada. Sin cambios en ArqUX» | ☐ |
| WF-08 | sidebar **Conocimiento** y **Trazabilidad** | abrir | cardinalidades 220 lecciones/7 skills/1 loop; eventos con actor `anonymous → Actor no registrado` | ☐ |
| WF-09 | sidebar **Agentes** | abrir | 7 identidades vigentes + SES024 (`elapsed` vs `total no disponible`) + hermes histórico | ☐ |
| WF-10 | sidebar **Gobierno** | abrir | salud 7/0/2, políticas, reconciliación 21/18/22, 8 casos de deriva (D-01…D-08) | ☐ |

---

## 2. Mecánica del workbench (v4)

| Prueba | Cómo | Esperado |Tu juicio |
|---|---|---|---|
| Pestañas con pila | `+` en la barra de pestañas; navegar en cada una | cada pestaña tiene su propio historial atrás/adelante | ☐ |
| Cerrar pestaña | `×` en la pestaña | cierra y activa la anterior; la primera no se puede cerrar | ☐ |
| Ctrl+clic | Ctrl+clic en un item/métrica | abre la entidad en **pestaña nueva** | ☐ |
| Ctrl+K | `Ctrl+K`, tipear `BLP`, flechas, Enter | diálogo con recientes; Enter abre el resultado activo | ☐ |
| Vista Relaciones | en una entidad, pestaña **Relaciones** | grafo de 3 columnas; líneas continuas = pertenencia, discontinuas = contextuales | ☐ |
| Vista Fuente | pestaña **Fuente y trazabilidad** | procedencia declarada + «Timestamp individual: no suministrado» | ☐ |
| Vista rápida | en el grafo, clic en la entidad raíz (o botón Vista rápida) | inspector lateral con conexiones y fuente; `Esc` lo cierra | ☐ |
| Inventario | abrir Blueprints de ARQUX | filas paginadas 20/pág, columna `Documento`/`Muestra`, filtro por estado, búsqueda local | ☐ |
| Deriva honesta | en Blueprints, mirar la distribución | estados suman 222 vs total 215; se declara como diferencia (D-04), no se corrige en silencio | ☐ |
| Favorito | botón `☆ Guardar` en una entidad | aparece `★ Favorito`, grupo Favoritos en el sidebar y `?fav=` en la URL | ☐ |
| Tema | botón `◐` | alterna claro/oscuro; la URL lleva `?theme=dark` | ☐ |
| Deep link | copiar la URL con `#/e/…`, abrirla en pestaña nueva | carga la misma entidad y vista | ☐ |
| Alias legado | abrir `#/blp/BLP-015` o `#/proyectos` | resuelven al modelo nuevo sin romperse | ☐ |
| Atajos | `Alt+←` / `Alt+→` | atrás/adelante por la pila de la pestaña | ☐ |
| Sin almacenamiento | DevTools → Application → Local/Session Storage | **vacío**; el estado vive en la URL y en memoria | ☐ |
| Menú móvil | viewport ≤800 px | botón ☰ despliega el sidebar | ☐ |

---

## 3. Gates que solo vos podés cerrar

| Gate | Prueba | Resultado |
|---|---|---|
| VF-02 / VF-03 | **Primer vistazo:** abrir `#/inicio`, mirar 5 s, tapar la pantalla y decir qué requiere tu criterio y cuántos proyectos hay | ☐ acertó ☐ no |
| VF-02 | **Navegación frecuente:** llegar al BLP-004 en ≤3 interacciones | ☐ PASS ☐ FAIL |
| VF-11 | colecciones grandes (215 BLPs / 665 eventos) fluidas en navegador real | ☐ PASS ☐ PARTIAL ☐ NO PROBADO |
| FP-03 / FP-10 | 30 actualizaciones de atributos / delta live | ☐ PASS ☐ PARTIAL ☐ NO PROBADO |
| FP-09 | lector de pantalla + zoom 200 % + reflow 320 px | ☐ PASS ☐ PARTIAL ☐ NO PROBADO |
| FP-12 | fluidez percibida al navegar/buscar | ☐ fluida ☐ aceptable ☐ lag |
| FP-15 / VF-15 | auditoría visual independiente y coherencia de marca | ☐ PASS ☐ PARTIAL |
| UX 5+10 | prueba con participantes (si no hay disponibilidad, declarar pendiente) | ☐ realizada ☐ pendiente |

### Heurísticas UX (marcar las que fallan)

☐ Visibilidad del estado · ☐ correspondencia sistema/mundo real · ☐ control y libertad · ☐ consistencia y estándares · ☐ prevención de errores · ☐ reconocer antes que recordar · ☐ flexibilidad/atajos · ☐ estética minimalista · ☐ recuperarse de errores · ☐ ayuda y documentación.

---

## 4. Cierre

| Opción | Marca |
|---|---|
| **APROBAR C1-A** — acepto los PARTIAL declarados como trabajo de C1-B/C4 | ☐ |
| **APROBAR CON CONDICIONES** — detallar abajo | ☐ |
| **RECHAZAR / REVISAR** — detallar abajo | ☐ |

**Observaciones del Arquitecto:**

_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

**Fecha:** ___________

> Con el resultado de esta hoja, Alfred certifica los ACs, actualiza `GATE-AUDIT.md` y `EVIDENCIA.md`, y cierra BLP-004 si corresponde. Sin aprobación, BLP-004 permanece `in_progress`.
