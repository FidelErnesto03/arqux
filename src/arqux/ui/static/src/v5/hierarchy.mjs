/* Hierarchy — única fuente de verdad del orden canónico (BLP-004 · WP-B).
 * Los niveles y el orden de KPIs viven aquí; las vistas solo consumen.
 * Cambiar el orden de lectura es cambiar este módulo, no cada vista.
 */

export const LEVEL_ORDER = Object.freeze(['project', 'cycle', 'blueprint', 'task', 'evidence']);

export const KPI_ORDER = Object.freeze({
  home: Object.freeze(['projects', 'cycles', 'blueprints', 'tasks', 'health']),
  project: Object.freeze(['knowledge', 'cycles', 'blueprints', 'tasks']),
  cycle: Object.freeze(['blueprints', 'tasks', 'gate']),
  blueprint: Object.freeze([]),
  task: Object.freeze([])
});

export function levelRank(kind) {
  const i = LEVEL_ORDER.indexOf(kind);
  return i < 0 ? LEVEL_ORDER.length : i;
}

/* Devuelve las claves en el orden canónico del nivel; las claves no listadas
 * se añaden al final conservando su orden de entrada (aditividad). */
export function orderKeys(level, keys) {
  const order = KPI_ORDER[level] || [];
  const out = order.filter(k => keys.includes(k));
  for (const k of keys) if (!out.includes(k)) out.push(k);
  return out;
}

/* Compone el HTML de los widgets de un nivel a partir de un mapa {clave: html}. */
export function orderHtml(level, byKey) {
  return orderKeys(level, Object.keys(byKey)).map(k => byKey[k]).join('');
}
