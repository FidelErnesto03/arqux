# BLP-001 — Discrepancias y Hallazgos C0

- **SHA:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Spec:** `docs/ArqUX_Workspace_UI_Diseno_v0.3_Especificacion_Maestra.md`

> **Referencia normativa vigente (actualizada 2026-11-27):** `docs/ArqUX_Workspace_UI_Diseno_v0.31_Especificacion_Maestra.md` + `docs/ArqUX_ADR_002_Portal_Unico_Multi_Harness.md`. v0.3 se conserva como base histórica.

## D-01 Conteo de handlers
- `handler.list(FULL)`: 116 handlers, 18 dominios.
- `HANDLERS.md`: declara 116 handlers, 18 dominios (OK).
- `PERMISSIONS.md`: tabla generada con 116 handlers (OK).
- `ARCHITECTURE.md`: declara 18 módulos y conteos por dominio que suman 116 (OK). Checkpoint previo mencionaba 115 en ARCHITECTURE.md; verificación actual no confirma tal discrepancia en el archivo actual; se registra como observación de checkpoint obsoleto.

## D-02 Descripción `cortex.migrate`
- `handler.list`/registry: incluye `reseccionar|resigilar|legacy_task|add-dialect`.
- `HANDLERS.md` (línea ~763 en grep): menciona solo `reseccionar|resigilar`. **Discrepancia documental**; la autoridad es el registro vivo/código.

## D-03 `blueprint.frontmatter.update` clasificado como lectura en PERMISSIONS
- PERMISSIONS.md marca `blueprint.frontmatter.update` como AUDITOR/lectura. Su nombre y descripción implican mutación de frontmatter. **Requiere verificación de comportamiento real** antes de exponer en UI; clasificado como riesgo medio en matriz.

## D-04 Handlers condicionalmente mutantes
- PERMISSIONS.md identifica condicionales: `cortex.file.validate(fix)`, `cortex.gc(force)`, `cortex.learn.elevate(apply)`, `cortex.migrate` (sin flag, muta siempre; dry_run/preview permiten lectura), `cortex.patch` (sin flag), `cortex.restore_backup(force)`, `identity.elevate(apply)`, `session.pulse.gc` (sin flag), `skill.edit(content)`, `skill.evolve(apply)`, `timelog.project(action!=preview)`, `timelog.purge(!preview)`. Estos NO deben exponerse como lectura simple en UI.

## D-05 HMAC requerido
- `blueprint.re_delegate`, `evidence.record`, `identity.record` requieren HMAC. La UI humana no puede suplantar esta atribución sin estrategia explícita (ADR-002 + modelo de credencial humana).
- **Resolución Arquitecto (2026-11-27):** la UI firma con usuario del sistema operativo; no hay login local distinto al SO. BLP-002 debe especificar el mecanismo concreto de firma/bridge HMAC y el mapeo de identidad SO → principal ArqUX.

## D-06 Alias / duplicidad semántica
- `protocol.onboard` es alias de `protocol.adopt` (según descripción). UI no debe exponer ambos como acciones distintas.

## D-07 Cobertura de estados nativos
- La matriz no inventaria enums de estado por entidad desde código (solo por descripción/known behavior). BLP-002/BLP-005 deben extraer estados nativos desde registry/schema/código antes de modelar DTO.
- **Resolución Arquitecto (2026-11-27):** métricas y estados nativos se circunscriben al workspace gobernado; prohibido inventar estados/métricas fuera de fuente canónica.

## D-08 CortexOUT / proyecciones textuales
- Muchos handlers devuelven CortexOUT textual; la UI necesita DTO estructurados/proyecciones. BLP-005 debe definir capa de proyección sin parsear texto ad-hoc en cliente.
- **Resolución Arquitecto (2026-11-27):** confirmado; DTO estructurado versionado obligatorio.

## D-09 Concurrencia y modelo de usuario (resuelto)
- **Resolución Arquitecto (2026-11-27):** puede haber concurrencia de agentes, no de usuarios; siempre un solo usuario humano. El diseño debe manejar revisiones/conflictos multiagente con expected_revision/hash y no-retry en resultado desconocido.

## D-10 Loops en primera entrega (resuelto)
- **Resolución Arquitecto (2026-11-27):** loops entran en primera entrega y deben poder definirse sin requerir escribir CORTEX (UI/UX). La matriz mantiene disposición pendiente_bloqueada para implementación hasta BLP-003/007, pero la decisión de producto queda cerrada.

## D-11 Superficie MCP != superficie UI humana (resuelto por directriz)
- **Resolución Arquitecto (2026-11-27):** la superficie completa del MCP no se provee por UI. Los handlers están orientados a agentes. La UI humana se limita a **supervisión, aprobación y verificación**; no edición, construcción o edición extensiva. La matriz fue ajustada para reflejar esta separación: handlers de construcción/edición/ejecución agéntica quedan `no_expuesta` en UI humana, salvo flujos de aprobación/verificación explícitos.
