# Validación del bake-off y migración — BLP-002

Fecha: 2026-11-30. Evidencia primaria: `BAKEOFF-CHARTS.json` y `BAKEOFF-CHARTS.md`.

## Bake-off

Comando: `node scripts/bakeoff-charts.mjs` desde el workbench. Resultado: 4 candidatos, 0 errores de página.

| Candidato | gzip | Render | A11y señales | Zoom | Gates |
|---|---:|---:|---:|---|---|
| D3 modular | 17,529 B | 4.0 ms | 57 | SVG 6/6 | todos |
| Custom SVG | 0 B | 1.0 ms | 45 | SVG 6/6 | todos |
| Frappe Charts | 29,203 B | 48.2 ms | 0 | SVG 12/12 | a11y, capacidades |
| Chart.js | 72,074 B | 99.9 ms | 0 | canvas 17,274/2,786 | tamaño aceptado, a11y, zoom, capacidades |

ECharts 6.0.0: 1.1 MB min / 363 KB gzip, rechazado por presupuesto. uPlot 1.6.32: 51 KB / 22 KB gzip, rechazado por dominio (series temporales).

## Migración

- `donut()` usa `donutGeometry` (D3 pie/arc) conservando etiquetas y líderes.
- `dist()` usa `stackedWidths`; `hbars()` usa `barWidths`.
- `charts.mjs` expone `d3Adapter` con `mount/update/destroy/accessibleTable/renderForZoom`.
- Grafo y ciclotrack permanecen custom.
- Producción: `d3-global.js` 17,668 B gzip + `charts.mjs` 1,821 B gzip = 19,489 B gzip; vendor regenerable con `npm run build:charts-vendor`.

## Pruebas

- `node --test tests/*.test.mjs`: **63 pass / 0 fail**, incluidos geometría, adapter, tabla accesible y rollback.
- E2E `browser-v6-audit.py`: PASS F01, F09, T2.4, T3.1, zoom charts, zoom types, T3.2 keyboard; 4 fallas legacy preexistentes; sin errores JS.
- `browser-recovery.py`: PASS ausencia, refresh, 503/401/403.
- A11y automatizada: `path` con `title`, `aria-label` y `tabindex`; tabla accesible en el contrato. Lector de pantalla/participantes sigue pendiente y no se certifica.
- CSP/offline: vendor local, sin `eval`/`Function`, sin CDN; `script-src 'self'`.
- Rollback: `?engine=custom` verificado en navegador (`MODE custom`, 9 paths, 0 errores) y por test unitario; no cambia datos ni gobernanza. Captura `D3-ROLLBACK-1440.png`.
- Certificación Heimdall: `bakeoff/CERTIFICACION-HEIMDALL.md`, con reservas no bloqueantes.
- Cross-BLP: E2E de BLP-001 reejecutado; AC-08/AC-11 humanos siguen pendientes.

## Capturas

- `EVIDENCIA-CYCLE19/D3-HOME-1440.png`, `D3-ZOOM-1440.png`.
- `bakeoff/screens/{custom,d3,frappe,chartjs}.png`.
