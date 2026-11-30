# ArqUX Workbench — parche V5 sobre C1B

**Estado:** propuesta de implementación reproducible para revisión del Arquitecto. No es una aprobación, ni una intervención en el workspace. 2026-11-28.

## 1. Mandato al agente implementador

Portar la experiencia aprobada `ArqUX_UX_Prototype_v5.html` a C1B sin reemplazar el gobierno, la autoridad semántica ni el mecanismo de publicación. El parche añade una entrada real V5, adaptador de datos y pruebas. La interfaz de referencia conserva el protagonismo de las intenciones humanas: comprender, comparar, investigar, verificar y localizar lo que requiere criterio. Preservar su composición, identidad, jerarquía visual y ergonomía. No reinterpretar como dashboard administrativo. La referencia es vinculante para el trabajo de diseño, no para inventar datos ni para ampliar permisos.

El agente debe registrar el trabajo en el ciclo/blueprint vigente según el protocolo real de su workspace, obtener las aprobaciones que correspondan, revisar el diff, implementar de forma incremental y presentar evidencia a auditoría. No se autoriza por este documento la escritura de datos desde la UI. No marcar como verificados AC que no se hayan ejecutado. No fijar un número de ciclo o BLP para el trabajo del agente: debe resolverlo desde el contexto actual del núcleo.

## 2. Base y alcance exactos

Base: ZIP entregado `arqux-workspace-ui-C1B.zip`, directorio `C1-A-visual-v031/`. El ZIP contiene frontend, `SNAPSHOT/snapshot.json`, `dist/` y reportes, no el código Python del listener. El reporte `REPORTE-C1B.md` describe `/api/snapshot` y el envelope `{tool, ok, data}` con `data.live===true`. El código `src/app.mjs` confirma `GET /api/snapshot` con `X-Arqux-Token` y el bootstrap por query `token`. Se conserva este contrato; no se crean endpoints, servicios, dependencias de runtime ni procesos adicionales. El parche es de frontend; no modifica CORTEX, handlers, lock, dispatcher, permisos ni la CLI Python.

`src/v5/app.mjs` es el port de la V5 entregada: incluye las siete áreas, fuentes y confianza, comparación, detalle de proyecto/ciclo/BLP/tarea, identidades, sesiones, aprendizaje, trazabilidad, incidencias, navegación por pestañas, historial, búsqueda, favoritos, inspector, relaciones y modo concentración. `src/v5/model.mjs` valida el contrato antes de reemplazar la fuente activa. El modelo parte del snapshot generado por el build de C1B; no duplica el JSON del HTML ni fabrica filas. El módulo V5 no invoca `buildData` de V4 porque ese modelo contiene filas ilustrativas y otro esquema de IDs; queda aislado para poder comparar y revertir sin afectar el frontend legado.

## 3. Aplicación del parche

Desde el directorio de código **que contiene `package.json`, `src/`, `styles/` y `SNAPSHOT/`**, no desde la raíz del repositorio si es distinta:

```bash
# guardar estado de trabajo según el protocolo y revisar cambios locales
# ruta absoluta al archivo recibido, sin asumir la ubicación del repo
PATCH=/ruta/al/arqux-c1b-v5.patch
git apply --check "$PATCH"
git apply "$PATCH"
npm run test:v5
npm run build:v5
```

No forzar aplicación si falla `--check`. En caso de divergencia: identificar cambios, trasladar por hunk respetando lo más reciente y volver a probar. No sobrescribir archivos modificados localmente. No aplicar desde una raíz incorrecta. No editar `dist/` manualmente ni el archivo generado `src/snapshot.mjs`. `npm run build` sigue publicando el frontend anterior en `dist/index.html` y copia la vista V5 como `dist/workbench.html` para revisión offline. `npm run build:v5` publica V5 en `dist/index.html` y conserva `dist/legacy.html`. El mecanismo real C1B puede reescribir CSP solo en `/` o `index.html`: usar V5 como index al probar live; no dar por hecho que `/workbench.html` o `/legacy.html` tienen habilitado el transporte. No requiere cambiar el listener para servir otra instancia. Reversión de presentación: `npm run build` y volver a usar el mismo `dist/`. Reversión de código: `git apply -R --check "$PATCH"` y, solo tras validar que no destruirá cambios posteriores, `git apply -R "$PATCH"`; preferir revertir el commit controlado del agente.

## 4. Integración real (gate obligatorio en el entorno local)

