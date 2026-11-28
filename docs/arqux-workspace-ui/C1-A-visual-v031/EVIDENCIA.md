# EVIDENCIA — C1-A v0.31 (arquitectura UX v4)

- **Fecha:** 2026-11-28
- **Base normativa:** `docs/ArqUX_UX_Prototype_v4.html` por directiva del Arquitecto (ver `V4-PORT.md`).
- **Snapshot:** `2026-11-28T13:10:00Z`; 24 entradas de proyecto (21 registrados + anidados/sandbox/missing), ARQUX 18 ciclos/215 BLPs/84 tareas/665 eventos.
- **Tipo:** prototipo offline, snapshot real-shape, cero mutaciones, sin red runtime, sin persistencia (estado en URL).

## Comandos y resultados

| Comando | Resultado |
|---|---|
| `npm run build` | PASS; `projects=24`, `arqUX_blps=215` |
| `npm test` | **31/31 pass** (`v4` 14, `data` 7, `a11y` 5, `sanitize` 5) |
| `npm run visual` | **PASS 14 rutas** (7 espacios + detalles + grafo + alias) |
| `npm run a11y` | PASS 14/14 checks estructurales |
| `npm run check:offline` | PASS files=14, sin red/CDN runtime; `unsafe-inline` tolerado solo en `style-src` (patrón v4) |
| `npm run check:render` | PASS files=10, **sink único** `src/safe-html.mjs::mount()`; `raw()` solo dentro de `mount()` |
| `npm run check:storage` | PASS files=10, sin persistencia/telemetría (verificado en browser: `localStorage.length=0`, `sessionStorage.length=0`) |
| `npm run check:fixtures` | PASS projects=24, drift=8, sin paths/secretos |
| `npm run captures` | **140 PNG** (14 rutas × 5 viewports × 2 temas) |
| `npm run bakeoff` | layout columnar: 0 solapamientos en 7 entidades (incl. colecciones 215/84/665/220) |
| `npm run reconcile` | PASS; `RECONCILIATION.md` con 24 proyectos y desglose |
| `npm run metrics` | PASS; `METRICS.md` con provenance y stale |
| `npm run deriva` | PASS; `DERIVA.md` con 8 casos |
| `npm run smoke:demo` | PASS: loopback efímero, CSP, headers, 404, traversal, sin owner.lock |
| `npm run sbom` | PASS: 0 components, 0 dependencies, MIT |
| `npm run conformance` | PASS 21/21 filas (ver `CONFORMANCE.md`) |
| `npm run a11y:contrast` | PASS 33/33 pares WCAG (paleta v4; `--muted` ajustado `#64747a→#5f6b71`) |
| `npm run p0` | PASS: 0 responsive failures (5 viewports × 12 rutas), 10/10 WF, **p95 16.3 ms**, 0 AX sin nombre |
| `npm run gates` | PASS 35 / PARTIAL 11 / PENDING 0 (ver `GATE-AUDIT.md`) |
| `npm run stress` | PASS: layout 201 nodos **78.1 ms** sin solapes (slots únicos 201/201), inventario 215 → 12 páginas navegadas (756 ms), **30 ciclos de actualización** de atributos p95 40.6 ms / 0 errores, heap 1.8 MB estable tras 60 navegaciones |
| Auditoría autónoma de navegación | **0 findings** — 114/114 entidades × vistas × viewports × temas; detectó y cerró A-01 (CSP/inline styles), A-02 (titles), A-03 (frame-ancestors), A-04 (favicon), A-05 (mapa: alto de viewport + auto-centrado). Ver `V4-PORT.md` §6 |
| `npm run verify:c1b` (C1-B POC) | **13/13** — `arqux serve-ui` embebido: equiv HTTP=stdio, unicidad listener 0/1, solo-lectura (POST/escritura → 403), bootstrap 401, cierre 218 ms, lock liberado, 0 socket huérfano, stdout limpio. Ver `REPORTE-C1B.md` |

## Qué demuestra (modelo workbench v4)

