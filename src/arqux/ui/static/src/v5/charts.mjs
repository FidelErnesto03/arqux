import {uiText,locale as uiLocale} from './locale.mjs'
/* ChartAdapter v2 — motor seleccionado: D3 modular (d3-shape + d3-scale).
 * El adapter es dueño del render y de la interacción: geometría determinista,
 * SVG, callouts, leyenda, estados (ready|empty|partial|error) y tooltip/foco
 * accesible. Las vistas solo pasan ChartSpec y tokens. Sin canvas, sin CDN y
 * sin estado por color.
 */
import './vendor/d3-global.js';
const { arc, pie, scaleLinear } = globalThis.ArqUXD3;

export const ENGINE = Object.freeze({
  id: 'd3-modular',
  version: 'd3-shape 3.2.1 + d3-scale 4.0.2',
  license: 'ISC',
  output: 'svg'
});

export const STATES = Object.freeze(['ready', 'empty', 'partial', 'error']);
const STATE_LABEL = { get empty(){return uiText("Sin datos")}, get partial(){return uiText("Datos parciales")}, get error(){return uiText("Datos no disponibles")} };

const chartEsc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const fmtNum = v => v == null ? '—' : typeof v === 'number' ? v.toLocaleString(uiLocale()) : chartEsc(v);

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
  const rows = (segments || []).map(s => ({ label: s.label ?? s.l, value: s.value ?? s.v }));
  return `<table><caption>${chartEsc(title || uiText("Datos del gráfico"))}</caption><thead><tr><th>${uiText("Serie")}</th><th>${uiText("Valor")}</th></tr></thead><tbody>${rows.map(s => `<tr><th scope="row">${chartEsc(s.label)}</th><td>${chartEsc(s.value)}</td></tr>`).join('')}</tbody></table>`;
}

/* ---------- state layer: a state is never a zero ---------- */
function stateBlock(spec) {
  const state = spec.state || 'empty';
  const label = STATE_LABEL[state] || STATE_LABEL.empty;
  const note = spec.notes ? `<span>${chartEsc(spec.notes)}</span>` : '';
  return `<div class="chartstate ${state}" data-chart-state="${chartEsc(state)}" role="status"><b>${label}</b>${note}</div>`;
}

function specAttr(spec) {
  try { return ` data-chart-spec="${encodeURIComponent(JSON.stringify(spec))}"`; } catch { return ''; }
}

function normalized(spec) {
  const segments = (spec.segments || []).map(s => ({
    label: s.label ?? s.l ?? '',
    value: s.value ?? s.v,
    color: s.color ?? s.c ?? '',
    go: s.go || null
  }));
  return { ...spec, segments };
}

/* ---------- donut: motor D3 (anillo) + leyenda; sin callouts artesanales ---------- */
function renderDonut(rawSpec) {
  const spec = normalized(rawSpec);
  const all = spec.segments.filter(s => typeof s.value === 'number' && s.value > 0);
  if (spec.rest && typeof spec.rest.value === 'number' && spec.rest.value > 0) {
    all.push({ value: spec.rest.value, color: spec.rest.color || '#b9c2bd', label: spec.rest.label || uiText("Sin desglose") });
  }
  const tot = all.reduce((s, x) => s + x.value, 0);
  const cx = 100, cy = 100, state = spec.state || (tot ? (spec.rest ? 'partial' : 'ready') : 'empty');
  const ring = tot
    ? `<g transform="translate(${cx} ${cy})">${donutGeometry(all.map(s => ({ v: s.value })), { inner: 56, outer: 84, pad: 0.02 }).map((g, i) => { const tip = all[i].label + ': ' + all[i].value; return `<path d="${g.d}" fill="${chartEsc(all[i].color)}" tabindex="0" aria-label="${chartEsc(tip)}" data-tip="${chartEsc(tip)}"><title>${chartEsc(tip)}</title></path>`; }).join('')}</g><text x="${cx}" y="${cy - 1}" text-anchor="middle" class="donut-num">${chartEsc(spec.center)}</text><text x="${cx}" y="${cy + 15}" text-anchor="middle" class="donut-sub">${chartEsc(fmtNum(tot))}</text>`
    : `<circle cx="${cx}" cy="${cy}" r="70" fill="none" stroke="var(--line)" stroke-width="18"/><text x="${cx}" y="${cy + 5}" text-anchor="middle" class="donut-num">—</text>`;
  const legend = all.length
    ? `<div class="legend">${all.map(s => `<span><i style="background:${chartEsc(s.color)}"></i>${chartEsc(s.label)} <b>${fmtNum(s.value)}</b></span>`).join('')}</div>`
    : '';
  return `<div class="donut" data-chart-state="${chartEsc(state)}"${specAttr({ ...spec, kind: 'donut' })} style="width:100%;max-width:${Number(spec.size) || 280}px" role="img" aria-label="${chartEsc(all.map(s => s.label + ': ' + s.value).join(', ') || uiText("sin datos"))}"><svg viewBox="0 0 200 200">${ring}</svg>${legend}</div>`;
}

