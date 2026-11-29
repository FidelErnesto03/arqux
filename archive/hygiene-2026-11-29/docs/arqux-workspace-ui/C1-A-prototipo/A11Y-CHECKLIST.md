# Checklist a11y manual — C1-A

Verificación manual en la demo local (`npm run demo`) antes de la aprobación del Arquitecto.

- [ ] Navegación del grafo con Tab, flechas y Enter/Espacio.
- [ ] Foco visible en nodos y controles.
- [ ] Nombres/roles accesibles en nodos del grafo.
- [ ] Lista/tabla alternativa con la misma información que el grafo.
- [ ] Contraste 4.5:1 para texto normal y 3:1 para texto grande.
- [ ] Zoom 200% sin pérdida de contenido ni funcionalidad.
- [ ] Reflow a 320 CSS px sin scroll horizontal de contenido principal.
- [ ] `prefers-reduced-motion` respetado.
- [ ] Sin trampas de foco; orden de tabulación lógico.
- [ ] Formulario de loops con labels, errores anunciados y preview legible.
- [ ] Botones de decisión simulada claramente etiquetados como simulación.

> Esta checklist no certifica a11y por sí sola; se registra en `SECURITY-A11Y-REVIEW.md` tras la revisión de Heimdall y la demo del Arquitecto.
