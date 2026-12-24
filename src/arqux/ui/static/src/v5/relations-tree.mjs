import {uiText,locale as uiLocale} from './locale.mjs'
/* Relations tree — jerarquía de contención navegable (BLP-004 · WP-B).
 * Solo representa contención documentada (padre/hijo) y accesos ya cargados.
 * No infiere dependencias de ejecución.
 */

export const LEVEL_LABEL = Object.freeze({
  workspace: 'Workspace',
  get project(){return uiText("Proyecto")},
  get cycle(){return uiText("Ciclo")},
  blueprint: 'Blueprint',
  get task(){return uiText("Tarea")},
  get evidence(){return uiText("Evidencia")},
  get other(){return uiText("Entidad")}
});

const WORKSPACE_IDS = new Set(['home', 'attention', 'agents', 'knowledge', 'trace', 'governance', 'sources', 'cycles', 'blueprints', 'tasks', 'issues', 'compare', 'ajustes']);

export function levelOf(id) {
  if (WORKSPACE_IDS.has(id)) return 'workspace';
  if (typeof id !== 'string') return 'other';
  if (id.startsWith('p:')) return 'project';
  if (id.startsWith('cycle:')) return 'cycle';
  if (id.startsWith('blp:')) return 'blueprint';
  if (id.startsWith('task:')) return 'task';
  if (id.startsWith('event:')) return 'evidence';
  return 'other';
}

/* Construye el árbol de contención para la ruta de ancestros + entidad actual.
 * - pathIds: [raíz, ..., entidad] (resultado de chain()).
 * - childrenOf(id): hijos ya cargados (solo niveles de gobierno).
 * - depth: profundidad de expansión de los hijos de la entidad actual.
 */
export function buildHierarchy({ pathIds, childrenOf, maxChildren = 6, depth = 2 }) {
  const kidOf = id => (childrenOf(id) || []).slice(0, Math.max(0, maxChildren));
  const totalOf = id => (childrenOf(id) || []).length;
  const seen = new Set();

  const leaf = (id, d) => {
    if (!id || seen.has(id)) return null;
    seen.add(id);
    const kids = d > 0
      ? kidOf(id).map(k => leaf(k.id ?? k, d - 1)).filter(Boolean)
      : [];
    return { id, level: levelOf(id), kids, total: totalOf(id) };
  };

  let child = null;
  for (let i = pathIds.length - 1; i >= 0; i--) {
    const id = pathIds[i];
    const isCurrent = i === pathIds.length - 1;
    if (seen.has(id)) break;
    seen.add(id);
    const siblings = isCurrent
      ? kidOf(id).map(k => leaf(k.id ?? k, depth - 1)).filter(Boolean)
      : [];
    child = { id, level: levelOf(id), kids: child ? [child] : siblings, total: totalOf(id) };
  }
  return child ? [child] : [];
}

/* Render accesible: role=tree/treeitem, aria-expanded en nodos con hijos,
 * botón de expansión (teclado nativo) y enlaces de navegación.
 * loadable(id) devuelve un id de proyecto a cargar, o null.
 */
export function renderHierarchy(nodes, { expanded, currentId, get, icon, esc, loadable = () => null }) {
  const label = id => LEVEL_LABEL[levelOf(id)] || LEVEL_LABEL.other;
  const row = n => {
    const e = get(n.id) || {};
    const open = expanded.has(n.id);
    const hasKids = n.total > 0;
    const load = loadable(n.id);
    const more = n.total - n.kids.length;
    return `<div class="relnode" role="listitem">`
      + `<div class="relrow${n.id === currentId ? ' current' : ''}"${n.id === currentId ? ' aria-current="page"' : ''}>`
      + (hasKids
        ? `<button class="reltoggle" data-rel-toggle="${esc(n.id)}" aria-expanded="${open}" aria-label="${open ? uiText("Contraer") : uiText("Expandir")} ${esc(e.name || n.id)}">${open ? '▾' : '▸'}</button>`
        : '<span class="relspacer" aria-hidden="true"></span>')
      + `<button class="rellink" data-go="${esc(n.id)}">${icon(e.type || 'file')}<b>${esc(e.name || n.id)}</b><span class="tiny muted">${label(n.id)}</span></button>`
      + (more > 0 ? `<span class="tiny muted relmore" title="${uiText("Más entidades de este nivel")}">+${more}</span>` : '')
      + (load ? `<button class="btn-secondary" data-drill="${esc(load)}" data-then="${esc(n.id)}">${uiText("Cargar")}</button>` : '')
      + '</div>'
      + (open && hasKids
        ? `<div class="relgroup" role="list">${n.kids.map(row).join('') || `<p class="tiny muted">${uiText("Sin entidades cargadas.")}</p>`}</div>`
        : '')
      + '</div>';
  };
  return nodes.map(row).join('');
}
