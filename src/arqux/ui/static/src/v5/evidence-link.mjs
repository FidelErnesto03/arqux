/* evidence-link — relación explícita única de evidencia (BLP-007 A · T07/T08/T09/T12).
 * Clave de entidad {project, cycle, kind, id}; un evento pertenece a una entidad
 * solo por campos estructurados (task + cycle + proyecto/ámbito). Una mención
 * textual en `detail` es SOLO coincidencia de búsqueda, nunca evidencia.
 * Distingue: 'linked' (vínculo explícito), 'none' (consulta completa sin vínculo),
 * 'partial' (cobertura incompleta) y 'error' (no se pudo consultar). */

export function entityKey({project, cycle, kind, id}){
  return `${project || ''}|${cycle || ''}|${kind || ''}|${id || ''}`
}

export function normalizeEvent(ev, defaultProject = ''){
  if (!ev || typeof ev !== 'object') return null
  const project = ev.project || ev.scope?.project || defaultProject
  return {
    id: ev.id, kind: ev.kind || 'event', actor: ev.actor || '', detail: ev.detail || '', ts: ev.ts || '',
    task: ev.task == null ? '' : String(ev.task),
    cycle: ev.cycle == null ? '' : String(ev.cycle),
    project, ses_ref: ev.ses_ref || '',
    source: ev.source || (ev.ses_ref ? 'session.pulse' : 'evidence.list'),
    scope: {project, cycle: ev.cycle == null ? '' : String(ev.cycle)}
  }
}

/* Vínculo explícito: mismo proyecto, misma tarea/entidad y mismo ciclo.
 * Si el evento no trae ciclo, no se considera vínculo explícito (cobertura parcial). */
export function isExplicitLink(ev, target, defaultProject = ''){
  if (!ev || !target) return false
  const e = normalizeEvent(ev, defaultProject)
  if (!e || !e.task || e.task !== String(target.id || '')) return false
  const p = target.project || defaultProject
  if (p && e.project && e.project !== p) return false
  if (!target.cycle && target.kind !== 'workspace') return false
  return !!e.cycle && e.cycle === String(target.cycle || '')
}

export function explicitEvidence(target, events = [], {sourceOk = true, sourceError = null, coverage = 'complete', defaultProject = ''} = {}){
  if (!sourceOk || sourceError) return {status: 'error', items: [], label: 'No se pudo consultar', error: sourceError, coverage}
  const list = Array.isArray(events) ? events : []
  const normalized = list.map(e => normalizeEvent(e, target?.project || defaultProject)).filter(Boolean)
  const items = normalized.filter(e => isExplicitLink(e, target, target?.project || defaultProject))
  if (coverage !== 'complete' || normalized.some(e => !e.cycle))
    return {status: 'partial', items, label: 'Cobertura parcial', coverage}
  if (!items.length) return {status: 'none', items: [], label: 'Sin evidencia vinculada', coverage}
  return {status: 'linked', items, label: 'Evidencia vinculada', coverage}
}

/* Mención textual: solo para búsqueda, nunca se mezcla con vínculos. */
export function textMentions(query, events = [], {defaultProject = ''} = {}){
  const q = String(query || '')
  if (!q) return []
  return (Array.isArray(events) ? events : []).map(e => normalizeEvent(e, defaultProject)).filter(Boolean)
    .filter(e => String(e.detail || '').includes(q)).map(e => ({...e, mention: true, relation: 'text-match'}))
}

/* Resolver referencia corta del servidor a la clave local completa (T12).
 * Busca por kind+id dentro del proyecto/ciclo; ambiguo o ausente → unresolved. */
export function resolveRef(ref, {project, cycle, entities = []} = {}){
  if (!ref) return {id: null, unresolved: true}
  const kind = String(ref.kind || '')
  const raw = String(ref.id || '')
  const list = Array.isArray(entities) ? entities : [...entities]
  const direct = list.filter(e => e && e.scope && e.scope.kind === kind && String(e.raw?.id || e.id) === raw &&
    (!project || e.scope.project === project) && (!cycle || !e.scope.cycle || e.scope.cycle === cycle))
  const byId = list.filter(e => e && e.id === raw && (!project || e.scope?.project === project))
  const cands = [...new Set([...direct, ...byId])]
  if (cands.length === 1) return {id: cands[0].id, unresolved: false}
  return {id: null, unresolved: true, reason: cands.length ? 'ambiguous' : 'not-found'}
}

export function resolveEdges(edges = [], {project, cycle, entities = []} = {}){
  const resolved = [], unresolved = []
  for (const e of edges) {
    const from = resolveRef(e.from, {project, cycle, entities})
    const to = resolveRef(e.to, {project, cycle, entities})
    if (from.id && to.id) resolved.push({...e, fromId: from.id, toId: to.id})
    else unresolved.push({...e, fromId: from.id, toId: to.id, missing: [from.unresolved && 'from', to.unresolved && 'to'].filter(Boolean)})
  }
  const total = edges.length
  return {resolved, unresolved, coverage: {resolved: resolved.length, total, partial: unresolved.length > 0}}
}
