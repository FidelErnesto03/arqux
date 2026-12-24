/* intervention-model — agrupación y orden de «Mi intervención» y casos (BLP-007 B).
 * Grupos: decisiones humanas explícitas (o «Decisiones sin fuente»), bloqueos
 * y anomalías de cierre, lecturas incompletas separadas. Orden: impacto
 * documentado desc → antigüedad → estable proyecto/ciclo/id. */

const GROUP_LABEL = {
  decisions: 'Decisiones humanas',
  blocks: 'Bloqueos y anomalías de cierre',
  incomplete: 'Lecturas incompletas'
}

export function sortWithinGroup(rows){
  const impact = r => Number.isFinite(r.impact) ? r.impact : -1
  const age = r => String(r.createdAt || r.ts || '')
  return [...rows].sort((a, b) =>
    impact(b) - impact(a) ||
    (age(a) && age(b) ? age(a).localeCompare(age(b)) : 0) ||
    String(a.project || '').localeCompare(String(b.project || '')) ||
    String(a.cycle || '').localeCompare(String(b.cycle || '')) ||
    String(a.id || '').localeCompare(String(b.id || '')))
}

export function groupIntervention({rows = [], decisionRequests = null} = {}){
  const out = {decisions: [], decisionsUnavailable: false, blocks: [], incomplete: [], groups: []}
  const decisionsAvailable = !!(decisionRequests && decisionRequests.available === true)
  for (const r of rows) {
    const type = r.type || 'block'
    if (type === 'decision') {
      if (decisionsAvailable) out.decisions.push(r)
      else out.decisionsUnavailable = true
    } else if (type === 'incomplete') out.incomplete.push(r)
    else out.blocks.push(r)
  }
  if (!decisionsAvailable) out.decisionsUnavailable = true
  out.decisions = sortWithinGroup(out.decisions)
  out.blocks = sortWithinGroup(out.blocks)
  out.incomplete = sortWithinGroup(out.incomplete)
  const add = (id, items, label) => { if (items.length || (id === 'decisions' && out.decisionsUnavailable)) out.groups.push({id, label, items, unavailable: id === 'decisions' && out.decisionsUnavailable}) }
  add('decisions', out.decisions, GROUP_LABEL.decisions)
  add('blocks', out.blocks, GROUP_LABEL.blocks)
  add('incomplete', out.incomplete, GROUP_LABEL.incomplete)
  return out
}

/* Caso → contexto verificable (proyecto, ciclo, id) y siguiente paso sugerido. */
export function caseContext(item){
  const project = item?.project || '', cycle = item?.cycle || '', id = item?.id || ''
  const nextMap = {
    block: 'Consultar contrato y abrir el criterio o tarea que lo bloquea.',
    'closing-anomaly': 'Revisar el requisito de cierre abierto en la ficha del ciclo.',
    decision: 'Atender la decisión humana documentada.',
    incomplete: 'Comprobar la lectura del proyecto afectado.'
  }
  return {
    project, cycle, id,
    label: [project, cycle, id].filter(Boolean).join(' › '),
    reason: item?.reason || item?.title || (item?.type === 'block' ? 'Bloqueo documentado' : 'Causa sin documentar'),
    nextStep: nextMap[item?.type] || 'Abrir el caso para revisar su estado.',
    evidenceAction: item?.go ? 'Abrir detalle' : 'Consultar contrato'
  }
}
