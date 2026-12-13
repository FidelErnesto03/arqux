/* URL router — C1-A persistence lives here, never in storage.
 * Hash format: #/<slug>[/<entity>] e.g. #/e/cycle_C18… simplified below:
 *   #/inicio            → workspace home
 *   #/e/<encoded id>    → entity overview
 *   #/e/<encoded id>?view=graph|source → entity view
 * Legacy v0.31 routes (#/proyectos, #/intervencion…) map to their spaces.
 */
import { canonical, D } from './data.mjs';

const LEGACY = {
  '': 'w', inicio: 'w', proyectos: 'allProjects', intervencion: 'attentionRoot',
  agentes: 'ident', conocimiento: 'knowledge', trazabilidad: 'trace',
  gobierno: 'gov', incorporacion: 'w'
};

const SPECIAL = {
  'proyecto/ARQUX': 'arq', 'proyecto/Manhattan': 'man', 'proyecto/CODEC-CORTEX': 'codec',
  'ciclo/CYCLE-18': 'cycle/CYCLE-18', 'blp/BLP-004': 'cycle/CYCLE-18/BLP-004',
  'blp/BLP-015': 'cycle/CYCLE-15/BLP-015', 'tarea/CYCLE-02/T-002': 'cycle/CYCLE-02/T-002'
};

export function entityToPath(id) {
  return `#/e/${encodeURIComponent(id)}`;
}

export function serializeState(state, prefs) {
  const params = new URLSearchParams();
  if (prefs.dark) params.set('theme', 'dark');
  if (prefs.favorites.length) params.set('fav', prefs.favorites.join(','));
  const path = state.id === 'w' ? '#/inicio' : entityToPath(state.id);
  const view = state.view && state.view !== 'overview' ? `~${state.view}` : '';
  const query = params.toString();
  return `${query ? `?${query}` : ''}${path}${view}`;
}

export function parseHash(hash = location.hash) {
  const raw = hash.replace(/^#/, '');
  const [pathPart, viewPart] = raw.split('~');
  const view = ['graph', 'source'].includes(viewPart) ? viewPart : 'overview';
  const segs = pathPart.split('/').filter(Boolean).map((s) => decodeURIComponent(s));
  if (!segs.length) return { id: 'w', view };
  if (segs[0] === 'e') {
    const id = segs.slice(1).join('/');
    if (D[id]) return { id, view };
    const alias = canonical[`alias:${id}`];
    if (alias && D[alias]) return { id: alias, view };
    return { id: 'w', view };
  }
  const joined = segs.join('/');
  if (SPECIAL[joined]) return { id: SPECIAL[joined], view };
  if (segs[0] === 'proyecto' && D[`p_${(segs[1] || '').toLowerCase()}`]) {
    return { id: `p_${segs[1].toLowerCase()}`, view };
  }
  if (segs[0] === 'ciclo' && D[`cycle/${segs[1]}`]) return { id: `cycle/${segs[1]}`, view };
  if (segs[0] === 'blp') {
    const alias = canonical[`alias:${segs[1]}`];
    if (alias) return { id: alias, view };
  }
  if (segs[0] === 'tarea' && segs.length >= 3 && D[`cycle/${segs[1]}/${segs[2]}`]) {
    return { id: `cycle/${segs[1]}/${segs[2]}`, view };
  }
  const legacy = LEGACY[joined] ?? LEGACY[segs[0]];
  if (legacy) return { id: legacy, view };
  return { id: 'w', view };
}

export function applyUrlPrefs(prefs, search = location.search) {
  const params = new URLSearchParams(search);
  prefs.dark = params.get('theme') === 'dark';
  const fav = params.get('fav');
  if (fav) prefs.favorites = fav.split(',').filter((id) => D[id]);
}

export function route(id, dict = D, canon = canonical) {
  const out = [id];
  while (id !== 'w') {
    id = canon[id] || Object.values(dict).find((d) => d.children.includes(id) && !out.includes(d.id))?.id || 'w';
    if (out.includes(id)) { out.push('w'); break; }
    out.push(id);
  }
  return out.reverse();
}
