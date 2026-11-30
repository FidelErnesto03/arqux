import test from 'node:test';
import assert from 'node:assert/strict';
import { LEVEL_LABEL, levelOf, buildHierarchy, renderHierarchy } from '../src/v5/relations-tree.mjs';

test('levelOf maps ids to governance levels', () => {
  assert.equal(levelOf('home'), 'workspace');
  assert.equal(levelOf('p:ARQUX'), 'project');
  assert.equal(levelOf('cycle:ARQUX/CYCLE-19'), 'cycle');
  assert.equal(levelOf('blp:ARQUX/CYCLE-19/BLP-004'), 'blueprint');
  assert.equal(levelOf('task:ARQUX/CYCLE-19/T-003'), 'task');
  assert.equal(levelOf('event:E-0001'), 'evidence');
  assert.equal(levelOf('inventory:x'), 'other');
  assert.equal(LEVEL_LABEL.cycle, 'Ciclo');
});

test('buildHierarchy nests the ancestor path and bounds current children', () => {
  const graph = {
    home: ['p:ARQUX', 'p:Manhattan'],
    'p:ARQUX': ['cycle:ARQUX/CYCLE-19', 'inventory:cycles'],
    'cycle:ARQUX/CYCLE-19': ['blp:ARQUX/CYCLE-19/BLP-004', 'blp:ARQUX/CYCLE-19/BLP-005'],
    'blp:ARQUX/CYCLE-19/BLP-004': ['task:ARQUX/CYCLE-19/T-1', 'task:ARQUX/CYCLE-19/T-2']
  };
  const all = id => (graph[id] || []).map(x => ({ id: x }));
  const nodes = buildHierarchy({ pathIds: ['home', 'p:ARQUX'], childrenOf: all, maxChildren: 1, depth: 1 });
  assert.equal(nodes.length, 1);
  assert.equal(nodes[0].id, 'home');
  assert.equal(nodes[0].kids.length, 1);
  assert.equal(nodes[0].kids[0].id, 'p:ARQUX');
  assert.equal(nodes[0].kids[0].kids.length, 1); // maxChildren=1
  assert.equal(nodes[0].kids[0].total, 2);
});

test('renderHierarchy emits accessible tree with toggles, links and load action', () => {
  const nodes = [{ id: 'p:EXPERTA', level: 'project', kids: [], total: 0 }];
  const get = id => ({ name: id === 'p:EXPERTA' ? 'EXPERTA' : id, type: 'folder' });
  const html = renderHierarchy(nodes, {
    expanded: new Set(['p:EXPERTA']),
    currentId: 'p:EXPERTA',
    get,
    icon: () => '<i></i>',
    esc: v => String(v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]),
    loadable: id => id === 'p:EXPERTA' ? 'EXPERTA' : null
  });
  assert.match(html, /role="treeitem"/);
  assert.match(html, /aria-current="page"/);
  assert.match(html, /data-go="p:EXPERTA"/);
  assert.match(html, /data-drill="EXPERTA"/);
  assert.match(html, /data-then="p:EXPERTA"/);
  assert.match(html, /Cargar/);
});

test('renderHierarchy toggles aria-expanded and groups children', () => {
  const nodes = [{ id: 'p:X', level: 'project', total: 1, kids: [{ id: 'cycle:X/C1', level: 'cycle', kids: [], total: 0 }] }];
  const get = id => ({ name: id, type: 'folder' });
  const esc = v => String(v);
  const open = renderHierarchy(nodes, { expanded: new Set(['p:X']), currentId: 'x', get, icon: () => '', esc });
  assert.match(open, /aria-expanded="true"/);
  assert.match(open, /role="group"/);
  const closed = renderHierarchy(nodes, { expanded: new Set(), currentId: 'x', get, icon: () => '', esc });
  assert.match(closed, /aria-expanded="false"/);
  assert.doesNotMatch(closed, /role="group"/);
});
