import test from 'node:test';
import assert from 'node:assert/strict';
import { validateLoop, previewLoop } from '../src/loops.mjs';

test('valid loop preview is ephemeral and never writes CORTEX', () => {
  const output = previewLoop({
    name: 'Loop demo',
    trigger: 'manual',
    condition: 'BLP en progreso',
    action: 'revisar',
    schedule: ''
  });
  assert.equal(output.ok, true);
  assert.equal(output.persisted, false);
  assert.equal(output.writesCortex, false);
  assert.match(output.json, /Loop demo/);
});

test('invalid loop reports missing fields', () => {
  const errors = validateLoop({ name: '', trigger: 'bad', action: '' });
  assert.ok(errors.length >= 3);
});

test('schedule trigger requires schedule', () => {
  const errors = validateLoop({ name: 'x', trigger: 'schedule', action: 'y' });
  assert.ok(errors.some((error) => error.includes('schedule')));
});
