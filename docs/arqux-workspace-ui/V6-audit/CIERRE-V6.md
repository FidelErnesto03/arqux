# C1-B V6 — Informe de integración y estado de los hallazgos

**Base:** `arqux-workspace-ui-C1B-v031-actual.zip` (SHA-256 `44ec972e…f41`) · **Parche:** `arqux-c1b-v6-audit.patch` (SHA `5e0c7d45…2f32ef`) · **Norma:** `ArqUX_Informe_Auditoria_Humana_UX_C1B_V5.md` (F01–F37, A01–A35).
**Servidor real:** `127.0.0.1:43100`, token estable `.arqux/serve.token`. **Auditoría independiente:** PASS 12/12 puntos + 1 reserva + 1 dudoso (ver §4).

## 1. Qué se aplicó (intervención real, no rewrite)

- **Overlay V6** sobre `docs/internal/arqux-workspace-ui/C1-A-visual-v031`: `audit-state.mjs` nuevo, `app.mjs` reescrito (scope `{kind,project,cycle}`, `resourceStore`, `revokeRead`, `validateDrill`, popstate, tombstones, foco a h1, skip-link, métricas estáticas), `model.mjs` (timeout 15 s), `md.mjs` (allowlist http(s)), CSS (foco visible), tests nuevos.
- **Fix servidor (contrato):** `_drill_payload` devuelve `scope` = **relpath canónico** (`Manhattan/BEX`), no el basename. Sin esto, `validateDrill` rechazaba todo proyecto anidado (BEX, `EXPERTA/subproyectos/*`).
- **Fix cliente:** filtro de corpus para rutas **absolutas** (el servidor las devuelve así; el mock devolvía relativas → 0 hits reales).
- **Integración completada:** `task_read` real por **path scoped al ciclo** (`<proj>/.arqux/cycles/<C>`), reemplazando el stub "no demuestra selección inequívoca". `mcpCmd` de tarea pasa a referencia exacta `task.read` (no intención genérica).
- **F04 residual:** las 2 métricas agregadas sin subconjunto filtrable ("Ciclos abiertos globales", "BLP bloqueados globales") pasan a **estáticas**.

## 2. Matriz de estado (resumen)

| Grupo | Estado | Evidencia |
|---|---|---|
| **F01–F12 (P0)** | **Remediados y verificados en vivo** | curl + CDP: scope canónico anidado; aislamiento homónimos BLP-001/T-001 (3 proyectos, contenido distinto); anti-spoof `blueprint_read` echo `bp_id`/`cycle`; `task_read` exacto con timestamp; ocultar ≠ decisión (contador 5→5); 401/403/404/NOT_FOUND/TASK_AMBIGUOUS honestos; auth denied purga superficie; refresh conserva contexto y `content:`; métricas sin drill estáticas |
| **F13–F28 (P1 recorridos)** | **Parcial** | lazy scoped, inventarios por ciclo, issues con cuerpo+retry, lecciones LNG, sesiones timelog, comparador con drill-down, filtros foco/caret — verificados; *pendiente* deep link incidencia, relaciones tipadas, manifest/gates reales (no en snapshot) |
| **F29–F34 (P1 nav/a11y/perf)** | **Parcial** | pushState/popstate, tombstone, foco h1, skip-link, aria, contraste 33 pares, paginación 50; *pendiente* solo-teclado completo, lector pantalla, stress 5000/10 tabs, persistencia aprobada |
| **F35–F37 (P2)** | **Abierto** | exportación/series temporales requieren aprobación (A35) |
| **A01–A35** | **C: ~14; L/D: resto** | Los C verificados en vivo; los L (contrato real completo) y D (trabajo/decisión) quedan abiertos con motivo — ninguno declarado por mock |

## 3. Hallazgos del auditor independiente

- **PASS 12/12** puntos solicitados (tabla completa en `validacion/` + sesión de auditoría).
- **Reserva (precisada):** `task_read` con path de proyecto resuelve por *current cycle* (`latest`), no `TASK_AMBIGUOUS`. **Verificado:** es semántica documentada BLP-006 (`current cycle wins`, `latest` = último abierto); Manhattan tiene 4 abiertos → elige CYCLE-11 legítimamente y expone el `path` resuelto. La UI siempre envía ciclo explícito → no le afecta. **Estado:** comportamiento por contrato, no defecto de integración; se deja nota para el Arquitecto por si prefiere `TASK_AMBIGUOUS` también ante múltiples abiertos.
- **Dudoso:** traversal intra-workspace (`cycles/X/../../ARQUX`) normaliza y lee — solo se valida el boundary. La UI es inmune (rechaza `..` client-side). Riesgo menor, reportado.

## 4. Riesgos residuales declarados (abiertos, no cerrados)

- **`check:offline`** heredado V4 falla por diseño sobre C1-B (prohíbe todo `fetch`; C1-B requiere lectura viva `connect-src 'self'`). No se debilita: marcado `DEPRECATED` en BLP-010.
- **A10/A24:** resuelto — autenticación ambiental (cookie `SameSite=Strict` + `/api/session`, gated por `Sec-Fetch-Site`) reautentica cada apertura sin token visible, y el estado personalizado (tabs, favoritos, posición) persiste a nivel workspace en `.arqux/portal-state.json` vía `/api/portal-state` (única superficie de escritura, sin mutación de gobernanza). Verificado en navegador: reload restaura la vista con datos vivos.
- **A13/A30:** primera vista humana sin medir en resoluciones reales; responsive/zoom200/lector pantalla sin humano.
- **A16/A22:** manifest, gates, relaciones tipadas verificadas — no presentes en el snapshot ni en handlers actuales; requieren fuente real.
- **A32:** stress 5000 filas / 10 tabs / polling real sin medir.

## 5. Reversión

Restaurar `docs/internal/arqux-workspace-ui/C1-A-visual-v031` desde `arqux-workspace-ui-C1B-v031-actual.zip` y revertir los 2 hunks de `serve_ui.py` (`_drill_payload` scope). El paquete V6 permanece como artefacto en `docs/arqux-workspace-ui/V6-audit/`.

## 6. Veredicto

**Candidato de integración verificado sobre el servidor real; no release aprobado.** La aprobación definitiva corresponde al Arquitecto.
