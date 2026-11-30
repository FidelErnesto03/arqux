# Declaración de intención — Widgets por nivel con layout persistente y registro extensible

- **Estado:** declaración de intención. **No** es una aprobación de ejecución, **no** es un BLP y **no** se implementa en la versión actual.
- **Fecha:** 2026-11-30
- **Autor de la directiva:** el Arquitecto
- **Redacción:** Alfred (ARQUX, CYCLE-19, SES026)
- **Objetivo temporal:** próxima versión del portal (posterior a V6 / workbench `C1-A-visual-v031`).
- **Alcance de este documento:** fijar la intención, el modelo, las decisiones ya tomadas, los límites no negociables, el plan por fases y los criterios de aceptación propuestos, con el detalle suficiente para que un agente futuro lo convierta en BLP sin reinterpretarlo.
- **Fuente de la intención:** conversación Arquitecto–Alfred del 2026-11-30 tras la revisión de los gráficos profesionales (BLP-003): «los gráficos e indicadores de cada nivel deben comportarse como widgets organizables por preferencia, con persistencia entre sesiones; el layout es global por nivel; la intención es poder ir agregando nuevos handlers y widgets para que el control sea cada vez más personalizable».

---

## 1. Propósito

Que el workbench deje de ser un dashboard de composición fija y pase a ser un **tablero personalizable por nivel de gobierno**, donde el Arquitecto decide el orden y la visibilidad de los bloques que ya existen, y donde el catálogo puede crecer con nuevos indicadores/widgets alimentados por nuevos handlers, sin reescribir el portal ni migrar el estado guardado a mano.

Resultado esperado, en una frase: **misma verdad de datos, distinta disposición según la preferencia del Arquitecto, recordada entre sesiones y ampliable con el tiempo.**

---

## 2. Decisiones ya tomadas por el Arquitecto

| ID | Decisión | Consecuencia de diseño |
|---|---|---|
| D-01 | El layout es **global por nivel** (no por proyecto). | Un único orden/visibilidad para “Inicio”, uno para “Proyecto”, “Ciclo”, “Blueprint”, “Tarea”, aplicado a todos los proyectos. |
| D-02 | Los bloques se comportan como **widgets** organizables por preferencia. | Registro de widgets + motor de layout + modo “Organizar”. |
| D-03 | Debe existir **persistencia** entre sesiones de trabajo. | Reutilizar `portal-state` (superficie única de estado de UI), no `localStorage`. |
| D-04 | El diseño debe permitir **agregar handlers y widgets en el futuro**. | Manifiesto versionado, ids estables, merge tolerante y catálogo futuro. |
| D-05 | Se documenta **ahora**, se implementa en una **próxima versión**. | Este documento; sin cambios de código en la versión actual. |

Decisiones aún abiertas (ver §19): inclusión de redimensionado (span) en la primera entrega; política exacta de ocultado de widgets críticos; persistencia por identidad en el futuro.

---

## 3. Principios rectores (no negociables)

1. **La verdad de datos no se personaliza.** El orden y la visibilidad cambian; las cifras, su procedencia, sus estados (`ready|empty|partial|error`) y sus notas de cobertura no. Un widget oculto no puede usarse para “esconder” una señal que el contrato considera obligatoria.
2. **Solo lectura de gobernanza.** El layout es estado de interfaz, no gobernanza. No muta `.arqux/` salvo la superficie ya sancionada `portal-state.json`. No se crean endpoints.
3. **Sin almacenamiento del navegador.** Prohibido `localStorage`, `sessionStorage`, `indexedDB` o cookies para el layout (hay un test existente que lo impone). La persistencia es la del portal.
4. **Sin datos inventados.** Un widget solo renderiza lo que su handler/fuente entrega. El catálogo no crea widgets con datos ficticios.
5. **Accesibilidad por defecto.** Reordenar y ocultar debe ser posible con teclado y comprensible con lector de pantalla; nada depende solo del color o del arrastre.
6. **Degradación honesta.** Sin portal vivo (snapshot congelado) el layout se aplica si está disponible en memoria, pero no se persiste; se avisa.
7. **Sin dependencias nuevas.** JS/CSS nativos, esbuild existente, CSP `script-src 'self'`, sin CDN ni `eval`.

