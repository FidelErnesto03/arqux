/* View layer ported from ArqUX_UX_Prototype_v4 (normative UX base).
 * Read-only: all aggregates are displayed with scope and provenance.
 * Every interpolations goes through esc(); the only sink is mount() in
 * safe-html.mjs.
 */
import { esc } from './safe-html.mjs';
import { icon } from './icons.mjs';
import { D, defs, labels, rootProjects, idsFor, currentData, model } from './data.mjs';
import { UI, state } from './ui-state.mjs';
import { graphLayout, parents, related, unique } from './graph.mjs';

export const dateLabel = '28 nov 2026';
/* Focus pointers resolve from the active dataset (snapshot or live). */
const currentCycle = () => (model && model.currentCycle) || 'cycle/CYCLE-18';
const focusBP = () => (model && model.focusBP) || 'cycle/CYCLE-18/BLP-004';
const blockedBP = () => (model && model.blockedBP) || 'cycle/CYCLE-15/BLP-015';

export const ico = (d) => icon(d.icon || defs[d.type] || 'file');
const unique2 = unique;
export const attention = () => [blockedBP()];

export function status(id) {
  const d = D[id];
  if (UI.demoStatus[id]) return ['ok', UI.demoStatus[id] === 'approve' ? 'Aprobación simulada' : 'Devuelta en demo'];
  if (d.status === 'bad') return ['bad', 'Bloqueado'];
  if (d.status === 'warn') return ['warn', d.statusText || 'Atención'];
  if (d.status === 'ok') return ['ok', d.statusText || 'Registrado'];
  return ['', d.rawState || d.statusText || 'Referencia'];
}

export const badge = (id) => {
  const [cls, text] = status(id);
  return `<span class="status ${cls}">${esc(text)}</span>`;
};
export const goBtn = (id, label, cls = 'textbtn') =>
  `<button class="${cls}" data-go="${id}">${esc(label)} ${icon('arrow')}</button>`;
export const item = (id, meta = true) => {
  const d = D[id];
  return `<button class="item" data-go="${id}" title="${esc(d.name)} — ${esc(d.sub || labels[d.type])}">${ico(d)}<span class="copy"><b>${esc(d.name)}</b>${meta ? `<small>${esc(d.sub || labels[d.type])}</small>` : ''}</span>${icon('chev')}</button>`;
};
export const btn = (act, label, cls = 'secondary', extra = '') =>
  `<button class="${cls}" data-act="${act}" ${extra}>${label}</button>`;

