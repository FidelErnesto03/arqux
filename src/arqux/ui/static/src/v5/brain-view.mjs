import {uiText,locale as uiLocale} from './locale.mjs'
/* Brain View — presentación curada del brain desde datos estructurados
 * (cortex.read: sections/entries). Usa la semántica de los sigilos propios de
 * ArqUX; no parsea markdown ni inventa entradas. Solo produce HTML seguro.
 * Helpers prefijados (bv*) para poder concatenarse con app.mjs en el harness.
 */

const bvEsc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const bvObj = v => v != null && typeof v === 'object' && !Array.isArray(v);
const bvText = v => (v == null ? '' : typeof v === 'string' ? v : JSON.stringify(v));
const bvShort = (s, n = 280) => (String(s).length > n ? String(s).slice(0, n - 1) + '…' : String(s));
const bvTitle = s => String(s ?? '').replace(/[_-]+/g, ' ').replace(/^\w/, c => c.toUpperCase());

export const SIGIL_META = Object.freeze({
  AXM: { get label(){return uiText("Axioma")}, layer: 'Prefrontal', cls: 'axm' },
  LIM: { get label(){return uiText("Límite")}, layer: 'Prefrontal', cls: 'lim' },
  CNST: { get label(){return uiText("Restricción")}, layer: 'Prefrontal', cls: 'lim' },
  RSK: { get label(){return uiText("Riesgo")}, layer: 'Prefrontal', cls: 'risk' },
  CLAIM: { get label(){return uiText("Criterio")}, layer: 'Prefrontal', cls: 'claim' },
  BLK: { get label(){return uiText("Bloqueo")}, layer: 'Prefrontal', cls: 'risk' },
  FCS: { get label(){return uiText("Foco")}, layer: 'Working', cls: 'focus' },
  OBJ: { get label(){return uiText("Objetivo")}, layer: 'Working', cls: 'focus' },
  WRK: { get label(){return uiText("Trabajo")}, layer: 'Working', cls: 'work' },
  STP: { get label(){return uiText("Paso")}, layer: 'Working', cls: 'work' },
  LOOP: { label: 'Loop', layer: 'Working', cls: 'work' },
  KNW: { get label(){return uiText("Conocimiento")}, layer: 'Semantic', cls: 'know' },
  IDN: { get label(){return uiText("Identidad")}, layer: 'Semantic', cls: 'know' },
  ARQX: { get label(){return uiText("Artefacto")}, layer: 'Semantic', cls: 'know' },
  DOM: { get label(){return uiText("Dominio")}, layer: 'Semantic', cls: 'know' },
  DESC: { get label(){return uiText("Descripción")}, layer: 'Semantic', cls: 'know' },
  HDL: { label: 'Handler', layer: 'Semantic', cls: 'know' },
  LNG: { get label(){return uiText("Lección")}, layer: 'Episodic', cls: 'lesson' },
  SES: { get label(){return uiText("Sesión")}, layer: 'Episodic', cls: 'session' },
  DEC: { get label(){return uiText("Decisión")}, layer: 'Episodic', cls: 'session' },
  HND: { label: 'Handoff', layer: 'Episodic', cls: 'session' },
  ISS: { get label(){return uiText("Incidencia")}, layer: 'Episodic', cls: 'risk' },
  AUD: { get label(){return uiText("Auditoría")}, layer: 'Prefrontal', cls: 'audit' }
});

const BV_PRIMARY = Object.freeze({
  AXM: ['body', 'rule', 'text'],
  LIM: ['limit', 'scope', 'severity'],
  FCS: ['what', 'next', 'status', 'event'],
  OBJ: ['goal', 'success', 'status'],
  WRK: ['current', 'fcs', 'next', 'status', 'blocked'],
  KNW: ['topic', 'content', 'status'],
  LNG: ['type', 'lesson', 'cause', 'prevention'],
  RSK: ['risk', 'impact', 'mitigation', 'severity'],
  SES: ['summary', 'event', 'agent', 'blps', 'tasks'],
  AUD: ['event', 'kind', 'agent', 'result'],
  LOOP: ['state', 'phase', 'next', 'owner'],
  IDN: ['role', 'purpose', 'status'],
  ARQX: ['level', 'usage', 'kind'],
  DESC: ['body', 'status']
});

