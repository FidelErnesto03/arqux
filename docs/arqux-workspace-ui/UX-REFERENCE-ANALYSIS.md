# UX-REFERENCE-ANALYSIS — Conquistadores como referente de shell, foco y orientación

> **Paréntesis de análisis.** No modifica el prototipo C1-A, no cierra BLP-004, no aplica cambios al workspace de Conquistadores.
> **Fuente observada:** `/home/vatrox/workspace/Conquistadores/src/web/` y `docs/diseno/`.
> **Marco normativo:** v0.31 §4.2, §4.4, §4.5, §8.7, §8.9, §8.15, §8.16 y §12.3; ADR-002.
> **Límite (v0.31 §12.3):** «No copiar branding, layouts exactos ni código». Lo transferible es la *mecánica de orientación*, no el dominio ni la paleta.

---

## 0. Método y alcance

| Ítem | Valor |
|---|---|
| Objetivo | Extraer patrones de UX que acerquen ArqUX Workspace UI al estilo buscado |
| Entrada | 12 patrones con evidencia en archivo:línea |
| Salida | Mapa contra v0.31 y contra C1-A + propuestas P2 (no aplicadas) |
| Estado C1-A al observar | 36/36 tareas · 26 gates PASS / 20 PARTIAL · conformance 21/21 · demo `127.0.0.1:42409` |
| Mutaciones | Ninguna |
| Sesión/gobernanza | brain de Conquistadores leído vía MCP; sin escrituras en ningún proyecto |

Conquistadores es una app MRP operativa (catálogos, operaciones, manufactura, accesos) con sesión y permisos. **No** es un workspace de gobierno y **no** es el modelo a clonar. Lo que sí tiene —y a nosotros nos falta en profundidad— es una orientación espacial muy consistente: el usuario siempre sabe dónde está, de dónde vino y qué puede abrir.

---

## 1. Catálogo de patrones observados

### P-01 · Shell fijo con rail lateral y colapso móvil

- **Evidencia:** `index.html:15-18` (hamburger + overlay ≤768px), `moduleMenu.js:renderSidebar`, `nav.js:ccGoHome/ccToggleSidebar`, `SHELL_WEB_V2_SPEC.md` §1 (sidebar 220px, item activo con borde izquierdo).
- **Mecanismo:** el cromo superior/lateral nunca se desmonta al navegar; el item activo lleva `aria-current="page"`.
- **Por qué funciona:** el nivel superior es siempre visible; el móvil no pierde el menú, lo transforma.
- **v0.31:** §8.7 *shell común: composición que no cambia al navegar*; §4.4 mapa de navegación estructural.
- **C1-A:** **alineado** — `context-bar` + `rail` de 7 espacios fijos, breadcrumb en la barra superior.

### P-02 · Home como tarjetas funcionales con metadata de disponibilidad

- **Evidencia:** `moduleMenu.js:115-124` (`renderHome`): icono + nombre en MAYÚSCULAS + descripción + `N pantalla(s) disponible(s)` o `Próximamente`.
- **Mecanismo:** la home informa *y* navega; cada tarjeta es un enlace al módulo, con un contador derivado de permisos.
- **Por qué funciona:** en un vistazo se ve qué hay y cuánto hay, sin entrar a cada módulo.
- **v0.31:** §8.10 UI-01 *observatorio integral del workspace*.
- **C1-A:** **parcial** — `module-strip` muestra 3 tarjetas (intervención / actividad / conocimiento) derivadas del snapshot. Es el mismo espíritu, pero aún no es data-driven desde un catálogo y no cubre los 11 módulos.

### P-03 · Navegación data-driven desde un catálogo persistente

