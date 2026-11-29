# SECURITY & A11Y REVIEW — C1-A v0.31

- **Fecha:** 2026-11-28
- **Revisor:** Heimdall
- **Ejecutor:** Alfred
- **Scope:** `docs/internal/arqux-workspace-ui/C1-A-visual-v031/` (shell, snapshot, vistas, layout, renderers, scripts, capturas).
- **Refs:** v0.31, ADR-002, ADR-003, ADR-005, `REAL-WORKSPACE-MODEL.md`, BLP-004.
- **Veredicto:** **Aprobado para demo y aprobación del Arquitecto.** Sin hallazgos bloqueantes.

## Evidencia automatizada

| Control | Resultado |
|---|---|
| `npm test` | 18/18 pass |
| `npm run visual` | PASS 12 rutas |
| `npm run a11y` | PASS 11/11 estructural |
| `npm run check:offline` | PASS 9 files; sin red/CDN |
| `npm run check:render` | PASS 6 files; sin HTML activo/eval |
| `npm run check:storage` | PASS 6 files; sin persistencia/telemetría |
| `npm run check:fixtures` | PASS; 24 proyectos, 8 casos de deriva, sin paths/secretos |
| `npm run smoke:demo` | PASS; loopback efímero, CSP, headers, traversal, sin owner.lock |
| `npm run captures` | 148 PNG; 5 viewports × 2 temas + estados |
| `npm run bakeoff` | 20/60/200 sin solapamientos; p95 ≤ 0.272 ms layout |

## Hallazgos y disposición

| ID | Severidad | Hallazgo | Disposición |
|---|---|---|---|
| H-01 | Alta | El renderer SVG usaba `stroke="var(--amber-700)"` inline para atención/missing; los atributos de presentación SVG no aplican CSS vars de forma fiable. | Eliminado el inline; clases `status-attention/blocked/missing` + CSS. |
| H-02 | Alta | Un `decodeURIComponent` sin try/catch podía tumbar el servidor de demo con URL malformada. | Try/catch con `400 bad request`; verificado. |
| M-01 | Media | A11y manual y FPS no medidos en headless. | Declarado pendiente de demo; `EVIDENCIA.md` y `A11Y-CHECKLIST` lo explicitan. |
| M-02 | Media | Nombres de proyecto reales en el snapshot. | Etiquetas locales autorizadas; sin paths, secretos ni datos productivos nuevos. |
| M-03 | Media | Canvas no es interactivo por teclado. | Lista accesible obligatoria y nota en el canvas; SVG es el renderer por defecto. |
| M-04 | Baja | `frame-ancestors` en meta CSP no se aplica; el header del servidor sí. | Header del demo lo aplica; límite documentado. |
| M-05 | Baja | `captures.mjs` usa Chrome `--no-sandbox`. | Herramienta de build local, no runtime; no se distribuye. |

## Pendiente de demo manual

- WF-01..WF-10 con el Arquitecto.
- Contraste 4.5:1/3:1, zoom 200%, reflow 320px, reduced-motion y lector.
- FPS de pan/zoom.
- Consola sin violaciones CSP.
- Prueba UX 5+10 o pendiente declarado.
- Aprobación del Arquitecto (AC-20).

## Condiciones

- Sin MCP real, mutaciones, HMAC-required ni C1-B.
- Sin datos productivos nuevos ni escritura en `.arqux/`.
- Demo solo `127.0.0.1` efímero; no es el portal ArqUX.
- Gates HRV-01..04 de BLP-002 siguen activos para C1-B/C3.

## Veredicto

El prototipo cumple las restricciones de seguridad y a11y automatizables para C1-A, con deriva y parcialidad visibles. **No hay hallazgos bloqueantes.** Queda listo para la demo y aprobación del Arquitecto.
