import {uiText,locale as uiLocale} from './locale.mjs'
import { formatDuration } from './sessions.mjs';
import { rawText } from './redact.mjs';

const sdEsc = value => String(value ?? '—').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const sdDate = value => {
  if (!value) return '—';
  const d = new Date(value);
  return Number.isFinite(d.getTime()) ? d.toLocaleString('es-AR', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false }) : String(value);
};
const sdChip = (value, label, state = '') => `<div class="gatchip ${state}"><b>${sdEsc(value)}</b><span>${sdEsc(label)}</span></div>`;
const sdMeta = (label, value) => value == null || value === '' ? '' : `<div class="gmetaitem"><span>${sdEsc(label)}</span><b>${sdEsc(value)}</b></div>`;

export function sessionView(status = {}, timelog = {}) {
  const total = timelog.total || {};
  const ref = status.session_ref || timelog.session_ref || '—';
  const state = status.state || (total.open_block_count > 0 ? 'open' : 'closed');
  const open = state === 'open' || total.open_block_count > 0;
  return {
    ref,
    state,
    open,
    agent: status.agent,
    project: status.project || timelog.project,
    scope: status.scope,
    opened: status.opened_at || timelog.opened_at,
    closed: status.closed_at,
    timelog: status.timelog,
    source: status.source,
    blocks: Array.isArray(timelog.blocks) ? timelog.blocks : [],
    closedSeconds: Number(total.closed_seconds) || 0,
    openSeconds: Number(total.open_elapsed_seconds) || 0,
    openBlocks: Number(total.open_block_count) || 0,
    revision: timelog.revision,
  };
}

export function blockRows(blocks) {
  return (Array.isArray(blocks) ? blocks : []).map(block => {
    const open = block.state === 'open' || block.duration_seconds == null;
    const duration = open
      ? `ventana ${formatDuration(block.elapsed_seconds)}`
      : formatDuration(block.duration_seconds);
    const flags = (block.flags || []).map(flag => `<span class="pill ${flag === 'open' ? 'warn' : ''}">${sdEsc(flag)}</span>`).join(' ');
    return `<div class="bp-item session-block ${open ? 'open' : 'done'}">
      <span class="bp-item-main"><b>${sdEsc(block.block_id)}</b><span>${sdEsc(sdDate(block.start))} → ${sdEsc(block.end ? sdDate(block.end) : 'abierto')} · ${sdEsc(duration)}</span></span>
      <span class="session-block-flags">${flags}${open ? `<span class="status-ico warn" role="img" aria-label="${uiText("Bloque abierto")}">●</span>` : `<span class="status-ico ok" role="img" aria-label="${uiText("Bloque cerrado")}">✓</span>`}</span>
    </div>`;
  }).join('');
}

export function renderSessionFicha(status = {}, timelog = {}, opts = {}) {
  const v = sessionView(status, timelog);
  const blocks = v.blocks.length ? `<div class="bp-list">${blockRows(v.blocks)}</div>` : `<div class="notice neutral">${uiText("La lectura no devolvió bloques para esta sesión.")}</div>`;
  const raw = rawText({ status, timelog });
  return `<section class="panel gcard session-detail" aria-labelledby="session-title">
    <div class="gatehead"><div><div class="eyebrow">${uiText("Sesión")}</div><h2 id="session-title">${sdEsc(v.ref)} ${v.open ? `<span class="pill warn">${uiText("Abierta")}</span>` : `<span class="pill ok">${uiText("Cerrada")}</span>`}</h2><p class="muted" style="margin:6px 0 0;max-width:70ch">${sdEsc(v.agent || uiText("agente no suministrado"))} · ${sdEsc(v.project || opts.project || 'proyecto')}${v.scope ? ' / ' + sdEsc(v.scope) : ''}</p></div><div class="gateverdict ${v.open ? 'pend' : 'ok'}"><b>${v.open ? uiText("Ventana abierta") : uiText("Cerrada")}</b><span>${v.open ? uiText("no es tiempo productivo") : uiText("intervalos cerrados")}</span></div></div>
    <div class="gateconds">${sdChip(v.blocks.length, 'bloques', '')}${sdChip(formatDuration(v.closedSeconds), uiText("tiempo cerrado"), 'ok')}${sdChip(v.openSeconds ? formatDuration(v.openSeconds) : '—', uiText("ventana abierta"), v.open ? 'pend' : '')}${sdChip(v.revision ?? '—', uiText("revisión"), '')}</div>
    <div class="gmeta">${sdMeta(uiText("Agente"), v.agent)}${sdMeta(uiText("Proyecto"), v.project || opts.project)}${sdMeta(uiText("Ámbito"), v.scope)}${sdMeta(uiText("Apertura"), sdDate(v.opened))}${sdMeta(uiText("Cierre"), v.closed ? sdDate(v.closed) : 'abierta')}${sdMeta('Timelog', v.timelog)}${sdMeta(uiText("Fuente"), v.source)}</div>
    <p class="small muted">${v.openBlocks} bloque${v.openBlocks === 1 ? '' : 's'} abierto${v.openBlocks === 1 ? '' : 's'} ${uiText("· el tiempo cerrado es unión de intervalos; la ventana abierta no se cuenta como tiempo productivo.")}</p>
    <div class="sectionhead" style="margin-top:12px"><h3>${uiText("Bloques de la sesión")}</h3><span class="tiny muted">${v.blocks.length} ${uiText("incluidos")}</span></div>
    ${blocks}
    <details class="session-raw"><summary>${uiText("Ver registro original")}</summary><pre class="raw">${sdEsc(raw)}</pre></details>
    <p class="tiny muted">${uiText("Fuente: session.status + timelog.query · solo lectura")}${opts.at ? ' · ' + sdEsc(opts.at) : ''}.</p>
  </section>`;
}