- **Evidencia:** `moduleMenu.js:3-6, 75-96`: `navData()` lee `auth.access().navigation`; `navModules()` / `navScreens()`; `lateralModules()` filtra por `surface === 'sidebar'` **y** por `moduloVisible()`; `moduloVisible()` exige al menos una pantalla accesible. `CATS` da etiqueta y orden (10/20/30); iconos por `screen_code`.
- **Mecanismo:** no existe lista hardcodeada de módulos. El menú es una *proyección* del catálogo de acceso vigente en la sesión.
- **Por qué funciona:** cambiar permisos cambia el menú sin tocar código; el menú miente nunca sobre lo que el usuario puede abrir.
- **v0.31:** §4.5 *jerarquía de ayudas y descubrimiento*; §8.9 biblioteca de patrones.
- **C1-A:** **parcial** — los 11 módulos y 7 espacios están declarados; la visibilidad no se calcula desde un catálogo. En C1-A **no hay auth** (prohibido por el alcance), así que la proyección correcta no sería «permitido / no permitido» sino **`disponible_en_el_snapshot` / `no_disponible`**. Derivar el menú del snapshot es la adaptación fiel, no inventar permisos.

### P-04 · Permiso efectivo por `screen_code`, nunca por query ni por nombre

- **Evidencia:** `screenRegistry.js:64` (`tiene`), `route()` valida `code` antes de `mountScreen`; `auth.js:tieneScreen`.
- **Mecanismo:** la query `?tipo=&id=` llega como `ctx.params` pero **no** participa en la decisión de acceso.
- **Por qué funciona:** una URL compartida no puede escalar permisos escondiendo parámetros.
- **v0.31:** §10 modelo de seguridad y autoridad; ADR-002 puerta única.
- **C1-A:** **no aplica** — sin auth por diseño. Diferir a C1-B/C3, donde sea una de las primeras verificaciones.

### P-05 · URL como fuente de verdad: `#/<screen_code>?…`

- **Evidencia:** `screenRegistry.js:route/openScreen` — `#/<code>?tipo=&id=`, `hashchange` + `DOMContentLoaded` + evento `cq-auth`, ruta `m/<code>` para módulos, `__routeToken` para descartar montajes obsoletos, `__prevScreen` / `__currentScreen`.
- **Mecanismo:** navegar = cambiar el hash; el router monta. Si el usuario navega otra vez mientras carga, el token invalida el montaje anterior.
- **Por qué funciona:** back/forward y links profundos funcionan de verdad; no hay estado de navegación duplicado en memoria.
- **v0.31:** §4.2 *orientación espacial, URL e historial*.
- **C1-A:** **alineado en parte** — `parseRoute()`, `navigate()` y `hashchange` ya existen con breadcrumb por foco. Falta restauración completa de viewport/historial (uno de los gates PARTIAL declarados). El `__routeToken` de Conquistadores es una idea concreta para resolverlo.

### P-06 · Carga perezosa de motores por pantalla

- **Evidencia:** `screenRegistry.js:14-16` (`lazyEngine` con `import()` dinámico); comentario: los 9 motores de 300+ líneas no entran al bundle inicial.
- **Por qué funciona:** el costo se paga al abrir, no al arrancar. El shell queda ligero.
- **v0.31:** §9 arquitectura técnica; §11 requisitos no funcionales.
- **C1-A:** **no aplica por tamaño** (bundle pequeño, p95 ≈ 2–5 ms). Vigilar si el prototipo crece: es la primera optimización natural.

### P-07 · Error boundary por pantalla, no por aplicación

- **Evidencia:** `screenRegistry.js:falloDeMontaje` — si un módulo falla, se muestra el error en **su propia vista** y el shell sigue vivo.
- **Por qué funciona:** un fallo de datos no deja al usuario sin aplicación completa. Es contención de fallo, no ocultamiento: el error se muestra con el `screen_code` y el mensaje.
- **v0.31:** §8.13 prototipado y control de calidad; §5 comportamiento por pantalla.
- **C1-A:** **parcial** — existe estado `error` controlado (`state-banner`), pero sin un límite por módulo real. La idea es adoptar el principio: *mostrar el error donde ocurrió, sin tumbar el shell*.