---

## 4. Modelo conceptual

### 4.1 Niveles

| Nivel | Vista actual | Fuente de datos |
|---|---|---|
| `home` | Inicio / visión operativa | snapshot del workspace + `indicators.workspace`-equivalente + agregados locales |
| `project` | Detalle de proyecto | `indicators.project` |
| `cycle` | Detalle de ciclo | `indicators.cycle` |
| `blueprint` | Ficha de contrato | `indicators.blueprint` |
| `task` | Orden de trabajo | `indicators.task` |

Los niveles son **estables** y forman parte del contrato de ids. Un nivel nuevo (p. ej. `evidence`) requiere entrada explícita en el manifiesto y versión de esquema.

### 4.2 Widget

Unidad mínima organizable. Todo bloque que hoy se pinta como tarjeta/sección/indicador en un nivel se declara como widget. Un widget puede agrupar varios subelementos visuales, pero tiene **un id, un título y una función de render**.

### 4.3 Layout

Estructura por nivel con: orden de ids, conjunto de ocultos/colapsados y (fase 2) spans. El layout **no** guarda datos ni copias de indicadores; solo referencias por id.

### 4.4 Catálogo (fase 3)

Lista de widgets registrados para un nivel que el usuario puede añadir si no están en su layout. En fases 1–2 el catálogo no se expone, pero el registro ya lo soporta.

### 4.5 Criticidad

Cada widget declara `critical: true|false`. Los críticos no se ocultan; se **colapsan** o permanecen visibles con indicación. Ver §8.

---

## 5. Arquitectura propuesta

### 5.1 Módulos

| Archivo (propuesto) | Responsabilidad |
|---|---|
| `src/v5/widgets.mjs` | Manifiesto por nivel + utilidades de registro/resolución. Sin DOM. |
| `src/v5/layout.mjs` | Motor puro: defaults, merge, migración, ocultos, spans, reset. Sin DOM. |
| `src/v5/organize.mjs` (fase 1) | Modo “Organizar”: interacción, teclado, drag, anuncios. DOM aislado. |
| `src/v5/app.mjs` | Consume `layout` + `widgets`: cada vista renderiza la lista resuelta en lugar de orden fijo. |
| `src/v5/model.mjs` | Sin cambios de contrato de datos; no participa del layout. |
| `styles/workbench-v5.css` | Estados de organizar, asas, placeholders, foco, colapsado. |

### 5.2 Manifiesto de widget (esquema)

```js
/** @typedef {Object} WidgetDef
 *  @property {string} id            Estable, namespaced: "<nivel>.<tipo>.<clave>"
 *  @property {string} title         Texto visible (i18n-ready en el futuro)
 *  @property {string} [help]        Nota breve para el catálogo
 *  @property {(ctx)=>string} render Render puro a HTML (usa ctx de datos)
 *  @property {1|2} defaultSpan     Columnas por defecto (fase 2 usa spans)
 *  @property {boolean} critical    Si true: colapsable, no ocultable (§8)
 *  @property {string} since        Versión de esquema en que nació (p. ej. "1")
 *  @property {string[]} [requires] Handlers de lectura usados (auditoría/allowlist)
 */
```

Reglas de id:

- Namespacing obligatorio por nivel: `home.kpi.health`, `project.donut.blueprints`, `cycle.gate`, `blueprint.exection`, `task.evidence`.
- **Nunca** renombrar un id publicado; si el significado cambia, se crea id nuevo y se marca el viejo como `retired` en el manifiesto (se conserva la posición del viejo en layouts guardados).
- Los ids no dependen de textos, colores ni orden.

Ejemplo (fragmento ilustrativo, no implementado):