export function intro(title, sub, eyebrow, actions = '') {
  return `<div class="intro"><div><p class="eyebrow">${esc(eyebrow)}</p><h1>${esc(title)}</h1><p class="muted">${esc(sub)}</p></div>${actions ? `<div class="actionrow">${actions}</div>` : ''}</div>`;
}
function metric(value, label, dest, src, note = '', tone = '') {
  return `<button class="metric ${tone}" data-go="${dest}" title="${esc(src)} · ${dateLabel}"><span class="metricnum">${esc(value)}</span><b>${esc(label)}</b><small>${esc(note || src)}</small><span class="metricarrow" aria-hidden="true">↗</span></button>`;
}
function metrics(...a) {
  return `<div class="metricgrid">${a.join('')}</div>`;
}
function note(title, body, dest) {
  return `<div class="notice"><span class="noticeicon" aria-hidden="true">${icon('alert')}</span><div><b>${esc(title)}</b><p>${esc(body)}</p></div>${dest ? goBtn(dest, 'Inspeccionar', 'secondary') : ''}</div>`;
}
function section(title, body, action = '') {
  return `<section class="section"><div class="sectionhead"><h2>${esc(title)}</h2>${action}</div>${body}</section>`;
}
function bars(data, total, unknown = false) {
  const colors = {
    done: 'var(--green)', closed: 'var(--green)', ready: '#568eaa', in_progress: '#3f9f91',
    draft: '#a0a7ae', open: '#448dba', blocked: 'var(--red)', cancelled: '#8c6a9f', unknown: '#d39a43'
  };
  const sum = Object.values(data).reduce((acc, v) => acc + v, 0);
  return `<div class="dist"><div class="distbar" role="img" aria-label="${esc(Object.entries(data).map(([k, v]) => `${k}: ${v}`).join(', '))}">${Object.entries(data).map(([k, v]) => `<i style="flex:${v};background:${colors[k] || '#a0a7ae'}" title="${k}: ${v}"></i>`).join('')}${unknown && total !== sum ? `<i style="flex:${Math.abs(total - sum)};background:repeating-linear-gradient(135deg,#d39a43 0 3px,transparent 3px 6px)" title="Diferencia aritmética: ${Math.abs(total - sum)}"></i>` : ''}</div><div class="distlegend">${Object.entries(data).map(([k, v]) => `<span><i style="background:${colors[k] || '#a0a7ae'}"></i>${esc(k)} <b>${v}</b></span>`).join('')}${unknown && total !== sum ? `<span><i style="background:#d39a43"></i>Diferencia <b>${total - sum}</b></span>` : ''}</div><p class="small muted">${sum} conteos reportados / ${total} total${unknown ? ' · fuentes mixtas; reconciliación pendiente. No es una distribución confirmada.' : ''}</p></div>`;
}
function projectRows(ids = rootProjects) {
  return `<div class="projecttable"><div class="prow phead"><span>Proyecto / alcance</span><span>Ciclos</span><span>Agentes</span><span>Registro</span></div>${ids.map((id) => {
    const d = D[id];
    const facts = d.facts || {};
    const child = d.children.filter((x) => D[x] && D[x].type === 'project');
    return `<div class="prow"><button data-go="${id}" class="projname" title="${esc(d.name)}">${ico(d)}<span><b>${esc(d.name)}</b><small>${esc(d.facts?.present === false ? 'Ausente del filesystem' : child.length ? `${child.length} subproyectos` : 'Proyecto gobernado reportado')}</small></span>${icon('chev')}</button><span>${facts.cycles ?? '—'}</span><span>${facts.agents ?? '—'}</span><span class="small muted">${esc(d.statusText || 'Sin cruce')}</span></div>${child.map((x) => `<div class="prow subrow"><button data-go="${x}" class="projname" title="${esc(D[x].name)}"><span class="branchmark">↳</span><span><b>${esc(D[x].name)}</b><small>.arqux/ propio</small></span>${icon('chev')}</button><span>—</span><span>—</span><span class="small muted">${esc(D[x].statusText || 'Anidado')}</span></div>`).join('')}`;
  }).join('')}</div>`;
}
function inventory(id, arr, options = {}) {
  const q = state().query || '';
  const f = state().rowFilter || 'all';
  let page = state().page || 0;
  const filtered = arr.filter((x) => D[x]
    && (!q || [D[x].name, D[x].id, D[x].sub].join(' ').toLowerCase().includes(q.toLowerCase()))
    && (f === 'all' || D[x].rawState === f || (f === 'known' && !D[x].synthetic) || (f === 'sample' && D[x].synthetic)));
  const size = 20;
  const pages = Math.max(1, Math.ceil(filtered.length / size));
  page = Math.min(page, pages - 1);
  return `<div class="inventory"><div class="inventorytools"><input id="rowQuery" class="searchinput" placeholder="Filtrar esta colección…" aria-label="Filtrar colección" value="${esc(q)}"><select id="rowFilter" aria-label="Estado o procedencia"><option value="all" ${f === 'all' ? 'selected' : ''}>Todos</option>${(options.states || ['known', 'sample']).map((x) => `<option value="${x}" ${x === f ? 'selected' : ''}>${x === 'known' ? 'Referencias documentadas' : x === 'sample' ? 'Filas ilustrativas' : esc(x)}</option>`).join('')}</select><span class="small muted">${filtered.length} / ${arr.length}</span></div><div id="inventoryrows">${filtered.slice(page * size, (page + 1) * size).map((x) => `<div class="invrow">${item(x)}<span class="small ${D[x].synthetic ? 'muted' : 'provenance'}">${D[x].synthetic ? 'Muestra' : 'Documento'}</span></div>`).join('') || '<p class="empty">Sin coincidencias.</p>'}</div><div class="pager"><button class="secondary" data-page="${page - 1}" ${page === 0 ? 'disabled' : ''}>← Anterior</button><span class="small muted">${page + 1} / ${pages}</span><button class="secondary" data-page="${page + 1}" ${page >= pages - 1 ? 'disabled' : ''}>Siguiente →</button></div></div>`;
}

