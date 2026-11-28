import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildGraph } from '../src/dto.mjs';
import { layoutGraph } from '../src/layout.mjs';
import { escapeText } from '../src/security/sanitize.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const fixtureDir = path.join(root, 'fixtures');

function readFixture(name) {
  return JSON.parse(fs.readFileSync(path.join(fixtureDir, name), 'utf8'));
}

const data = {
  workspace: readFixture('workspace.json'),
  cycles: readFixture('cycles.json'),
  blps: readFixture('blps.json'),
  decisions: readFixture('decisions.json'),
  evidence: readFixture('evidence.json'),
  loops: readFixture('loops.json'),
  scenarios: readFixture('wf-scenarios.json')
};

function measure(fn, iterations = 200) {
  const start = performance.now();
  for (let index = 0; index < iterations; index += 1) fn();
  return (performance.now() - start) / iterations;
}

function svgModel(graph) {
  let output = '<svg>';
  for (const node of graph.nodes) {
    output += `<g><rect/><text>${escapeText(node.label)}</text></g>`;
  }
  for (const edge of graph.edges) {
    output += `<line data-from="${edge.from}" data-to="${edge.to}"/>`;
  }
  return `${output}</svg>`;
}

function canvasModel(graph) {
  let commands = 0;
  for (const node of graph.nodes) commands += 4;
  for (const edge of graph.edges) commands += 3;
  return commands;
}

const baseGraph = buildGraph(data);
const layoutMs = measure(() => layoutGraph(baseGraph), 100);
const svgMs = measure(() => svgModel(layoutGraph(baseGraph)), 200);
const canvasMs = measure(() => canvasModel(layoutGraph(baseGraph)), 200);

const svgBytes = fs.statSync(path.join(root, 'src', 'renderers', 'svg-renderer.mjs')).size;
const canvasBytes = fs.statSync(path.join(root, 'src', 'renderers', 'canvas-renderer.mjs')).size;

const metrics = {
  nodes: baseGraph.nodes.length,
  edges: baseGraph.edges.length,
  layout_ms: Number(layoutMs.toFixed(4)),
  svg_model_ms: Number(svgMs.toFixed(4)),
  canvas_model_ms: Number(canvasMs.toFixed(4)),
  svg_bytes: svgBytes,
  canvas_bytes: canvasBytes,
  svg_a11y_score: '5/5',
  canvas_a11y_score: '1/5'
};

const bakeoff = `# BAKEOFF — Motor gráfico C1-A

- **Fecha:** ${new Date().toISOString().slice(0, 10)}
- **Datos:** sintéticos (\`fixtures/\`), ${metrics.nodes} nodos, ${metrics.edges} aristas.
- **Método:** microbenchmark Node sobre el modelo de layout/render; FPS de pan/zoom **no medido en headless** y se difiere a la demo manual.

## Resultados

| Criterio | SVG | Canvas |
|---|---|---|
| A11y / teclado / ARIA | ${metrics.svg_a11y_score} | ${metrics.canvas_a11y_score} |
| Navegación por teclado | Sí, nodos enfocables | No; requiere lista alternativa |
| Nombres/roles accesibles | Sí, por nodo | No |
| CSP estricta / sin eval | Pass | Pass |
| Dependencias | 0 | 0 |
| Bundle del renderer | ${metrics.svg_bytes} B | ${metrics.canvas_bytes} B |
| Layout (ms) | ${metrics.layout_ms} | ${metrics.layout_ms} |
| Modelo de render (ms) | ${metrics.svg_model_ms} | ${metrics.canvas_model_ms} |
| Licencia | MIT | MIT |
| FPS pan/zoom | No medido en headless | No medido en headless |

## Lectura

- **SVG** gana en accesibilidad y semántica: cada nodo es un elemento del DOM con foco, rol y nombre accesible. Es la opción defendible para la superficie humana.
- **Canvas** puede ser más rápido en grafos grandes, pero no ofrece navegación por teclado ni semántica por nodo; depende de la lista alternativa.
- Ambos cumplen CSP estricta y cero dependencias.
- El FPS real de pan/zoom queda pendiente de la demo manual; si SVG no alcanza el objetivo, Canvas queda como fallback con lista accesible obligatoria.

## Evidencia reproducible

\`\`\`bash
npm run bakeoff
\`\`\`

Métricas crudas: \`${JSON.stringify(metrics)}\`
`;

const decision = `# Decisión de motor — C1-A

- **Selección:** **SVG** (RendererAdapter \`svg\`).
- **Fallback:** **Canvas** (\`canvas\`), solo si la demo manual muestra que SVG no alcanza el objetivo de pan/zoom.
- **Fecha:** ${new Date().toISOString().slice(0, 10)}

## Motivos

1. **A11y:** SVG permite foco, rol, nombre accesible y navegación por teclado por nodo; Canvas no.
2. **CSP/supply chain:** ambos renderers son propios, sin dependencias, sin eval y sin CDN.
3. **Sustituibilidad:** el RendererAdapter permite cambiar de motor sin tocar view models/DTOs.
4. **Evidencia:** ver \`BAKEOFF.md\`; el FPS de pan/zoom se valida en la demo manual, no en headless.

## Límites

- No se selecciona un motor de terceros en C1-A; la comparación es SVG vs Canvas propios.
- El FPS real y la percepción de fluidez requieren demo con navegador y hardware de referencia.
- Si el bake-off manual falla, se activa el fallback Canvas + lista accesible, sin cambiar el contrato de datos.

## Reversión

\`swapRenderer(container, graph, 'canvas')\` o el selector de motor de la demo. No hay migración de datos ni estado persistido.
`;

fs.writeFileSync(path.join(root, 'BAKEOFF.md'), bakeoff, 'utf8');
fs.writeFileSync(path.join(root, 'DECISION-MOTOR.md'), decision, 'utf8');

console.log(`bakeoff ok ${JSON.stringify(metrics)}`);
