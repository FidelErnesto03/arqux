import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app = readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');

test('project detail exposes a credentials tab', () => {
  assert.match(app, /id\.startsWith\('p:'\)\)return \[\['overview','Resumen'\],\['content','Contenido'\],\['relations','Relaciones'\],\['credentials','Credenciales'\]\]/);
  assert.match(app, /cur\(\)\.view==='credentials'\?projectCredentials\(e\)/);
  assert.match(app, /function projectCredentials\(e\)/);
});

test('credentials read metadata only through the audited handlers', () => {
  assert.match(app, /apiCall\(token,'secret_list',\{path:base\}\)/);
  assert.match(app, /apiCall\(token,'secret_verify',\{path:base\}\)/);
  assert.match(app, /data-cred=/);
  assert.match(app, /data-cred-filter=/);
  assert.match(app, /id="credQ"/);
  assert.match(app, /VAULT_METADATA_DENIED/);
  assert.match(app, /data\.code/);
  assert.match(app, /Los valores nunca se muestran/);
  assert.doesNotMatch(app, /secret_get|secret_reveal|vault_get/);
});

test('credentials support human add, edit and confirmed delete', () => {
  assert.match(app, /function credentialForm\(/);
  assert.match(app, /function credentialDetail\(/);
  assert.match(app, /async function saveCredential\(/);
  assert.match(app, /async function deleteCredential\(/);
  assert.match(app, /apiPost\(token,'secret_set'/);
  assert.match(app, /apiPost\(token,'secret_remove'/);
  assert.match(app, /data-cred-new="1"/);
  assert.match(app, /data-cred-edit="1"/);
  assert.match(app, /data-cred-delete-confirm/);
  assert.match(app, /data-cred-save="1"/);
  assert.match(app, /data-cred-cancel="1"/);
  assert.match(app, /data-cred-cancel-delete="1"/);
  assert.match(app, /type="password"/);
  assert.match(app, /Dejar vacío para conservar el valor actual/);
});

test('the credential value never enters UI state or the metadata fiche', () => {
  assert.doesNotMatch(app, /cur\(\)\.credValue/);
  assert.doesNotMatch(app, /credValue\s*[:=]\s*cur\(\)/);
  assert.match(app, /nunca se muestra ni se registra/);
  assert.match(app, /SOLO METADATOS/);
  assert.match(app, /ESCRITURA HUMANA/);
});

test('credential fiche never renders a value and points to TTY flows', () => {
  assert.match(app, /SOLO METADATOS/);
  assert.match(app, /El valor no se muestra/);
  assert.match(app, /arqux vault exec --only/);
  assert.match(app, /CLI\/TTY/);
});

test('credential metadata is invalidated with the project caches', () => {
  assert.match(app, /READ\.retry\('secrets:'\+name\)/);
  assert.match(app, /READ\.retry\('secrets-verify:'\+name\)/);
});