1. Ejecutar los tests anteriores y conservar resultados. Lanzar el `arqux serve-ui` existente con su comando aprobado, `--static` apuntando al `dist/` V5, loopback y owner lock. No levantar un servidor paralelo de producción. El comando documentado en `scripts/verify-c1b.mjs` usa el entorno virtual local; adaptar únicamente rutas conforme a la instalación real.
2. Abrir URL de bootstrap local con token válido, sin imprimir ni copiar el token en evidencias. V5 lo conserva en memoria y retira el parámetro de la URL antes de renderizar. No lo persiste en storage, cookies o enlaces. Tras recargar página (F5) se necesita bootstrap nuevamente para lectura viva; sin token se visualiza snapshot claramente rotulado. El control ↻ permite actualizar dentro de la sesión, mediante el mismo GET. No hay polling ni auto-refresco oculto. El modo offline de revisión requiere servir recursos estáticos localmente (módulos ES); el HTML de referencia autónomo es distinto de esta distribución modular.
3. Confirmar CSP efectiva tanto de cabecera HTTP como meta: `script-src 'self'`, sin `unsafe-eval`, sin scripts inline, `connect-src 'self'` en vivo y `none` en offline. La V5 usa estilos inline para dimensiones gráficas como C1B; no relajación de script. Sin CDN, telemetría, destinos remotos o fetch adicionales. Si el servidor no reescribe CSP como declara el reporte, bloquear promoción y corregir el contrato de publicación por la vía gobernada, no desactivar CSP.
4. Verificar envelope real y las colecciones. El adaptador exige timestamp válido, objetos principales, arrays, IDs únicos y ámbito ARQUX para `cycles/blps/tasks/events`, conforme al esquema del snapshot y al detalle ARQUX que describe C1B. Atributos de alcance explícitos distintos se rechazan, no se atribuyen a ARQUX. Si el backend real devuelve variantes (por ejemplo scope multi-proyecto, IDs con otros tipos o arrays omitidos), ajustar con evidencia de payload sanitizado y pruebas, **sin convertir ausencias en ceros ni crear filas**. No rechazar datos válidos por un supuesto del prototipo: formalizar versión/contrato del esquema. Si la colección pasa a multi-proyecto, ampliar IDs compuestos y navegación de cada proyecto antes de aceptarla; no mezclar scopes. No inferir correspondencias por nombre.
5. Probar éxito, 401, 403, caída, refresh válido y desaparición de una entidad. No hay merge con el snapshot: éxito sustituye el modelo completo; error conserva la última fuente válida con advertencia, nunca la anuncia como lectura actual. Los registros ausentes no son inexistencia comprobada. El backend sigue siendo autoridad de acceso, no esta validación superficial. La política de exposición del snapshot estático sanitizado es la misma de C1B; revisar separadamente qué información puede ser servida sin bootstrap en despliegue real.
6. Verificar que V5 representa al menos un ciclo vivo no incluido en el snapshot, que el cambio de cantidad de proyectos/BLPs se refleja en todas las vistas y que no aparece una prioridad horneada. Validar todos los espacios sobre el payload real, no únicamente inicio.
7. Ejecutar `npm run verify:c1b` desde su ubicación real y las pruebas Python originales. La verificación original requiere `arqux`, workspace y servidor real, ausentes del ZIP. Revalidar aislamiento, equivalencia HTTP/stdio, solo lectura, autenticación, allowlist, cierre, lock y singleton según ADR-002. El parche no implementa ni certifica elección de propietario entre MCP. No promover sin esos gates.

## 5. Reglas semánticas y visuales

