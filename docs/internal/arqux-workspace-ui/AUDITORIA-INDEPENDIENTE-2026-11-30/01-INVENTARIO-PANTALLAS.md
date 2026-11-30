# Inventario de pantallas, recorridos y funcionalidades

## 1. Inventario de rutas/vistas observadas

| Ruta/hash | Pantalla | Propósito observado | Estado probado | Evidencia | Resultado |
|---|---|---|---|---|---|
| `/?token=...` | Home / Tu espacio de trabajo | Resumen de workspace, indicadores, actividad de sesiones, señales, distribución, reconciliación, confianza. | Carga viva desktop 1440x900 | `01-home-desktop.png`, `02-home-scroll.png` | Observado. Densa pero informativa. |
| `#attention` | Mi intervención | Bloqueos, decisiones HUMAN confirmadas, incidencias abiertas por proyecto. | Navegación directa por hash | `24-attention.png` | Observado. Útil; depende de entender semántica de “HUMAN”. |
| `#agentes` / botón Agentes | Agentes e identidades | Identidades workspace, sesiones, actividad. | Click en nav | `05-agentes.png` | Observado. |
| `#conocimiento` | Conocimiento | Lecciones, conocimiento consolidado, skills, loops. | Click en nav | `06-conocimiento.png` | Observado. Paginación/progresivo visible en implementación; detalle parcial. |
| `#trazabilidad` | Trazabilidad | Eventos incluidos, filtros, límites de verificación. | Click en nav | `07-trazabilidad.png` | Observado. |
| `#gobierno` | Gobierno / Salud y políticas | Controles, distribución de salud, políticas/integración. | Click en nav | `08-gobierno.png` | Observado. |
| `#sources` / `#fuentes` (según UI) | Fuentes y confianza | Procedencia de datos y confianza. | Click en nav y hash | `23-sources.png` | Observado; también apareció en navegación inesperada. |
| `#compare` | Comparar proyectos | Comparación lado a lado. | Hash directo | `21-compare.png` | Observado. |
| `#issues` | Incidencias | Listado/incidencias. | Hash directo | `22-issues.png` | Observado. |
| `#ajustes` | Ajustes | Preferencias locales. | Hash directo | `25-ajustes.png` | Observado. |
| Proyecto ARQUX | Detalle de proyecto | Indicadores, conocimiento, ciclos, BLPs, tareas, fuentes. | Click en sidebar ARQUX | `10-project-arqux.png`, `18-arqux-project.png` | Observado. |
| `CYCLE-19` | Detalle de ciclo | Estado, compuertas, BLPs/tareas, manifiesto. | Click desde proyecto ARQUX | `19-cycle19.png` | Observado. |
| `BLP-005` | Detalle de blueprint | Contrato, gates, tareas, AC, evidencia, raw. | Click desde ciclo 19 | `20-blp005.png` | Observado. |

## 2. Funcionalidades observadas

| Funcionalidad | Ubicación | Evidencia | Estado |
|---|---|---|---|
| Carga viva desde `/api/snapshot` | Home y vistas | Respuesta API 200, `live:true`, `generated_at` | Observado/confirmado. |
| Navegación por sidebar | Global | `browser-audit.json`, capturas | Parcial: algunos destinos funcionaron; “Proyectos” tuvo comportamiento inesperado. |
| Breadcrumb/ruta | Header | `crumb` aria-label presente | Observado. |
| Búsqueda global | Botón `Buscar todo Ctrl K`, Ctrl+K | `16-keyboard-focus.png`, `17-search-open.png` | Observado apertura. Cobertura de resultados no exhaustiva. |
| Inspector/vista rápida | Panel lateral | `#inspector` existe, oculto por defecto | Observado existencia; interacción limitada. |
| Tabs/historial | Barra de pestañas | Código `app.mjs` maneja tabs; no recorrido exhaustivo | Confirmado en código, parcialmente observado. |
| Comparación de proyectos | `#compare` | `21-compare.png` | Observado. |
| Filtros en trazabilidad | Trazabilidad | Captura `07-trazabilidad.png` | Observado visualmente. |
| Detalle de sesión/evento/conocimiento con raw plegado | Módulos v5 | Código y tests `ux2` | Confirmado en código/tests; no inspeccionado cada caso en vivo. |
| Ajustes locales | `#ajustes` | `25-ajustes.png` | Observado. |

## 3. Recorridos realizados

### A. Primera entrada
- **Pasos:** abrir `/?token=...`, esperar carga, revisar home, scroll, abrir búsqueda.
- **Resultado:** la app carga y muestra tablero completo; el propósito general es inferible para alguien familiar con ArqUX, menos claro para un recién llegado.
- **Evidencia:** `01`, `02`, `16`, `17`.

### B. Usuario habitual
- **Pasos:** navegar por Agentes, Conocimiento, Trazabilidad, Gobierno; abrir ARQUX; abrir ciclo y BLP.
- **Resultado:** hay acceso a detalle y trazabilidad; se requiere bastante lectura para identificar cambios/prioridades.
- **Evidencia:** `05`-`08`, `10`, `18`-`20`.

### C. Investigación de problema
- **Pasos:** abrir Mi intervención, Fuentes y confianza, Incidencias, BLP-005.
- **Resultado:** BLP-005 ofrece gates/tareas/evidencia; Mi intervención y Fuentes ayudan, pero la cadena “alerta → causa → acción” no siempre es explícita.
- **Evidencia:** `20`, `22`, `23`, `24`.

### D. Accesibilidad básica
- **Pasos:** inspección rápida DOM, Tab, Ctrl+K, responsive 1280/390, zoom 200%.
- **Resultado:** hay `lang=es`, skip link, `main/nav`, foco visible en botón buscado, sin imágenes sin alt; falta validación manual profunda.
- **Evidencia:** `13`, `15`, `16`, `17`, `browser-audit.json`.

## 4. Estados no probados o parcialmente probados

| Estado/escenario | Motivo | Riesgo |
|---|---|---|
| Datos vacíos / proyecto sin ciclos / sin eventos | No se forzó dataset vacío; requeriría fixture aislado | Medio: empty states pueden ser ambiguos. |
| Errores de red/401/403 en UI viva | Solo verificado 403 por API directa; UI requiere simulación controlada | Alto: manejo visible al usuario importa. |
| Carga lenta / payload grande | Workspace actual es el disponible | Medio. |
| Lector de pantalla | No disponible en entorno | Alto para accesibilidad. |
| Interacción táctil real | Solo viewport móvil emulado | Medio. |
| Escrituras/mutaciones | Fuera de alcance y no permitido | N/A. |
