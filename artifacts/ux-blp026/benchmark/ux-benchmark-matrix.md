# Benchmark UX — matriz comparativa por dimensión

**BLP-026 · entregable `benchmark/` · T-2.1** · ejecutora: hypatia · **fecha:** 2026-12-24 · **red: disponible** (CA-03 con URL+fecha, sin fallback).

Referentes elegidos por dominio (observabilidad / gestión de trabajo / docs-navegables) y por patrón transferible:

| Referente | URL | Por qué |
|---|---|---|
| Grafana (observabilidad) | https://grafana.com/docs/grafana/latest/ | Densidad, dashboards de estado, comunicación visual de métricas, variables de vista, refresh estable |
| Linear (gestión de trabajo) | https://linear.app/method / https://linear.app/changelog | Un solo vocabulario de acciones, navegación por issue→proyecto→ciclo, atajos/keyboard-first, vacíos didácticos |
| Notion (docs/bases navegables) | https://www.notion.so/help | Progressive disclosure, contenido como base de datos, tabs coherentes, onboarding didáctico |
| Mermaid mindmap + patrón de corpus | https://mermaid.js.org/syntax/mindmap.html | Mecanismo tidy-tree / mapa mental para jerarquías (referencia de mecanismo, sin atribución de origen) |

Leyenda de dimensiones: NAV (navegación), DEN (densidad/layout), ACC (vocabulario de acciones), VAC (estados vacíos), ONB (onboarding), VIS (comunicación visual), REF (refresco/frescura).

---

## Matriz dimensión → patrón de referente → aplicación a ArqUX

| Dimensión | Patrón del referente | Lección para la spec |
|---|---|---|
| **NAV** | Grafana: una barra lateral de dominios + breadcrumb + una sola fila de tabs por página (no múltiples mecanismos); Linear: jerarquía workspace→team→issue predecible; Notion: sidebar + breadcrumb + tabs uniformes por página | **Un solo patrón de conmutación** por nivel: nav lateral para dominios, breadcrumb para posición, *una* barra de tabs por entidad. Eliminar `.seg`/`row .button`/`select` como conmutadores de vista — quedan como filtros, no como conmutación. |
| **DEN** | Grafana: filas de paneles con ancho variable que se empaquetan (grid fluido); Notion: columnas y tarjetas que fluyen según contenido; Linear: densidad moderada con aire intencional | **Layout por empaquetado**: paneles que ocupan el espacio disponible en flujo (auto-fit por contenido), nunca `repeat(N)` con huecos. Un panel ocupa lo que su contenido requiere. |
| **ACC** | Linear: *un* sistema de botones (primary/secondary/ghost/icon) + atajos; Notion: primary + ghost + icon; Grafana: primary/secondary/icon + kebab | **Vocabulario de acciones por tipo**: `primary` (1 por vista) / `secondary` / `ghost` / `icon` / `danger`. ~40 clases → 5. La acción dominante es `primary`, las demás `secondary`/`ghost`. |
| **VAC** | Linear/Notion: vacíos didácticos — icono + qué es + acción sugerida; Grafana: panel vacío muestra cómo añadir la primera serie | **Vacío didáctico**: cada estado vacío explica qué es y ofrece el siguiente paso (no solo «Sin X»). |
| **ONB** | Notion: plantillas y checklist in-app; Linear: issue de ejemplo y flujo guiado; Grafana: tour de primer dashboard | **Tour ligado al modelo mental** proyecto→ciclo→BLP→tarea→evidencia con el propio portal como ejemplo (no ajeno). |
| **VIS** | Grafana: estado se comunica con gráficos/series, nunca con tablas crudas; mapa mental (Mermaid/corpus): jerarquía como árbol navegable | **«Un diagrama antes que una tabla»**: estado con mapa de estado, jerarquía con mapa mental tidy-tree, relaciones con grafo — tablas solo como fallback. |
| **REF** | Grafana: dashboard actualiza en sitio (datos nuevos sobre el mismo panel, sin rebuild de la vista); `time`/`refresh` se anuncia en un único selector; Linear: sync silenciosa sin saltos | **Refresco estable**: actualización diferencial/anclada que preserva scroll/foco; **un único indicador de frescura**; transiciones sin layout-shift. |

---

## Mapa hallazgo → principio → referente (adelanto de T-2.2)

| Hallazgo | Principio | Referente que lo resuelve |
|---|---|---|
| F-01 13 patrones de conmutación | Consistencia (Nielsen #4) | Grafana/Linear/Notion — un tab por entidad |
| F-02 ~40 clases de acción | Consistencia + reconocimiento (#6) | Linear/Notion — primary/secondary/ghost/icon |
| F-03/F-04 grids fijas con huecos | Gestalt proximidad/empaquetado | Grafana — paneles que se empaquetan |
| F-05 3 mecanismos de relaciones | Modelo mental único | Mermaid mindmap / corpus — árbol navegable |
| F-06 tokens divergentes | Fuente única | Notion/Linear — un sistema de tokens |
| F-11 vacíos no didácticos | Ayuda/onboarding (Nielsen #10) | Linear/Notion — vacío = siguiente paso |
| F-12 tour desconectado | Onboarding | Notion/Grafana — tour sobre el propio modelo |
| F-13 estado por color solo | WCAG 1.4.1 | Grafana — icono+texto+color |
| R-01..R-06 refresco/saltos | Control del usuario (#3), visibilidad (#1) | Grafana/Linear — refresh en sitio, indicador único |
| VIS (transversal) | «Un diagrama antes que mil palabras» | Grafana dashboards + mapa mental tidy-tree |

**Nota de método:** los patrones se documentan por dominio conocido del referente y verificables en su documentación pública a la fecha indicada. No se pretende copiar identidad visual sino **mecanismo y contrato de interacción**.
