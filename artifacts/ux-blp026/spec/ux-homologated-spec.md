# Especificación de diseño homologado — portal ArqUX v5 + tour

**BLP-026 · entregable `spec/` · T-3.1 / T-3.2 / T-3.3 / T-3.4 / T-3.5** · ejecutora: hypatia
**Regla rectora:** **una decisión por dimensión** — sin menús de opciones abiertas. Fuente única de verdad = `tokens.css`. Principios: Nielsen, Gestalt (proximidad/empaquetado), carga cognitiva, WCAG 2.2, y la regla «un diagrama antes que mil palabras».

Esta spec es el **contrato** que el BLP de implementación materializa. El prototipo (`prototype/`) la demuestra.

---

## §spec.1 — Vocabulario de acciones (UNO)

**Decisión: 5 clases.** Todo lo demás (`.tinybtn`, `.link`, `.metric` navegable, `td button`, `preview` ↗, `.attnsig`, `.gatchip`, `.seg button` como conmutador, `.wb-*`, `.ob-*`) se normaliza a:

| Clase | Uso | Regla |
|---|---|---|
| `.btn-primary` | **la** acción dominante de la vista | máx. 1 por vista, siempre visible |
| `.btn-secondary` | acciones de apoyo | junto a la primaria o en fila de acciones |
| `.btn-ghost` | acciones de baja prominencia / «ver más» | sin borde fuerte |
| `.btn-icon` | acción solo-icono con `aria-label` | tooltip obligatorio |
| `.btn-danger` | destructivo | requiere confirmación inline |

**EntityHead** recibe una jerarquía fija: `[primary] [secondary] [ghost]* [icon]*` — nunca una fila de `.button` iguales sin prioridad.

## §spec.2 — Patrón de conmutación de vista (UNO)

**Decisión: un solo mecanismo por nivel.**

| Nivel | Mecanismo único | Sustituye a |
|---|---|---|
| Dominio | **Sidebar** (`.navbtn`) | — |
| Posición en jerarquía | **Breadcrumb** | `entityHead` «Subir» duplicado, selects de contexto |
| Pestañas de una entidad | **`.viewbar`/`viewTabs`** (role=tablist) | `.seg` como conmutador, `.row` de `.button primary`, `md-tools` como conmutación |
| Filtro **dentro** de una vista | `select`/`.seg` (no conmuta vista, solo filtra) | — (quedan, pero con rol de filtro) |

`viewTabs` es el único conmutador de «pestañas de contenido». `.seg` sobrevive **solo** como toggle binario/ternario de modo dentro de un panel (p.ej. HCORTEX/CORTEX), nunca para conmutar vistas. El `.row` de `.button primary` de coordinación se sustituye por `viewTabs`. Total de mecanismos: **de 13 a 4 roles** (sidebar / breadcrumb / viewTabs / filtro).

## §spec.3 — Sistema de layout por empaquetado (NO columnas fijas)

**Decisión: grid de empaquetado por contenido.** Los paneles ocupan el espacio que su contenido requiere en flujo, nunca `repeat(N, 1fr)` que deje huecos.

```css
.packing-grid{ display:grid; gap:var(--gap);
  grid-template-columns:repeat(auto-fit,minmax(var(--card-min,300px),1fr)) }
.packing-grid > .span-2{ grid-column:span 2 }   /* solo si el contenido lo exige */
```

- `auto-fit` por contenido → **sin celdas vacías**: `.donuts` (5 col con 4 KPI → hueco permanente) desaparece; cada tarjeta toma `minmax(--card-min,1fr)`.
- Paneles anchos (tablas, mapas, transcript) → `.span-2`/`.span-full` por semántica, no por posición.
- Reemplaza `.metrics` `repeat(4)`, `.donuts` `repeat(5)`, `.priority-grid` `repeat(3)`, `.identity-card-grid` `repeat(6)`, `.knowledge-circuit` `repeat(5)`, `.identity-form` `repeat(3)`.

### Fórmula de viewport útil (CA-05, OBS-01)

```
viewport_util(vista) = Σ área(tarjetas con contenido) / área(viewport de la vista)
objetivo ≥ 0.85 ; un «hueco» = celda de grid sin contenido renderizado
```
Medible por vista: `huecos = celdas_grid_vacías`; `util = 1 − (área_huecos/área_grid)`. `repeat(N)` fija con contenido < N produce util < 1 estructural; `auto-fit` produce util ≈ 1.