| Aspecto | Directriz | Verificación |
|---|---|---|
| Fuente | Modo, timestamp, alcance y procedencia visibles; error explícito | Alternar congelado/vivo/error; inspeccionar fuente |
| Prioridad | Bloqueos operativos separados de deriva y salud | No convertir `issue` en decisión HUMAN; mostrar gates reportados |
| Proyectos | Registro, raíces y listados son conjuntos distintos; conservar padre cuando existe | Reconciliar sin escoger total arbitrario; navegar anidados |
| Ciclos | Secuencia ordinal, no cronología temporal inventada | Nuevo ciclo abierto visible; detectar cierre con tareas abiertas/bloqueadas |
| BLP | Estado, contrato y criterios solo donde el registro los sustenta | No asumir `BLP-004` en vivo; detalle por ID y ciclo |
| Tareas | ID compuesto por proyecto/ciclo/tarea | Colisiones de ID local no sobrescriben registros |
| Evidencia | Actor anonymous no atribuido; no inventar hash o fecha | Registro crudo accesible desde inspector/fuente |
| Sesión | Ventana elapsed no equivale a tiempo productivo | `total_seconds=null` no se convierte en 0 |
| Indicadores | Total reportado separado de suma, nulos visibles, barras por magnitud | `222` estados vs `215` total del snapshot (incluye cancelled) sigue discrepante |
| Comparación | Escala propia por métrica; sin ranking de productividad | Cambiar proyectos con métricas parciales |
| Ergonomía | Pestañas e historial por contexto, búsqueda y favoritos, foco y preview | Recorrer búsqueda→tarea→otra pestaña→regreso |
| Seguridad | Solo GET local autenticado; escape de textos, sin mutaciones | Revisar CSP y pruebas XSS de UI con payload sanitizado adverso |

Detalle: el snapshot contiene 24 filas de proyecto, 18 ciclos, 9 filas BLP y 5 tareas. Los agregados pueden ser mayores y no equivalen al contenido individual. La suma BLP incluye cancelled (190+1+3+16+1+11 = 222 frente a 215), a diferencia de la primera descripción sin cancelados. No presentar un porcentaje de avance del proyecto a partir de esos estados. El comparador expresa magnitudes reportadas, no productividad.

## 6. Entregables y pruebas de aceptación de la promoción

- Código fuente modular, build reproducible y rollback; no desplegar automáticamente. Preservar v5 de referencia como artefacto de diseño, no como fuente runtime.
- Tests del adaptador: datos faltantes, colisiones, alcance, envelope, autenticación, sustitución total y CSP. `npm run test:v5`.
- Prueba de navegador reproducible `python tests/browser-v5.py` (Playwright/Chromium opcionales para desarrollo; no son dependencia runtime). Embebe los recursos únicamente para pruebas y simula el GET; no acredita CSP/HTTP real. `CHROMIUM_PATH` puede señalar el binario disponible.
- Suite heredada: en el ZIP original `npm test` falla en `tests/v4.test.mjs` por importación inexistente de `blockedBP`/`focusBP`. La ejecución de base arrojó 17 pass, 1 fail; con el parche 24 pass, 1 fail. El fallo se reproduce sin el parche y no se ocultó. Corregir la desalineación test/modelo de V4 en un cambio separado con evidencia; no eliminar el test ni convertirlo en un resultado exitoso artificialmente. `npm run check:offline` heredado también debe revisarse porque su patrón considera cualquier `fetch` (incluso el GET local ya presente en C1B) un fallo: separar auditoría de ausencia de tráfico externo y transporte same-origin autorizado, sin debilitar el control.
- Capturas 1440×900, 1280×800, 390×844 y claro/oscuro del build real; contrastar con referencia visual V5. Probar navegación solo teclado, foco, lectura asistida, zoom del navegador 200%, tablas sin overflow de página y contraste. Verificar las interacciones reales con usuario; no declarar conformidad WCAG por estos tests.
- Migración de rutas: V5 usa sus propios fragmentos `#p:ARQUX`, `#cycle:ARQUX/...`, etc. No se ha implementado compatibilidad integral con bookmarks de V4 `#/e/...`. Antes de la promoción, definir traducción canónica y probar enlaces previos o comunicar explícitamente cambio. Los datos de navegación/favoritos son volátiles; no se introduce almacenamiento persistente sin autorización.
- Concurrencia y tamaño: medir render/carga/refresh del payload vivo y casos extremos; V5 renderiza las filas disponibles, sin paginación/virtualización de todas las vistas. Implementar según medición, mantener integridad y no truncar silenciosamente. Validar modelo de detalle de otros proyectos según endpoints disponibles; V5 presenta métricas de todos los proyectos pero inventarios individuales ARQUX según esquema actual.
- Auditoría Heimdall: seguridad, semántica y evidencia. Revisión final del Arquitecto con demo funcional. Sin aprobación no retirar legacy ni declarar C1B/V5 completados.

## 7. Resultado de la ejecución de este parche

