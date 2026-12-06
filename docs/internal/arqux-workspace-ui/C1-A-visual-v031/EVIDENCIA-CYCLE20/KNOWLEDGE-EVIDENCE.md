# Conocimiento — circuito de aprendizaje gobernado (BLP-004)

> Lectura viva del portal real, 2026-12-04. Solo lectura; ninguna elevación se aplica.

> **Actualización 2026-12-06 (refinamiento).** Las cifras de abajo son la foto del cierre de BLP-004. Lectura viva al 2026-12-06: **260 LNG** (el total subió de 259 a 260 al cerrar SES030), **261 contextuales**, KNW 10, skills 8, loops 3, scan de `cortex.learn` **309**. La diferencia contextuales-vs-LNG sigue en 1. Ver la sección final para el defecto corregido fuera del BLP.

## Baseline y reconciliación

- **259 entradas LNG** (`cortex.entry.list`).
- **10 KNW** (`cortex.entry.list`).
- **260 lecciones contextuales** (`project.lessons`).
- **8 skills** (`skill.list`) y **3 loops** (`loop.list`).
- Diferencia declarada: **1** (260 contextuales vs 259 LNG); no se suman.
- Se eliminó el defecto “0 contenidos individuales incluidos”: ahora el panorama usa los totales reales.

## Circuito

Etapas visibles: **Captura → Lecciones LNG → Consolidación KNW → Capacidades → Aplicación declarada**.

- Captura: `cortex.learn` escaneó **307 entradas** y devolvió **1 candidato** (`target=LNG`, `suggested_action=record_lesson`, score 162, 34 fuentes, P0).
- Candidato **read-only**: no hay botón de aplicar ni llamada a `cortex.learn.elevate`.
- Aplicación declarada: entradas con `evidence_ref`/`source_lesson`; 0 en la lectura actual. No se infiere uso.
- La UI declara que las etapas no son un embudo 1:1.

## Explorador

- Lecciones: **60 de 259** visibles; “Ver más” sube a **120**.
- Detalle seleccionado con fuente `brain.cortex §8`, sigilo, tipo, estado, referencias declaradas y raw.
- Filtros: tipo (`behavioral` → 8), estado y texto.
- KNW: **10** entradas; al cambiar de pestaña se resetean filtros incompatibles.
- Sin duplicado de nombre en el detalle (`hideHeader`).

## Capacidades

- **8 skills** y **3 loops** listados desde handlers.
- Skill abre ficha vía `skill.get`; loop abre `renderLoopFicha`.
- Estados honestos si una ficha no está incluida.

## Verificación

- `npm test`: **142/142**.
- `pytest tests/test_c1b_serve_ui.py`: **39 passed**.
- `a11y`: PASS; `a11y:contrast`: **33/33**.
- Navegador 1440/390 sin errores de consola.
- `cortex_learn` HTTP: 200, total 307, 1 candidato.

## Capturas

- `KNOWLEDGE-BASELINE-1440.png`
- `KNOWLEDGE-CIRCUITO-1440.png`
- `KNOWLEDGE-LECCIONES-1440.png`
- `KNOWLEDGE-CAPACIDADES-1440.png`
- `KNOWLEDGE-390.png`

Validación humana: pendiente.

## Corrección post-BLP: bootstrap sin token

- Síntoma reportado: sin `?token=`, Conocimiento mostraba “…” y Capacidades vacía; la ficha no abría.
- Causa: el primer render ocurre antes de `/api/session`; `knowLoad` cacheaba `{state:'auth'}` y no reintentaba al autenticarse.
- Fix: `auth` no se cachea; candidatos y capacidades declaran el estado auth; al bootear el token se cargan las fuentes.
- Verificación sin token: circuito con 259/260, 10 KNW, 8 skills, 3 loops; skill ficha abre; 0 errores.
- Regresión: `npm test` **143/143**.

## T-010 — Maestro-detalle legible

