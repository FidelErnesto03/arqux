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
  if (/\.(mjs|js)$/.test(target)) files.push(target);
}

walk(path.join(root, 'src'));

/* The ONLY authorised innerHTML sink is mount() in src/safe-html.mjs.
 * Every view builds escaped strings via esc() and returns them through
 * raw(); raw() anywhere else, or any direct DOM-HTML API, is a failure. */
const SINK = 'src/safe-html.mjs';
const sinkText = fs.readFileSync(path.join(root, SINK), 'utf8');
const patterns = [
  /innerHTML/,
  /outerHTML/,
  /insertAdjacentHTML/,
  /document\.write/,
  /\beval\s*\(/,
  /new\s+Function/,
  /javascript:/,
  /data:text\/html/
];

const findings = [];
for (const file of files) {
  const rel = path.relative(root, file);
  const lines = fs.readFileSync(file, 'utf8').split('\n');
  lines.forEach((line, index) => {
    for (const pattern of patterns) {
      if (pattern.test(line)) {
        if (rel === SINK && /innerHTML/.test(pattern) && !/outerHTML|insertAdjacentHTML/.test(pattern)) continue;
        findings.push(`${rel}:${index + 1}: ${line.trim()}`);
      }
    }
  });
  lines.forEach((line, index) => {
    if (rel !== SINK && /\braw\(/.test(line) && !/mount\(/.test(line)) {
      findings.push(`${rel}:${index + 1}: raw() solo permitido dentro de mount()`);
    }
  });
}

if (!/element\.innerHTML = markup/.test(sinkText)) {
  findings.push(`${SINK}: mount() no longer performs the single innerHTML sink`);
}
if (!/escapeText/.test(sinkText)) {
  findings.push(`${SINK}: mount() must escape non-raw input`);
}

if (findings.length > 0) {
  console.error('check:render FAIL');
  for (const finding of findings) console.error(finding);
  process.exit(1);
}

console.log(`check:render PASS files=${files.length} (único sink HTML: ${SINK}; todo interpolación pasa por esc())`);
