# Auditoría UX comparativa — portal ArqUX v5 + tour de onboarding

**BLP-026 · entregable `audit/` · T-1.1 / T-1.2 / T-1.3** · ejecutora: hypatia
**Regla §7.1:** cada hallazgo cita evidencia `archivo:línea` (o selector/clase) y mapea a un principio nombrado.

Base de análisis (rutas bajo `src/arqux/ui/static/`): shell `index.html`/`workbench.html` → `src/v5/app.mjs` (2217 ln) + `src/v5/*.mjs`; estilos `styles/workbench-v5.css` (793 ln) + `workbench-v8.css` (178 ln); tour `tour.html` → `src/onboarding-tour.mjs` + `styles/onboarding-tour.css`; `legacy.html`/`app.css` = superficie histórica (fuera de rediseño). Ver también `refresh-freshness-audit.md` (dimensión refresco, R-01..R-06).

---

## 1. Inventario de vistas × criterio (matriz)

| Vista | Entry | Conmutación | Acciones (botones) | Densidad/layout | Estados |
|---|---|---|---|---|---|
| Home·Indicadores | `home()` `app.mjs:458` | `viewTabs` `data-view` `:461` | `.metric` `:462`, `.button` `btn()` `:114` | `.grid metrics` 4col; `.wb-alert` `:451` | `notice()`, donuts `chartstate` |
| Home·Proyectos | `projectsBody()` `:487` | `viewTabs` `data-view` | `td button` `:484`, `.iconbtn` `preview()` | `.tablewrap` | `Sin coincidencias`, `.scrollhint` |
| Proyecto·Resumen | `projectVision()` `:529` | `viewbar()`/`viewTabs` `:510` | `.attnsig`,`.signal`,`.cycletrack`,`.bp-item`,`.link` | `.donuts` 5col **con 4 KPI**, `.grid columns` | `scopeStatus()` `:1707` |
| Proyecto·Coordinación | `coordinationView()` `:1533` | **fila `.row` `.button primary`** `data-coord-section` | `.button`/`.primary` + `data-coord-action` | `.grid metrics`+paneles | `notice` consultando/error |
| Proyecto·Credenciales | `projectCredentials()` `:560` | `.filters` `:587` + maestro-detalle | `.button primary` `#credSave` `:605`, `data-retry` | `.cred-form` 2col, `.metrics` 4col | notices loading/error/`:574`/vacío |
| Proyecto·Autorizaciones | `projectGrants()` `:689` | `.grant-layout` lista↔form | `.button primary` `#grantSave`, confirm/cancel | `.grant-layout`, `.metrics` **4col con 2** | notices denied/error/confirm/vacío |
| Ciclo | `cycleVision()` `:776` | `viewbar()` `:510` | `.gatchip`,`.signal`,`.bp-item`,`.link` | `.gateitems`, `.gmeta`, `.grid columns` | mapa `VERDICT`, notices anomalía |
| Blueprint | `blpVision()` `:814` | `viewbar()` `:510` | `.button tinybtn` `data-view`,`.link tiny`,`.bp-item` | `.blp-proglist`,`.grid columns`,`.blp-hero` | `.pill` salud, `notice bad` bloqueo |
| Tarea | `taskVision()` `:855` | `viewbar()` `:510` | `.gatchip`,`.exrow` | `.grid columns` | `notice` procedimiento no declarado |
| Contenido | `artifactView()` `:1636` | `data-view="content"` + toolbar `md-tools` `:1720` | `.button tinybtn`, `.seg` `modeToggle` | `.md-layout.has-toc` 240+1fr | `notice` artefacto/`UI.mdError` |
| Skill | `skillVision()` `:975` | `viewbar()` | `.button` ver completo,`.bp-item` | `.gmeta`,`.bp-list` | notices auth/loading/error |
| Loop | `loopVision()` `:983` | — | `.kentry-raw` `<details>` | `.gmeta` | `notice neutral` sin campos |
| Evento | `eventVision()` `:944` | `viewbar()` `event:` | `.button` enlaces,`.gatchip`,`details.event-raw` | `.gmeta`,`.gcard` | `notice` payload ausente |
| Identidad·Resumen | `identityView()` `:1256` | `viewbar()` overview/contract/relations | `.metric static`,`.compareline`,`data-retry-identity` | `.identity-card-grid` 6col,`.identity-prf-grid` 4col | notices auth/loading/error |
| Identidad·Contrato | `identityContract()` `:1306` | `.seg` `modeToggle` + `md-tools` + `contract-filters` | `.contract-section-toggle`,`.sigil-badge`,`.tinybtn` | `.contract-diff` 2col,`.md-layout` | notices,`#identityEditError` |
| Identidad·Relaciones | `identityRelations()` `:1268` | `data-view="relations"` | `.tablewrap` tablas | `.tablewrap`,`.gmeta` | notices auth/loading/error |
| Relaciones (tab) | `relations()` `:769` | — | `.reltoggle`,`.rellink`,`.button` `data-drill` | `.relgroup` árbol | `notice` lectura viva |
| Agentes | `agents()` `:1013` | — | `.button primary` nueva,`td button`,`.sesrow` | `.grid metrics` 4col,`.identity-form` 3col | stats `…`/`—`, `#identityCreateError` |
| Conocimiento | `knowledge()` `:1128` | `viewTabs` `data-knowtab` `:1137` | `.knowledge-stage`,`.bp-item`,`.seg`,selects | `.knowledge-circuit` 5col,`.knowledge-explorer` 2col | notices por recurso, detail vacío |
| Trazabilidad | `trace()` `:1520` | `viewTabs` `data-tracetab` | `filters()`,`.button` prev/next,`.bp-item` | `.grid columns`,paginación 50 | `notice` loading/error+retry |
| Incidencias | `issuesPage()` `:1645` | selects + maestro-detalle | `.bp-item` `data-issue`,`.button` retry | `.grid columns`,ficha `mdReaderSection` | `notice` lectura/filtros,`readError` |
| Comparar | `compare()` `:1525` | selects `#cmp0/#cmp1` | `.link` Abrir,`.summaryrow` | `.grid compare` 2col | heading error si <2,`notice` |
| Fuentes y confianza | `sources()` `:908` | — | `.link` cobertura,`.confidence-card` | `.grid columns` | `.confidence-card` por severidad |
| Gobierno | `governance()` `:912` | — | `.bp-item`,`.button` retry | `.grid metrics` 4col,`.grid columns` | notices,`capsGuard` |
| Ajustes | `ajustes()` `:515` | `.seg` `data-pref-seg` | `.palswatch`,`.picker`,`.button` reset | `.grid columns`,`.palgrid` | `notice` persistencia,`toast` |
| Sesiones | `sessionPanel()` `:382` | `<details>` + ficha `openZoom()` | `.sesrow` `tabindex`,`.gatchip`,`details.session-raw` | `.sessionref` 4col | `notice` vacío,loading,error,pill |
| Buscador | `openDialog('search')` `:1662` | `.dialog` overlay | `.result` buttons,`.iconbtn` close | `.dialog`,`.results` | `.empty` sin coincidencias |
| Inspector | `renderInspector()` `:1661` | panel lateral 340px | `.iconbtn` close,`.button primary` Abrir | `.inspector` fijo | `hidden` sin preview |
| Ayuda | `openDialog('help')` `:1662` | `.dialog` overlay | `.iconbtn` close | `.dialog` | — |
| Zoom/ficha modal | `openZoom()` `:891` | `.zoomback` modal | `.zoombtn` ⤢,`.iconbtn` close,`details.wb-data` | `.zoombody` | `chartstate`, animación |
| Tour onboarding | `onboarding-tour.mjs:122` | `.ob-button` ES/EN | `.ob-button`,`.ob-link`,`.ob-badge` | `.ob-card`,`.ob-kv` | loading `.ob-muted`,`.ob-error` |
| Chrome/nav | `nav()` `:158`,`chromeUI()` `:1830` | `.navbtn`,`data-tab`/`data-close-tab` | `.brand`,`.search`,`.iconbtn` varios | `.app` 224+1fr,`.top`,`.tabs` | `#sourceBadge[data-stale]`,splash |
| Widgets/arrange | `widgets.mjs` | `.wg-tab` `role=tab` | `.wb-drag-handle`,`#wg-save/.primary` | `.wb-grid` auto-fit 155px | `aria-expanded`,barra fija |

