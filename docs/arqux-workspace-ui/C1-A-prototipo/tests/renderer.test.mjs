import test from 'node:test';
import assert from 'node:assert/strict';
import { createRenderer, SUPPORTED_RENDERERS } from '../src/renderers/renderer-adapter.mjs';
import { layoutGraph, findNodeInDirection } from '../src/layout.mjs';

test('renderer adapter exposes SVG and Canvas', () => {
  assert.deepEqual(SUPPORTED_RENDERERS, ['svg', 'canvas']);
  assert.equal(createRenderer('svg').name, 'svg');
  assert.equal(createRenderer('canvas').name, 'canvas');
  assert.throws(() => createRenderer('unknown'));
});

test('renderer adapters share the same swap contract', () => {
  for (const kind of ['svg', 'canvas']) {
    const renderer = createRenderer(kind);
    assert.equal(renderer.name, kind);
    assert.equal(typeof renderer.mount, 'function');
    assert.equal(typeof renderer.destroy, 'function');
  }
});

test('layout assigns finite positions to every node', () => {
  const graph = {
    nodes: [
      { id: 'a', type: 'workspace' },
      { id: 'b', type: 'project' },
      { id: 'c', type: 'cycle', parent: 'b' },
      { id: 'd', type: 'blp', parent: 'c' }
    ],
    edges: [
      { from: 'a', to: 'b' },
      { from: 'b', to: 'c' },
      { from: 'c', to: 'd' }
    ]
  };
  const output = layoutGraph(graph);
  assert.ok(output.nodes.every((node) => Number.isFinite(node.x) && Number.isFinite(node.y)));
  assert.equal(output.edges.length, 3);
});

test('keyboard direction finds nearest node', () => {
  const nodes = [
    { id: 'a', x: 0, y: 0 },
    { id: 'b', x: 100, y: 0 },
    { id: 'c', x: 0, y: 100 }
  ];
  assert.equal(findNodeInDirection(nodes, 'a', 'right'), 'b');
  assert.equal(findNodeInDirection(nodes, 'a', 'down'), 'c');
});
