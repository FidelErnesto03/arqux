# Decisión de motor — C1-A v0.31

- **Selección:** SVG/DOM nativo con layout determinista propio.
- **Alternativa:** Canvas, disponible vía RendererAdapter.
- **Motivo:** accesibilidad por nodo, teclado, plegado y estabilidad; sin dependencias ni CDN.
- **Límite:** FPS de pan/zoom pendiente de demo manual.
- **Reversión:** cambiar `state.renderer` a `canvas`; no cambia el modelo de datos.