export function graph(id) {
  const d = D[id];
  const layout = graphLayout(id);
  const edges = layout.edges.map((e) => `<path d="M${e.x1} ${e.y1} C${e.mx} ${e.y1} ${e.mx} ${e.y2} ${e.x2} ${e.y2}" fill="none" stroke="${e.dashed ? '#c89b54' : '#7caf9b'}" stroke-width="1.5" ${e.dashed ? 'stroke-dasharray="4 4"' : ''}/>`).join('');
  const nodes = layout.nodes.map((n) => {
    const a = D[n.id];
    return `<button class="gn ${n.root ? 'root' : ''}" data-${n.root ? 'preview' : 'go'}="${n.id}" style="left:${n.x}px;top:${n.y}px;width:194px" title="${esc(a.name)}">${ico(a)}<span style="min-width:0"><b>${esc(a.name)}</b><small>${esc(labels[a.type])}</small></span></button>`;
  }).join('');
  return `<div class="graph"><div class="graphhead"><div><b>Relaciones de ${esc(d.name)}</b><div class="small muted">Elige cualquier entidad para continuar explorando.</div></div>${btn('preview', 'Vista rápida', 'secondary', `data-id="${id}"`)}</div><div class="graphscroll"><div class="graphworld" style="width:${layout.W}px;height:${layout.H}px"><svg class="edges" width="${layout.W}" height="${layout.H}" aria-hidden="true">${edges}</svg><span class="glabel" style="left:16px;top:10px">Contenedores</span><span class="glabel" style="left:243px;top:10px">Entidad actual</span><span class="glabel" style="left:470px;top:10px">Contenido y vínculos</span>${nodes}</div></div><div class="graphhead small muted">Línea continua: pertenencia · Discontinua: relación contextual · ${layout.shownRight} de ${layout.totalRight} vínculos visibles ${layout.totalRight > layout.shownRight ? '· Consulta la colección en Resumen para recorrer todos' : ''}</div></div>`;
}

/* Read the active dataset at render time (snapshot or live) — not at import. */
const a = () => currentData.arqUX;
const w = () => currentData.workspace;

