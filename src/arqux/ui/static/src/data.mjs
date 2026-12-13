/* Entity dictionary built from SNAPSHOT/snapshot.json (real shape).
 * Pattern ported from ArqUX_UX_Prototype_v4: every entity is honest about
 * provenance — 'Documento' rows come from the snapshot; 'Muestra' rows are
 * explicit volume fixtures and never pose as real records.
 */
import { snapshot } from './snapshot.mjs';

export const D = {};
export const canonical = {};
export const rootProjects = [];
export const projects = [];
export const idsFor = { cycles: [], blueprints: [], tasks: [], events: [], lessons: [], skills: [] };

/* C1-B: the dataset the UI renders. Starts as the baked snapshot; serve-ui
 * replaces it with a live aggregate via buildData(live). Views read
 * currentData so they always show the active source. */
export let currentData = snapshot;
export let model = null;

function resetData() {
  for (const k of Object.keys(D)) delete D[k];
  for (const k of Object.keys(canonical)) delete canonical[k];
  rootProjects.length = 0;
  projects.length = 0;
  for (const k of Object.keys(idsFor)) idsFor[k].length = 0;
}

export const defs = {
  workspace: 'home', project: 'projects', cycle: 'cycle', blueprint: 'file',
  task: 'task', phase: 'target', evidence: 'check', lesson: 'brain',
  identity: 'user', group: 'layers', policy: 'shield', event: 'clock',
  issue: 'alert', decision: 'target', criterion: 'check', skill: 'branch',
  session: 'clock', loop: 'cycle', health: 'shield', drift: 'alert'
};
export const labels = {
  workspace: 'Espacio de trabajo', project: 'Proyecto', cycle: 'Ciclo',
  blueprint: 'Blueprint', task: 'Tarea', phase: 'Perspectiva de trabajo',
  evidence: 'Evidencia', lesson: 'Lección', identity: 'Identidad',
  group: 'Colección', policy: 'Política', event: 'Evento', issue: 'Incidencia',
  decision: 'Decisión', criterion: 'Criterio', skill: 'Skill', session: 'Sesión',
  loop: 'Loop', health: 'Control de salud', drift: 'Deriva observada'
};

const ALIASES = { ARQUX: 'arq', Manhattan: 'man', 'CODEC-CORTEX': 'codec', BEX: 'bex', DEX: 'dex', NEX: 'nex' };
const slug = (id) => ALIASES[id] || `p_${String(id).replace(/[^a-z0-9]+/gi, '_').replace(/^_+|_+$/g, '').toLowerCase()}`;
const cycleId = (id) => `cycle/${id}`;
const blpId = (cycle, id) => `${cycleId(cycle)}/${id}`;
const taskId = (cycle, id) => `${cycleId(cycle)}/${id}`;
let dateLabel = '28 nov 2026';
const source = (handler) => `${handler} · snapshot ${dateLabel}`;

function add(id, name, type, sub, children = [], opts = {}) {
  D[id] = { id, name, type, sub, children, ...opts };
  return id;
}
function entity(id, name, type, sub, parent, opts = {}) {
  add(id, name, type, sub, [], opts);
  if (parent) { canonical[id] = parent; D[parent].children.push(id); }
  return id;
}