Realizado sobre copia exacta del ZIP: build V5 correcto; 7/7 tests nuevos; 15 rutas offline y 13 rutas sobre respuesta viva simulada; filtro, búsqueda, pestañas, favoritos y comparador probados en Chromium; 401 con advertencia explícita; sin errores JavaScript en esos recorridos. El entorno de prueba bloquea navegación HTTP loopback del navegador, de modo que se utilizó el harness con recursos embebidos y respuesta simulada. No se ejecutó el listener Python ni se verificó el contrato real HTTP/CSP, la equivalencia stdio, singleton, rendimiento o accesibilidad completa. Todas son condiciones de promoción, no certificaciones de este parche.

## 8. ChartAdapter v2 — adapter end-to-end e interacciones accesibles (CYCLE-19 / BLP-003)

BLP-002 dejó el motor D3 modular y el contrato `ChartAdapter`, pero las vistas seguían llamando a `donutGeometry`, `stackedWidths` y `barWidths`. BLP-003 cierra esa brecha: el adapter es dueño del render y de la interacción; las vistas solo entregan un `ChartSpec`.

**Contrato (`src/v5/charts.mjs`)**

| Miembro | Responsabilidad |
|---|---|
| `ChartSpec` | `kind` (donut/stacked/bars), `segments[{label,value,color,go}]`, `total/reportedTotal`, `state`, `notes`, `rest`, `size`, `center`, `max` |
| `chartHtml(spec)` | Único renderizador: dona (anillo D3 + leyenda + centro), distribución con leyenda o barras comparativas; sin callouts artesanales |
| `mount/update/destroy` | Monta, actualiza y limpia el target; mismo contrato para los tres tipos |
| `renderForZoom(target, spec)` | Re-render con el mismo spec; el zoom ya no clona el DOM para gráficos del adapter |
| `accessibleTable(spec)` | Tabla alternativa con una fila por segmento |
| `attachTooltip(root)` | TooltipController único por página (`role=tooltip`, `aria-describedby`, foco y Escape) |

**Estados.** `state` es explícito: `ready | empty | partial | error`. Un error no se convierte en cero: `error` y `empty` se representan con `chartstate` y `data-chart-state`, y la dona vacía conserva su anillo con `aria-label="sin datos"`. `partial` marca desgloses incompletos sin inventar valores.

**Vistas.** `donut()`, `dist()` y `hbars()` en `src/v5/app.mjs` construyen el spec y llaman a `d3Adapter.html(...)`; no importan geometría. `decorateCharts()` propaga el spec al contenedor y conecta el tooltip; el zoom usa `d3Adapter.renderForZoom` cuando existe `data-chart-spec` y clona solo los gráficos ajenos al adapter.

**Render del motor y rollback (directiva del Arquitecto, 2026-11-30).** El objetivo no era conservar el gráfico artesanal sino reemplazarlo por la versión profesional del motor: la dona se renderiza como anillo D3 con centro y leyenda y se retira el layout artesanal de callouts y líneas guía calculadas a mano. Se conservan cifras, tokens, colores y semántica de estados de BLP-002; cambia la composición de la dona, que pasa a ser la del bake-off D3. `?engine=custom#home` sigue produciendo geometría custom (captura distinta verificada) y `tests/charts.test.mjs` mantiene la cobertura del rollback. Los estados y el tooltip añaden `data-tip`, `tabindex` y `aria-describedby` sin depender solo del color.

**Tipografía de gráficos (directiva del Arquitecto, 2026-11-30).** Se aumentó tamaño y contraste para lectura ordinaria: centro de dona 26px (760), total 13px a tinta plena (antes 9.5px al 62%), leyenda de dona 14px con valores en negrita, subtítulo y leyenda de distribución 14px a `--ink`, barras comparativas 14px a `--ink`, títulos de tarjeta 14px a `--ink` con padding para no chocar con el botón de ampliar. En zoom: subtítulo 17px, leyendas 17–18px, barras 17px, y anillo limitado a 520px para que la leyenda grande quede visible junto al gráfico. `npm run a11y:contrast` → PASS 33 pares, 0 fallos; 390px sin desbordamiento.

**Evidencia.** `node --test tests/*.test.mjs` → 71/71 (8 nuevos en `tests/charts-v2.test.mjs`); E2E `browser-v6-audit.py` → mobile/zoom/keyboard y tipos de zoom PASS, 0 errores JS; verificación sobre el portal vivo (Playwright): 28 `data-tip`/`aria-describedby`, 13 entradas de leyenda, 0 callouts, tooltip visible por foco y puntero, Escape lo cierra, zoom re-renderiza anillo+leyenda; capturas `CAPTURES/v3-home-1440.png`, `v3-home-390.png` y `v4-home-1440.png` (tipografía aumentada). Queda pendiente la validación humana de accesibilidad (lector de pantalla/participantes), declarada no certificada en AC-12.

