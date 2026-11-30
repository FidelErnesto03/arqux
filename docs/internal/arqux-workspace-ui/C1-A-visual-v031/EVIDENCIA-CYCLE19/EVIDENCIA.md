# Evidencia CYCLE-19 · BLP-001

Fecha: 2026-11-29. Ejecutor: Alfred. Ámbito: refinamiento UX del workbench V6.

## V-01 · Pruebas existentes (frontend y servidor UI)

| Comando | Resultado |
|---|---|
| `node --test tests/*.test.mjs` (frontend) | 59 pasan, 0 fallan |
| `uv run pytest tests/test_c1b_serve_ui.py tests/test_blueprint_integration.py -q` | 39 pasan |
| `uv run pytest -q` (regresión completa ARQUX) | 3361 pasan, 2 omitidos (`faster_whisper` ausente) |

Casos nuevos: orden y cobertura de atención, generaciones de búsqueda y filtrado de rutas,
referencia de evidencia, inventario de glosario, aislamiento por ámbito de dos proyectos.

## V-02 · Recorridos con fixture de dos proyectos

Ejecutado en Chromium con `tests/browser-v6-audit.py` sobre el snapshot empaquetado y un
`fetch` simulado con dos ámbitos (ARQUX y Manhattan/BEX) y entidades homónimas
(`T-002`, `BLP-001`). Cubre:

- búsqueda con alcance por proyecto y dos respuestas invertidas (respuesta tardía descartada);
- consulta cruzada ARQUX→Manhattan sin mezclar rutas;
- atención con categorías, causa no suministrada y cobertura;
- detalle de evento con lectura de evidencia incluida/ausente/error;
- retorno con Atrás/Subir y recuperación de pestaña;
- ampliación de gráficos con clic y teclado;
- escritorio 1440x900 y móvil 390x844 sin desbordamiento horizontal.

Capturas: `T3.1-390.png`, `T3.1-1440.png`, `V02-search-390.png`, `V02-search-1440.png`,
`V02-project-arqux-390.png`, `V02-project-arqux-1440.png`.

Límite declarado: el fixture de UI usa `fetch` simulado; el aislamiento por ámbito del
servidor real se cubre en `test_two_projects_same_ids_are_isolated_by_scope` (HTTP real,
dos proyectos). No se dispone de un workspace vivo con dos proyectos homónimos provisionado.

## V-05 · Seguridad y contrato del portal

`tests/test_c1b_serve_ui.py` verifica en servidor HTTP real:

- `/api/*` sin token → 401 `unauthorized`;
- allowlist disjunta de handlers mutantes (`test_allowlist_excludes_mutating_handlers`);
- handler fuera de allowlist, mutación vía GET, `timelog_review` y cualquier no-GET → 403;
- `path=` fuera del workspace (`/etc/passwd`, `..`, raíz) → 403 `not-exposed`;
- `scope=` inexistente o con escape → 403;
- ausencia de blueprint incluye identidad exacta (`project_scope`, `cycle`, `bp_id`).

Capturas y registros no contienen token: el portal usa arranque ambiental por cookie
`SameSite=Strict`; el fixture E2E no transporta credenciales en URL.

## Límites abiertos

- Sin lector de pantalla ni participantes humanos: AC-08 y AC-11 quedan pendientes.
- El servidor vivo en `127.0.0.1:43100` sirve código anterior y requiere recarga para
  reflejar estos cambios.

## V-03 · Recorrido solo con teclado

Ejecutado en Chromium (`tests/browser-v6-audit.py`, comprobación `T3.2 keyboard`):

1. `Ctrl+K` abre la búsqueda y enfoca el campo.
2. Se escribe una consulta; `ArrowDown` mueve el foco al primer resultado y `Enter` lo abre.
3. `Alt+←` vuelve a la vista anterior.
4. Las pestañas exponen `role=tab` y `aria-selected`; el anillo de foco es visible.
5. La región `aria-live` anuncia el cambio de vista.

Pasos con foco y resultado registrados por la prueba. La repetición con lector de pantalla
no se ejecutó: no hay producto/versión de lector ni registro humano disponible.

## V-04 · Sesiones humanas

No ejecutada. No hay participantes disponibles en esta sesión. No se declara
representatividad, éxito humano ni aprobación. AC-08 (lector de pantalla y registro humano)
y AC-11 (matriz con prueba humana) permanecen pendientes por esta causa, conforme al §16.

## Matriz de estado (automática)

