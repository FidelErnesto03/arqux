import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const file = path.join(root, 'SNAPSHOT', 'snapshot.json');
const text = fs.readFileSync(file, 'utf8');
const data = JSON.parse(text);
const findings = [];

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
for (const pattern of patterns) {
  if (pattern.test(text)) findings.push(`forbidden pattern ${pattern}`);
}
if (!data.workspace || !data.arqUX || !Array.isArray(data.projects)) findings.push('missing snapshot shape');
if (data.projects.length < 20) findings.push('project matrix too small');
if (!data.drift || data.drift.length < 5) findings.push('drift cases missing');
if (!data.sessions || !data.sessions[0] || data.sessions[0].total_seconds !== null) findings.push('session open semantics missing');

if (findings.length) {
  console.error('check:fixtures FAIL');
  for (const finding of findings) console.error(finding);
  process.exit(1);
}
console.log(`check:fixtures PASS snapshot=${data.generated_at} projects=${data.projects.length} drift=${data.drift.length} sin paths/secretos`);
