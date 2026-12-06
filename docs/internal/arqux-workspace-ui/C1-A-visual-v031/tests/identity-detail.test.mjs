import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app = readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');
const shared = readFileSync(new URL('../src/v5/cortex-contract.mjs', import.meta.url), 'utf8');

test('identity summary is composed from snapshot and contract counts', () => {
  assert.match(app, /function identityStats\(/);
  assert.match(app, /esc\(raw\.status\|\|'—'\)/);
  assert.match(app, /function identityCard\(/);
  assert.match(app, /sigCount\('AXM'\)/);
});

test('identity has no separate content tab; contract owns CORTEX', () => {
  assert.match(app, /id\.startsWith\('identity:'\)\)return \[\['overview','Resumen'\],\['contract','Contrato'\],\['relations','Relaciones'\]\]/);
  // BLP-005: el contrato vive en el lector global con la anatomia compartida.
  assert.match(app, /mdReaderSection\(title,subtitle,body\.html,tools\+filtersToggle\(filtersOpen,body\.active\)\)/);
});

test('identity relations are homologated and source-backed', () => {
  assert.match(app, /function identityRelations\(/);
  assert.match(app, /apiCall\(token,'identity_relations',\{agent_id:id\}\)/);
  assert.match(app, /Proyectos con participación/);
  assert.match(app, /Sesiones atribuidas/);
  assert.match(app, /Relaciones verificadas/);
  assert.doesNotMatch(app, /String\(s\.note\|\|''\)\.split\(' · '\)\[0\]/);
});