| Criterio | Estado | Evidencia |
|---|---|---|
| AC-01 | verificado | browser-recovery: ausencia/refresh/503/401/403 |
| AC-02 | verificado | atención por categorías, orden y cobertura (unit + E2E F01) |
| AC-03 | verificado | alcance, generaciones y proyecto distinto (unit + E2E F09) |
| AC-04 | verificado | identidad por ámbito, homónimos y vínculo ausente |
| AC-05 | verificado | vacío/error/detalle y evidencia verificada (E2E T2.4) |
| AC-06 | verificado | glosario e inventario de textos (unit) |
| AC-07 | verificado | 390/1440 sin desbordamiento, capturas T3.1 |
| AC-08 | pendiente | teclado verificado; falta lector de pantalla y registro humano |
| AC-09 | verificado | origen/instante/cobertura y desconocidos como «—» |
| AC-10 | verificado | dos ámbitos, escape/mutación 403, regresión completa |
| AC-11 | pendiente | requiere sesión humana documentada |

## Revisión independiente (2026-11-29)

Revisor separado del ejecutor, sin acceso al razonamiento de la sesión. Reejecutó JS (59),
servidor (39), regresión completa (3361, 2 skip), E2E y recuperación; revisó capturas y diff.

**Veredicto:** aprobado con reservas; sin hallazgos bloqueantes.

Hallazgos y resolución:
1. Mayor — zoom probado en un solo gráfico. **Resuelto:** nueva comprobación `zoom types`
   abre y cierra zoom en dona, barras, distribución, comparador, grafo relacional, cobertura
   y vista previa (PASS).
2. Menor — homónimos probados a nivel unitario/HTTP, no click-through UI. **Declarado** como
   límite en V-02.
3. Menor — conteo «60 JS». **Corregido:** la suite real es 59.
4. Menor — `blueprint.read` resolvía `path` relativo al CWD. **Revisado:** el servidor ancla
   `path` al workspace antes de despachar; el fallo degrada a `scope_unavailable`, nunca a
   ausencia confirmada. Sin cambio (se documenta).
5. Menor — `relative_to(workspace)` podía elevar 500. **Corregido:** guarda `ValueError` y
   devuelve `project_scope=null` + `scope_unavailable`.
6. Menor — E2E sin resultados legibles y exit 1 por legado. **Corregido:** `E2E-RESULTS.json`
   por ejecución; las 4 fallas legacy (selectores `.metric` eliminados en UX-v4, preexistentes
   en HEAD) se imprimen y se excluyen del exit code; cualquier falla nueva o error JS da exit 1.
7. Menor — captura 390 con drawer abierto. **Verificado:** la captura se toma tras cerrar el
   drawer; la medición de `scrollWidth` se hace en ambos viewports.

Estado final automatizado: E2E exit 0 con legado declarado; zoom por tipo PASS.

## Ajuste de modales (2026-11-29, directiva del Arquitecto)

- Visor de zoom: cabecera con eyebrow «Vista ampliada», título del gráfico y subtítulo
  contextual («Desde <página> · <proyecto/ciclo> · escala ampliada»); superficie centrada,
  sin títulos duplicados y con pie «Lectura de solo lectura · Esc o clic fuera para cerrar».
- Animación: fundido del fondo y entrada del modal con desplazamiento/escala sutil
  (240 ms); salida inversa de 160 ms; desactivada con `prefers-reduced-motion`.
- Modal de búsqueda: eyebrow «Búsqueda», título «Buscar en el alcance actual» y subtítulo
  con proyecto y ruta del corpus; ayuda con «Ayuda / Atajos y navegación».
- Verificación: E2E `zoom charts`, `zoom types`, `T3.2 keyboard` PASS; sin errores JS.
  Capturas: `ZOOM-1440.png`, `ZOOM-390.png`, `SEARCH-1440.png`.

## Espesor de la barra de distribución (corrección del Arquitecto)

La solicitud previa de «ancho» se rectificó a **espesor**. Se revirtió el ensanche
(el panel vuelve a su columna y el modal a 1100 px) y se aumentó el grosor de la barra
única de distribución:

- vista normal: 24 px de alto (antes 8 px);
- visor ampliado: 40 px de alto (antes 20 px);
- reserva lateral de 34 px para que el botón ⤢ no pise la barra ni la leyenda.

Capturas: `HOME-DIST-PANEL-1440.png`, `HOME-DIST-PANEL-390.png`, `ZOOM-DIST-1440.png`.
E2E relevante en verde (`zoom charts`, `zoom types`, `T3.1 mobile`, `T3.2 keyboard`).

## Legibilidad de leyenda y subtítulo (corrección del Arquitecto)

La barra única de distribución tenía leyenda y subtítulo poco distinguibles. Se ajustó:

- subtítulo (`chart-sub`): 12,5 px normal y 14 px en zoom, tinta principal;
- leyenda: 12,5 px normal y 14 px en zoom, tinta principal, muestras de color de 10 px;
- subtítulo del visor (`zoomsub`): 13 px, tinta principal.

Capturas actualizadas: `HOME-DIST-PANEL-1440.png`, `HOME-DIST-PANEL-390.png`,
`ZOOM-DIST-1440.png`.
