import { strict as assert } from 'assert';
import { emitSchemaEdit, emitTableEdit, sanitizeCellValue } from '../../editCodec';

describe('editCodec (BLP-006)', () => {
  it('sanitizeCellValue escapes pipes and newlines', () => {
    assert.equal(sanitizeCellValue('a|b'), 'a\\|b');
    assert.equal(sanitizeCellValue('a\nb\r\nc'), 'a\\nb\\nc');
    assert.equal(sanitizeCellValue('plain'), 'plain');
  });

  const tableDoc = [
    '$0:KERNEL',
    '$0:format{cortex:1.0,encoding:UTF-8}',
    'OBJ:item{type:attrs,weight:H,focus:name,desc:"Item",fields:"name:text"}',
    '$1: META',
    '',
    '<!-- schema:1 -->',
    '### OBJ:item',
    '',
    '| key | value |',
    '| --- | --- |',
    '| name | "codec" |',
    '| status | "ok" |',
    '',
    '<!-- /schema:1 -->',
    '',
  ].join('\n');

  it('emitTableEdit rewrites the targeted cell', () => {
    const next = emitTableEdit(tableDoc, 0, 0, 1, 'viewer');
    assert.ok(next);
    assert.ok(next!.includes('| name | viewer |'));
    assert.ok(next!.includes('| status | "ok" |'));
  });

  it('emitTableEdit preserves other tables by index', () => {
    const next = emitTableEdit(tableDoc, 0, 1, 1, 'done');
    assert.ok(next);
    assert.ok(next!.includes('| status | done |'));
    assert.ok(next!.includes('| name | "codec" |'));
  });

  it('emitTableEdit returns null for out-of-range indices', () => {
    assert.equal(emitTableEdit(tableDoc, 5, 0, 0, 'x'), null);
    assert.equal(emitTableEdit(tableDoc, 0, 0, 9, 'x'), null);
  });

  const schemaDoc = [
    '$0:KERNEL',
    '$0:format{cortex:1.0,encoding:UTF-8}',
    'LNG:lesson{type:cuerpo,weight:M,focus:content}',
    '$1: META',
    '',
    '<!-- schema:1 -->',
    '### LNG:lesson',
    '',
    '| key | value |',
    '| --- | --- |',
    '| name | "test" |',
    '| severity | "high" |',
    '',
    'Old body text',
    '',
    '<!-- /schema:1 -->',
    '',
  ].join('\n');

  it('emitSchemaEdit rebuilds attrs and body', () => {
    const next = emitSchemaEdit(schemaDoc, 0,
      [{ key: 'name', value: 'test2' }, { key: 'severity', value: 'low' }],
      'New body\nline2');
    assert.ok(next);
    assert.ok(next!.includes('| name | test2 |'));
    assert.ok(next!.includes('| severity | low |'));
    assert.ok(next!.includes('New body\nline2'));
    assert.ok(!next!.includes('Old body text'));
  });

  it('emitSchemaEdit preserves heading and surrounding content', () => {
    const next = emitSchemaEdit(schemaDoc, 0, [{ key: 'name', value: 'x' }], '');
    assert.ok(next);
    assert.ok(next!.startsWith('$0:KERNEL'));
    assert.ok(next!.includes('### LNG:lesson'));
    assert.ok(next!.includes('<!-- /schema:1 -->'));
  });

  it('emitSchemaEdit returns null for unknown card index', () => {
    assert.equal(emitSchemaEdit(schemaDoc, 3, [], ''), null);
  });
});
