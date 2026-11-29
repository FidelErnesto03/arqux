# V4-PORT — re-arquitectura sobre `ArqUX_UX_Prototype_v4.html`

- **Fecha:** 2026-11-28
- **Directiva del Arquitecto:** «esta dinámica, UX y UI es lo que realmente estamos buscando… de forma autónoma, siguiendo y enriqueciendo, sin desviación». El prototipo `docs/ArqUX_UX_Prototype_v4.html` pasa a ser la **base normativa** de todo BLP-004.
- **Alcance:** reemplazo total del modelo canvas (rail de 7 espacios + lienzo SVG con zoom Z0–Z3, starburst, lentes) por el modelo **workbench** del prototipo v4.

## 1. Modelo navegacional v4 (normativo)

| Concepto v4 | Implementación C1-A |
|---|---|
| Sidebar por grupos (Espacio personal / Proyectos / Conocimiento y control / Favoritos) | `src/app.mjs` `nav()` sobre `roots` |
| Pestañas con pila propia atrás/adelante | `UI.tabs[].stack/pos`; `move(n)`; botones ← → |
| Ctrl+clic / `+` abre en pestaña nueva | `go(id, newTab)`; `data-close-tab` |
| Vistas por entidad Resumen / Relaciones / Fuente | `.viewbar` en `detail()` (`views.mjs`) |
| Grafo relacional de 3 columnas (contenedores \| actual \| contenido+vínculos) | `src/graph.mjs` `graphLayout()`; bordes curvos; discontinuos = contextuales |
| Inventarios paginados (20/pág) + filtro + búsqueda local | `inventory()` en `views.mjs` |
| Vista rápida en inspector lateral | `previewHtml()` + `#inspector` |
| Búsqueda global `Ctrl+K` con recientes | `openDialog('search')`, flechas + Enter |
| Favoritos / recientes volátiles | `UI.prefs`, serializado a URL |
| Tema claro/oscuro | `?theme=dark`, clase `body.dark` |
| Marcado honesto `Muestra` vs `Documento` | columna de procedencia en cada fila del inventario |
| Decisión simulada sin autoridad | `attentionRoot`: textarea motivo obligatorio, volátil |

## 2. Qué se mantiene de C1-A (restricciones intactas)

- **Sin mutaciones** ni autoridad real: la decisión es `UI.demoStatus` volátil con motivo obligatorio.
- **Sin MCP real**: todo el modelo sale de `SNAPSHOT/snapshot.json` (24 proyectos, 18 ciclos, 215 BLPs, 84 tareas, 665 eventos, 8 casos de deriva).
- **Sin persistencia**: `localStorage` del prototipo se reemplazó por serialización en URL — `#/e/<id>~<view>` + `?theme=dark&fav=…` (`src/router.mjs`). `check:storage` PASS, `localStorage.length === 0`.
- **CSP self-only**: `script-src 'self'` estricto; `style-src` admite `'unsafe-inline'` porque el patrón v4 posiciona nodos/barras con atributos `style` — detectado por la auditoría autónoma (los nodos colapsaban en la esquina). `frame-ancestors` se sirve por header en `demo.mjs`. Único sink `mount()` en `src/safe-html.mjs`; toda interpolación por `esc()` (`check:render` PASS).
- **Honestidad**: filas de volumen marcadas `Fixture de volumen`/`Muestra`; campos ausentes dicen `No suministrado`; la deriva D-04 (estados 222 vs total 215) se muestra, no se reconcilia en silencio.

## 3. Qué cambió respecto al modelo anterior

| Antes (canvas v0.31) | Ahora (workbench v4) |
|---|---|
| Zoom semántico Z0–Z3 + cámara geométrica | Navegación por entidad + pila por pestaña |
| Rail 7 espacios + lienzo SVG | Sidebar agrupado + superficie de contenido |
| Starburst de proyectos en Inicio | Métricas con provenance + «Tu atención, primero» |
| Lentes (mapa mental/flujo/timeline…) | Vistas Resumen / Relaciones / Fuente |
| Lista accesible alternativa | Inventario paginado nativo (ya no es alternativa, es la vista) |
| `?col=` plegado de ramas | Acotamiento por diseño (8 contenedores + 12 vínculos, con conteo del resto) |

