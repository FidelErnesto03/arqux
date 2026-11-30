import test from 'node:test';
import assert from 'node:assert/strict';
import { donutGeometry, stackedWidths, barWidths, accessibleTable, d3Adapter, ENGINE } from '../src/v5/charts.mjs';

test('D3 donut geometry is deterministic SVG with one path per segment', () => {
  const items = [{ l: 'A', v: 1 }, { l: 'B', v: 3 }];
  const first = donutGeometry(items);
  const second = donutGeometry(items);
  assert.equal(first.length, 2);
  assert.ok(first.every(g => typeof g.d === 'string' && g.d.startsWith('M')));
  assert.deepEqual(first, second);
  assert.ok(Math.abs(first.reduce((s, g) => s + (g.endAngle - g.startAngle), 0) - Math.PI * 2) < 0.2);
});

test('D3 scales produce percentages and bars normalize to 100', () => {
  assert.deepEqual(stackedWidths([1, 2, 3], 6).map(v => Math.round(v)), [17, 33, 50]);
  assert.equal(Math.round(stackedWidths([1, 2, 3], 6).reduce((a, b) => a + b, 0)), 100);
  assert.deepEqual(barWidths([5, 10], 10), [50, 100]);
  assert.deepEqual(barWidths([], 0), []);
});

test('accessible table and adapter contract preserve zoom and labels', () => {
  const spec = { kind: 'donut', title: 'Estados', segments: [{ label: 'A', value: 2, color: '#167a55' }, { label: 'B', value: 1, color: '#d49a37' }], total: 3 };
  assert.match(accessibleTable(spec.title, spec.segments), /<table>/);
  assert.match(accessibleTable(spec.title, spec.segments), />A<\/th>/);
  const target = { innerHTML: '', replaceChildren() { this.innerHTML = ''; } };
  assert.equal(d3Adapter.supports('donut'), true);
  assert.equal(d3Adapter.supports('line'), false);
  d3Adapter.mount(target, spec);
  assert.match(target.innerHTML, /<svg/);
  d3Adapter.renderForZoom(target, spec);
  assert.match(target.innerHTML, /<path/);
  d3Adapter.destroy(target);
  assert.equal(target.innerHTML, '');
  assert.deepEqual(ENGINE, { id: 'd3-modular', version: 'd3-shape 3.2.1 + d3-scale 4.0.2', license: 'ISC', output: 'svg' });
});

test('rollback flag restores custom geometry without D3', () => {
  try {
    globalThis.__ARQUX_CHART_ENGINE__ = 'custom';
    const g = donutGeometry([{ l: 'A', v: 1 }, { l: 'B', v: 1 }]);
    assert.equal(g.length, 2);
    assert.ok(g.every(x => x.d.startsWith('M') && x.d.includes('A')));
    const widths = stackedWidths([1, 2, 3], 6);
    assert.deepEqual(widths.map(v => Math.round(v)), [17, 33, 50]);
    assert.deepEqual(barWidths([5, 10], 10), [50, 100]);
  } finally {
    delete globalThis.__ARQUX_CHART_ENGINE__;
  }
});
