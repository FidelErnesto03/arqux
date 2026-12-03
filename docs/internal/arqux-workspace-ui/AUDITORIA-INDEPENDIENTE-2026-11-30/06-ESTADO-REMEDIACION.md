# Estado de remediación — BLP-006

- **Ciclo:** CYCLE-19 · **BLP:** BLP-006 · **Ejecución:** autónoma autorizada por el Arquitecto (2026-11-30)
- **Base:** `master@4855db2` + cambios locales de esta ejecución.
- **Fuente:** `02-HALLAZGOS.md` y `05-BACKLOG-EJECUTABLE.md`.
- **Nota:** la carpeta de auditoría quedó versionada en git (commit `32a8320` en `master`, 38 archivos); AC-13 verificado el 2026-12-03.

## Matriz de estado

| Hallazgo | Sev | Conf | Prioridad | Lote | Owner | Estado | Evidencia | Pendiente |
|---|---|---|---|---|---|---|---|---|
| H-001 Claridad de "Proyectos" y estado activo | Alta | Media | P0 | 0 | Alfred | resuelto | Toggle de Inicio con `aria-pressed`/título; `navItem` activo solo por match exacto; `tests/browser-nav.py` 5/5 verde | — |
| H-002 Home densa / primer ingreso | Alta | Alta | P1 | 1 | Alfred | resuelto | Bloque "Estado ahora" arriba; distribución en `<details>` | Validación con 3 personas (AC-07) |
| H-003 Frescura ambigua | Alta | Alta | P0 | 0 | Alfred | resuelto | Estado único Vivo/Conectando/Error/Sin token con timestamp; Vivo verificado, error verificado, sin token verificado | — |
| H-004 Glosario insuficiente | Media | Alta | P1 | 1 | Alfred | resuelto | `<details class="glossary">` con BLP/AC/HUMAN/PULSE/meta-brain/LNG/KNW, accesible por teclado | — |
| H-005 Jerarquía visual compite | Media | Alta | P1 | 1 | Alfred | resuelto | "Estado ahora" primero; distribución secundaria colapsada | — |
| H-006 A11y no certificada | Alta | Media | P1/P2 | 2 | Alfred | parcial | `aria-pressed`, `role=status`, detalles accesibles, foco visible; contraste 33/33; 390 sin overflow | Validación humana (T-4.2) y axe no ejecutado |
| H-007 Warning CSP frame-ancestors | Baja | Alta | P0 | 0 | Alfred | resuelto | `workbench.html` sin `frame-ancestors` en meta; header HTTP lo conserva; consola limpia en `browser-nav.py` | — |
| H-008 Comparación interpretable | Media | Media | P1 | 1 | Alfred | resuelto | Aviso de no normalización y cobertura en `#compare` | — |
| H-009 Acción siguiente poco visible | Media | Media | P1 | 1 | Alfred | resuelto | Bloque expandido muestra "Siguiente acción … o no determinada" | — |
| H-010 Cobertura E2E insuficiente | Media | Alta | P0 | 0 | Alfred | resuelto | `tests/browser-nav.py`: 7 destinos, 9 deep-links, toggle Proyectos, consola | Integrar a CI si existe |
| H-011 (derivado) Latencia de `/api/snapshot` | Alta | Alta | P0 | — | Alfred | resuelto | Causa: recálculo completo por request bajo concurrencia. Fix: caché TTL 10 s + single-flight + stale-while-revalidate en `serve_ui.py`. Medido: 0.973 s en frío, 0.004 s en caché, 0.005 s al expirar TTL mientras refresca en segundo plano; badge "Vivo · ahora" | — |
| H-012 (derivado) Latencia de `cortex.corpus.query` | Alta | Alta | P0 | — | Alfred | resuelto | `rglob("*.cortex")` recorría `node_modules`/`.git`/`.venv`: 173.9 s para descubrir raíces de sesiones. Fix: `os.walk` con poda de directorios de dependencias/build. Medido: 0.36 s, mismas 104 sesiones; panel "Actividad de sesiones" OK | — |

## Ciclo de atención aplicado (8 fases)

