import {uiText,locale as uiLocale} from './locale.mjs'
/**
 * BLP-005 — Visor/editor único de contratos CORTEX para toda la app.
 *
 * Este módulo es puro: no toca el DOM, no conoce layouts y no decide permisos.
 * Su único trabajo es convertir las dos formas de lectura que hoy existen en una
 * forma canónica, y renderizar la anatomía aprobada por el Arquitecto
 * (barra con selector · Índice · Filtros · Actualizar · Zoom · secciones
 * colapsables · tarjetas con pastillas de sigilo · contenido completo).
 *
 * Las dos formas de entrada:
 *   1. identity_contract → entries[{sigil,name,attrs,risk,layer,type,description}]
 *   2. cortex.read      → entries[{sigil,name,value}] + glosario en el $0
 */

const esc = v => String(v ?? '—').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = v => (v == null ? '—' : typeof v === 'number' ? v.toLocaleString(uiLocale()) : esc(v));

const RISK_LABEL = {get H(){return uiText("Alto")}, get M(){return uiText("Medio")}, get B(){return uiText("Bajo")}};
const STATE_LABEL = {
  get done(){return uiText("Finalizado")}, get closed(){return uiText("Cerrado")}, get open(){return uiText("Abierto")}, get draft(){return uiText("Borrador")}, get ready(){return uiText("Listo")},
  get in_progress(){return uiText("En curso")}, get blocked(){return uiText("Bloqueado")}, get cancelled(){return uiText("Cancelado")}, get current(){return uiText("Vigente")},
  get complete(){return uiText("Completo")}, get partial(){return uiText("Parcial")}, get missing(){return uiText("Ausente")}, get applied(){return uiText("Aplicado")},
  get deprecated(){return uiText("Obsoleto")}, get planned(){return uiText("Planeado")},
};
const STATE_CLASS = s =>
  ['done','closed','pass','current','complete','applied'].includes(s) ? 'ok'
  : ['blocked','fail','missing'].includes(s) ? 'bad'
  : ['warn','open','partial','in_progress'].includes(s) ? 'warn' : '';

export const glow = {
  esc, fmt, RISK_LABEL, STATE_LABEL, STATE_CLASS,
  pill(s) {
    if (!s) return '';
    const label = Object.hasOwn(STATE_LABEL, s) ? STATE_LABEL[s] : s;
    return `<span class="pill ${STATE_CLASS(s)}">${esc(label)}</span>`;
  },
};

/** Glosario declarado en el $0: contratos `SIGIL:name{...}` y tabla comentada. */
export function parseGlossary(raw) {
  const out = {};
  const text = String(raw || '');
  const re = /^\s*([A-Z!]+):[A-Za-z0-9_.-]+\{([^}]*)\}/gm;
  let m;
  while ((m = re.exec(text))) {
    const rec = {};
    for (const key of ['desc', 'description', 'type', 'risk', 'layer', 'weight', 'focus', 'fields']) {
      const hit = m[2].match(new RegExp(key + ':"((?:[^"\\\\]|\\\\.)*)"'));
      if (hit) rec[key] = hit[1].replace(/\\(.)/g, '$1');
    }
    if (Object.keys(rec).length) out[m[1]] = rec;
  }
  for (const line of text.split('\n')) {
    if (!line.trim().startsWith('#')) continue;
    const body = line.replace(/^\s*#\s?/, '');
    if (!body.includes('|')) continue;
    const cols = body.split('|').map(c => c.trim());
    if (cols.length < 6) continue;
    const [sigil, , type, risk, layer, ...rest] = cols;
    if (!/^[A-Z!]{2,6}$/.test(sigil)) continue;
    const prev = out[sigil] || {};
    out[sigil] = {
      ...prev,
      type: prev.type || type || undefined,
      risk: prev.risk || risk || undefined,
      layer: prev.layer || layer || undefined,
      desc: prev.desc || prev.description || (rest.join(' | ') || undefined),
    };
  }
  return out;
}