```js
export const REGISTRY = {
  home: [
    { id: 'home.donut.health',    title: 'Salud del workspace', defaultSpan: 1, critical: true,  since: '1',
      requires: ['snapshot'], render: homeHealthDonut },
    { id: 'home.donut.projects',  title: 'Proyectos',           defaultSpan: 1, critical: false, since: '1',
      requires: ['snapshot'], render: homeProjectsDonut },
    { id: 'home.bars.attention',  title: 'Señales de atención', defaultSpan: 2, critical: true,  since: '1',
      requires: ['snapshot'], render: homeAttentionBars },
  ],
  project: [/* … */],
  cycle:   [/* … */],
  blueprint: [/* … */],
  task:    [/* … */],
};
```

### 5.3 Motor de layout (algoritmo)

Entrada: `defaults = REGISTRY[level].map(w => w.id)`, `stored = state.layouts[level]`.

```text
resolve(level, defaults, stored):
  known      = ids en REGISTRY[level] (vivos)
  retired    = ids marcados retired en el manifiesto
  order      = [sid for sid in stored.order if sid in known]        # conserva orden del usuario
  order     += [id for id in defaults if id not in order]           # nuevos al final, en su orden natural
  hidden     = stored.hidden ∩ known, menos críticos                # críticos nunca ocultos
  collapsed  = stored.collapsed ∩ known
  spans      = stored.spans saneado (1|2), por defecto defaultSpan
  return { order, hidden, collapsed, spans }
```

Propiedades que se deben cumplir y testear:

1. **Idempotencia:** resolver dos veces con el mismo estado produce el mismo resultado.
2. **Determinismo:** mismo estado, mismo HTML.
3. **Aditividad:** añadir un widget nuevo no altera el orden existente; aparece al final (o en su slot natural si el usuario nunca personalizó).
4. **Tolerancia a desconocidos:** ids que ya no existen en el registro se conservan en `retired` del estado (no se borran en un guardado), para que si el widget vuelve recupere su plaza.
5. **Criticidad:** un crítico presente en `hidden` se interpreta como `collapsed` (o se ignora el hidden) y se informa.
6. **Reset por nivel:** restaura defaults y limpia hidden/collapsed/spans de ese nivel, sin tocar otros niveles.
7. **Versión:** `layouts.version` permite migraciones futuras; una versión desconocida mayor se trata como “no personalizado” y se conserva copia en `layouts.legacy` hasta el próximo guardado (defensivo).

### 5.4 Integración con el render por nivel

Cada vista deja de construir su HTML con orden fijo y pasa a:

```text
ctx = { snapshot, indicators, helpers, levelEntity }
resolved = resolve(level, defaults, UI.layouts[level])
html = resolved.order
         .filter(id => !resolved.hidden.has(id))
         .map(id => renderWidget(REGISTRY[level][id], ctx, { collapsed: resolved.collapsed.has(id), span: resolved.spans[id] }))
         .join('')
```

Sin cambios en la obtención de datos:

- `home` sigue leyendo el snapshot y los agregados existentes.
- `project/cycle/blueprint/task` siguen leyendo `indicators.*` con sus cachés actuales (`PI`, `CI`, `BI`, `TI`) y sus estados de carga/error.
- Los widgets **no** hacen fetch propio ni duplican llamadas; reciben el contexto ya resuelto por la vista. Esto evita tormentas de lecturas y preserva el modelo de procedencia.

### 5.5 Contrato de render de un widget

- Recibe `ctx` y opciones (`collapsed`, `span`), devuelve una cadena HTML.
- Debe escapar todo dato (`esc`/`chartEsc`), no inyectar HTML de fuente no confiable.
- Debe declarar su estado vacío/parcial/error de forma explícita (semántica de BLP-003 para gráficos; `notice` para otros).
- No puede cambiar el orden de sus propios ítems por preferencia; eso es layout del widget, no del nivel (fuera de alcance).
- Debe conservar `data-chart`/`data-chart-spec` para que zoom y tooltip sigan funcionando.

---

## 6. Persistencia

### 6.1 Superficie