## §spec.4 — Modelo de navegación (PUML validado)

`diagrams/01-nav-model.puml` → `01-nav-model.svg` (validado, D1–D5):

```puml
@startuml state
' @name: blp026_s8_nav_model
' @description: Homologated navigation model - one switching pattern per level
' @category: ux-spec
' @tags: navigation,tabs,hierarchy
' @version: 1.0.0
!theme plain
title Modelo de navegación homologado - portal v5

state "Dominio sidebar" as HOME
state "Proyecto" as PROJ
state "Ciclo" as CYC
state "Blueprint" as BLP
state "Tarea" as TSK
state "Evidencia" as EVD

[*] --> HOME : sidebar / buscar
HOME --> PROJ : breadcrumb / tabla
PROJ --> CYC : contenedor
CYC --> BLP : contenedor
BLP --> TSK : contenedor
TSK --> EVD : contenedor

note right of PROJ
  UN patron de conmutacion por nivel:
  dominio -> sidebar | entidad -> breadcrumb | pestañas -> viewTabs
  filtro dentro de vista -> select/seg (no conmuta vista)
end note
@enduml
```

## §spec.5 — Modelo de componentes (PUML validado)

`diagrams/02-component-model.puml` → `02-component-model.svg` (validado, D1–D5):

```puml
@startuml component
' @name: blp026_s8_component_model
' @description: Homologated component contract - vocabulary+packing+freshness+mindmap
' @category: ux-spec
' @tags: components,contract,layout
' @version: 1.0.0
!theme plain
title Modelo de componentes homologado

[Sidebar nav] as NAV
[Breadcrumb] as CRUMB
[EntityHead: primary+secondary+ghost] as HEAD
[ViewTabs unico] as TABS
[PackingGrid auto-fit] as GRID
[FreshnessIndicator unico] as FRESH
[MindmapCanvas tidy-tree] as MIND
[StateMap] as SMAP
[EmptyState didactico] as EMPTY
[TableFallback] as TBL

NAV --> CRUMB
CRUMB --> HEAD
HEAD --> TABS
TABS --> GRID
GRID --> MIND
GRID --> SMAP
GRID --> EMPTY
GRID --> TBL
HEAD --> FRESH
@enduml
```

## §spec.6 — Estados (UN modelo: loading / vacío didáctico / error / fresco)

**Decisión:** un solo lenguaje de estados, reutilizable por vista.

| Estado | Patrón | Regla |
|---|---|---|
| **loading** | skeleton del contenedor (no banner que desplaza) | reserva la altura del contenido |
| **vacío** | `.empty-state` didáctico: icono + qué es + **acción sugerida** | nunca solo «Sin X» |
| **error** | aviso **inline** en el panel afectado + `.btn-secondary` reintentar | sin banner global que empuje contenido |
| **fresco** | ver §spec.8 (indicador único) | — |

WCAG: estado nunca por color solo → icono + texto + `.pill` con etiqueta.

## §spec.7 — Comunicación visual (diagrama antes que tabla)

**Decisión:** el estado del sistema se comunica con mapas/diagramas/grados, no con tablas crudas; la tabla es fallback accesible.

| Contenido | Mecanismo | Sustituye a |
|---|---|---|
| Estado de un ciclo/BLP | **StateMap** (anillo de estados + progreso) | `.donuts` sueltos, tablas de estado |
| Jerarquía proyecto→ciclo→BLP→tarea→evidencia | **MindmapCanvas** (§spec.9) | `.reltree` indentado, tablas de entidades |
| Relaciones/grafo | **MindmapCanvas / grafo navegable** (único) | `.reltree` + `.graph` + `.graphworld` (3 mecanismos → 1) |
| Serie/distribución | barra/donut con leyenda | tabla de conteos |

## §spec.8 — Contrato de refresco estable (directiva del Arquitecto)

**Decisión:** actualización sin saltos, con **un solo indicador de frescura**.

