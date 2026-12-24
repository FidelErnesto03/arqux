import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'

/* Regresión de desbordamientos (auditoría en vivo Playwright: 0 desbordes en
 * 320/375/768/1024/1254/1440 px y rutas/pestañas). El texto largo dentro de
 * botones-tarjeta no debe heredar nowrap ni empujar grids. */

const STATIC=new URL('../src/arqux/ui/static/',import.meta.url).pathname
const v8=readFileSync(join(STATIC,'styles/workbench-v8.css'),'utf8')

test('tarjetas .wb-record y .metric envuelven texto largo (no heredan nowrap de botones)',()=>{
  assert.ok(/\.wb-record\{[^}]*white-space:normal[^}]*overflow-wrap:anywhere/.test(v8),'.wb-record no envuelve')
  assert.ok(/\.metric[^{]*\{[^}]*white-space:normal/.test(v8),'.metric no envuelve')
  assert.ok(/\.metric \.num,\.metric \.label,\.metric \.note/.test(v8),'hijos de .metric sin wrap')
})

test('grids y contenedores no crecen por contenido: min-width:0/max-width:100%',()=>{
  assert.ok(/\.wb-split>\*[^{]*\{[^}]*min-width:0/.test(v8),'.wb-split sin min-width:0')
  assert.ok(/\.wb-detail\{[^}]*min-width:0/.test(v8)||/\.wb-detail[^{]*\{[^}]*min-width:0/.test(v8),'.wb-detail sin min-width:0')
  assert.ok(/\.app \.inner,\.app #content,\.home/.test(v8),'contenedores raíz sin min-width:0')
})