/** Cuerpo de texto de una entrada: `value` puede ser string u objeto. */
export function entryText(value, opts = {}) {
  if (typeof value === 'string') return value.trim();
  if (!value || typeof value !== 'object') return '';
  const preferred = [];
  if (opts.focus && typeof opts.focus === 'string') preferred.push(opts.focus);
  const known = ['body', 'value', 'text', 'content', 'action', 'criterion', 'lesson', 'result', 'summary', 'detail', 'description', 'motivo', 'reason', 'objetivo', 'objective'];
  const keys = [...new Set([...preferred, ...known])];
  for (const key of keys) {
    const raw = value[key];
    if (typeof raw === 'string' && raw.trim()) return raw;
    if (raw && typeof raw === 'object' && !Array.isArray(raw)) {
      const nested = entryText(raw, opts);
      if (nested) return nested;
    }
  }
  // Fallback genérico: primer string escalar significativo no técnico.
  const skip = new Set(['id', 'name', 'sigil', 'section', 'type', 'status', 'state', 'date', 'created', 'updated', 'created_at', 'updated_at', 'closed_at', 'cycle', 'project', 'agent', 'governor', 'executor', 'priority', 'complexity', 'source', 'path', 'ref', 'severity', 'scope', 'survive', 'weight', 'risk', 'layer']);
  for (const [k, raw] of Object.entries(value)) {
    if (skip.has(k.toLowerCase())) continue;
    if (typeof raw === 'string') {
      const t = raw.trim();
      if (t && (t.includes(' ') || t.length > 24)) return t;
    }
  }
  for (const [k, raw] of Object.entries(value)) {
    if (skip.has(k.toLowerCase())) continue;
    if (typeof raw === 'string' && raw.trim()) return raw.trim();
  }
  return '';
}

/** Campos escalares cortos declarados por la entrada (status, type, severity…). */
export function entryFields(value) {
  if (!value || typeof value !== 'object') return {};
  const out = {};
  for (const [k, v] of Object.entries(value)) {
    if (typeof v === 'string' || typeof v === 'number' || typeof v === 'boolean') out[k] = v;
  }
  return out;
}

/**
 * Forma canónica. Acepta cualquiera de las dos lecturas y devuelve:
 * [{id,title,entries:[{sigil,name,text,fields,type,risk,layer,desc}]}]
 */
export function normalizeCortex(input = {}) {
  const sections = input.sections || [];
  const gloss = input.glossary && Object.keys(input.glossary || {}).length
    ? input.glossary
    : parseGlossary(input.raw || input.content || '');
  return sections.map(sec => ({
    id: sec.id,
    title: sec.title || sec.id,
    entries: (sec.entries || []).map(e => {
      const g = gloss[e.sigil] || {};
      const value = e.attrs !== undefined ? e.attrs : e.value;
      return {
        sigil: e.sigil,
        name: e.name,
        value,
        text: entryText(value, { focus: g.focus }),
        fields: entryFields(value),
        type: e.type || g.type || '',
        risk: e.risk || g.risk || '',
        layer: e.layer || g.layer || '',
        focus: g.focus || '',
        desc: e.description || g.desc || g.description || '',
      };
    }),
  }));
}

/** Texto de resumen: prosa, sin comentarios del glosario ni fences. */
export function summarize(text, limit = 300) {
  const prose = String(text || '')
    .split('\n')
    .filter(l => { const t = l.trim(); return t && !t.startsWith('#') && !t.startsWith('```') && !t.startsWith('$0'); })
    .join(' ')
    .replace(/\s+/g, ' ')
    .trim();
  return prose.length > limit ? prose.slice(0, limit - 3).trim() + '…' : prose;
}

/**
 * Selector de modo HCORTEX/CORTEX como una herramienta más de la barra.
 * Lenguaje de divulgación (`aria-pressed` es correcto aquí: es una elección
 * entre dos vistas, no un panel que se abre).
 */
export function modeToggle(attr, mode, options = [['hcortex', 'HCORTEX'], ['cortex', 'CORTEX']]) {
  return `<div class="seg" role="group" aria-label="${uiText("Vista del contrato")}">${options
    .map(([v, l]) => `<button data-${attr}="${v}" class="${mode === v ? 'active' : ''}" aria-pressed="${mode === v}">${l}</button>`)
    .join('')}</div>`;
}

