import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync,existsSync} from 'node:fs'
import {join} from 'node:path'

/* Regresión de la integración UI 0.9.0 (V9), BLP-008: fija que el parche
 * del kit ArqUX-UI-v0.9.0-Alfred quedó aplicado íntegro — hoja v9 enlazada,
 * controles de lectura (#jump9/#top9/#exit9), fuentes Inter locales,
 * reconciliación con nodo vivo y versión 0.9.0/V9 en todas las superficies. */

const STATIC=new URL('../src/arqux/ui/static/',import.meta.url).pathname
const SRC=new URL('../src/arqux/',import.meta.url).pathname
const rd=f=>readFileSync(join(STATIC,f),'utf8')

test('superficies anuncian 0.9.0/V9',()=>{
  const v=JSON.parse(rd('UI-VERSION.json'))
  assert.equal(v.ui_version,'0.9.0')
  assert.equal(v.ui_build,'V9')
  assert.ok(rd('index.html').includes('ArqUX · 0.9.0'),'index sin splash 0.9.0')
  assert.ok(rd('workbench.html').includes('UI v0.9.0'),'workbench sin pie 0.9.0')
  assert.ok(readFileSync(join(SRC,'serve_ui.py'),'utf8').includes('UI/0.9.0'),'serve_ui sin server_version 0.9.0')
  const init=readFileSync(join(SRC,'ui/__init__.py'),'utf8')
  assert.ok(init.includes('0.9.0')&&init.includes('V9'),'ui/__init__.py sin 0.9.0/V9')
})

test('hoja workbench-v9.css enlazada y controles de lectura presentes',()=>{
  for(const f of ['index.html','workbench.html']){
    const h=rd(f)
    assert.ok(h.includes('workbench-v9.css'),f+' sin workbench-v9.css')
    assert.ok(h.includes('id="jump9"')&&h.includes('id="top9"')&&h.includes('id="exit9"'),f+' sin jump9/top9/exit9')
    assert.ok(h.includes('id="density"')&&h.includes('id="motion"'),f+' sin density/motion')
  }
  assert.ok(existsSync(join(STATIC,'styles/workbench-v9.css')),'falta workbench-v9.css')
  assert.ok(existsSync(join(STATIC,'src/v5/workspace-controls.mjs')),'falta workspace-controls.mjs')
})

test('fuentes Inter locales servibles bajo font-src self',()=>{
  for(const f of ['inter-400.woff','inter-700.woff','Inter-OFL.txt'])
    assert.ok(existsSync(join(STATIC,'styles/fonts',f)),'falta '+f)
  const css=rd('styles/workbench-v9.css')+rd('styles/tokens.css')
  const app=readFileSync(join(STATIC,'src/v5/app.mjs'),'utf8')
  assert.ok(/Inter/.test(rd('styles/workbench-v9.css'))||/Inter/.test(rd('styles/tokens.css'))||/Inter/.test(app),'Inter no referenciada')
})

test('dom-reconcile devuelve el nodo vivo (fix iconos duplicados)',()=>{
  const dr=readFileSync(join(STATIC,'src/v5/dom-reconcile.mjs'),'utf8')
  assert.ok(/patchNode[^]*return/.test(dr),'patchNode no devuelve nodo')
})

test('workspaceControls implementa jump/top/exit + foco devuelto',()=>{
  const wc=readFileSync(join(STATIC,'src/v5/workspace-controls.mjs'),'utf8')
  assert.ok(/jump9/.test(wc)&&/top9/.test(wc)&&/exit9/.test(wc),'sin referencias a controles')
  assert.ok(/scrollIntoView/.test(wc),'salto sin scrollIntoView')
  assert.ok(/focus/.test(wc),'sin modo concentración')
})

test('toggle claro/oscuro visible en la topbar (#theme9) con estado aria',()=>{
  for(const f of ['index.html','workbench.html']){
    const h=rd(f)
    assert.ok(h.includes('id="theme9"'),f+' sin #theme9')
    assert.ok(/id="theme9"[^>]*data-act="theme"|data-act="theme"[^>]*id="theme9"/.test(h),'#theme9 sin data-act=theme')
    assert.ok(h.includes('aria-pressed'),'#theme9 sin aria-pressed')
  }
  const css=rd('styles/workbench-v9.css')
  assert.ok(/#theme9 \.th-sun/.test(css)&&/#theme9 \.th-moon/.test(css),'sin alternancia sol/luna')
  const app=readFileSync(join(STATIC,'src/v5/app.mjs'),'utf8')
  assert.ok(/\$\('theme9'\)/.test(app),'applyPrefs no sincroniza #theme9')
})

test('mindmap-canvas: zoom con scroll y dispose/restore (V9)',()=>{
  const mm=readFileSync(join(STATIC,'src/v5/mindmap-canvas.mjs'),'utf8')
  assert.ok(/scrollLeft/.test(mm)&&/scrollTop/.test(mm),'zoom sin compensar scroll')
  assert.ok(/AbortController|dispose/.test(mm),'sin dispose por host')
  assert.ok(/restore/.test(mm),'sin restore de transformación')
})
