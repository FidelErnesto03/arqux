import { rawText, redactText } from './redact.mjs';

const kdEsc = value => String(value ?? '—').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

const FIELD_MAP = {
  LNG: [['type', 'Tipo'], ['lesson', 'Lección'], ['cause', 'Causa'], ['prevention', 'Prevención'], ['status', 'Estado']],
  KNW: [['topic', 'Tema'], ['content', 'Contenido'], ['status', 'Estado']],
  AXM: [['body', 'Axioma'], ['status', 'Estado']],
  LIM: [['limit', 'Límite'], ['scope', 'Ámbito'], ['severity', 'Severidad'], ['status', 'Estado']],
  SKILL: [['status', 'Estado'], ['content', 'Contenido']],
  LOOP: [['state', 'Estado'], ['next', 'Siguiente'], ['recurrence', 'Recurrencia'], ['last_activity', 'Última actividad']],
};

export function entryFields(sigil, value = {}) {
  const fields = FIELD_MAP[String(sigil || '').toUpperCase()] || [];
  return fields
    .filter(([key]) => value && value[key] != null && value[key] !== '')
    .map(([key, label]) => ({ key, label, value: value[key] }));
}

export function renderKnowledgeEntry(sigil, entry = {}, opts = {}) {
  const name = entry.name || opts.name || '—';
  const value = entry.value && typeof entry.value === 'object' ? entry.value : entry;
  const fields = entryFields(sigil, value);
  const body = fields.length
    ? (opts.detail
      ? `<div class="k-detail-fields">${fields.map(f => `<section class="k-detail-block"><h3>${kdEsc(f.label)}</h3><div class="k-detail-text">${kdEsc(redactText(f.value))}</div></section>`).join('')}</div>`
      : `<div class="gmeta">${fields.map(f => `<div class="gmetaitem"><span>${kdEsc(f.label)}</span><b>${kdEsc(redactText(f.value))}</b></div>`).join('')}</div>`)
    : `<div class="notice neutral">La entrada no suministra campos semánticos para ${kdEsc(sigil)}.</div>`;
  return `<div class="kentry" data-sigil="${kdEsc(sigil)}">
    ${opts.hideHeader ? '' : `<div class="between"><b>${kdEsc(name)}</b><span class="pill">${kdEsc(sigil)}</span></div>`}
    ${body}
    <details class="kentry-raw"><summary>Ver registro original</summary><pre class="raw">${kdEsc(rawText({ name, value }))}</pre></details>
  </div>`;
}

export function renderSkillFicha(entity = {}, content = '', opts = {}) {
  const name = entity.name || opts.name || '—';
  return `<section class="panel gcard skill-detail" aria-labelledby="skill-title">
    <div class="gatehead"><div><div class="eyebrow">Skill</div><h2 id="skill-title">${kdEsc(name)}</h2><p class="muted" style="margin:6px 0 0">Capacidad reutilizable · lectura de solo lectura</p></div><div class="gateverdict ok"><b>Skill</b><span>${opts.size ? kdEsc(opts.size) + ' bytes' : 'contenido suministrado'}</span></div></div>
    <div class="gmeta">${opts.size ? `<div class="gmetaitem"><span>Tamaño</span><b>${kdEsc(opts.size)} bytes</b></div>` : ''}<div class="gmetaitem"><span>Fuente</span><b>skill.get</b></div></div>
    ${content ? `<div class="sectionhead" style="margin-top:12px"><h3>Contenido</h3></div><div class="brainview">${content}</div>` : `<div class="notice neutral">El contenido de la skill no está incluido en esta lectura.</div>`}
  </section>`;
}

export function renderLoopFicha(loop = {}) {
  const fields = entryFields('LOOP', loop);
  return `<section class="panel gcard loop-detail" aria-labelledby="loop-title">
    <div class="gatehead"><div><div class="eyebrow">Loop</div><h2 id="loop-title">${kdEsc(loop.name || '—')}</h2><p class="muted" style="margin:6px 0 0">Bucle registrado · solo lectura</p></div><div class="gateverdict"><b>${kdEsc(loop.state || 'reportado')}</b><span>${kdEsc(loop.recurrence || 'sin recurrencia')}</span></div></div>
    ${fields.length ? `<div class="gmeta">${fields.map(f => `<div class="gmetaitem"><span>${kdEsc(f.label)}</span><b>${kdEsc(redactText(f.value))}</b></div>`).join('')}</div>` : `<div class="notice neutral">La lectura no suministra campos del loop.</div>`}
    <details class="kentry-raw"><summary>Ver registro original</summary><pre class="raw">${kdEsc(rawText(loop))}</pre></details>
  </section>`;
}