/** Botón de filtros: herramienta de la barra, cerrado por defecto. */
export function filtersToggle(open, count) {
  return `<button type="button" class="btn-ghost filter-toggle" data-act="contract-filters-toggle"`
    + ` aria-expanded="${open ? 'true' : 'false'}" aria-controls="contractFilters"`
    + ` title="${uiText("Mostrar u ocultar filtros")}">${uiText("Filtros")}${count ? ` · ${count}` : ''}</button>`;
}

/**
 * Anatomía completa del contrato.
 *
 * @param {object} o
 * @param {string} o.title         Título del panel (p. ej. «Contrato curado · cortex»)
 * @param {string} o.subtitle      Línea de contexto bajo el título
 * @param {Array}  o.sections      Forma canónica de normalizeCortex()
 * @param {object} o.filters       {sigil,status,risk,layer,q} valores activos
 * @param {boolean} o.filtersOpen  Panel de filtros visible
 * @param {object} o.open          Mapa sección→abierta
 * @param {string} o.toolbar       Slot de modo (modeToggle) — opcional
 * @param {function} o.renderEntry (entry, section) => HTML de la tarjeta
 * @param {object} o.filterAttrs   Atributos de los <select> (data-contract-filter…)
 * @param {string} o.footer        Nota final — opcional
 */
export function contractBody(o) {
  const {
    sections = [], filters = {}, filtersOpen = false, open = {},
    renderEntry, filterAttrs = {}, footer = '',
  } = o;
  const q = String(filters.q || '').trim().toLowerCase();
  const statusOf = e => String(e.fields?.status || '');
  const all = sections.flatMap(sec => sec.entries.map(e => ({ ...e, section: sec.id })));
  const kept = all.filter(e =>
    (!filters.sigil || e.sigil === filters.sigil)
    && (!filters.status || statusOf(e) === filters.status)
    && (!filters.risk || e.risk === filters.risk)
    && (!filters.layer || e.layer === filters.layer)
    && (!q || JSON.stringify(e).toLowerCase().includes(q)));
  const options = pick => [...new Set(all.map(pick).filter(Boolean))].sort();
  const sel = (key, label, values, map = v => v) => `<label>${esc(label)}<select ${filterAttrs.select || `data-contract-filter="${key}"`}>`
    + `<option value="">${uiText("Todos")}</option>${values.map(v => `<option value="${esc(v)}" ${filters[key] === v ? 'selected' : ''}>${esc(map(v))}</option>`).join('')}`
    + '</select></label>';
  const active = ['sigil', 'status', 'risk', 'layer'].filter(k => filters[k]).length + (q ? 1 : 0);

  const panel = `<div class="contract-filters-panel" id="contractFilters" ${filtersOpen ? '' : 'hidden'}>`
    + '<div class="filters contract-filters">'
    + sel('sigil', uiText("Sigilo"), options(e => e.sigil))
    + sel('status', uiText("Estado"), options(statusOf))
    + (options(e => e.risk).length ? sel('risk', uiText("Riesgo"), options(e => e.risk), v => RISK_LABEL[v] || v) : '')
    + (options(e => e.layer).length ? sel('layer', uiText("Capa"), options(e => e.layer)) : '')
    + `<label>${uiText("Texto")}<input type="search" id="contractQ" value="${esc(filters.q || '')}" placeholder="${uiText("Nombre, cuerpo o atributo…")}" aria-label="${uiText("Filtrar entradas del contrato")}"></label>`
    + `<button class="btn-ghost" data-contract-reset="1">${uiText("Limpiar")}</button>`
    + `<span class="tiny muted">${kept.length} ${uiText("visibles /")} ${all.length} declaradas</span>`
    + '</div></div>';

  const blocks = sections.map(sec => {
    const visible = kept.filter(e => e.section === sec.id);
    if (!visible.length) return '';
    const isOpen = !!open[sec.id];
    const sigs = [...new Set(visible.map(e => e.sigil))];
    const purposes = [...new Set(sigs.map(s => (sec.glossary?.[s]?.desc || sections.find(x => x.id === sec.id)?.entryDesc?.[s])).filter(Boolean))];
    const anchor = String(sec.id || '').replace(/[^A-Za-z0-9_.-]/g, '');
    return `<section class="contract-section" data-contract-section="${esc(sec.id)}">`
      + `<h2 id="contract-sec-${esc(anchor)}"><button type="button" class="contract-section-toggle" data-contract-sec="${esc(sec.id)}" aria-expanded="${isOpen}">`
      + `<span class="chev" aria-hidden="true">${isOpen ? '▾' : '▸'}</span> ${esc(sec.id)} · ${esc(sec.title)} `
      + `<span class="tiny muted">${visible.length} ${visible.length === 1 ? 'entrada' : 'entradas'} · ${sigs.map(esc).join(' · ')}</span></button></h2>`
      + (purposes.length ? `<p class="tiny muted contract-section-purpose">${purposes.map(esc).join(' · ')}</p>` : '')
      + `<div class="contract-section-body" ${isOpen ? '' : 'hidden'}>${visible.map(e => renderEntry(e, sec)).join('')}</div>`
      + '</section>';
  }).join('');

  return {
    hidden: filtersOpen ? '' : 'hidden',
    active,
    html: panel + (blocks || `<div class="notice neutral">${uiText("Ninguna entrada coincide con los filtros actuales; no equivale a ausencia de entradas.")}</div>`) + footer,
  };
}

