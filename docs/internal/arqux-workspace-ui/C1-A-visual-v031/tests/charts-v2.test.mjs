import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { d3Adapter, chartHtml, attachTooltip, accessibleTable, ENGINE } from '../src/v5/charts.mjs';

const donutSpec = {
  kind: 'donut',
  center: '8',
  segments: [
    { label: 'Hechos', value: 8, color: '#167a55' },
    { label: 'En curso', value: 5, color: '#a58453' },
    { label: 'Bloqueados', value: 0, color: '#a5666a' }
  ],
  rest: { value: 4, label: 'Otros' }
};

test('adapter owns donut render: engine ring plus legend, no handmade callouts', () => {
  const html = chartHtml(donutSpec);
  assert.match(html, /<div class="donut"/);
  assert.match(html, /<svg viewBox="0 0 200 200">/);
  assert.equal((html.match(/<path /g) || []).length, 3);
  assert.match(html, /tabindex="0"/);
  assert.match(html, /data-tip="Hechos: 8"/);
  assert.match(html, /aria-label="Hechos: 8"/);
  assert.match(html, /<div class="legend">/);
  assert.match(html, /Hechos\s*<b>8<\/b>/);
  assert.match(html, /Otros\s*<b>4<\/b>/);
  assert.doesNotMatch(html, /class="callout"|class="leader"|<polyline/);
  assert.match(html, /data-chart-state="partial"/);
  assert.match(html, /data-chart-spec="/);
});

test('empty, partial and error are different states — an error is never a zero', () => {
  const empty = chartHtml({ kind: 'donut', center: '—', segments: [] });
  assert.match(empty, /data-chart-state="empty"/);
  assert.match(empty, /sin datos/);
  assert.doesNotMatch(empty, /<path /);

  const partial = chartHtml({ kind: 'stacked', segments: [{ label: 'Hecho', value: 2, color: '#167a55' }], reportedTotal: 5, partial: true });
  assert.match(partial, /data-chart-state="partial"/);
  assert.match(partial, /Hecho\s*<b>2<\/b>/);

  const error = chartHtml({ kind: 'stacked', state: 'error', notes: 'Desglose no suministrado.' });
  assert.match(error, /class="chartstate error"/);
  assert.match(error, /Datos no disponibles/);
  assert.match(error, /Desglose no suministrado\./);
  assert.doesNotMatch(error, /data-chart-state="ready"/);

  const noEntries = chartHtml({ kind: 'stacked', segments: [] });
  assert.match(noEntries, /data-chart-state="empty"/);
  assert.match(noEntries, /Estados no suministrados\./);
});

test('stacked distribution renders one bar per entry with legend and honest totals', () => {
  const html = chartHtml({
    kind: 'stacked',
    segments: [
      { label: 'Finalizado', value: 4, color: '#3d7560' },
      { label: 'En curso', value: 2, color: '#a58453' }
    ],
    reportedTotal: 9
  });
  assert.match(html, /Distribución de 6 estados contabilizados; total reportado: 9\./);
  assert.equal((html.match(/<i style="width:/g) || []).length, 2);
  assert.match(html, /<div class="legend">/);
  assert.match(html, /Finalizado\s*<b>4<\/b>/);
  assert.match(html, /data-tip="Finalizado: 4"/);
  const widths = [...html.matchAll(/width:([\d.]+)%/g)].map(m => Number(m[1]));
  assert.ok(Math.abs(widths.reduce((a, b) => a + b, 0) - 100) < 0.01);
});

test('bars sort, truncate and keep navigation targets', () => {
  const html = chartHtml({
    kind: 'bars',
    title: 'Señales agregadas',
    color: 'var(--amber)',
    max: 2,
    totalRows: 3,
    segments: [
      { label: 'C', value: 1, go: null },
      { label: 'A', value: 9, go: 'attention' },
      { label: 'B', value: 4, go: null }
    ]
  });
  const order = [...html.matchAll(/<span>([ABC])<\/span>/g)].map(m => m[1]);
  assert.deepEqual(order, ['A', 'B']);
  assert.match(html, /data-go="attention"/);
  assert.match(html, /Se muestran las 2 señales más altas de 3\./);
  assert.match(html, /data-tip="A: 9"/);
  const empty = chartHtml({ kind: 'bars', segments: [{ label: 'C', value: 0 }] });
  assert.match(empty, /data-chart-state="empty"/);
  assert.match(empty, /Sin señales agregadas de atención\./);
});

test('adapter mount/update/renderForZoom share one contract and destroy clears', () => {
  const target = { innerHTML: '', replaceChildren() { this.innerHTML = ''; } };
  d3Adapter.mount(target, donutSpec);
  const mounted = target.innerHTML;
  assert.match(mounted, /<svg/);
  d3Adapter.update(target, donutSpec);
  assert.equal(target.innerHTML, mounted);
  d3Adapter.renderForZoom(target, donutSpec);
  assert.equal(target.innerHTML, mounted);
  d3Adapter.destroy(target);
  assert.equal(target.innerHTML, '');
  assert.equal(d3Adapter.supports('donut'), true);
  assert.equal(d3Adapter.supports('line'), false);
  assert.deepEqual(ENGINE, { id: 'd3-modular', version: 'd3-shape 3.2.1 + d3-scale 4.0.2', license: 'ISC', output: 'svg' });
});

test('accessible table keeps one row per segment', () => {
  const table = accessibleTable('Estados', [{ label: 'A', value: 2 }, { label: 'B', value: 1 }]);
  assert.match(table, /<caption>Estados<\/caption>/);
  assert.equal((table.match(/<th scope="row">/g) || []).length, 2);
});

test('tooltip contract is declared and attachment is a safe no-op without DOM', () => {
  assert.equal(attachTooltip(null), false);
  assert.equal(attachTooltip({ querySelectorAll() { return []; } }), false);
  const src = fs.readFileSync(new URL('../src/v5/charts.mjs', import.meta.url), 'utf8');
  assert.match(src, /setAttribute\('role', 'tooltip'\)/);
  assert.match(src, /setAttribute\('aria-describedby', 'arq-chart-tip'\)/);
  assert.match(src, /ev\.key === 'Escape'/);
});

test('views mount charts through the adapter and never import raw geometry', () => {
  const app = fs.readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');
  assert.match(app, /import \{ d3Adapter, attachTooltip, ENGINE, engineMode \} from '\.\/charts\.mjs'/);
  assert.doesNotMatch(app, /donutGeometry|stackedWidths|barWidths/);
  assert.match(app, /d3Adapter\.html\(\{kind:'donut'/);
  assert.match(app, /d3Adapter\.html\(\{kind:'stacked'/);
  assert.match(app, /d3Adapter\.html\(\{kind:'bars'/);
  assert.match(app, /d3Adapter\.renderForZoom\(holder/);
  assert.match(app, /JSON\.parse\(decodeURIComponent\(w\.dataset\.chartSpec\)\)/);
});
