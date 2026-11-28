import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { D, idsFor } from '../src/data.mjs';
import { graphLayout, parents, related } from '../src/graph.mjs';
import { home, collection, detail, previewHtml, badge } from '../src/views.mjs';
// blockedBP/focusBP are internal (not exported) lazy ids — use their defaults.
const blockedBPId = 'cycle/CYCLE-15/BLP-015';
const focusBPId = 'cycle/CYCLE-18/BLP-004';
import { parseHash, serializeState, route } from '../src/router.mjs';
import { UI } from '../src/ui-state.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const app = fs.readFileSync(path.join(root, 'src', 'app.mjs'), 'utf8');
const views = fs.readFileSync(path.join(root, 'src', 'views.mjs'), 'utf8');
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');

test('V4 shell: sidebar, tabs bar, crumb, inspector, dialog, toast', () => {
  for (const id of ['sidebar', 'nav', 'searchButton', 'back', 'forward', 'crumb', 'tabs', 'inner', 'inspector', 'dialogback', 'toast']) {
    assert.ok(html.includes(`id="${id}"`), `missing #${id}`);
  }
  assert.match(html, /class="tabs"/);
  assert.match(html, /badge-build/);
});

test('workbench navigation: tabs with own stacks, back/forward, new-tab, close-tab', () => {
  assert.match(app, /UI\.tabs\.push\(\{ id: UI\.nextTab/);
  assert.match(app, /t\.stack = t\.stack\.slice\(0, t\.pos \+ 1\)/);
  assert.match(app, /function move\(n\)/);
  assert.match(app, /function closeTab\(id\)/);
  assert.match(app, /data-close-tab/);
});

test('entity views: overview / relaciones / fuente y trazabilidad', () => {
  assert.match(views, /\['overview', 'Resumen'\]/);
  assert.match(views, /\['graph', 'Relaciones'\]/);
  assert.match(views, /\['source', 'Fuente y trazabilidad'\]/);
  assert.match(views, /data-view/);
});

test('graph layout has three columns and no overlapping rows', () => {
  const layout = graphLayout('arq');
  const left = layout.nodes.filter((n) => n.x === 16);
  const right = layout.nodes.filter((n) => n.x === 470);
  const ys = (nodes) => nodes.map((n) => n.y);
  for (const col of [ys(left), ys(right)]) {
    assert.equal(new Set(col).size, col.length, 'no duplicate row positions');
    for (let i = 1; i < col.length; i++) assert.ok(Math.abs(col[i] - col[i - 1]) >= 60, 'row spacing ≥ 60');
  }
  assert.ok(layout.nodes.some((n) => n.root));
  assert.ok(layout.edges.length === left.length + right.length);
});

test('relationship links drive dashed contextual edges', () => {
  const layout = graphLayout('arq');
  const sessionEdge = layout.edges.filter((e) => e.dashed);
  assert.ok(sessionEdge.length >= 1, 'contextual links drawn dashed');
  assert.ok(related('arq').includes('session'));
  assert.ok(parents(blockedBPId).includes('cycle/CYCLE-15'));
});

test('inventory is paginated, filterable and marks Muestra vs Documento', () => {
  assert.match(views, /const size = 20/);
  assert.match(views, /data-page/);
  assert.match(views, /'Muestra' : 'Documento'/);
  const markup = collection('allBlueprints');
  const rendered = detail('allBlueprints');
  assert.match(rendered, /inventory/);
  assert.match(rendered, /rowFilter/);
  assert.match(rendered, /Referencias documentadas|Filas ilustrativas/);
});

test('home shows attention first and honest snapshot line', () => {
  const markup = home();
  assert.match(markup, /Tu atención, primero/);
  assert.match(markup, /BLP-015 requiere diagnóstico/);
  assert.match(markup, /Sin conexión a MCP/);
  assert.match(markup, /registros de muestra identificados/);
  assert.match(markup, /metricgrid/);
});

test('provenance view declares snapshot source, never live data', () => {
  UI.tabs[0].stack[0] = { id: blockedBPId, view: 'source', scroll: 0 };
  const markup = detail(blockedBPId);
  assert.match(markup, /Fuente y trazabilidad/);
  assert.match(markup, /snapshot documental, no consultada en vivo/);
  assert.match(markup, /Timestamp individual: no suministrado/);
  UI.tabs[0].stack[0] = { id: 'w', view: 'overview', scroll: 0 };
});

test('decision simulation is volatile and reason-gated', () => {
  assert.match(views, /Decisión simulada — sin autoridad real/);
  assert.match(views, /data-choice="approve"/);
  assert.match(app, /UI\.demoStatus\[current\(\)\] = data\.choice/);
  assert.match(app, /Escribe el motivo de tu decisión/);
  assert.match(app, /Sin cambios en ArqUX/);
});

test('URL serialisation replaces storage: hash entity + params', () => {
  const url = serializeState({ id: 'cycle/CYCLE-18', view: 'graph' }, { dark: true, favorites: ['arq'], recent: [] });
  assert.match(url, /theme=dark/);
  assert.match(url, /fav=arq/);
  assert.match(url, /#\/e\/cycle%2FCYCLE-18~graph/);
  assert.deepEqual(parseHash('#/inicio'), { id: 'w', view: 'overview' });
  assert.deepEqual(parseHash('#/proyectos'), { id: 'allProjects', view: 'overview' });
  assert.deepEqual(parseHash('#/e/cycle%2FCYCLE-18~graph'), { id: 'cycle/CYCLE-18', view: 'graph' });
  assert.deepEqual(parseHash('#/ciclo/CYCLE-18'), { id: 'cycle/CYCLE-18', view: 'overview' });
  assert.deepEqual(parseHash('#/blp/BLP-015'), { id: blockedBPId, view: 'overview' });
});

test('search indexes every entity with breadcrumb context', () => {
  assert.match(app, /Object\.values\(D\)\.filter/);
  assert.match(app, /Accesos recientes y secciones/);
  const r = route(focusBPId);
  assert.deepEqual(r[0], 'w');
  assert.ok(r.includes('arq'));
});

test('quick preview inspector renders connections and source', () => {
  const markup = previewHtml('arq');
  assert.match(markup, /Vista rápida/);
  assert.match(markup, /Conexiones/);
  assert.match(markup, /Fuente indicada en documento/);
  assert.match(markup, /Abrir entidad/);
});

test('CSP keeps scripts strict but allows the v4 inline-style layout', () => {
  const csp = (html.match(/Content-Security-Policy" content="([^"]+)"/) || [])[1];
  assert.ok(csp, 'CSP meta present');
  assert.match(csp, /script-src 'self'(?=;|$)/, 'scripts stay strict');
  assert.match(csp, /connect-src 'none'/);
  assert.match(csp, /style-src 'self' 'unsafe-inline'/, 'inline styles required by v4 node/bar positioning');
});

test('clipped elements always carry a readable title', () => {
  assert.match(views, /class="item" data-go="\$\{id\}" title=/);
  assert.match(views, /class="projname" title=/);
  assert.match(app, /data-result="\$\{id\}" title=/);
});
