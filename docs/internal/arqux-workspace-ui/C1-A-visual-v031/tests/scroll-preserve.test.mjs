import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app = readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');

test('same-view renders preserve the reading position', () => {
  assert.match(app, /sameView=lastRenderedId===cur\(\)\.id&&lastRenderedView===cur\(\)\.view/);
  assert.match(app, /Math\.max\(liveScroll,Number\(cur\(\)\.scroll\)\|\|0\)/);
  assert.match(app, /\$\('content'\)\.scrollTop=scrollTarget/);
});