### P-08 · Contrato transversal `vista-lista`

- **Evidencia:** `components/vista-lista.js:1-18` — cabecera fija (título, contador, descripción, toolbar), cuerpo con scroll propio (`.vista-scroll`), breadcrumb fijo abajo a la izquierda (`.vista-crumb`), acciones opcionales abajo a la derecha (`.vista-acciones`). ~20 consumidores; el mapa reusa el mismo cromo (`mapa/vista.js:19-21`).
- **Por qué funciona:** **un mismo cromo para listas y grafos**. Al scrollear un listado de 500 filas, el breadcrumb y las acciones no desaparecen. Es la sensación de «siempre parado en el mismo lugar».
- **v0.31:** §8.9 *biblioteca de patrones obligatorios*; §8.16 gramática de composición y medidas.
- **C1-A:** **parcial** — tenemos `canvas` + tabla accesible + `module-panels` + breadcrumb, pero el breadcrumb está **arriba** y no hay un contrato único de cabecera fija / cuerpo scrolleable / pie de crumb. Este es, a mi juicio, el patrón de mayor rendimiento para el estilo buscado.

### P-09 · Retorno al origen exacto

- **Evidencia:** `moduleMenu.js:breadcrumbHtml(screenCode, detalle)` — `volver` a `ccOpenModule` / `ccGoHome`; en detalle, vuelve a la **lista de la misma pantalla** con una etiqueta de nivel extra. `mapa/navegacion.js:129` — «Volver» al origen ruteado exacto (`__mapReturn`), y `entrar()` descarta el historial al abrir desde una tabla porque es sesión nueva.
- **Por qué funciona:** el usuario nunca cae en un callejón sin salida; cada nivel extra tiene un camino de regreso explícito, distinto del «back» del navegador.
- **v0.31:** §4.2 orientación y URL; §4.4 mapa de navegación.
- **C1-A:** **parcial** — breadcrumb por foco y navegación por nodos, pero sin «volver al origen exacto» ni noción de sesión nueva. Conecta directamente con el PARTIAL de navegación/historial.

### P-10 · Futuro visible pero no habilitado

- **Evidencia:** `util/base.js:59` (`ESTADO_TXT.soon = 'Próximamente'`), `moduleMenu.js:120` (meta de tarjeta) y `:173` (módulo sin pantallas). El ítem se **muestra**, no se oculta, y no es accionable.
- **Por qué funciona:** comunica el alcance del producto sin invitar a entrar donde no corresponde. Evita el «¿por qué no está?» después de ocultar.
- **v0.31:** §8.3 microinteracciones; §4.5 descubrimiento.
- **C1-A:** **alineado en espíritu, con deuda semántica** — ya distinguimos «no disponible en el snapshot», «no registrado» y «sin permiso». Conquistadores suma un cuarto significado («Próximamente»). **No deben colapsarse**: son cuatro estados distintos y el prototipo debe seguir mostrándolos como tales. Propuesta P2-B: vocabulario visual uniforme para los cuatro (forma + texto, nunca solo color).

### P-11 · Motor de mapa tidy-tree determinista con estado persistido