export function home() {
  return intro('Tu espacio de trabajo', 'Gobierna lo importante. Comprende el contexto y la fiabilidad de los datos.', 'Vista general',
    btn('view-graph', 'Explorar relaciones', 'secondary') + goBtn('allProjects', 'Ver proyectos', 'secondary'))
    + `<div class="snapshotline"><span class="dot" aria-hidden="true"></span>Snapshot documental · ${dateLabel} · Sin conexión a MCP <span>Datos agregados observados / registros de muestra identificados</span></div>`
    + metrics(
      metric(String(w().registered_projects), 'Proyectos listados', 'allProjects', 'workspace.status', `${w().meta_brain_projects} en meta-brain · ${w().governed_roots} raíces`, 'caution'),
      metric(String(currentData.intervention.blocked_blps), 'Bloqueo conocido', 'attentionRoot', 'blueprint.list', 'ARQUX · HUMAN desconocido', 'caution'),
      metric(`${w().health.pass} / ${w().health.pass + w().health.warn + w().health.fail}`, 'Controles pass', 'health', 'workspace.status', `${w().health.warn} warn · ${w().health.fail} fail`),
      metric(String(w().identities), 'Identidades vigentes', 'ident', 'identity.get', 'Workspace · no equivale a agentes'))
    + section('Tu atención, primero',
      `<div class="focuscard"><div><p class="eyebrow">Bloqueo documentado · ARQUX</p><h2>BLP-015 requiere diagnóstico</h2><p class="muted small">El estado blocked está confirmado; la causa y la necesidad de criterio humano todavía no.</p></div>${goBtn(blockedBP(), 'Inspeccionar bloqueo', 'primary')}</div>`
      + note('Hay datos que no reconcilian', 'El inventario y el foco de trabajo presentan discrepancias. La vista conserva ambas fuentes.', 'reconcile'),
      goBtn('attentionRoot', 'Abrir bandeja'))
    + section('Proyectos · actividad conocida', projectRows(['arq', 'man', 'codec']), goBtn('allProjects', 'Ver inventario completo'))
    + section('ARQUX · señales del proyecto',
      metrics(
        metric(`${a().cycles_closed} / ${a().cycles}`, 'Ciclos cerrados', 'cycles', 'cycle.list', `${a().cycles_open} abierto`),
        metric(String(a().blps.total), 'Blueprints', 'allBlueprints', 'workspace.status', 'Desglose parcial', 'caution'),
        metric(`${a().tasks.done} / ${a().tasks.total}`, 'Tareas done', 'allTasks', 'task.list', `${a().tasks.open} open · ${a().tasks.draft} draft`),
        metric(String(a().events), 'Eventos', 'events', 'brain PULSE', 'Sin detalle individual'))
      + `<div class="grid2 gap"><div class="tile"><h3>Blueprints · estados reportados</h3>${bars(blpStates(), a().blps.total, true)}${goBtn('allBlueprints', 'Inspeccionar distribución')}</div><div class="tile"><h3>Tareas · estados reportados</h3>${bars(taskStates(), a().tasks.total)}${goBtn('allTasks', 'Explorar tareas')}</div></div>`,
      goBtn('arq', 'Abrir ARQUX'))
    + section('Contexto y continuidad',
      `<div class="grid2"><div class="tile"><h3>Foco actual</h3>${item(currentCycle())}${item(focusBP())}${note('Brain desactualizado', 'CYCLE-17 / BLP-003 no coincide con el foco de los handlers.', 'arqdrift')}</div><div class="tile"><h3>Conocimiento y sesiones</h3>${item('lessons')}${item('skills')}${item(`loop:${currentData.knowledge.loops[0]?.name || 'higiene_memoria'}`)}${item('session')}</div></div>`);
}

function blpStates() {
  return { done: a().blps.done, ready: a().blps.ready, in_progress: a().blps.in_progress, draft: a().blps.draft, blocked: a().blps.blocked, cancelled: a().blps.cancelled };
}
function taskStates() {
  return { done: a().tasks.done, open: a().tasks.open, draft: a().tasks.draft, blocked: a().tasks.blocked };
}

