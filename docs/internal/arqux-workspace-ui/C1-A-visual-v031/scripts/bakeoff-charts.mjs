#!/usr/bin/env node
/* Bake-off de gráficos de negocio — BLP-002.
 * Renderiza custom SVG, D3 modular, Frappe Charts y Chart.js con los mismos
 * datos, mide tamaño/licencia/CSP/a11y/zoom y escribe JSON, Markdown y capturas.
 */
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import zlib from 'node:zlib';
import { chromium } from 'playwright-core';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const OUT = path.join(ROOT, 'bakeoff');
const SCREENS = path.join(OUT, 'screens');
const CHROME = process.env.CHROMIUM_PATH || process.env.CHROMIUM || '/usr/bin/google-chrome';

const CANDIDATES = {
  custom: { label: 'Custom SVG', version: 'local', license: 'Apache-2.0', maintenance: 65, files: [] },
  d3: { label: 'D3 modular', version: 'd3-shape 3.2.1 + d3-scale 4.0.2', license: 'ISC', maintenance: 95, files: ['bakeoff/vendor/d3-bundle.js'] },
  frappe: { label: 'Frappe Charts', version: '2.3.0', license: 'MIT', maintenance: 80, files: ['bakeoff/vendor/frappe-charts.esm.js'] },
  chartjs: { label: 'Chart.js', version: '4.6.2', license: 'MIT', maintenance: 95, files: ['bakeoff/vendor/chart.umd.js'] }
};
const ACCEPT_GZIP = 60 * 1024;
const CANDIDATE_GZIP = 100 * 1024;

