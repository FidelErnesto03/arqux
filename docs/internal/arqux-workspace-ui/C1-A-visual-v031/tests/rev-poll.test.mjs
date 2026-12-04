import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app = readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');

test('workbench polls the lightweight revision endpoint', () => {
  assert.match(app, /apiCall\(token,'rev',\{\}\)/);
  assert.match(app, /setInterval\(checkRevision,8000\)/);
});

test('revision triggers a full refresh that re-drills the active project', () => {
  assert.match(app, /Cambios detectados; actualizando…/);
  assert.match(app, /refreshAll\(\)/);
});

test('revision is checked on focus and visibility return', () => {
  assert.match(app, /addEventListener\('focus',\(\)=>\{checkRevision\(\)\}\)/);
  assert.match(app, /visibilitychange/);
  assert.match(app, /if\(!document\.hidden\)checkRevision\(\)/);
});
