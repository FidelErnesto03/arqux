/* freshness-control — estado de frescura separado (BLP-007 A · T01/T03).
 * Distingue solicitud activa, cambios pendientes, último éxito y error.
 * «Leyendo» SOLO con solicitud en curso; tras un error muestra el último
 * válido con hora; tras éxito con la misma revisión limpia la cola. */

export function createFreshnessTracker(revision = null){
  let s = {activeRequest: null, pendingChanges: 0, lastSuccess: null, lastError: null, revision}
  return {
    snapshot(){ return {...s} },
    beginRequest(id){ s.activeRequest = id },
    endRequest(id, {ok = false, data = null, error = null, revision = s.revision} = {}){
      if (s.activeRequest === id) s.activeRequest = null
      if (ok) {
        s.lastSuccess = {revision, at: Date.now(), data}
        s.lastError = null
        if (revision === s.revision) s.pendingChanges = 0
      } else {
        s.lastError = {error: String(error ?? 'error'), at: Date.now(), revision}
      }
      return this.snapshot()
    },
    markPending(n = 1){ s.pendingChanges += n },
    clearPending(){ s.pendingChanges = 0 },
    setRevision(r){
      if (r !== s.revision) { s.revision = r; s.pendingChanges += 1 }
    },
    reset(){ s = {activeRequest: null, pendingChanges: 0, lastSuccess: null, lastError: null, revision: s.revision} }
  }
}

export function deriveFreshness(st, {connection = 'live', hasToken = true, offline = false, example = false} = {}){
  if (example) return {state: 'demo', label: 'DEMO', lastValid: st.lastSuccess}
  if (!hasToken || offline) return {state: 'frozen', label: 'Congelado', lastValid: st.lastSuccess}
  if (st.activeRequest != null) return {state: 'reading', label: 'Leyendo', lastValid: st.lastSuccess}
  if (st.lastError && !(st.lastSuccess && st.lastSuccess.at > st.lastError.at && st.lastSuccess.revision === st.lastError.revision))
    return {state: 'error', label: 'Último válido', lastValid: st.lastSuccess, error: st.lastError}
  if (connection === 'error') return {state: 'error', label: 'Último válido', lastValid: st.lastSuccess, error: st.lastError}
  if (st.lastSuccess && st.lastSuccess.revision === st.revision && st.pendingChanges === 0)
    return {state: 'live', label: 'Vivo', lastValid: st.lastSuccess}
  return {state: 'stale', label: 'Anterior', lastValid: st.lastSuccess, error: st.lastError}
}