---

## 2. Patrones de conmutación detectados (13)

`viewTabs`/`.viewbar` (`:512`), `.seg` (`:517`,`cortex-contract.mjs:163`), fila `.row` `.button primary` (`:1533`), `.filters` input+select (`:485`), maestro–detalle `.bp-item` (`:1073`…), paginación (`:763`,`:1690`), `<details>`/`.reltoggle`/`.blkhead` (expandir), tabs de trabajo `data-tab` (`:1947`), `<select>` de contexto (`:555`,`:1528`,`:1645`), toolbar `md-tools` (`:1720`), overlays `#overlay`/`#inspector`/`#zoomback` (`:1662`,`:1661`,`:891`), idioma `.ob-button` (`onboarding-tour.mjs:135`), `.wg-tab` (`widgets.mjs:479`).

## 3. Vocabulario de acciones (~40 clases de botón/interactivo)

`.button`/`.button primary`/`.tinybtn`/`.link`/`.iconbtn`/`.metric`/`.navbtn`/`.bp-item`/`.result`/`.signal`/`.attnsig`/`.gatchip`/`.blkhead`/`.cycle-blp`/`.cycletrack`/`.compareline`/`.knowledge-stage`/`.palswatch`/`.seg button`/`.reltoggle`/`.rellink`/`.brain-chip-btn`/`.brain-toc-btn`/`.brain-more`/`.contract-section-toggle`/`.sigil-badge`/`.sesrow`/`.rowpick`/`.projectbar`/`.wb-record`/`.wb-resume`/`.wb-drag-handle`/`.wb-wide`/`.wg-tab`/`.zoombtn`/`.status-ico`/`.pill`/`td button`/`.md-toc-*`/`[data-puml-act]`/`.ob-*`/`.tab`/`.brand`/`.search`/`.snapshot` — y en el prototipo v4 (`app.css`) `.primary`/`.secondary`/`.textbtn`. **Sin contrato**: para la misma intención coexisten `.button`, `.link`, `.iconbtn`, `.metric` navegable, `td button`, `preview` ↗.

