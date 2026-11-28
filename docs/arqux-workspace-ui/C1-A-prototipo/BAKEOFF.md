# BAKEOFF — Motor gráfico C1-A

- **Fecha:** 2026-11-28
- **Datos:** sintéticos (`fixtures/`), 7 nodos, 6 aristas.
- **Método:** microbenchmark Node sobre el modelo de layout/render; FPS de pan/zoom **no medido en headless** y se difiere a la demo manual.

## Resultados

| Criterio | SVG | Canvas |
|---|---|---|
| A11y / teclado / ARIA | 5/5 | 1/5 |
| Navegación por teclado | Sí, nodos enfocables | No; requiere lista alternativa |
| Nombres/roles accesibles | Sí, por nodo | No |
| CSP estricta / sin eval | Pass | Pass |
| Dependencias | 0 | 0 |
| Bundle del renderer | 3435 B | 2507 B |
| Layout (ms) | 0.0116 | 0.0116 |
| Modelo de render (ms) | 0.007 | 0.0029 |
| Licencia | MIT | MIT |
| FPS pan/zoom | No medido en headless | No medido en headless |

## Lectura

- **SVG** gana en accesibilidad y semántica: cada nodo es un elemento del DOM con foco, rol y nombre accesible. Es la opción defendible para la superficie humana.
- **Canvas** puede ser más rápido en grafos grandes, pero no ofrece navegación por teclado ni semántica por nodo; depende de la lista alternativa.
- Ambos cumplen CSP estricta y cero dependencias.
- El FPS real de pan/zoom queda pendiente de la demo manual; si SVG no alcanza el objetivo, Canvas queda como fallback con lista accesible obligatoria.

## Evidencia reproducible

```bash
npm run bakeoff
```

Métricas crudas: `{"nodes":7,"edges":6,"layout_ms":0.0116,"svg_model_ms":0.007,"canvas_model_ms":0.0029,"svg_bytes":3435,"canvas_bytes":2507,"svg_a11y_score":"5/5","canvas_a11y_score":"1/5"}`
