import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app = readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');

test('identity relations reuse the project hierarchy renderer', () => {
  assert.match(app, /renderHierarchy\(treeNodes/);
  assert.match(app, /class="reltree" role="tree"/);
});

test('project participation is a horizontal top-5 bar chart with a grouped rest', () => {
  assert.match(app, /const ranked=\[\.\.\.projects\]\.sort\(\(a,b\)=>b\.sessions-a\.sessions\)/);
  assert.match(app, /label:'Otros proyectos'/);
  assert.match(app, /class="comparebars" data-chart="Sesiones por proyecto"/);
});

test('HCORTEX omissions are explained as profile-only exclusions', () => {
  assert.match(app, /Entradas que HCORTEX no muestra/);
  assert.match(app, /siguen siendo parte del contrato/);
  assert.match(app, /Ver todas en Curado/);
});
