# INVENTARIO de higiene — ARQUX (BLP-010, T-4.1)

Generado por escaneo automático + clasificación manual. Fecha: 2026-11-29.

## Leyenda de clasificación
- **vigente** — referenciado por imports/tests/docs/CI; contrato activo.
- **deprecado** — sustituido pero aún citado o útil como referencia histórica.
- **residuo** — generado, huérfano o sobrante; candidato a `archive/hygiene-<fecha>/`.

---

## 1. Resumen ejecutivo

| Área | Archivos | Estado |
|---|---|---|
| `src/arqux/` (módulos .py) | 49 | **0 módulos muertos** — todos importados (AST-verificado). Código vivo. |
| `tests/` | 224 | Nomenclatura mixta por-BLP + por-feature; suite verde. Reorganización = refactor, fuera de alcance conservador. |
| `docs/` (total) | 453 | Mayor fuente de ruido: superseded, huérfanos sin índice, logs, residuo. |
| `docs/arqux-workspace-ui/` | 354 | Sub-árbol más denso; mezcla prototipo V4 (offline), V6, coberturas por-BLP, auditorías. |
| `archive/` | 34 | Archivo histórico previo (cleanup-1.0.0) — correcto, no tocar. |
| `patch/` | 2 zips | Artefactos de parcheo; candidatos a archivo como evidencia. |
| Residuo en disco | 194 `__pycache__` + `egg-info` | Bien ignorados (gitignore); sobrantes físicos, no trackeados. |

**Hallazgo clave:** el código NO está sucio — la higiene es un problema de **documentación y artefactos generados**.

---

## 2. Candidatos a RESIDUO (→ archive, nunca delete)

| Ruta | Motivo | Riesgo |
|---|---|---|
| `patch/ArqUX_C1B_V5_Parche_Completo.zip` | Artefacto de parcheo ya aplicado | ninguno — evidencia recuperable |
| `patch/ArqUX_C1B_V6_Parche_Auditoria.zip` | Artefacto de auditoría ya integrado | ninguno — evidencia recuperable |
| `docs/arqux-workspace-ui/V6-audit/validacion/*.log` (4) | Logs de ejecución de validación | ninguno — outputs, no fuente |
| `docs/arqux-workspace-ui/BLP-001-cobertura/` … `BLP-004-cobertura/` | Cobertura por-BLP de ciclos cerrados | bajo — histórico, archivable |
| `docs/ArqUX_UX_Prototype_v4.html` | Prototipo V4 superseded por C1-A/C1-B | bajo — referencia histórica |
| `docs/ArqUX_Workspace_UI_Diseno_v0.3_Especificacion_Maestra.md` | Superseded por v0.31 (mismo contenido +delta) | medio — conservar en archive como base |
| `docs/ArqUX Workspace UI — C1-A v0.31.html` | Filename con espacios+em-dash unicode (git lo escapea); snapshot superseded por el árbol fuente | bajo — renombrar o archivar |
| `docs/arqux-workspace-ui/C1-A-prototipo/` | Prototipo offline V4, reemplazado por C1-A-visual-v031 (V6, ahora en `docs/internal/arqux-workspace-ui/C1-A-visual-v031/`) | medio — es la base del bake-off; archivar como histórico |

## 3. Candidatos a DEPRECADO (marcar, no borrar)

| Ruta | Motivo | Acción |
|---|---|---|
| `docs/ArqUX_Workspace_UI_Diseno_v0.3_*` | vs v0.31 | front-matter `status: historical` + puntero a v0.31 (si no se archiva) |
| ADRs en `docs/arqux-workspace-ui/` (001–005) | huérfanos — sin índice que los enlace | **descubribilidad**: crear índice, no archivar |
| `UX-REFERENCE-ANALYSIS.md` + `-2.md` | dos análisis sin gemelo/índice | consolidar o indexar |

## 4. Vigente (no tocar)

- Todo `src/arqux/` (0 dead modules).
- `docs/internal/arqux-workspace-ui/C1-A-visual-v031/` — workbench V6 activo, servido en :43100.
- `V6-audit/` — paquete de auditoría + `CIERRE-V6.md` (recién entregado, evidencia viva).
- `docs/es/`, `docs/en/` — biblioteca normativa con gate de paridad bilingüe.
- Raíz (`AGENTS.md`, `ARCHITECTURE.md`, `HANDLERS.md`, etc.) — contrato y norma.
- `extensions/cortex-viewer/` — extensión vigente.

## 5. Residuo físico (no trackeado, limpieza de disco opcional)

- 194 `__pycache__/`, `*.egg-info`, `.pytest_cache`, `dist/` efímeros — ignorados por git; `find -delete` opcional, cero riesgo.

## 6. Excluido por contrato (intocable)

- `.arqux/` gobernado, `AGENTS.md`, contrato público de handlers, `archive/cleanup-1.0.0/` previo.
