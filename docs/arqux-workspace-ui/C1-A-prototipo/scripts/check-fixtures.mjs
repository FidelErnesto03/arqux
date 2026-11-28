import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const fixtureDir = path.join(root, 'fixtures');
const files = fs.readdirSync(fixtureDir).filter((file) => file.endsWith('.json'));

const patterns = [
  /password/i,
  /secret/i,
  /api[_-]?key/i,
  /BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY/i,
  /AKIA[0-9A-Z]{16}/,
  /\/home\//,
  /\/Users\//,
  /[A-Z]:\\Users\\/,
  /[\w.+-]+@[\w.-]+\.[a-z]{2,}/i,
  /https?:\/\//
];

const findings = [];
for (const file of files) {
  const text = fs.readFileSync(path.join(fixtureDir, file), 'utf8');
  const data = JSON.parse(text);
  const items = Array.isArray(data) ? data : [data];
  items.forEach((item, index) => {
    if (item.synthetic !== true) findings.push(`${file}[${index}]: synthetic must be true`);
  });
  for (const pattern of patterns) {
    if (pattern.test(text)) findings.push(`${file}: forbidden pattern ${pattern}`);
  }
}

if (findings.length > 0) {
  console.error('check:fixtures FAIL');
  for (const finding of findings) console.error(finding);
  process.exit(1);
}

console.log(`check:fixtures PASS files=${files.length} synthetic=true, sin datos reales/secretos`);
