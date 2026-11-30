# Auditoría independiente — ArqUX Workspace UI

## 1. Ficha de auditoría

| Campo | Valor |
|---|---|
| Fecha | 2026-11-30 |
| Repositorio | `/home/vatrox/workspace/ARQUX` |
| Remoto | `https://github.com/FidelErnesto03/arqux.git` |
| Rama | `master` |
| Commit | `4855db2` (`ui: homologate session, event and knowledge views (BLP-005)`) |
| Estado del árbol | Limpio al inicio de la auditoría (`git status --short` vacío) |
| Aplicación auditada | Portal web embebido “ArqUX Workspace UI / V6 Intelligence Workbench” servido por `arqux serve-ui` |
| Código UI | `docs/internal/arqux-workspace-ui/C1-A-visual-v031/` (`src/v5`, `styles`, `dist`, tests, capturas) |
| Servidor/dispatcher | `src/arqux/serve_ui.py` |
| URL auditada | `http://127.0.0.1:43100/` |
| Comando observado del proceso | `/home/vatrox/workspace/ARQUX/.venv/bin/python -m arqux serve-ui --path /home/vatrox/workspace --port 43100 --watch-clients --static /home/vatrox/workspace/ARQUX/docs/internal/arqux-workspace-ui/C1-A-visual-v031/dist` |
| Token | Presente en workspace (`.arqux/serve.token`); usado solo en memoria para pruebas, no registrado |
| Navegador de prueba | Playwright Chromium headless, ejecutable `/usr/bin/google-chrome`, viewport 1440x900 / 1280x800 / 390x844 |
| Datos | Lectura viva del workspace local vía `/api/snapshot` y handlers allowlisted |

## 2. Veredicto ejecutivo

**Estado general: útil y prometedor, con brechas de confiabilidad percibida y ergonomía de orientación.** 

La aplicación ya ofrece una base sólida para inspeccionar gobierno de proyectos ArqUX: lectura viva, modelo por niveles, trazabilidad, evidencia, sesiones, conocimiento, comparación y medidas de seguridad razonables para un portal local read-only. No requiere un rediseño total. El mayor riesgo no es la falta de funciones, sino la posibilidad de que una persona no técnica o un usuario nuevo interprete mal el estado del sistema por la densidad, la terminología interna y algunos comportamientos de navegación/actualización.

## 3. Fortalezas que conviene preservar

1. **Modelo mental alineado con ArqUX.** La UI expone workspace, proyectos, ciclos, blueprints, tareas, evidencia, sesiones, identidades, conocimiento y gobierno, con rutas y drill-down. *Evidencia: capturas 01, 10, 19, 20; `src/v5/app.mjs`; snapshot vivo con 24 proyectos, 19 ciclos, 224 BLPs, 110 tareas, 1181 eventos reportados.*
2. **Límites de seguridad y lectura claros en arquitectura.** El servidor usa allowlist read-only, token, loopback, CSP y SameSite session cookie; la UI evita persistencia local y trata datos como lectura. *Evidencia: `src/arqux/serve_ui.py` allowlist/CSP; `IMPLEMENTACION-V5.md`; prueba API 403 a handler no allowlisted.*
3. **Honestidad en varios estados de datos.** Hay avisos de “datos no suministrados”, “ventana abierta ≠ tiempo productivo”, cobertura parcial y separación entre reportado/incluido. *Evidencia: capturas 05, 06, 07, 10, 18; `app.mjs` notices.*
4. **Trazabilidad con evidencia y raw redactado.** Eventos y sesiones permiten inspeccionar detalle y registro original bajo acción explícita; la redacción por clave/contenido es una mejora reciente. *Evidencia: `event-detail.mjs`, `session-detail.mjs`, `redact.mjs`, tests `ux2.test.mjs`.*
5. **Capacidad de comparación y drill-down.** Comparar proyectos, abrir ciclo/BLP, ver relaciones y consultar fuentes aporta valor real para seguimiento. *Evidencia: capturas 19, 20, 21.*

## 4. Principales obstáculos

