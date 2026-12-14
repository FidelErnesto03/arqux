---
doc_type: explanation
status: informative
version: 1.0.0.post1
verified: 2026-11-23
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Explicación · Informativo · ArqUX 1.0.0</sub></p>
<!-- /DOC-BRAND -->

# Aliases y solapamientos de handlers (ADR)

Decisión sobre los pares de handlers que se solapan o son alias. Verificado por `tests/test_guide_coverage.py` y la GDE `pares_handlers` (`handler.how_to(intent='pares')`).

## Alias verdaderos (mismo handler)

| Par | Canónico | El otro es |
|---|---|---|
| `protocol.adopt` / `protocol.onboard` | `protocol.adopt` | alias literal (misma función); `onboard` se mantiene por compatibilidad w06 |

## Pares distintos (mismo verbo, alcance diferente)

Estos NO son alias: confundirlos produce lecturas incompletas.

| Par | Distinción |
|---|---|
| `session.context.get` / `session.status` | `context.get` lee el PUNTERO de contexto vigente (proyecto/scope/BLP + header); `session.status` lee metadatos de una SESION (por `session_ref`). Puntero ≠ sesión. |
| `project.status` / `workspace.status` | `project.status` opera sobre UN proyecto (ciclos, tareas, agentes); `workspace.status` sobre el contenedor (proyectos, governor, skills). |
| `evidence.list` / `evidence.read` | `list` es consulta paginada con filtros (task_id, cycle, since); `read` devuelve UN evento por id. `list` para línea de tiempo, `read` para el detalle citable. |
| `task.list` / `task.read` | `list` enumera tareas (filtros por ciclo/estado/assignee); `read` devuelve el artefacto completo (CORTEX o HCORTEX). |
| `blueprint.read` / `blueprint.list` | `read` el BLP completo; `list` la página de BLPs con filtros. |
| `blueprint.create` / `blueprint.synthesize` | `create` crea un BLP draft desde `BLP_TEMPLATE.md`; `synthesize` crea-o-encuentra y devuelve la SIGUIENTE sección pendiente (modo guía, escritura por `blueprint.update`). Para escribir secciones usar synthesize+update, nunca create+edit a mano. |

## Regla de uso

1. Si existe alias documentado aquí, usar el canónico en artefactos nuevos.
2. Los pares list/read siguen la misma convención en TODOS los módulos: `list` consulta, `read` recupera uno.
3. Un alias no documentado aquí es un defecto: reportarlo con `issue.create`.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0 · verificado 2026-11-23 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
