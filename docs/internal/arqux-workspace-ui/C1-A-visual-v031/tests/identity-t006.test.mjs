import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app = readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');
const model = readFileSync(new URL('../src/v5/model.mjs', import.meta.url), 'utf8');

test('UX-01/05: summary owns weight and participation indicators', () => {
  assert.match(app, /const weight=c\?panel\('Mapa de peso',identityWeightBody\(c\)\)/);
  assert.match(app, /function identityCard\(/);
  assert.match(app, /function identityParticipation\(/);
  assert.match(app, /Sesiones atribuidas/);
  assert.match(app, /Sesiones por proyecto/);
});

test('UX-02: contract is collapsible inside the global markdown reader', () => {
  assert.match(app, /mdReaderSection\('Contrato curado'/);
  assert.match(app, /data-idsec=/);
  assert.match(app, /contract-section-body/);
  assert.match(app, /aria-expanded=/);
});

test('UX-03: entry edit is confirmed, diffed and posted to the governed endpoint', () => {
  assert.match(app, /data-idedit=/);
  assert.match(app, /id="identityConfirm"/);
  assert.match(app, /apiPost\(token,'identity_entry_update'/);
  assert.match(model, /export async function apiPost/);
});

test('UX-04: relations use identity_relations and project participation', () => {
  assert.match(app, /apiCall\(token,'identity_relations',\{agent_id:id\}\)/);
  assert.match(app, /Proyectos con participación/);
  assert.match(app, /Relaciones verificadas/);
});
