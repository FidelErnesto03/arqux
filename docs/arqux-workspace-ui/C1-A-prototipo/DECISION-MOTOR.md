# Decisión de motor — C1-A

- **Selección:** **SVG** (RendererAdapter `svg`).
- **Fallback:** **Canvas** (`canvas`), solo si la demo manual muestra que SVG no alcanza el objetivo de pan/zoom.
- **Fecha:** 2026-11-28

## Motivos

1. **A11y:** SVG permite foco, rol, nombre accesible y navegación por teclado por nodo; Canvas no.
2. **CSP/supply chain:** ambos renderers son propios, sin dependencias, sin eval y sin CDN.
3. **Sustituibilidad:** el RendererAdapter permite cambiar de motor sin tocar view models/DTOs.
4. **Evidencia:** ver `BAKEOFF.md`; el FPS de pan/zoom se valida en la demo manual, no en headless.

## Límites

- No se selecciona un motor de terceros en C1-A; la comparación es SVG vs Canvas propios.
- El FPS real y la percepción de fluidez requieren demo con navegador y hardware de referencia.
- Si el bake-off manual falla, se activa el fallback Canvas + lista accesible, sin cambiar el contrato de datos.

## Reversión

`swapRenderer(container, graph, 'canvas')` o el selector de motor de la demo. No hay migración de datos ni estado persistido.
