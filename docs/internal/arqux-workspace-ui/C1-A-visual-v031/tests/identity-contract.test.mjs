import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app = readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');
const shared = readFileSync(new URL('../src/v5/cortex-contract.mjs', import.meta.url), 'utf8');

test('identity exposes a curated contract tab without a content tab', () => {
  assert.match(app, /id\.startsWith\('identity:'\)\)return \[\['overview','Resumen'\],\['contract','Contrato'\],\['relations','Relaciones'\]\]/);
  assert.doesNotMatch(app, /startsWith\('identity:'\)\)return \[\['overview','Resumen'\],\['contract','Contrato'\],\['content'/);
  assert.match(app, /cur\(\)\.view==='contract'\?identityContract\(e\)/);
});

test('contract loads the scoped identity_contract endpoint', () => {
  assert.match(app, /apiCall\(token,'identity_contract',\{agent_id:id\}\)/);
  assert.match(app, /function identityContract\(/);
  // BLP-005: el contrato ya no tiene renderer propio; usa el componente compartido.
  assert.match(app, /normalizeCortex\(\{sections:data\.sections\|\|\[\],glossary:data\.glossary\|\|\{\},raw:data\.content\|\|''\}\)/);
  assert.doesNotMatch(app, /function identityCurated\(/);
});

test('contract declares omissions and two modes from the shared viewer', () => {
  assert.match(app, /Entradas que HCORTEX no muestra/);
  assert.match(app, /modeToggle\('contract-view-mode',mode\)/);
  assert.match(shared, /aria-label="Vista del contrato"/);
  assert.match(shared, /data-contract-filter="\$\{key\}"/);
  assert.match(shared, /data-contract-reset="1"/);
  // El modo «Curado» deja de existir como vista aparte.
  assert.doesNotMatch(app, /\['curado','Curado'\]/);
});