## 9. Iteración UX 1 — legibilidad, jerarquía y fichas (CYCLE-19 / BLP-004)

Primera iteración del ciclo `ux_field_probe` a partir de observaciones del Arquitecto (T-003). No cambia datos, motores ni superficie de servidor.

**WP-A Legibilidad.** Tokens tipográficos globales para UI no gráfica: `--fs-body:18px`, `--fs-sm:16px`, `--fs-xs:14.5px` (body 14→18, small/facts 12→16, tiny/pills 11→14.5, tablas/botones 12→16). Los gráficos conservan BLP-003. Hover de fila universal con `:hover` y `:focus-within` en tablas, facts, timeline, señales, lecciones, sesiones, comparativas y resultados, con fondo sutil y sin `cursor:pointer` en lo no clickeable.

**WP-B Jerarquía.** `src/v5/hierarchy.mjs` es la única fuente del orden: niveles `project → cycle → blueprint → task → evidence`; KPIs de Inicio `Proyectos → Ciclos → Blueprints → Tareas → Salud`, de Proyecto `Conocimiento → Ciclos → Blueprints → Tareas` (Conocimiento es el indicador de mayor jerarquía), de Ciclo `Blueprints → Tareas → Compuertas`. `src/v5/relations-tree.mjs` reemplaza las columnas decorativas por un árbol de contención navegable (`role=tree`, `aria-expanded`, expandir/colapsar, clic para navegar, `Cargar` para ámbitos no leídos, sin relaciones inferidas).

**WP-C Fichas.** Matriz por tipo: proyecto/ciclo/BLP/tarea e identidad/skill usan Resumen · Contenido · Relaciones; evento Resumen · Relaciones; archivo de corpus solo Contenido. `Contenido` de proyecto abre por defecto la **Brain View curada** (ver abajo) y ofrece **HCORTEX** (`cortex_render`) y **CORTEX crudo** (`cortex_read mode=cortex`, campo `raw`) como modos opcionales. `Contenido` de ciclo muestra el manifiesto resumido desde `indicators.cycle` y declara que el cuerpo `MANIFEST.md` no está servido. `Fuente` deja de ser pestaña y pasa a acción de cabecera "Ver registro original" (panel de solo lectura). Estados `loading/empty/error` explicativos y con reintento.

**Brain View curada (iteración 3).** `src/v5/brain-view.mjs` renderiza el brain desde datos estructurados de `cortex.read` (`sections/entries`), no desde texto:
- Secciones con conteo, índice navegable (TOC) y resumen por capa cognitiva (Prefrontal/Working/Semantic/Episodic).
- Tarjetas semánticas por sigilo: AXM/LIM (contrato y severidad), FCS/OBJ (foco/objetivo), WRK (estado), KNW (topic/contenido), LNG (type/causa/prevención), RSK (riesgo/impacto/mitigación), SES/AUD (timeline), LOOP, IDN/ARQX.
- Filtros por sigilo con `aria-pressed`, búsqueda por contenido (`#brainQ`), "Limpiar filtros", textos largos con "Ver texto completo" y secciones con límite + "Ver N más".
- Todo escapado; sin inventar entradas. Rendimiento medido: **449 entradas → 145 visibles (límite) en ~0.23 s**; EXPERTA 449 entradas, 13 sigilos, 10 secciones.

**Indicador de Conocimiento (iteración 2).** Cuantifica el brain del proyecto por sigilo (`AXM`, `KNW`, `LNG`, `LIM` vía `cortex_entry_list`, 4 lecturas cacheadas por ámbito) y muestra dona con segmentos, total y una nota heurística configurable: si `LNG > max(2·KNW, 10)` sugiere elevar lecciones a conocimiento; si el total supera 600 entradas sugiere evaluar la compresión del brain. La sugerencia no muta gobernanza. Es el primer KPI del proyecto.

**Invalidación de caché del indicador (fix 2026-11-30).** El desfase reportado (EXPERTA con 82 lecciones y el indicador mostrando 81) no era del handler: `cortex_entry_list` devuelve 82 LNG y 82 KNW. El botón "Actualizar detalle" (drill) reutilizaba `KB`, `PI`, `CI`, `BI` y `TI` sin invalidarlos; solo el refresco global los limpiaba. `invalidateProjectCaches(name)` los borra en cada drill; verificado en vivo: tras refrescar, el indicador muestra los conteos vigentes (AXM 1 · KNW 84 · LNG 82 · LIM 0 al momento de la prueba) y se emiten 4 lecturas nuevas por refresco.

