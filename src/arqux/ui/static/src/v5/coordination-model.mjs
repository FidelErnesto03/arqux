/* coordination-model — agrupación, estado efectivo, paginación y mensajes
 * de Coordinación (BLP-007 B/P1 · T04/T05/T12/T14). */

export const COORD_PAGE = 40

export function pageSlice(list, limit = COORD_PAGE, totalKnown = null){
  const arr = Array.isArray(list) ? list : []
  const shown = arr.slice(0, limit)
  const total = Number.isFinite(totalKnown) ? totalKnown : (arr.length > limit ? arr.length : null)
  const hasMore = arr.length > shown.length || (Number.isFinite(totalKnown) && totalKnown > shown.length)
  const label = total == null
    ? `${shown.length} incluidos`
    : `${shown.length} de ${total}`
  return {shown, limit, total, hasMore, label}
}

export function groupSessions({assignments = [], runs = [], rooms = [], hosts = []} = {}) {
  const sessions = new Map()
  const ensure = id => { if (!sessions.has(id)) sessions.set(id, {session_id: id, assignments: [], runs: [], rooms: [], hosts: [], lastActivity: '', exceptions: []}); return sessions.get(id) }
  for (const a of assignments) ensure(a.session_id || a.assignment_id || 'sin-sesion').assignments.push(a)
  for (const r of rooms) ensure(r.session_id || r.room_id || 'sin-sesion').rooms.push(r)
  const byRoomHost = hosts.map(h => ({...h, _session: (rooms.find(r => r.room_id === h.room_id) || {}).session_id || ''}))
  for (const h of byRoomHost) ensure(h._session || h.room_id || 'sin-sesion').hosts.push(h)
  for (const r of runs) {
    const owner = ensure('__unassigned__')
    // un run se asocia por session_id si viene; si no, queda en su propio grupo
    const sid = r.session_id || ''
    if (sid) ensure(sid).runs.push(r)
    else { const g = ensure(r.run_id || 'run'); g.runs.push(r) }
    if (!owner.runs.length && !owner.assignments.length && !owner.rooms.length && !owner.hosts.length) sessions.delete('__unassigned__')
  }
  const out = [...sessions.values()].map(g => {
    const exceptions = []
    for (const r of g.runs) {
      const eff = r.effective_status || r.status || ''
      if (r.status && r.effective_status && r.status !== r.effective_status)
        exceptions.push({type: 'status-mismatch', run_id: r.run_id, registered: r.status, effective: eff})
      if (eff === 'stale' || eff === 'expired') exceptions.push({type: 'lease-stale', run_id: r.run_id, effective: eff})
    }
    g.exceptions = exceptions
    g.lastActivity = [...g.assignments.map(a => a.updated_at), ...g.runs.map(r => r.updated_at || r.lease_until), ...g.rooms.map(r => r.updated_at)]
      .filter(Boolean).sort().at(-1) || ''
    return g
  }).sort((a, b) => (b.exceptions.length - a.exceptions.length) || String(a.session_id).localeCompare(String(b.session_id)))
  return {sessions: out, withExceptions: out.filter(s => s.exceptions.length)}
}

export function messageRange(messages = [], limit = 40){
  const arr = Array.isArray(messages) ? messages : []
  const shown = arr.slice(-limit)
  const omitted = Math.max(0, arr.length - shown.length)
  const first = shown.length ? shown[0].seq ?? shown[0].id ?? 1 : null
  const last = shown.length ? shown[shown.length - 1].seq ?? shown[shown.length - 1].id ?? shown.length : null
  return {shown, omitted, older: omitted > 0, range: shown.length ? `${first}–${last}` : '', total: arr.length}
}
