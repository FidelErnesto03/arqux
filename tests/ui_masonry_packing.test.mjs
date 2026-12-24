import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'

/* Regresión de espacios inutilizados entre widgets (auditoría en vivo:
 * la fila fija del grid de secciones dejaba huecos de 560+ px bajo el widget
 * corto). El packer masonry asigna cada widget a la columna más corta y
 * rellena huecos tras tramos full-width, sin reordenar el DOM. */

const STATIC=new URL('../src/arqux/ui/static/',import.meta.url).pathname
const w=readFileSync(join(STATIC,'src/v5/widgets.mjs'),'utf8')
const v8=readFileSync(join(STATIC,'styles/workbench-v8.css'),'utf8')

test('existe packGrid masonry: columna más corta + elementos full-width',()=>{
  assert.ok(/function packGrid\(grid\)/.test(w),'sin packGrid')
  assert.ok(/Math\.floor\(\(W\+gap\)\/\(480\+gap\)\)/.test(w),'cálculo de columnas distinto al spec')
  assert.ok(/full\(k\)[\s\S]{0,40}Math\.max\(\.\.\.ys\)/.test(w),'full-width no cruza columnas')
  assert.ok(/\.wb-packing/.test(v8)&&/position:absolute;left:var\(--mx/.test(v8),'CSS wb-packing ausente')
})

test('backfill: último widget rellena hueco real sin solaparse',()=>{
  assert.ok(/Backfill del último widget/.test(w))
  assert.ok(/colEnd<last\.y-0\.5&&colEnd\+h<=last\.y\+0\.5/.test(w),'condición de no-solape ausente')
})

test('bindPacking se engancha solo al grupo sections tras renderGroup',()=>{
  assert.ok(/kind==='sections'\)bindPacking\(grid\)/.test(w),'bindPacking no enganchado')
  assert.ok(/new ResizeObserver/.test(w),'sin ResizeObserver para repack')
})