**Evolución por ciclo y subproyectos (2026-11-30).** El mapa "Evolución por ciclo" funciona como **selector**: el ciclo elegido se marca con `aria-pressed` sin navegar y debajo se listan los **BLPs de ese ciclo** (título, estado, enlace a cada BLP), con un enlace "Abrir ciclo" para el detalle. El estado se muestra como **icono compacto con tooltip** (`role=img`, `aria-label`, `data-tip` y `title`; glifos ✓/◐/●/✕/○/⊘), evitando el overflow del pill de texto. Si el proyecto tiene subproyectos, "Cobertura y gobierno" incorpora un **selector de subproyecto** que navega a su detalle; no se inventa una cobertura combinada.

**Refresco unificado y ubicación (2026-11-30).** El control "Actualizar detalle" deja de ser un bloque grande: pasa a una línea de estado compacta bajo el encabezado (`Leído <instante>` + ↻ discreto). Ese ↻ y el "Actualizar datos" de la barra superior ejecutan **el mismo** `refreshAll()`: refresca el workspace y vuelve a leer el proyecto actual (snapshot de scope + indicadores + conteos del brain). Para un proyecto no cargado se conserva el CTA "Cargar / reintentar detalle". Verificado: un clic emite 4 lecturas de sigilos + 1 relectura del scope, actualiza el instante y el indicador.

**Ficha de BLP rediseñada (2026-11-30).** Se conserva una sola **ficha de contrato** con toda la información: estado, chips (completitud, tareas §14, criterios §12, evidencia, ciclo) y bloque de identidad (gobernador, ejecutor, prioridad, complejidad, fechas, bucle). La tipografía de la ficha y de las listas §12/§14 se aumentó **+30%** (título 26 px, descripción 23, chips 18/14.5, identidad 18/14.5, filas 18/17, títulos de lista 25) con rejilla de identidad ampliada para que las fechas no se partan. Se retiran las donas separadas y el panel de identidad. Las **compuertas** pasan al lateral derecho junto a evidencia/procedencia. Las **tareas §14** y los **criterios de aceptación §12** se listan, cuentan (hechas/total) y son clicables: abren un zoom con el texto y la **resolución** registrada (notas del contrato). El cuadro **“Evidencia de cierre del contrato”** muestra el texto del frontmatter en viñetas, la cobertura de resoluciones (tareas/ACs con nota y faltantes) y los **eventos PULSE que mencionan el BLP** (id, tipo, actor, extracto; clic abre el evento completo). Se etiqueta como menciones, no como prueba por ítem. Para ello `blueprint.read` expone el cuerpo del BLP al portal como `content` (solo lectura, mismo handler allowlisted) y `blueprint-detail.mjs` parsea ambos checklists.

**Ciclo homologado con la ficha de BLP (2026-11-30).** El detalle de ciclo usa el mismo patrón: una **ficha de ciclo** (`gcard`) con estado, chips (tareas abiertas/bloqueadas, contratos bloqueados, compuertas, sello), veredicto de cierre y bloque de identidad (proyecto, ámbito, manifiesto, cierre, sello, pendientes, inconsistencia); se retiran las donas. Debajo, en dos columnas: **listas clicables de BLPs y Tareas** del ciclo (filas `bp-item` con estado por icono y conteo) y, al lateral, **compuertas del manifiesto**, bloqueos y procedencia. Tipografía homologada con BLP (título 26, descripción 23, chips 18/14.5, identidad 18/14.5, filas 18/17, títulos de lista 25).

