---
doc_type: canon
status: normative
version: 1.4.0
verified: 2026-12-30
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Canon · Normativo · ArqUX 1.4.0</sub></p>
<!-- /DOC-BRAND -->

# Canon — sesión (`SES`) y su ciclo de vida

**Estado:** canon vigente (soporte ARQUX 2026-12-29, auditado por Heimdall).
**Ratificación:** el Arquitecto ratificó este modelo el 2026-12-29 (sustituye
la política de una sola sesión abierta por proyecto del 2026-10-28).
Extiende la sección `$10 SESSIONS` de `cerebro-canon.md` y la relación
sesión↔timelog de `timelog-canon.md`.

## 1. Identidad de sesión

Una sesión es una entrada `SES:SESNNN` en `$10 SESSIONS` del brain del
proyecto:

| Campo | Significado |
|---|---|
| `date` | inicio UTC original (se conserva en resume/reopen) |
| `state` | `open` o `closed` |
| `agent` | identidad activa dueña de la sesión |
| `execution` | execution/harness ligada (clave de concurrencia) |
| `project`, `scope`, `blp` | encuadre del trabajo |
| `timelog` | nombre canónico del timelog `<SESNNN>_<yyyymmdd_hhmiss>.cortex` |
| `intervals` | intervalos `[inicio/fin][...]` |
| `closed`, `summary`, `blps`, `tasks`, `decisions`, `gaps`, `lng_count` | cierre portable |
| `input`, `output`, `outcome` | contrato CODEC de la ficha |

- La asignación de `SESxxx` es monotónica y exclusiva (`brain_lock`).
- Abrir sesión es idempotente por *execution*: la misma execution recupera su
  misma SES con su mismo `date`.
- Renombrar una sesión es imposible por construcción: el nombre del timelog
  se calcula una vez desde `date`.

## 2. Ciclo de vida (handlers)

| Handler | Efecto |
|---|---|
| `session.context_set(project, scope, blp?, intent='new')` | abre o recupera la SES de ESTA execution; el agente es la identidad activa (`effective_agent`) |
| `session.context_set(intent='resumed', session_ref='SESnnn')` | re-attach: conserva id/date; requiere `session_ref` explícito |
| `session.status` | lectura; devuelve `open_sessions` con todas las sesiones abiertas |
| `session.resume` | lectura del contexto de una SES; no escribe ni reabre |
| `session.close(summary, ...)` | cierra SOLO la sesión seleccionada; las demás permanecen abiertas |
| `cycle.close` | avisa de sesiones abiertas; nunca las cierra |

## 3. Concurrencia y propiedad

- **N sesiones abiertas por proyecto**, una por execution/harness. Un harness
  nuevo abre su propia sesión; nunca falla porque otro agente tenga una.
- La exclusividad de trabajo vive en el **claim de BLP/tarea**
  (`blueprint.claim`, `blueprint.task`), nunca en la tabla de sesiones.
- **Propiedad:** la sesión pertenece a su identidad y execution.
  - Re-attach de la misma execution (handoff `identity.switch`) o de la misma
    identidad (reinicio de cliente) está permitido.
  - Re-attach o reopen de una sesión de OTRA identidad/execution responde
    `SESSION_OWNED_BY_OTHER`.
  - El consentimiento explícito se da con `takeover=true`, **solo si el actor
    autenticado tiene rol governor** y su identidad activa no contradice al
    actor (ausente, igual, o conmutación governor con handoff
    `identity.switch` registrado), y queda registrado como evento PULSE
    `session_takeover` con el actor autenticado y la sesión tomada.
- Al abrir una sesión nueva, si la misma identidad tiene otras sesiones
  abiertas en otras executions, el handler devuelve un warning con la orden
  exacta de `intent='resumed'`.
- `session.context_set(intent='new')` sin execution autoritativa →
  `SESSION_BINDING_REQUIRED`.

### 3.1 Sesión por (proyecto, ejecución) y round-trip multi-proyecto

- Cada execution abre su propia SES por proyecto con
  `session.context_set(project=P, scope=S, intent='new')`; el puntero activo pasa a P
  y la SES anterior de otro proyecto permanece abierta con su timelog intacto (sin rebind).
- Para volver al proyecto P1 en la misma execution:
  `session.context_set(project='P1', scope='...', intent='resumed', session_ref='SESxxx')`;
  no emite `SESSION_EXECUTION_REBOUND` porque la execution no cambia y ambos timelogs
  siguen registrando. Reanudar una SES desde OTRA execution conserva
  `SESSION_EXECUTION_REBOUND`, y una SES de otra identidad exige `takeover=true` (governor).
