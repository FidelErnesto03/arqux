# Propuesta de evolución

## Etapa 0 — Correcciones urgentes (1-2 semanas)

| Objetivo | Hallazgos | Cambios propuestos | Dependencias | Riesgos | Criterios de aceptación | Comprobaciones |
|---|---|---|---|---|---|---|
| Restaurar confianza en navegación | H-001, H-010 | Corregir ruteo/estado activo de sidebar; agregar E2E para cada item y deep-link | Ninguna externa | Regresión en tabs/historial | Todos los items de nav abren vista correcta; solo uno activo; breadcrumb coherente | Playwright desktop/mobile, teclado. |
| Aclarar frescura | H-003 | Reemplazar badge estático por estado real `Vivo/Reconectando/Error/Sin token`; mostrar `generated_at` y “última lectura” | API snapshot | Falsa sensación de live | En live muestra timestamp real; en error no dice “vivo” | Simular 401/403/timeout. |
| Limpiar ruido técnico | H-007 | Ajustar meta CSP/header; consola limpia | `serve_ui.py` o HTML | Cambiar política CSP incorrectamente | Sin warning CSP en carga normal | Playwright console capture. |

## Etapa 1 — Alto impacto en comprensión (2-4 semanas)

| Objetivo | Hallazgos | Cambios propuestos | Dependencias | Riesgos | Criterios de aceptación | Comprobaciones |
|---|---|---|---|---|---|---|
| Mejorar primera experiencia | H-002, H-004 | Bloque “Estado ahora”; glosario inline para BLP/AC/HUMAN/PULSE; onboarding corto dismissible local en memoria | Contenido UX aprobado | Añadir ruido si no se dosifica | Usuario nuevo identifica propósito y pendiente en <30s | Test cualitativo rápido. |
| Priorizar atención accionable | H-005, H-009 | Sección “Requiere atención” arriba; colapsar distribuciones avanzadas; “siguiente acción sugerida/no determinada” con evidencia | Modelo de datos disponible | Sugerir acciones no respaldadas | Cada bloqueo visible indica estado, evidencia y acción o “no determinada” | Revisión por criterio ArqUX. |
| Hacer métricas interpretables | H-008, métricas | Definición, denominador, cobertura y fuente en tooltips/panel | Ninguna | Sobrecargar UI | Toda métrica principal tiene definición accesible | Auditoría de métricas. |

## Etapa 2 — Refinamiento y accesibilidad (2-6 semanas)

| Objetivo | Hallazgos | Cambios propuestos | Dependencias | Riesgos | Criterios de aceptación | Comprobaciones |
|---|---|---|---|---|---|---|
| Accesibilidad verificable | H-006 | Auditoría WCAG 2.2 AA manual; corregir foco, orden, nombres accesibles, reflow, contraste en estados | Acceso a lector de pantalla | Cambios visuales colaterales | Issues críticos/altos de a11y resueltos | NVDA/VoiceOver, teclado, zoom 200%. |
| Ergonomía de densidad | H-005 | Tablas compactas configurables, filtros persistentes en sesión, resumen antes de detalle | Diseño | Perder información visible | Tareas de búsqueda y comparación más rápidas | Prueba cronometrada. |
| Calidad continua | H-010 | Suite Playwright de rutas, deep-links, responsive, console, axe básico | CI | Tiempo CI | Pipeline falla ante regresión de navegación/a11y básica | CI verde. |

## Etapa 3 — Hipótesis futuras (requiere discovery)

| Idea | Valor potencial | Requisito previo | Riesgo |
|---|---|---|---|
| Vistas guardadas por rol | Acelera uso habitual | Definir roles/permisos y persistencia gobernada | Complejidad y privacidad. |
| Alertas/seguimiento de cambios | Detectar novedades sin escaneo completo | Modelo de eventos/diff confiable | Ruido/notificaciones falsas. |
| Comentarios/aprobaciones HUMAN en UI | Cerrar ciclo operativo | Diseño de mutación gobernada, auditoría, permisos | Alto: cambia naturaleza read-only. |
