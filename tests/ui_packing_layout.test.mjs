import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync,readdirSync} from 'node:fs'
import {join} from 'node:path'

/* BLP-003 §10 — packing-grid auto-fit por contenido (§spec.3) y tokens.css
 * fuente única (§spec.11). Lee CSS + markup emitido; viewport_util se mide
 * estructuralmente: auto-fit no produce celdas vacías (util≈1 por construcción)
 * mientras que repeat(N) fija con contenido < N sí las produce. */

const STATIC=new URL('../src/arqux/ui/static/',import.meta.url).pathname
const v5=readFileSync(join(STATIC,'styles/workbench-v5.css'),'utf8')
const v8=readFileSync(join(STATIC,'styles/workbench-v8.css'),'utf8')
const tk=readFileSync(join(STATIC,'styles/tokens.css'),'utf8')
const html=readFileSync(join(STATIC,'index.html'),'utf8')
const markup=readdirSync(join(STATIC,'src/v5')).filter(f=>f.endsWith('.mjs'))
  .map(f=>readFileSync(join(STATIC,'src/v5',f),'utf8')).join('\n')+html

const MIGRATED=['metrics','donuts','identity-card-grid','knowledge-circuit',
  'identity-form','identity-prf-grid','compare','split','palgrid','sessionref']

test('CA-01: ningún grid de contenido usa repeat(N) fija en el CSS vivo',()=>{
  const fixed=[...v5.matchAll(/[a-z.,: >#-]+\{[^}]*repeat\((\d+)[^}]*\}/g)]
    .concat([...v8.matchAll(/[a-z.,: >#-]+\{[^}]*repeat\((\d+)[^}]*\}/g)])
  assert.deepEqual(fixed.map(m=>m[0].slice(0,60)),[],
    `grids fijas restantes: ${fixed.map(m=>m[0].slice(0,50)).join(' | ')}`)
})

test('CA-01/CA-02 (estructural): toda grid migrada emite packing-grid → auto-fit (util≈1, sin huecos)',()=>{
  const emitted=new Set()
  for(const m of markup.matchAll(/class="([^"]*)"/g)){
    const toks=m[1].split(/\s+/)
    for(const c of MIGRATED)if(toks.includes(c))emitted.add(c+':'+(toks.includes('packing-grid')?'packing':'SIN-PACKING'))
  }
  const bad=[...emitted].filter(e=>e.endsWith('SIN-PACKING'))
  assert.deepEqual(bad,[],`grids migradas sin packing-grid: ${bad.join(', ')}`)
  // cada clase migrada define su --card-min (D-2) o es el patrón canónico
  for(const c of MIGRATED)
    assert.ok(new RegExp(`\\.${c}\\{[^}]*--card-min`).test(v5)||['sessionref'].includes(c),
      `${c} sin --card-min contextual`)
})

test('CA-03: tokens.css es la única fuente de tokens (v5/v8 sin :root|body{--})',()=>{
  assert.ok(!/:root\s*\{/.test(v5),'v5 aún declara :root')
  assert.ok(!/:root\s*\{/.test(v8),'v8 aún declara :root')
  assert.ok(!/body[^{]*\{--/.test(v8),'v8 aún declara body{--*}')
  assert.ok(/:root\s*\{/.test(tk),'tokens.css no tiene :root')
  assert.ok(html.indexOf('tokens.css')<html.indexOf('workbench-v5.css'),
    'tokens.css debe cargarse antes que workbench')
  assert.ok(/--card-min:300px/.test(tk)&&/--gap:/.test(tk),'faltan tokens de packing')
})

test('CA-04: CSS dormido eliminado (priority-grid/statusnow/donut-grid/graph/relempty)',()=>{
  for(const cls of ['priority-grid','statusnow','donut-grid','relempty'])
    assert.ok(!new RegExp(`\\.${cls}\\b`).test(v5+v8),`${cls} sigue en CSS vivo`)
  for(const cls of ['graphcol','gnode','glabel'])
    assert.ok(!new RegExp(`\\.${cls}\\b`).test(v5+v8),`${cls} sigue en CSS vivo`)
  assert.ok(!/\.graph\{/.test(v5),'.graph sigue en v5')
  // widgets.mjs ya no protege .statusnow (CSS borrado)
  const w=readFileSync(join(STATIC,'src/v5/widgets.mjs'),'utf8')
  assert.ok(!w.includes('statusnow'),'widgets.mjs aún referencia .statusnow')
})

test('§spec.3: packing-grid canónico + spans semánticos definidos',()=>{
  assert.ok(/\.packing-grid\{[^}]*auto-fit[^}]*minmax\(min\(var\(--card-min/.test(v5),
    'regla .packing-grid canónica ausente')
  assert.ok(/\.packing-grid>\.span-2\{grid-column:span 2\}/.test(v5),'falta .span-2')
  assert.ok(/\.packing-grid>\.span-full\{grid-column:1\/-1\}/.test(v5),'falta .span-full')
  // span-full integrado en el mecanismo de span ancho de wb-sections (v8)
  assert.ok(/\.span-full,/.test(v8)||/\.span-full\b/.test(v8),'span-full no integrado en v8')
})

test('contractual: la sección de comparación directa es span-full dentro de la grid',()=>{
  const app=readFileSync(join(STATIC,'src/v5/app.mjs'),'utf8')
  assert.ok(/class="panel section span-full" data-chart="\$\{uiText\("Comparación directa"\)\}"/.test(app),
    'comparación directa sin span-full')
})
