# Implementation-map — spec → producto (para el BLP de implementación)

**BLP-026 · entregable** · Mapea cada decisión de `spec/ux-homologated-spec.md` a los archivos/contratos del producto. **Sin tocar código** en este BLP — esto es el contrato para el siguiente.

| Decisión (§spec) | Archivo(s) del producto | Cambio |
|---|---|---|
| §spec.1 vocabulario 5 botones | `app.mjs` (helper `btn()`/`heading()`/`entityHead()` :114, :514), `workbench-v5.css` (`:2,:46,:497,:703`), `workbench-v8.css`, `onboarding-tour.css` | Mapear ~40 clases → `.btn-primary/secondary/ghost/icon/danger`; helper único de botón |
| §spec.2 viewTabs único | `app.mjs` (`viewTabs`/`viewbar` :512-517, `tabsFor` :510, `coordinationView` :1533 `.row` de `.button`, `.seg` :517, selects :555,`md-tools` :1720) | Un solo conmutador `viewTabs`; `.seg`/selects → filtros, `.row .button` → viewTabs |
| §spec.3 packing-grid | `workbench-v5.css` (`.metrics`:2,`.donuts`:50,`.priority-grid`:46,`.identity-card-grid`:611,`.knowledge-circuit`:626,`.identity-form`:778,`.identity-prf-grid`:789), `workbench-v8.css:38` | Sustituir `repeat(N)` fija por `auto-fit minmax(--card-min,1fr)`; spans semánticos |
| §spec.6 estados | `app.mjs` (notices `:354,:391,:572,…`, `readError` :1540, `.empty`), CSS | Skeleton/vacío didáctico/error-inline/pill icono+texto |
| §spec.8 refresco estable | `app.mjs` (`render()` :350, `renderSoft` :2216, `checkRevision` :2124, `refreshLive` :2034, `source-warning` :350, `freshness` :155, `sourceMode` :149, `scopeStatus` :1707, `#sourceBadge` index.html) | Render diferencial/anclado (preservar scroll/foco/`details`); **FreshnessIndicator único** que sustituye banners; transiciones sin layout-shift |
| §spec.7/§spec.9 comunicación visual + mapa mental | `relations()` :769/:1281, `relations-tree.mjs`, `.reltree`/`v5:280`, `.graph` `v5:7` (legacy `views.mjs:96`), `.graphworld` (app.css), nuevo `mindmap-canvas.mjs` | **Un solo mecanismo** canvas tidy-tree para jerarquía+grafo; presets/colapso/cascada/pan-zoom; `TableFallback` a11y |
| §spec.10 onboarding | `onboarding-tour.mjs`, `tour.html`, `onboarding-tour.css` | Tour sobre el modelo mental con el propio portal (mapa mental), no dominio ajeno |
| §spec.11 tokens | `styles/tokens.css` (hoy comentario), `workbench-v5.css`:2 `:root`, `app.css` `:root` | `tokens.css` = fuente única; eliminar `:root` duplicados divergentes y CSS dormido (`.priority-grid`,`.statusnow`,`.donut-grid`,`.graph`,`.relempty`) |

## PUML entregados
- `spec/diagrams/01-nav-model.puml|.svg` — modelo de navegación (state).
- `spec/diagrams/02-component-model.puml|.svg` — modelo de componentes (component).

## Riesgos de implementación
- **Refresco diferencial** es el cambio de mayor impacto: hoy `render()` reemplaza `inner` entero. Migrar a patch por panel o anclaje de scroll/foco es la pieza central.
- **Mapa mental en canvas**: nueva dependencia (`mindmap-canvas.mjs`); reutilizar el patrón tidy-tree ya probado (ver §spec.9). Mantener `TableFallback` para accesibilidad.
- **CSS dormido**: eliminar reglas sin uso reduce deuda pero verificar que ningún widget las reactiva (`widgets.mjs:10` lista `.statusnow` como `fixed`).
