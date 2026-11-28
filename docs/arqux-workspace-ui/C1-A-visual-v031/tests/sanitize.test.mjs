import test from 'node:test';
import assert from 'node:assert/strict';
import { escapeText, sanitizeLabel, isSafeUrl, assertSafeUrl, safeJson } from '../src/security/sanitize.mjs';

test('escapeText escapes HTML characters', () => {
  assert.equal(escapeText('<b>&"'), '&lt;b&gt;&amp;&quot;');
});

test('sanitizeLabel removes control chars and collapses spaces', () => {
  assert.equal(sanitizeLabel('  a\n b  '), 'a b');
});

test('isSafeUrl allows https and rejects javascript/data', () => {
  assert.equal(isSafeUrl('https://example.test/path'), true);
  assert.equal(isSafeUrl('javascript:alert(1)'), false);
  assert.equal(isSafeUrl('data:text/html,<b>x</b>'), false);
});

test('assertSafeUrl throws for unsafe URLs', () => {
  assert.throws(() => assertSafeUrl('javascript:alert(1)'));
});

test('safeJson is deterministic pretty JSON', () => {
  assert.equal(safeJson({ a: 1 }), '{\n  "a": 1\n}');
});
