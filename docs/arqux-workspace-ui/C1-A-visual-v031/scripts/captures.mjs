import { spawn, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const outDir = path.join(root, 'CAPTURES');
fs.mkdirSync(outDir, { recursive: true });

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
  ['inicio', '#/inicio'],
  ['proyectos', '#/proyectos'],
  ['intervencion', '#/intervencion'],
  ['agentes', '#/agentes'],
  ['conocimiento', '#/conocimiento'],
  ['trazabilidad', '#/trazabilidad'],
  ['gobierno', '#/gobierno'],
  ['mapa', '#/inicio~graph'],
  ['proyecto-ARQUX', '#/e/arq'],
  ['ARQUX-grafo', '#/e/arq~graph'],
  ['ciclo-CYCLE-18', '#/ciclo/CYCLE-18'],
  ['blp-BLP-004', '#/blp/BLP-004'],
  ['blp-BLP-015', '#/e/cycle%2FCYCLE-15%2FBLP-015'],
  ['tarea-CYCLE-02-T-002', '#/tarea/CYCLE-02/T-002']
];
const viewports = [[1440, 900], [1024, 768], [768, 1024], [390, 844], [320, 640]];
const themes = ['light', 'dark'];
const captures = [];
const failures = [];

function shoot(name, width, height, url, theme) {
  const file = path.join(outDir, `${name}-${width}x${height}-${theme}.png`);
  try {
    execFileSync('google-chrome', [
      '--headless=new',
      '--disable-gpu',
      '--no-sandbox',
      '--hide-scrollbars',
      `--window-size=${width},${height}`,
      '--virtual-time-budget=1800',
      `--screenshot=${file}`,
      url
    ], { stdio: 'ignore', timeout: 25000 });
    if (!fs.existsSync(file) || fs.statSync(file).size < 1000) throw new Error('empty screenshot');
    captures.push({ name, width, height, theme, file: path.basename(file) });
  } catch (error) {
    failures.push({ name, width, height, theme, error: String(error.message).slice(0, 160) });
  }
}

try {
  const port = await portPromise;
  const base = `http://127.0.0.1:${port}/`;
  for (const [slug, route] of routes) {
    for (const [width, height] of viewports) {
      for (const theme of themes) {
        shoot(slug, width, height, `${base}?theme=${theme}${route}`, theme);
      }
    }
  }


  const indexLines = [
    '<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Captures — C1-A v0.31</title>',
    '<style>body{font-family:system-ui;margin:1rem;background:#faf9f5;color:#0a1420}figure{display:inline-block;width:320px;margin:.5rem;vertical-align:top}img{width:100%;border:1px solid #b6c0c5;border-radius:8px}figcaption{font-size:12px;color:#48545f}</style>',
    '</head><body><h1>Captures — C1-A v0.31</h1><p>Snapshot real-shape; capturas generadas con Chrome headless.</p>'
  ];
  for (const capture of captures) {
    indexLines.push(`<figure><img loading="lazy" src="${capture.file}" alt="${capture.name} ${capture.width}x${capture.height} ${capture.theme}"><figcaption>${capture.name} · ${capture.width}×${capture.height} · ${capture.theme}</figcaption></figure>`);
  }
  indexLines.push('</body></html>');
  fs.writeFileSync(path.join(outDir, 'index.html'), indexLines.join('\n'), 'utf8');
  console.log(`captures ok=${captures.length} failures=${failures.length}`);
  if (failures.length) {
    for (const failure of failures) console.error(JSON.stringify(failure));
    process.exitCode = 1;
  }
} finally {
  child.kill('SIGINT');
  setTimeout(() => child.kill('SIGKILL'), 1000);
}