`PUT /api/portal-state` (ya existe; autenticado por token de portal, escritura atómica vía archivo temporal, límite 64 KB). Archivo: `<workspace>/.arqux/portal-state.json`. No se crean endpoints nuevos.

### 6.2 Esquema propuesto (añadido al objeto actual)

```json
{
  "tabs": [], "active": 1, "next": 2, "favorites": [], "recent": [],
  "compare": ["ARQUX", "Manhattan"], "showHidden": false, "prefs": {},
  "layouts": {
    "version": 1,
    "home":      { "order": ["home.kpi.health", "home.donut.projects"], "hidden": [], "collapsed": [], "spans": {} },
    "project":   { "order": [], "hidden": [], "collapsed": [], "spans": {} },
    "cycle":     { "order": [], "hidden": [], "collapsed": [], "spans": {} },
    "blueprint": { "order": [], "hidden": [], "collapsed": [], "spans": {} },
    "task":      { "order": [], "hidden": [], "collapsed": [], "spans": {} },
    "retired":   { "home": [], "project": [] },
    "legacy":    null
  },
  "saved_at": "2026-11-30T00:00:00Z"
}
```

Reglas:

- Tamaño esperado: pocos KB (≤ 5 KB para 5 niveles con decenas de widgets). El límite de 64 KB da margen amplio; si se supera, guardar degrada a “no persistir” con aviso, nunca a corrupción.
- El guardado existente es debounced; el layout se guarda con el mismo mecanismo (sin escrituras por cada arrastre).
- Fallo de escritura (401/413/500): el layout se mantiene en memoria para la sesión y se avisa “no se pudo guardar”; no se pierde el estado actual ni se rompe la vista.
- Escritura concurrente de dos pestañas: última escritura gana sobre el objeto completo (comportamiento actual). Mitigación propuesta: antes de guardar, releer y fusionar por nivel si el archivo cambió (`saved_at` distinto), para no perder cambios de otra pestaña. Si la fusión es ambigua, se conserva la versión local y se ofrece “recargar layout guardado”.

### 6.3 Ámbito y multiusuario

- El estado es **por workspace** (archivo único). Dos personas que abran el mismo workspace comparten layout. Es una limitación aceptada en esta intención.
- Persistencia **por identidad** requeriría modelar Participant (hoy no existe en runtime; relación Participant–Identity M:N pendiente en el brain). Se deja como evolución futura, no como requisito.
- En snapshot congelado (sin token) no hay persistencia: se aplican defaults y, si el estado llegó embebido por el shell, se aplica en memoria sin guardar.

---

## 7. Interacción y accesibilidad

### 7.1 Modo “Organizar” (por nivel)

- Se activa con un botón “Organizar” en la cabecera del nivel; el botón es `aria-pressed` y anuncia el cambio.
- Mientras está activo: asas visibles, botones “subir/bajar” por widget (no solo drag), botón “ocultar” (deshabilitado en críticos) y “restablecer este nivel”.
- Salir del modo: “Listo” o `Escape`. `Escape` no revierte cambios ya aplicados (el guardado es continuo); para revertir está “Restablecer”.

### 7.2 Teclado

- Foco en el asa/botones del widget; `Alt+↑` / `Alt+↓` mueve el widget (o botones dedicados, preferidos por claridad).
- Al mover, se anuncia por `aria-live`: “Salud del workspace, posición 2 de 5”.
- Ocultar/anunciar: “Proyectos oculto. Mostrar ocultos (1)”.
- Restablecer pide confirmación accesible (no `confirm()` del navegador; diálogo del portal) y anuncia.

### 7.3 Puntero (drag)

- Arrastre con `pointerdown/move/up`, placeholder visible, sin HTML5 drag-and-drop (peor accesibilidad y comportamiento táctil).
- Durante drag: `aria-grabbed`/alternativa por botones; al soltar, persistencia debounced y anuncio.
- Respetar `prefers-reduced-motion`: sin animaciones de reacomodo.

### 7.4 Responsive

