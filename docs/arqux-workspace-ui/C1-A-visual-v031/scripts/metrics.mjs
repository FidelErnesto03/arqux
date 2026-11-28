import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { snapshot } from '../src/snapshot.mjs';
import { projectMatrix } from '../src/data.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const matrix = projectMatrix(snapshot);

const metrics = `# METRICS — Workspace real-shape

- **Snapshot:** ${snapshot.generated_at}
- **Fuente:** handlers read-only; brain como advisor.
- **Regla:** cada métrica muestra fuente, completitud y, cuando aplica, numerador/denominador.

## Workspace

| Métrica | Valor | Fuente |
|---|---:|---|
| Proyectos registrados | ${snapshot.workspace.registered_projects} | workspace.status |
| Raíces .arqux | ${snapshot.workspace.governed_roots} | descubrimiento |
| Anidados | ${snapshot.workspace.nested_projects} | descubrimiento |
| Sandbox | ${snapshot.workspace.sandbox_roots} | descubrimiento |
| Salud | ${snapshot.workspace.health.pass} pass / ${snapshot.workspace.health.warn} warn | workspace.status |

## ARQUX

| Métrica | Valor | Fuente |
|---|---:|---|
| Ciclos | ${snapshot.arqUX.cycles} (${snapshot.arqUX.cycles_open} abierto) | cycle.list |
| BLPs | ${snapshot.arqUX.blps.total} (${snapshot.arqUX.blps.done} done) | blueprint.list |
| Tareas | ${snapshot.arqUX.tasks.total} (${snapshot.arqUX.tasks.open} open) | task.list |
| Eventos | ${snapshot.arqUX.events} | evidence.list |
| Lecciones | ${snapshot.arqUX.lessons} | project.lessons |
| Skills / loops | ${snapshot.arqUX.skills} / ${snapshot.arqUX.loops} | skill.list / loop.list |
| Agentes | ${snapshot.arqUX.agents} | project.status |

## Matriz por proyecto

| Proyecto | BLPs | Tareas | Eventos | Issues | Completitud |
|---|---:|---|---:|---:|---|
${matrix.map((project) => `| ${project.name} | ${project.blps.total} | ${project.tasks ? `${project.tasks.open}/${project.tasks.total}` : 'no disponible'} | ${project.events ?? 'no disponible'} | ${project.issues ?? 'no disponible'} | ${project.completeness} |`).join('\n')}

## Deriva

${snapshot.drift.map((item) => `- **${item.id}**: ${item.detail}`).join('\n')}

## Lectura

Las métricas del brain que no coinciden con los handlers se muestran como deriva (D-02, D-03). Un cero no reemplaza un desconocido: los proyectos sin tareas/eventos se muestran como “no disponible” con completitud parcial.
`;
fs.writeFileSync(path.join(root, 'METRICS.md'), metrics, 'utf8');
console.log(`metrics ok projects=${matrix.length}`);
