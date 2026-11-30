# Registro de hallazgos

Escala de severidad: crítica, alta, media, baja. Confianza: alta, media, baja. Esfuerzo: S, M, L (orientativo).

## Fortalezas

### F-001 — Modelo de dominio visible y navegable
- **Tipo:** fortaleza.
- **Dimensión:** información, utilidad, gobierno.
- **Ubicación:** Home, Proyecto ARQUX, CYCLE-19, BLP-005. `src/v5/app.mjs`, `src/v5/model.mjs`.
- **Evidencia:** capturas `01`, `10`, `18`, `19`, `20`; snapshot vivo con proyectos/ciclos/BLPs/tareas/eventos.
- **Observación:** La app representa niveles reales de ArqUX y permite drill-down.
- **Impacto:** Facilita investigación y comprensión del estado de gobierno.
- **Recomendación:** Preservar la jerarquía y el patrón ficha→detalle→evidencia.
- **Validación:** Usuarios pueden ubicar un BLP y llegar a su evidencia en <=3 clics.
- **Severidad:** n/a. **Confianza:** alta. **Esfuerzo:** n/a.

### F-002 — Controles de seguridad read-only razonables
- **Tipo:** fortaleza.
- **Dimensión:** funcionalidad, gobierno, confiabilidad.
- **Ubicación:** `src/arqux/serve_ui.py`.
- **Evidencia:** `READ_ALLOWLIST`, token, CSP, SameSite cookie, `403` a `/api/unknown_handler`.
- **Observación:** La superficie HTTP está acotada a lectura y el portal embebido tiene controles básicos.
- **Impacto:** Reduce riesgo de mutación accidental o exposición amplia.
- **Recomendación:** Mantener allowlist deny-by-default y pruebas negativas.
- **Validación:** Intentos de handler no allowlisted/verbos no permitidos responden 403.
- **Severidad:** n/a. **Confianza:** alta. **Esfuerzo:** n/a.

### F-003 — Señales de honestidad sobre datos
- **Tipo:** fortaleza.
- **Dimensión:** datos, confianza.
- **Ubicación:** Agentes, Trazabilidad, Fuentes, fichas de detalle.
- **Evidencia:** capturas `05`, `07`, `23`; notices “ventana abierta ≠ tiempo productivo”, “No suministrado”.
- **Observación:** La UI evita presentar algunos ausentes como cero.
- **Impacto:** Reduce inferencias falsas.
- **Recomendación:** Extender este patrón a todos los contadores agregados.
- **Validación:** Revisión de métricas sin denominador/fuente.
- **Severidad:** n/a. **Confianza:** alta. **Esfuerzo:** n/a.

## Hallazgos

### H-001 — Navegación primaria inconsistente al acceder a Proyectos
- **Tipo:** problema/riesgo.
- **Dimensión:** funcionalidad, ergonomía, confiabilidad.
- **Ubicación:** Sidebar, botón “Proyectos”/lista de proyectos. `src/v5/app.mjs` navegación/render.
- **Contexto y pasos:** En Playwright, desde home cargar app viva; click en nav “Proyectos” (o equivalente observado). El script registró navegación a vista con h1 “Tu espacio de trabajo” y landmark breadcrumb “Fuentes y confianza” activo en algunos pasos; la apertura directa de ARQUX por sidebar sí funcionó.
- **Evidencia:** `browser-audit.json` (`nav_texts`, paso `project-arqux` muestra h1 `Tu espacio de trabajo`), captura `18-arqux-project.png`, log de intento de click compare desde contexto inesperado. **No reproducido manualmente por humano.**
- **Observación:** Hay indicio de ruteo/estado activo inconsistente.
- **Impacto:** Un usuario puede perder confianza o no encontrar el inventario de proyectos.
- **Causa probable:** Hipótesis: estado activo duplicado en sidebar (`Inicio` y `Fuentes y confianza` aparecen activos en dump) o manejo de vista `projects/home`.
- **Recomendación:** Escribir prueba E2E de navegación sidebar y corregir estado activo/ruta. Priorizar antes de nuevas features.
- **Resultado esperado:** Cada item de nav abre la vista esperada y solo un destino queda activo.
- **Validación:** E2E manual + Playwright: click Proyectos => listado/detalle de proyectos; breadcrumb y aria-current coherentes.
- **Severidad:** alta. **Confianza:** media. **Esfuerzo:** M. **Dependencias:** ninguna.