- Un único orden guardado. En 390 px el grid colapsa a 1–2 columnas conservando el orden.
- Sin desbordamiento horizontal; los widgets de span 2 pasan a span 1 si no caben.
- Objetivos táctiles ≥ 44×44 px en modo organizar.

### 7.5 Lector de pantalla

- Cada widget se envuelve en una región con `aria-labelledby` a su título.
- El orden del DOM coincide con el orden visual (nunca se reordena con CSS).

---

## 8. Política de criticidad

- `critical: true` para bloques cuya ausencia cambia la lectura de riesgo: bloqueos, errores, atención, cobertura de datos, estados `partial/error`.
- Un crítico **no se puede ocultar**. Se puede **colapsar** (resumen de una línea) y se recuerda el colapso.
- Si por un estado legado un crítico aparece en `hidden`, el motor lo muestra igualmente y registra la corrección en el próximo guardado.
- Los no críticos se ocultan libremente, pero siempre existe “Mostrar ocultos (N)” y “Restablecer”.
- Ningún widget puede cambiar sus cifras por estar colapsado: el colapso solo afecta al cuerpo, no al resumen.

---

## 9. Extensibilidad (handlers y widgets futuros)

Checklist para añadir un widget en el futuro:

1. Declarar el handler de lectura nuevo (fuera del core si la superficie no es de gobernanza; el core mantiene presupuesto fijo de handlers).
2. Añadir el handler a la allowlist del portal (revisión de seguridad) y documentar su contrato de solo lectura.
3. Crear la entrada de widget en `REGISTRY[nivel]` con id nuevo, `since`, `requires` y `critical` decidido explícitamente.
4. Proveer render puro, estados vacío/parcial/error y accesibilidad.
5. El motor lo añade al final para usuarios existentes; el catálogo (fase 3) lo ofrece para añadir.
6. Tests de contrato del widget + test de que el layout guardado previo sigue resolviendo igual salvo el widget nuevo.

Compatibilidad:

- Añadir widgets no requiere migración de estado.
- Retirar un widget: se marca `retired` en el manifiesto; su posición se conserva y el widget desaparece de la vista. Si vuelve, recupera su plaza.
- Cambiar el significado de un widget: id nuevo; el viejo se retira.

---

## 10. Seguridad y privacidad

- Sin endpoints nuevos; se usa `portal-state` ya existente y autenticado.
- El layout no contiene datos de gobernanza ni secretos: solo ids, booleanos y números (1|2).
- XSS: títulos e ids provienen del manifiesto local, no de datos externos; aun así se escapan al renderizar. El estado leído se sanea (ids `^[a-z]+\.[a-z0-9._-]+$`, arrays de longitud acotada, `spans` en {1,2}).
- Archivo de estado con permisos del workspace; no se sirve públicamente.
- CSP intacta (`script-src 'self'`, sin `eval`, sin inline scripts nuevos).
- Sin telemetría ni red adicional; el guardado es el mismo PUT same-origin ya existente.
- Threat model: se añade un vector “estado de UI manipulado” → mitigado por saneado y por no confiar en el layout para decisiones de datos (solo presentación).

---

## 11. Rendimiento

- Resolver layout es O(n) sobre decenas de widgets; coste despreciable.
- El render no cambia el número de lecturas: los datos siguen resolviéndose por nivel y cacheados como hoy.
- Persistencia debounced (mismo patrón actual, ~600 ms) y no por evento de arrastre.
- Payload de estado acotado; objetivo < 5 KB.
- Sin regresión en 390 px ni en zoom (los widgets conservan `data-chart-spec`).

---

## 12. Plan por fases

### Fase 1 — Control básico (candidata a primera entrega)

- Registro de widgets para los 5 niveles (extraídos de las vistas actuales sin cambiar su contenido).
- Motor de layout: orden, ocultos, colapsados, reset, merge, retired, versión 1.
- Modo “Organizar” con teclado y puntero; `aria-live`.
- Persistencia en `portal-state.layouts` con saneado y fusión básica.
- Tests unitarios, E2E y a11y; documentación de usuario.

