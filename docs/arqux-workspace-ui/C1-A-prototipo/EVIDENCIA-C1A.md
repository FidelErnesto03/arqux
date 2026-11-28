# EVIDENCIA — C1-A Prototipo visual offline

- **Fecha:** 2026-11-28
- **SHA base:** `e11675dfe749c55c93a16261726982b2a3aecbe2` (artefactos C1-A en working tree)
- **Refs:** v0.31, ADR-002 Portal Único Multi-Harness, ADR-003, ADR-005, BLP-001/002.
- **Tipo:** prototipo offline, datos sintéticos, cero mutaciones, sin red runtime.

## Comandos ejecutados

| Comando | Resultado |
|---|---|
| `npm install --package-lock-only --ignore-scripts` | `audited 1 package`, `found 0 vulnerabilities` |
| `npm run build` | `build ok ... cycles=2 blps=3 scenarios=10` |
| `npm test` | **20/20 pass** |
| `npm run check:offline` | **PASS** files=18, sin red/CDN runtime |
| `npm run check:fixtures` | **PASS** files=7, synthetic=true, sin datos reales/secretos |
| `npm run check:render` | **PASS** files=16, sin HTML activo, eval ni javascript: |
| `npm run check:storage` | **PASS** files=16, sin persistencia ni telemetría |
| `npm run a11y` | **PASS** lang, title, skip link, live region, tabla, focus-visible, reduced-motion, teclado SVG, lista alternativa |
| `npm run bakeoff` | **PASS** métricas generadas en `BAKEOFF.md` |
| `npm run sbom` | **PASS** components=0, dependencies=0, license=MIT |
| `npm run smoke:demo` | **PASS** index 200, CSP (connect-src none, sin unsafe-*), nosniff, no-referrer, no-store, module 200, 404, traversal 404, sin owner.lock |

## Bake-off

Métricas crudas:

```json
{"nodes":7,"edges":6,"layout_ms":0.0116,"svg_model_ms":0.007,"canvas_model_ms":0.0029,"svg_bytes":3435,"canvas_bytes":2507,"svg_a11y_score":"5/5","canvas_a11y_score":"1/5"}
```

Decisión: **SVG** para C1-A por accesibilidad/semántica; **Canvas** como fallback. FPS de pan/zoom se valida en demo manual, no en headless. Ver `BAKEOFF.md` y `DECISION-MOTOR.md`.

## Escenarios WF-01..WF-10

Definidos en `fixtures/wf-scenarios.json`:

| ID | Escenario |
|---|---|
| WF-01 | Explorar workspace |
| WF-02 | Abrir ciclo |
| WF-03 | Abrir BLP |
| WF-04 | Revisar decisiones |
| WF-05 | Aprobar simulado |
| WF-06 | Denegar simulado |
| WF-07 | Ver evidencia |
| WF-08 | Navegar grafo por teclado |
| WF-09 | Usar lista alternativa |
| WF-10 | Previsualizar loop |

## Pendiente de demo manual

- Recorrido visual de WF-01..WF-10 en navegador.
- FPS/latencia de pan/zoom y percepción de fluidez.
- Checklist a11y manual (`A11Y-CHECKLIST.md`): contraste, zoom 200%, reflow 320px, reduced-motion.
- Verificar ausencia de violaciones CSP en la consola del navegador durante la demo.
- Aprobación del Arquitecto (AC-10).

## Límites

- No se ejecutó un navegador real en esta sesión; la evidencia automatizada es estructural/Node.
- No hay integración MCP, mutaciones, HMAC-required ni auth C1-B.
- No se escribió en `.arqux/` ni se creó `owner.lock`.
