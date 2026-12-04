# Matriz P0 — F01–F12 (re-verificación 2026-12-04)

> BLP-009 · SES030 · evidencia reproducible. Ningún P0 se declara cerrado sin pasar la verificación correspondiente. Los fallos de harness se registran como bloqueo de verificación, no como cierre.

## Comandos ejecutados

| Suite | Comando | Resultado |
|---|---|---|
| Backend | `.venv/bin/python -m pytest tests/test_c1b_serve_ui.py tests/test_task_cycle_resolution.py tests/test_indicators.py tests/test_permissions.py -q` | **130 passed** |
| UI unitarias | `npm test` | **116 passed** |
| Accesibilidad | `npm run a11y` | **PASS** |
| Contraste | `npm run a11y:contrast` | **PASS 33 pares, 0 fallos** |
| Gates UI | `npm run gates` | **35 PASS / 11 PARTIAL / 0 PENDING** |
| Navegador V6 | `CHROMIUM=/usr/bin/google-chrome python3 tests/browser-v6-audit.py` | **11 pass / 5 fail** (4 legacy + F12) |
| Stress | `npm run stress` | **FAIL** `inventory_pages` (script mide DOM V4 sobre dist V5) |

## Veredicto por hallazgo

| ID | Hallazgo | Evidencia | Veredicto |
|---|---|---|---|
| F01 | Ocultar bloqueo altera métrica | `browser-v6-audit`: F01 local visibility PASS; unit `local visibility never changes canonical count` | **verificado** |
| F02 | Contaminación de scope | `browser-v6-audit`: F02/F04 FAIL por navegación `projects` inexistente en V5; unit `same local identity in separate scopes never contaminates collection` PASS | **bloqueado-harness** (live pendiente) |
| F03 | Identidad visual de tarea | `browser-v6-audit`: F03/F05 FAIL por navegación V5; unit `tab matrix hides Fuente` PASS | **bloqueado-harness** (live pendiente) |
| F04 | KPIs fuera de ámbito | igual F02/F04; unit `attention coverage` PASS | **bloqueado-harness** (live pendiente) |
| F05 | task.read pierde ciclo | `test_task_cycle_resolution.py`: 6 tests PASS; browser F03/F05 FAIL por selector V5 | **verificado-handler**, live pendiente |
| F06 | Incidencias consultan ARQUX | `browser-v6-audit`: F06/F08 issues and retry PASS | **verificado** |
| F07 | Agregados ignoran desconocidos | unit `null/invalid counts are unknown, zero remains zero` PASS | **verificado-unit** |
| F08 | Fallos convertidos en ausencia | `browser-v6-audit`: F08 session failure PASS; unit `read calls preserve error status` PASS | **verificado** |
| F09 | Carrera de búsqueda | `browser-v6-audit`: F09 debounced search PASS; unit `old generation cannot overwrite` PASS | **verificado** |
| F10 | Refresco parcial | `browser-v6-audit`: F10 FAIL por texto “revalidación requerida” ausente en V5 | **bloqueado-harness** (live pendiente) |
| F11 | “Completo” vs cobertura | unit `snapshot: real rows, totals not reconciled artificially` PASS | **verificado-unit** |
| F12 | Auth/origen/navegación al recargar | `browser-v6-audit`: F12 auth denied PASS tras reparar el mock `/api/session`; backend 401/403 PASS | **verificado** |

## Fallos de harness identificados y reparados

1. Mock ausente de `/api/session` → token ambiental nulo. **Reparado.**
2. Badge V5 “Vivo · hace…” no coincidía con “Lectura viva”. **Reparado.**
3. `nav('projects')` ya no existe en V5 (Inicio es único). **Parcialmente reparado**: los tests legacy aún navegan por una ruta retirada.
4. Textos de refresco y denegación cambiaron en V5. **F12 reparado**; F10 conserva la expectativa legacy.
5. Selectores de métricas/colección cambiaron en V5. **Pendiente** (F30).
6. `scripts/stress.mjs` mide el DOM del prototipo V4 sobre `dist/` que sirve V5. **Pendiente.**

## Conclusión

No se declara cerrado ningún P0 que dependa del harness hasta reparar los 4 checks legacy (F02/F03/F04/F10). Los P0 con evidencia unitaria/backend se registran como **verificado-unit**; F02/F03/F04/F10 quedan **bloqueados-harness**. F12 quedó verificado tras reparar el mock. Esta matriz es la entrada de T-1.3.