- **Evidencia:** `mapa/mindmap-engine.js` — tidy-tree izquierda→derecha (hojas en filas secuenciales, padres centrados en hijos), tarjetas tag/label/sub, conectores bezier, badges `+/-`, `setLevel()` / `expandAll()`, `fit()`, pan, zoom 0.25–2.5, pinch de dos dedos anclado al punto medio; `mapa/navegacion.js:22-23` — pila de historial con tope de 8; `:49-98` — `destinoNodo` / doble-clic para saltar al mapa de la entidad referenciada; `mapa/vista.js:92-102` — colapso persistido en `localStorage`; un solo canvas que no se recrea al cambiar de mapa.
- **Por qué funciona:** exploration de grafo grande sin perder el hilo. El colapso reduce ruido, el doble-clic crea un *drill-down* sin perder el mapa anterior, y la persistencia hace que el estado visual sobreviva al recargo.
- **v0.31:** §8.15 *modelo normativo inspirado en Freeplane*; §8.18 algoritmos de distribución; §4.3 zoom semántico.
- **C1-A:** **alineado en parte** — 7 perspectivas, zoom semántico Z0–Z3, encuadre, navegación por teclado y lista accesible ya funcionan. Faltan: colapso por nivel persistido, doble-clic de salto, pila de historial con tope, y zoom/pinch geométrico. **Ojo:** el zoom geométrico de Conquistadores *no* sustituye al zoom semántico de v0.31 §4.3; son capas distintas.

### P-12 · Sistema de tokens por capas y color semántico por tipo

- **Evidencia:** `styles.css:3-75` — marca vino/crema (`--cc-primary #811E13`, `--cc-cream #FFF8F4`), radio 24px botón / 8px caja, `--cc-font-display` + `--cc-font-body`, escalas `--fs-10…22` y `--sp-2…40`, semánticos `ok/warn/danger`, y tema de mapa oscuro con 11+ tipos × 4 tokens por nodo (`fill/border/text/sub`).
- **Por qué funciona:** densidad informativa con calma visual. El color **clasifica** al nodo antes de leer la etiqueta, y hay una escala única en lugar de valores sueltos.
- **v0.31:** §8.2 / §8.6 tokens y continuidad de marca; §8.8 gramática de diagramas.
- **C1-A:** **alineado en estructura, distinto en identidad (correcto)** — nuestros tokens son `ink/paper/teal/amber` con tema claro/oscuro. No copiamos el vino/crema: sería una apropiación de branding prohibida por §12.3. Lo sí transferible es **la idea de 4 tokens por tipo de nodo** (fondo/borde/texto/texto secundario), hoy menos desarrollada en C1-A.

---

## 2. Mapa resumen contra C1-A

| Patrón | v0.31 | C1-A hoy | Brecha |
|---|---|---|---|
| P-01 Shell fijo + móvil | §8.7, §4.4 | ALINEADO | — |
| P-02 Home con metadata | §8.10 UI-01 | PARCIAL | No data-driven; 3 tarjetas de 11 módulos |
| P-03 Menú desde catálogo | §4.5, §8.9 | PARCIAL | Visibilidad estática; sin catálogo derivado del snapshot |
| P-04 Permiso por `screen_code` | §10, ADR-002 | NO APLICA | Diferir a C1-B/C3 |
| P-05 URL fuente de verdad | §4.2 | PARCIAL | Falta restauración de viewport/historial |
| P-06 Lazy load | §9, §11 | NO APLICA | Vigilar si crece el bundle |
| P-07 Error boundary | §8.13 | PARCIAL | Sin límite por módulo |
| P-08 Contrato `vista-lista` | §8.9, §8.16 | **APLICADO (P2-A)** | Pie fijo con crumb + acciones; móvil con head/foot pegajosos |
| P-09 Retorno al origen | §4.2, §4.4 | **APLICADO (P2-C)** | Pila tope 8 + origen exacto en el pie; sesión nueva desde listas |
| P-10 Futuro visible | §8.3, §4.5 | **APLICADO (P2-B)** | Cuatro estados con forma+texto; `sin_permiso` reservado |
| P-11 Motor de mapa | §8.15, §8.18 | **APLICADO (P2-D/I/E)** | Cámara wheel/pan/pinch/fit, colapso en URL y doble-clic de salto |
| P-12 Tokens por capas | §8.2, §8.6 | ALINEADO* | Enriquecer a 4 tokens por tipo de nodo |

\* Alineado en espíritu; con deuda menor documentada.

---

## 3. Propuestas P2 (estado de aplicación)

