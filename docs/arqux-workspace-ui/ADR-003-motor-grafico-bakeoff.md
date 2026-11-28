# ADR-003 — Selección de Motor Gráfico (Bake-off)

- **Estado:** Propuesto (C0, BLP-002) — criterios definidos, selección diferida
- **Revisión:** 2026-11-27 — Heimdall HMV-01..09; ver `BLP-002-cobertura/REVISION-HEIMDALL.md`.
- **Fecha:** 2026-11-27
- **SHA base:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Referencias normativas:** v0.31 §0, §4.1-4.5, §8.5-§8.20, §9.8-§9.9, §11, §12 C1-A, §13; ADR-002 (portal único no cambia por motor); BLP-001; Heimdall H-09.

## Contexto
v0.31 exige UI visual-first, graph-driven, Freeplane-inspired, con renderer sustituible. El motor visual no es fuente de verdad. Se requiere selección basada en evidencia, no capturas.

## Decisión
No seleccionar motor definitivo en C0. Definir criterios obligatorios y bake-off en C1-A antes de integración real.

### Criterios obligatorios (gates)
| Criterio | Requisito |
|---|---|
| Seguridad/CSP | Compatible con CSP estricta; sin `unsafe-eval`; sin dependencias CDN runtime; assets empaquetados |
| A11y | Navegación teclado, foco visible, nombres accesibles, compatibilidad ARIA/WCAG 2.2 AA objetivo |
| Rendimiento | Maneja fixture visual-03 y grafos objetivo con pan/zoom/plegado fluido; layout incremental |
| Licencia/SBOM | Licencia compatible; SBOM/lockfile; sin copyleft inesperado en distribución |
| Sustituibilidad | RendererAdapter/LayoutEngine desacoplables; estado visual separado de dominio |
| Interacción | Foco, selección, pan, zoom semántico, plegado local, estabilidad espacial, edges/crosslinks |
| Integración | Ejecuta en navegador local offline; no requiere daemon/servidor extra |
| Seguridad de contenido | Render texto seguro; SVG/labels no ejecutan HTML activo; sin `javascript:` |

### Candidatos a evaluar (no exhaustivo)
- Cytoscape.js / ecosistema (grafos, extensiones; validar CSP/bundle).
- Elk.js/dagre para layout + renderer propio SVG/Canvas.
- Vis-network / sigma.js / otros: solo si pasan gates.

### Proceso bake-off
1. Fixture sintético visual-03 + escenarios WF-01..WF-10.
2. Prototipo offline con RendererAdapter.
3. Medir: FPS/latencia interacción, memoria, a11y teclado, cumplimiento CSP, tamaño bundle, licencia.
4. ADR de selección con evidencia y aprobación Arquitecto.

### Requisitos de supply chain build-time (HMV-09)

- Versiones pinneadas + lockfile; instalación reproducible.
- SBOM generado en build/CI y archivado con el artefacto.
- Escaneo CVE de dependencias y del bundle; política de actualización/parcheo.
- Prohibidos scripts remotos post-build, CDNs y descargas en runtime.
- Firma/checksum de artefactos cuando esté disponible.

## Alternativas consideradas
- **Elegir ahora por popularidad/capturas:** rechazado.
- **Canvas propio desde cero:** alto costo/riesgo; solo si bake-off falla.

## Consecuencias
- Positivas: decisión defendible, menor lock-in, seguridad/a11y desde inicio.
- Negativas: retrasa selección definitiva a C1-A.

## Riesgos residuales
- Ningún candidato cumple todos los gates sin adaptación.
- Layout de grafos grandes requiere degradación controlada.

## Verificación
- AC-04, VF-AC, C1-A gate v0.31 §12.

## Condiciones de reapertura
- Vulnerabilidad crítica o incompatibilidad de licencia en motor seleccionado.
