# Bake-off de gráficos — BLP-002

Generado: 2026-11-30T00:50:06.609Z · Chromium local · viewport 1000x900

| Candidato | Versión | Licencia | KB gzip | Render ms | A11y (señales) | Zoom | Dona | Apilada | Barras | Gates | Score |
|---|---|---|---:|---:|---:|---|---|---|---|---|---:|
| D3 modular | d3-shape 3.2.1 + d3-scale 4.0.2 | ISC | 17.1 | 4 | 57 | svg 6/6 | sí | sí | sí | todos | 93.9 |
| Custom SVG | local | Apache-2.0 | 0.0 | 1 | 45 | svg 6/6 | sí | sí | sí | todos | 92.8 |
| Frappe Charts | 2.3.0 | MIT | 28.5 | 48.2 | 0 | svg 12/12 | sí | no | sí | a11y, capabilities | 34.2 |
| Chart.js | 4.6.2 | MIT | 70.4 | 99.9 | 0 | canvas 17274/2786 | sí | no | sí | acceptedSize, a11y, zoom, capabilities | 29 |

## Gates

- CSP: sin eval, Function ni unsafe-eval en el vendor.
- Licencia: MIT/ISC/Apache-2.0.
- Tamaño: candidato <= 100 KB gzip; aceptación <= 60 KB gzip.
- A11y: al menos 6 señales accesibles (aria, title, focus, tabla).
- Zoom: SVG clonado conserva nodos; canvas debe conservar bitmap (Chart.js falla).
- Capacidades: dona + distribución apilada + barras.


## Lectura

- Custom: pasa gates, score 92.8.

- D3 modular: pasa gates, score 93.9.

- Frappe: revisar gates, score 34.2.

- Chart.js: revisar gates, score 29.


Las capturas están en `bakeoff/screens/`. El JSON completo es la fuente de verdad.