- El maestro muestra un **título humano** derivado de la lección/tema; el slug canónico queda como metadato y en `title`.
- La entrada seleccionada usa `aria-current="true"`, borde izquierdo y pill **Seleccionada**.
- El detalle usa encabezado “Lección/Conocimiento seleccionado”, nombre canónico, pills y **bloques full-width** (`k-detail-block`), sin `gmeta` apretada.
- Títulos del maestro con hasta dos líneas; detalle con ancho de lectura máximo.
- Capacidades también marca selección con `aria-current` y pill.
- Verificación: 144 tests UI, a11y PASS, contraste 33/33, navegador 1440/390 sin errores; token-less OK.

## T-011 — Lector Markdown en detalle y modos de Capacidades

- El detalle de Lecciones/KNW usa `mdReaderSection`: barra sticky con Índice, zoom, Actualizar y lector.
- Actualizar en Conocimiento limpia `KNOW` y recarga las fuentes.
- Capacidades ofrece **Curado | HCORTEX | CORTEX** para skills:
  - Curado: metadatos IDN, ruta, tamaño, propósito, disparador, importada/adaptaciones y secciones reales (`##`).
  - HCORTEX: contenido legible con lector Markdown.
  - CORTEX: fuente original `skill.md`, declarando que no es un contrato CORTEX canónico.
- Loops conservan su ficha; no se inventan modos inexistentes.
- Verificación: 145 tests UI, a11y PASS, contraste 33/33, navegador sin errores.

## T-012 — HCORTEX sin título $0

- El contenido de skill empieza con `$0` y comentarios `# ...` del glosario; al pasarlo a Markdown, esos comentarios se renderizaban como títulos.
- Fix: `skillReadable` recorta la cabecera hasta el primer `IDN:` o `## ` real antes de renderizar HCORTEX.
- CORTEX sigue mostrando la fuente original completa.
- Verificación: headings de HCORTEX son secciones reales; sin `$0` ni “GLOSSARY”; 145 tests UI.

## T-013 — Scroll independiente del detalle

- El maestro-detalle tiene altura de trabajo `min(72vh, 760px)`; cada columna scrollea por separado.
- El encabezado del maestro queda sticky; el detalle tiene su propio scroll y `overscroll-behavior: contain`.
- Verificación: scroll del detalle sin mover `#content` (0→0) ni el maestro (y 455→455); responsive vuelve a flujo normal.
- Aplica a Lecciones/KNW y Capacidades.

## T-014 — Skill `cortex` normalizada

- Causa raíz: `cortex.skill.md` no declaraba `$0:format`, usaba sigilos sin declarar, tenía secciones `$4.1` y usaba `STP` (estado vivo) dentro de una skill Nivel 1.
- Normalización vía `skill.edit`: `$0:format`, declaraciones `cuerpo` para IDN/AXM/SKL/OUT/FMT/HDL, entradas de una línea convertidas a bloque, secciones renumeradas y `STP` → `SKL` (procedimiento de skill).
- `cortex.verify`: **valid=true**, 11 secciones, 42 entradas; quedan 3 avisos I002 por valores de ejemplo.
- `cortex.read --mode cortex` y `--mode hcortex` funcionan; HCORTEX oficial muestra secciones y omisiones, sin `$0` como título.
- La UI usa `cortex.read mode=hcortex` en el modo HCORTEX; `CORTEX` conserva la fuente original.
- Verificación: 145 tests UI, navegador sin errores; captura `KNOWLEDGE-CORTEX-HCORTEX-1440.png`.

## Refinamiento 2026-12-06 — defecto fuera del BLP y limpieza

Tarea de sostenimiento en CYCLE-20. BLP-004 no se reabre: su alcance está cumplido y esta pasada corrige deuda que quedó fuera de sus criterios.

**D-1 (defecto vivo): Lecciones reportadas como `0 / 261` en Fuentes.**

