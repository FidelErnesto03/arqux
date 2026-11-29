# REGLAS de higiene — ARQUX (BLP-010, T-4.2)

Aprobadas bajo delegación del Arquitecto (autonomía total hasta post-higiene). Heimdall veta reglas agresivas (AXM `security_vigilance` + `report_over_silence`).

## Principio rector
**Archive, nunca delete.** Nada se borra irreversiblemente en esta pasada. Todo residuo va a `archive/hygiene-2026-11-29/` íntegro y recuperable. El commit es separado y revertible.

## R1 — Residuo inequívoco → archivar
Mover a `archive/hygiene-<fecha>/` conservando ruta:
- Zips de parcheo/auditoría ya aplicados (`patch/*.zip`).
- Logs de ejecución (`*.log` trackeados).
- Coberturas por-BLP de ciclos **cerrados**.
- Documentos superseded por una versión posterior del mismo doc (`v0.3` → `v0.31`).
- Snapshots/prototipos reemplazados por el árbol fuente vigente.

**Condición:** el archivo no puede estar referenciado por un artefacto vigente (import, test, doc indexado, CI). Si lo está → reclasificar.

## R2 — Deprecado citado → marcar, no mover
- Front-matter `status: historical` + puntero al sucesor.
- Solo si sigue siendo útil como referencia.

## R3 — Descubribilidad → indexar
- Documentos vigentes sin enlace entrante (ADRs, análisis) → crear/actualizar índice que los exponga. **No** se archivan por estar huérfanos — la falta de índice es el defecto, no el documento.

## R4 — Filenames problemáticos → normalizar
- Nombres con espacios + unicode que git escapea → renombrar a ASCII seguro o archivar el snapshot.

## R5 — Derivados → regenerar, no editar
- Artefactos generados (`HANDLERS.md`, índices) → regenerar desde fuente, nunca parchear a mano.

## R6 — Residuo físico (no trackeado) → limpieza de disco
- `__pycache__/`, `*.egg-info`, `.pytest_cache`, `dist/` efímeros → `find -delete`. Opcional, cero riesgo, no afecta git.

## Bloqueado — NO es ajuste autónomo
- `src/` código vivo (0 muertos — nada que hacer).
- `.arqux/` gobernado, `AGENTS.md`, contrato público handlers.
- `archive/` previo, biblioteca `es/`+`en/` (gate de paridad).
- Borrado irreversible de cualquier archivo.

## Evidencia por acción
Cada movimiento se registra en `archive/hygiene-<fecha>/MANIFIESTO.md` con: ruta origen → destino, motivo, evidencia de no-referencia. Rollback = copiar de vuelta + `git revert`.
