/* scope-store — lecturas acotadas por proyecto/revisión/solicitud (BLP-007 A).
 * Cada respuesta tardía, error o finalización solo se aplica si coincide con
 * la solicitud activa del ámbito correcto; A→B→A y dos pestañas no mezclan. */

const keyOf = s => typeof s === 'string' ? s : JSON.stringify(s)

export function createScopeStore(){
  const entries = new Map()
  let seq = 0
  return {
    begin(scope, {revision = null} = {}){
      const k = keyOf(scope), prev = entries.get(k) || {}
      const req = {id: ++seq, scope: k, revision}
      entries.set(k, {...prev, scope: k, revision, active: req, loading: true, error: null})
      return req
    },
    resolve(scope, req, {data = null, error = null} = {}){
      const k = keyOf(scope), e = entries.get(k)
      if (!e || !e.active || !req || e.active.id !== req.id || e.scope !== req.scope || e.revision !== req.revision)
        return {applied: false, reason: 'stale'}
      if (error != null) {
        entries.set(k, {...e, active: null, loading: false, error: String(error),
          lastError: {error: String(error), at: Date.now(), revision: e.revision}})
        return {applied: true, error: true}
      }
      entries.set(k, {...e, active: null, loading: false, error: null,
        data, lastSuccess: {at: Date.now(), revision: e.revision, data}})
      return {applied: true, error: false}
    },
    get(scope){ return entries.get(keyOf(scope)) || null },
    /* invalida si cambia la revisión (o siempre si revision es undefined) */
    invalidate(scope, revision){
      const k = keyOf(scope), e = entries.get(k)
      if (!e) return false
      if (revision !== undefined && e.revision === revision) return false
      entries.delete(k)
      return true
    },
    invalidateAll(){ entries.clear() },
    entries(){ return entries }
  }
}