- Síntoma reproducido en el portal real: `Fuentes y confianza → Cobertura individual → Lecciones = 0 / 261`, con barra de progreso vacía.
- Causa: la cobertura hacía `Array.isArray(S.knowledge.lessons) ? S.knowledge.lessons.length : 0`. El snapshot entrega `knowledge.lessons` como **número** (261), no como array, así que caía siempre en el `0`. Es el mismo «0 contenidos» que BLP-004 corrigió en el circuito, sobreviviendo en otro layout.
- Decisión: no existe cobertura individual de lecciones — el snapshot solo publica el conteo. Se declara `261 reportadas · sin detalle individual`, sin barra, en lugar de inventar un denominador o un cero.
- Verificación: sonda Playwright sobre el portal vivo; `Blueprints 232/232`, `Tareas 135/135`, `Eventos 200/1.521` se conservan; `Lecciones` ya no muestra cero.
- Test de regresión: `tests/knowledge.test.mjs` → `sources coverage never reports lessons as zero/unknown detail`.

**D-2 (limpieza): código muerto en el layout.**

- Eliminadas `knowledgeEntityList()` y `knowledgeEntriesPanel()`: ninguna las referenciaba fuera de su propia definición (verificado en `src/`, `dist/` y `scripts/`).
- Eliminado el handler huérfano `data-knowledge-more`: el botón real del explorador es `data-knowmore`. El resto de handlers (`knowtab`, `knowsel`, `knowmore`, `knowcap`, `knowcapmode`) quedan intactos.
- `tests/ux-iteration.test.mjs` verificaba el string del handler muerto: ahora exige `data-knowmore`, prohíbe `data-knowledge-more` y prohíbe reintroducir `knowledgeEntriesPanel`.
- Solo se retiró la rama muerta de `d.knowledgeMore`; las ramas `d.sesref`, `d.drill`, `d.issuego`, `d.preview` y `d.view` se restauraron y se comprobaron en el diff.

**D-3 (evidencia): cifras refrescadas.** Las cifras del cierre (259 LNG / 307 scan) quedaron desfasadas por el propio crecimiento del brain. Se declaran aquí las vivas al 2026-12-06 para que la evidencia no mienta por envejecimiento.

**Verificación del refinamiento**

| Comprobación | Resultado |
|---|---|
| `npm test` | **146/146** |
| `a11y:contrast` | **PASS** 33/33 |
| `tests/browser-nav.py` | 7 destinos + 9 deep-links, 0 fallos, consola limpia |
| Sonda del Circuito | 5 etapas, reconciliación 261/260, 1 candidato, consola limpia |
| Sonda de Fuentes | `Lecciones 261 reportadas · sin detalle individual` |
| Alcance | Sin handlers nuevos, sin endpoints, sin mutaciones de conocimiento |

**Riesgo residual declarado:** la validación humana de Conocimiento sigue **pendiente de persona** (`HUMAN-VALIDATION-KNOWLEDGE.md`). Nada de este refinamiento la sustituye.

## T-018 — Detalles ad-hoc aprobados por el Arquitecto (2026-12-06)

Ejecución autónoma aprobada sobre T-018, tras dictado y revisión conjunta de tres detalles.

### D-01 — Retirado el modo «Curado» de Capacidades

- Antes: el detalle de una skill ofrecía `Curado | HCORTEX | CORTEX` y abría en Curado.
- Ahora: ofrece **`HCORTEX | CORTEX`** y abre en HCORTEX (lectura real). Motivo del Arquitecto: el bloque curado «no aporta valor en este punto».
- `cur().knowledgeCapMode` normaliza a `hcortex` salvo que sea explícitamente `cortex`, de modo que un estado persistido `curado` en `portal-state` ya no puede dejar la vista en un modo inexistente.
- Eliminadas `skillCurated()` y `skillIdentity()` (esta solo la usaba la primera). `skillReadable()` se conserva: sigue sirviendo el respaldo de HCORTEX.

### D-02 — El selector vive en la barra de herramientas del contenido

- `mdReaderSection(title, subtitle, body, tools='')` acepta un slot de herramientas **opcional**; el resto de usos (BLP, ciclo, entrada de conocimiento) queda igual.
- El selector `HCORTEX | CORTEX` se inyecta en esa barra y **desaparece el viewbar externo** `aria-label="Modo de capacidad"`.
- Identidad **no se modifica**: conserva su selector `Curado | HCORTEX | CORTEX` en su propia vista de contrato.

