import { spawn, execFileSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const child = spawn(process.execPath, ['scripts/demo.mjs'], { cwd: root, stdio: ['ignore', 'pipe', 'pipe'] });
let output = '';
const portPromise = new Promise((resolve, reject) => {
  const timer = setTimeout(() => reject(new Error('demo timeout')), 5000);
  child.stdout.on('data', (chunk) => {
    output += chunk.toString();
    const match = output.match(/demo local: http:\/\/127\.0\.0\.1:(\d+)\//);
    if (match) { clearTimeout(timer); resolve(Number(match[1])); }
  });
  child.stderr.on('data', (chunk) => { output += chunk.toString(); });
  child.on('exit', (code) => { if (code !== null) reject(new Error(`demo exited ${code}: ${output}`)); });
});

const routes = [
  ['#/inicio', 'Tu espacio de trabajo'],
  ['#/proyectos', 'Proyectos'],
  ['#/intervencion', 'Mi intervención'],
  ['#/agentes', 'Agentes'],
  ['#/conocimiento', 'Conocimiento'],
  ['#/trazabilidad', 'Trazabilidad'],
  ['#/gobierno', 'Gobierno'],
  ['#/e/arq', 'ARQUX'],
  ['#/ciclo/CYCLE-18', 'CYCLE-18'],
  ['#/blp/BLP-004', 'BLP-004'],
  ['#/e/cycle%2FCYCLE-15%2FBLP-015', 'BLP-015'],
  ['#/tarea/CYCLE-02/T-002', 'T-002'],
  ['#/inicio~graph', 'Mapa del workspace'],
  ['#/e/arq~graph', 'ARQUX']
];

try {
  const port = await portPromise;
  const results = [];
  for (const [route, expected] of routes) {
    const url = `http://127.0.0.1:${port}/${route}`;
    let dom = '';
    try {
      dom = execFileSync('google-chrome', [
        '--headless=new',
        '--disable-gpu',
        '--no-sandbox',
        '--hide-scrollbars',
        '--virtual-time-budget=1800',
        '--dump-dom',
        url
      ], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], timeout: 30000 });
    } catch (error) {
      results.push({ route, ok: false, reason: String(error.message).slice(0, 200) });
      continue;
    }
    const title = (dom.match(/<h1>([^<]*)<\/h1>/) || [])[1] || '';
    const hasMetrics = dom.includes('metricgrid') || dom.includes('class="graph"') || dom.includes('class="inventory"') || dom.includes('class="detailbox"') || dom.includes('class="projecttable"');
    const hasShell = dom.includes('id="nav"') && dom.includes('id="crumb"') && dom.includes('id="tabs"');
    const hasInspector = dom.includes('id="inspector"');
    const ok = title.includes(expected) && hasMetrics && hasShell && hasInspector;
    results.push({ route, ok, title, hasMetrics, hasShell, hasInspector, reason: ok ? '' : 'missing expected content' });
  }
  const failed = results.filter((result) => !result.ok);
  if (failed.length) {
    console.error('visual FAIL');
    for (const result of failed) console.error(JSON.stringify(result));
    process.exitCode = 1;
  } else {
    console.log(`visual PASS routes=${results.length}`);
  }
} finally {
  child.kill('SIGINT');
  setTimeout(() => child.kill('SIGKILL'), 1000);
}