| Hallazgo | 1 Intake | 2 Triage | 3 Confirmación | 4 Diseño mínimo | 5 Implementación | 6 Validación | 7 Documentación | 8 Cierre |
|---|---|---|---|---|---|---|---|---|
| H-001 | ✅ | ✅ P0 | ✅ toggle vs ruta | ✅ estado exacto | ✅ `navItem`/viewbar | ✅ browser-nav 5/5 | ✅ este archivo | ✅ resuelto |
| H-002 | ✅ | ✅ P1 | ✅ captura | ✅ Estado ahora | ✅ `statusNow` | ✅ 1440/390 | ✅ | ✅ |
| H-003 | ✅ | ✅ P0 | ✅ 3 estados | ✅ freshness() | ✅ badge/footer | ✅ error/sin token | ✅ | ⏳ live bloqueado |
| H-004 | ✅ | ✅ P1 | ✅ | ✅ glosario | ✅ `glossaryPanel` | ✅ teclado | ✅ | ✅ |
| H-005 | ✅ | ✅ P1 | ✅ | ✅ detalle colapsable | ✅ `<details>` | ✅ 1440/390 | ✅ | ✅ |
| H-006 | ✅ | ✅ P1/P2 | ✅ límite humano | ✅ a11y básica | ✅ aria/role | ✅ contraste 33/33 | ✅ | ⏳ humano |
| H-007 | ✅ | ✅ P0 | ✅ meta vs header | ✅ workbench.html | ✅ meta limpio | ✅ consola | ✅ | ✅ |
| H-008 | ✅ | ✅ P1 | ✅ | ✅ aviso | ✅ notice | ✅ captura | ✅ | ✅ |
| H-009 | ✅ | ✅ P1 | ✅ | ✅ texto honesto | ✅ párrafo | ✅ | ✅ | ✅ |
| H-010 | ✅ | ✅ P0 | ✅ | ✅ matriz | ✅ browser-nav.py | ✅ 5/5 | ✅ | ✅ |
| H-011 | ✅ | ✅ P0 | ✅ medición | ✅ caché TTL | ✅ `serve_ui.py` | ✅ 0.97 s / 0.004 s | ✅ | ✅ resuelto |
| H-012 | ✅ | ✅ P0 | ✅ medición | ✅ poda os.walk | ✅ `cortex_corpus.py` | ✅ 173.9 s → 0.36 s | ✅ | ✅ resuelto |

## Verificación ejecutada

| Comprobación | Resultado |
|---|---|
| `node --check src/v5/app.mjs` | OK |
| `node --test tests/*.test.mjs` | 111/111 pass |
| `npm run build:v5` | OK (24 proyectos, 215 BLPs en snapshot offline) |
| `npm run a11y:contrast` | PASS 33 pares, 0 fallos |
| `tests/browser-nav.py` (5 corridas) | 5/5 OK: 7 destinos, 9 deep-links, toggle, consola sin warning CSP |
| 390×844 | sin overflow horizontal |
| Meta CSP servido | sin `frame-ancestors`; `connect-src 'self'`; header conserva `frame-ancestors` |
| `/api/snapshot` (antes) | 200 pero 42.6–50.7 s → cliente aborta a 15 s (H-011) |
| `/api/snapshot` (después) | 0.973 s en frío, 0.004 s en caché, 0.005 s con TTL vencido (refresco en segundo plano); badge "Vivo · ahora"; pytest servidor 27/27 |
| `cortex_corpus_query` (antes) | 173.9 s para `timelog/SES`; el panel de sesiones abortaba a 15 s |
| `cortex_corpus_query` (después) | 0.363 s, mismas 104 coincidencias; panel "Actividad de sesiones" con 104 sesiones (82 cerradas, 22 abiertas) |

## Evidencia visual

- `CAPTURES/blp006-home-1440.png`
- `CAPTURES/blp006-home-proyectos-1440.png`
- `CAPTURES/blp006-attention-1440.png`
- `CAPTURES/blp006-compare-1440.png`
- `CAPTURES/blp006-home-390.png`

## Riesgos residuales

1. **H-011 (resuelto)**: caché TTL 10 s + single-flight en `serve_ui.py`; el portal muestra "Vivo" y responde en ~1 s en frío y ~0.002 s en caché. Riesgo residual: el TTL mantiene hasta 10 s de antigüedad, declarada por `generated_at`.
2. **H-006/T-4.2**: validación humana con lector de pantalla y participantes pendiente; no certificada.
3. **AC-07**: no se ejecutó prueba con 3 personas; la mejora de comprensión queda como hipótesis validada solo por inspección.
4. **AC-13 (resuelto 2026-12-03)**: la carpeta de auditoría quedó versionada en `master` (commit `32a8320`); AC-13 verificado en BLP-006.
