# BLP-005 — Visor/editor universal de contratos CORTEX

> Evidencia de ejecución, 2026-12-06 · SES031 · ejecutor Alfred.

## Resultado

Los tres puntos que leían CORTEX comparten **un solo** visor, y la edición dejó de ser exclusiva de Identidad.

| Punto | Antes | Ahora |
|---|---|---|
| Conocimiento · Capacidades | `skillProjection` propio | `cortexContract` compartido |
| Agentes · Contrato | `identityCurated` + `viewbar` fuera de la barra | `cortexContract` compartido + acciones propias |
| Proyecto · Definición central | botones `primary` sueltos + markdown plano | `cortexContract` compartido |

Anatomía común verificada en vivo en los tres: `md-panel` con `[HCORTEX|CORTEX] · Índice · Filtros · ↻ Actualizar · Zoom`, panel de filtros `#contractFilters` **cerrado por defecto**, secciones `contract-section` colapsables, tarjetas `contract-entry` con `sigil-badge`, pastillas de sigilo y cuerpo completo.

## Piezas

- **`src/v5/cortex-contract.mjs`** (nuevo, puro): `parseGlossary`, `entryText`, `entryFields`, `normalizeCortex`, `summarize`, `modeToggle`, `filtersToggle`, `contractBody`, `entryCard`.
- **`src/v5/app.mjs`**: los tres puntos migrados; retirados `identityCurated`, `identityEntryCard`, `identityOmissions`, `skillEntryCard`, `skillEntryBody`, `skillGlossary` (≈300 líneas de duplicación eliminadas).
- **`src/arqux/serve_ui.py`**: `_EDITABLE_FIELDS` (allowlist declarativa), `_resolve_artifact_path` (ruta derivada en servidor), `_cortex_entry_update_payload`, y la ruta `POST /api/cortex_entry_update`.

## Edición gobernada

Allowlist medida sobre artefactos reales, no supuesta:

| Artefacto | Sigilos editables |
|---|---|
| identidad | AXM `body` · LIM `limit` · IDN `purpose` · DESC `body` |
| skill | IDN/AXM/SKL/OUT/FMT/HDL/DESC/ADA `body` |
| brain | AXM `body` · KNW `content` · LNG `lesson` · DESC `body` · HND `note` · LOOP `checkpoint` |

Cadena de garantías, idéntica a la excepción de identidad que ya existía: `confirm` obligatorio → `expected_sha256` del artefacto → `cortex.entry.update` → relectura y comparación → **rollback** si no coincide → `evidence.record` PULSE → **rollback** si la auditoría falla. La ruta la deriva el servidor desde `{kind, id}`; el cliente no envía paths.

## Verificación

| Comprobación | Resultado |
|---|---|
| `node --test tests/cortex-contract.test.mjs` | **10/10** |
| `npm test` (UI completa) | **159/159** |
| `pytest` completo | **3.639 passed** (1 deselect preexistente) |
| `tests/browser-nav.py` | 7 destinos + 9 deep-links, 0 fallos |
| `a11y:contrast` | **PASS** 33/33 |
| Negativos de seguridad (`test_blp005_cortex_editor_security.py`) | **6/6** |
| Vectores probados en vivo por HTTP | path inyectado, escape `..`, traversal de skill, sigilo `AUD`, sin confirmar, hash obsoleto, `GET` → **todos rechazados** |
| Edición real de punta a punta (UI) | POST 200 · `field=purpose` · auditoría **E-0266** · revertida en **E-0267** |
| Edición real de punta a punta (brain) | auditoría **E-0264** · revertida en **E-0265**, restauración exacta verificada |
| Rollback observado en vivo | una edición falló por auditoría y el artefacto quedó **intacto** |

## Capturas

`CORTEX-CONTRACT-{CAPACIDADES,CONTRATO,BRAIN}-{1440,390}.png` — los tres puntos, dos anchos.

## Corrección OUT-AUDIT de Heimdall — atribución

Heimdall auditó el BLP en solo lectura y encontró que las cuatro ediciones de prueba (`E_0264..E_0267`) quedaron con `agent:"anonymous"`. Cadena de custodia con hashes pero sin actor. Corregido en tres puntos acotados:

1. **`_portal_context(workspace)`** — el arranque ya no llama `PermissionContext.from_env()` a secas. Resuelve la identidad en este orden: `ARQUX_AGENT_ID` del entorno → identidad activa del workspace → `alfred` como default explícito. `anonymous` no se elige nunca. Verificado en el arranque real: `identity resolved to 'alfred'`.
2. **Guards en ambas rutas de escritura** — `_cortex_entry_update_payload` e `_identity_entry_update_payload` rechazan la operación si el contexto resuelve vacío o `anonymous`, **antes** de cualquier mutación: una escritura sin actor no es gobernable.
3. **`tests/test_blp005_audit_attribution.py`** — 7 tests: el resolver nunca produce anon, el arranque usa el resolver y no `from_env`, ambas rutas rechazan anonymous, el guard precede a toda escritura, rechazo verificado en ejecución, y el resolver devuelve una identidad real.

**Verificación en vivo tras el reinicio:** edición real → auditoría **E-0268 con `agent:"Alfred"`**, reversión → **E-0269**. Ya no hay `anonymous`.

| Comprobación | Resultado |
|---|---|
| `test_blp005_audit_attribution.py` | **7/7** |
| `test_blp005_cortex_editor_security.py` | **6/6** |
| `pytest` completo | **3.646 passed** |
| `npm test` · `a11y:contrast` · `browser-nav` | 159/159 · PASS 33/33 · 7+9 sin fallos |

## Hallazgos declarados
1. **Las skills del workspace están en formato antiguo.** `cortex.read` devuelve `PARSE_ERROR` sobre `.arqux/skills/*.skill.md` de la raíz del workspace (sin `$0:format`). El editor las **rechaza sin corromperlas**, pero la edición de skills no pudo verificarse en vivo con esas; sí por contrato y por tests. Merece su propio trabajo de migración.
2. **`evidence.record` exige una tarea existente en algún ciclo.** La tarea de auditoría quedó como constante de servidor (`_AUDIT_TASK_ID`), no elegida por el cliente.
3. **El portal amplió su superficie de escritura.** El docstring §7 declara ahora **dos** excepciones, con allowlist explícita. Es un cambio de frontera del producto y quedó registrado como tal.
4. **Validación humana de accesibilidad: pendiente de persona.** Nada de esta evidencia la sustituye.
