# Índice — ArqUX Workspace UI (documentación interna)

> Documentación de diseño/decisión **interna** del Workspace UI. No pertenece a la biblioteca pública (`docs/es`/`docs/en`). Índice creado en BLP-010 (higiene) para resolver la descubribilidad de documentos vigentes que estaban huérfanos.

## Documento maestro vigente
- `../ArqUX_Workspace_UI_Diseno_v0.31_Especificacion_Maestra.md` — especificación maestra **v0.4 (2026-12-04)**: directiva workbench UX-v4/V6 como gramática vigente; canvas/Freeplane marcados como históricos; §17 anexo de brechas vigentes (G-01–G-14).

## Decisiones de arquitectura (ADR)
- [ADR-001](ADR-001-ui-embebida-single-owner.md) — UI embebida single-owner.
- [ADR-002](ADR-002-identidad-humana-so-hmac.md) — identidad humana SO + HMAC.
- [ADR-003](ADR-003-motor-grafico-bakeoff.md) — motor gráfico (bake-off).
- [ADR-004](ADR-004-concurrencia-revision.md) — concurrencia/revisión.
- [ADR-005](ADR-005-dispatcher-allowlist-dto.md) — dispatcher allowlist/DTO.
- [ADR-006](ADR-006-motor-graficos-negocio.md) — motor de gráficos de negocio (D3 modular; ADR-003 sigue siendo grafos).
- `../ArqUX_ADR_002_Portal_Unico_Multi_Harness.md` — portal único multi-harness.

## Declaraciones de intención (futuras versiones)
- [DECLARACION-INTENCION-WIDGETS-POR-NIVEL.md](DECLARACION-INTENCION-WIDGETS-POR-NIVEL.md) — widgets organizables por nivel con layout persistente y registro extensible (nuevos handlers/widgets). **Documento de intención; no implementado ni aprobado para ejecución.**

## Análisis y modelo
- [REAL-WORKSPACE-MODEL.md](REAL-WORKSPACE-MODEL.md) — modelo del workspace real.
- [THREAT-MODEL-STRIDE-local.md](THREAT-MODEL-STRIDE-local.md) — threat model STRIDE local.
- [UX-REFERENCE-ANALYSIS.md](UX-REFERENCE-ANALYSIS.md) / [UX-REFERENCE-ANALYSIS-2.md](UX-REFERENCE-ANALYSIS-2.md) — análisis de referencias UX.

## Implementación
- `docs/internal/arqux-workspace-ui/C1-A-visual-v031/` — **workbench V6 activo** (src, tests, dist, CAPTURES). Versión actual servida por `serve_ui` en `127.0.0.1:43100`. (movido a `docs/internal/` por política interna; ver T-001 remediación).
- `V6-audit/` — paquete de auditoría humana UX (informe, patch, overlay, validación) + `CIERRE-V6.md`.
- `hygiene/` — esta higiene: `INVENTARIO.md`, `REGLAS.md`.

## Histórico (archivado — `archive/hygiene-2026-11-29/`)
- `C1-A-prototipo/` — prototipo offline V4 (reemplazado por V6).
- `BLP-{001..004}-cobertura/` — cobertura por-BLP de ciclos cerrados.
- Spec v0.3, `UX_Prototype_v4`, snapshot HTML C1-A, zips de parcheo, logs de validación.
