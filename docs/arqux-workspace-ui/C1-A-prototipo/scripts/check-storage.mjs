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

const patterns = [
  /localStorage/,
  /sessionStorage/,
  /document\.cookie/,
  /\bindexedDB\b/,
  /serviceWorker/,
  /sendBeacon/,
  /\bgtag\b/,
  /\banalytics\b/,
  /\btelemetry\b/
];

const findings = [];
for (const file of files) {
  const lines = fs.readFileSync(file, 'utf8').split('\n');
  lines.forEach((line, index) => {
    for (const pattern of patterns) {
      if (pattern.test(line)) findings.push(`${path.relative(root, file)}:${index + 1}: ${line.trim()}`);
    }
  });
}

if (findings.length > 0) {
  console.error('check:storage FAIL');
  for (const finding of findings) console.error(finding);
  process.exit(1);
}

console.log(`check:storage PASS files=${files.length} (sin persistencia ni telemetría)`);