### Fase 2 — Redimensionado

- `spans` 1|2 por widget, con saneado responsive.
- Botones “más ancho/más estrecho” accesibles; persistencia.

### Fase 3 — Catálogo

- Catálogo por nivel con widgets registrados no presentes; añadir/quitar.
- Indicación de widgets que requieren handlers no disponibles (deshabilitados, sin datos inventados).
- Migración de estado si el catálogo introduce ids con `since` mayor.

Dependencias: Fase 2 depende de Fase 1; Fase 3 depende de Fase 1 y de que existan nuevos handlers/widgets registrados.

---

## 13. Criterios de aceptación propuestos (para el BLP futuro)

- **AC-W-01:** Cada nivel renderiza sus widgets desde el registro; no quedan órdenes fijos en las vistas.
- **AC-W-02:** Reordenar en un nivel persiste tras recargar la página y tras reiniciar el portal; el orden de los demás niveles no cambia.
- **AC-W-03:** Ocultar un widget no crítico lo retira de la vista y “Mostrar ocultos (N)” lo restaura; el estado persiste.
- **AC-W-04:** Un widget crítico no puede ocultarse; puede colapsarse y el colapso persiste.
- **AC-W-05:** “Restablecer nivel” vuelve a defaults solo en ese nivel, con confirmación accesible.
- **AC-W-06:** Añadir un widget al registro en el futuro no altera el orden guardado (test de aditividad con registro simulado).
- **AC-W-07:** Ids desconocidos se conservan en `retired` y no se pierden al guardar; ids inválidos se descartan y se reporta.
- **AC-W-08:** Reordenar y ocultar es posible solo con teclado; `aria-live` anuncia posición y cambios; foco gestionado.
- **AC-W-09:** 390×844 y 1440×900 sin desbordamiento horizontal; DOM en el mismo orden que lo visual.
- **AC-W-10:** Sin `localStorage`/`sessionStorage`/`indexedDB`/`eval`; CSP sin cambios; solo PUT same-origin autenticado existente.
- **AC-W-11:** Fallo de guardado no rompe la vista ni pierde el layout en curso; se informa.
- **AC-W-12:** El layout no altera cifras, estados ni procedencia de los datos (test de igualdad de payload por widget antes/después de personalizar).
- **AC-W-13:** Documentación de usuario (cómo organizar, ocultar, restablecer y su persistencia) actualizada.

---

## 14. Plan de pruebas previsto

| Tipo | Caso | Herramienta |
|---|---|---|
| unit | resolve(): defaults, merge, aditividad, retired, criticidad, spans, reset, idempotencia | `node --test tests/layout.test.mjs` |
| unit | saneado del estado (ids, longitudes, spans, versión desconocida) | ídem |
| unit | registro: ids únicos, namespacing por nivel, `since` válido, `requires` existentes | `tests/widgets.test.mjs` |
| E2E | reordenar → recargar → orden conservado; ocultar/restaurar; reset; teclado | `tests/browser-*.py` |
| E2E | persistencia tras reinicio del portal (nuevo token) | script dedicado |
| a11y | foco, `aria-live`, `aria-pressed`, objetivos táctiles, orden DOM | Playwright + checklist |
| seguridad | sin storage, sin endpoints nuevos, saneado de estado malicioso | test de fuente + unit |
| regresión | suite actual completa (71 JS, 3375 pytest, E2E) | comandos vigentes |

Comandos de referencia actuales: `node --test tests/*.test.mjs`, `CHROMIUM=/usr/bin/google-chrome python3 tests/browser-v6-audit.py`, `uv run pytest -q`, `npm run gates`, `npm run a11y:contrast`.

---

## 15. Riesgos y mitigaciones