**Corrección del Arquitecto (2026-12-06) — la dualidad es una herramienta, no fichas.** El primer intento pintó el selector con estilo `viewbar` (fichas de sub-navegación) y, en la vista CORTEX, se conservaba la barra pero se perdía el lector: se cambiaba de vista a costa de la barra, y las herramientas no eran las mismas en ambas visualizaciones. Corregido:

- El selector es un `<div class="seg">` dentro de `.row.md-tools`: se lee como **un control más** de la barra, no como una ficha de navegación.
- **Las dos vistas se renderizan con `mdReaderSection`**, así que la barra completa —`Índice · ↻ Actualizar · Zoom A−/A/A+`— está presente en HCORTEX y en CORTEX.
- `Índice` se conserva siempre, deshabilitado con `aria-disabled` cuando la vista no tiene secciones (la fuente CORTEX), para que el juego de herramientas sea idéntico y no cambie de composición al alternar.
- `applyMdZoom()` actúa sobre `pre.md-source` en la vista CORTEX, de modo que el zoom también responde ahí.

### D-03 — HCORTEX proyecta el contenido completo (raíz en el core)

- Causa raíz: `cortex_render()` y `cortex.read --mode hcortex` invocaban el renderer **sin perfil**, así que aplicaba siempre `WORK` (P0–P2) y las entradas P3–P5 caían en la tabla «Omissions by profile».
- Cambio de contrato: `cortex_render(path, profile=None)` y `read_handler(..., profile=None)` / `render_handler(..., profile=None)` aceptan el perfil (`MIN|RECOVERY|WORK|FULL`), declarado en ambos `input_schema`. **El default no cambia** — `None` sigue siendo `WORK`, para no encarecer a los consumidores agentes.
- El workbench pide `profile:'FULL'` únicamente en el modo HCORTEX de Capacidades.
- Medición del core tras el cambio (`arqux-issues`): `read WORK 1.307` → `FULL 5.289`; `render WORK 1.307` → `FULL 5.289`; sin tabla de omisiones y con `$2…$6`, DESC y ADA incluidos.

**Verificación T-018**

| Comprobación | Resultado |
|---|---|
| `npm test` (UI) | **147/147** |
| `a11y:contrast` | **PASS** 33/33 |
| `pytest` completo | **3.633 passed** (1 fallo preexistente ajeno, ver nota) |
| `tests/browser-nav.py` | 7 destinos + 9 deep-links, sin fallos |
| Portal vivo · Capacidades | modos `HCORTEX, CORTEX`; selector dentro de `.md-panel`; viewbar externo ausente |
| Portal vivo · HCORTEX | 5.033 chars con `FORMATO DE ISSUE`, `FLUJO DE USO`, `NOTA IMPORTANTE`, `COMPROMISO DE CALIDAD`, `UBICACIÓN`; sin tabla de omisiones |
| Portal vivo · CORTEX | fuente original 5.349 chars con `DESC:section_2_1` |
| Portal vivo · Identidad | conserva `Curado, HCORTEX, CORTEX`; sin errores de consola ni respuestas ≥400 |

**Nota de honestidad sobre el pytest:** `test_release_secrets::test_no_secrets_anywhere_in_the_versioned_tree` falla por el literal `tok123` en `tests/test_c1b_serve_ui.py`. **No es una regresión de este trabajo**: se reprodujo igual en un worktree limpio en `HEAD` (commit e15b928). Queda declarado, no corregido, porque toca un test ajeno a este alcance.

**Reinicio del portal:** el servidor previo (PID 17622, 40 min) corría el código anterior y devolvía 500 ante el nuevo parámetro `profile`; se reinició con el mismo comando y sirve el bundle recompilado. Sin ese reinicio, D-03 no era verificable en vivo.

### D-04 — La proyección HCORTEX adopta la forma del «Contrato curado»

El Arquitecto señaló la **vista Curada de la ficha CONTRATO** (layout Agentes/Identidad) como el patrón que deben seguir las proyecciones HCORTEX, descartando el volcado de markdown.

