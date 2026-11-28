# REPORTE-C1B — POC `arqux serve-ui` (spec v0.31 §12.1)

Verificación integral de la prueba de concepto de viabilidad: portal UI embebido en el proceso `arqux`, dispatcher de **solo lectura** equivalente a MCP stdio, sin proceso servidor externo, sin mutaciones.

## Resultado: **13/13 checks**

| Check | Gate | Resultado |
|---|---|---|
| `AC1_index_200` | Listener único sirve index | ✅ GET `/` → 200 text/html |
| `AC1_csp` | CSP endurecida | ✅ `connect-src 'self'`, `script-src 'self'` |
| `AC2_http_200` | API responde | ✅ `/api/workspace_status` → ok |
| `AC2_equivalence` | **HTTP == stdio** | ✅ mismos campos `manifest/meta_brain/projects_index` |
| `AC3_post_403` | Sin mutaciones | ✅ POST → 403 |
| `AC3_mutation_403` | Handler escritura inalcanzable | ✅ `blueprint_create` → 403 |
| `AC9_unauth_401` | Bootstrap requerido | ✅ sin token → 401 |
| `AC9_badtok_401` | Token inválido | ✅ token malo → 401 |
| `AC6_concurrent` | Concurrencia | ✅ 2 llamadas → 200/200 |
| `AC4_isolation` | Solo allowlist | ✅ read-only enforced |
| `AC5_close_under_5s` | Lifecycle | ✅ SIGINT → **218 ms** |
| `AC5_lock_released` | Owner lock | ✅ `serve.lock` liberado |
| `AC5_no_orphan_socket` | Sin sockets huérfanos | ✅ puerto cerrado |

## Diseño (qué se reutilizó del MCP, qué se añadió)

| Componente | Origen |
|---|---|
| `dispatcher_read` | **`handlers.REGISTRY`** — el mismo mapa que MCP stdio; `spec.fn(**kw, ctx=ctx)` |
| Serialización | **`_out_fields`** (CortexOUT → dict) — idéntica a `arqux status --json` |
| Permisos | **`PermissionContext.check`** — misma regla `CONDITIONAL_MUTATING` que stdio |
| Estáticos | sirve `dist/` del C1-A existente |
| Nuevo | `serve_ui.py` (ThreadingHTTPServer loopback) + `ServeLock` (owner lock `.arqux/serve.lock` + heartbeat) + bootstrap token por stderr |

**32 handlers** de lectura en `READ_ALLOWLIST` cubren los 7 espacios (workspace, proyectos, ciclos, blueprints, tareas, cortex, timelog, evidencia, issues, skills, identidad, loops, sesión).

## Prohibiciones honradas (§12.2)

- ❌ Ninguna acción mutante — `POST/PUT/DELETE/PATCH` → 403 antes de rutar.
- ❌ Sin proceso servidor externo — el listener vive dentro de `arqux serve-ui`.
- ❌ Sin tráfico externo — loopback `127.0.0.1`, `connect-src 'self'`.
- ✅ stdout limpio — token+URL a stderr (RNF-01).

## Tests

- `tests/test_c1b_serve_ui.py` — **7/7** (equiv, 403, allowlist, lock refusal, stale reclaim, token).
- `npm run verify:c1b` — **13/13** reproducible.
- Suite completa ARQUX — **3281 pass, 0 regresiones**.

## Empaquetado

`arqux-1.0.0-py3-none-any.whl` incluye `serve_ui.py` + `cli.py`. Rollback = `pip install arqux==<versión previa>`.

## Datos vivos (overlay) — verificado en navegador

`/api/snapshot` regenera el **esquema completo** del snapshot (18 secciones) en vivo
desde los handlers de lectura — no el fixture horneado. `live:true`,
`generated_at`=ahora.

El frontend (`bootLive` en `app.mjs`) reconstruye **todo** el modelo con
`buildData(live)` — no solo badges — y las vistas leen `currentData` (la fuente
activa). Prueba concluyente en navegador: **CYCLE-19 renderizado abierto**, y el
snapshot horneado termina en CYCLE-18 → solo datos vivos.

Métricas reales servidas (Inicio):
- 18 proyectos listados · 39 raíces gobernadas · 5 bloqueos · 4/5 controles pass · 7 identidades
- `arqUX`: 19 ciclos (2 abiertos) · 218 BLPs (done:193, in_progress:4, blocked:5, draft:4, ready:1, cancelled:11) · 84 tareas (done:71, open:9) · 854 eventos · 225 lecciones · 7 skills · 1 loop · 28 agentes
- 3 señales de deriva vivas computadas (multi-open CYCLE-18/19, foco-stale, projects_index ausente)

Secciones pobladas en vivo: `workspace`, `arqUX`, `projects` (escaneo de raíces
gobernadas + `cycle.list` por proyecto), `identities` (`identities/*.cortex` +
`identity.get`), `knowledge` (`skill.list`, `loop.list`, `project.lessons`),
`governance.health` (checks reales: meta_brain, manifest, serve_lock, active_brain),
`sessions` (`session.context.get`), `events` (`evidence.list`), `cycles`
(`cycle.list`+`cycle.current`), `blps` (`blueprint.list` por ciclo), `tasks`
(`task.list`), `intervention`/`drift` (derivados). `blpDetail`/`scenarios` se
devuelven honestos vacíos — sin handler vivo, la UI los marca.

Cambios para el overlay completo:
- `data.mjs`: `currentData`/`model` mutables, `resetData()` antes de rebuild,
  foco dinámico (`data.focus`) en vez de IDs horneados, links guardados.
- `views.mjs`: `snapshot`→`currentData`, `currentCycle`/`focusBP`/`blockedBP`→
  getters sobre `model`, `a`/`w`→funciones en render.
- `serve_ui.py`: `_live_snapshot` devuelve el esquema completo.

Bugs corregidos en esta verificación:
1. **Envelope `/api/*`**: `{tool, ok, data:{…}}`; `bootLive` leía `live.live` sobre el envelope → desenvelope `payload.data`.
2. **Orden badge/render**: badges parchados antes de `render(true)` se perdían → render primero.
3. **`blueprint.list` + `path=None`**: NOT_FOUND desde cwd=workspace → `path=proj_root` explícito (raíz resuelta por `project_status`).
4. **CSP meta `connect-src 'none'`** (build offline) bloqueaba el fetch → el portal reescribe a `'self'` al servir `index.html`.
5. **Modelo único**: `buildData` mutaba `D` sin reset → `resetData()` + foco/links dinámicos para no horneados.

## Aprobación

- **Heimdall** (seguridad/aislamiento): veredicto en nota BLP-007.
- **Arquitecto** (AC-10): pendiente.
