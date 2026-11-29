/* Relationship graph layout ported from ArqUX_UX_Prototype_v4.
 * Three columns — containers | current | content & links — with curved
 * edges. Overlap-free by construction: fixed row spacing per column.
 */
import { D } from './data.mjs';

export const HIDDEN_PARENTS = ['allTasks', 'allCycles', 'allProjects', 'attentionRoot', 'cycles', 'allBlueprints', 'events', 'lessons', 'issues', 'skills'];

export function unique(ids) {
  return [...new Set(ids)].filter((id) => D[id]);
}

export function parents(id) {
  return unique(Object.values(D)
    .filter((entry) => entry.children.includes(id) && !HIDDEN_PARENTS.includes(entry.id))
    .map((entry) => entry.id));
}

export function related(id) {
  return unique([
    ...(D[id].links || []),
    ...Object.values(D).filter((entry) => (entry.links || []).includes(id)).map((entry) => entry.id)
  ]).filter((x) => x !== id);
}

export function graphLayout(id, { maxLeft = 8, maxRight = 12 } = {}) {
  const d = D[id];
  const left = parents(id).slice(0, maxLeft);
  const allRight = unique([...d.children, ...related(id)]).filter((x) => !left.includes(x) && x !== id);
  const right = allRight.slice(0, maxRight);
  const rows = Math.max(left.length, right.length, 1);
  const H = Math.max(270, rows * 77 + 65);
  const W = 680;
  const cY = H / 2 - 30;
  const nodes = [];
  const edges = [];

  function node(n, x, y, root = false) {
    nodes.push({ id: n, x, y, root });
  }
  function edgeFor(n, x, y, side) {
    const start = side === 'left' ? x + 194 : 437;
    const end = side === 'left' ? 243 : x;
    const sy = side === 'left' ? y + 30 : cY + 30;
    const ey = side === 'left' ? cY + 30 : y + 30;
    const contextual = related(id).includes(n) && !d.children.includes(n) && !left.includes(n);
    edges.push({ x1: start, y1: sy, x2: end, y2: ey, mx: (start + end) / 2, dashed: contextual });
  }
  function column(arr, x, side) {
    arr.forEach((n, i) => {
      const y = 46 + (H - 90 - arr.length * 64) / 2 + i * 77;
      node(n, x, y);
      edgeFor(n, x, y, side);
    });
  }
  column(left, 16, 'left');
  column(right, 470, 'right');
  node(id, 243, cY, true);
  return { id, nodes, edges, W, H, cY, shownRight: right.length, totalRight: allRight.length };
}