### H-002 — Home densa y poco orientada a primer ingreso
- **Tipo:** problema/oportunidad.
- **Dimensión:** información, utilidad, lenguaje.
- **Ubicación:** Home. `app.mjs` función `home()`.
- **Contexto y pasos:** Abrir home viva por primera vez.
- **Evidencia:** `01-home-desktop.png`, `02-home-scroll.png`.
- **Observación:** La pantalla muestra muchas tarjetas, contadores, términos internos y secciones simultáneas.
- **Impacto:** Usuario nuevo tarda en identificar propósito, estado y siguiente acción.
- **Causa probable:** Acumulación de indicadores útiles sin capa de resumen ejecutivo.
- **Recomendación:** Añadir bloque inicial “Estado ahora” con 3 señales: salud, bloqueos/HUMAN, frescura de datos; mover detalle a secciones secundarias.
- **Resultado esperado:** Primer scroll responde “qué es”, “cómo está”, “qué requiere atención”.
- **Validación:** Test de 5 segundos con 3 usuarios nuevos; >=80% identifica propósito y un pendiente.
- **Severidad:** alta. **Confianza:** alta. **Esfuerzo:** M.

### H-003 — Frescura de datos ambigua
- **Tipo:** problema/riesgo.
- **Dimensión:** datos, confiabilidad, lenguaje.
- **Ubicación:** Badge superior, footer, modelo de refresco. `index.html` badge estático “28 nov · snapshot”; `app.mjs` `sourceMode/renderSource`.
- **Contexto y pasos:** Cargar app viva; observar badge y textos de snapshot/fresco.
- **Evidencia:** `01-home-desktop.png`, `16-keyboard-focus.png`; snapshot API `generated_at 2026-11-30T22:19:51Z live true`.
- **Observación:** La UI mezcla señales de snapshot estático y lectura viva.
- **Impacto:** Puede llevar a desconfiar o a creer que los datos son actuales cuando no lo son.
- **Causa probable:** Restos de plantilla estática + evolución a live.
- **Recomendación:** Mostrar un único estado: `Vivo`, `Actualizado hace X`, `Reconectando`, `Error`, con timestamp y alcance.
- **Resultado esperado:** Usuario comprende frescura sin interpretar detalles técnicos.
- **Validación:** Pruebas con live, error, sin token, reconexión.
- **Severidad:** alta. **Confianza:** alta. **Esfuerzo:** S/M.

### H-004 — Terminología interna sin glosario contextual suficiente
- **Tipo:** problema.
- **Dimensión:** lenguaje, utilidad.
- **Ubicación:** Home, métricas, fichas BLP/tareas. `GLOSARIO` existe en `audit-state.mjs`, pero no se expone ampliamente.
- **Evidencia:** `01-home-desktop.png`, `20-blp005.png`; términos BLP, AC, HUMAN, PULSE, meta-brain.
- **Observación:** Se usan siglas y conceptos de ArqUX sin ayuda inline consistente.
- **Impacto:** Aumenta curva de aprendizaje y riesgo de interpretación errónea.
- **Causa probable:** UI diseñada cerca del modelo interno.
- **Recomendación:** Tooltips/“qué significa” en primera aparición por vista; glosario lateral contextual.
- **Resultado esperado:** Usuario nuevo entiende términos clave sin salir de la vista.
- **Validación:** Test con persona no ArqUX; definir 5 términos correctamente.
- **Severidad:** media. **Confianza:** alta. **Esfuerzo:** M.

### H-005 — Jerarquía visual compite con la tarea principal
- **Tipo:** oportunidad/problema.
- **Dimensión:** ergonomía, información.
- **Ubicación:** Home, Proyecto, Conocimiento.
- **Evidencia:** `01`, `02`, `06`, `18`.
- **Observación:** Muchas tarjetas con el mismo peso visual; “actividad de sesiones” y distribuciones compiten con atención/bloqueos.
- **Impacto:** Escaneo lento; se pasan por alto pendientes.
- **Causa probable:** Layout modular sin priorización por tarea.
- **Recomendación:** Definir 1 bloque primario, 2 secundarios, resto colapsable. Usar “ver detalle” progresivo.
- **Resultado esperado:** Menor tiempo para detectar pendientes.
- **Validación:** Cronometrar tarea “encuentre qué requiere atención”.
- **Severidad:** media. **Confianza:** alta. **Esfuerzo:** M.

