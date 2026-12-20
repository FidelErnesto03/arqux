import {uiText,locale as uiLocale} from './locale.mjs'
import { rawText, redactText } from './redact.mjs';

const edEsc = value => String(value ?? '—').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const edDate = value => {
  if (!value) return '—';
  const d = new Date(value);
  return Number.isFinite(d.getTime()) ? d.toLocaleString('es-AR', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false }) : String(value);
};
const edMeta = (label, value) => value == null || value === '' ? '' : `<div class="gmetaitem"><span>${edEsc(label)}</span><b>${edEsc(value)}</b></div>`;
const edChip = (value, label) => `<div class="gatchip"><b>${edEsc(value)}</b><span>${edEsc(label)}</span></div>`;

export function eventFields(event = {}) {
  return {
    id: event.id,
    kind: event.kind,
    agent: event.agent || event.actor,
    task: event.task || event.task_id,
    cycle: event.cycle,
    ts: event.ts || event.timestamp,
    sesRef: event.ses_ref,
    payload: event.payload || event.detail || '',
  };
}

export function renderEventFicha(event = {}, opts = {}) {
  const f = eventFields(event);
  const links = opts.linksHtml || '';
  const evidence = opts.evidenceHtml || '';
  const payload = f.payload ? `<p class="brain-text">${edEsc(redactText(f.payload))}</p>` : `<div class="notice neutral">${uiText("La fuente no suministra payload para este evento.")}</div>`;
  const inner = `<div class="gatehead"><div><div class="eyebrow">${uiText("Evento")}</div><h2 id="event-title">${edEsc(f.id)} ${f.kind ? `<span class="pill">${edEsc(f.kind)}</span>` : ''}</h2><p class="muted" style="margin:6px 0 0;max-width:70ch">${edEsc(f.agent || uiText("actor no registrado"))}${f.sesRef ? ' · ' + edEsc(f.sesRef) : ''}</p></div><div class="gateverdict ${f.agent ? 'ok' : 'pend'}"><b>${f.agent ? uiText("Actor registrado") : uiText("Actor no registrado")}</b><span>${f.task ? 'ref ' + edEsc(f.task) : uiText("sin referencia declarada")}</span></div></div>
    <div class="gateconds">${edChip(f.kind || '—', 'tipo')}${edChip(f.cycle || '—', 'ciclo')}${edChip(f.task || '—', 'referencia')}${edChip(f.sesRef || '—', uiText("sesión"))}</div>
    <div class="gmeta">${edMeta('ID', f.id)}${edMeta(uiText("Tipo"), f.kind)}${edMeta('Actor', f.agent || uiText("no registrado"))}${edMeta(uiText("Referencia"), f.task)}${edMeta(uiText("Ciclo"), f.cycle)}${edMeta(uiText("Instante"), edDate(f.ts))}${edMeta(uiText("Sesión"), f.sesRef)}</div>
    <div class="sectionhead" style="margin-top:12px"><h3 id="event-payload">Payload</h3><span class="tiny muted">${uiText("texto de la fuente")}</span></div>
    ${payload}
    ${links ? `<div class="sectionhead" style="margin-top:12px"><h3 id="event-contexto">${uiText("Contexto declarado")}</h3></div><div class="row">${links}</div>` : ''}
    ${evidence}
    <details class="event-raw"><summary>${uiText("Ver registro original")}</summary><pre class="raw">${edEsc(rawText(event))}</pre></details>
    <p class="tiny muted">${uiText("Fuente: evidence.read / snapshot · solo lectura. Vinculaciones solo desde campos declarados.")}</p>`;
  // bare: contenido plano para embeber dentro de otro panel/lector (evita panel anidado).
  if (opts.bare) return `<div class="gcard event-detail">${inner}</div>`;
  return `<section class="panel gcard event-detail" aria-labelledby="event-title">${inner}
  </section>`;
}
