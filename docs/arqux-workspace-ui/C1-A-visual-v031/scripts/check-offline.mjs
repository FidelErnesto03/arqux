// DEPRECATED (BLP-010 hygiene): puerta heredada de C1-A-prototipo (V4, 100% offline).
// Prohíbe todo fetch()/XHR/WebSocket, lo cual es incompatible POR DISEÑO con C1-B,
// que requiere lectura viva al servidor embebido (connect-src 'self').
// Se conserva como referencia histórica; NO es una puerta válida para C1-B/V6.
// Sucesor: no aplica — la validación offline fue sustituida por los harnesses V6 (cdp/serve_ui).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const files = [];

function walk(target) {
  const stat = fs.statSync(target);
  if (stat.isDirectory()) {
    for (const entry of fs.readdirSync(target)) walk(path.join(target, entry));
    return;
  }
  if (/\.(mjs|js|css|html)$/.test(target)) files.push(target);
}

for (const target of ['index.html', 'styles', 'src']) {
  walk(path.join(root, target));
}

const patterns = [
  /\bfetch\s*\(/,
  /XMLHttpRequest/,
  /WebSocket/,
  /EventSource/,
  /sendBeacon/,
  /https?:\/\//,
  /@import\s+url\(\s*['"]?https?:/
];

const findings = [];
for (const file of files) {
  const lines = fs.readFileSync(file, 'utf8').split('\n');
  lines.forEach((line, index) => {
    if (line.includes('http://www.w3.org/2000/svg')) return;
    for (const pattern of patterns) {
      if (pattern.test(line)) {
        findings.push(`${path.relative(root, file)}:${index + 1}: ${line.trim()}`);
      }
    }
  });
}

const indexHtml = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
// unsafe-eval is always forbidden. unsafe-inline is tolerated ONLY inside
// style-src (the v4 pattern positions nodes/bars via inline style attributes);
// script-src must remain strict.
const cspMeta = (indexHtml.match(/Content-Security-Policy" content="([^"]+)"/) || [])[1] || '';
if (/unsafe-eval/.test(indexHtml)) {
  findings.push('index.html: CSP contains unsafe-eval');
}
if (/script-src[^;]*unsafe-inline/.test(cspMeta)) {
  findings.push('index.html: script-src must not allow unsafe-inline');
}

if (findings.length > 0) {
  console.error('check:offline FAIL');
  for (const finding of findings) console.error(finding);
  process.exit(1);
}

console.log(`check:offline PASS files=${files.length} (sin red/CDN en runtime)`);