- **Antes:** HCORTEX en Capacidades renderizaba el markdown de `cortex.read mode=hcortex` dentro del lector. Se leía como un documento, no como un contrato.
- **Ahora:** `skillProjection()` construye la misma anatomía que `identityCurated()`:
  - barra de filtros **SIGILO · ESTADO · TEXTO · Limpiar** con contador `N visibles / M declaradas`;
  - **secciones colapsables** `$N · TÍTULO  N entradas · SIGILOS`, con línea de propósito tomada del glosario real de la skill;
  - **tarjetas** `contract-entry` con badge de sigilo, nombre, pills de estado/tipo/capa, resumen en prosa, línea meta y acciones `Contenido completo` + `Atributos declarados`.
- Fuente de datos: `cortex.read mode=cortex`, que ya devuelve `sections[].{id,title,entries}`. No se añaden handlers ni endpoints; `cortex.read` ya estaba en la allowlist.
- La descripción de sección se extrae del `$0` declarado en la propia skill (`skillGlossary`); no se inventa texto.
- El resumen de la tarjeta descarta comentarios `#`, fences y `$0` para no arrastrar el glosario embebido; el cuerpo íntegro queda en «Contenido completo».

**Consecuencia declarada:** con esta proyección, la vista HCORTEX de Capacidades **ya no consume** `cortex.read mode=hcortex`, así que deja de pedir `profile='FULL'`. El parámetro añadido en D-03 sigue siendo válido y disponible en el contrato del handler, pero esta vista ya no lo usa: la completitud ahora se garantiza por construcción, porque `mode=cortex` entrega todas las secciones sin filtro de perfil. Queda a decisión del Arquitecto si se conserva como capacidad del core (lo es) o se retira.

**Verificación D-04**

| Comprobación | Resultado |
|---|---|
| `npm test` (UI) | **147/147** |
| `a11y:contrast` | **PASS** 33/33 |
| `tests/browser-nav.py` | 7 destinos + 9 deep-links, sin fallos |
| Portal vivo | título `Contrato curado · arqux-issues`; 6 secciones `$1…$6`; `7 visibles / 7 declaradas`; sin volcado `HCORTEX-READ`; consola limpia, sin respuestas ≥400 |
| Tarjetas | badge + nombre + pills + resumen en prosa + `Contenido completo` / `Atributos declarados` |

### D-05 — Correcciones del Arquitecto sobre la proyección

Tres ajustes dictados tras revisar D-04, todos aplicados y verificados:

1. **El selector HCORTEX/CORTEX vuelve a la barra.** Al construir la proyección en D-04 se perdió el slot `tools`. `skillProjection()` ahora lo recibe y la barra muestra `[HCORTEX|CORTEX] Filtros Índice ↻ Actualizar Zoom`, tanto en la proyección como en la vista CORTEX.
2. **Los filtros son un colapsible abierto desde la barra.** Ya no ocupan sitio permanentemente: son un `<details class="contract-filters-fold">` con cabecera «Filtros · N visibles / M declaradas», y el botón `Filtros` de la barra (`data-act="md-filters"`, `aria-pressed`) los abre y cierra, igual que el Índice.
3. **Contenido completo del sigilo en la sección expandida.** Cada tarjeta renderiza el cuerpo íntegro de la entrada (markdown), no un resumen truncado. Y las etiquetas del CORTEX son **pastillas del sigilo**: `tipo`, `Riesgo X` y capa (`Prefrontal`/`Semantic`/`Working`) en la cabecera de la tarjeta.

- El glosario se compone de dos fuentes reales: las declaraciones `SIGIL:name{type:…}` y la tabla comentada del `$0` (`# SIGIL | name | type | risk | layer | desc`). Sin esa segunda lectura, skills como `cortex` no mostraban riesgo ni capa.
- El cuerpo de la entrada llega a veces como `value` **string** y a veces como objeto (`{body}`), según la skill. `skillEntryBody()` cubre ambos; sin eso `cortex` renderizaba tarjetas vacías.

**Verificación D-05 (portal vivo, skill `cortex`)**

