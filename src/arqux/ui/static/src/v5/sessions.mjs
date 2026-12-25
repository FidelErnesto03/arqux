import {uiText,locale as uiLocale} from './locale.mjs'
const sessEsc = value => String(value ?? '—').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

export function formatDuration(seconds) {
  if (seconds == null || !Number.isFinite(Number(seconds))) return '—';
  const s = Math.max(0, Math.round(Number(seconds)));
  if (s < 60) return `${s} s`;
  const m = Math.round(s / 60);
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60), mm = m % 60;
  return mm ? `${h} h ${String(mm).padStart(2, '0')} m` : `${h} h`;
}

export function mergeIntervals(intervals) {
  const rows = (Array.isArray(intervals) ? intervals : [])
    .map(x => [Number(x?.start_epoch), Number(x?.end_epoch)])
    .filter(([a, b]) => Number.isFinite(a) && Number.isFinite(b) && b > a)
    .sort((a, b) => a[0] - b[0]);
  const out = [];
  for (const [start, end] of rows) {
    const last = out[out.length - 1];
    if (last && start <= last[1]) last[1] = Math.max(last[1], end);
    else out.push([start, end]);
  }
  return out;
}

export function normalizeSessionSets(sets) {
  return (Array.isArray(sets) ? sets : []).flatMap(({ project, data }) => {
    const rows = Array.isArray(data?.sessions) ? data.sessions : [];
    return rows.map(row => {
      const total = row?.total && typeof row.total === 'object' ? row.total : {};
      return {
        project: String(project || '—'),
        ref: String(row?.session_ref || '—'),
        file: String(row?.file || ''),
        opened: typeof row?.opened === 'string' ? row.opened : null,
        blocks: Number.isFinite(Number(row?.blocks)) ? Number(row.blocks) : 0,
        closedSeconds: Number(total.closed_seconds) || 0,
        openSeconds: Number(total.open_elapsed_seconds) || 0,
        open: Number(total.open_block_count) > 0,
        intervals: Array.isArray(total.merged) ? total.merged : [],
      };
    });
  });
}

const BUCKETS = [
  { id: 'b1', max: 900, label: '<15 min' },
  { id: 'b2', max: 3600, label: '15 min–1 h' },
  { id: 'b3', max: 14400, label: '1–4 h' },
  { id: 'b4', max: Infinity, label: '≥4 h' },
];

export function sessionStats(sessions) {
  const rows = Array.isArray(sessions) ? sessions : [];
  const closed = rows.filter(x => !x.open);
  const open = rows.filter(x => x.open);
  const merged = mergeIntervals(rows.flatMap(x => x.intervals));
  const closedSeconds = merged.reduce((sum, [a, b]) => sum + (b - a), 0);
  const positive = closed.map(x => x.closedSeconds).filter(v => v > 0).sort((a, b) => a - b);
  const median = positive.length
    ? (positive.length % 2 ? positive[(positive.length - 1) / 2] : (positive[positive.length / 2 - 1] + positive[positive.length / 2]) / 2)
    : null;
  const buckets = BUCKETS.map(b => ({ ...b }));
  let previous = -1;
  for (const bucket of buckets) {
    bucket.count = closed.filter(x => x.closedSeconds > previous && x.closedSeconds <= bucket.max).length;
    previous = bucket.max;
  }
  const last = rows
    .map(x => ({ at: x.opened, t: Date.parse(x.opened) }))
    .filter(x => Number.isFinite(x.t))
    .sort((a, b) => b.t - a.t)[0] || null;
  return {
    count: rows.length,
    closedCount: closed.length,
    openCount: open.length,
    closedSeconds,
    median,
    buckets,
    closedForBuckets: closed.length,
    blocks: rows.reduce((sum, x) => sum + x.blocks, 0),
    projects: new Set(rows.map(x => x.project)).size,
    last: last?.at || null,
  };
}

const shortDate = value => {
  const d = new Date(value);
  if (!Number.isFinite(d.getTime())) return '—';
  return d.toLocaleDateString('es-AR', { day: '2-digit', month: 'short' }) + ' · ' +
    d.toLocaleTimeString('es-AR', { hour: '2-digit', minute: '2-digit', hour12: false });
};

const sortRows = rows => [...rows].sort((a, b) => (Date.parse(b.opened) || 0) - (Date.parse(a.opened) || 0));

