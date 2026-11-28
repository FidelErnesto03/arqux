import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildListRows } from '../src/a11y/list-view.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const css = fs.readFileSync(path.join(root, 'styles', 'app.css'), 'utf8');
const svg = fs.readFileSync(path.join(root, 'src', 'renderers', 'svg-renderer.mjs'), 'utf8');

test('HTML has language, title, skip link, live region and table alternative', () => {
  assert.match(html, /<html[^>]+lang="es"/);
  assert.match(html, /<title>[^<]+<\/title>/);
  assert.match(html, /class="skip-link"/);
  assert.match(html, /aria-live="polite"/);
  assert.match(html, /id="workspace-list"/);
  assert.match(html, /<caption>/);
  assert.match(html, /scope="col"/);
});

test('CSS has focus-visible and reduced-motion support', () => {
  assert.match(css, /:focus-visible/);
  assert.match(css, /prefers-reduced-motion/);
});

test('SVG renderer exposes keyboard semantics', () => {
  assert.match(svg, /tabindex:\s*'0'/);
  assert.match(svg, /role:\s*'button'/);
  assert.match(svg, /aria-label/);
});

test('list alternative builds rows from graph nodes', () => {
  const rows = buildListRows({
    nodes: [{ id: 'a', label: 'Nodo A', type: 'workspace', status: 'active', parent: null }]
  });
  assert.equal(rows.length, 1);
  assert.equal(rows[0].label, 'Nodo A');
  assert.equal(rows[0].parent, '—');
});
