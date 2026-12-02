import test from 'node:test';
import assert from 'node:assert/strict';
import {
  confidenceGroups,
  confidenceView,
  confidenceSeverityLabel,
  confidenceGroupLabel,
} from '../src/v5/audit-state.mjs';

const l02 = {
  id: 'L-02',
  kind: 'foco-stale',
  severity: 'decision',
  title: 'La sesión apunta a un ciclo que ya no está abierto',
  summary: 'El puntero de sesión dice CYCLE-16, pero Mesa_de_entrada_AI tiene CYCLE-01 abierto.',
  impact: 'Navegación y cobertura de Mesa_de_entrada_AI. No corrompe datos.',
  action: 'Re-bindear la sesión al ciclo abierto.',
  owner: 'session',
  technical_detail: 'L-02 · foco-stale · SES002 · pointer=CYCLE-16 · open=CYCLE-01',
  detail: 'Contexto de sesión en CYCLE-16 (no abierto); abiertos: CYCLE-01',
};

const l03 = {
  id: 'L-03',
  kind: 'registro',
  severity: 'false-positive',
  title: 'El chequeo del índice de proyectos está desactualizado',
  summary: 'El chequeo busca un índice que ya no se usa. El registro actual contiene 24 proyectos.',
  impact: 'Ninguno sobre los datos; es un falso positivo del chequeo.',
  action: 'Nada de tu parte. Se corrige en el health check.',
  owner: 'product',
  technical_detail: 'L-03 · registro · projects_index retirado · REGISTRY=24',
  detail: 'projects_index ausente en meta-brain — reconciliación incompleta',
};

test('confidenceView preserves the human contract', () => {
  const v = confidenceView(l02);
  assert.equal(v.severity, 'decision');
  assert.equal(v.label, 'Requiere decisión');
  assert.equal(v.title, l02.title);
  assert.equal(v.summary, l02.summary);
  assert.equal(v.impact, l02.impact);
  assert.equal(v.action, l02.action);
  assert.equal(v.ownerLabel, 'Sesión / ejecución dueña');
  assert.equal(v.technical, l02.technical_detail);
});

test('confidenceView falls back without inventing a cause', () => {
  const v = confidenceView({ id: 'L-99', kind: 'nuevo', detail: 'Detalle crudo' });
  assert.equal(v.severity, 'info');
  assert.equal(v.label, 'Informativo');
  assert.equal(v.title, 'L-99 · nuevo');
  assert.equal(v.summary, 'Detalle crudo');
  assert.equal(v.action, '');
  assert.equal(v.ownerLabel, 'Sin dueño');
});

test('confidenceGroups orders decision before false-positive and keeps labels', () => {
  const groups = confidenceGroups([l03, l02]);
  assert.deepEqual(groups.map(g => g.severity), ['decision', 'false-positive']);
  assert.equal(groups[0].label, 'Requiere tu decisión');
  assert.equal(groups[1].label, 'Solo información · chequeo a corregir');
  assert.equal(groups[0].items[0].id, 'L-02');
  assert.equal(groups[1].items[0].id, 'L-03');
});

test('severity and group labels are explicit', () => {
  assert.equal(confidenceSeverityLabel('false-positive'), 'Falso positivo');
  assert.equal(confidenceSeverityLabel('unknown'), 'Informativo');
  assert.equal(confidenceGroupLabel('false-positive'), 'Solo información · chequeo a corregir');
  assert.equal(confidenceGroupLabel('unknown'), 'Solo información');
});

test('the first layer does not expose implementation jargon', () => {
  for (const v of [confidenceView(l02), confidenceView(l03)]) {
    assert.doesNotMatch(v.title, /foco-stale|projects_index|WRK|meta-brain/);
    assert.doesNotMatch(v.summary, /foco-stale|projects_index|WRK|meta-brain/);
    assert.doesNotMatch(v.action, /foco-stale|projects_index|WRK|meta-brain/);
  }
  assert.match(confidenceView(l03).technical, /projects_index/);
});
