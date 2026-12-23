---
doc_type: explanation
status: informative
version: 1.0.2
verified: 2026-12-23
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Explicación · Informativo · ArqUX 1.0.2</sub></p>
<!-- /DOC-BRAND -->

# Coordinación en el portal y retención de sesiones

La vista **Coordinación** expone el estado de COORDINATION-CORTEX 1.0 (sesiones
compartidas, asignaciones, RUN/leases, ROOM y adaptadores) sin duplicar la lógica
de negocio: lee `indicators.coordination` y listados de handlers, y ejecuta acciones
gobernadas por `POST /api/coordination_action` con allowlist cerrada.

## Seguridad y refresco

- GET sólo lectura; POST same-site con token, Origin/Referer y `Sec-Fetch-Site`;
  actor y rol se resuelven server-side, nunca desde el payload.
- El endpoint filtra sólo parámetros permitidos por el schema del handler, valida
  IDs y escapa todos los campos de usuario contra XSS; los errores se sanitizan y
  no exponen rutas internas, stacktraces ni secretos.
- El refresco natural conserva scroll, foco, edición y diálogos; los archivos
  volátiles quedan fuera de `/api/rev` para evitar bucles.
- El auditor/read-only puede leer pero cualquier acción mutante devuelve
  `ROLE_READ_ONLY`.

## Indicadores de atención

`indicators.coordination` es read-only y reporta: asignaciones `requested/open/active/blocked`;
RUNs `stale/lost` o `active` con lease vencido; ROOMs abiertas en modo `mediated`
sin `mediator`; adaptadores `restricted`; y conteos de assignments/runs/rooms/adapters/sesiones shared.

## Retención y archivo de sesiones

`session.retention` (preview por defecto) selecciona únicamente SES `closed` por
antigüedad o `session_refs`. Antes de aplicar comprueba referencias de coordinación
no terminales (`SESSION_HAS_COORDINATION_REFS`). El `confirm_hash` es determinista
sobre revisión/hash de SESSIONS, selección y ruta destino; apply exige autorización
governor/Arquitecto y confirmación, crea copia histórica única con backup, actualiza
el índice/high-water y elimina sólo la SES del brain.

El timelog permanece intacto y resoluble; `next_session_id` nunca reutiliza IDs
archivados; `session.status` de una SES archivada responde read-only `archived=true`
y `session.resume` devuelve `SESSION_ARCHIVED`. No existe poda automática ni job de
retención.

## Errores canónicos

`SESSION_RETENTION_PREVIEW_REQUIRED`, `SESSION_RETENTION_CONFIRM_MISMATCH`,
`SESSION_NOT_CLOSED`, `SESSION_NOT_FOUND`, `SESSION_ARCHIVED`,
`SESSION_HAS_COORDINATION_REFS`, `SESSION_RETENTION_UNSAFE_PATH`, `NOT_AUTHORIZED`,
`ROLE_READ_ONLY`, `INVALID_ACTION`, `INVALID_ARGS`.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.2 · Coordinación UI y retención · verificado 2026-12-23 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
