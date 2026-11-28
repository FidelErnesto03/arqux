import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { validateFixtures, adaptWorkspace, buildGraph } from '../src/dto.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = (name) => JSON.parse(fs.readFileSync(path.join(root, 'fixtures', name), 'utf8'));

const data = {
  workspace: read('workspace.json'),
  cycles: read('cycles.json'),
  blps: read('blps.json'),
  decisions: read('decisions.json'),
  evidence: read('evidence.json'),
  loops: read('loops.json'),
  scenarios: read('wf-scenarios.json')
};

test('fixtures validate and are synthetic', () => {
  const result = validateFixtures(data);
  assert.equal(result.ok, true, result.errors.join('; '));
  assert.equal(result.counts.scenarios, 10);
});

test('adaptWorkspace computes counts', () => {
  const viewModel = adaptWorkspace(data);
  assert.equal(viewModel.counts.cycles, 2);
  assert.equal(viewModel.counts.blps, 3);
  assert.equal(viewModel.counts.pendingDecisions, 2);
  assert.equal(viewModel.counts.scenarios, 10);
});

test('buildGraph includes workspace, project, cycles and BLPs', () => {
  const graph = buildGraph(data);
  assert.equal(graph.nodes.length, 7);
  assert.equal(graph.edges.length, 6);
  assert.ok(graph.nodes.every((node) => node.label));
});

test('suspicious fixture content is rejected', () => {
  const bad = { ...data, workspace: { ...data.workspace, name: '/home/real-workspace' } };
  const result = validateFixtures(bad);
  assert.equal(result.ok, false);
  assert.ok(result.errors.some((error) => error.includes('suspicious')));
});