1. **Orientación inicial insuficiente.** La home entra en un tablero denso con términos internos (`BLP`, `AC`, “meta-brain”, “raíces gobernadas”) sin una capa de explicación operativa para primer ingreso.
2. **Navegación inconsistente observada.** En el recorrido automatizado, al intentar ir a “Proyectos” la vista mostró “Fuentes y confianza”; la ruta directa `#compare/#attention/#ajustes` funcionó. Esto requiere confirmación manual, pero es un riesgo alto de confianza.
3. **Densidad/escaneo.** Las pantallas contienen mucha información y métricas; cuesta identificar “qué cambió, qué urge, qué hago ahora”.
4. **Señales de estado potencialmente ambiguas.** Badge “28 nov · snapshot” y CSP warning en consola pueden confundir aunque la lectura sea viva.
5. **Cobertura y accesibilidad no certificadas extremo a extremo.** Hay buenas prácticas (lang, skip link, landmarks, foco visible), pero faltan pruebas con lector de pantalla, estados de error reales y flujos con datos vacíos/parciales controlados.

## 5. Faltantes, sobrantes y riesgos

| Tipo | Elemento | Evaluación | Justificación |
|---|---|---|---|
| Faltante | Capa de onboarding contextual | Alta prioridad | Explicar qué es cada nivel y qué decisión habilita. |
| Faltante | Vista “qué cambió / qué requiere atención hoy” | Alta prioridad | La home tiene señales, pero no un resumen temporal/actionable claro. |
| Faltante | Estado global de frescura/sincronización | Alta prioridad | El usuario debe saber si ve vivo, cacheado, parcial o stale. |
| Faltante | Pruebas de accesibilidad humana | Alta | No se puede declarar conformidad WCAG; falta lector de pantalla. |
| Sobrante/riesgo | Duplicación de indicadores en home | Media | Varias tarjetas repiten conteos con distinta forma; puede saturar. |
| Sobrante/riesgo | Terminología interna sin glosario visible | Media | `BLP`, `AC`, `PULSE`, `meta-brain` exigen conocimiento previo. |
| Riesgo | Inconsistencia de navegación/ruteo | Crítica a confirmar | Si se reproduce, afecta tarea básica de exploración. |
| Riesgo | Mezcla de escalas/contadores | Media | Usuarios pueden comparar cifras sin entender denominador o cobertura. |

## 6. Decisiones más importantes

1. **Corregir y blindar la navegación primaria antes de añadir más visualizaciones.**
2. **Definir una jerarquía de “primero entiende, luego explora, luego audita”.**
3. **Hacer explícita la frescura, cobertura y procedencia en cada bloque clave.**
4. **Reducir carga cognitiva con resumen ejecutivo por nivel y glosario contextual.**
5. **Formalizar accesibilidad y pruebas de regresión visual/teclado en CI.**

## 7. Orden recomendado

1. **Urgente:** reproducir/corregir bug de navegación; revisar indicadores de frescura; corregir warnings/etiquetas engañosas.
2. **Alto impacto:** onboarding contextual, resumen “atención ahora”, glosario inline, simplificar home.
3. **Refinamiento:** consistencia visual de tablas/tarjetas, microcopys, performance percibida en cargas grandes.
4. **Hipótesis futura:** personalización por rol, vistas guardadas compartibles, alertas configurables; solo si hay modelo de permisos/auditoría.

## 8. Lo no verificable

- Uso real con usuarios finales (primera vez, usuario habitual, investigador) fuera de recorrido simulado.
- Accesibilidad con lector de pantalla (NVDA/VoiceOver) y usuarios con necesidades específicas.
- Comportamiento bajo datos de producción sensibles o volúmenes mayores a los del workspace actual.
- Mutaciones/endpoints write: no probados por alcance read-only y política de no afectar datos.
- Confirmación de que el bug de navegación observado en Playwright ocurre también en interacción humana.

## 9. Valoración por dimensión (juicio basado en evidencia disponible)

Escala: 1=crítico, 2=débil, 3=aceptable, 4=bueno, 5=sólido. No es métrica objetiva universal.

| Dimensión | Puntaje | Resumen |
|---|---:|---|
| Información y arquitectura | 3/5 | Buena cobertura de dominio; jerarquía densa y terminología interna. |
| Utilidad y toma de decisiones | 3/5 | Permite investigar; menos clara para decidir rápido. |
| Fidelidad al gobierno ArqUX | 4/5 | Buen mapeo a conceptos y evidencia; faltan aclaraciones de cobertura en algunos agregados. |
| Métricas y visualización | 3/5 | Hay métricas útiles; algunas requieren mejor definición y contexto. |
| Ergonomía/interacción | 3/5 | Navegable y rica; densidad y consistencia pueden mejorar. |
| Accesibilidad | 3/5 | Base técnica razonable; falta validación humana y cobertura completa. |
| Calidad funcional/confiabilidad | 3/5 | API read-only responde; hay señales de riesgo de navegación y warnings. |
| Lenguaje/comprensión | 3/5 | Preciso para expertos; exigente para recién llegados. |
