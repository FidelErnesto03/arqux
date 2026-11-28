import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const exists = (file) => fs.existsSync(path.join(root, file));
const app = fs.readFileSync(path.join(root, 'src', 'app.mjs'), 'utf8');
const views = fs.readFileSync(path.join(root, 'src', 'views.mjs'), 'utf8');
const graph = fs.readFileSync(path.join(root, 'src', 'graph.mjs'), 'utf8');
const router = fs.readFileSync(path.join(root, 'src', 'router.mjs'), 'utf8');
const data = fs.readFileSync(path.join(root, 'src', 'data.mjs'), 'utf8');
const index = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const capturesIndex = exists('CAPTURES/index.html');
const capturesCount = capturesIndex ? fs.readdirSync(path.join(root, 'CAPTURES')).filter((file) => file.endsWith('.png')).length : 0;

/* Conformance against BLP-004 UX-v4 base: every row maps a spec expectation
 * to the workbench architecture ported from ArqUX_UX_Prototype_v4. */
const rows = [
  ['Shell workbench: sidebar + top + tabs + surface', exists('index.html') && /class="sidebar"/.test(index) && /class="tabs"/.test(index) && /id="inspector"/.test(index), 'index.html'],
  ['7 raíces de navegación', /const roots = \[[\s\S]*?'gov'/.test(app) && (app.match(/\['\w+', '[A-ZÁÉÍÓÚ][^']*', '\w+'\]/g) || []).length >= 7, 'src/app.mjs'],
  ['Pestañas con pila propia atrás/adelante', /UI\.tabs\.push/.test(app) && /function move\(n\)/.test(app) && /closeTab/.test(app), 'src/app.mjs'],
  ['Vistas Resumen/Relaciones/Fuente por entidad', /'Resumen'/.test(views) && /'Relaciones'/.test(views) && /'Fuente y trazabilidad'/.test(views), 'src/views.mjs'],
  ['Grafo bilateral con bordes curvos y contextuales', /graphLayout/.test(graph) && /stroke-dasharray/.test(views), 'src/graph.mjs + views'],
  ['Inventarios paginados con filtro y procedencia', /const size = 20/.test(views) && /rowFilter/.test(views) && /Muestra/.test(views), 'src/views.mjs'],
  ['Búsqueda Ctrl+K con accesos y resultados', /ctrlKey/.test(app) && /searchRender/.test(app), 'src/app.mjs'],
  ['Vista rápida en inspector', /previewHtml/.test(views) && /renderPreview/.test(app), 'views + app'],
  ['Favoritos/recientes volátiles + tema', /favorites/.test(app) && /recent/.test(app) && /data-act="theme"|'theme'/.test(app), 'src/app.mjs'],
  ['Decisión simulada sin autoridad', /Decisión simulada/.test(views) && /demoStatus/.test(app), 'views + app'],
  ['Deep links + estado en URL (sin storage)', /parseHash/.test(router) && /serializeState/.test(router) && !/localStorage|sessionStorage/.test(app), 'src/router.mjs'],
  ['Snapshot real-shape', exists('SNAPSHOT/snapshot.json') && /registered_projects/.test(data), 'SNAPSHOT/snapshot.json'],
  ['Matriz por proyecto', exists('RECONCILIATION.md') && exists('METRICS.md') && /projectMatrix/.test(data), 'RECONCILIATION/METRICS'],
  ['Deriva y reconciliación explícitas', exists('DERIVA.md') && /drift:/.test(data) && /reconcile/.test(data), 'DERIVA.md + data'],
  ['Procedencia honesta Documento/Muestra', /synthetic/.test(data) && /Documento/.test(views), 'data + views'],
  ['Marcadores "No suministrado"', /No suministrado/.test(views), 'src/views.mjs'],
  ['Atención primero (bloqueo + drift)', /Tu atención, primero/.test(views) && /blockedBP/.test(views), 'src/views.mjs'],
  ['Capturas multi-viewport/tema', capturesIndex && capturesCount >= 100, `${capturesCount} PNG`],
  ['Evidencia y gates declarados', exists('EVIDENCIA.md') && exists('GATE-AUDIT.md'), 'EVIDENCIA + GATE-AUDIT'],
  ['Manual y demo script', exists('MANUAL.md') && exists('DEMO-MANUAL.md'), 'MANUAL + DEMO-MANUAL'],
  ['Base normativa UX v4 registrada', exists('../UX-REFERENCE-ANALYSIS-2.md') || exists('V4-PORT.md'), 'docs']
];
const failed = rows.filter(([, ok]) => !ok);
const markdown = `# CONFORMANCE — C1-A v0.31 (base UX v4)

| Requisito | Estado | Referencia |
|---|---|---|
${rows.map(([name, ok, ref]) => `| ${name} | ${ok ? 'PASS' : 'FAIL'} | ${ref} |`).join('\n')}

Resumen: ${rows.length - failed.length}/${rows.length} PASS.
`;
fs.writeFileSync(path.join(root, 'CONFORMANCE.md'), markdown, 'utf8');
console.log(`conformance ${rows.length - failed.length}/${rows.length} PASS${failed.length ? ' FAIL: ' + failed.map((r) => r[0]).join(', ') : ''}`);
if (failed.length) process.exitCode = 1;
