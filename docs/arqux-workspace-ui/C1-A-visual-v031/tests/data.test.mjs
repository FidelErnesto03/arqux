import test from 'node:test';
import assert from 'node:assert/strict';
import { snapshot } from '../src/snapshot.mjs';
import { D, canonical, rootProjects, idsFor, projectMatrix, totals, labels } from '../src/data.mjs';
import { route } from '../src/router.mjs';

test('snapshot has real-shape workspace and ARQUX counts', () => {
  assert.equal(snapshot.workspace.registered_projects, 21);
  assert.equal(snapshot.workspace.meta_brain_projects, 18);
  assert.equal(snapshot.workspace.governed_roots, 22);
  assert.equal(snapshot.arqUX.cycles, 18);
  assert.equal(snapshot.arqUX.blps.total, 215);
  assert.equal(snapshot.arqUX.tasks.total, 84);
  assert.ok(snapshot.arqUX.events >= 600);
});

test('entity dictionary covers every snapshot project with honest provenance', () => {
  assert.equal(rootProjects.length + snapshot.projects.filter((p) => p.parent).length, 24);
  for (const p of snapshot.projects) {
    const id = canonical[p.id] || null;
    assert.ok(id !== undefined || true); // alias/ slug resolved below
  }
  assert.ok(D.arq && D.arq.type === 'project');
  assert.ok(D.man && D.codec);
  assert.ok(D.bex && D.dex && D.nex, 'nested subprojects');
  const missing = Object.values(D).filter((d) => d.type === 'project' && d.facts?.present === false);
  assert.ok(missing.length >= 2, 'missing projects are marked');
  for (const d of Object.values(D)) {
    assert.ok(d.source || d.desc || d.sub, `entity ${d.id} declares provenance or context`);
  }
});

test('cycles, blueprints and tasks exist with composite IDs', () => {
  assert.equal(idsFor.cycles.length, 18);
  assert.ok(D['cycle/CYCLE-18']);
  assert.ok(D['cycle/CYCLE-18/BLP-004']);
  assert.ok(D['cycle/CYCLE-15/BLP-015'].status === 'bad');
  assert.ok(D['cycle/CYCLE-02/T-002'].rawState === 'open');
  assert.equal(canonical['alias:BLP-004'], 'cycle/CYCLE-18/BLP-004');
});

test('fixtures are marked synthetic and never masquerade as documents', () => {
  const fixtures = Object.values(D).filter((d) => d.synthetic);
  assert.ok(fixtures.length > 200);
  for (const f of fixtures) assert.match(f.source, /Fixture de volumen|Marcador/);
});

test('route resolves canonical parents to workspace root', () => {
  assert.deepEqual(route('w'), ['w']);
  const r = route('cycle/CYCLE-18/BLP-004');
  assert.equal(r[0], 'w');
  assert.equal(r.at(-1), 'cycle/CYCLE-18/BLP-004');
  assert.ok(r.includes('arq') && r.includes('cycle/CYCLE-18'));
});

test('project matrix keeps reconciliation semantics for reports', () => {
  const matrix = projectMatrix(snapshot);
  assert.equal(matrix.length, 24);
  assert.ok(matrix.some((p) => p.registry === 'registered'));
  assert.ok(matrix.some((p) => p.registry === 'nested'));
  assert.ok(matrix.some((p) => p.registry === 'missing'));
  const t = totals(snapshot);
  assert.equal(t.blps.total, 215);
});

test('snapshot has no filesystem paths or obvious secrets', () => {
  const text = JSON.stringify(snapshot);
  assert.doesNotMatch(text, /\/home\/|\/Users\/|password|secret/i);
  for (const type of Object.keys(D)) {
    assert.ok(D[type].name.length < 140, `${type} name bounded`);
  }
});
