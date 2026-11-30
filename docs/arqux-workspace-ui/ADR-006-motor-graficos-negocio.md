# ADR-006 — Motor de gráficos de negocio (bake-off BLP-002)

- **Estado:** Aceptado — certificado por Heimdall (2026-11-30) con reservas no bloqueantes
- **Fecha:** 2026-11-30
- **Ciclo/BLP:** CYCLE-19 / BLP-002
- **Autoridad:** Arquitecto (autorización de ejecución y certificación Heimdall)
- **Relación:** ADR-003 decide el motor de **grafos**; este ADR decide la **librería de gráficos de negocio**. ADR-003 no se reescribe.

## Contexto

El workbench V6 dibuja donas, distribución apilada y barras horizontales con SVG/DOM propio en `src/v5/app.mjs`. La decisión interina (`DECISION-MOTOR.md`) priorizó SVG/DOM por accesibilidad, teclado, offline y cero dependencias, pero no existe un contrato de render ni una comparación medida de librerías. ADR-003 dejó el bake-off del motor de grafos pendiente y no cubre estos gráficos.

## Decisión

Adoptar **D3 modular** (`d3-shape` 3.2.1 + `d3-scale` 4.0.2, ISC) como motor de geometría para los gráficos de negocio, manteniendo **SVG/DOM**, accesibilidad por segmento, zoom y tokens del workbench.

- El grafo relacional y el ciclotrack **siguen custom**: son dominio específico.
- `ChartAdapter` vive en `src/v5/charts.mjs`; `d3Adapter` implementa `mount`, `update`, `destroy`, `accessibleTable` y `renderForZoom`.
- El vendor se sirve localmente (`src/v5/vendor/d3-global.js`); sin CDN, sin red en runtime y sin `eval`.
- Rollback: `?engine=custom` activa una geometría de arco propia sin D3; el flag no cambia datos ni gobernanza.

## Evidencia del bake-off

Ejecutado con `node scripts/bakeoff-charts.mjs` en Chromium local, mismos datos y fixtures.

| Candidato | Versión | Licencia | gzip | Render | A11y (señales) | Zoom | Dona/Apilada/Barras | Gates | Score |
|---|---|---:|---:|---:|---:|---|---|---|---:|
| **D3 modular** | d3-shape 3.2.1 + d3-scale 4.0.2 | ISC | 17,529 B | 4.0 ms | 57 | SVG 6/6 | sí/sí/sí | todos | **93.9** |
| Custom SVG | local | Apache-2.0 | 0 B | 1.0 ms | 45 | SVG 6/6 | sí/sí/sí | todos | 92.8 |
| Frappe Charts | 2.3.0 | MIT | 29,203 B | 48.2 ms | 0 | SVG 12/12 | sí/no/sí | a11y, capacidades | 34.2 |
| Chart.js | 4.6.2 | MIT | 72,074 B | 99.9 ms | 0 | canvas 17,274/2,786 | sí/no/sí | tamaño aceptado, a11y, zoom, capacidades | 29.0 |

Rechazos documentados: **ECharts** 6.0.0 (Apache-2.0, 1.1 MB min / 363 KB gzip; sobredimensionado) y **uPlot** 1.6.32 (MIT, 51 KB / 22 KB gzip; solo series temporales, sin dona/apilada).

Producción seleccionada: `d3-global.js` 54,876 B (17,668 B gzip) + `charts.mjs` 4,694 B (1,821 B gzip) = **19,489 B gzip**, dentro del presupuesto de aceptación de 60 KB. El vendor se regenera con `npm run build:charts-vendor`.

## Criterios aplicados

1. Gates obligatorios: CSP/offline, licencia compatible, SBOM, a11y mínima, zoom, capacidades.
2. Score: a11y 40 %, tamaño/rendimiento 25 %, mantenimiento/licencia 20 %, encaje de API 15 %; desempate por menor gzip y menos dependencias. La señal de a11y cuenta aria, title, focus y tabla, y puede contar más de una por nodo; el gate exige al menos 6 señales. D3 supera a custom por 1,1 puntos, decidido por mantenimiento; custom se conserva como rollback.
3. Candidatos hasta 100 KB gzip; aceptación hasta 60 KB. Chart.js queda fuera de aceptación aunque se mida.

## Reservas de certificación

- El baseline custom del bake-off es una implementación SVG representativa, no el código legado exacto; el margen D3 93.9 vs 92.8 depende de los scores de mantenimiento. La decisión se sostiene por gates y estandarización; custom permanece como rollback.
- `d3Adapter.renderForZoom` existe y está probado, pero el zoom de producción usa clonado SVG (seguro para D3). Si se adopta canvas en el futuro, debe usarse `renderForZoom`.
- AC-08 no certifica accesibilidad humana; lector de pantalla y participantes siguen pendientes y declarados.

## Consecuencias

**Positivas**
- Geometría de arcos/escalas estándar y determinista; menos código artesanal de arcos.
- A11y por segmento (`path` con `title`, `aria-label` y `tabindex`) y zoom SVG estable.
- Bundle pequeño, licencia ISC, vendor local y SBOM reproducible.

**Negativas**
- Nueva dependencia vendorizada y licencias que mantener.
- El layout de etiquetas sigue siendo propio; D3 no lo reemplaza.
- Migración acotada a gráficos de negocio; el grafo sigue custom.

## Alternativas rechazadas

- **Chart.js:** canvas, sin a11y por segmento ni zoom clonable; 72 KB gzip supera aceptación; requeriría fallback y re-render.
- **Frappe Charts:** sin señales accesibles, sin barra apilada de una serie y render más lento.
- **ECharts/uPlot:** fuera de presupuesto o de dominio (series temporales).
- **Mantener todo custom:** score 92.8, muy cerca, pero mantiene el coste artesanal y no estandariza escalas/arcos.

## Verificación

- `node --test tests/*.test.mjs` — suite del frontend, incluida la geometría y el fallback.
- E2E del workbench — zoom, móvil, teclado y gráficos.
- `node scripts/bakeoff-charts.mjs` — informe reproducible y capturas.
- CSP/offline: sin red en runtime, vendor local, sin `eval`/`Function`.
- Cross-BLP: revalidación de la evidencia afectada de BLP-001; los criterios humanos siguen pendientes.
- SBOM: `bakeoff/SBOM.json`; licencias en `src/v5/vendor/LICENSE.d3-*`.

## Reapertura

Reabrir si D3 presenta una vulnerabilidad crítica, cambia de licencia, el bundle supera el presupuesto, o el zoom/a11y se degrada. También si un gráfico de negocio nuevo no encaja en el contrato.