function mime(file) {
  return { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png' }[path.extname(file)] || 'application/octet-stream';
}
function serve() {
  const server = http.createServer((req, res) => {
    const pathname = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    const target = path.resolve(ROOT, '.' + pathname);
    if (!target.startsWith(ROOT + path.sep) && target !== ROOT) { res.writeHead(403); return res.end('forbidden'); }
    fs.readFile(target, (err, body) => {
      if (err) { res.writeHead(404); return res.end('not found'); }
      res.writeHead(200, { 'content-type': mime(target), 'cache-control': 'no-store' });
      res.end(body);
    });
  });
  return new Promise(resolve => server.listen(0, '127.0.0.1', () => resolve(server)));
}
function gzipSize(file) {
  return zlib.gzipSync(fs.readFileSync(path.join(ROOT, file)), { level: 9 }).length;
}
function cspScan(file) {
  const text = fs.readFileSync(path.join(ROOT, file), 'utf8');
  return { eval: /\beval\s*\(/.test(text), function: /new\s+Function\s*\(/.test(text), unsafeEval: /unsafe-eval/.test(text) };
}
function score(results) {
  const byId = Object.fromEntries(results.map(r => [r.id, r]));
  const out = [];
  for (const [id, meta] of Object.entries(CANDIDATES)) {
    const r = byId[id];
    if (!r) continue;
    const bytes = meta.files.reduce((sum, f) => sum + fs.statSync(path.join(ROOT, f)).size, 0);
    const gzip = meta.files.reduce((sum, f) => sum + gzipSize(f), 0);
    const csp = meta.files.map(cspScan).reduce((a, s) => ({ eval: a.eval || s.eval, function: a.function || s.function, unsafeEval: a.unsafeEval || s.unsafeEval }), { eval: false, function: false, unsafeEval: false });
    const a11ySignals = r.ariaLabels + r.titles + r.focusable + r.tables * 3;
    const a11y = Math.min(100, a11ySignals / 12 * 100);
    const sizeScore = gzip === 0 ? 100 : Math.max(0, 100 - gzip / ACCEPT_GZIP * 100);
    const render = Math.max(0, Math.min(100, 100 - r.renderMs * 2));
    const capability = [r.donut, r.stacked, r.bars].filter(Boolean).length;
    const api = capability / 3 * 100;
    const zoomOk = r.zoom.kind === 'svg' ? r.zoom.before > 0 && r.zoom.before === r.zoom.after : r.zoom.before > 1000 && r.zoom.after > r.zoom.before * 0.9;
    const gates = {
      csp: !csp.eval && !csp.function && !csp.unsafeEval,
      license: ['MIT', 'ISC', 'Apache-2.0'].includes(meta.license),
      candidateSize: gzip <= CANDIDATE_GZIP,
      acceptedSize: gzip <= ACCEPT_GZIP,
      a11y: a11ySignals >= 6,
      zoom: zoomOk,
      capabilities: capability === 3
    };
    const total = a11y * 0.4 + sizeScore * 0.15 + render * 0.1 + meta.maintenance * 0.2 + api * 0.15;
    out.push({ id, label: meta.label, version: meta.version, license: meta.license, bytes, gzip, csp, gates, a11ySignals, a11y: Math.round(a11y), sizeScore: Math.round(sizeScore), render: Math.round(render), maintenance: meta.maintenance, api: Math.round(api), total: Math.round(total * 10) / 10, metrics: r });
  }
  out.sort((a, b) => Number(b.gates.capabilities && b.gates.zoom && b.gates.a11y && b.gates.csp && b.gates.candidateSize) - Number(a.gates.capabilities && a.gates.zoom && a.gates.a11y && a.gates.csp && a.gates.candidateSize) || b.total - a.total);
  return out;
}

const server = await serve();
const port = server.address().port;
const errors = [];
const browser = await chromium.launch({ executablePath: CHROME, args: ['--no-sandbox'] });
const page = await browser.newPage({ viewport: { width: 1000, height: 900 } });
page.on('pageerror', e => errors.push(String(e)));
try {
  await page.goto(`http://127.0.0.1:${port}/bakeoff/bakeoff.html`, { waitUntil: 'load', timeout: 20000 });
  await page.waitForFunction(() => window.__bakeoff?.ready === true, null, { timeout: 20000 });
  await page.waitForTimeout(400);
  const raw = await page.evaluate(() => window.__bakeoff.results);
  fs.mkdirSync(SCREENS, { recursive: true });
  for (const r of raw) await page.locator(`#${r.id}`).screenshot({ path: path.join(SCREENS, `${r.id}.png`) });
  const ranking = score(raw);
  const report = { generated_at: new Date().toISOString(), chrom: CHROME, viewport: '1000x900', accept_gzip: ACCEPT_GZIP, candidate_gzip: CANDIDATE_GZIP, errors, results: raw, ranking };
  fs.writeFileSync(path.join(OUT, 'BAKEOFF-CHARTS.json'), JSON.stringify(report, null, 2));
  const md = [];
  md.push('# Bake-off de gráficos — BLP-002\n');
  md.push(`Generado: ${report.generated_at} · Chromium local · viewport 1000x900\n`);
  md.push('| Candidato | Versión | Licencia | KB gzip | Render ms | A11y (señales) | Zoom | Dona | Apilada | Barras | Gates | Score |');
  md.push('|---|---|---|---:|---:|---:|---|---|---|---|---|---:|');
  for (const r of ranking) {
    md.push(`| ${r.label} | ${r.version} | ${r.license} | ${(r.gzip / 1024).toFixed(1)} | ${r.metrics.renderMs} | ${r.a11ySignals} | ${r.metrics.zoom.kind} ${r.metrics.zoom.before}/${r.metrics.zoom.after} | ${r.metrics.donut ? 'sí' : 'no'} | ${r.metrics.stacked ? 'sí' : 'no'} | ${r.metrics.bars ? 'sí' : 'no'} | ${Object.entries(r.gates).filter(([, v]) => !v).map(([k]) => k).join(', ') || 'todos'} | ${r.total} |`);
  }
  md.push('\n## Gates\n');
  md.push('- CSP: sin eval, Function ni unsafe-eval en el vendor.\n- Licencia: MIT/ISC/Apache-2.0.\n- Tamaño: candidato <= 100 KB gzip; aceptación <= 60 KB gzip.\n- A11y: al menos 6 señales accesibles (aria, title, focus, tabla).\n- Zoom: SVG clonado conserva nodos; canvas debe conservar bitmap (Chart.js falla).\n- Capacidades: dona + distribución apilada + barras.\n');
  md.push('\n## Lectura\n');
  const custom = ranking.find(r => r.id === 'custom');
  const d3 = ranking.find(r => r.id === 'd3');
  const frappe = ranking.find(r => r.id === 'frappe');
  const chartjs = ranking.find(r => r.id === 'chartjs');
  md.push(`- Custom: ${custom?.gates && Object.values(custom.gates).every(Boolean) ? 'pasa gates' : 'revisar gates'}, score ${custom?.total}.\n`);
  md.push(`- D3 modular: ${d3?.gates && Object.values(d3.gates).every(Boolean) ? 'pasa gates' : 'revisar gates'}, score ${d3?.total}.\n`);
  md.push(`- Frappe: ${frappe?.gates && Object.values(frappe.gates).every(Boolean) ? 'pasa gates' : 'revisar gates'}, score ${frappe?.total}.\n`);
  md.push(`- Chart.js: ${chartjs?.gates && Object.values(chartjs.gates).every(Boolean) ? 'pasa gates' : 'revisar gates'}, score ${chartjs?.total}.\n`);
  md.push('\nLas capturas están en `bakeoff/screens/`. El JSON completo es la fuente de verdad.\n');
  fs.writeFileSync(path.join(OUT, 'BAKEOFF-CHARTS.md'), md.join('\n'));
  console.log(JSON.stringify({ ok: errors.length === 0, errors, ranking: ranking.map(r => ({ id: r.id, total: r.total, gates: r.gates, gzip: r.gzip })) }, null, 2));
} finally {
  await browser.close();
  server.close();
}
