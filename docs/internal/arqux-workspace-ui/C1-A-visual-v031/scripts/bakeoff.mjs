import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { graphLayout } from '../src/graph.mjs';
import { D } from '../src/data.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

/* Workbench graph is columnar: three columns, fixed row pitch (77 px).
 * Overlap-free by construction; the bakeoff verifies spacing and timing
 * for the largest real collections in the snapshot. */
const targets = [
  ['w', 'workspace'],
  ['arq', 'ARQUX'],
  ['allBlueprints', 'BLPs 215'],
  ['allTasks', 'tareas 84'],
  ['events', 'eventos 665'],
  ['lessons', 'lecciones 220'],
  ['knowledge', 'conocimiento']
];

const report = [];
for (const [id, label] of targets) {
  const started = performance.now();
  const layout = graphLayout(id);
  const ms = performance.now() - started;
  const cols = new Map();
  let overlaps = 0;
  for (const node of layout.nodes) {
    const ys = cols.get(node.x) || [];
    for (const y of ys) if (Math.abs(y - node.y) < 60) overlaps += 1;
    ys.push(node.y);
    cols.set(node.x, ys);
  }
  report.push({ id, label, nodes: layout.nodes.length, edges: layout.edges.length, ms: Number(ms.toFixed(3)), overlaps });
}

const totalOverlaps = report.reduce((acc, r) => acc + r.overlaps, 0);
const markdown = `# BAKEOFF — layout del grafo relacional (UX v4)

- **Fecha:** ${new Date().toISOString().slice(0, 10)}
- **Método:** graphLayout() en Node sobre el snapshot real; pitch de fila 77 px, tolerancia <60 px = solapamiento.

| Entidad | Nodos | Bordes | Tiempo | Solapamientos |
|---|---:|---:|---:|---:|
${report.map((r) => `| ${r.label} | ${r.nodes.length} | ${r.edges.length} | ${r.ms} ms | ${r.overlaps} |`).join('\n')}

El grafo de relaciones es acotado por diseño (máx. 8 contenedores + 12 vínculos visibles, con conteo del total oculto). Para volumen completo existe la colección paginada en Resumen.
`;
fs.writeFileSync(path.join(root, 'BAKEOFF.md'), markdown, 'utf8');
console.log(`bakeoff: ${report.map((r) => `${r.label}=${r.nodes}n/${r.ms}ms`).join(' · ')} · overlaps=${totalOverlaps}`);
if (totalOverlaps) process.exitCode = 1;
