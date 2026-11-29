# UX-RESEARCH-FINDINGS — estilo y facilidad intuitiva

> **Paréntesis de investigación.** No aplica cambios al prototipo, no cierra BLP-004.
> **Disparador:** feedback del Arquitecto durante la demo manual — «aún le falta estilo y facilidad intuitiva».
> **Método:** contraste entre referencias actuales de visualización/dashboards, v0.31 §8 y el estado observable de C1-A.

---

## 1. Fuentes consultadas

| Fuente | Aporte principal |
|---|---|
| Shneiderman, *The Eyes Have It* (vía Muzner/HCBravo) | «Overview first, zoom and filter, details on demand» |
| [G6 Design Guidelines](https://g6-v4.antv.vision/en/design/overview) | Cambiar de perspectiva revela patrones; graduar la información; pan/zoom, minimap y focus+context |
| [Cambridge Intelligence — UX in graph visualizations (2025)](https://cambridge-intelligence.com/blog/designing-intuitive-data-experiences-with-graph-visualizations/) | Anti-patrones **hairball**, **snowstorm** y **starburst**; controles predecibles; tooltips; no usar color como único canal |
| [NN/g — Dashboards: preattentive processing](https://www.nngroup.com/articles/dashboards-preattentive/) | Dashboard se lee de un vistazo; longitud y posición 2D para cantidad; color para categoría, no magnitud |
| [MIT Visualization Group — Cooperative dashboards (2024)](https://vis.mit.edu/pubs/cooperative-dashboards/) | H3 «es claro dónde empezar», H5 orden de lectura, H10/H12 estilo consistente, H27 guiar el siguiente paso, H30 breadcrumbs |
| [TechTarget — 10 dashboard principles (2025)](https://www.techtarget.com/news/10-dashboard-design-principles-and-best-practices/842372/) | Simplicidad, contexto de uso, evitar *cruft*, blancos para agrupar, paleta reservada |
| [Freeplane docs — first steps / hot keys](https://docs.freeplane.org/user-documentation/first-steps.html) | Convenciones de plegado `+/-` sólo en nodos con hijos, `Espacio` para plegar, flechas para navegar |
| v0.31 §8.1, §8.2, §8.9, §8.10 UI-01 | Reglas normativas propias (ver hallazgos) |
| `SHELL_WEB_V2_SPEC.md` (Conquistadores) | Hover con `translateY(-4px)` + sombra, tarjetas con radio generoso, items futuros visibles pero deshabilitados |

---

## 2. Hallazgos sobre C1-A

| ID | Hallazgo | Evidencia | Impacto | Severidad |
|---|---|---|---|---|
| **F-01** | **Starburst en Inicio:** una raíz `workspace` con ~21 proyectos radiando directamente. Es exactamente el anti-pattern «starburst» de la literatura | `inicio-1440x900-light.png`; `buildVisible` expande `ws:workspace` por defecto | El usuario no sabe por dónde empezar; alta carga visual | **Alta** |
| **F-02** | v0.31 UI-01 exige **cinco KPIs** y «una llamada principal por sección, no cuadrícula de botones equivalentes»; tenemos **seis KPIs iguales** y tres tarjetas equivalentes | `renderKpis()` 6 entradas; `renderModuleStrip()` 3 tarjetas | Incumplimiento normativo directo; sin jerarquía de acción | **Alta** |
| **F-03** | v0.31 §8.1: «Para muchos elementos, **agrupar, filtrar y expandir bajo demanda**». El lienzo muestra todo de una vez | `defaultExpanded()` + `maxDepth` | Rompe «overview → filtrar → detalle» | **Alta** |
| **F-04** | Etiquetas truncadas a 26 caracteres con `…` y **sin tooltip**: nombres largos quedan ilegibles | `renderers.mjs:linesFor()` | Pérdida de información; la literatura recomienda truncado inteligente + tooltip | Media-Alta |
| **F-05** | **Exceso de controles en la cabecera:** 2 selects + 5 botones + indicadores + búsqueda + tema + ayuda | `index.html` líneas 27–75 | «Don't overwhelm with too many features»; el botón de estados es de prueba, no de usuario | Media-Alta |
| **F-06** | **Sin affordances de interacción:** hover sólo cambia el borde; no hay transiciones de 120–220 ms ni elevación sutil | `app.css` (sin `transition` salvo reduced-motion y rail móvil) | v0.31 §8.2 exige movimiento breve; Conquistadores usa `translateY(-4px)` + sombra | Media (estilo) |
| **F-07** | Espaciado en `rem` arbitrarios (`0.6rem`, `0.75rem`, `0.8rem`) en lugar de la escala 4/8/12/16/24/32/48 px de v0.31 §8.2 | `app.css` completo | Ritmo visual irregular | Media (estilo) |
| **F-08** | Al hacer zoom con cámara se pierde el contexto global: no hay minimapa ni chip de overview | `renderers.mjs` cámara sin overview | G6 y la literatura sugieren minimap/focus+context | Media |
| **F-09** | Ayuda y atajos detrás de `?`, sin indicación inicial de qué gesto usar | `help-dialog` oculto | H3/H27: guiar el siguiente paso y el inicio | Media |
| **F-10** | Tres superficies de navegación visibles (rail, breadcrumb, banda de tarjetas); H3 pide un punto de partida claro | `index.html` + captura Inicio | Riesgo de duplicación visual | Baja |

**Nota positiva:** la dirección tomada en las últimas iteraciones (cromo único, colores sobrios, `+/-` por rama, retorno al origen) coincide con las recomendaciones. Lo que falta es **jerarquía y agrupación**, no más funciones.

---

## 3. Propuesta priorizada (P3, no aplicada)

| ID | Propuesta | Hallazgo | Impacto | Coste |
|---|---|---|---|---|
| **P3-A** | **Inicio como overview agrupado:** en vez de 21 proyectos radiando, agrupar por `registered / nested / sandbox / missing` y por ciclo activo; «Ver todos (21)» expandible y filtro por estado. Mantener el foco y la cámara | F-01, F-03 | Alto | Medio |
| **P3-B** | **Jerarquía normativa:** 5 KPIs (fusionar BLPs en el de ciclos), un CTA dominante «Requiere tu criterio →» con flecha y las otras dos señales como secundarias; mover «Conocimiento» a segunda lectura | F-02 | Alto | Bajo |
| **P3-C** | **Legibilidad y estilo:** `<title>` en cada nodo con etiqueta completa; truncado que no repita prefijos comunes; `transition` de 160 ms y elevación sutil en tarjetas/botones; escala de espaciado tokenizada 4/8/12/16/24/32/48 | F-04, F-06, F-07 | Alto | Medio |
| **P3-D** | **Cabecera con progressive disclosure:** dejar visibles lens, zoom/cámara, inspector y lista; agrupar selector de estado y renderer en un panel «Ajustes de vista» | F-05 | Medio | Bajo |
| **P3-E** | **Overview al navegar:** chip de minimapa o botón «Ver todo» cuando `C > 120%`, con clic para encuadrar | F-08 | Medio | Medio |
| **P3-F** | **Primer paso guiado:** coach mark de 3 pasos sobre el CTA, el nodo y el inspector, sin auto-init ni wizard | F-09, F-10 | Medio | Bajo |

**No proponer:** más colores, más KPIs, más botones en la cabecera, ni copiar el layout literal de Conquistadores (v0.31 §12.3).

---

## 4. Recomendación

**Aplicado el 2026-11-28:** P3-A, P3-B, P3-C, P3-D, P3-E y P3-F (el Arquitecto pidió «apliquemos todo»). Verificación en `EVIDENCIA.md` §P3: 29/29 tests, CDP de grupos/filtro/chip/guía, p0 60/60, capturas 140 PNG.

---

## 5. Resolución — superseded por la directiva UX v4 (2026-11-28)

El Arquitecto entregó `docs/ArqUX_UX_Prototype_v4.html` como **base normativa** («esta dinámica, UX y UI es lo que realmente estamos buscando»). Todo BLP-004 se re-arquitecturó sobre ese workbench (ver `docs/internal/arqux-workspace-ui/C1-A-visual-v031/V4-PORT.md`).

| Hallazgo de este análisis | Cómo lo resuelve el modelo v4 |
|---|---|
| F-01 starburst/hairball | El canvas con zoom desaparece: navegación por entidad + inventarios paginados; el grafo es acotado (8+12) y relacional, no de volumen |
| F-02 jerarquía | «Tu atención, primero» + métricas con fuente + grupos de sidebar |
| F-03 overview primero | Inicio = métricas + atención + proyectos con actividad, no el grafo |
| F-04/F-06 legibilidad | lista tipográfica completa (sin truncado de nodos), escala 14px/1.45, focus visible |
| F-05 progressive disclosure | superficie limpia: barra de pestañas + crumb + inspector colapsable |
| F-08 orientación | breadcrumb canónico completo + pila atrás/adelante por pestaña + vista Relaciones |
| F-09/F-10 primer paso | búsqueda Ctrl+K con recientes + ayuda `?` con atajos |

Las propuestas P3 aplicadas al canvas quedan **superseded** (documentadas en `EVIDENCIA.md` §Histórico). C1-A sigue en espera de aprobación (AC-10); BLP-004 permanece `in_progress`.
