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

# Piloto de coordinación — ROOM, adaptador y RUN

Este piloto reproduce el flujo de COORDINATION-CORTEX 1.0 fase 3 sobre el canal/handoff
actual, sin chat grupal nativo ni transcript en ArqUX.

## Participantes

El flujo usa **roles genéricos**: una identidad governor/orchestrator, una identidad member
y una identidad auditor/read-only. Las identidades concretas son ejemplos; el piloto incluye
además una identidad personalizada temporal (`hypatia_fixture`) creada como fixture en
`tmp_path`, sin modificar identidades empaquetadas ni del workspace. La autoridad proviene
de `PermissionContext.role`, la membresía y el contrato IDENTITY-CORTEX, nunca del nombre.

## Flujo reproducible

1. Se abre una sesión compartida y se agregan participantes activos (`session.participant.add`).
2. `room.create` crea una `ROOM` abierta con `conversation_mode: collaborative`; la membresía
   se deriva en vivo de SES y el `channel_ref` es una referencia opaca.
3. `assignment.create` y `assignment.accept` acuerdan el trabajo; `run.create`/`run.activate`
   ligan la asignación a un `RUN` con lease y `room_id`.
4. `HandoffAdapter.convoke` valida RUN/ROOM/miembros y devuelve el brief con cabecera
   `⬡ agente | proyecto | scope`; `deliver` entrega el mensaje.
5. La identidad titular publica con `HandoffAdapter.publish` usando su cabecera y `run_id`;
   el adaptador valida el binding header↔RUN↔identidad y registra un ancla durable, no el
   transcript.
6. `report` devuelve evidencias/anclas; `assignment.complete`, `run.release` y
   `room.close` cierran el ciclo conservando la identidad y las anclas.

## Capacidades y modo restringido

`HandoffAdapter` declara `channel_read_members=true`, `channel_read_audit=false`,
`channel_retention=harness` y `restricted=true` por defecto. `restricted` limita la lectura
del canal/transcript; los metadatos y anclas durables de ROOM siguen disponibles según rol.
Una operación que exija una capacidad ausente devuelve `ADAPTER_CAPABILITY_RESTRICTED`.

## Verificación

Las pruebas `tests/test_coordination_room.py`, `tests/test_coordination_adapter.py` y
`tests/test_coordination_pilot.py` cubren membresía viva, modos/mediador, header binding,
restricted, identidad personalizada y `cortex.verify` del almacén de coordinación.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.2 · Piloto de coordinación · verificado 2026-12-23 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
