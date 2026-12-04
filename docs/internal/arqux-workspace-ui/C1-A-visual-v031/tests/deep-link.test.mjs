import test from 'node:test';
import assert from 'node:assert/strict';
import { parseIssueLink } from '../src/v5/deep-link.mjs';

test('deep link parses hash issue link', () => {
  assert.deepEqual(parseIssueLink('#issue/Manhattan/2026-12-03-foo', ''), {
    scope: 'Manhattan',
    id: '2026-12-03-foo',
  });
  assert.deepEqual(parseIssueLink('#issue/EXPERTA%2Fsub/ABC-1', ''), {
    scope: 'EXPERTA/sub',
    id: 'ABC-1',
  });
});

test('deep link parses query link', () => {
  assert.deepEqual(parseIssueLink('', '?scope=ARQUX&issue=2026-12-03-bar'), {
    scope: 'ARQUX',
    id: '2026-12-03-bar',
  });
});

test('deep link refuses incomplete links', () => {
  assert.equal(parseIssueLink('#issue/ARQUX', ''), null);
  assert.equal(parseIssueLink('', '?issue=only-id'), null);
  assert.equal(parseIssueLink('#inicio', ''), null);
});
