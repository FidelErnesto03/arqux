# Inventario y línea base — gráficos de negocio (BLP-002)

Fecha: 2026-11-30 · Workbench V6 · `docs/internal/arqux-workspace-ui/C1-A-visual-v031`.

## Gráficos existentes

| Gráfico | Implementación previa | Consumidores |
|---|---|---|
| Dona | `donut()` en `src/v5/app.mjs`: círculos SVG con `stroke-dasharray`, etiquetas y líderes propios | `donutCard` en Inicio, proyecto, ciclo, blueprint y ajustes |
| Distribución apilada | `dist()`: barra HTML de segmentos y leyenda | Inicio, fuentes, comparador, detalle |
| Barras horizontales | `hbars()`: filas con ancho proporcional | Inicio (atención) |
| Ciclotrack | HTML de botones por ciclo | Detalle de proyecto/ciclo |
| Grafo relacional | `relations()` + layout propio | Detalle de entidad |

## Línea base

- Suite JS: **59 tests** antes de la migración; **63** tras añadir geometría, adapter y rollback.
- Suite Python: 3372 tests (2 omitidos por `faster_whisper`).
- E2E: `browser-v6-audit.py`, `browser-recovery.py`; cuatro fallas legacy por selectores `.metric` eliminados en UX-v4, preexistentes en HEAD.
- CSP: `script-src 'self'`; portal local sin red en runtime.
- Sin dependencias de gráficos en producción antes de la decisión.

## Contrato nuevo

- `src/v5/charts.mjs`: `donutGeometry`, `stackedWidths`, `barWidths`, `accessibleTable`, `d3Adapter`, `ENGINE`.
- Vendor: `src/v5/vendor/d3-global.js` (D3 modular IIFE), licencias `LICENSE.d3-shape` y `LICENSE.d3-scale`.
- Selección por defecto D3; rollback de runtime con `?engine=custom` (sin datos ni gobernanza).
- Grafo relacional y ciclotrack permanecen custom.
