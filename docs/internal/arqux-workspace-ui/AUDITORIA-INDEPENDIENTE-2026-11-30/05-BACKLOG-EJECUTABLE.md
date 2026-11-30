# Backlog ejecutable para agente implementador

## T-001 — Corregir navegación a Proyectos y estado activo de sidebar
- **Objetivo y motivo:** Garantizar que la navegación primaria sea predecible (H-001).
- **Hallazgos relacionados:** H-001, H-010.
- **Ámbito probable:** `docs/internal/arqux-workspace-ui/C1-A-visual-v031/src/v5/app.mjs`, `tests/`.
- **Comportamiento actual:** Indicio observado: click en Proyectos puede llevar a vista inesperada o estado activo duplicado.
- **Comportamiento esperado:** Click en Proyectos abre inventario/detalle de proyectos; solo item activo; breadcrumb/aria-current correctos.
- **Restricciones:** No cambiar modelo de datos; mantener rutas existentes si ya hay deep-links.
- **Casos límite:** deep-link `#projects/#home`, recarga, historial atrás/adelante, mobile.
- **Criterios de aceptación:** Test E2E pasa para todos los items visibles de sidebar.
- **Pruebas apropiadas:** Playwright + test unitario de router/estado.
- **Dependencias:** Ninguna.
- **Preservar:** drill-down ARQUX/ciclo/BLP.

## T-002 — Estado de frescura unificado
- **Objetivo y motivo:** Eliminar ambigüedad sobre si los datos son vivos o snapshot (H-003).
- **Hallazgos relacionados:** H-003.
- **Ámbito probable:** `index.html`, `src/v5/app.mjs`, estilos.
- **Comportamiento actual:** Badge “28 nov · snapshot” y mensajes mixtos.
- **Comportamiento esperado:** Estado único con `Vivo/Reconectando/Error/Sin token`, timestamp, última lectura.
- **Restricciones:** No exponer token; no afirmar “actual” sin respuesta live.
- **Casos límite:** 401, 403, timeout, tab inactiva, refresco manual.
- **Criterios de aceptación:** Estados visuales y textuales coherentes en los 5 escenarios.
- **Pruebas apropiadas:** Playwright con mocking de `/api/snapshot`.
- **Dependencias:** Ninguna.
- **Preservar:** lectura manual/auto-refresh existente.

## T-003 — Glosario contextual inline
- **Objetivo y motivo:** Reducir curva de aprendizaje para BLP/AC/HUMAN/PULSE (H-004).
- **Hallazgos relacionados:** H-004.
- **Ámbito probable:** `audit-state.mjs`, componentes de tooltip/popover, vistas home/blp/agentes.
- **Comportamiento actual:** Glosario existe pero poco expuesto.
- **Comportamiento esperado:** Primera aparición por vista ofrece definición corta accesible por teclado.
- **Restricciones:** No bloquear lectura; no depender solo de hover.
- **Casos límite:** móvil, teclado, zoom 200%, screen reader.
- **Criterios de aceptación:** Definiciones accesibles con Tab/Enter/Escape.
- **Pruebas apropiadas:** Playwright + axe + revisión manual teclado.
- **Dependencias:** T-002 no requerida.
- **Preservar:** contenido técnico existente.

## T-004 — Bloque “Estado ahora” en Home
- **Objetivo y motivo:** Responder rápido qué requiere atención (H-002, H-005).
- **Hallazgos relacionados:** H-002, H-005, H-009.
- **Ámbito probable:** `app.mjs` `home()`, estilos.
- **Comportamiento actual:** Muchas tarjetas de igual peso.
- **Comportamiento esperado:** Primer bloque con salud, bloqueos/HUMAN, frescura, enlaces a evidencia.
- **Restricciones:** No ocultar métricas existentes; mover a secciones colapsables.
- **Casos límite:** sin bloqueos, datos parciales, error de carga.
- **Criterios de aceptación:** Usuario encuentra pendiente principal en primer viewport desktop/móvil.
- **Pruebas apropiadas:** snapshot visual, prueba de usabilidad rápida.
- **Dependencias:** T-002 recomendado.
- **Preservar:** acceso a comparativa y actividad de sesiones.

## T-005 — Matriz E2E de rutas y deep-links
- **Objetivo y motivo:** Evitar regresiones de navegación (H-010).
- **Hallazgos relacionados:** H-001, H-010.
- **Ámbito probable:** `tests/browser-v6-audit.py` o nueva suite Playwright.
- **Comportamiento actual:** Cobertura no exhaustiva de sidebar.
- **Comportamiento esperado:** Test recorre todos los destinos visibles, deep-links y atrás/adelante.
- **Restricciones:** No depender de datos mutables externos; usar snapshot controlado si es necesario.
- **Casos límite:** rutas inexistentes, entidad no disponible.
- **Criterios de aceptación:** Suite falla si cualquier item no carga vista esperada.
- **Pruebas apropiadas:** Playwright CI.
- **Dependencias:** T-001.
- **Preservar:** tests existentes.

## T-006 — Revisión de accesibilidad AA enfocada
- **Objetivo y motivo:** Cerrar brecha de accesibilidad no certificada (H-006).
- **Hallazgos relacionados:** H-006.
- **Ámbito probable:** HTML semántico, componentes interactivos, CSS foco/contraste.
- **Comportamiento actual:** Base razonable, sin validación humana completa.
- **Comportamiento esperado:** Hallazgos críticos/altos corregidos; checklist WCAG 2.2 AA documentada.
- **Restricciones:** No romper atajos existentes.
- **Casos límite:** modales, zoom, tablas, menú móvil.
- **Criterios de aceptación:** Navegación por teclado completa; sin trampas de foco; contraste AA.
- **Pruebas apropiadas:** NVDA/VoiceOver, axe, teclado, reflow 320px/200% zoom.
- **Dependencias:** Puede paralelizarse.
- **Preservar:** skip link y landmarks existentes.