const BV_BADGE_KEYS = new Set(['status', 'severity', 'weight', 'type', 'priority', 'level', 'state', 'blocked', 'survive']);

function bvBadge(key, value) {
  if (value == null || typeof value === 'object') return '';
  const t = String(value);
  if (!t) return '';
  const cls = /^(fail|blocked|bad|alto|high)$/i.test(t) ? 'bad' : /^(warn|medium|medio|pending|pend)$/i.test(t) ? 'warn' : 'ok';
  return `<span class="brain-badge ${cls}">${bvEsc(key)}: ${bvEsc(t)}</span>`;
}

function bvLong(v) {
  const t = bvText(v);
  if (!t) return '';
  if (t.length <= 280) return `<p class="brain-text">${bvEsc(t)}</p>`;
  return `<p class="brain-text">${bvEsc(bvShort(t))}</p><details class="brain-details"><summary>${uiText("Ver texto completo (")}${t.length.toLocaleString(uiLocale())} car.)</summary><p class="brain-text">${bvEsc(t)}</p></details>`;
}

function bvField(v) {
  if (v == null) return '—';
  if (typeof v === 'string') return bvLong(v);
  if (Array.isArray(v)) return `<span class="brain-chip">${bvEsc(v.map(x => bvText(x)).join(' · '))}</span>`;
  if (bvObj(v)) {
    const pairs = Object.entries(v).filter(([, x]) => x == null || typeof x !== 'object');
    if (!pairs.length) return `<details class="brain-details"><summary>${uiText("Ver objeto")}</summary><pre class="brain-pre">${bvEsc(JSON.stringify(v, null, 2))}</pre></details>`;
    return `<div class="brain-pairs">${pairs.map(([k, x]) => `<span class="brain-chip"><b>${bvEsc(k)}</b> ${bvEsc(bvText(x))}</span>`).join('')}</div>`;
  }
  return bvEsc(v);
}

function bvEntry(entry) {
  const meta = SIGIL_META[entry.sigil] || { label: entry.sigil || uiText("Entrada"), get layer(){return uiText("Otra")}, cls: 'gen' };
  const v = bvObj(entry.value) ? entry.value : {};
  const primary = BV_PRIMARY[entry.sigil] || [];
  const badges = Object.entries(v).filter(([k, x]) => BV_BADGE_KEYS.has(k) && x != null && typeof x !== 'object').map(([k, x]) => bvBadge(k, x)).join('');
  const fields = primary
    .filter(k => v[k] != null)
    .map(k => `<div class="brain-field"><span class="brain-key">${bvEsc(bvTitle(k))}</span>${bvField(v[k])}</div>`)
    .join('');
  const rest = Object.entries(v)
    .filter(([k, x]) => !primary.includes(k) && !BV_BADGE_KEYS.has(k) && x != null)
    .slice(0, 6)
    .map(([k, x]) => `<span class="brain-chip"><b>${bvEsc(k)}</b> ${bvEsc(bvShort(bvText(x), 90))}</span>`)
    .join('');
  const body = fields || (typeof entry.value === 'string' ? bvLong(entry.value) : '');
  return `<article class="brain-entry ${meta.cls}" data-sigil="${bvEsc(entry.sigil || '')}">`
    + `<header class="brain-entry-head"><span class="brain-sigil">${bvEsc(entry.sigil || '—')}</span><h3>${bvEsc(bvTitle(entry.name))}</h3>`
    + `${badges}</header>`
    + `<div class="brain-entry-body">${body}${rest ? `<div class="brain-pairs">${rest}</div>` : ''}</div>`
    + `</article>`;
}

function bvMatches(entry, q, active) {
  if (active.size && !active.has(entry.sigil)) return false;
  if (!q) return true;
  return (`${entry.name || ''} ${JSON.stringify(entry.value || {})}`).toLowerCase().includes(q);
}

