# Manual de uso humano — C1-A v0.31 (workbench UX v4)

## Abrir

```bash
cd docs/internal/arqux-workspace-ui/C1-A-visual-v031
npm ci
npm run build
npm run demo
```

Abrí `http://127.0.0.1:<puerto>/`. La demo es local, efímera y no es el portal ArqUX.

## Navegar

- **Sidebar agrupado:** Espacio personal (Inicio, Mi intervención, Proyectos), Proyectos (ARQUX, Manhattan, CODEC-CORTEX), Conocimiento y control (Agentes, Conocimiento, Trazabilidad, Gobierno) y Favoritos.
- **Inicio:** «Tu atención, primero» (bloqueo + discrepancias), métricas con fuente, proyectos con actividad y señales de ARQUX.
- **Pestañas:** cada una guarda su propio recorrido; `←` `→` navegan esa pila, `+` abre pestaña nueva (Ctrl+clic en cualquier item también) y `×` cierra.
- **Breadcrumb:** la barra superior muestra la ruta canónica completa (p. ej. `Workspace / Proyectos / ARQUX / Ciclos de ARQUX / CYCLE-15 / BLP-015`); cada tramo es clicable.
- **Vistas por entidad:** `Resumen` (métricas, contenido, avisos), `Relaciones` (grafo de 3 columnas: contenedores | actual | contenido y vínculos; línea continua = pertenencia, discontinua = contextual) y `Fuente y trazabilidad` (procedencia declarada).
- **Inventarios:** colecciones grandes paginadas de a 20, con filtro por estado/procedencia y búsqueda local; cada fila declara `Documento` (dato del snapshot) o `Muestra` (fixture de volumen).
- **Vista rápida:** inspector lateral con estado, conexiones y fuente; `Esc` lo cierra.
- **Búsqueda global:** `Ctrl+K` (o ⌕); recientes y favoritos sin tipear; flechas para elegir, Enter para abrir.
- **Favoritos:** `☆ Guardar` en una entidad; aparece en el grupo Favoritos y en `?fav=` de la URL.
- **Tema:** botón `◐`; claro/oscuro, serializado en `?theme=`.
- **Atajos:** `Ctrl+K` buscar · `Alt+←`/`Alt+→` atrás/adelante · `Esc` cerrar vista rápida o diálogo · `?` ayuda.

## Qué mirar

1. Inicio: atención primero, métricas con provenance, señales de ARQUX.
2. Proyectos: inventario jerárquico + nota de reconciliación 21/18/22.
3. Mi intervención: BLP-015 bloqueado, deriva visible, decisión **simulada** con motivo obligatorio.
4. Agentes: 7 identidades vigentes, sesión SES024 sin total productivo, provenance histórica (hermes).
5. Conocimiento: 220 lecciones, 7 skills, 1 loop (solo cardinalidades — contenido «no suministrado»).
6. Trazabilidad: 665 eventos; actores `anonymous` marcados «Actor no registrado».
7. Gobierno: salud 7/0/2, políticas, reconciliación y deriva D-01…D-08.

## Límites

- Sin mutaciones, sin MCP real, sin HMAC-required ni C1-B.
- Datos del snapshot real-shape; no se usan datos productivos nuevos.
- **Sin persistencia:** nada se guarda en el navegador; favoritos/tema/recorridos viven en la URL y en memoria de sesión.
- La aprobación UX formal con participantes queda pendiente si no hay disponibilidad; no se sustituye por autoevaluación.
