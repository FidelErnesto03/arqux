import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { apiCall } from '../src/v5/model.mjs';

const app = readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');

test('not-exposed 403 is distinguished from auth revocation', async () => {
  await assert.rejects(
    apiCall('t','cortex_render',{},async()=>({
      ok:false,status:403,json:async()=>({error:'not-exposed'}),
    })),
    /403:not-exposed/,
  );
});

test('identity contract uses the scoped endpoint', () => {
  assert.match(app, /apiCall\(token,'identity_contract',\{agent_id:id\}\)/);
  assert.doesNotMatch(app, /startsWith\('identity:'\)\|\|e\.id\.startsWith\('skill:'\)/);
});