- Sidebar por grupos (Espacio personal / Proyectos / Conocimiento y control / Favoritos).
- Pestañas con pila propia: atrás/adelante por pestaña, `+`/Ctrl+clic abre en pestaña nueva, cierre por pestaña.
- Vistas por entidad **Resumen / Relaciones / Fuente y trazabilidad**.
- Grafo relacional de 3 columnas: pertenencia (línea continua) vs relación contextual (discontinua), acotado por diseño con conteo del resto.
- Inventarios paginados (20/pág) con filtro por estado/procedencia y búsqueda local.
- Procedencia honesta: `Documento` (snapshot real) vs `Muestra` (fixture de volumen marcado).
- Búsqueda global `Ctrl+K` con recientes/favoritos, flechas y Enter; inspector de vista rápida; favoritos y tema serializados en URL.
- «Tu atención, primero»: BLP-015 bloqueado + deriva/reconciliación antes que los agregados.
- Decisión simulada en Mi intervención: motivo obligatorio, volátil, «sin autoridad real».

## Verificación funcional por CDP (`/tmp/opencode/check-v4.mjs`)

| Interacción | Resultado |
|---|---|
| Sidebar → Mi intervención | título + crumb canónico `Workspace / Mi intervención` + badge contador |
| Item BLP-015 | crumb completo `Workspace / Proyectos / ARQUX / Ciclos de ARQUX / CYCLE-15 / BLP-015` |
| Atrás/Adelante | restaura pila de la pestaña activa |
| `+` pestaña / cambio de pestaña | pilas independientes por pestaña |
| `Ctrl+K` → `BLP-015` → Enter | abre la entidad buscada |
| Vista Relaciones | hash `#/e/…~graph`, grafo renderizado |
| Vista rápida | inspector con conexiones y fuente |
| Favorito | toast + `?fav=` en URL |
| Decisión simulada | exige motivo; toast «Sin cambios en ArqUX» |
| Tema oscuro | `body.dark` + `?theme=dark` |
| Deep link frío `?theme=dark#/e/cycle%2FCYCLE-02%2FT-002` | carga T-002 con tema aplicado |
| Alias legado `#/blp/BLP-015` | resuelve a `#/e/cycle%2FCYCLE-15%2FBLP-015` |
| Storage | `localStorage=0`, `sessionStorage=0` |

## Histórico — iteraciones anteriores (superseded por P4)

> Las secciones P0–P3 documentan la arquitectura canvas (rail + lienzo SVG + zoom Z0–Z3 + lentes) que fue **reemplazada** por la directiva UX v4. Se conservan como trazabilidad de decisiones; los números de aquella arquitectura no describen el estado actual.

- **P0:** refinamiento (contraste, responsive, WF, latencia, AX, tipografía IBM Plex, gate audit).
- **P1:** profundidad visual por módulo UI-01..UI-11 (versión canvas).
- **P2:** cromo único, vocabulario de disponibilidad, retorno al origen, colapso `?col=`, cámara geométrica, contraste por familia.
- **P3:** estilo y facilidad intuitiva (Inicio agrupado, 5 KPIs, guía, `Ver todo`, ajustes de vista) — investigación en `UX-REFERENCE-ANALYSIS-2.md`; sus hallazgos (overview-first, anti-starburst, jerarquía de lectura) siguen vigentes y se materializan en el modelo v4.

## Pendiente de demo manual

- **Guion preparado:** `DEMO-MANUAL.md` (workbench: pestañas, vistas, inventarios, gates manuales y hoja de aprobación).
- Recorrido con el Arquitecto sobre la dinámica v4.
- Checklist a11y manual: contraste, zoom 200%, reflow 320px, reduced-motion, lector.
- Prueba UX con 5+10 participantes o declaración de pendiente.
- Aprobación del Arquitecto (AC-10).

## Límites

- No hay MCP real, mutaciones, HMAC-required ni auth C1-B.
- No se usaron datos productivos nuevos ni se escribió en `.arqux/`.
- Los nombres de proyecto son etiquetas locales autorizadas; no hay paths ni secretos en el snapshot.
- El estado de sesión (pestañas, favoritos, recientes, tema, decisión simulada) es **volátil**; solo lo que viaja en la URL sobrevive una recarga.
