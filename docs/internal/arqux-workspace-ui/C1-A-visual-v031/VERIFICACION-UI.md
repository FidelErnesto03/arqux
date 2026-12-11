# Verificación de consistencia UI — procedimiento repetible

Estado: 2026-12-11 · portal vivo (`127.0.0.1:43100`) · snapshot de la corrida
`generated_at` en el JSON del gate.

Cubre los pendientes 3, 4, 5, 6 y 7 del issue
`2026-12-09-pendientes-de-verificacion-de-consistencia-ui-da`. Los pendientes
1 y 2 (duplicados históricos y definición de totales) se documentan al final:
el código ya deduplica, pero mover archivos de datos requiere decisión del
Arquitecto.

## Qué verifica el gate

`tests/browser-ui-consistency.py` (Playwright/Chrome, solo lectura):

1. **Matriz de ciclos** — para cada proyecto del snapshot:
   - opciones del selector `#cycleSel` == botones `.cycletrack` == `cycle.list`;
   - IDs completos, sin duplicados;
   - contador del selector declarado;
   - todos los botones visibles, dentro del track y sin solape por fila.
2. **Muestra fija de BLPs largas** (`ARQUX/CYCLE-20/BLP-009`,
   `ENVX_MCP/CYCLE-03/BLP-001`):
   - el panel contiene al lector (`panel.bottom >= reader.bottom`);
   - sin overflow horizontal del lector;
   - la toolbar sticky pertenece al panel;
   - ningún ancestro recorta (`max-height`/`overflow: hidden|clip`);
   - el TOC no se solapa con el lector;
   - las mismas condiciones se repiten con zoom al 130 % (reflow real).

El gate imprime JSON y sale con código 1 si algo falla:

```bash
cd docs/internal/arqux-workspace-ui/C1-A-visual-v031
python3 tests/browser-ui-consistency.py --json-out /tmp/ui-consistency.json
# solo la muestra de BLPs:
python3 tests/browser-ui-consistency.py --blps-only
```

Requiere el portal vivo y su token (`<workspace>/.arqux/serve.token`, o
`--token`). Es de solo lectura: navega y consulta `/api/*` con GET.

## Contrato de superficies del lector

`tests/reader-surface.test.mjs` fija por código:

- `mdReaderSection` siempre devuelve `<section class="panel section md-panel">`
  con `.md-layout` y `.brainview.md-reader` dentro de la misma superficie;
- el zoom usa `style.zoom` (reflowea); `transform: scale()` queda prohibido
  porque no altera el layout y el documento desbordaba el panel;
- `.panel` aporta el fondo y las superficies del lector no declaran
  `max-height` ni `overflow: hidden|clip` (las tablas internas sí pueden
  scrollear).

## Build servido vs fuente

- `npm test` ejecuta `pretest` → `npm run build:v5`; el suite siempre corre
  contra un `dist/` recién construido.
- `tests/build-sync.test.mjs` ya **no hace skip**: si `dist/` falta o no
  coincide byte a byte con `src/`, falla con el comando correctivo.
- CI: job `ui-prototype` en `.github/workflows/ci.yml` hace `npm ci` y
  `npm test` (construye antes de testear).

## Límites

- Geometría medida a 1440×900; el layout responsive de 700/1150 px no se
  somete al gate de geometría.
- La muestra de BLPs largas es fija (2); la matriz de ciclos cubre todos los
  proyectos del snapshot, no las 700+ BLPs una por una.
- El gate verifica DOM/geometría, no captura visual ni contraste (eso queda en
  `a11y`/`visual` del prototipo).
- `cycle.list` y el detalle vivo deben responder en < 15 s por proyecto.

## Totales y duplicados

Definición vigente en código: `blps.total` es el conteo **único** que devuelve
`blueprint.list` por `(cycle, id)`; `duplicates_count` y `cycle_mismatch`
reportan las filas desplazadas sin inflar el total. El drill vivo usa la misma
fuente, así que inventario y detalle son comparables.

Pendiente de decisión (no ejecutado): mover/corregir los archivos históricos
que declaran un ciclo distinto al de su carpeta
(`ARQUX/.arqux/cycles/CYCLE-17/blueprints/BLP-003.md` y `BLP-004.md` declaran
`CYCLE-18`; `mi_club/.arqux/cycles/CYCLE-02/blueprints/BLP-001.md` declara
`CYCLE-01`). Hasta que el Arquitecto autorice el movimiento, se mantiene la
deduplicación en lectura y los contadores de duplicados.
