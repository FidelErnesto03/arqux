import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'

/* Regresión de desbordamientos + estética (auditoría en vivo Playwright:
 * 0 desbordes en 320/375/768/1024/1254/1440 px, 30 vistas/pestañas).
 * El texto largo dentro de botones-tarjeta no debe heredar nowrap ni empujar
 * grids; y el wrap global no debe romper palabras normales. */

const STATIC=new URL('../src/arqux/ui/static/',import.meta.url).pathname
const v8=readFileSync(join(STATIC,'styles/workbench-v8.css'),'utf8')

test('tarjetas .wb-record: filas de lista que envuelven, no botones gigantes',()=>{
  assert.ok(/\.wb-record\{[^}]*grid-template-columns:minmax\(0,1fr\)/.test(v8),'.wb-record no es una fila de lista')
  assert.ok(/\.wb-record\{[^}]*white-space:normal|\.wb-record[^{]*\{[^}]*min-width:0/.test(v8),'.wb-record no puede encoger')
  assert.ok(/\.wb-record small\{[^}]*uppercase/.test(v8),'etiqueta eyebrow ausente')
  assert.ok(/\.wb-record b\{[^}]*-webkit-line-clamp:2/.test(v8),'título sin clamp de 2 líneas')
})

test('grids y contenedores no crecen por contenido: min-width:0/max-width:100%',()=>{
  assert.ok(/\.wb-split>\*[^{]*\{[^}]*min-width:0/.test(v8)||/\.wb-split>\*,[^}]*min-width:0/.test(v8),'.wb-split sin min-width:0')
  assert.ok(/\.app \.inner,[^}]*min-width:0/.test(v8),'contenedores raíz sin min-width:0')
  assert.ok(/\.between\{flex-wrap:wrap\}/.test(v8),'.between no envuelve a 320px')
  assert.ok(/\.relnode\{overflow:hidden\}/.test(v8)||/\.relnode,\.relgroup,\.relrow\{min-width:0/.test(v8),'árbol Relaciones sin contención')
})

test('wrap seguro: anywhere solo en bloques de texto largo real',()=>{
  assert.ok(/\.wb-record,\.wb-detail,\.coord-confirm\{[^}]*overflow-wrap:anywhere[^}]*\}/.test(v8),'anywhere no acotado')
  assert.ok(!/\.panel\{[^}]*overflow-wrap:anywhere[^}]*\}/.test(v8),'wrap global rompiendo palabras en .panel')
})