**Indicador de sesiones (2026-11-30).** En Inicio y en Proyecto se agrega **Actividad de sesiones**, sin dona y sin muro de barras. Referencia cuantitativa en cuatro bloques: sesiones (con cerradas/abiertas), **tiempo cerrado** (unión de intervalos, no suma de ventanas), **mediana por sesión** (solo sesiones con tiempo cerrado) y **última sesión**. Debajo, **una sola barra apilada** por bucket de duración (`<15 min`, `15 min–1 h`, `1–4 h`, `≥4 h`) y el **detalle plegado** en `<details>` con tabla por sesión (proyecto, sesión, estado, bloques, cerrado, ventana). Fuente: `timelog.summary` por proyecto; el workspace descubre las raíces con `cortex.corpus.query` y agrega los resúmenes. La consulta de raíces se lanza en paralelo con el snapshot y se cachea por sesión; sin endpoints nuevos. Las ventanas abiertas se muestran aparte y **no** se cuentan como tiempo productivo; “sesiones sin timelog” se declara no suministrado porque el handler solo enumera sesiones con archivo. Verificado en vivo: workspace **104 sesiones / 12 proyectos / 81 cerradas / 23 abiertas / 1043 h 18 m**; ARQUX **26 / 24 cerradas / 2 abiertas / 723 h 21 m**; una barra y 104/26 filas en detalle; 390/1440 sin overflow.

**Iteración UX 2 — sesión, evento y conocimiento (BLP-005).** Se completa la gramática en los tres layouts restantes. **Agentes/Sesión:** la página usa el indicador de sesiones y una lista de 104 sesiones; cada fila abre una ficha en zoom con agente, proyecto/ámbito, apertura/cierre, bloques, tiempo cerrado, ventana y raw plegado; se retiraron `sessionsPanel()`, `selSession` y `data-ses`. **Trazabilidad/Evento:** ficha con id, tipo, actor, referencia (`task`), ciclo, instante (`ts`) y sesión (`ses_ref`); payload legible, contexto solo desde campos declarados (un `task` que es slug de issue se muestra como referencia, no como tarea), evidencia verificable y raw plegado. **Conocimiento:** ficha de conteos, listas por sigilo, lecciones/KNW con campos semánticos (`type/lesson/cause/prevention`, `topic/content/status`), skills y loops con ficha propia; JSON crudo solo bajo “Ver registro original”. El raw se redacta por clave y por contenido (Bearer, `sk-`, `ghp_`, AKIA, JWT y `token=...`) y no aparece visible por defecto. Conocimiento carga las 238 entradas con `limit=500`, filtra sobre todas y muestra 60 con “Ver más” progresivo. Verificado en vivo: 104 filas de sesión, 200 eventos, 238 entradas cargadas/60 visibles iniciales, filtro alcanza entradas fuera del primer lote, 7 skills, 3 loops; 0 raw visible por defecto; 390/1440 sin overflow; 0 errores JS.

**Reservas de Heimdall atendidas (T-016).** (1) Completitud: `cortex.entry.list` con `limit=500`, 238 entradas cargadas, filtro sobre el total y “Ver más” de 60 en 60 hasta agotar. (2) Redacción por contenido: `redactText` cubre Bearer, claves `sk-`/`ghp_`/`AKIA`/`xox`, JWT, `token|key|secret|password=` en URL y `token: valor` en texto; se aplica a payload de evento y campos semánticos, además del raw. (3) La validación humana de accesibilidad sigue **PENDIENTE y no certificada**; no se sustituye por automatización.

**Límites declarados.** Sin endpoints/handlers nuevos (se usan `cortex_render`, `cortex_read`, `cortex_entry_list` ya allowlisted); sin `localStorage` ni `eval`; la vista curada es la predeterminada; HCORTEX y CORTEX crudo (~295 KB en EXPERTA) quedan como modos opcionales; validación humana de accesibilidad pendiente y no certificada.

**Evidencia.** Tests JS **111/111** (nuevos `hierarchy.test.mjs`, `relations-tree.test.mjs`, `ux-iteration.test.mjs`, `brain-view.test.mjs`, `blueprint-detail.test.mjs`, `sessions.test.mjs`, `ux2.test.mjs`); pytest **3417 passed** (+2 skip); E2E sin errores JS (4 legacy declarados); verificación en portal vivo: EXPERTA → Contenido **Brain View curada** (10 secciones, 13 sigilos, 449 entradas, filtro 145→34, expandir 145→185, búsqueda, 0.23 s), **HCORTEX** y **CORTEX** opcionales, registro original; EXPERTA/CYCLE-01 → manifiesto resumido; **Conocimiento primero** con conteos reales (AXM 1, KNW 81, LNG 80, LIM 0) y recomendación heurística; 18/16/14.5 px en UI y gráficos intactos; 390/1440 sin overflow. Capturas `CAPTURES/blp004-iter2-*.png` y `blp004-iter3-*.png`.

## 10. Remediación de la auditoría independiente (CYCLE-19 / BLP-006)

