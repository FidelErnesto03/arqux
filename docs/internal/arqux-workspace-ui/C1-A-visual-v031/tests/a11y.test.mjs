import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const css = fs.readFileSync(path.join(root, 'styles', 'app.css'), 'utf8');
const app = fs.readFileSync(path.join(root, 'src', 'app.mjs'), 'utf8');
const views = fs.readFileSync(path.join(root, 'src', 'views.mjs'), 'utf8');
const graph = fs.readFileSync(path.join(root, 'src', 'graph.mjs'), 'utf8');

test('shell has language, title, skip link and live region', () => {
  assert.match(html, /<html[^>]+lang="es"/);
  assert.match(html, /<title>[^<]+<\/title>/);
  assert.match(html, /class="skip-link"/);
  assert.match(html, /aria-live="polite"/);
  assert.match(html, /aria-modal="true"/);
  assert.match(html, /aria-label="Ruta actual"/);
});

test('CSS supports focus, reduced motion and responsive', () => {
  assert.match(css, /:focus-visible/);
  assert.match(css, /prefers-reduced-motion/);
  assert.match(css, /@media\(max-width:800px\)/);
});

test('status never relies on colour alone — every state carries text', () => {
  assert.match(views, /class="status \$\{cls\}">/);
  assert.match(css, /\.status\.warn/);
  assert.match(css, /\.status\.bad/);
  assert.match(css, /\.status\.ok/);
  assert.match(views, /esc\(text\)/);
});

test('all interactive chrome buttons carry accessible names', () => {
  for (const label of ['Menú', 'Atrás', 'Adelante', 'Buscar', 'Cambiar tema', 'Ayuda', 'Cerrar']) {
    assert.ok(html.includes(`aria-label="${label}"`), `missing aria-label ${label}`);
  }
});

test('keyboard and dialog semantics are wired', () => {
  assert.match(app, /ctrlKey \|\| event\.metaKey/);
  assert.match(app, /ArrowDown/);
  assert.match(app, /Escape/);
  assert.match(app, /focusables/);
  assert.match(views, /graphworld/);
});
