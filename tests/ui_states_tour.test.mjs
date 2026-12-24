import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'
import {skeleton,emptyState,inlineError,statePill,stateView} from '../src/arqux/ui/static/src/v5/states.mjs'
import {tourSteps,modelForest,modelSvg,modelBlock} from '../src/arqux/ui/static/src/v5/tour-overlay.mjs'

/* BLP-005 §10 — estados didácticos unificados (§spec.6) + tour del modelo
 * mental (§spec.10) con MindmapCanvas sobre proyecto sintético del portal. */

const STATIC=new URL('../src/arqux/ui/static/',import.meta.url).pathname
const app=readFileSync(join(STATIC,'src/v5/app.mjs'),'utf8')
const v5=readFileSync(join(STATIC,'styles/workbench-v5.css'),'utf8')
const tour=readFileSync(join(STATIC,'src/v5/tour-overlay.mjs'),'utf8')
const onb=readFileSync(join(STATIC,'src/onboarding-tour.mjs'),'utf8')
const tourHtml=readFileSync(join(STATIC,'tour.html'),'utf8')

test('CA-01: un modelo de estados reutilizable — loading/vacío/error/pill desde states.mjs',()=>{
  const sk=skeleton({lines:2,label:'Cargando datos',minH:120})
  assert.ok(sk.includes('state-skeleton')&&sk.includes('aria-busy="true"')&&sk.includes('min-height:120px'),'skeleton no reserva altura')
  assert.ok(sk.includes('sk-line')&&sk.includes('Cargando datos'),'skeleton sin líneas/etiqueta accesible')
  assert.ok(v5.includes('.state-skeleton')&&v5.includes('@keyframes sk-sweep')&&v5.includes('prefers-reduced-motion'),'CSS skeleton ausente/reducido')
  assert.ok(/stateView/.test(app)&&/from '\.\/states\.mjs'/.test(app),'app no usa el componente de estados')
  // router de notice: loading→skeleton, vacío→empty-state didáctico
  assert.ok(/neutral&&\/\^\(Consultando\|Cargando\)/.test(app),'notice no deriva loading a skeleton')
  assert.ok(/neutral&&\/\^Sin\\b\//.test(app),'notice no deriva vacío a emptyState')
})

test('CA-02: vacío didáctico — icono + qué es + acción sugerida (nunca solo «Sin X»)',()=>{
  const e=emptyState({title:'Sin RUNs',what:'Un RUN es una instancia de trabajo.',actionLabel:'Actualizar',actionAttrs:'data-coord-refresh="1"'})
  assert.ok(e.includes('empty-state')&&e.includes('eico')&&e.includes('empty-title')&&e.includes('empty-what'),'estructura didáctica incompleta')
  assert.ok(e.includes('<button')&&e.includes('Actualizar')&&e.includes('data-coord-refresh'),'sin acción sugerida')
  assert.ok(e.includes('role="status"'),'vacío sin role=status')
  assert.ok(/emptyState\(\{title:uiText\("Sin credenciales/.test(app)&&/data-cred-new="1"/.test(app),'vacío de credenciales sin acción')
  assert.ok(/emptyState\(\{title:uiText\("Sin autorizaciones/.test(app)&&/data-grant-new="1"/.test(app),'vacío de grants sin acción')
  assert.ok(/emptyState\(\{title:s,what:uiText\("Este bloque/.test(app)&&/actionLabel:uiText\("Actualizar datos"\)/.test(app),'vacío genérico sin acción')
})

test('CA-03: error inline + reintentar; estado nunca solo color (icono+texto+pill)',()=>{
  const er=inlineError({message:'timeout',retryKey:'k1'})
  assert.ok(er.includes('state-error')&&er.includes('role="alert"'),'error no inline/alert')
  assert.ok(er.includes('data-retry="k1"')&&er.includes('btn-secondary'),'error sin reintentar')
  assert.ok(er.includes('state-ico')&&er.includes('!'),'error sin icono')
  assert.ok(/const readError=\(r,key\)=>inlineError/.test(app),'readError no usa inlineError')
  assert.ok(/pill=s=>`<span class="pill \$\{stateClass\(s\)\}"><span class="pill-ico" aria-hidden="true">\$\{STATUS_GLYPH\[s\]\|\|'•'\}<\/span>/.test(app),'pill sin icono')
  const p=statePill({icon:'✓',label:'Vivo',cls:'ok'})
  assert.ok(p.includes('pill-ico')&&p.includes('Vivo')&&p.includes('ok'),'statePill sin icono+texto')
  assert.ok(v5.includes('.state-error')&&v5.includes('.pill-ico'),'CSS error/pill ausente')
})

test('CA-04: tour de 5 pasos enseña el modelo con el mapa mental sobre proyecto sintético',()=>{
  const steps=tourSteps()
  assert.equal(steps.length,5,'el tour debe tener 5 pasos')
  assert.deepEqual(steps.map(s=>s.id),['proyecto','modelo','estado','solo-lectura','ayuda'],'orden D-6')
  assert.ok(steps.some(s=>s.mind),'ningún paso con mapa mental')
  const forest=modelForest()
  const chain=(n)=>{let out=[n.kind];if(n.kids&&n.kids[0])out=out.concat(chain(n.kids[0]));return out}
  assert.deepEqual(chain(forest[0]),['proyecto','ciclo','blp','tarea','evidencia'],'modelo sintético incompleto')
  assert.ok(forest[0].name==='mi-proyecto','proyecto sintético del propio portal')
  const svg=modelSvg()
  assert.ok(svg.includes('mnode')&&svg.includes('medge'),'mapa mental no renderizado en tour')
  const block=modelBlock()
  assert.ok(block.includes('<details')&&block.includes('mind-tree'),'fallback textual ausente')
  assert.ok(block.includes('mlegend'),'leyenda ausente')
})

test('CA-04/CA-05: tour integrado en el portal (overlay) y en la guía de primeros pasos',()=>{
  assert.ok(/from '\.\/tour-overlay\.mjs'/.test(app)&&/startTour\(\)/.test(app),'portal sin tour')
  assert.ok(/data-tour-start="1"/.test(app),'ayuda sin botón de tour')
  assert.ok(/modelBlock/.test(tour)&&/tourSteps/.test(tour),'overlay sin modelo')
  assert.ok(/mindmapSVG/.test(onb)&&/modelForest/.test(onb),'onboarding-tour sin mapa mental')
  assert.ok(/step1Title/.test(onb)&&/step5Body/.test(onb),'onboarding-tour sin 5 pasos')
  assert.ok(tourHtml.includes('tokens.css')&&tourHtml.includes('onboarding-tour.css'),'tour.html sin tokens')
  assert.ok(v5.includes('.tour-panel')&&v5.includes('.tour-spot'),'CSS overlay del tour ausente')
})