## 4. Rejillas fijas `repeat(N,…)` y huecos

`.metrics` 4col (`v5:2`), `.compare`/`.split` 2col (`:7`), `.priority-grid` 3col (`:46`), `.donuts` 5col (`:50`), `.donut-grid` 3col (`:51`), `.palgrid` 2col (`:146`), `.sessionref` 4col (`:430`), `.statusnow` 4col (`:474`), `.identity-card-grid` 6col (`:611`), `.knowledge-circuit` 5col (`:626`), `.identity-form` 3col (`:778`), `.identity-prf-grid` 4col (`:789`); v8 `.wb-grid.wb-sections`/`wb-metrics` 2col (`:39`,`:108`).

**Huecos reales:** `.donuts` `repeat(5)` pero `orderHtml('project')` solo produce 4 KPI (`app.mjs:553` + `hierarchy.mjs:10`) → **celda vacía permanente**; `.metrics` `repeat(4)` con solo 2 métricas en `projectGrants` (`:720`) → 2 huecos; `.identity-card-grid` 6col con facts variables → huecos; `.identity-form` 3col con 5 campos → última fila con hueco.

**CSS dormido** (regla sin uso en el JS v5): `.priority-grid` (`:46`), `.statusnow` (`:474` — solo `widgets.mjs:10`), `.donut-grid` (`:51`), `.graph` 3col (`:7` — solo `views.mjs:96` legacy), `.relempty` (`:143`).

## 5. Fuentes de estilo divergentes

`:root` tokens **duplicados y divergentes** — `workbench-v5.css:2` `--bg:#f5f6f3` vs `app.css` `--bg:#f6f7f4` (y `--muted`,`--line`,`--green`,`--teal`,sombras,radios con valores distintos); `tokens.css` es solo un comentario *«Tokens folded into app.css»* — **no existe fuente única**; dos gramáticas de botón (`.button` v5 vs `.primary`/`.secondary`/`.textbtn` v4).