/** Tarjeta de entrada: badge de sigilo, nombre, pastillas del sigilo, cuerpo, atributos. */
export function entryCard(entry, opts = {}) {
  const { idPrefix = 'contract-entry', actions = '', footer = '', bodyAs = 'md', render = null } = opts;
  const pills = [
    entry.fields?.status ? glow.pill(entry.fields.status) : '',
    entry.type ? `<span class="pill">${esc(entry.type)}</span>` : '',
    entry.risk ? `<span class="pill">${uiText("Riesgo")} ${esc(RISK_LABEL[entry.risk] || entry.risk)}</span>` : '',
    entry.layer ? `<span class="pill">${esc(entry.layer)}</span>` : '',
  ].join('');
  const meta = [entry.desc, entry.fields?.severity ? `severidad ${entry.fields.severity}` : '',
    entry.fields?.scope ? `${uiText("ámbito")} ${entry.fields.scope}` : ''].filter(Boolean).map(esc).join(' · ');
  const body = render ? render(entry) : (entry.text
    ? `<div class="brainview contract-entry-body md-reader">${bodyAs === 'md' ? entry.text : esc(entry.text)}</div>`
    : '');
  const fields = entry.fields || {};
  const hiddenKeys = new Set(['body', 'value', 'text', 'content', 'action', 'criterion', 'lesson', 'result', 'summary', 'detail', 'description']);
  const attrPairs = Object.entries(fields).filter(([k, v]) => !hiddenKeys.has(k) && v !== '' && v != null);
  const attrsVisible = !entry.text && attrPairs.length
    ? `<div class="contract-entry-attrs">${attrPairs.slice(0, 8).map(([k, v]) => `<div class="kv"><span class="k">${esc(k)}</span><span class="v">${esc(String(v))}</span></div>`).join('')}${attrPairs.length > 8 ? `<div class="tiny muted">+${attrPairs.length - 8} attrs</div>` : ''}</div>`
    : '';
  const raw = entry.value && Object.keys(entry.value).length
    ? `<details class="kentry-raw"><summary>${uiText("Atributos declarados")}</summary><pre class="raw">${esc(JSON.stringify(entry.value, null, 2))}</pre></details>`
    : '';
  return `<article class="contract-entry"><div class="contract-entry-head">`
    + `<span class="sigil-badge">${esc(entry.sigil || '—')}</span>`
    + `<h3 id="${idPrefix}-${esc(entry.sigil || '')}-${esc(entry.name || '')}" class="contract-entry-name">${esc(entry.name || '—')}</h3>`
    + `${pills}</div>${body}${attrsVisible}${meta ? `<div class="tiny muted">${meta}</div>` : ''}`
    + `<div class="row contract-entry-actions">${actions}</div>${footer}${raw}</article>`;
}
