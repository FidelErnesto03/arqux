# SECURITY & A11Y REVIEW — C1-A Prototipo offline

- **Fecha:** 2026-11-28
- **Revisor:** Heimdall
- **Ejecutor:** Alfred
- **Scope:** `docs/arqux-workspace-ui/C1-A-prototipo/` (prototipo, fixtures, scripts, tests, evidencia).
- **Refs:** v0.31, ADR-002 Portal Único Multi-Harness, ADR-003, ADR-005, BLP-003.
- **Veredicto:** **Aprobado para demo y aprobación del Arquitecto.** Sin hallazgos bloqueantes.

## Evidencia automatizada

| Control | Resultado |
|---|---|
| `npm test` | 20/20 pass |
| `npm run check:offline` | PASS files=18; sin red/CDN runtime |
| `npm run check:fixtures` | PASS files=7; synthetic=true, sin datos reales/secretos |
| `npm run check:render` | PASS files=16; sin HTML activo, eval ni javascript: |
| `npm run check:storage` | PASS files=16; sin persistencia ni telemetría |
| `npm run a11y` | PASS lang, title, skip link, live region, tabla, focus-visible, reduced-motion, teclado SVG, lista alternativa |
| `npm run smoke:demo` | PASS index 200, CSP (`connect-src 'none'`, sin unsafe-*), nosniff, no-referrer, no-store, module 200, 404, traversal 404, sin owner.lock |
| `npm run bakeoff` | PASS; SVG 5/5 a11y vs Canvas 1/5; FPS manual pendiente |
| `npm run sbom` | PASS; 0 components, 0 dependencies, MIT |

## Hallazgos y disposición

| ID | Severidad | Hallazgo | Disposición |
|---|---|---|---|
| H-01 | Alta | `.graph-node:focus { outline: none; }` eliminaba el indicador nativo de foco; dependía solo del stroke del rect. | Eliminado `outline: none`; se conserva el stroke de foco del rect y el outline nativo. |
| H-02 | Alta | `decodeURIComponent` sin try/catch en `demo.mjs`: una URL malformada podía tumbar el servidor de demo. | Try/catch con respuesta `400 bad request`. |
| M-01 | Media | `check:offline` omitía cualquier línea con `w3.org`, demasiado amplio. | Ahora solo omite el namespace exacto `http://www.w3.org/2000/svg`. |
| M-02 | Media | La evidencia no verificaba que la CSP careciera de `unsafe-inline`/`unsafe-eval`. | `check:offline` valida `index.html`; `smoke:demo` valida header CSP sin unsafe-* y con `connect-src 'none'`. |
| M-03 | Media | `SECURITY-A11Y-REVIEW.md` no existía al cerrar la implementación. | Este documento. |
| L-01 | Baja | FPS y a11y manual no medidos en headless. | Documentado como pendiente de demo; `A11Y-CHECKLIST.md` y `EVIDENCIA-C1A.md` lo declaran. |
| L-02 | Baja | `frame-ancestors` en meta CSP no se aplica; el header del servidor sí. | Header del demo lo aplica; documentado como límite de `file://`. |

## Pendiente de demo manual (Arquitecto)

- Recorrido WF-01..WF-10 en navegador.
- FPS/latencia de pan/zoom.
- Checklist a11y manual: contraste 4.5:1/3:1, zoom 200%, reflow 320px, reduced-motion.
- Consola del navegador sin violaciones CSP.
- Aprobación del Arquitecto (AC-10).

## Condiciones

- Sin mutaciones, dispatcher real, HMAC-required ni auth C1-B.
- Sin datos productivos, secretos ni escritura en `.arqux/`.
- Demo solo `127.0.0.1` efímero; no es el portal ArqUX, no toca `owner.lock`.
- Gates HRV-01..04 de BLP-002 permanecen activos para C1-B/C3.

## Veredicto

El prototipo cumple las restricciones de seguridad y a11y automatizables para C1-A. **No hay hallazgos bloqueantes.** Queda listo para la demo del Arquitecto; AC-07 (manual) y AC-10 (aprobación) se completan en esa instancia.