export function buildData(data = snapshot) {
  resetData();
  currentData = data;
  const w = data.workspace;
  const a = data.arqUX;
  const live = data.live === true;
  const gen = (data.generated_at || '').replace('T', ' ').slice(0, 16);
  dateLabel = live ? `${gen} UTC` : dateLabel;

  entity('w', w.name, 'workspace',
    live ? `En vivo · ${gen} UTC` : 'Snapshot congelado · 28 nov 2026', null,
    { source: source('workspace.status / meta-brain.cortex') });
  entity('allProjects', 'Proyectos', 'group', 'Inventario y reconciliación', 'w', { icon: 'projects' });
  entity('attentionRoot', 'Mi intervención', 'group', 'Bloqueos y criterios HUMAN', 'w', { icon: 'inbox' });
  entity('ident', 'Agentes', 'group', 'Identidades y sesiones', 'w', { icon: 'users' });
  entity('knowledge', 'Conocimiento', 'group', 'Lecciones, skills y loops', 'w', { icon: 'brain' });
  entity('trace', 'Trazabilidad', 'group', 'Eventos, evidencia e incidencias', 'w', { icon: 'link' });
  entity('gov', 'Gobierno', 'group', 'Salud, registro y políticas', 'w', { icon: 'shield' });

  for (const p of data.projects) {
    const eid = slug(p.id);
    const missing = !p.present;
    entity(eid, p.name, 'project',
      missing ? 'Ausente del filesystem · registro sin verificar'
        : p.cycles ? `${p.cycles} ciclos · ${p.cycles_open} abierto${p.sandbox ? ' · sandbox' : ''}` : 'Detalle no suministrado',
      p.parent ? slug(p.parent) : 'allProjects', {
        source: source('workspace.status / project.status'),
        status: missing ? 'bad' : p.sandbox || p.issues_open ? 'warn' : 'ok',
        statusText: missing ? 'Ausente' : p.sandbox ? 'Sandbox' : p.issues_open ? `${p.issues_open} issues` : 'Registrado',
        facts: p,
        rawState: missing ? 'missing' : p.sandbox ? 'sandbox' : p.nested ? 'nested' : 'registered'
      });
    projects.push(eid);
    if (!p.parent) rootProjects.push(eid);
  }

  entity('reconcile', 'Reconciliación del registro', 'health',
    `${w.registered_projects} / ${w.meta_brain_projects} / ${w.governed_roots} · fuentes distintas`, 'gov', {
      status: 'warn', statusText: 'Discrepancia',
      source: source('workspace.status / meta-brain $1 / inventario .arqux/'),
      desc: 'No se conoce la correspondencia individual entre los tres conjuntos. No inferir qué proyectos faltan ni qué registros sobran.'
    });
  entity('health', 'Salud del workspace', 'health',
    `${w.health.pass} pass · ${w.health.fail} fail · ${w.health.warn} warn`, 'gov', {
      status: w.health.fail ? 'bad' : 'warn', statusText: `${w.health.warn} advertencias`,
      source: source('workspace.status'),
      desc: 'Controles individuales listados desde governance.health.'
    });
  for (const ctl of data.governance.health) {
    entity(`ctl:${ctl.name}`, ctl.name, 'health', `Resultado ${ctl.status}`, 'health', {
      status: ctl.status === 'pass' ? 'ok' : 'warn', statusText: ctl.status,
      source: source('governance.health'), desc: 'Control de salud reportado por el snapshot.'
    });
  }
  entity('policies', 'Políticas y permisos', 'group', data.governance.policies, 'gov', {
    source: '.arqux/ · referencia del modelo',
    desc: 'Los contratos efectivos y gates requieren lectura de los handlers correspondientes.'
  });
  for (const drift of data.drift) {
    entity(`drift:${drift.id}`, `${drift.id} · ${drift.kind}`, 'drift', drift.detail, 'gov', {
      status: 'warn', statusText: 'Deriva', source: source('DERIVA.md / handlers'), desc: drift.detail
    });
  }

  entity('cycles', 'Ciclos de ARQUX', 'group', `${a.cycles} ciclos`, 'arq', { icon: 'cycle', source: source('cycle.list') });
  entity('allBlueprints', 'Blueprints de ARQUX', 'group', `${a.blps.total} reportados · desglose parcial`, 'arq',
    { icon: 'file', source: source('workspace.status / blueprint.list') });
  entity('allTasks', 'Tareas de ARQUX', 'group', `${a.tasks.total} tareas`, 'arq',
    { icon: 'task', source: source('task.list') });
  entity('arqdrift', 'Consistencia de ARQUX', 'health', 'Foco y métricas desactualizados', 'arq', {
    status: 'warn', statusText: 'Deriva', source: source('brain.cortex / handlers'),
    desc: 'Brain focus CYCLE-17 / BLP-003 frente a CYCLE-18 / BLP-004 draft en handlers.'
  });
  entity('lessons', 'Lecciones de ARQUX', 'group', `${a.lessons} lecciones contextuales`, 'knowledge',
    { source: source('project.lessons') });
  entity('skills', 'Skills de ARQUX', 'group', `${a.skills} skills`, 'knowledge', { source: source('skill.list') });
  entity('events', 'Eventos de ARQUX', 'group', `${a.events} eventos · brain PULSE`, 'trace',
    { source: source('evidence.list / brain PULSE') });
  entity('issues', 'Incidencias abiertas', 'group', `${a.issues_open} en ARQUX · historial verificado`, 'trace', {
    source: source('issue.list'), desc: 'Se conocen conteos por proyecto, no los registros individuales.'
  });

  for (const c of data.cycles) {
    const eid = cycleId(c.id);
    const open = c.status === 'open' || c.id === 'CYCLE-18';
    const inconsistent = c.id === 'CYCLE-02';
    entity(eid, c.id, 'cycle',
      open ? 'open · foco actual' : inconsistent ? 'closed · tarea abierta' : `${c.status} · detalle ilustrativo`,
      'cycles', {
        status: inconsistent ? 'warn' : open ? '' : 'ok',
        statusText: open ? 'open' : c.status,
        source: source('cycle.list / cycle.cortex'),
        desc: inconsistent
          ? 'El documento reporta estado closed con T-002 open. No inferir cierre limpio.'
          : 'Manifest, gates y sello no suministrados.'
      });
    idsFor.cycles.push(eid);
  }
  /* Focus pointers: baked defaults for the static snapshot; live data
   * supplies its own via data.focus so nothing is hardcoded to a cycle. */
  const focus = data.focus || {};
  const focusCycleId = focus.cycle || 'CYCLE-18';
  const currentCycle = cycleId(focusCycleId);
  const focusBP = focus.focus_blp_cycle && focus.focus_blp
    ? blpId(focus.focus_blp_cycle, focus.focus_blp)
    : blpId('CYCLE-18', 'BLP-004');
  const blockedBP = focus.blocked_blp_cycle && focus.blocked_blp
    ? blpId(focus.blocked_blp_cycle, focus.blocked_blp)
    : blpId('CYCLE-15', 'BLP-015');

  const taskByCycle = {};
  for (const task of data.tasks) {
    const id = taskId(task.cycle, task.id);
    entity(id, `${task.cycle} / ${task.id}`, 'task', `${task.status} · ${task.assignee} · prioridad ${task.priority}`,
      cycleId(task.cycle), {
        rawState: task.status,
        status: task.status === 'done' ? 'ok' : task.status === 'open' ? 'warn' : '',
        statusText: task.status,
        source: source('task.list / task.read'),
        desc: `${task.cycle}/${task.id} · asignada a ${task.assignee} · prioridad ${task.priority}.`
      });
    idsFor.tasks.push(id);
    (taskByCycle[task.cycle] ||= []).push(id);
  }

  const blpByCycle = {};
  for (const blp of data.blps) {
    const eid = blpId(blp.cycle, blp.id);
    entity(eid, blp.id, 'blueprint', `${blp.status} · ${blp.tasks_done}/${blp.tasks_total} tareas · ${blp.title}`,
      blp.cycle ? cycleId(blp.cycle) : 'allBlueprints', {
        rawState: blp.status,
        status: blp.status === 'blocked' ? 'bad' : blp.status === 'done' ? 'ok' : blp.status === 'in_progress' ? 'warn' : '',
        statusText: blp.status === 'blocked' ? 'Bloqueado' : blp.status,
        title: blp.title,
        source: source('blueprint.read / blueprint.list'),
        desc: blp.id === 'BLP-015'
          ? 'Bloqueo observado en CYCLE-15. Causa y autoridad necesaria no suministradas. No se puede asumir que requiere aprobación humana.'
          : `${blp.title} · ${blp.tasks_done}/${blp.tasks_total} tareas completadas.`
      });
    canonical[`alias:${blp.id}`] = eid;
    idsFor.blueprints.push(eid);
    (blpByCycle[blp.cycle] ||= []).push(eid);
  }

  /* Volume fixtures: honestly marked, never presented as real records.
   * Reported states sum to 222 vs total 215 — the mismatch is drift D-04,
   * shown as such, not reconciled silently. */
  const realPerState = {};
  for (const blp of data.blps) realPerState[blp.status] = (realPerState[blp.status] || 0) + 1;
  for (const [st, n] of Object.entries({ done: a.blps.done, ready: a.blps.ready, in_progress: a.blps.in_progress, draft: a.blps.draft, blocked: a.blps.blocked, cancelled: a.blps.cancelled })) {
    for (let i = 1; i <= n - (realPerState[st] || 0); i++) {
      const id = `fixture/bp/${st}/${i}`;
      entity(id, `BLP muestra ${st} ${String(i).padStart(3, '0')}`, 'blueprint', `${st} · ejemplo`, 'allBlueprints', {
        rawState: st, synthetic: true, statusText: st, status: st === 'done' ? 'ok' : st === 'blocked' ? 'bad' : '',
        source: 'Fixture de volumen · no es un registro leído'
      });
      idsFor.blueprints.push(id);
    }
  }
  for (let i = 1; i <= a.tasks.total - data.tasks.length; i++) {
    const id = `fixture/task/${i}`;
    entity(id, `Tarea muestra ${String(i).padStart(3, '0')}`, 'task', 'Estado y ciclo no suministrados', 'allTasks', {
      synthetic: true, rawState: 'unknown', source: 'Fixture de volumen'
    });
    idsFor.tasks.push(id);
  }
  for (let i = 1; i <= a.events - data.events.length; i++) {
    const id = `fixture/event/${i}`;
    entity(id, `Evento muestra ${String(i).padStart(3, '0')}`, 'event', 'Actor, fecha y fuente individual no suministrados',
      'events', { synthetic: true, source: 'Fixture de volumen; no es evidencia real' });
    idsFor.events.push(id);
  }
  for (let i = 1; i <= a.lessons; i++) {
    const id = `fixture/lesson/${i}`;
    entity(id, `Lección muestra ${String(i).padStart(3, '0')}`, 'lesson', 'Contenido no suministrado', 'lessons', {
      synthetic: true, source: 'Fixture de volumen'
    });
    idsFor.lessons.push(id);
  }
  for (const skillName of data.knowledge.skills) {
    const sid = `skill:${skillName}`;
    entity(sid, skillName, 'skill', 'Skill vigente', 'skills', {
      source: source('skill.list'), desc: 'Contenido del skill no expandido en el snapshot.'
    });
    idsFor.skills.push(sid);
  }
  for (const loop of data.knowledge.loops) {
    entity(`loop:${loop.name}`, loop.name, 'loop', `${loop.state} · ${loop.recurrence}`, 'knowledge', {
      source: source('loop.list'), desc: 'Configuración y ejecuciones no suministradas.'
    });
  }
  for (const ev of data.events) {
    entity(`event:${ev.id}`, ev.id, 'event', `${ev.kind} · actor ${ev.actor}`, 'events', {
      status: ev.actor === 'anonymous' ? 'warn' : '', statusText: ev.actor === 'anonymous' ? 'Actor no registrado' : '',
      source: source('evidence.list'), desc: ev.detail
    });
  }
  for (const [project, count] of Object.entries(data.intervention.issues_open_by_project)) {
    entity(`issue:${project}`, `Issues de ${project}`, 'issue', `${count} abiertos · registros no suministrados`, 'issues', {
      status: 'warn', statusText: `${count} abiertos`, source: source('issue.list'),
      desc: 'El snapshot solo conoce la cardinalidad por proyecto.'
    });
  }

  const sess = data.sessions[0];
  entity('session', sess.id, 'session', `${sess.state} · total no disponible`, 'ident', {
    source: source('session.status / timelog.query'),
    desc: `elapsed = ${sess.elapsed_seconds} s representa una ventana abierta; total_seconds = null. No es tiempo productivo.`,
    facts: sess
  });
  for (const person of data.identities) {
    entity(`id:${person.id}`, person.name, 'identity', `${person.role} · vigente`, 'ident', {
      source: source('identity.get'), desc: `Rol ${person.role}; contrato individual no suministrado.`,
      rawState: person.status
    });
  }
  entity('id:hermes', 'hermes', 'identity', 'Gobernador histórico · no vigente', 'ident', {
    desc: 'Provenance histórica; no figura entre las identidades vigentes.', source: 'Modelo real · sección 3'
  });

  D.attentionRoot.links = [blockedBP, 'drift:L-01', 'drift:D-04', 'drift:D-08', 'arqdrift', 'reconcile'].filter((id) => D[id]);
  D.arq.links = ['ident', 'knowledge', 'trace', 'session'].filter((id) => D[id]);
  if (D.allBlueprints) D.allBlueprints.links = [focusBP, blockedBP].filter((id) => D[id]);
  if (D.allTasks) D.allTasks.links = idsFor.tasks.filter((id) => !D[id].synthetic);
  if (D[currentCycle]) D[currentCycle].links = [focusBP, 'arqdrift'].filter((id) => D[id]);
  if (D[cycleId('CYCLE-02')]) D[cycleId('CYCLE-02')].links = ['arqdrift', taskId('CYCLE-02', 'T-002')].filter((id) => D[id]);
  if (D.arqdrift) D.arqdrift.links = [currentCycle, focusBP, taskId('CYCLE-02', 'T-002')].filter((id) => D[id]);
  if (D.issues) D.issues.links = ['attentionRoot'];
  if (D.reconcile) D.reconcile.links = ['allProjects'];

  model = { D, canonical, projects, rootProjects, idsFor, currentCycle, focusBP, blockedBP, dateLabel };
  return model;
}

buildData(snapshot);

/* Reports still consume the project matrix (metrics/reconcile scripts). */
export function projectMatrix(data = snapshot) {
  return data.projects.map((p) => ({
    id: p.id,
    name: p.name,
    present: p.present,
    registered: p.registered,
    nested: p.nested,
    sandbox: p.sandbox,
    parent: p.parent,
    completeness: p.completeness || 'partial',
    cycles: p.cycles || 0,
    blps: p.blps,
    tasks: p.tasks,
    events: p.events,
    issues: p.issues_open,
    registry: !p.present ? 'missing' : p.sandbox ? 'sandbox' : p.nested ? 'nested' : p.registered ? 'registered' : 'unregistered'
  }));
}

export function totals(data = snapshot) {
  return {
    registered: data.workspace.registered_projects,
    openCycles: data.arqUX.cycles_open,
    blps: data.arqUX.blps,
    tasks: data.arqUX.tasks,
    events: data.arqUX.events,
    lessons: data.arqUX.lessons
  };
}
