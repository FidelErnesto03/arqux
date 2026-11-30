import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { LEVEL_ORDER, KPI_ORDER, levelRank, orderKeys, orderHtml } from '../src/v5/hierarchy.mjs';

test('level order is the single canonical hierarchy', () => {
  assert.deepEqual(LEVEL_ORDER, ['project', 'cycle', 'blueprint', 'task', 'evidence']);
  assert.equal(levelRank('project'), 0);
  assert.equal(levelRank('evidence'), 4);
  assert.equal(levelRank('unknown'), LEVEL_ORDER.length);
});

test('orderKeys applies canonical order and appends unknown keys additively', () => {
  assert.deepEqual(orderKeys('home', ['health', 'tasks', 'projects', 'cycles', 'blueprints']), ['projects', 'cycles', 'blueprints', 'tasks', 'health']);
  assert.deepEqual(orderKeys('project', ['knowledge', 'blueprints', 'tasks', 'cycles']), ['knowledge', 'cycles', 'blueprints', 'tasks']);
  assert.deepEqual(orderKeys('cycle', ['gate', 'tasks', 'blueprints']), ['blueprints', 'tasks', 'gate']);
  assert.deepEqual(orderKeys('home', ['health', 'extra', 'projects']), ['projects', 'health', 'extra']);
  assert.deepEqual(orderKeys('unknown', ['a', 'b']), ['a', 'b']);
  assert.deepEqual(KPI_ORDER.blueprint, []);
});

test('orderHtml renders widgets in canonical order from a key map', () => {
  const byKey = { tasks: '<b>T</b>', blueprints: '<b>B</b>', cycles: '<b>C</b>', knowledge: '<b>K</b>' };
  assert.equal(orderHtml('project', byKey), '<b>K</b><b>C</b><b>B</b><b>T</b>');
});

test('views consume the hierarchy module instead of hardcoding card order', () => {
  const app = fs.readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');
  assert.match(app, /import \{ orderHtml, LEVEL_ORDER \} from '\.\/hierarchy\.mjs'/);
  for (const level of ['home', 'project']) {
    assert.match(app, new RegExp(`orderHtml\\('${level}'`), `missing orderHtml(${level})`);
  }
  assert.match(app, /Ficha de ciclo/);
  assert.doesNotMatch(app, /donutCard\('Blueprints'[^]{0,80}\$\{donutCard\('Tareas'[^]{0,400}\$\{donutCard\('Ciclos'/);
});