1. **Re-render preservador.** Nunca reemplazo ciego del `inner`. Actualización **diferencial** (patch por panel) o con **anclaje**: al refrescar se preserva `scrollTop`, el elemento con foco y los `<details>`/expansiones abiertas. Si un panel no cambió, no se re-renderiza.
2. **Indicador unificado de frescura** (`FreshnessIndicator`) — un punto en la topbar con estados `vivo` / `obsoleto` / `error` / `leyendo`, con `aria-live="polite"` y detalle bajo demanda (popover). **Sustituye** a: `source-warning` banner, `freshness()`, `sourceMode()`, `scopeStatus()` por proyecto, y los `notice()` de «lectura no disponible» dispersos.
3. **Transiciones sin desplazamiento.** loading/error se muestran en el indicador o en un contenedor de altura reservada (skeleton), **nunca** insertando/quitando un bloque que empuje el contenido. El aviso de «última lectura válida» es un atributo del indicador, no un banner.
4. **Respeto al usuario.** El refresco automático no roba foco ni mueve lo que se lee/escribe; `refresh` silencioso actualiza datos en sitio (como un dashboard), no reconstruye la vista.

## §spec.9 — Mecanismo de mapa mental (patrón de corpus)

**Decisión:** las jerarquías de entidades y el grafo de relaciones se representan como **mapa mental navegable en canvas** — un único mecanismo.

- **Qué lo usa:** `Relaciones` (jerarquía proyecto→ciclo→BLP→tarea→evidencia y relaciones verificadas), `Coordinación` (grafo de rooms/handoffs), vista `Mapa` del proyecto.
- **Layout `tidy-tree` determinista** (izquierda→derecha): hojas en filas secuenciales, padre centrado en sus hijos; **posiciones derivadas de la estructura, no absolutas** — encaja con el principio de empaquetado (§spec.3).
- **Tarjetas por nodo** (tag/label/sub) con estilo por `kind` + **leyenda**; conectores bezier.
- **Badges +/−** y **presets de nivel** (`N-1`/`N-2`/expandir) — progressive disclosure.
- **Colapso persistente** — la rama colapsada se recuerda entre cargas.
- **Cascada de acciones** — clic en nodo = acción con cascada padre→hijo cuando el dominio lo soporte (p.ej. abrir todos los hijos cargados); gris = disponible sin cargar.
- **pan/zoom/fit** — navegación de superficie; `fit` reencuadra al contenido.
- **Accesibilidad:** el mapa mental se acompaña de `TableFallback` (misma data como árbol de texto) para lectores de pantalla y para `prefers-reduced-*`.

## §spec.10 — Onboarding didáctico (tour)

**Decisión:** el tour enseña el **modelo mental** antes que la mecánica.

1. Qué es el espacio de trabajo → **proyecto**.
2. El modelo `proyecto → ciclo → blueprint → tarea → evidencia` dibujado con el **mapa mental** (no texto) — «un diagrama antes que mil palabras».
3. Qué ve el usuario (estado de un ciclo en un StateMap) y qué NO hace (solo lectura).
4. Dónde pedir ayuda.
Regla: el tour usa el **propio portal como ejemplo** (un proyecto sintético del usuario), no un dominio ajeno — didáctico para quien nunca tocó gobernanza, proyectos ni agentes IA.

## §spec.11 — Fuente única de tokens

**Decisión:** `tokens.css` es la **única** fuente de color/espaciado/tipografía/radio/sombra. `workbench-v5.css`/`workbench-v8.css` consumen variables; `app.css` (v4) queda fuera del portal. Se elimina el `:root` duplicado divergente y el CSS dormido (`.priority-grid`,`.statusnow`,`.donut-grid`,`.graph`,`.relempty`).

---

## Resumen de decisiones (una por dimensión)

| Dimensión | Decisión |
|---|---|
| Acciones | `.btn-primary/secondary/ghost/icon/danger` (5) |
| Conmutación | sidebar + breadcrumb + `viewTabs` único + filtros (4 roles) |
| Layout | `packing-grid` auto-fit por contenido (sin `repeat(N)` con huecos) |
| Estados | skeleton/vacío didáctico/error inline/fresco-único |
| Refresco | re-render preservador + indicador unificado + sin layout-shift |
| Comunicación visual | StateMap + MindmapCanvas + grafo único (tabla = fallback) |
| Onboarding | modelo mental con mapa mental sobre el propio portal |
| Tokens | `tokens.css` fuente única |
