# Certificación Heimdall — BLP-002

Fecha: 2026-11-30 · Auditor: Heimdall · Ejecutor: Alfred · Ciclo: CYCLE-19.

## Veredicto

**Certificado con reservas no bloqueantes.** La migración a D3 modular cumple los gates y la evidencia es reproducible; las reservas son de documentación y de alcance de la validación humana, no de corrección funcional.

## Verificado por Heimdall

- `node --test tests/*.test.mjs`: **63 pass / 0 fail**.
- `uv run pytest -q`: **3372 pass / 2 skip** (`faster_whisper`).
- E2E `browser-v6-audit.py`: PASS F01, F09, T2.4, T3.1, zoom charts, zoom types, T3.2 keyboard; 4 fallas legacy `.metric` preexistentes; sin errores JS.
- E2E de rollback con `?engine=custom`: `MODE custom`, 9 paths, 0 errores; captura `D3-ROLLBACK-1440.png`.
- Hash del SBOM: `d3-global.js` y `charts.mjs` coinciden con los archivos actuales.
- CSP/offline: vendor local, sin `eval`/`Function`/CDN; `script-src 'self'`.
- Producción: 19,489 B gzip; presupuesto de aceptación 60 KB.
- ADR-006, README, INDICE, SBOM y validación presentes; docs contract/consistency 16 tests PASS.

## Reservas

1. **Sensibilidad del bake-off.** El baseline custom del harness es una implementación SVG representativa, no el código legado exacto; el margen D3 93.9 vs custom 92.8 depende de los scores de mantenimiento. La decisión se sostiene por gates + estandarización, y custom queda como rollback. Documentado en ADR-006.
2. **renderForZoom no cableado en producción.** El adaptador lo implementa y los tests lo cubren, pero el zoom actual usa clonado SVG, seguro para D3. Si se adopta canvas en el futuro, debe usarse `renderForZoom`.
3. **Validación humana pendiente.** Lector de pantalla y participantes siguen pendientes; AC-08 no certifica a11y humana y AC-13 mantiene la deuda de BLP-001 declarada.
4. **T-4.4** se cierra con esta certificación; no cubre AC-08/AC-11 humanos.

## Condiciones

- Mantener ADR-006 con estas reservas y el fallback `?engine=custom`.
- No declarar validación humana hasta ejecutarla.
- Reabrir la decisión si D3 cambia de licencia, supera el presupuesto o degrada zoom/a11y.