| ID | Propuesta | Patrón | Impacto en gates | Prioridad | Coste | Estado |
|---|---|---|---|---|---|---|
| P2-A | **Contrato de cromo único**: cabecera fija (título + contador + pregunta + toolbar), cuerpo scrolleable, pie con breadcrumb a la izquierda y acciones a la derecha; reutilizado por canvas, lista y paneles | P-08 | UX-5, UX-10, reflow | Alta | Medio | **APLICADO 2026-11-28** |
| P2-B | **Vocabulario de disponibilidad** con cuatro estados explícitos y forma+texto: `disponible` / `no_disponible_en_snapshot` / `no_registrado` / `próximamente` (y `sin_permiso` reservado para C1-B) | P-10 | UX-10, semántica | Alta | Bajo | **APLICADO 2026-11-28** |
| P2-C | **Retorno al origen exacto**: pila de navegación con tope (8, como Conquistadores) y noción de «sesión nueva» al entrar desde un listado | P-09, P-05 | navegación/historial | Media | Medio | **APLICADO 2026-11-28** |
| P2-D | **Colapso por rama persistido en la URL** (`?col=`, sin almacenamiento local) + badges `+/−` con teclado | P-11 | UX-5, zoom/reflow | Media | Medio | **APLICADO 2026-11-28** (adaptado) |
| P2-E | **Doble-clic de salto contextual**: de un nodo referenciado al mapa/foco de esa entidad, con «Volver» al origen | P-11, P-09 | UX-5, drill-down | Media | Medio | **APLICADO 2026-11-28** |
| P2-F | **Derivar menú del snapshot**: módulos/espacios calculados como `disponible` / `no_disponible`, sin hardcodear 21/23/215 ni inventar permisos | P-03 | conformance, honestidad de datos | Media | Bajo | Backlog |
| P2-G | **Error boundary por módulo**: mostrar el fallo en el panel del módulo, con `screen_code`/foco y mensaje, sin tumbar el shell | P-07 | estado `error`, robustez | Baja | Bajo | Backlog |
| P2-H | **Contraste por familia**: tarjetas claras con tinte propio en visión clara, oscuras en tema oscuro; color sólo en el borde y texto neutral (31 pares WCAG verificados) | P-12 | §8.8, auditoría visual | Baja | Bajo | **APLICADO 2026-11-28** (refinado tras feedback) |
| P2-I | **Cámara geométrica** (rueda, arrastre, pinch, encuadre, indicador `C · n%`) como capa separada del zoom semántico Z0–Z3 | P-11, P-12 | FP-06, UX-5, percepción de zoom | Alta | Medio | **APLICADO 2026-11-28** |

**No proponer:** paleta vino/crema, Keycloak/auth en C1-A, nombres de pantalla `catalog.*`, motores MRP, ni copiar `vista-lista.js` literalmente. v0.31 §12.3 es explícito.

---

## 4. Recomendación al Arquitecto

El paréntesis confirma que el prototipo ya tiene la estructura correcta (shell fijo, URL, breadcrumb, 7 perspectivas, lista accesible, estados honestos) y que la diferencia de estilo está en la **profundidad de la orientación**, no en la arquitectura.

Aprobados y aplicados el 2026-11-28: **P2-A, P2-B, P2-C, P2-D, P2-E, P2-H y P2-I**. Dos adaptaciones necesarias: P2-D persiste el colapso en la URL (`?col=`) porque C1-A prohíbe almacenamiento; P2-I separa la cámara geométrica del zoom semántico Z0–Z3 para no violar v0.31 §4.3. Quedan en backlog P2-F (menú derivado del snapshot) y P2-G (error boundary por módulo).

C1-A quedó **actualizado tras el feedback de la demo manual y en espera de tu aprobación** (AC-10); BLP-004 permanece `in_progress` con 43/43 tareas y 26 PASS / 20 PARTIAL. Ver `EVIDENCIA.md` §P2 para la verificación completa.
