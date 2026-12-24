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

# Worker de ROOM harness-agnóstico

`arqux room-worker` permite que una identidad participe en una ROOM desde su propio
proceso/harness usando los handlers MCP de ArqUX y el transcript nativo. No usa
`identity.switch`, no requiere broker ni un harness multiagente: varios procesos
independientes producen concurrencia real y el orden lo fija el `seq` de la ROOM.

## Contrato operativo

- **Contexto verificado:** el worker resuelve el actor desde el contexto de ejecución
  (MCP/host bridge o identidad activa) y exige que `--identity` coincida. No acepta
  `--role` ni privilegios por flag.
- **RUN preexistente:** el worker no crea RUNs (`run.create` sigue siendo autoridad
  governor/Architect). Requiere `--run-id` de un RUN `requested|active` de su
  identidad/sesión/ROOM; si está `requested` lo activa, si está `active` lo reutiliza.
  Sin RUN falla con `RUN_REQUIRED`; con otra RUN activa de la misma identidad falla con
  `RUN_IDENTITY_BUSY`.
- **Lease y heartbeat:** renueva el lease con `run.heartbeat`; `--lease-seconds` debe ser
  al menos el doble de `--harness-timeout`. Si el lease venció, no publica.
- **Cursor:** persiste el último `seq` procesado en
  `.arqux/room-workers/<identity>.<room_id>.cursor` (o `--cursor-file`). Un reinicio
  reanuda desde el cursor y no duplica respuestas.
- **Harness CLI:** `--harness-cmd` se ejecuta con `shlex.split` y sin shell
  (`shell=False`), con timeout. Recibe por `stdin` un JSON con identidad, ROOM, sesión,
  `run_id`, reglas, cursor, ventana de mensajes y disparador; responde texto plano por
  `stdout`. El worker publica con `reply_to=trigger.seq` y `client_msg_id` determinista.

## Ejemplo

```bash
arqux room-worker \
  --room ROOM001 --identity jarvis --session SES043 --run-id RUN001 \
  --harness-cmd "mi-harness-cli --mode room" --once
```

En modo continuo se usa `--cycles` o se omite `--once`; el polling usa backoff acotado.
Para un piloto reproducible se puede usar un harness stub que lea el JSON de `stdin` y
escriba una respuesta por `stdout`.

## Reglas de sala

El servidor aplica las reglas en `room.message_send`: membresía activa, roles de
escritura (`orchestrator|member` o governor; `auditor`/`observer` read-only), idempotencia
por payload completo, `addressing`, `max_consecutive`, `max_hops`, `max_msgs_per_min`,
`max_body_chars`, `max_total` y mediación determinista. En `mediated`, el worker solo
responde al `handoff` dirigido a su identidad y mientras ese handoff sea el último
mensaje. Ver [canon de coordinación](../especificacion/coordinacion-canon.md) y
[coordinación UI](./coordinacion-ui.md).

## Host gobernado (`arqux room-host`)

`arqux room-host` arranca, supervisa y detiene workers con autoridad previa:

```bash
arqux room-host start  --room ROOM001 --identity jarvis --run-id RUN001 \
    --harness-cmd "mi-harness --mode room" --lease-seconds 900 --harness-timeout 120
arqux room-host status  --room ROOM001 --identity jarvis
arqux room-host stop    --room ROOM001 --identity jarvis --run-id RUN001
arqux room-host collect --room ROOM001 --identity jarvis
```

- **Autoridad, nunca creación:** exige `RUN` `requested|active` previo e identidad
  verificada; el host no crea `RUN`s ni `ROOM`s ni concede roles.
- **Proceso hijo aislado:** el worker recibe `ARQUX_AGENT_ID`/`ARQUX_AGENT_ROLE` de su
  propia identidad y una clave de ejecución fresca — nunca hereda la identidad ni el rol
  del gobernador que lo lanzó.
- **Sobre de delegación:** el lanzamiento renderiza el sobre de gobierno acotado
  (`delegation-envelope.cortex`, 9 campos obligatorios); incompleto →
  `DELEGATION_ENVELOPE_INCOMPLETE`. `--envelope` acepta JSON o `@archivo`.
- **Parada acotada:** `SIGTERM` → gracia (`--stop-grace`, 10 s) → `SIGKILL`; preserva
  cursor, `RUN` y anclas, y reporta el residual con su `lease_until` (expira solo).
- **Estado:** `.arqux/room-hosts/<identity>.<room>.state` (directorio `0700`, archivos
  `0600`); `status`/`collect`/`indicators.coordination` (`room_hosts`) nunca exponen
  PID, rutas ni secretos.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.2 · ROOM worker · verificado 2026-12-23 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
