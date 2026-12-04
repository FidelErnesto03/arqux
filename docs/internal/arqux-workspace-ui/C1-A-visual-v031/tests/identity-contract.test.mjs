import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app = readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');

test('identity exposes a curated contract tab without a content tab', () => {
  assert.match(app, /id\.startsWith\('identity:'\)\)return \[\['overview','Resumen'\],\['contract','Contrato'\],\['relations','Relaciones'\]\]/);
  assert.doesNotMatch(app, /startsWith\('identity:'\)\)return \[\['overview','Resumen'\],\['contract','Contrato'\],\['content'/);
  assert.match(app, /cur\(\)\.view==='contract'\?identityContract\(e\)/);
});

test('contract loads the scoped identity_contract endpoint', () => {
  assert.match(app, /apiCall\(token,'identity_contract',\{agent_id:id\}\)/);
  assert.match(app, /function identityContract\(/);
  assert.match(app, /function identityCurated\(/);
});

test('curated contract declares weight, omissions and three modes', () => {
  assert.match(app, /Mapa de peso/);
  assert.match(app, /Entradas que HCORTEX no muestra/);
  assert.match(app, /\[\[.curado.,.Curado.\],\[.hcortex.,.HCORTEX.\],\[.cortex.,.CORTEX.\]\]/);
  assert.match(app, /data-idfilter="\$\{key\}"/);
  assert.match(app, /data-idreset="1"/);
});