- La remediación de `SESSION_UNBOUND` distingue: `intent='new'` para un proyecto sin SES
  de esta execution; `intent='resumed', session_ref='SESxxx'` para continuidad de una SES
  de la misma identidad en otra execution; `takeover=true` solo governor para identidad
  ajena. Nunca se debilita el gate `TIMELOG_UNBOUND`.
- Secuencia de maquinaria y diagrama compacto: ver `coordinacion-canon.md` §6.1; doctrina
  operativa en la SKILL especializada `team` (`skill.get('team')`) y pointer
  `SKL:machinery_session_scope` en el skill canónico `arqux`.

## 4. Timelog, evidencia y avisos de sesión

- Cada SES tiene su timelog en `<project>/.arqux/timelog/SESNNN_<ts>.cortex`,
  creado y escrito por los handlers de ciclo de vida (nunca a mano).
- Los eventos PULSE (AUD) llevan `ses_ref` de la sesión ligada a la execution;
  `evidence.list` devuelve el flujo unificado ordenado por `ts`.
- Todo handler mutante que escribe PULSE observa el lifecycle y devuelve
  `TIMELOG_UNBOUND` (con remediación) si no hay sesión ligada a la execution.
- `session.context_set`/`session.close` observan el límite natural del bloque
  de la sesión (apertura/cierre); el agente no arranca cronómetros.
- **Reapertura coherente (BLP-006):** reabrir una sesión cerrada
  (`intent='resumed'` / `reopen_session`) escribe el SES del brain y reabre el
  bloque `ACT:session_<SES>` del timelog en la misma transición (orden de locks
  brain → timelog) y verifica `state:open` en ambos; si el timelog no reabre,
  el brain se revierte a `closed` y la operación falla con
  `SESSION_TIMELOG_REOPEN_FAILED`. El bloque conserva los intervalos previos en
  el atributo aditivo `intervals` (notación `[inicio/fin][inicio/]`, la misma de
  `SES.intervals`); `start`/`end` describen el segmento actual. Los totales y la
  higiene suman los segmentos con fallback al par `start`/`end` histórico.
- **Cierre pendiente fail-closed (BLP-006):** si la anotación del cierre queda
  `pending` (error de timelog), el handler emite un warning `TIMELOG_PENDING` y
  `vault` evalúa `until=session_end` de forma fail-closed: si el SES del brain
  está `closed`, el grant se considera expirado aunque el timelog siga `open`
  (un proyecto legacy sin entrada SES conserva la regla del timelog).
- **Higiene acotada a la ejecución (BLP-007):** el gate de higiene de sesión
  (`TIMELOG_HYGIENE_BLOCKED`) alimenta `exclude_session_refs` con las sesiones
  abiertas de la ejecución actual y la sesión objetivo explícita; un bloque
  abierto huérfano de otra ejecución sigue bloqueando con la remediación
  `timelog.review` documentada (no se auto-cura).

## 5. Errores

| Código | Significado |
|---|---|
| `SESSION_BINDING_REQUIRED` | no hay execution autoritativa para ligar la sesión |
| `SESSION_NOT_FOUND` | `session_ref` inexistente |
| `SESSION_SELECTION_REQUIRED` | `intent='resumed'` sin `session_ref` |
| `SESSION_OWNED_BY_OTHER` | re-attach/reopen de sesión de otra identidad sin `takeover` |
| `SESSION_IN_USE` | conflicto de uso de sesión reportado por el lifecycle |
| `SESSION_TIMELOG_REOPEN_FAILED` | la reapertura no pudo reabrir el bloque del timelog; el brain se revirtió a `closed` |
| `SESSION_UNBOUND` | el proyecto tiene identidad de sesión y la execution no tiene sesión ligada |
| `PERMISSION_DENIED` | `takeover=true` sin actor autenticado governor o con identidad efectiva incoherente |

El dominio sólo emite los códigos de la tabla: no existen códigos de sesión
retirados ni clases de compatibilidad que el flujo real no produzca.

## 6. Implementación y verificación

| Componente | Archivo |
|---|---|
| Identidad SES / open / close | `src/arqux/session_identity.py` |
| context_set / context_get | `src/arqux/handlers/session_context.py` |
| status / resume / close | `src/arqux/handlers/session_lifecycle.py` |
| timelog capture | `src/arqux/timelog_capture.py` |
| timelog reopen / intervals | `src/arqux/timelog_store.py` (`reopen_block`) |
| vault `session_end` | `src/arqux/vault.py` (`_open_session_ref`, `_session_brain_closed`) |

Pruebas: `tests/test_t039_session_reentry.py`,
`tests/test_concurrent_sessions_2026_12_11.py`,
`tests/test_c14_blp001_session_identity.py`,
`tests/test_c14_blp001_session_lifecycle.py`,
`tests/test_session_reopen_consistency.py`,
`tests/test_session_hygiene_scope.py`.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verificado 2026-12-30 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
