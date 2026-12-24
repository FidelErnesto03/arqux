import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync,readdirSync} from 'node:fs'
import {join} from 'node:path'
import {tidyLayout,mindmapSVG,buildMindGraph} from '../src/arqux/ui/static/src/v5/mindmap-canvas.mjs'

/* BLP-004 §10 — MindmapCanvas único (§spec.9/§spec.7): tidy-tree determinista,
 * presets/badges/colapso/pan-zoom, TableFallback, retirada .reltree/.graph/.graphworld. */

const STATIC=new URL('../src/arqux/ui/static/',import.meta.url).pathname
const app=readFileSync(join(STATIC,'src/v5/app.mjs'),'utf8')
const v5=readFileSync(join(STATIC,'styles/workbench-v5.css'),'utf8')
const v8=readFileSync(join(STATIC,'styles/workbench-v8.css'),'utf8')
const markup=[...readdirSync(join(STATIC,'src/v5')).filter(f=>f.endsWith('.mjs'))
  .map(f=>readFileSync(join(STATIC,'src/v5',f),'utf8')),readFileSync(join(STATIC,'index.html'),'utf8')].join('\n')

const TREE={id:'p:X',name:'X',kind:'proyecto',kids:[
  {id:'c:1',name:'C1',kind:'ciclo',kids:[{id:'b:1',name:'B1',kind:'blp'},{id:'b:2',name:'B2',kind:'blp'}]},
  {id:'c:2',name:'C2',kind:'ciclo'}]}