### H-006 — Accesibilidad no certificada; falta validación humana
- **Tipo:** riesgo.
- **Dimensión:** accesibilidad.
- **Ubicación:** Global.
- **Evidencia:** `browser-audit.json` muestra buenas bases (`lang=es`, skip link, 1 main, 1 nav, 0 botones sin nombre, foco visible). No hay prueba NVDA/VoiceOver.
- **Observación:** Base técnica aceptable, pero insuficiente para declarar accesibilidad real.
- **Impacto:** Usuarios con tecnologías asistivas pueden encontrar barreras no detectadas.
- **Causa probable:** Validación automatizada limitada.
- **Recomendación:** Ejecutar auditoría manual WCAG 2.2 AA con lector de pantalla, teclado completo, zoom/reflow y contraste en estados.
- **Resultado esperado:** Lista de issues verificados y correcciones priorizadas.
- **Validación:** Checklist WCAG + sesión con usuario/experto.
- **Severidad:** alta. **Confianza:** media. **Esfuerzo:** M.

### H-007 — Warnings de consola/CSP y detalles de pulido técnico
- **Tipo:** problema menor.
- **Dimensión:** funcionalidad, confiabilidad.
- **Ubicación:** `index.html` meta CSP.
- **Evidencia:** consola: “The Content Security Policy directive 'frame-ancestors' is ignored when delivered via a <meta> element.”.
- **Observación:** Warning repetido en carga.
- **Impacto:** Bajo para usuario final; ruido para mantenimiento y auditoría.
- **Causa probable:** `frame-ancestors` en meta CSP.
- **Recomendación:** Mantener `frame-ancestors` solo en header HTTP; limpiar meta.
- **Resultado esperado:** Consola limpia en carga normal.
- **Validación:** Playwright sin console errors.
- **Severidad:** baja. **Confianza:** alta. **Esfuerzo:** S.

### H-008 — Comparación útil pero con riesgo de interpretación
- **Tipo:** oportunidad.
- **Dimensión:** métricas, utilidad.
- **Ubicación:** `#compare`.
- **Evidencia:** `21-compare.png`.
- **Observación:** Comparar proyectos es valioso; sin contexto, puede leerse como ranking.
- **Impacto:** Decisiones injustas entre proyectos con distinto alcance/madurez.
- **Causa probable:** Visualización comparativa sin guardrails.
- **Recomendación:** Añadir nota “comparación no normalizada por tamaño/madurez”, mostrar denominadores y cobertura.
- **Resultado esperado:** Comparación informativa, no punitiva.
- **Validación:** Usuario explica correctamente una diferencia.
- **Severidad:** media. **Confianza:** media. **Esfuerzo:** S.

### H-009 — Evidencia de trazabilidad abundante, acción siguiente poco visible
- **Tipo:** oportunidad.
- **Dimensión:** utilidad, ergonomía.
- **Ubicación:** Trazabilidad, BLP, Mi intervención.
- **Evidencia:** `07-trazabilidad.png`, `20-blp005.png`, `24-attention.png`.
- **Observación:** La app muestra bien qué pasó; menos claro “qué hacer ahora”.
- **Impacto:** Mayor tiempo para pasar de inspección a acción.
- **Causa probable:** Enfoque en auditoría/evidencia, natural en ArqUX.
- **Recomendación:** En cada bloqueo/gate, mostrar “siguiente acción sugerida” solo cuando esté respaldada por datos (o “acción no determinada”).
- **Resultado esperado:** Menos ambigüedad operativa.
- **Validación:** Prueba de tarea: desde BLP bloqueado, identificar próxima acción.
- **Severidad:** media. **Confianza:** media. **Esfuerzo:** M.

### H-010 — Cobertura de pruebas E2E no cubre rutas críticas observadas
- **Tipo:** riesgo de calidad.
- **Dimensión:** funcionalidad, confiabilidad.
- **Ubicación:** `tests/browser-v6-audit.py`, `tests/ux2.test.mjs`.
- **Evidencia:** existen tests, pero el recorrido independiente encontró indicios de navegación inconsistente no cubiertos por un caso explícito.
- **Observación:** La regresión visual/funcional puede pasar por alto rutas de navegación primaria.
- **Impacto:** Reintroducción de bugs de orientación.
- **Causa probable:** Cobertura centrada en componentes y no en flujo de sidebar completo.
- **Recomendación:** Añadir matriz E2E de navegación por cada item visible de sidebar + hash deep-link.
- **Resultado esperado:** Detección temprana de regresiones de ruteo.
- **Validación:** CI con Playwright en desktop/mobile.
- **Severidad:** media. **Confianza:** alta. **Esfuerzo:** M.
