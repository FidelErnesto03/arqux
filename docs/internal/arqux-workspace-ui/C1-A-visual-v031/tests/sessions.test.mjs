import test from 'node:test';
import assert from 'node:assert/strict';
import { formatDuration, mergeIntervals, normalizeSessionSets, sessionStats, renderSessionsPanel } from '../src/v5/sessions.mjs';

const rows = [
  { project: 'ARQUX', ref: 'SES-A', opened: '2026-11-01T10:00:00Z', blocks: 1, closedSeconds: 100, openSeconds: 0, open: false, intervals: [{ start_epoch: 0, end_epoch: 100 }] },
  { project: 'ARQUX', ref: 'SES-B', opened: '2026-11-02T10:00:00Z', blocks: 2, closedSeconds: 100, openSeconds: 0, open: false, intervals: [{ start_epoch: 50, end_epoch: 150 }] },
  { project: 'MANHATTAN', ref: 'SES-C', opened: '2026-11-03T10:00:00Z', blocks: 1, closedSeconds: 0, openSeconds: 500, open: true, intervals: [] },
];

test('formatDuration keeps seconds, minutes and hours readable', () => {
  assert.equal(formatDuration(12), '12 s');
  assert.equal(formatDuration(150), '3 min');
  assert.equal(formatDuration(3600), '1 h');
  assert.equal(formatDuration(5400), '1 h 30 m');
  assert.equal(formatDuration(null), '—');
});

test('mergeIntervals unions overlapping intervals', () => {
  assert.deepEqual(mergeIntervals([{ start_epoch: 10, end_epoch: 20 }, { start_epoch: 15, end_epoch: 30 }, { start_epoch: 40, end_epoch: 50 }]), [[10, 30], [40, 50]]);
});

test('sessionStats separates closed union from open windows', () => {
  const s = sessionStats(rows);
  assert.equal(s.count, 3);
  assert.equal(s.closedCount, 2);
  assert.equal(s.openCount, 1);
  assert.equal(s.closedSeconds, 150);
  assert.equal(s.median, 100);
  assert.equal(s.projects, 2);
  assert.equal(s.buckets[0].count, 2);
  assert.equal(s.buckets[1].count, 0);
});

test('normalizeSessionSets maps handler output without inventing fields', () => {
  const out = normalizeSessionSets([{ project: 'ARQUX', data: { sessions: [{ session_ref: 'S1', opened: '2026-11-01T10:00:00Z', blocks: 2, total: { closed_seconds: 10, open_elapsed_seconds: 0, open_block_count: 0, merged: [] } }] } }]);
  assert.equal(out.length, 1);
  assert.equal(out[0].ref, 'S1');
  assert.equal(out[0].closedSeconds, 10);
  assert.equal(out[0].open, false);
});

test('renderSessionsPanel uses one reference row, one bar and folded detail', () => {
  const html = renderSessionsPanel(sessionStats(rows), { level: 'workspace', rows, at: '2026-11-30T10:00:00Z' });
  assert.match(html, /Actividad de sesiones del workspace/);
  assert.match(html, /tiempo cerrado/);
  assert.match(html, /mediana por sesión/);
  assert.match(html, /<details class="sessiondetail">/);
  assert.equal((html.match(/class="sbar"/g) || []).length, 1);
  assert.match(html, /SES-C/);
  assert.match(html, /Abierta/);
  assert.match(html, /Sesiones sin timelog: no suministrado/);
});
