/**
 * Contrato de superficies del lector (issue
 * 2026-12-09-pendientes-de-verificacion-de-consistencia-ui-da, pendiente 6).
 *
 * Toda vista que use mdReaderSection hereda la misma superficie: panel con
 * fondo, layout y lector sin recorte. El zoom debe reflowear (zoom), no
 * transformar (transform: scale desbordaba el panel — regresión encontrada
 * por tests/browser-ui-consistency.py).
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const app = readFileSync(join(root, 'src/v5/app.mjs'), 'utf8');
const css = readFileSync(join(root, 'styles/workbench-v5.css'), 'utf8');

function rule(selector) {
  // El CSS está minificado: recorrer bloques y comparar selectores exactos.
  for (const block of css.split('}')) {
    const open = block.indexOf('{');
    if (open < 0) continue;
    const head = block.slice(0, open).replace(/\/\*[\s\S]*?\*\//g, '');
    const selectors = head.split(',').map((s) => s.trim());
    if (selectors.includes(selector)) return block.slice(open + 1);
  }
  return '';
}

test('mdReaderSection siempre monta panel, layout y lector en la misma superficie', () => {
  const fn = app.match(/function mdReaderSection\([\s\S]*?\n\}/);
  assert.ok(fn, 'mdReaderSection no encontrada');
  const body = fn[0];
  assert.match(body, /<section class="panel section md-panel">/);
  assert.match(body, /<div class="md-layout/);
  assert.match(body, /<div class="brainview md-reader">/);
  // El layout y el lector están DENTRO del panel (misma superficie).
  assert.ok(body.indexOf('md-panel') < body.indexOf('md-layout'));
  assert.ok(body.indexOf('md-layout') < body.indexOf('md-reader'));
});

test('el zoom del lector reflowea (zoom) y no usa transform: scale', () => {
  const fn = app.match(/function applyMdZoom\(\)\{[\s\S]*?\n\}/);
  assert.ok(fn, 'applyMdZoom no encontrada');
  assert.match(fn[0], /style\.zoom/);
  assert.doesNotMatch(fn[0], /style\.transform\s*=/);
  assert.doesNotMatch(fn[0], /scale\(/);
});

test('la superficie del lector no recorta ni limita altura', () => {
  // El fondo lo aporta .panel; md-panel es su variante para el lector.
  assert.match(rule('.panel'), /background\s*:/);
  for (const selector of ['.md-layout.has-toc', '.md-layout.toc-collapsed', '.md-reader', '.brainview']) {
    const body = rule(selector);
    assert.ok(body, `falta la regla ${selector}`);
    assert.doesNotMatch(body, /max-height\s*:/, `${selector} limita la altura`);
    assert.doesNotMatch(body, /overflow(?:-y)?\s*:\s*(?:hidden|clip)/, `${selector} recorta`);
  }
  assert.doesNotMatch(
    css,
    /\.md-panel[^{}]*\{[^}]*(?:max-height|overflow\s*:\s*(?:hidden|clip))/,
    'md-panel no debe recortar ni limitar altura',
  );
  // Las tablas internas pueden scrollear; el documento no.
  assert.match(rule('.brainview table'), /overflow\s*:\s*auto/);
});

test('la toolbar sticky pertenece al panel del lector', () => {
  const body = rule('.md-panel>.sectionhead');
  assert.match(body, /position\s*:\s*sticky/);
  assert.match(body, /background\s*:/);
});
