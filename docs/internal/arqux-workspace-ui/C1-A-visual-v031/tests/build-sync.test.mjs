import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const pairs = [
  ['src/v5/app.mjs', 'dist/src/v5/app.mjs'],
  ['src/v5/vendor/md.mjs', 'dist/src/v5/vendor/md.mjs'],
  ['styles/workbench-v5.css', 'dist/styles/workbench-v5.css'],
];

test('served dist is the same build as src (no stale UI)', () => {
  for (const [src, dist] of pairs) {
    assert.ok(
      existsSync(join(root, dist)),
      `${dist} is missing; run npm run build:v5 before testing`,
    );
    assert.equal(
      readFileSync(join(root, dist), 'utf8'),
      readFileSync(join(root, src), 'utf8'),
      `${dist} is stale; run npm run build:v5`,
    );
  }
});
