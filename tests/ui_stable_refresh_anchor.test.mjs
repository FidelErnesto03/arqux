import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'
import {captureAnchor,resolveAnchor} from '../src/arqux/ui/static/src/v5/scroll-anchor.mjs'

/* Regresión del punto de lectura en refresco (smoke humano v1.2.0, BLP-001):
 * refreshLive purga recursos y la vista pasa por skeletons más bajos que el
 * documento real; el scrollTop en píxeles se clampeaba a ~0 y renderSoft
 * consolidaba la pérdida. El ancla debe ser un elemento, no píxeles. */

const STATIC=new URL('../src/arqux/ui/static/',import.meta.url).pathname
const rd=f=>readFileSync(join(STATIC,f),'utf8')

// DOM mínimo: tagName/children/parentElement/getBoundingClientRect/querySelectorAll
function el(tag,rect,kids=[]){
  const n={tagName:tag,rect,children:kids,parentElement:null,
    getBoundingClientRect(){return this.rect},
    querySelectorAll(){const out=[];const walk=x=>{for(const c of x.children||[]){out.push(c);walk(c)}};walk(this);return out}}
  for(const k of kids)k.parentElement=n
  return n
}

test('captureAnchor ancla el primer elemento visible con camino de índices',()=>{
  const p=el('P',{top:300,bottom:330,height:30})
  const div=el('DIV',{top:290,bottom:340,height:50},[p])
  const sec=el('SECTION',{top:280,bottom:350,height:70},[div])
  const head=el('H1',{top:110,bottom:140,height:30})
  const content=el('MAIN',{top:100,bottom:500,height:400},[sec,head])
  // Orden de querySelectorAll es document order: sec primero, su h2 visible
  const a=captureAnchor(content)
  assert.equal(a.dy,280-100,'dy debe ser el offset del top del elemento vs viewport')
  assert.deepEqual(a.path,[['SECTION',0]],'camino esperado')
})

test('captureAnchor salta elementos sin área visible',()=>{
  const hidden=el('P',{top:0,bottom:0,height:0})
  const visible=el('P',{top:200,bottom:230,height:30})
  const sec=el('SECTION',{top:0,bottom:0,height:0},[hidden])
  const sec2=el('SECTION',{top:190,bottom:240,height:50},[visible])
  const content=el('MAIN',{top:100,bottom:500,height:400},[sec,sec2])
  const a=captureAnchor(content)
  // querySelectorAll devuelve sec2 antes que su hijo P (orden de documento)
  assert.deepEqual(a.path,[['SECTION',1]])
  assert.equal(a.dy,90)
})

test('resolveAnchor reubica tras re-render y devuelve null si la estructura cambió',()=>{
  const p=el('P',{top:300,bottom:330,height:30})
  const content=el('MAIN',{top:100,bottom:500,height:400},[el('SECTION',{top:290,bottom:340,height:50},[p])])
  const anchor=captureAnchor(content)
  // Re-render: misma estructura, nuevo árbol (skeleton→contenido)
  const p2=el('P',{top:300,bottom:330,height:30})
  const sec2=el('SECTION',{top:290,bottom:340,height:50},[p2])
  const rebuilt=el('MAIN',{top:100,bottom:500,height:400},[sec2])
  assert.equal(resolveAnchor(rebuilt,anchor.path),sec2,'el ancla debe sobrevivir al re-render idéntico')
  // Estructura distinta (sección convertida en otro tag): null, sigue pendiente
  const changed=el('MAIN',{top:100,bottom:500,height:400},[el('ARTICLE',{top:290,bottom:340,height:50},[el('P',{top:300,bottom:330,height:30})])])
  assert.equal(resolveAnchor(changed,anchor.path),null)
})

test('integración: app.mjs captura el ancla antes del re-render y la aplica en render()',()=>{
  const app=rd('src/v5/app.mjs')
  assert.ok(app.includes("from './scroll-anchor.mjs'"),'app.mjs no importa scroll-anchor')
  const refresh=app.indexOf('async function refreshLive')
  const cap=app.indexOf('captureAnchor',refresh)
  const render=app.indexOf('render(false)',cap)
  assert.ok(cap>0&&render>cap,'refreshLive debe capturar el ancla ANTES de render(false)')
  assert.ok(app.includes('scrollRestore={id:cur().id'),'refreshLive no arma la restauración')
  assert.ok(app.includes('resolveAnchor(pane,scrollRestore.path)'),'render() no resuelve el ancla')
  assert.ok(app.includes('scrollRestore.rev!==navigationRevision'),'la restauración no se invalida por interacción')
  assert.ok(app.includes("'wheel','touchstart','pointerdown'"),'scroll manual no suelta la restauración')
})

test('overflow: la topbar envuelve y los headers de panel no desbordan',()=>{
  const v9=rd('styles/workbench-v9.css')
  assert.ok(/@media\(max-width:1050px\)\{[^@]*\.app \.top\{flex-wrap:wrap/.test(v9),'topbar sin wrap en 801–1050px')
  assert.ok(/\.app \.top \.crumb\{order:9;flex:1 1 100%\}/.test(v9),'crumb no baja a su propia fila')
  assert.ok(/\.app \.top \.fresh-label\{[^}]*text-overflow:ellipsis/.test(v9),'badge de frescura sin ellipsis')
  assert.ok(/\.app \.sectionhead\{flex-wrap:wrap\}/.test(v9),'sectionhead no envuelve')
  assert.ok(/\.app \.sectionhead>\*\{min-width:0\}/.test(v9),'hijos de sectionhead sin min-width:0')
  assert.ok(/\.app \.md-tools\{flex-wrap:wrap/.test(v9),'herramientas MD no envuelven')
})

test('botón Actualizar del lector MD es solo símbolo (tooltip vía title/aria-label)',()=>{
  const app=rd('src/v5/app.mjs')
  assert.ok(app.includes('data-act="md-refresh" aria-label'),'md-refresh sin aria-label')
  assert.ok(/data-act="md-refresh"[^>]*>↻<\/button>/.test(app),'md-refresh debe renderizar solo ↻')
  assert.ok(!app.includes('uiText("↻ Actualizar")'),'la etiqueta de texto debe estar retirada del botón')
})