/* ---------- stacked distribution + legend ---------- */
function renderStacked(rawSpec) {
  const spec = normalized(rawSpec);
  const entries = spec.segments;
  if (!entries.length) return stateBlock({ ...spec, state: spec.state === 'error' ? 'error' : 'empty', notes: spec.notes || uiText("Estados no suministrados.") });
  const total = entries.reduce((s, x) => s + x.value, 0);
  const widths = stackedWidths(entries.map(x => x.value), total);
  const den = spec.reportedTotal;
  const state = spec.state || (spec.partial ? 'partial' : 'ready');
  return `<p class="tiny muted chart-sub">${uiText("Distribución de")} ${total} ${uiText("estados contabilizados; total reportado:")} ${fmtNum(den)}.</p><div class="chartbox" data-chart="${uiText("Distribución de estados")}" data-chart-state="${chartEsc(state)}"${specAttr({ ...spec, kind: 'stacked' })}><div class="bar" aria-label="${uiText("Distribución de estados contabilizados")}">${entries.map((x, i) => `<i style="width:${widths[i]}%;background:${chartEsc(x.color)}" tabindex="0" aria-label="${chartEsc(x.label + ': ' + x.value)}" data-tip="${chartEsc(x.label + ': ' + x.value)}" title="${chartEsc(x.label)}: ${x.value}"></i>`).join('')}</div><div class="legend">${entries.map(x => `<span><i style="background:${chartEsc(x.color)}"></i>${chartEsc(x.label)} <b>${fmtNum(x.value)}</b></span>`).join('')}</div></div>`;
}

/* ---------- horizontal comparison bars ---------- */
function renderBars(rawSpec) {
  const spec = normalized(rawSpec);
  const rows = spec.segments.filter(x => typeof x.value === 'number' && x.value > 0).sort((a, b) => b.value - a.value).slice(0, spec.max || 8);
  if (!rows.length) return stateBlock({ ...spec, state: 'empty', notes: spec.notes || uiText("Sin señales agregadas de atención.") });
  const mx = Math.max(1, ...rows.map(x => x.value));
  const widths = barWidths(rows.map(x => x.value), mx);
  const color = spec.color || 'var(--amber)';
  const state = spec.state || 'ready';
  const more = (spec.totalRows || 0) > rows.length;
  return `<div class="comparebars" data-chart="${chartEsc(spec.title || uiText("Señales agregadas"))}" data-chart-state="${chartEsc(state)}"${specAttr({ ...spec, kind: 'bars' })}>${rows.map((x, i) => `<div class="compareline"${x.go ? ` data-go="${chartEsc(x.go)}"` : ''}><span>${chartEsc(x.label)}</span><div class="bar"><i style="width:${widths[i]}%;background:${chartEsc(color)}" tabindex="0" aria-label="${chartEsc(x.label + ': ' + x.value)}" data-tip="${chartEsc(x.label + ': ' + x.value)}" title="${chartEsc(x.label)}: ${x.value}"></i></div><b>${fmtNum(x.value)}</b></div>`).join('')}</div>${more ? `<p class="tiny muted" style="margin-top:8px">${uiText("Se muestran las")} ${rows.length} ${uiText("señales más altas de")} ${(spec.segments || []).filter(x => x.value > 0).length}.</p>` : ''}`;
}

/* ---------- dispatcher ---------- */
export function chartHtml(rawSpec) {
  if (!rawSpec) return '';
  const spec = rawSpec.state === 'error' ? rawSpec : normalized(rawSpec);
  if (spec.state === 'error') return stateBlock(spec);
  if (spec.kind === 'donut') return renderDonut(spec);
  if (spec.kind === 'stacked') return renderStacked(spec);
  if (spec.kind === 'bars') return renderBars(spec);
  return stateBlock({ ...spec, state: 'error', notes: spec.notes || `${uiText("Tipo de gráfico no soportado:")} ` + (spec.kind || uiText("sin kind")) + '.' });
}

/* ---------- tooltip controller: one overlay per page ---------- */
let tipEl = null;
let tipEscapeWired = false;

function ensureTooltip(doc) {
  if (!doc) return null;
  if (tipEl && doc.contains(tipEl)) return tipEl;
  tipEl = doc.createElement('div');
  tipEl.id = 'arq-chart-tip';
  tipEl.className = 'chart-tip';
  tipEl.setAttribute('role', 'tooltip');
  tipEl.hidden = true;
  doc.body.appendChild(tipEl);
  return tipEl;
}

function placeTip(tip, el) {
  if (!el || typeof el.getBoundingClientRect !== 'function') return;
  const r = el.getBoundingClientRect();
  tip.style.left = Math.round(r.left + r.width / 2) + 'px';
  tip.style.top = Math.round(r.top - 8) + 'px';
}

export function attachTooltip(root) {
  if (typeof document === 'undefined' || !root || typeof root.querySelectorAll !== 'function') return false;
  const tip = ensureTooltip(document);
  if (!tip) return false;
  for (const el of root.querySelectorAll('[data-tip]')) {
    if (el.dataset.tipWired) continue;
    el.dataset.tipWired = '1';
    el.setAttribute('aria-describedby', 'arq-chart-tip');
    const show = () => { tip.textContent = el.dataset.tip || ''; tip.hidden = false; placeTip(tip, el); };
    const hide = () => { tip.hidden = true; };
    el.addEventListener('pointerenter', show);
    el.addEventListener('focus', show);
    el.addEventListener('pointerleave', hide);
    el.addEventListener('blur', hide);
  }
  if (!tipEscapeWired) {
    tipEscapeWired = true;
    document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && tipEl) tipEl.hidden = true; });
  }
  return true;
}

/* ---------- adapter contract ---------- */
export const d3Adapter = {
  id: ENGINE.id,
  supports(kind) { return ['donut', 'stacked', 'bars'].includes(kind); },
  html(spec) { return chartHtml(spec); },
  mount(target, spec) { target.innerHTML = chartHtml(spec); attachTooltip(target); },
  update(target, spec) { this.mount(target, spec); },
  destroy(target) { target.replaceChildren(); },
  renderForZoom(target, spec) { this.mount(target, spec); },
  accessibleTable(spec) { return accessibleTable(spec?.title, spec?.segments); }
};
