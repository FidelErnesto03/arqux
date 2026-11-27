import { strict as assert } from 'assert';
import { renderHcortexBody } from '../../webviewKit';

describe('BLP-006 Phase B', () => {
  it('T-3: empty section gets hc-empty class and badge', () => {
    const doc = [
      '<!-- cortex-render: hcortex-read; roundtrip: false -->',
      '',
      '# HCORTEX-READ',
      '',
      '## $1 · IDENTITY',
      '',
      '## $2 · EMPTY',
      '',
      '## $3 · DATA',
      '',
      '<!-- schema:1 -->',
      '### OBJ:item',
      '',
      '| key | value |',
      '| --- | --- |',
      '| name | "x" |',
      '',
      '<!-- /schema:1 -->',
      '',
    ].join('\n');
    const html = renderHcortexBody(doc);
    assert.ok(html.includes('hc-empty'), 'expected empty section marker: ' + html.slice(0,500));
    assert.ok(html.includes('vacía'), 'expected empty badge');
    // section with card should not be empty
    assert.ok(html.includes('data-entry="0"'));
  });

  it('T-4: nested JSON object renders as structure', () => {
    const doc = [
      '<!-- cortex-render: hcortex-read; roundtrip: false -->',
      '# H',
      '## $1 · S',
      '<!-- schema:1 -->',
      '### OBJ:item',
      '',
      '| key | value |',
      '| --- | --- |',
      '| data | {"a":1,"b":[2]} |',
      '',
      '<!-- /schema:1 -->',
    ].join('\n');
    const html = renderHcortexBody(doc);
    assert.ok(html.includes('hc-json-obj'), 'expected json object render');
    assert.ok(html.includes('hc-json-key'), 'expected json key');
    assert.ok(!html.includes('&quot;a&quot;:1,&quot;b&quot;:[2]'));
  });

  it('T-5: >5 fields uses vertical kv layout', () => {
    const rows = ['k1','k2','k3','k4','k5','k6'].map(k => `| ${k} | v |`).join('\n');
    const doc = [
      '<!-- cortex-render: hcortex-read; roundtrip: false -->',
      '# H',
      '## $1 · S',
      '<!-- schema:1 -->',
      '### OBJ:item',
      '',
      '| key | value |',
      '| --- | --- |',
      rows,
      '',
      '<!-- /schema:1 -->',
    ].join('\n');
    const html = renderHcortexBody(doc);
    assert.ok(html.includes('hc-kv-layout'), 'expected vertical layout');
    assert.ok(html.includes('hc-kv-row'));
  });
});
