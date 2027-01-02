---
doc_type: reference
status: normative
version: 1.4.0
verified: 2026-11-15
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Referencia · Normativo · ArqUX 1.4.0</sub></p>
<!-- /DOC-BRAND -->

# Configuración de ArqUX

Superficie configurable completa en un solo lugar: variables de entorno, rutas de archivos, permisos requeridos, defaults operativos y perfiles por escenario. Cada entrada cita dónde se consume en `src/` — el documento se audita con `grep`.

**Plataformas:** el núcleo funciona igual en Linux (suite completa en CI), macOS y Windows (smoke de CI). Locks OS-native (`fcntl.flock` POSIX / `msvcrt.locking` Windows), artefactos de texto con LF canónico, y permisos `0600` aplicados solo en POSIX (en Windows se usan ACL del perfil).

## Variables de entorno — núcleo

Variables que el código de `src/arqux` lee vía `os.environ`. El prefijo es configurable con `ARQUX_ENV_PREFIX` (las lecturas usan `{prefix}VAR`).

| Variable | Valores | Default | Efecto | Consumida por |
|---|---|---|---|---|
| `ARQUX_AGENT_ID` | texto | `anonymous` | Identidad del agente para firma HMAC y resolución de rol. Si falta o no resuelve, el transporte MCP puede resolver un actor verificado desde el contexto de sesión/workspace (sólo con `project_root` coincidente) y declarar `identity_source`; nunca autoriza mutaciones anónimas. | `security.py`, `permissions.py`, `server.py` |
| `ARQUX_AGENT_SECRET` | secreto | vacío | Clave HMAC compartida — sin ella la autenticación falla cerrada (`IdentityVerificationError`) | `security.py` |
| `ARQUX_AGENT_ROLE` | `governor`/`auditor`/`executor` | `executor` | Rol aplicado en modo legacy (sin sesión); en estricto el rol viene de la sesión. El bootstrap de `workspace.init` promueve al primer actor a gobernador; `project.init` exige el rol gobernador explícito. | `permissions.py` |
| `ARQUX_AGENT_SIGNATURE` | hex HMAC | — | Firma de la invocación en modo legacy | `permissions.py` |
| `ARQUX_AGENT_TIMESTAMP` | epoch | — | Timestamp firmado — fuera de ±300 s es rechazado | `permissions.py`, `security.py` |
| `ARQUX_PROJECT` | texto | — | Proyecto ligado a la credencial legacy | `permissions.py` |
| `ARQUX_STRICT_SECURITY` | `0`/`1` | `0` | Modo estricto de seguridad: enforcement completo de firma/rol | `security.py`, `permissions.py` |
| `ARQUX_STRICT_ROLES` | `0`/`1` | `0` | Denylist de handlers mutantes aplicada por rol (auditor → solo lectura; allowlist por canon de la identidad via `IDENTITY_AUDITOR_ALLOW`) | `permissions.py` |
| `ARQUX_EXECUTION_KEY` | texto | — | Clave de ejecución que el transporte/host fija para correlación | `execution.py` |
| `ARQUX_STRICT_EXECUTION` | `0`/`1` | `0` | `1` deshabilita la clave implícita por proceso — exige clave explícita | `execution.py` |
| `ARQUX_ALLOW_IMPLICIT_EXECUTION` | `0`/`1` | `0` | `1` permite la clave implícita de proceso (fallback) | `execution.py` |
| `ARQUX_ENV_PREFIX` | texto | `ARQUX_` | Cambia el prefijo con que se leen todas las variables anteriores | `constants.py` |
| `ARQUX_SUSPENDED` | `0`/`1` | — | Suspende mutaciones vía protocol handlers (la setea/lee el propio handler) | `handlers/protocol.py` |
| `ARQUX_HOST_BRIDGE_SOCKET` | ruta | `$XDG_RUNTIME_DIR` | Socket del host bridge para transporte alterno | `host_bridge.py` |

### Variables de extensiones

**Comms** (`arqux[comms]` — fail-closed por diseño):

| Variable | Default | Efecto | Consumida por |
|---|---|---|---|
| `ARQUX_COMMS_EGRESS` | `off` | Gate de salida — sin `on` no hay egreso | módulo comms |
| `ARQUX_COMMS_ALLOWLIST` | vacío | Lista de destinos permitidos (vacía = todo bloqueado) | módulo comms |
| `ARQUX_COMMS_TELEGRAM_TOKEN` | — | Token del bot Telegram | módulo comms |

**Voice** (`arqux[voice]` — **prototipo no terminado**, no una capacidad soportada; solo Linux con PipeWire). Los defaults viven en `src/arqux/voice/config.py`; requiere `numpy` y dependencias del extra — sin ellas `voice-doctor` falla con `ModuleNotFoundError`.