| Comprobación | Resultado |
|---|---|
| Barra | `md-filters · md-toc · md-refresh · md-zoom-out/reset/in` + selector `HCORTEX \| CORTEX` |
| Filtros | `<details>` abierto/cerrado desde el botón; cabecera `Filtros · 42 visibles / 42 declaradas` |
| Etiquetas del sigilo | `AXM · format · cuerpo · Riesgo H · Prefrontal` |
| Contenido completo | cuerpo íntegro renderizado (186 chars en `memory_format`), no resumen |
| `npm test` / `a11y:contrast` / `browser-nav` | **147/147** · **PASS 33/33** · 7 destinos + 9 deep-links sin fallos |
| Consola | limpia, sin respuestas ≥400 |

### D-06 — Los filtros, herramienta ergonómica de la barra (cerrados por defecto)

Antes: el panel de filtros ocupaba sitio siempre y el botón era un `aria-pressed` suelto.

- **Cerrados por defecto.** `knowledgeSecFiltersOpen===true` es la única condición que abre el disclosure; sin estado previo, la vista entra limpia.
- **El botón es una herramienta de la barra**, con el orden `[HCORTEX|CORTEX] · Índice · Filtros · ↻ Actualizar · Zoom`. Habla el lenguaje de divulgación, no de pulsación: `aria-expanded` + `aria-controls="knowFilters"`, igual que un desplegable.
- **Señal sin ruido:** el botón muestra la cuenta (`Filtros · 42` cuando no hay filtros activos, `Filtros · N` cuando hay N activos, incluyendo el texto de búsqueda).
- **Una sola fuente de verdad.** El `<details>` puede abrirse por el botón o por su propio `summary`; un listener `toggle` sincroniza `aria-expanded`, la clase activa y el estado en memoria, de modo que ambas vías no divergen.
- `mdReaderSection` acepta el slot de modo por separado (`mode`) para que el selector quede primero y las herramientas después, sin concatenaciones frágiles.

**Verificación D-06 (portal vivo, skill `cortex`)**

| Estado | `details.open` | `aria-expanded` |
|---|---|---|
| Inicial | `false` | `false` |
| Tras pulsar **Filtros** | `true` | `true` |
| Tras volver a pulsar | `false` | `false` |
| Abierto desde el `summary` | `true` | `true` |

| Comprobación | Resultado |
|---|---|
| `npm test` (UI) | **149/149** |
| `a11y:contrast` | **PASS** 33/33 |
| `browser-nav.py` | 7 destinos + 9 deep-links, sin fallos |
| Consola | limpia, sin respuestas ≥400 |

### D-07 — Minimalismo: el panel no re-declara «Filtros»

Observación del Arquitecto: el `<details>` pintaba una barra propia con la palabra «Filtros», redundante porque **el botón de la barra ya se llama Filtros**. Y la estadística `N visibles / M declaradas` aparecía incluso con el panel cerrado.

- El `<details>`/`<summary>` desaparece. El panel es un `div#knowFilters` gobernado **solo** por el botón de la barra: `hidden` cuando cerrado, visible cuando abierto.
- Sin panel, no hay barra vacía: cerrado, la vista no muestra nada entre la barra de herramientas y las secciones.
- La estadística `42 visibles / 42 declaradas` vive **dentro** del panel de filtros, junto a los selectores. Cerrado, no se muestra.
- El botón pasa a decir `Filtros` a secas; solo añade cifra cuando hay filtros activos (`Filtros · 2`), que es información accionable y no decorativa.
- Al abrir, el foco va al primer control del panel.
- Eliminado el listener `toggle` y las reglas CSS del disclosure, que ya no aplican.

**Verificación D-07 (portal vivo)**

| Estado | `#knowFilters.hidden` | `aria-expanded` | Botón |
|---|---|---|---|
| Inicial | `true` | `false` | `Filtros` |
| Tras pulsar | `false` | `true` | `Filtros` |
| Tras volver a pulsar | `true` | `false` | `Filtros` |

| Comprobación | Resultado |
|---|---|
| Barra «Filtros» vacía | **eliminada** (única aparición del texto es el botón) |
| Estadística | visible solo con el panel abierto |
| `npm test` (UI) | **149/149** |
| `a11y:contrast` | **PASS** 33/33 |
| `browser-nav.py` | 7 destinos + 9 deep-links, sin fallos |
| Consola | limpia, sin respuestas ≥400 |
