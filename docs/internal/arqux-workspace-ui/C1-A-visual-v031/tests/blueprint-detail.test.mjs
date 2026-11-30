import test from 'node:test';
import assert from 'node:assert/strict';
import { parseBlueprintDetail, evidenceSummary, resolutionCoverage } from '../src/v5/blueprint-detail.mjs';

const content = `# BLP-999: Contrato de prueba

<!-- BLP:12 -->
## §12: Criterios de Aceptación

- [x] **AC-01:** Primer criterio
  > [2026-11-30T10:00:00Z] Verificado: comando X
- [ ] **AC-02:** Segundo criterio
- [ ] **AC-03:** Tercer criterio
  > pendiente de ejecución
<!-- /BLP:12 -->

<!-- BLP:14 -->
## §14: Tareas

- [x] **T-1.1:** Primera tarea
  > [2026-11-30T11:00:00Z] done @Alfred — evidencia uno
  > segunda línea de resolución
- [ ] **T-1.2:** Segunda tarea
- [x] **T-2.1:** Tercera tarea
  > done con evidencia
<!-- /BLP:14 -->
`;

test('parses tasks and acceptance criteria with state, counts and resolution notes', () => {
  const d = parseBlueprintDetail(content);
  assert.equal(d.title, 'BLP-999: Contrato de prueba');
  assert.equal(d.tasks.length, 3);
  assert.equal(d.acs.length, 3);
  assert.deepEqual(d.tasks.map(t => [t.id, t.done]), [['T-1.1', true], ['T-1.2', false], ['T-2.1', true]]);
  assert.deepEqual(d.acs.map(a => [a.id, a.done]), [['AC-01', true], ['AC-02', false], ['AC-03', false]]);
  assert.equal(d.tasks[0].notes.length, 2);
  assert.match(d.tasks[0].notes[0], /evidencia uno/);
  assert.match(d.acs[0].notes[0], /Verificado/);
  assert.equal(d.tasks[1].notes.length, 0);
});

test('handles missing sections and markdown without markers', () => {
  const md = `# BLP-001: Sin marcas\n\n## §14: Tareas\n\n- [x] **T-1.1:** única\n`;
  const d = parseBlueprintDetail(md);
  assert.equal(d.tasks.length, 1);
  assert.equal(d.tasks[0].done, true);
  assert.equal(d.acs.length, 0);
  assert.equal(parseBlueprintDetail('').tasks.length, 0);
  assert.equal(parseBlueprintDetail(null).acs.length, 0);
});

test('evidence summary splits on sentence boundaries and coverage counts notes', () => {
  assert.deepEqual(evidenceSummary('Uno. Dos; Tres'), ['Uno.', 'Dos;', 'Tres']);
  assert.deepEqual(evidenceSummary(''), []);
  const cov = resolutionCoverage(
    [{ id: 'T-1', notes: ['ok'] }, { id: 'T-2', notes: [] }],
    [{ id: 'AC-1', notes: ['v'] }, { id: 'AC-2', notes: [] }, { id: 'AC-3', notes: [] }]
  );
  assert.deepEqual(cov, { tasksWithNotes: 1, tasksTotal: 2, acsWithNotes: 1, acsTotal: 3, missingTasks: ['T-2'], missingAcs: ['AC-2', 'AC-3'] });
});

test('supports in_progress marker without inventing done state', () => {
  const d = parseBlueprintDetail('<!-- BLP:14 -->\n- [~] **T-1.1:** en curso\n<!-- /BLP:14 -->');
  assert.equal(d.tasks[0].done, false);
  assert.equal(d.tasks[0].state, 'in_progress');
});