| ID | Riesgo | Impacto | Mitigación |
|---|---|---|---|
| R-W-01 | Ocultar información crítica y dar falsa tranquilidad | Alto | Criticidad declarada; críticos solo colapsables; “Mostrar ocultos” visible |
| R-W-02 | Layout compartido por workspace pisa preferencias de otra persona | Medio | Documentado; fusión por `saved_at`; futuro por identidad |
| R-W-03 | Estado corrupto o versión desconocida rompe la vista | Alto | Saneado + defaults; versión y `legacy`; nunca fallar a estado corrupto |
| R-W-04 | Crecimiento del catálogo desborda el core de handlers | Medio | Handlers nuevos como extensión de lectura + allowlist; presupuesto del core intacto |
| R-W-05 | Reordenar por drag excluye a teclado/lector | Alto | Botones subir/bajar + anuncios; drag como comodidad, no único medio |
| R-W-06 | Regresión visual en 390 y zoom | Medio | Grid responsive; tests E2E de overflow y zoom |
| R-W-07 | Escrituras concurrentes pierden cambios | Medio | Debounce + fusión al guardar; “recargar layout guardado” |
| R-W-08 | Widgets nuevos cambian orden existente | Bajo | Test de aditividad; nuevos al final |
| R-W-09 | Inflar el estado y superar 64 KB | Bajo | Solo ids/booleanos/spans; presupuesto y medición |

---

## 16. Fuera de alcance (explícito)

- Rediseño de la identidad visual, paleta o tipografía.
- Layout **por proyecto** o por entidad concreta (la decisión es global por nivel).
- Crear widgets ad-hoc definidos por el usuario (fórmulas, SQL, HTML libre).
- Persistencia por identidad/Participant en esta fase.
- Mutaciones de gobernanza desde widgets.
- Reordenar ítems **dentro** de un widget (p. ej. orden interno de una tabla).
- Sustituir el motor de gráficos o los handlers actuales.

---

## 17. Referencias

- `docs/arqux-workspace-ui/INDICE.md` — índice de documentación interna.
- `docs/arqux-workspace-ui/ADR-005-dispatcher-allowlist-dto.md` — allowlist y contrato de lectura.
- `docs/arqux-workspace-ui/ADR-006-motor-graficos-negocio.md` — motor de gráficos vigente.
- `docs/internal/arqux-workspace-ui/C1-A-visual-v031/IMPLEMENTACION-V5.md` — estado de implementación del workbench (incluye ChartAdapter v2).
- `.arqux/brain.cortex` — KNW:participant_identity (M:N pendiente); LNG sobre presupuesto fijo de handlers del core.

---

## 18. Trazabilidad de la intención

| Fecha | Actor | Hecho |
|---|---|---|
| 2026-11-30 | Arquitecto | Pregunta de evaluación: ¿widgets organizables por nivel con persistencia? |
| 2026-11-30 | Alfred | Evaluación técnica: viable, sin cambios de servidor; límites y fases propuestas. |
| 2026-11-30 | Arquitecto | Confirma layout global por nivel e intención de crecimiento (nuevos handlers/widgets). |
| 2026-11-30 | Arquitecto | Instruye documentarlo como declaración de intención para una próxima versión, sin implementar ahora. |
| 2026-11-30 | Alfred | Este documento. Sin cambios de código ni de gobernanza. |

---

## 19. Preguntas abiertas (a resolver al abrir el BLP)

1. ¿La primera entrega incluye solo Fase 1 o también Fase 2 (redimensionado)?
2. ¿Se permite colapsar críticos o deben quedar siempre expandidos?
3. ¿El “Restablecer” es por nivel (propuesto) o global?
4. ¿Se requiere exportar/importar layout (archivo) para portarlo entre equipos?
5. ¿Cuándo se habilita el catálogo (Fase 3): con el primer handler/widget nuevo o antes con los existentes?
6. ¿Se desea un nombre de perfil de layout (“Arquitecto”) mientras no exista persistencia por identidad?

---

## 20. Registro de cambios del documento

| Versión | Fecha | Cambio |
|---|---|---|
| 1.0 | 2026-11-30 | Declaración inicial completa (decisiones, arquitectura, persistencia, a11y, fases, AC, riesgos). Sin implementación. |