## 6. Representación de relaciones (3 mecanismos)

`.reltree` indentado (`relations-tree.mjs:67-85`, usado por `relations()` `:769`/`:1281`), `.graph` 3-col `graphcol/gnode` (`v5:7`, solo legacy `views.mjs:96`), `.graphworld` nodos absolutos + `svg.edges` (`app.css`). Tres modelos mentales para el mismo «grafo de relaciones» — ninguno con presets de nivel/colapso persistente tipo mapa mental.

---

## 7. Hallazgos (severidad / principio / evidencia)

| # | Sev | Hallazgo | Evidencia | Principio |
|---|---|---|---|---|
| F-01 | Alta | 13 patrones de conmutación para «cambiar de vista» | §2 | Consistencia y estándares (Nielsen #4); carga cognitiva |
| F-02 | Alta | ~40 clases de acción sin contrato; misma intención, forma distinta | §3 | Consistencia (Nielsen #4); reconocimiento antes que recuerdo (#6) |
| F-03 | Alta | `.donuts` `repeat(5)` con 4 KPI → celda vacía permanente | `v5:50`,`app.mjs:553`,`hierarchy.mjs:10` | Proximidad/empaquetado (Gestalt); uso del espacio |
| F-04 | Alta | `.metrics` `repeat(4)` con 2 métricas → 2 huecos | `v5:2`,`app.mjs:720` | Gestalt (cierre/continuidad); honestidad del layout |
| F-05 | Media | 3 mecanismos distintos para «relaciones» | §6 | Consistencia; modelo mental único |
| F-06 | Media | Tokens duplicados divergentes + `tokens.css` huérfano | §5 | Fuente única de verdad; mantenibilidad |
| F-07 | Media | CSS dormido (reglas sin uso) | `v5:46,51,7,143,474` | Deuda; ruido para quien mantiene |
| F-08 | Media | `entityHead` apila `.button` sin jerarquía de prioridad | `app.mjs:514` | Jerarquía visual; acción primaria destacada |
| F-09 | Media | Coordinación conmuta con `.row` de `.button primary` (patrón único) | `app.mjs:1533` | Consistencia (F-01) |
| F-10 | Media | `.metric` navegable vs `.static-metric` — affordance ambigua | `v5:46`,`app.mjs:114` | Affordance; Nielsen #6 |
| F-11 | Media | Estados vacíos no didácticos («Sin X» sin siguiente paso) | `:484`,`:1672`,`:805`,`:1506` | Ayuda/onboarding; Nielsen #10 |
| F-12 | Media | Tour desconectado del modelo proyecto→ciclo→BLP→tarea | `onboarding-tour.mjs` | Onboarding; modelo mental |
| F-13 | Baja | Pills/veredictos por color solo (`.pill`, mapa `VERDICT`) | `v5:2`,`:781-789` | WCAG 1.4.1 uso de color |
| F-14 | Baja | Acciones inline en tablas `td button` sin clase/affordance | `app.mjs:484,764` | Consistencia; affordance |
| F-15 | Media | «Relaciones requieren lectura viva» bloquea sin explicar cómo obtenerla | `app.mjs:768` | Visibilidad del estado (Nielsen #1); recuperación |
| F-16 | Media | Sesiones/clics en `.sesrow` `tabindex` pero affordance sutil | `sessions.mjs:121` | Affordance; accesibilidad |
| F-17 | Baja | `A+`/`A−`/zoom en md-tools sin persistencia clara | `app.mjs:1720` | Control del usuario (Nielsen #3) |
| F-18 | Media | Avisos de frescura dispersos (véase refresh-freshness-audit) | `app.mjs:149-1707` | Consistencia; señal vs ruido |

> Refresco/estabilidad: ver `refresh-freshness-audit.md` (R-01..R-06). La suma de F-* + R-* alimenta el mapa hallazgo→principio→referente (T-2.2) y la spec (T-3.x).
