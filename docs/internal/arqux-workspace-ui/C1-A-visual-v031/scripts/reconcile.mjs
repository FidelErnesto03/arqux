import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { snapshot } from '../src/snapshot.mjs';
import { projectMatrix } from '../src/data.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const matrix = projectMatrix(snapshot);
const rows = matrix.map((project) => `| ${project.name} | ${project.registry} | ${project.cycles ?? '—'} | ${project.blps.total} | ${project.tasks ? `${project.tasks.open}/${project.tasks.total}` : 'no disponible'} | ${project.events ?? 'no disponible'} | ${project.issues ?? 'no disponible'} | ${project.completeness} |`).join('\n');

const text = `# RECONCILIATION — Registro de proyectos

- **Fecha:** ${snapshot.generated_at}
- **Fuente:** snapshot read-only de handlers; sin paths ni secretos.
- **Regla:** el conteo se calcula; no se hardcodea 21/23/215.

## Breakdown

| Nivel | Conteo | Fuente |
|---|---:|---|
| Proyectos registrados | ${snapshot.workspace.registered_projects} | workspace.status |
| Meta-brain | ${snapshot.workspace.meta_brain_projects} | meta-brain $1 |
| Raíces .arqux gobernadas | ${snapshot.workspace.governed_roots} | descubrimiento .arqux |
| Proyectos anidados | ${snapshot.workspace.nested_projects} | Manhattan/BEX, DEX, NEX |
| Sandbox | ${snapshot.workspace.sandbox_roots} | UTILS/codec-cortex-local-extras |
| Workspace root | ${snapshot.workspace.workspace_roots} | .arqux del workspace (no es proyecto) |

## Matriz por proyecto

| Proyecto | Registro | Ciclos | BLPs | Tareas open/total | Eventos | Issues | Completitud |
|---|---|---:|---:|---|---:|---:|---|
${rows}

## Deriva

${snapshot.drift.map((item) => `- **${item.id}** (${item.kind}): ${item.detail}`).join('\n')}

## Lectura

El workspace no se reduce a un número: hay proyectos registrados, raíces gobernadas, anidados y un sandbox. La UI muestra el desglose y marca lo no disponible. No se inventan proyectos ni conteos.
`;
fs.writeFileSync(path.join(root, 'RECONCILIATION.md'), text, 'utf8');
console.log(`reconcile ok projects=${matrix.length}`);
