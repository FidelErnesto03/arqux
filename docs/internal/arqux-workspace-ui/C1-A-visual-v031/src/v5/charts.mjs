/* ChartAdapter — motor seleccionado: D3 modular (d3-shape + d3-scale).
 * Geometría determinista y SVG; la accesibilidad, etiquetas y zoom siguen en
 * el workbench. Sin canvas, sin CDN y sin estado por color.
 */
import './vendor/d3-global.js';
const { arc, pie, scaleLinear } = globalThis.ArqUXD3;

export const ENGINE = Object.freeze({
  id: 'd3-modular',
  version: 'd3-shape 3.2.1 + d3-scale 4.0.2',
  license: 'ISC',
  output: 'svg'
});

const chartEsc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

export function engineMode() {
  return globalThis.__ARQUX_CHART_ENGINE__ === 'custom' ? 'custom' : 'd3';
}

function polar(r, a) { return [r * Math.cos(a), r * Math.sin(a)]; }
function customArc(inner, outer, start, end) {
  const large = end - start > Math.PI ? 1 : 0;
  const [x1, y1] = polar(outer, start), [x2, y2] = polar(outer, end);
  const [x3, y3] = polar(inner, end), [x4, y4] = polar(inner, start);
  return `M${x1.toFixed(3)} ${y1.toFixed(3)}A${outer} ${outer} 0 ${large} 1 ${x2.toFixed(3)} ${y2.toFixed(3)}L${x3.toFixed(3)} ${y3.toFixed(3)}A${inner} ${inner} 0 ${large} 0 ${x4.toFixed(3)} ${y4.toFixed(3)}Z`;
}

export function donutGeometry(items, { inner = 29.5, outer = 38.5, pad = 0.015 } = {}) {
  const list = items || [];
  if (engineMode() === 'custom') {
    const total = list.reduce((s, d) => s + d.v, 0) || 1;
    let start = -Math.PI / 2;
    return list.map(d => {
      const end = start + (d.v / total) * Math.PI * 2;
      const out = { d: customArc(inner, outer, start, end), startAngle: start, endAngle: end };
      start = end;
      return out;
    });
  }
  const arcs = pie().value(d => d.v).sort(null).startAngle(-Math.PI / 2).padAngle(pad)(list);
  const shape = arc().innerRadius(inner).outerRadius(outer);
  return arcs.map(a => ({ d: shape(a), startAngle: a.startAngle, endAngle: a.endAngle }));
}

export function stackedWidths(values, total) {
  if (engineMode() === 'custom') return (values || []).map(v => total ? v / total * 100 : 0);
  const scale = scaleLinear().domain([0, total || 1]).range([0, 100]);
  return (values || []).map(v => scale(v));
}

export function barWidths(values, max) {
  if (engineMode() === 'custom') return (values || []).map(v => max ? v / max * 100 : 0);
  const scale = scaleLinear().domain([0, max || 1]).range([0, 100]);
  return (values || []).map(v => scale(v));
}

export function accessibleTable(title, segments) {
  return `<table><caption>${chartEsc(title || 'Datos del gráfico')}</caption><thead><tr><th>Serie</th><th>Valor</th></tr></thead><tbody>${(segments || []).map(s => `<tr><th scope="row">${chartEsc(s.label ?? s.l)}</th><td>${chartEsc(s.value ?? s.v)}</td></tr>`).join('')}</tbody></table>`;
}

function renderSpec(spec) {
  if (!spec) return '';
  if (spec.kind === 'donut') {
    const geometry = donutGeometry(spec.segments, { inner: 58, outer: 80 });
    return `<svg viewBox="0 0 220 220" role="img" aria-label="${chartEsc(spec.title)}"><g transform="translate(110 110)">${geometry.map((g, i) => `<path d="${g.d}" fill="${chartEsc(spec.segments[i].color)}" tabindex="0" aria-label="${chartEsc(spec.segments[i].label + ': ' + spec.segments[i].value)}"><title>${chartEsc(spec.segments[i].label + ': ' + spec.segments[i].value)}</title></path>`).join('')}</g></svg>`;
  }
  if (spec.kind === 'stacked') {
    const widths = stackedWidths(spec.segments.map(s => s.value), spec.total);
    return `<div role="img" aria-label="${chartEsc(spec.title)}"><div class="bar">${spec.segments.map((s, i) => `<i style="width:${widths[i]}%;background:${chartEsc(s.color)}" tabindex="0" aria-label="${chartEsc(s.label + ': ' + s.value)}" title="${chartEsc(s.label + ': ' + s.value)}"></i>`).join('')}</div></div>`;
  }
  if (spec.kind === 'bars') {
    const max = Math.max(...spec.segments.map(s => s.value), 1);
    const widths = barWidths(spec.segments.map(s => s.value), max);
    return `<div role="list" aria-label="${chartEsc(spec.title)}">${spec.segments.map((s, i) => `<div role="listitem" tabindex="0" aria-label="${chartEsc(s.label + ': ' + s.value)}">${chartEsc(s.label)} <i style="width:${widths[i]}%"></i> ${chartEsc(s.value)}</div>`).join('')}</div>`;
  }
  return '';
}

export const d3Adapter = {
  id: ENGINE.id,
  supports(kind) { return ['donut', 'stacked', 'bars'].includes(kind); },
  mount(target, spec) { target.innerHTML = renderSpec(spec); },
  update(target, spec) { this.mount(target, spec); },
  destroy(target) { target.replaceChildren(); },
  renderForZoom(target, spec) { this.mount(target, spec); },
  accessibleTable(spec) { return accessibleTable(spec?.title, spec?.segments); }
};