Ejecución autónoma autorizada por el Arquitecto (2026-11-30) sobre el backlog de `docs/internal/arqux-workspace-ui/AUDITORIA-INDEPENDIENTE-2026-11-30/`. El detalle por hallazgo vive en `06-ESTADO-REMEDIACION.md`; aquí queda el resumen de implementación.

**H-001 — Navegación y estado activo.** El sidebar marca activo solo el destino exacto (`cur().id===id`), no todos sus ancestros; el toggle "Proyectos" de Inicio declara `aria-pressed` y un `title` que lo identifica como vista, no como destino del menú. La restauración de la última sesión ya no pisa una navegación hecha durante la carga: `_restoreState` captura `navigationRevision` y descarta el estado si cambió. Un deep-link explícito gana sobre el estado restaurado.

**H-003 — Frescura unificada.** `freshness()` produce un único estado: `Vivo · hace N min`, `Conectando…`, `Lectura no disponible` o `Sin token · lectura congelada`, con detalle y timestamp. El badge superior es `role="status" aria-live="polite"`; el pie muestra fuente, generado y última lectura. Verificado: sin token, conectando y error (a los 15 s). "Vivo" no se alcanza en este workspace por la latencia de `/api/snapshot` (H-011).

**H-007 — CSP.** Se retiró `frame-ancestors` del `<meta>` de `workbench.html`; el header HTTP de `serve_ui.py` lo conserva. El HTML servido ya no lo incluye en meta y la consola queda limpia.

**H-002/H-005 — Primer ingreso.** Inicio abre con "Estado ahora" (salud, BLPs bloqueados/HUMAN/deriva, ciclos abiertos, eventos incluidos y frescura) antes de los indicadores. La distribución agregada por estado pasa a `<details>` para no competir con la atención.

**H-004 — Glosario.** `<details class="glossary">` con BLP, AC, HUMAN, PULSE, meta-brain, LNG y KNW, alcanzable por teclado y visible también en la vista Proyectos.

**H-008/H-009 — Interpretación y acción.** Comparar proyectos muestra un aviso de no normalización/cobertura; cada bloqueo expandido declara "Siguiente acción … o no determinada", sin inventar acciones.

**H-010 — E2E de navegación.** `tests/browser-nav.py` recorre 7 destinos del sidebar, 9 deep-links, el toggle Proyectos y la consola. 5/5 corridas verdes; falla si un destino no coincide o si aparece el warning CSP.

**H-011 (derivado) — Latencia del snapshot: resuelto.** La causa era el recálculo completo de `collect_workspace` en cada request bajo varias pestañas/refrescos concurrentes: el listener se saturaba y cada respuesta tardaba 42–50 s, por encima del aborto de 15 s del cliente. Se añadió en `serve_ui.py` una caché de snapshot con TTL 10 s, *single-flight* y *stale-while-revalidate*: la primera lectura computa una sola vez; las siguientes se sirven de memoria al instante, y al vencer el TTL se devuelve el snapshot previo mientras un hilo de fondo lo refresca. Medido tras reiniciar: **0.973 s en frío, 0.004 s en caché y 0.005 s con TTL vencido**, badge **"Vivo · ahora"**, consola limpia. El TTL deja hasta 10 s de antigüedad, declarada por `generated_at`. Incidencia `2026-11-30-api-snapshot-tarda-43-50-s-y-el-cliente-aborta-a` marcada como corregida.

**H-012 (derivado) — Latencia del corpus: resuelto.** El panel "Actividad de sesiones" abortaba con "signal timed out" porque `cortex.corpus.query` usaba `rglob("*.cortex")` sobre todo el workspace, incluidos `node_modules`, `.git` y `.venv`: 173.9 s para devolver 104 rutas de `timelog/SES`. Se reemplazó por un `os.walk` que poda directorios de dependencias/build/VCS. Medido: **0.363 s** y las mismas 104 coincidencias; el panel muestra 104 sesiones (82 cerradas, 22 abiertas) sin error.

**Verificación.** JS 111/111; contraste 33/33; 390/1440 sin overflow; `browser-nav.py` 3/3 con lectura viva (Vivo), sin token y error; `/api/snapshot` 0.973 s en frío, 0.004 s en caché y 0.005 s con TTL vencido; `cortex_corpus_query` 0.363 s (antes 173.9 s); pytest de servidor/corpus 34/34; meta CSP sin `frame-ancestors`; consola sin warnings. La validación humana de accesibilidad sigue pendiente y no certificada.