| Variable | Efecto |
|---|---|
| `ARQUX_VOICE_ENGINE` | Motor de voz seleccionado |
| `ARQUX_VOICE_MODELS` | Ruta/manifest de modelos |
| `ARQUX_VOICE_TTS` | Motor TTS |
| `ARQUX_VOICE_ENDPOINT` | Endpoint del servicio de voz |
| `ARQUX_VOICE_MIC` | Selector de entrada PipeWire (igual que `--mic`) |
| `ARQUX_VOICE_SINK` | Dispositivo de salida |
| `ARQUX_VOICE_MEETINGS` | Configuración de modo reuniones |
| `ARQUX_VOICE_DAEMON` | Flag de contexto daemon |
| `ARQUX_VOICE_DAEMON_LOG` / `ARQUX_VOICE_DAEMON_PID` / `ARQUX_VOICE_DAEMON_SOCKET` | Rutas del daemon (log, pidfile, socket) |
| `ARQUX_VOICE_AUTO_RECOVER` | Recuperación automática del daemon |
| `ARQUX_VOICE_CHUNK_MS` | Tamaño de chunk de audio (default `64` en config) |
| `ARQUX_VOICE_BARGE_GRACE_MS` / `ARQUX_VOICE_BARGE_MIN_FRAMES` / `ARQUX_VOICE_BARGE_MIN_RMS` | Umbrales de barge-in (grace, frames mínimos, RMS mínimo) |
| `ARQUX_VOICE_RSS_BUDGET_MB` | Presupuesto de memoria RSS |
| `ARQUX_VOICE_AGENT_ENDPOINT` / `ARQUX_VOICE_AGENT_MODEL` / `ARQUX_VOICE_AGENT_API_KEY` / `ARQUX_VOICE_AGENT_COMMAND` / `ARQUX_VOICE_AGENT_SYSTEM` / `ARQUX_VOICE_AGENT_TIMEOUT` / `ARQUX_VOICE_AGENT_BACKEND` | Configuración del backend de agente para el modo meet (`agent_backend.py`) |

### Variable solo de tests

`BENCHMARK_PUBLISH` aparece en `tests/` (publicación de benchmark), no en `src/` — no es configurable de producto; se documenta aquí para que el operador no la busque en runtime.

### Nombres que parecen variables pero son constantes internas

`ARQUX_VERSION`, `ARQUX_DIR`, `ARQUX_FORMAT_DECL`, `ARQUX_GLOSSARY_TEXT`, `ARQUX_METADATA`, `ARQUX_META_SECTION`, `ARQUX_META_TITLE`, `ARQUX_META_SIGIL`, `ARQUX_META_ENTRY`, `ARQUX_META_PRIORITY` — constantes Python en `constants.py`/`formats.py`. **No se configuran por entorno** — documentados para evitar confusión al grepear.

## Rutas del sistema de archivos

| Ruta | Contenido | Permisos | ¿Versionar? |
|---|---|---|---|
| `<proyecto>/.arqux/` | Gobernanza del proyecto | — | Sí (salvo excepciones abajo) |
| `.arqux/brain.cortex` | Brain nivel 3 — memoria gobernada | convencional | Sí |
| `.arqux/secrets/<agent>.key` | Clave HMAC por agente | **0600 obligatorio en POSIX** — `security.py` lo exige (Windows: ACL del perfil) | **Nunca** — secreto simétrico |
| `.arqux/keys/` | Keypairs Ed25519 (`seed:` + `public:`) | **0600** al crearse con `policy keygen` (POSIX) | `public:` compartible; `seed:` **nunca** |
| `.arqux/journal.cortex` | Journal de políticas autoritativo | convencional | Sí — es historial |
| `.arqux/timelog/SES*.cortex` | Timelogs por sesión | convencional | Sí — evidencia |
| `.arqux/handoffs/`, `cycles/`, `blueprints/` | Artefactos de ciclo | convencional | Sí |
| `<workspace>/.arqux/meta-brain.cortex` | Meta-brain del workspace | convencional | No — estado local del workspace |
| `<workspace>/.arqux/identities/*.cortex` | Contratos de identidad | convencional | No — viven en el workspace |
| `AGENTS.md` `CLAUDE.md` `GEMINI.md` `.opencode/instructions.md` | Proyecciones de gobernanza | generadas | Regeneradas por `sync-harnesses` — no editar a mano |
| `$XDG_RUNTIME_DIR/arqux-*` | Sockets de bridge/daemon (POSIX; fallback `~/.cache/arqux`) | runtime | No |

## Defaults operativos (verificados en código)

| Parámetro | Valor | Ubicación |
|---|---|---|
| Ventana de skew HMAC | **300 s** (±5 min) | `config.get("security.max_clock_skew_s")` — default del esquema; `locked` |
| Timeout de `file_lock` (OS-native: `fcntl.flock` POSIX / `msvcrt.locking` Windows) | **10 s** | `concurrency.py` |
| `session-bridge --request-timeout` | **90.0 s** | `cli.py` |
| Permiso de `secrets/*.key` | **0600** exigido (solo POSIX; Windows no tiene bits de permisos POSIX) | `security.py` |
| Permiso de keypair Ed25519 | **0600** al keygen | `signing.py` — verificado en ejecución |