Los gates que medían conceptos del canvas (zoom, plegado) pasan a evaluar el equivalente v4 o se declaran N/A con justificación en `GATE-AUDIT.md`.

## 4. Archivos

- **Nuevos:** `src/{icons,safe-html,ui-state,data,graph,views,router,app}.mjs`, `tests/{v4,data,a11y}.test.mjs`.
- **Eliminados:** `src/{layout,renderers,panels,availability}.mjs`, `tests/{layout,p2,p3,renderer}.test.mjs`, `styles/tokens.css` (tokens integrados en `app.css`).
- **Paleta:** la de v4 es normativa; único ajuste `--muted` claro `#64747a→#5f6b71` para WCAG 4.5 sobre `--rail`/`--soft`.

## 5. Verificación (post-port)

| Comando | Resultado |
|---|---|
| `npm test` | 31/31 |
| `npm run visual` | 14/14 rutas |
| `npm run p0` | 0 responsive_failures, 0 wf_failures, p95 16.3 ms, 0 AX sin nombre |
| `npm run a11y` / `a11y:contrast` | PASS / 33/33 pares |
| `check:offline/render/storage/fixtures` | PASS |
| `npm run bakeoff` | 0 solapamientos (layout columnar) |
| `npm run captures` | 140 PNG |
| `npm run conformance` | 21/21 |
| `npm run gates` | 35 PASS / 11 PARTIAL / 0 PENDING |
| `npm run stress` | 201 nodos layout 78.1 ms sin solapes · 30 ciclos attrs p95 40.6 ms 0 errores · heap 1.8 MB tras 60 navegaciones |
| `reconcile`/`metrics`/`deriva`/`smoke:demo`/`sbom` | PASS |
| CDP funcional (`/tmp/opencode/check-v4.mjs`) | nav, crumb canónico, pilas por pestaña, Ctrl+K→Enter, grafo, vista rápida, favorito, decisión simulada, dark, deep link frío, alias legado, storage 0/0 |
| Auditoría autónoma (`/tmp/opencode/audit-v4.mjs`) | **114/114 entidades × 3 vistas × 2 viewports × 2 temas: 0 findings** tras el fix CSP; antes: 48 graph-overlap + 3 clipped + 404 favicon |

## 6. Hallazgos de la auditoría autónoma de navegación (2026-11-28)

| # | Severidad | Hallazgo | Fix |
|---|---|---|---|
| A-01 | CRÍTICA | CSP `style-src 'self'` bloqueaba todos los `style="..."` del patrón v4 → grafo colapsado (nodos en `top/left 0`), barras `.distbar` vacías, `.glabel` en flujo | `style-src 'self' 'unsafe-inline'` en meta + header demo; `script-src` sigue estricto. Tests de regresión en `v4.test.mjs` |
| A-02 | MEDIA | Texto recortado sin `title` en `.item`/`.projname` a 390 px (`Prestadores_Conectados`, subs de BLPs) | `title` en `item()`, `projname` y resultados de búsqueda |
| A-03 | BAJA | `frame-ancestors` en `<meta>` es ignorado (warning de consola) | Movido a header HTTP en `demo.mjs` |
| A-04 | BAJA | 404 de `favicon.ico` en cada navegación | `assets/favicon.svg` con el logo + `<link rel="icon">` |
| A-05 | ALTA | Vista Relaciones sin espacio vertical usable: procesos demo viejos servían la CSP previa (mundo colapsado a 16 px) y, aun sana, la entidad raíz quedaba 400+ px bajo el fold en colecciones grandes (~1000 px de mundo) | `.graphscroll` con alto de viewport (`calc(100dvh - 270px)`, mín. 340 px) — pane fijo con scroll interno en vez de scroll de página — + auto-centrado del `.gn.root` vía `getBoundingClientRect` al abrir la vista (vertical y horizontal). Verificado: raíz visible y centrada a 1366×768, 1920×1080 y 390×844 |
| Obs. | INFO | El crumb a 390 px muestra sólo el tramo final (scroll horizontal) — comportamiento deliberado del patrón v4 | Documentado; sin cambio |