test('CA-01: un solo mecanismo — cero .reltree/.graph/.graphworld en superficie viva',()=>{
  for(const m of markup.matchAll(/[^\n]*\n?/g)){
    const l=m[0];if(/^\s*(\*|\/\/|\/\*)/.test(l))continue // comentarios no cuentan
    assert.ok(!/class="reltree|class='reltree|\.reltree\{|class="graphworld|\.graphworld\{|class="graph\b|\.graph\{/.test(l),
      `mecanismo retirado presente: ${l.trim().slice(0,80)}`)
  }
  assert.ok(!/\.reltree\{|\.graphworld\{|\.graph\{/.test(v5+v8),'CSS retirado presente')
})

test('CA-02: tidy-tree determinista — mismas entradas ⇒ mismas posiciones (padre centrado)',()=>{
  const a=JSON.parse(JSON.stringify(TREE)),b=JSON.parse(JSON.stringify(TREE))
  const l1=tidyLayout([a],{}),l2=tidyLayout([b],{})
  assert.deepEqual({w:l1.w,h:l1.h},{w:l2.w,h:l2.h})
  assert.equal(a._y,(a._vis[0]._y+a._vis[1]._y)/2,'padre centrado entre hijos')
  assert.ok(a._vis[0]._y<a._vis[1]._y,'hojas en filas secuenciales')
  assert.ok(a._x<a._vis[0]._x,'L→R: padre a la izquierda')
})

test('CA-03: presets N-1/N-2/expandir + badges +/− + colapso + pan/zoom/fit presentes',()=>{
  assert.ok(/data-mind-preset/.test(markup)&&/\['1','2','all'\]/.test(markup),'faltan presets N-1/N-2/expandir')
  assert.ok(/data-mind-toggle/.test(markup),'faltan badges +/−')
  assert.ok(/data-mind-zoom="(in|out|fit)"/.test(markup),'faltan zoom/fit')
  assert.ok(/collapsed/.test(markup)&&/mindState/.test(app),'colapso persistente ausente')
  assert.ok(/hydrateMindmaps/.test(app),'pan/zoom no hidratado')
  const mc=readFileSync(join(STATIC,'src/v5/mindmap-canvas.mjs'),'utf8')
  assert.ok(/pointerdown|pointermove/.test(mc),'sin pan por arrastre')
  // navegación real: pan sólo tras umbral — setPointerCapture temprano mataba el click del nodo
  assert.ok(!/pointerdown[^{]*\{[^}]*setPointerCapture/.test(mc),'captura temprana rompe data-go')
  assert.ok(/Math\.hypot/.test(mc),'sin umbral de arrastre')
})

test('UX real: tarjeta expande (data-mind-toggle), navegar es acción dedicada (.mopen data-go)',()=>{
  const svg=mindmapSVG([{id:'p:X',name:'X',kind:'proyecto',go:'p:X',kids:[{id:'c:1',name:'C',kind:'ciclo',go:'c:1'}]}],{label:'t',mind:'m'})
  // la tarjeta no navega: tiene data-mind-toggle (padre con hijos)
  assert.ok(/class="mnode[^"]*"[^>]*data-mind-toggle/.test(svg),'tarjeta padre debe expandir, no navegar')
  assert.ok(!/class="mnode[^"]*"[^>]*data-go=/.test(svg),'la tarjeta no debe llevar data-go (no expulsa)')
  // navegar es el ↗ dedicado
  assert.ok(svg.includes('class="mopen" data-go="p:X"'),'sin botón abrir ↗')
  assert.ok(svg.includes('data-go="c:1"'),'hijo sin abrir')
  // pan con umbral: sin captura temprana
  const mc=readFileSync(join(STATIC,'src/v5/mindmap-canvas.mjs'),'utf8')
  assert.ok(!/pointerdown[^{]*\{[^}]*setPointerCapture/.test(mc),'captura temprana rompe el click')
})

test('CA-04: TableFallback accesible — <details> con la misma data + role=tree en canvas',()=>{
  const svg=mindmapSVG([TREE],{label:'t',collapsed:new Set(),preset:'all',mind:'m'})
  assert.ok(svg.includes('role="tree"'),'canvas sin role=tree')
  assert.ok(/<details class="mind-fallback"/.test(readFileSync(join(STATIC,'src/v5/mindmap-canvas.mjs'),'utf8')),'sin <details> fallback')
  assert.ok(/fallbackHtml/.test(markup),'fallback no alimentado')
  assert.ok(markup.includes('mind-fallback-tree'),'sin contenedor .mind-fallback-tree')
  assert.ok(v5.includes('.mind-fallback')&&v5.includes('.mind-tree'),'CSS fallback ausente')
})

test('CA-05 integración: Relaciones (jerarquía+grafo), Coordinación y Mapa usan el canvas',()=>{
  assert.ok(/mindmapCanvas\(\{mind:'rel-/.test(app),'relations() sin canvas')
  assert.ok(/mindmapCanvas\(\{mind:'coord'/.test(app),'coordinación sin grafo')
  assert.ok(/mindmapCanvas\(\{mind:'map-/.test(app),'mapa del proyecto ausente')
  // el mapa vive en la página (Resumen del proyecto), no en una ficha aparte
  assert.ok(/body\+projectMap\(e\)/.test(app),'mapa no integrado en la vista Resumen')
  assert.ok(!/\['mapa'/.test(app),'tab Mapa residual — debe ser parte de la página')
  assert.ok(/buildMindGraph\(/.test(app),'grafo no construido')
})

test('CA-01 funcional: buildMindGraph — bosque de expansión + aristas extra etiquetadas',()=>{
  const edges=[{from:{kind:'p',id:'X'},to:{kind:'c',id:'C1'},type:'owns'},{from:{kind:'c',id:'C1'},to:{kind:'b',id:'B1'},type:'has'},{from:{kind:'b',id:'B1'},to:{kind:'p',id:'X'},type:'docs'}]
  const {roots,extraEdges}=buildMindGraph(edges,{idOf:(k,id)=>k+':'+id})
  assert.equal(roots.length,1,'una raíz de expansión')
  assert.equal(roots[0].kids[0].kids[0].id,'b:B1','expansión BFS')
  assert.equal(extraEdges.length,1,'arista extra (back-edge) etiquetada')
  assert.equal(extraEdges[0].type,'docs')
})

test('CA-02/CA-03 funcional: svg emite tarjetas por kind, badges y preset clamps',()=>{
  const svg=mindmapSVG([TREE],{label:'t',collapsed:new Set(),preset:'all',mind:'m'})
  assert.ok(svg.includes('class="mnode'),'sin tarjetas')
  assert.ok(svg.includes('mbadge'),'sin badges')
  assert.ok(svg.includes('class="medge"'),'sin aristas bezier')
  const clamped=mindmapSVG([JSON.parse(JSON.stringify(TREE))],{label:'t',preset:'1',mind:'m'})
  assert.ok(clamped.split('mnode').length<svg.split('mnode').length,'preset N-1 no recorta')
  const col=mindmapSVG([JSON.parse(JSON.stringify(TREE))],{label:'t',preset:'all',collapsed:new Set(['c:1']),mind:'m'})
  assert.ok(!col.includes('data-n="b:1"'),'colapso debe ocultar los hijos')
  assert.ok(col.includes('data-n="c:1"'),'CONTRASTE: el nodo colapsado debe SEGUIR visible (bug: desaparecía)')
})

test('regresión colapso/expansión: nodo visible; preset N-1 no bloquea la apertura manual',()=>{
  // nodo colapsado en preset all → sigue en el mapa, hijos ocultos
  const col=mindmapSVG([JSON.parse(JSON.stringify(TREE))],{label:'t',preset:'all',collapsed:new Set(['c:1']),mind:'m'})
  assert.ok(col.includes('data-n="c:1"'),'colapsar no debe eliminar la tarjeta pulsada')
  assert.ok(!col.includes('data-n="b:1"'),'hijos ocultos al colapsar')
  // preset N-1: por defecto c:1 sin hijos; expanded override los muestra
  const n1=mindmapSVG([JSON.parse(JSON.stringify(TREE))],{label:'t',preset:'1',mind:'m'})
  assert.ok(n1.includes('data-n="c:1"')&&!n1.includes('data-n="b:1"'),'N-1 debe mostrar c:1 sin hijos')
  const exp=mindmapSVG([JSON.parse(JSON.stringify(TREE))],{label:'t',preset:'1',expanded:new Set(['c:1']),mind:'m'})
  assert.ok(exp.includes('data-n="b:1"'),'expansión manual debe superar el preset N-1')
})

test('todos los nodos con datos expanden: BLP→tareas §14 (lazy) + tarea/BLP→evidencia',()=>{
  // nodo lazy (BLP con cuerpo no cargado aún) muestra badge + aunque kids=[]
  const lazy=mindmapSVG([{id:'blp:X/CYCLE-1/BLP-1',name:'BLP-1',kind:'blp',lazy:true,kids:[],total:0,go:'blp:X/CYCLE-1/BLP-1'}],{label:'t',mind:'m'})
  assert.ok(lazy.includes('data-mind-toggle="blp:X/CYCLE-1/BLP-1"'),'nodo lazy sin acción de expansión')
  assert.ok(lazy.includes('mbadge'),'nodo lazy sin badge')
  // enriquecimiento real cableado en app.mjs
  assert.ok(/mindExtraKids/.test(app)&&/withExtraMind/.test(app),'sin enriquecimiento del árbol')
  assert.ok(/rec\.data\?\.tasks/.test(app)&&/bptask:/.test(app),'BLP no expande a tareas §14')
  assert.ok(/S\.events/.test(app)&&/evMindNode/.test(app),'tarea/BLP no expande a evidencia')
  assert.ok(/blueprintDetail\(bp\[0\],bp\[1\],bp\[2\]\)/.test(app),'expandir BLP no dispara carga §14')
  // buildHierarchy (relations) y projectMap usan el enriquecimiento
  assert.ok(/const ex=withExtraMind\(n\.id/.test(app),'toMind (relations) sin extra')
  assert.ok(/const ex=withExtraMind\(id,kids/.test(app),'projectMap sin extra')
})
