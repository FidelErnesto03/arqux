import test from 'node:test';
import assert from 'node:assert/strict';
import { redactValue, redactText, rawText } from '../src/v5/redact.mjs';
import { sessionView, renderSessionFicha } from '../src/v5/session-detail.mjs';
import { eventFields, renderEventFicha } from '../src/v5/event-detail.mjs';
import { entryFields, renderKnowledgeEntry, renderSkillFicha, renderLoopFicha } from '../src/v5/knowledge-detail.mjs';

const status = { session_ref: 'SES026', state: 'open', agent: 'alfred', project: 'ARQUX', scope: 'CYCLE-19', opened_at: '2026-11-30T12:18:43Z', timelog: 'SES026.cortex', source: 'session_identity' };
const timelog = {
  session_ref: 'SES026',
  blocks: [
    { block_id: 'session_SES026', start: '2026-11-30T12:18:44Z', end: '', duration_seconds: null, elapsed_seconds: 3600, elapsed_is_window: true, flags: ['open'], state: 'open' },
    { block_id: 'task_T_001', start: '2026-11-30T13:00:00Z', end: '2026-11-30T13:10:00Z', duration_seconds: 600, flags: [], state: 'closed' },
  ],
  total: { closed_seconds: 600, open_elapsed_seconds: 3600, open_block_count: 1 },
};

test('redaction removes sensitive keys and keeps safe fields', () => {
  const out = redactValue({ session_ref: 'SES026', token: 'abc', nested: { password: 'x', value: 1 } });
  assert.equal(out.token, '[redactado]');
  assert.equal(out.nested.password, '[redactado]');
  assert.equal(out.session_ref, 'SES026');
  assert.match(rawText({ secret: 'x' }), /redactado/);
  assert.equal(redactText('Bearer abc.def'), 'Bearer [redactado]');
  assert.match(redactText('token=abc123'), /redactado/);
  assert.match(redactText('sk-1234567890abcdef'), /redactado/);
  assert.match(redactText('https://x.test/?token=abc&x=1'), /token=\[redactado\]/);
});

test('session ficha shows blocks, closed time and window without calling it productive', () => {
  const v = sessionView(status, timelog);
  assert.equal(v.open, true);
  assert.equal(v.closedSeconds, 600);
  const html = renderSessionFicha(status, timelog, { project: 'ARQUX' });
  assert.match(html, /SES026/);
  assert.match(html, /session_SES026/);
  assert.match(html, /ventana/);
  assert.match(html, /no es tiempo productivo/);
  assert.equal((html.match(/class="bp-item session-block/g) || []).length, 2);
  assert.match(html, /Ver registro original/);
});

test('event ficha uses real task/ts/ses_ref fields and folds raw', () => {
  const ev = { id: 'SES026-E0032', kind: 'task_complete', agent: 'Alfred', task: 'T-002', cycle: 'CYCLE-19', ts: '2026-11-30T13:19:31Z', ses_ref: 'SES026', payload: 'Trabajo verificado' };
  assert.equal(eventFields(ev).task, 'T-002');
  assert.equal(eventFields(ev).ts, '2026-11-30T13:19:31Z');
  const html = renderEventFicha(ev, { linksHtml: '<button>Contexto</button>' });
  assert.match(html, /SES026-E0032/);
  assert.match(html, /T-002/);
  assert.match(html, /2026/);
  assert.match(html, /Trabajo verificado/);
  assert.match(html, /Contexto/);
  assert.match(html, /Ver registro original/);
});

test('knowledge entries render only supplied semantic fields', () => {
  const fields = entryFields('LNG', { type: 'design', lesson: 'Lección', cause: 'Causa', prevention: 'Prevención' });
  assert.deepEqual(fields.map(f => f.key), ['type', 'lesson', 'cause', 'prevention']);
  const html = renderKnowledgeEntry('LNG', { name: 'LNG:demo', value: { type: 'design', lesson: 'Lección', cause: 'Causa', prevention: 'Prevención' } });
  assert.match(html, /LNG:demo/);
  assert.match(html, /Prevención/);
  assert.match(html, /Ver registro original/);
  assert.match(renderLoopFicha({ name: 'loop', state: 'active', next: 'seguir', recurrence: 'session' }), /recurrence/);
  assert.match(renderSkillFicha({ name: 'skill' }, '<p>Contenido</p>', { size: 10 }), /Contenido/);
});