export function collection(id) {
  if (id === 'allProjects') {
    return intro('Proyectos', 'Inventario jerárquico y correspondencia entre fuentes.', 'Espacio personal')
      + metrics(
        metric(String(w().registered_projects), 'Listados', 'reconcile', 'workspace.status'),
        metric(String(w().meta_brain_projects), 'Reportados', 'reconcile', 'meta-brain $1'),
        metric(String(w().governed_roots), 'Detectados', 'reconcile', 'inventario .arqux/', 'Mención en decisiones abiertas'))
      + note('Correspondencia individual no disponible', `${D.allProjects.children.length} filas con ${rootProjects.length} raíces conocidas. No equivalen a un registro reconciliado.`, 'reconcile')
      + section('Inventario de proyectos', projectRows());
  }
  if (id === 'attentionRoot') {
    return intro('Mi intervención', 'Separar bloqueos observados de decisiones humanas autorizadas.', 'Espacio personal')
      + metrics(
        metric(String(currentData.intervention.blocked_blps), 'Blueprint bloqueado', blockedBP(), 'blueprint.list'),
        metric(String(currentData.intervention.human_gates), 'Gates HUMAN', 'policies', 'No suministrado'),
        metric(String(a().issues_open), 'Issues en ARQUX', 'issues', 'issue.list', 'No es una bandeja de decisiones'))
      + section('Bloqueos confirmados', item(blockedBP()))
      + section('Calidad y consistencia', item('arqdrift') + item('reconcile') + item('health') + item('drift:D-08'))
      + section('Decisión simulada — sin autoridad real',
        `<div class="review"><p class="small muted">Esta bandeja muestra cómo se registraría un criterio humano. En C1-A la decisión es volátil y jamás escribe en ArqUX.</p><textarea id="reason" placeholder="Motivo de tu decisión (obligatorio para la simulación)" rows="3" aria-label="Motivo de la decisión">${esc(UI.drafts[id] || '')}</textarea><div class="actionrow"><button class="primary" data-act="decision" data-choice="approve">Aprobar (simulado)</button><button class="secondary" data-act="decision" data-choice="return">Devolver (simulado)</button></div></div>`)
      + note('Sin acciones de escritura', 'No se conocen el gate HUMAN, la causa ni la autorización efectiva. En esta versión se puede inspeccionar, no aprobar.');
  }
  if (id === 'ident') {
    return intro('Agentes', 'Identidades, actividad reportada y sesiones, sin confundir sus cardinalidades.', 'Espacio personal')
      + metrics(
        metric(String(w().identities), 'Identidades', 'ident', 'identity.get'),
        metric(String(a().agents), 'Agentes activos', 'arq', 'project.status', 'ARQUX'),
        metric(String(D.man?.facts?.agents ?? '—'), 'Agentes activos', 'man', 'project.status', 'Manhattan'),
        metric(String(D.codec?.facts?.agents ?? '—'), 'Agentes activos', 'codec', 'project.status', 'CODEC-CORTEX'))
      + section('Identidades vigentes', D.ident.children.filter((x) => x !== 'session' && x !== 'id:hermes').map((x) => item(x)).join(''))
      + section('Sesión y provenance histórica', item('session') + item('id:hermes'));
  }
  if (id === 'knowledge') {
    return intro('Conocimiento', 'Aprendizaje contextual, procedimientos y loops de ARQUX.', 'Espacio personal')
      + metrics(
        metric(String(a().lessons), 'Lecciones', 'lessons', 'project.lessons'),
        metric(String(a().skills), 'Skills', 'skills', 'skill.list'),
        metric(String(a().loops), 'Loop', `loop:${currentData.knowledge.loops[0]?.name || 'higiene_memoria'}`, 'loop.list'))
      + section('Explorar colecciones', D.knowledge.children.map((x) => item(x)).join(''))
      + note('Contenido no suministrado', 'Se conocen las cardinalidades y el nombre del loop, no las lecciones ni los skills individuales.');
  }
  if (id === 'trace') {
    return intro('Trazabilidad', 'Comprueba qué está documentado y qué no puede atribuirse.', 'Espacio personal')
      + metrics(
        metric(String(a().events), 'Eventos', 'events', 'brain PULSE'),
        metric(String(a().issues_open), 'Issues en ARQUX', 'issues', 'issue.list'),
        metric('—', 'Hashes comprobados', 'event:E_0142', 'No suministrado'))
      + section('Evidencia y actividad', item('events') + item('issues') + currentData.events.slice(0, 2).map((ev) => item(`event:${ev.id}`)).join(''))
      + note('No hay cronología individual', 'El documento no proporciona fechas, IDs o actores de cada evento. No se fabrican líneas de tiempo ni resultados de auditoría.');
  }
  if (id === 'gov') {
    return intro('Gobierno', 'Salud, autoridad y coherencia de las fuentes.', 'Espacio personal')
      + metrics(
        metric(String(w().health.pass), 'Pass', 'health', 'workspace.status'),
        metric(String(w().health.warn), 'Warn', 'health', 'workspace.status', 'Sin detalle', 'caution'),
        metric(String(w().health.fail), 'Fail', 'health', 'workspace.status'))
      + section('Controles y fuentes', D.gov.children.map((x) => item(x)).join('') + item('arqdrift'));
  }
  return null;
}

