# ArqUX Workspace UI — Prototipo C1-A

Prototipo **offline y no mutante** para validar la superficie humana de supervisión/aprobación/verificación, el bake-off de motor gráfico y loops definibles sin CORTEX.

## Restricciones

- Datos 100% sintéticos (`fixtures/*.json`, `synthetic: true`).
- Sin backend de aplicación, sin dispatcher MCP, sin mutaciones, sin HMAC-required, sin auth C1-B.
- Sin red en runtime: sin `fetch`, XHR, WebSocket, CDN ni telemetría.
- Sin persistencia: sin `localStorage`, `sessionStorage`, cookies, IndexedDB ni service worker.
- Demo solo en `127.0.0.1` efímero; no es el portal ArqUX, no toca `owner.lock`.

## Uso

```bash
npm ci
npm run build
npm run test
npm run a11y
npm run check:offline
npm run check:fixtures
npm run check:render
npm run check:storage
npm run bakeoff
npm run sbom
npm run demo
```

`npm run demo` construye `dist/` y sirve el prototipo en `http://127.0.0.1:<puerto-efímero>/`.

## Estructura

- `fixtures/`: datos sintéticos y escenarios WF-01..WF-10.
- `src/dto.mjs`: validación y adaptación de fixtures.
- `src/layout.mjs`: layout determinista del grafo.
- `src/renderers/`: RendererAdapter + implementaciones SVG y Canvas.
- `src/a11y/`: lista/tabla alternativa.
- `src/security/`: sanitización de texto/URLs.
- `src/views/`: mapa, ciclo/BLP, decisiones simuladas, evidencia, loops.
- `src/demo/`: banner de demo.
- `scripts/`: build, demo, checks, bake-off, SBOM.
- `tests/`: pruebas unitarias con `node:test`.
- `dist/`: bundle estático generado (no editar a mano).

## Evidencia

- `EVIDENCIA-C1A.md`: comandos y resultados.
- `BAKEOFF.md`: comparación SVG vs Canvas.
- `DECISION-MOTOR.md`: recomendación y límites.
- `SECURITY-A11Y-REVIEW.md`: revisión de Heimdall registrada por Alfred.
- `SBOM.json`: inventario de dependencias (0 dependencias).
