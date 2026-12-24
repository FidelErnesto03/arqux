---
doc_type: report
status: informative
version: 1.1.0
verified: 2026-12-24
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="./docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Reporte · Informativo · ArqUX 1.1.0</sub></p>
<!-- /DOC-BRAND -->

# ArqUX 1.1.0

> **ES** · Release de **coordinación nativa gobernada**: sesiones compartidas y asignaciones, instancias RUN con leases, salas ROOM con transcript nativo, worker harness-agnóstico y host supervisado con sobre de delegación acotado — observables desde la pestaña Coordinación del portal y demostrados por un piloto end-to-end en vivo. Cierra CYCLE-23 + CYCLE-24 (BLP-016..BLP-025); **176 handlers MCP**; suite **3721 passed / 22 skipped**.
>
> **EN** · **Governed native coordination** release: shared sessions and assignments, RUN instances with leases, ROOMs with a native transcript, a harness-agnostic worker and a supervised host carrying a bounded delegation envelope — observable from the portal's Coordination tab and demonstrated by a live end-to-end pilot. Closes CYCLE-23 + CYCLE-24 (BLP-016..BLP-025); **176 MCP handlers**; suite **3721 passed / 22 skipped**.

## Novedades / What's new

- **Sesiones compartidas y asignaciones (BLP-017)** — `session.share` y `assignment.*`: trabajo formal multiagente con dueños, estados (`requested/open/active/blocked/closed`) y evidencia resoluble.
- **Instancias RUN y leases (BLP-018)** — `run.create/activate/heartbeat/pause/resume/close/release`: ejecución acotada por lease (`--lease-seconds`), heartbeat solo en actividad real, estados derivados honestos (`stale`/`lost`), residual `lease_until` que expira solo.
- **Salas ROOM y adaptadores (BLP-019)** — `room.create/close/message_send/message_list` con reglas de sala: membresía activa, roles de escritura (`orchestrator|member`; `auditor`/`observer` read-only), idempotencia por payload completo, `addressing`, `max_consecutive`/`max_hops`/`max_msgs_per_min`/`max_body_chars`/`max_total` y mediación determinista en modo `mediated`.
- **Pestaña Coordinación y retención (BLP-020)** — vista por proyecto que lee `indicators.coordination` y ejecuta acciones por allowlist cerrada (`POST /api/coordination_action`, same-site + token, actor server-side, auditor `ROLE_READ_ONLY`); transcript `room_messages` read-only por ROOM (últimos 50, cuerpo escapado); `session.retention` (preview/apply con `confirm_hash` determinista) archiva SES cerradas preservando timelog, IDs y referencias de coordinación (`SESSION_HAS_COORDINATION_REFS`).
- **Transcript nativo y worker agnóstico (BLP-021/BLP-022)** — mensajes con `seq`, identidad, `run_id`, `reply_to`, `mentions`, `kind` (incl. `handoff`); `arqux room-worker` participa desde su propio proceso: RUN preexistente (`requested|active|paused`, `RUN_REQUIRED`/`RUN_IDENTITY_BUSY`), harness CLI por `stdin` JSON (identidad, ROOM, `run_id`, reglas, cursor, ventana, trigger) → `stdout`, cursor persistente `.arqux/room-workers/`, `--cycles/--once/--poll-interval/--backoff-max/--context-window/--harness-timeout/--lease-seconds`.
- **RoomHost gobernado y sobre de delegación (BLP-024)** — `arqux room-host start|status|stop|collect`: prevalidación (RUN propio `requested|active|paused`, identidad verificada), hijo con env aislado (`ARQUX_AGENT_ID`/`ARQUX_AGENT_ROLE`/`ARQUX_EXECUTION_KEY` fresca — nunca hereda la del gobernador), sobre de gobierno acotado de 11 campos renderizado a `ARQUX_ENVELOPE_PATH` (0600, `ARQUX_ENVELOPE_SHA256`), parada SIGTERM→`--stop-grace`→SIGKILL con reaping de zombies, estado `.arqux/room-hosts/` (0700/0600), y sanitización total: `status`/`collect`/`indicators.room_hosts` nunca exponen PID, rutas ni secretos.
- **Piloto vivo y panel de hosts (BLP-025)** — `tests/test_room_host_pilot.py` (+ `room_echo_harness.py`) demuestra el ciclo real: CLI `arqux room-host` arranca el worker real, que responde con `reply_to=trigger.seq` bajo `mentions`; `status=active`/`collect`/`stop` sobre proceso vivo, `already_active` idempotente, monociclo `--once` → `degraded`/`not_running` honestos y cero procesos residuales. El host forwardea `--cycles/--once/--poll-interval/--backoff-max/--context-window`; `room-worker` gana `--context-window`. La pestaña Coordinación proyecta `indicators.room_hosts` (métrica «Hosts ROOM», chip `hosts`, tabla read-only — no existen handlers `room-host.*` por API).
- **Homologación de skills e identidades (CYCLE-24)** — skills desplegables con paridad byte-exacta workspace↔paquete en `check_surfaces`, contratos de identidad con CRUD en el portal y refresco natural conservando scroll/foco/edición.
- **Conformidad de las 5 identidades** — cada BLP cerrado con veredictos reales vía sobre renderizado: `OUT-AUDIT` (heimdall), `OUT-DSG` (hypatia), `OUT-DOC` (seshat), `OUT-TEC` (jarvis) y gobernador (alfred).

## Verificación / Verification

- `pytest -q`: **3721 passed, 22 skipped**.
- `ruff check src tests`: All checks passed.
- `python scripts/check_surfaces.py`: handlers=176, version=1.1.0.
- Piloto vivo `tests/test_room_host_pilot.py`: 3/3 PASS (worker real, CLI real, cero residuales).
- `pytest tests/e2e/test_docs_contract.py tests/e2e/test_docs_consistency.py -q`: 16/16 PASS.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.1.0 · verificado 2026-12-24 · <a href="./docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
