# INFORME de higiene profunda — ARQUX (BLP-010)

Fecha: 2026-11-29 · Ejecutor: Alfred · Supervisor autónomo: Heimdall · Delegación: Arquitecto (autonomía total hasta post-higiene).

## Resultado

**El código no estaba sucio; la higiene era documentación + artefactos generados.** 0 módulos muertos en `src/` (AST-verificado, todos importados). El ruido era docs superseded, artefactos de parcheo/auditoría, logs, prototipo V4 y documentos vigentes sin índice.

## Ejecutado (todo reversible — archive, nunca delete)

| Acción | Detalle |
|---|---|
| **Archivado** | 74 renames → `archive/hygiene-2026-11-29/` (2 zips patch/, 4 logs V6-validación, 4 dirs cobertura-BLP, `C1-A-prototipo` 51f, spec v0.3, `UX_Prototype_v4`, snapshot unicode). MANIFIESTO con motivo + evidencia por movimiento. |
| **Deprecado marcado** | `check-offline.mjs` → DEPRECATED (puerta V4 incompatible con C1-B por diseño; sucesor = harnesses V6). No eliminada, no debilitada. |
| **Descubribilidad** | `INDICE.md` creado — 5 ADRs + REAL-WORKSPACE-MODEL + THREAT-MODEL + UX-REFERENCE-ANALYSIS ya enlazados. Links internos rotos = 0. |
| **Filename normalizado** | `ArqUX Workspace UI — C1-A v0.31.html` → `C1-A-v0.31.html` (ASCII) en archive. |
| **Fix de gate** | L-SEC-02 falso positivo (token placeholder en `browser-v5.py`) → exención justificada en `test_release_secrets.py`. No se tocó el scanner ni el archivo. |
| **Residuo físico** | `__pycache__`/`egg-info`/`.pytest_cache` → 0 (find -delete; no trackeado, cero riesgo). |

## Verificación

| Check | Estado |
|---|---|
| Suite pytest | **3293 passed**, 2 skipped (faster_whisper ausente — preexistente) |
| npm test (workbench V6) | **54/54** |
| Residuo trackeado fuera de `archive/` | **0** |
| Links internos rotos | **0** |
| `src/` módulos | 51, todos vivos |
| Servidor V6 :43100 | vivo (snapshot ok tras limpieza) |
| Superficie de handlers | intacta (no tocada) |

## Pendiente explícito — bloqueado a tu regreso (no decidido)

- **Material interno en `docs/` público**: `arqux-workspace-ui` (ADRs, auditorías, análisis) vive en la biblioteca pública, contraviniendo la propia norma de `docs/README.md` ("material interno → ARQUX-internal/"). Moverlo es decisión de política de publicación, no higiene.
- Tests por-BLP (`test_blpNNN_*`) vs por-feature: reordenar la suite es refactor, no limpieza.
- Lo ya bloqueado de antes: cierre V6, persistencia (A10/A24/A27), exportación (A35), política `task_read`.

## Rollback

```bash
git revert <commit-higiene>        # revierte todos los archivados
# o por archivo:
git mv archive/hygiene-2026-11-29/<ruta> <origen>
```

## Loop heimdall_vigilancia

Activo y supervisando. Este informe es su primera pasada de referencia: el loop detectará residuo nuevo, refs rotas o deriva en próximas sesiones y aplicará la whitelist (residuo + reparación menor).
