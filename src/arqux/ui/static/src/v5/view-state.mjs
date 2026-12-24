/* view-state — persistencia del mapa mental y selección por proyecto y vista
 * (BLP-007 C · T10). Guarda ramas/prune de referencias caducadas, modo texto,
 * preset y selección; nunca guarda datos del proyecto, solo ids de vista. */

const KEY = (project, view) => `${project || ''}::${view || ''}`

export function pruneMindState(state, validIds){
  const valid = validIds instanceof Set ? validIds : new Set(validIds || [])
  const keep = a => (Array.isArray(a) ? a : [...(a || [])]).filter(id => valid.size === 0 || valid.has(id))
  return {
    collapsed: keep(state?.collapsed),
    expanded: keep(state?.expanded),
    preset: state?.preset || '2',
    text: !!state?.text,
    selection: state?.selection && valid.has(state.selection) ? state.selection : null
  }
}

export function serializeViewState(raw){
  const out = {version: 1, views: {}}
  for (const [k, v] of Object.entries(raw || {})) {
    if (typeof k !== 'string' || !v) continue
    if (!k.trim()) continue
    out.views[k] = {
      collapsed: [...(v.collapsed || [])].filter(x => typeof x === 'string').slice(0, 256),
      expanded: [...(v.expanded || [])].filter(x => typeof x === 'string').slice(0, 256),
      preset: typeof v.preset === 'string' ? v.preset : '2',
      text: !!v.text,
      selection: typeof v.selection === 'string' ? v.selection : null
    }
  }
  return out
}

export function restoreViewState(raw){
  const out = {}
  if (!raw || typeof raw !== 'object' || !raw.views || typeof raw.views !== 'object') return out
  for (const [k, v] of Object.entries(raw.views)) {
    if (!k.trim() || !v || typeof v !== 'object') continue
    out[k] = {
      collapsed: new Set(Array.isArray(v.collapsed) ? v.collapsed.filter(x => typeof x === 'string') : []),
      expanded: new Set(Array.isArray(v.expanded) ? v.expanded.filter(x => typeof x === 'string') : []),
      preset: typeof v.preset === 'string' ? v.preset : '2',
      text: !!v.text,
      selection: typeof v.selection === 'string' ? v.selection : null
    }
  }
  return out
}

export function loadPersistedViewState(key = 'arqux:view-state', storage = null){
  try {
    const s = storage || globalThis.localStorage
    if (!s) return {}
    return restoreViewState(JSON.parse(s.getItem(key) || 'null'))
  } catch { return {} }
}

export function savePersistedViewState(state, key = 'arqux:view-state', storage = null){
  try {
    const s = storage || globalThis.localStorage
    if (!s) return false
    s.setItem(key, JSON.stringify(serializeViewState(state)))
    return true
  } catch { return false }
}

export function keyFor(project, view){ return KEY(project, view) }

export function pruneAgainstOffered(state, offeredIds){
  const valid = new Set(offeredIds || [])
  return pruneMindState(state, valid)
}
