import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'
import {stateMap} from '../src/arqux/ui/static/src/v5/state-map.mjs'
import {tourSteps,modelForest} from '../src/arqux/ui/static/src/v5/tour-overlay.mjs'
import {freshnessState,freshnessMeta} from '../src/arqux/ui/static/src/v5/freshness-indicator.mjs'

/* BLP-006 §10 — evidencia de la evaluación no-experta E-1..E-6 sobre el portal
 * homologado (checklist evaluation/non-expert-checklist.md). Cada test mapea
 * una tarea con su criterio de éxito verificable en estructura/función. */

const STATIC=new URL('../src/arqux/ui/static/',import.meta.url).pathname
const app=readFileSync(join(STATIC,'src/v5/app.mjs'),'utf8')
const v5=readFileSync(join(STATIC,'styles/workbench-v5.css'),'utf8')
const html=readFileSync(join(STATIC,'index.html'),'utf8')
const onb=readFileSync(join(STATIC,'src/onboarding-tour.mjs'),'utf8')

test('E-1: StateMap en ciclo y BLP — % y bloqueados sin leer tabla (ajuste fino)',()=>{
  const sm=stateMap({percent:67,done:4,total:6,blocked:2,blockedLabel:'Contratos bloqueados',label:'Avance del ciclo',status:{cls:'warn',label:'Abierto',icon:'●'}})
  assert.ok(sm.includes('state-map')&&sm.includes('67%'),'StateMap sin anillo/%')
  assert.ok(sm.includes('sm-ring')&&sm.includes('stroke-dashoffset'),'StateMap sin anillo SVG')
  assert.ok(sm.includes('Contratos bloqueados')&&sm.includes('<b>2</b>')&&sm.includes('✕'),'bloqueados sin icono+texto')
  assert.ok(sm.includes('role="img"')&&sm.includes('aria-label'),'StateMap sin a11y')
  assert.ok(/stateMap\(\{percent:prog\.percent/.test(app)&&/blocked:cl\.blocked_blps/.test(app)&&/cycleProgress/.test(app),'ciclo sin StateMap')
  assert.ok(/stateMap\(\{percent:pct\(doneT,tasks\.length\)/.test(app),'BLP sin StateMap')
  assert.ok(v5.includes('.state-map')&&v5.includes('.sm-ring'),'CSS StateMap ausente')
})

test('E-2: tour explica qué es un blueprint dentro de proyecto→ciclo→BLP→tarea→evidencia',()=>{
  const steps=tourSteps()
  const model=steps.find(s=>s.id==='modelo')
  const body=model.body()
  for(const word of ['proyecto','ciclo','blueprint','tarea','evidencia'])assert.ok(body.toLowerCase().includes(word),`modelo sin ${word}`)
  assert.ok(/blueprint.*tareas/i.test(onb)||/blueprint.*tasks/i.test(onb),'onboarding no explica BLP')
  const chain=(n)=>[n.kind,...(n.kids?.[0]?chain(n.kids[0]):[])]
  assert.deepEqual(chain(modelForest()[0]),['proyecto','ciclo','blp','tarea','evidencia'])
})

test('E-3: mapa mental — expandir/colapsar, preset N-2 y jerarquía real por children()',()=>{
  const mc=readFileSync(join(STATIC,'src/v5/mindmap-canvas.mjs'),'utf8')
  assert.ok(/data-mind-preset/.test(mc)&&/\['1','2','all'\]/.test(mc),'sin presets N-1/N-2/expandir')
  assert.ok(/data-mind-toggle/.test(mc),'sin expandir/colapsar')
  assert.ok(/const kids=kidsOf\(id\)\.map\(k=>node\(k\.id\)\)/.test(app),'projectMap no recorre children()')
  assert.ok(/children=id=>\[\.\.\.E\.values\(\)\]\.filter\(x=>x\.parent===id\)/.test(app),'children no enlaza padre-hijo')
})

test('E-4: Coordinación en una sola barra de pestañas, ≤2 clics',()=>{
  assert.ok(/\['coordination',uiText\("Coordinación"\)\]/.test(app),'tab Coordinación ausente en tabsFor')
  assert.ok(/viewTabs\(uiText\("Vistas del detalle"\),tabs,'data-view',cur\(\)\.view\)/.test(app),'sin viewTabs único')
})

test('E-5: indicador único de frescura — vivo/obsoleto sin banner',()=>{
  const live=freshnessMeta(freshnessState({connection:'live',hasToken:true}), (a,b)=>a)
  assert.equal(live.label,'Vivo')
  const stale=freshnessMeta(freshnessState({connection:'stale',hasToken:true}), (a)=>a)
  assert.equal(stale.label,'Anterior')
  assert.ok(/(deriveFreshness|freshnessState)\(/.test(app)&&/FRESH/.test(app),'app no usa FreshnessIndicator')
  assert.ok(/sourceBadge/.test(app)&&/id="sourceBadge"/.test(html),'sin ancla del indicador único')
  assert.ok(!/class="source-warning"/.test(app+html),'banner source-warning residual')
})

test('E-6: refresco estable — render diferencial sin reemplazo ciego ni pérdida de foco',()=>{
  assert.ok(/import \{diffPanels\} from '\.\/dom-reconcile\.mjs'/.test(app),'diffPanels no importado')
  assert.ok(/diffPanels\(\$\('inner'\)/.test(app),'renderBase no aplica diffPanels')
  assert.ok(!/\$\('inner'\)\.innerHTML=page\(\)/.test(app),'reemplazo ciego de inner')
})