export function renderSessionsPanel(stats, opts = {}) {
  const level = opts.level === 'workspace' ? 'workspace' : 'project';
  const title = level === 'workspace' ? uiText("Actividad de sesiones del workspace") : uiText("Actividad de sesiones");
  const scope = level === 'workspace' ? uiText("Todos los proyectos con timelog") : String(opts.project || uiText("Proyecto"));
  const rows = Array.isArray(opts.rows) ? opts.rows : [];
  if (!stats || stats.count === 0) {
    return `<section class="panel sessions section" aria-labelledby="sessions-title"><div class="sectionhead"><h2 id="sessions-title">${sessEsc(title)}</h2><span class="tiny muted">${sessEsc(scope)} · timelog.summary</span></div><div class="notice neutral">${uiText("No se suministraron sesiones con timelog para este ámbito.")}</div></section>`;
  }
  const totalClosed = stats.closedForBuckets || 1;
  const bar = stats.buckets.filter(b => b.count > 0).map(b =>
    `<i class="${b.id}" style="width:${(b.count / totalClosed * 100).toFixed(2)}%" title="${sessEsc(b.label)} · ${b.count}"></i>`).join('');
  const legend = stats.buckets.map(b => `<span><i class="${b.id}"></i>${sessEsc(b.label)} <b>${b.count}</b></span>`).join('');
  const partial = opts.failed ? `<div class="notice neutral">${uiText("Agregado parcial:")} ${opts.failed} proyecto${opts.failed === 1 ? '' : 's'} ${uiText("con timelog no se pudo leer.")}</div>` : '';
  const openNote = stats.openCount ? `${stats.openCount} abierta${stats.openCount === 1 ? '' : 's'} ${uiText("· ventanas no productivas")}` : uiText("sin sesiones abiertas");
  const head = `<div class="packing-grid sessionref">
    <div class="sref" data-widget="sessions-count"><b>${stats.count}</b><span>${uiText("sesiones ·")} ${stats.closedCount} ${uiText("cerradas ·")} ${stats.openCount} abiertas</span></div>
    <div class="sref" data-widget="sessions-closed-time"><b>${formatDuration(stats.closedSeconds)}</b><span>${uiText("tiempo cerrado")}</span></div>
    <div class="sref" data-widget="sessions-median"><b>${stats.median == null ? '—' : formatDuration(stats.median)}</b><span>${uiText("mediana por sesión")}</span></div>
    <div class="sref" data-widget="sessions-last"><b>${stats.last ? shortDate(stats.last) : '—'}</b><span>${uiText("última sesión")}</span></div>
  </div>`;
  const dist = stats.closedForBuckets ? `<div class="sessiondist"><div class="sbar" role="img" aria-label="${uiText("Distribución de")} ${stats.closedForBuckets} ${uiText("sesiones cerradas por duración")}">${bar}</div><div class="slegend">${legend}</div></div>` : '';
  const thProject = level === 'workspace' ? `<th>${uiText("Proyecto")}</th>` : '';
  const tdProject = row => level === 'workspace' ? `<td>${sessEsc(row.project)}</td>` : '';
  const body = sortRows(rows).map(row => `<tr data-sesref="${sessEsc(row.ref)}" data-sesproject="${sessEsc(row.project)}" class="sesrow" tabindex="0" aria-label="${uiText("Abrir sesión")} ${sessEsc(row.ref)} ${uiText("de")} ${sessEsc(row.project)}">
    ${tdProject(row)}
    <td><b>${sessEsc(row.ref)}</b><span class="sub">${sessEsc(shortDate(row.opened))}</span></td>
    <td>${row.open ? `<span class="pill warn">${uiText("Abierta")}</span>` : `<span class="pill ok">${uiText("Cerrada")}</span>`}</td>
    <td class="numcell">${row.blocks}</td>
    <td class="numcell">${row.closedSeconds ? formatDuration(row.closedSeconds) : row.open ? '—' : '0 s'}</td>
    <td class="numcell">${row.openSeconds ? formatDuration(row.openSeconds) : '—'}</td>
  </tr>`).join('');
  return `<section class="panel sessions section" aria-labelledby="sessions-title">
    <div class="sectionhead"><h2 id="sessions-title">${sessEsc(title)}</h2><span class="tiny muted">${sessEsc(scope)} · timelog.summary</span></div>
    ${head}${dist}
    <p class="small muted">${openNote} · ${stats.blocks} bloques${level === 'workspace' ? ` · ${stats.projects} proyectos` : ''}. Tiempo cerrado = unión de intervalos; las ventanas abiertas no se cuentan como tiempo productivo.</p>
    <p class="tiny muted">${uiText("Sesiones sin timelog: no suministrado —")} <span class="mono">timelog.summary</span> ${uiText("enumera solo sesiones con archivo.")}</p>
    ${partial}
    <details class="sessiondetail"><summary><span>${uiText("Ver detalle")}</span><b>${stats.count} sesiones</b></summary>
      <div class="tablewrap"><table><thead><tr>${thProject}<th>${uiText("Sesión")}</th><th>${uiText("Estado")}</th><th>${uiText("Bloques")}</th><th>${uiText("Cerrado")}</th><th>${uiText("Ventana")}</th></tr></thead><tbody>${body}</tbody></table></div>
    </details>
    <p class="tiny muted">${uiText("Fuente: timelog.summary · lectura")} ${sessEsc(opts.at ? shortDate(opts.at) : uiText("sin hora"))}. No es una medición de productividad.</p>
  </section>`;
}
