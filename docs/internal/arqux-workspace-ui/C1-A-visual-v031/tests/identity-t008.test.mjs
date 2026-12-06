import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app = readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');
const shared = readFileSync(new URL('../src/v5/cortex-contract.mjs', import.meta.url), 'utf8');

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
  // El aviso ya no remite a una vista «Curado» que no existe.
  assert.doesNotMatch(app, /Ver todas en Curado/);
  assert.match(app, /La vista de contrato incluye todas las entradas/);
});
