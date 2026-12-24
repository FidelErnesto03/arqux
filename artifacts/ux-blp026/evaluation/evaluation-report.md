# Informe de evaluación no-experta — portal homologado (CYCLE-25)

**BLP-006 · CYCLE-25** · Evaluación sobre el portal homologado (BLP-001..005).
**Método:** ejecución del checklist `evaluation/non-expert-checklist.md` (E-1..E-6) mediante
recorrido heuristico-estructural verificable (pruebas `tests/ui_evaluation_blp006.test.mjs`,
`ui_mindmap_canvas`, `ui_states_tour`, `dom_reconcile_freshness`, snapshot vivo de solo
lectura). **Límite:** el agente no puede observar a una persona no-experta pensando en voz
alta; esos 6 criterios se verificaron por evidencia estructural/funcional y queda la
validación final del Arquitecto en el navegador.

## Resultado por tarea

| # | Tarea | Resultado | Evidencia | Señal observada |
|---|---|---|---|---|
| E-1 | «¿Cómo va el ciclo?» | **Éxito tras ajuste** | `StateMap` en `cycleVision()` y `blpVision()`: anillo con **%** (avance de blueprints / tareas §14), **bloqueados** con icono+texto y estado con icono+pill | **S-1:** antes el estado del ciclo se leía en chips/gmeta sin anillo de progreso → el «diagrama antes que tabla» fallaba |
| E-2 | «¿Qué es un blueprint?» | **Éxito** | Tour paso 2: «El modelo mental» explica proyecto→ciclo→**blueprint**→tarea→evidencia y lo dibuja con MindmapCanvas (`modelForest` sintético del portal) | Ninguna: el tour explica BLP como plan con tareas dentro del ciclo |
| E-3 | «Muéstrame el mapa» | **Éxito** | Presets N-1/N-2/Expandir, badges +/− (`data-mind-toggle`), `projectMap` recorre `children()`; snapshot vivo contiene **CYCLE-24 → BLP-026** | Ninguna: el mapa mental es encontrable y manipulable |
| E-4 | «¿Dónde está coordinación?» | **Éxito** | `tabsFor(p:)` incluye `['coordination','Coordinación']`; `viewTabs` único (`role=tablist`) | Ninguna: un solo conmutador de vista, ≤2 clics |
| E-5 | «¿Los datos están al día?» | **Éxito** | `FreshnessIndicator` (`freshnessState`/`freshnessMeta`) sobre `#sourceBadge`; vivo/anterior; sin `class="source-warning"` | Ninguna: sin banner que desplace |
| E-6 | «Trabaja mientras se actualiza» | **Éxito** | `renderBase` usa `diffPanels($('inner'), …)` (BLP-001); preserva scroll/foco/details; `dom_reconcile_freshness.test.mjs` 9 casos | Ninguna: el refresco no reemplaza ciegamente ni roba foco |

## Señales y triage

- **S-1 (E-1): ausencia de StateMap en ciclo/BLP** → *ajuste pequeño aplicado en este BLP*:
  nuevo `src/v5/state-map.mjs` (anillo SVG progreso + % + hechos icono+texto) integrado en
  `cycleVision()` (avance = blueprints hechos/total; bloqueados = `cl.blocked_blps`) y en
  `blpVision()` (avance = tareas §14). CSS `.state-map`/`.sm-*` con tokens y
  `prefers-reduced-motion`. WCAG: `role="img"` + `aria-label`, nunca solo color.
- Otras señales (duda de conmutadores, lectura de tabla, sorpresa por salto, mapa mental):
  **no presentes** — evidencia en tests E-2..E-6.
- **Deudas:** ninguna deuda de re-implementación. Queda como validación humana pendiente la
  sesión con persona no-experta real en voz alta (no ejecutable por el agente).

## Criterios de aceptación BLP-006

- [x] **CA-01:** checklist E-1..E-6 ejecutado sobre el portal homologado con resultado por
  tarea (tabla superior + `tests/ui_evaluation_blp006.test.mjs`).
- [x] **CA-02:** señales registradas y triageadas (S-1 → ajuste en este BLP; resto sin señal).
- [x] **CA-03:** ajuste fino (StateMap) aplicado y suite UI verde.
- [x] **CA-04:** informe de evaluación + conformidad por sobres OUT-TEC/OUT-AUDIT + CAs.

## Validación

- `node --check` de los módulos UI · `70 pytest` + `node:test` (nuevo
  `ui_evaluation_blp006.test.mjs` 6/6) · `scripts/check_surfaces.py` (176 handlers).
- Integridad: ajustes solo en `src/arqux/ui/static/` (+ test). Informe en `artifacts/`.