/* artifact: { sections:[{id,title,entries:[{sigil,name,value}]}], glossary }
 * opts: { filter:{SIGIL:true}, q, expanded:{sectionId:true}, limit }
 */
export function renderBrainView(artifact, { filter = {}, q = '', expanded = {}, limit = 30 } = {}) {
  const sections = Array.isArray(artifact?.sections) ? artifact.sections : [];
  const entriesAll = sections.flatMap(s => (s.entries || []).map(e => ({ ...e, section: s })));
  if (!entriesAll.length) return `<div class="brain-empty">${uiText("El brain no devolvió entradas para mostrar.")}</div>`;

  const active = new Set(Object.entries(filter).filter(([, v]) => v).map(([k]) => k));
  const counts = {};
  const layers = {};
  for (const e of entriesAll) {
    counts[e.sigil] = (counts[e.sigil] || 0) + 1;
    const layer = SIGIL_META[e.sigil]?.layer || uiText("Otra");
    layers[layer] = (layers[layer] || 0) + 1;
  }
  const ql = String(q).trim().toLowerCase();
  const visible = entriesAll.filter(e => bvMatches(e, ql, active));
  const sigils = Object.entries(counts).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));

  const chips = sigils.map(([sig, n]) => `<button class="brain-chip-btn${active.has(sig) ? ' active' : ''}" data-brain-filter="${bvEsc(sig)}" aria-pressed="${active.has(sig)}"><b>${bvEsc(sig)}</b> ${n}</button>`).join('');
  const layerText = Object.entries(layers).sort((a, b) => b[1] - a[1]).map(([k, n]) => `${bvEsc(k)} ${n}`).join(' · ');
  const clear = (active.size || ql) ? `<button class="btn-ghost" data-brain-clear="1">${uiText("Limpiar filtros")}</button>` : '';

  const toc = sections.filter(s => (s.entries || []).length).map(s => {
    const n = (s.entries || []).filter(e => bvMatches(e, ql, active)).length;
    return `<button class="brain-toc-btn" data-brain-jump="${bvEsc(s.id)}">${bvEsc(s.title || s.id)} <b>${n}</b></button>`;
  }).join('');

  const sectionsHtml = sections.filter(s => (s.entries || []).length).map(s => {
    const list = (s.entries || []).filter(e => bvMatches(e, ql, active));
    if (!list.length) return '';
    const isOpen = Boolean(expanded[s.id]);
    const shown = isOpen ? list : list.slice(0, limit);
    const more = list.length - shown.length;
    return `<section class="brain-sec" id="brain-sec-${bvEsc(s.id)}"><div class="brain-sec-head"><h2>${bvEsc(s.title || s.id)}</h2><span class="brain-count">${list.length} entrada${list.length === 1 ? '' : 's'}</span></div>`
      + `<div class="brain-entries">${shown.map(bvEntry).join('')}</div>`
      + (more > 0 ? `<button class="btn-ghost brain-more" data-brain-expand="${bvEsc(s.id)}">${uiText("Ver")} ${more} ${uiText("más de")} ${bvEsc(s.title || s.id)}</button>` : '')
      + `</section>`;
  }).join('');

  const empty = visible.length ? '' : `<div class="brain-empty">${uiText("Sin entradas que coincidan con la búsqueda o los filtros activos.")}</div>`;
  return `<div class="brain-curado">`
    + `<div class="brain-summary"><span class="brain-total">${entriesAll.length} entradas</span><span class="brain-layers">${layerText}</span></div>`
    + `<div class="brain-toolbar"><input type="search" id="brainQ" value="${bvEsc(q)}" placeholder="${uiText("Buscar en el brain…")}" aria-label="${uiText("Buscar en el brain")}"><div class="brain-chips">${chips}</div>${clear}</div>`
    + `<nav class="brain-toc" aria-label="${uiText("Secciones del brain")}">${toc}</nav>`
    + empty
    + sectionsHtml
    + `</div>`;
}