## Configuración runtime gobernada (`config.cortex`)

Los límites operativos que antes vivían como constantes en el código se resuelven ahora desde `.arqux/config.cortex` (workspace) con precedencia **archivo > entorno > default**:

| Capa | Fuente | Notas |
|---|---|---|
| 1 | `CFG:<nombre>` con `value` en `.arqux/config.cortex` | Override explícito del workspace; gana siempre |
| 2 | Variable de entorno declarada en el esquema (`env`) | Solo params con alias (p. ej. `ARQUX_TELEMETRY_MAX_BYTES`, `ARQUX_UI_CLIENT_GRACE`, `ARQUX_ONBOARDING_VIDEO_URL`) |
| 3 | `default` del esquema (`config_schema.py`) | Idéntico al valor histórico de la constante migrada |

- **Esquema**: 51 parámetros en 15 dominios (identity, session, learning, loops, pagination, pulse, remote, rooms, bootstrap, issues, timelog, server, portal, telemetry, onboarding) más `security.max_clock_skew_s`. Cada entrada declara tipo, rango, `editable`, `locked`, `hot_reload`, `env` y descripción.
- **Lectura única**: `config.resolve(nombre)` devuelve `Resolution` (valor + origen + spec) — es la API de lectura completa; `config.get(nombre)` es un wrapper delgado que devuelve solo el valor. Usa `get` cuando solo necesites el valor; usa `resolve` cuando importe la procedencia (paneles, diagnóstico, docs).
- **Handlers**: `config.list` (tabla con valor efectivo y origen), `config.get`, `config.validate` y `config.set` (mutante; `reset=true` vuelve al default). `config.set` sobre un parámetro `locked` exige rol gobernador **y** transporte de revisión (`review=true` → aprobación interactiva).
- **Panel UI**: `serve-ui` sirve `/config.html`, accesible desde la navegación del SPA («Conocimiento y control») y desde el diálogo de ayuda — tabla agrupada por dominio, editor para `editable`, `locked` visible pero no editable con el comando de aprobación copiable (`config.set(..., review=true)` + `handler.how_to(topic='configuracion')`), aviso «requiere reinicio» cuando `hot_reload=false`; la escritura siempre pasa por `config.set` server-side (`/api/config_set`), nunca toca el archivo directo.
- **Serialización**: escrituras bajo `reentrant_file_lock` + sidecar; cada `config.set` emite PULSE (`config_set`).
- **Robustez**: valor inválido en parámetro conocido → fail-closed (`ConfigError` + PULSE `config_error`); clave desconocida → warning y se ignora (tolerancia hacia adelante); `schema_version` declarada en el archivo.
- **Límites retroactivos**: bajar `identity.max_bytes` por debajo del tamaño de una identidad existente exige `override=true`; sin él el set se rechaza.
- **Anti-bypass**: las escrituras atómicas directas a `.arqux/config.cortex` fuera de la vía soportada se rechazan (`AtomicWriteError`).

## Perfiles por escenario

| Perfil | Configuración mínima | Notas |
|---|---|---|
| Desarrollo local | Ninguna env var — modo laxo por defecto | Los roles son laxos sin `STRICT_ROLES`/`STRICT_SECURITY`; cómodo para iterar |
| Producción gobernada | `ARQUX_AGENT_ID` + `ARQUX_AGENT_SECRET` + `ARQUX_STRICT_SECURITY=1` + `ARQUX_STRICT_ROLES=1` + `secrets/` 0600 | Denylist de roles activa; auditor queda read-only salvo su allowlist por canon (`PERMISSION_DENIED` verificado en vivo) |
| Air-gapped | Igual que producción; sin acceso a red | Todo el núcleo opera offline: init, MCP stdio, firmas Ed25519 puras (sin libs externas — `signing.py` es pure-python por diseño). Verificado: `uv run arqux init/status/validate/policy` funcionan sin conectividad. Extras comms/voice requieren sus dependencias pre-instaladas (voice es prototipo no terminado) |
| CI | `ARQUX_AGENT_ID=ci` + secreto de pipeline | Los docs/`validate`/`doctor` son no-interactivos y usables en pipeline |

## Reglas de seguridad por ruta

- `secrets/` y `seed:` de keypairs → `.gitignore` obligatorio; el producto exige 0600 pero no impide el commit — la barrera es del operador.
- Campos `visibility:"private"` en timelogs → gate `EXPORT_BLOCKED` al exportar (ver `errores.md`).
- Las proyecciones de harness (AGENTS/CLAUDE/GEMINI) son de solo-lectura conceptual: `drift-check` marca edición manual como `DRIFT_DETECTED`.

## Referencias

- `docs/es/referencia/cli.md` — flags por comando (no repetidos aquí)
- `docs/es/referencia/errores.md` — códigos que estas rutas/variables producen al fallar
- `THREAT_MODEL.md` — justificación de cada control
- `docs/es/guias/evidencia-y-cumplimiento.md` — manejo de claves y bundles

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verificado 2026-11-15 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