export function detail(id) {
  const d = D[id];
  const v = state().view;
  const star = UI.prefs.favorites.includes(id);
  const actions = btn('favorite', star ? '★ Favorito' : '☆ Guardar', 'secondary') + btn('new-tab', 'Abrir en pestaña', 'secondary', `data-id="${id}"`);
  const out = intro(d.name, d.sub || 'Detalle no suministrado', labels[d.type] || 'Entidad', actions)
    + `<div class="summary">${badge(id)}<span>${d.synthetic ? 'Fila ilustrativa · no registro real' : `Referencia documental · ${dateLabel}`}</span></div><div class="viewbar" role="navigation" aria-label="Perspectivas">${[['overview', 'Resumen'], ['graph', 'Relaciones'], ['source', 'Fuente y trazabilidad']].map(([x, s]) => `<button class="${v === x ? 'active' : ''}" data-view="${x}">${s}</button>`).join('')}</div>`;
  if (v === 'graph') return out + graph(id);
  if (v === 'source') {
    return out
      + section('Procedencia', `<div class="detailbox"><p>${d.synthetic ? 'Datos generados para probar volumen. No provienen de los handlers.' : 'Información transcrita del snapshot documental, no consultada en vivo.'}</p><div class="source">${esc(d.source || 'No suministrada')}</div><p class="small muted">Fecha del snapshot: ${dateLabel}. Timestamp individual: no suministrado.</p></div>`)
      + section('Relaciones disponibles', unique2([...parents(id), ...(d.links || [])]).map((x) => item(x)).join('') || '<p class="empty">Sin relaciones documentadas.</p>');
  }
  if (id === 'arq') {
    return out + metrics(
      metric(`${a().cycles_closed} / ${a().cycles}`, 'Ciclos cerrados', 'cycles', 'cycle.list'),
      metric(String(a().blps.total), 'Blueprints', 'allBlueprints', 'workspace.status', 'Desglose parcial', 'caution'),
      metric(`${a().tasks.done} / ${a().tasks.total}`, 'Tareas done', 'allTasks', 'task.list'),
      metric(String(a().agents), 'Agentes activos', 'ident', 'project.status'),
      metric(String(a().events), 'Eventos', 'events', 'brain PULSE'),
      metric(String(a().lessons), 'Lecciones', 'lessons', 'project.lessons'),
      metric(String(a().issues_open), 'Issues abiertos', 'issues', 'issue.list'),
      metric(`${a().skills} / ${a().loops}`, 'Skills / loops', 'knowledge', 'skill.list / loop.list'))
      + section('Foco actual', item(currentCycle()) + item(focusBP()) + note('Foco y métricas divergentes', 'El brain no reemplaza los estados observados por los handlers.', 'arqdrift'))
      + section('Evolución del trabajo', `<div class="grid2"><div class="tile"><h3>Blueprints</h3>${bars(blpStates(), a().blps.total, true)}${goBtn('allBlueprints', 'Todos los blueprints')}</div><div class="tile"><h3>Tareas</h3>${bars(taskStates(), a().tasks.total)}${goBtn('allTasks', 'Todas las tareas')}</div></div>`)
      + section('Ciclos y contexto', D.arq.children.map((x) => item(x)).join('') + item('session'));
  }
  if (id === 'cycles') {
    return out + metrics(metric(String(a().cycles_closed), 'Cerrados', 'cycles', 'cycle.list'), metric(String(a().cycles_open), 'Abierto', currentCycle(), 'cycle.current'))
      + section('Ciclos', inventory(id, idsFor.cycles));
  }
  if (id === 'allBlueprints') {
    const sum = Object.values(blpStates()).reduce((x, y) => x + y, 0);
    return out + section('Estados reportados', bars(blpStates(), a().blps.total, true))
      + note('Desglose parcial', `Los estados reportados suman ${sum} frente a ${a().blps.total} totales (drift D-04). No calcular un porcentaje de avance.`)
      + section('Inventario ilustrativo a escala', inventory(id, idsFor.blueprints, { states: ['done', 'ready', 'in_progress', 'draft', 'blocked', 'cancelled', 'known', 'sample'] }));
  }
  if (id === 'allTasks') {
    return out + section('Estados reportados', bars(taskStates(), a().tasks.total))
      + note('Identificadores compuestos', 'T-002 aparece en varios ciclos; sólo se conocen los estados individuales listados. Los demás no se asignan arbitrariamente.')
      + section('Inventario a escala', inventory(id, idsFor.tasks, { states: ['open', 'done', 'draft', 'unknown', 'known', 'sample'] }));
  }
  if (['events', 'lessons', 'skills', 'issues'].includes(id)) {
    return out + note('Volumen documentado, contenido no disponible', 'Las filas son marcadores de escala, no registros ni evidencia real. No se atribuyen fechas, resultados o contenidos.')
      + section('Colección', inventory(id, d.children));
  }
  if (id === 'reconcile') {
    return out + metrics(
      metric(String(w().registered_projects), 'Handler', 'allProjects', 'workspace.status'),
      metric(String(w().meta_brain_projects), 'Meta-brain', 'allProjects', 'meta-brain $1'),
      metric(String(w().governed_roots), 'Directorios', 'allProjects', 'Mención en decisión abierta'))
      + note('No reconciliado', 'No se conocen los conjuntos individuales. Estado de registro y pertenencia: desconocido por proyecto.')
      + section('Fuentes', `<div class="detailbox"><p><b>workspace.status:</b> ${w().registered_projects} listados.</p><p><b>meta-brain $1:</b> ${w().meta_brain_projects} proyectos. $10: ≥18 dominios + identidades.</p><p><b>Inventario .arqux/:</b> ${w().governed_roots} raíces detectadas (${w().nested_projects} anidadas, ${w().sandbox_roots} sandbox).</p></div>`);
  }
  if (id === 'arqdrift') {
    return out + section('Comparación de fuentes',
      `<div class="compare"><div class="tile"><h3>Handlers · estado observado</h3><p>CYCLE-18 / BLP-004 draft</p><p>${a().blps.done} blueprints done · ${a().tasks.done} tareas done · ${a().cycles_closed} ciclos cerrados</p>${item(currentCycle())}${item(focusBP())}</div><div class="tile"><h3>Brain · advisor desactualizado</h3><p>CYCLE-17 / BLP-003</p><p>blueprints_done=1 · tasks_done=1 · cycles_closed=1 · tasks_active=1</p><p class="small muted">Fecha de actualización individual: desconocida</p></div></div>`)
      + note('Cierre inconsistente', 'CYCLE-02 closed con T-002 open.', 'cycle/CYCLE-02');
  }
  if (id === 'session') {
    return out + metrics(
      metric(currentData.sessions[0].state, 'Estado', 'session', 'session.status'),
      metric(`${currentData.sessions[0].elapsed_seconds} s`, 'Ventana elapsed', 'session', 'session.status'),
      metric('—', 'Tiempo total', 'session', 'total_seconds = null'))
      + note('No es tiempo productivo', 'Una sesión abierta no permite calcular el tiempo total de trabajo.');
  }
  if (id === 'health') {
    return out + metrics(
      metric(String(w().health.pass), 'Pass', 'health', 'workspace.status'),
      metric(String(w().health.warn), 'Warn', 'health', 'workspace.status'),
      metric(String(w().health.fail), 'Fail', 'health', 'workspace.status'))
      + section('Controles', d.children.map((x) => item(x)).join(''))
      + note('Detalle no suministrado', 'Las causas y timestamps deben obtenerse del handler correspondiente.');
  }
  if (d.type === 'project') {
    const sub = d.children.filter((x) => D[x] && D[x].type === 'project');
    const facts = d.facts || {};
    return out
      + (facts.cycles ? metrics(
        metric(String(facts.cycles), 'Ciclos', id, 'project.status', `${facts.cycles_open} abierto`),
        metric(String(facts.blps?.total ?? '—'), 'Blueprints', id, 'project.status'),
        metric(String(facts.tasks?.total ?? '—'), 'Tareas', id, 'project.status'),
        metric(String(facts.issues_open ?? '—'), 'Issues abiertos', 'issues', 'issue.list', facts.issues_open ? 'Requieren revisión' : '', facts.issues_open ? 'caution' : '')) : '')
      + (sub.length ? section('Subproyectos', projectRows([id])) : '')
      + note('Detalle parcial', facts.present === false ? 'Registrado pero ausente del filesystem. No se ha verificado contenido.' : 'No se suministraron ciclos ni registros individuales de este proyecto.');
  }
  if (d.type === 'cycle') {
    return out
      + (id === 'cycle/CYCLE-02' ? note('Cierre inconsistente', 'Ciclo closed con una tarea open.', 'cycle/CYCLE-02/T-002') : '')
      + section('Contrato de cierre', `<div class="detailbox"><dl class="fields"><dt>Manifest</dt><dd>No suministrado</dd><dt>Gates</dt><dd>No suministrados</dd><dt>Condiciones de cierre</dt><dd>No suministradas</dd><dt>Sello</dt><dd>No suministrado</dd></dl></div>`)
      + section('Entidades documentadas', d.children.map((x) => item(x)).join('') || '<p class="empty">No hay relaciones individuales suministradas.</p>');
  }
  if (d.type === 'blueprint' || d.type === 'task') {
    return out
      + section(d.type === 'blueprint' ? 'Contrato y verificación' : 'Objetivo y ejecución',
        `<div class="detailbox"><p>${esc(d.desc || 'No se suministró el contenido individual.')}</p><dl class="fields">${(d.type === 'blueprint' ? ['Contrato', 'Criterios de aceptación', 'Riesgos', 'Gates', 'Evidencia'] : ['Objetivo', 'Procedimiento', 'Criterios', 'Evidencia', 'Sesión']).map((s) => `<dt>${s}</dt><dd>No suministrado</dd>`).join('')}</dl></div>`)
      + (id === blockedBP() ? note('No asumir autorización', 'El bloqueo está reportado, pero no se conoce la causa ni el gate HUMAN requerido.') : '')
      + section('Identificador', `<div class="source">${esc(d.synthetic ? `Identificador de fixture: ${id}` : id.replace(/^cycle\//, 'ARQUX/'))}</div>`);
  }
  return out + section('Detalle', `<div class="detailbox"><p>${esc(d.desc || 'No se suministró contenido individual.')}</p><div class="source">${esc(d.source || 'Fuente individual no suministrada')}</div></div>`)
    + (d.children.length ? section('Contenido', inventory(id, d.children)) : '');
}

export function previewHtml(previewId) {
  const d = D[previewId];
  return `<div class="inshead"><span class="eyebrow">Vista rápida</span>${btn('close-preview', '×', 'iconbtn', 'aria-label="Cerrar vista rápida"')}</div>${ico(d)}<h2>${esc(d.name)}</h2>${badge(previewId)}<div class="section"><p>${esc(d.desc || d.sub || 'Detalle no suministrado')}</p></div><div class="section actionrow">${goBtn(d.id, 'Abrir entidad', 'primary')}${btn('new-tab', 'Nueva pestaña', 'secondary', `data-id="${d.id}"`)}</div><div class="section"><h3>Conexiones</h3>${unique2([...parents(d.id), ...d.children, ...related(d.id)]).slice(0, 12).map((x) => item(x)).join('') || '<p>Sin conexiones adicionales.</p>'}</div>${d.source ? `<div class="section"><h3>Fuente indicada en documento</h3><code>${esc(d.source)}</code></div>` : ''}`;
}

export function workspaceMap() {
  return intro('Mapa del workspace', 'Explora el espacio compartido y sus relaciones.', 'Vista general', btn('home-overview', 'Volver al inicio', 'secondary')) + graph('w');
}
