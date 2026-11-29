# A11Y CHECKLIST — C1-A v0.31

- **Fecha:** 2026-11-28
- **Automatizado:** `A11Y-CONTRAST.md`, `P0-AUDIT.md`, `npm run a11y`.

## Verificado automáticamente

- [x] Contraste WCAG 15/15 pares (4.5:1 texto normal).
- [x] Nombres accesibles: 0 botones/enlaces sin nombre en AX.
- [x] Navegación por teclado en grafo y controles.
- [x] Foco visible (`:focus-visible` + stroke en nodos).
- [x] Lista/tabla alternativa sincronizada.
- [x] `prefers-reduced-motion` en CSS.
- [x] Responsive 1440/1024/768/390/320 sin scroll horizontal de página.
- [x] IBM Plex local con licencia OFL.

## Verificación manual pendiente

- [ ] Lector de pantalla real (NVDA/VoiceOver/Orca) en Inicio, Proyectos, Ciclo, BLP, Intervención, Gobierno.
- [ ] Zoom 200% sin pérdida de contenido ni funcionalidad.
- [ ] Reflow a 320 CSS px: lectura y controles utilizables.
- [ ] Reduced-motion con preferencia real del SO.
- [ ] Área interactiva 44×44 px en todos los controles táctiles.
- [ ] Contraste sobre capturas renderizadas, no solo tokens.
- [ ] Formulario de loops: labels, errores anunciados y preview legible con lector.

> Esta checklist no se marca completa hasta la demo manual del Arquitecto. Un PASS automatizado no sustituye la verificación con tecnología asistiva.
