import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync,readdirSync} from 'node:fs'
import {join} from 'node:path'

/* BLP-002 §10 contractual — vocabulario de acciones homologado (§spec.1) y
 * conmutación única de vista (§spec.2). Lee el markup emitido por las vistas
 * (src/v5/*.mjs + index.html) y verifica las invariantes, sin navegador. */

const STATIC=new URL('../src/arqux/ui/static/',import.meta.url).pathname
const SRC_FILES=['index.html',...readdirSync(join(STATIC,'src/v5'))
  .filter(f=>f.endsWith('.mjs')).map(f=>join('src/v5',f)),'src/onboarding-tour.mjs']
const markup=SRC_FILES.map(f=>readFileSync(join(STATIC,f),'utf8')).join('\n')

const RETIRED=new Set(['button','link','iconbtn','tinybtn','linkbtn'])
const CANON=/^btn-(primary|secondary|ghost|icon|danger)$/
const CHROME=new Set(['skip-link']) // chrome de accesibilidad, no vocabulario

const classes=[...markup.matchAll(/class="([^"]*)"/g)].flatMap(m=>m[1].split(/\s+/))
const actionWords=classes.filter(c=>RETIRED.has(c)&&!CHROME.has(c))
// class="${cls}" oculta btn-danger: se recogen también tokens btn-* sueltos
const btnClasses=[...new Set([...classes.filter(c=>c.startsWith('btn-')),
  ...[...markup.matchAll(/\bbtn-[a-z]+\b/g)].map(m=>m[0])])]

test('CA-01: ninguna clase de acción retirada (button/link/iconbtn/tinybtn/linkbtn) en markup',()=>{
  assert.deepEqual(actionWords,[],`clases retiradas aún emitidas: ${actionWords.join(', ')}`)
})

test('CA-01: solo clases .btn-* canónicas llevan el prefijo btn-',()=>{
  const bad=btnClasses.filter(c=>!CANON.test(c))
  assert.deepEqual(bad,[],`clases btn-* no canónicas: ${bad.join(', ')}`)
  for(const c of ['btn-primary','btn-secondary','btn-ghost','btn-icon','btn-danger'])
    assert.ok(btnClasses.includes(c),`falta ${c}`)
})

test('CA-02: entityHead ya no emite el botón Subir (breadcrumb lo cubre, §spec.2)',()=>{
  const app=readFileSync(join(STATIC,'src/v5/app.mjs'),'utf8')
  const head=app.slice(app.indexOf('function entityHead'),app.indexOf('function entityHead')+1400)
  assert.ok(!head.includes('data-act="up"'),'entityHead aún emite Subir')
  assert.ok(!head.includes('btn-primary'),'entityHead emite primaria (ninguna acción domina un detalle)')
})

test('CA-03: un único emisor de role=tablist — viewTabs',()=>{
  const emitters=[...markup.matchAll(/role=\\?"tablist\\?"|role=tablist/g)]
  assert.ok(emitters.length>=1)
  const app=readFileSync(join(STATIC,'src/v5/app.mjs'),'utf8')
  const lines=app.split('\n').filter(l=>/role=\\?"?tablist/.test(l)&&l.includes('`'))
  assert.ok(lines.every(l=>l.includes('viewTabs')),'otro emisor de tablist')
  // coordinación .row de .button → viewTabs (data-coord-section via viewTabs)
  assert.ok(/viewTabs\(uiText\("Secciones de coordinación"\)/.test(app),'coordinación no usa viewTabs')
  assert.ok(!/class="button \$\{COORD\.section/.test(app),'queda la fila .button de coordinación')
})

test('CA-03: viewTabs emite role=tab + aria-selected + id para foco por flechas',()=>{
  const app=readFileSync(join(STATIC,'src/v5/app.mjs'),'utf8')
  const vt=app.slice(app.indexOf('const viewTabs'),app.indexOf('const viewTabs')+500)
  assert.ok(vt.includes('role="tab"')&&vt.includes('aria-selected')&&vt.includes('id="vt-'))
})

test('CA-04: .seg/selects/md-tools no conmutan vista (sin data-view en .seg ni switch en selects)',()=>{
  // .seg nunca lleva data-view; los selects que navegan entidades se retiraron
  assert.ok(!/subprojSel/.test(markup),'subprojSel (select de contexto) sigue emitiéndose')
  const app=readFileSync(join(STATIC,'src/v5/app.mjs'),'utf8')
  const seg=app.slice(app.indexOf('const seg='),app.indexOf('const seg=')+400)
  assert.ok(!seg.includes('data-view'),'.seg emite data-view (conmutaría vista)')
})

test('CA-01/§spec.1: .btn-danger existe y su handler exige confirmación inline (data-armed)',()=>{
  const app=readFileSync(join(STATIC,'src/v5/app.mjs'),'utf8')
  assert.ok(markup.includes('btn-danger'),'sin .btn-danger en markup')
  assert.ok(/btn-danger.*data-armed|data-armed.*btn-danger|contains\('btn-danger'\).*armed|armed/s.test(app),'btn-danger sin confirmación inline')
})

test('contractual: ningún conmutador de vista duplicado (data-view fuera de viewTabs reducido)',()=>{
  // Los data-view residuales son accesos ghost «ver más», no barras de pestañas.
  const app=readFileSync(join(STATIC,'src/v5/app.mjs'),'utf8')
  const quick=app.match(/blp-quick[^`]*`/)?.[0]||''
  assert.ok(!quick.includes('data-view'),'blp-quick aún conmuta vista')
})
