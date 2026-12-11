import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { snapshot } from '../src/snapshot.mjs';
import { normalizeSnapshot, readSnapshot, readDrill, apiCall } from '../src/v5/model.mjs';
import { md } from '../src/v5/vendor/md.mjs';
const copy=()=>structuredClone(snapshot);
test('snapshot: real rows, totals not reconciled artificially',()=>{const s=normalizeSnapshot(copy());assert.equal(s.blps.length,9);assert.equal(s.arqUX.blps.total,215);assert.equal(s.projects.length,24);assert.equal(s.live,false);assert.equal(s.sessions[0].total_seconds,null)});
test('duplicate composite key rejected; repeated task IDs across cycles preserved',()=>{let s=copy();s.tasks.push({...s.tasks[0]});assert.throws(()=>normalizeSnapshot(s),/duplicate/);s=copy();s.tasks.push({...s.tasks[0],cycle:'CYCLE-99'});assert.equal(normalizeSnapshot(s).tasks.length,6)});
test('null/invalid counts are unknown, zero remains zero',()=>{const s=copy();s.workspace.registered_projects=null;s.arqUX.blps.done='190';s.arqUX.tasks.open=0;const n=normalizeSnapshot(s);assert.equal(n.workspace.registered_projects,null);assert.equal(n.arqUX.blps.done,null);assert.equal(n.arqUX.tasks.open,0)});
test('reject explicitly foreign project scope and malformed payload',()=>{const s=copy();s.tasks[0].project='OTHER';assert.throws(()=>normalizeSnapshot(s),/scope/);assert.throws(()=>normalizeSnapshot({}),/envelope/)});
test('live data replaces snapshot, authorized same-origin GET, never mutation',async()=>{const live=copy();live.live=true;live.generated_at='2026-11-28T18:00:00Z';live.cycles=[{id:'CYCLE-19',status:'open'}];live.tasks=[];live.blps=[];live.blpDetail={};const n=await readSnapshot('test-token',async(url,opts)=>{assert.equal(url,'/api/snapshot');assert.equal(opts.method,'GET');assert.equal(opts.headers['X-Arqux-Token'],'test-token');assert.equal(opts.redirect,'error');assert.equal(opts.cache,'no-store');return{ok:true,json:async()=>({ok:true,data:live})}});assert.equal(n.cycles[0].id,'CYCLE-19');assert.equal(n.blps.length,0);assert.equal(n.live,true)});
test('authentication and invalid live envelope fail closed',async()=>{await assert.rejects(readSnapshot('bad',async()=>({ok:false,status:401})),/401/);await assert.rejects(readSnapshot('x',async()=>({ok:true,json:async()=>({ok:true,data:copy()})})),/invalid live/);await assert.rejects(readSnapshot('',()=>{throw Error('must not call')}),/401/)});
test('cycle navigation exposes an explicit selector and live drill for ARQUX',()=>{
  const app=fs.readFileSync(new URL('../src/v5/app.mjs',import.meta.url),'utf8');
  const css=fs.readFileSync(new URL('../styles/workbench-v5.css',import.meta.url),'utf8');
  // The track can clip/wrap; a selector guarantees access to every cycle.
  assert.match(app,/data-cycle-select="1"/);
  assert.match(app,/cycleList\.map\(c=>`<option value=/);
  assert.match(app,/\$\{cycleList\.length\} ciclos/);
  // ARQUX must load its live cycles/BLPs too (snapshot is stale by design).
  assert.doesNotMatch(app,/\$\{!SCOPED\[p\.id\]&&p\.id!=='ARQUX'/);
  assert.match(app,/if\(token&&!SCOPED\[p\.id\]&&!DRILLING\.has\(p\.id\)/);
  // The track must wrap to all cycles instead of a fixed 9-column clip.
  assert.match(css,/\.cycletrack\{position:relative;padding-right:34px;display:grid;grid-template-columns:repeat\(auto-fit/);
});

test('strict scripts, no storage and no external runtime transport',()=>{const h=fs.readFileSync(new URL('../workbench.html',import.meta.url),'utf8');const s=fs.readFileSync(new URL('../src/v5/app.mjs',import.meta.url),'utf8');assert.match(h,/script-src 'self';/);assert.match(h,/connect-src 'none'/);assert.doesNotMatch(h,/<script(?![^>]*\bsrc=)/);assert.doesNotMatch(s,/localStorage|sessionStorage|indexedDB|document\.cookie|eval\(/)});

/* BLP-008: scoped drill, artifact reads, markdown sanitizer, no mutation. */

test('readDrill fetches scoped payload, live-gated, same-origin GET',async()=>{
  const drill={live:true,scope:'Conquistadores',project:{id:'Conquistadores'},cycles:[{id:'CYCLE-01'}],blps:[],tasks:[]};
  const d=await readDrill('tok','Conquistadores',async(url,opts)=>{
    assert.match(url,/\/api\/snapshot\?scope=Conquistadores/);
    assert.equal(opts.headers['X-Arqux-Token'],'tok');
    assert.equal(opts.method,'GET');
    assert.equal(opts.redirect,'error');
    return{ok:true,json:async()=>({ok:true,data:drill})};
  });
  assert.equal(d.scope,'Conquistadores');
  assert.equal(d.cycles[0].id,'CYCLE-01');
});

test('readDrill rejects non-live / not-ok envelope',async()=>{
  await assert.rejects(readDrill('t','X',async()=>({ok:true,json:async()=>({ok:true,data:{live:false}})})),/invalid drill/);
  await assert.rejects(readDrill('t','X',async()=>({ok:false,status:404})),/404/);
});

test('apiCall hits /api/<tool>?qs, returns data, throws on !ok',async()=>{
  const out=await apiCall('tk','blueprint_read',{bp_id:'BLP-007',path:'ARQUX/.arqux'},async(url,opts)=>{
    assert.match(url,/\/api\/blueprint_read\?/);
    assert.match(url,/bp_id=BLP-007/);
    assert.equal(opts.headers['X-Arqux-Token'],'tk');
    return{ok:true,json:async()=>({ok:true,data:{title:'C1-B'}})};
  });
  assert.equal(out.title,'C1-B');
  await assert.rejects(apiCall('t','x',{},async()=>({ok:true,json:async()=>({ok:false,error:'no'})})),/no/);
});

test('md sanitizer: escapes HTML and refuses javascript:/data: URLs',()=>{
  const out=md('[x](javascript:alert(1)) [d](data:x) <script>alert(1)</script> <img onerror=p>');
  assert.doesNotMatch(out,/javascript:|data:x/);
  assert.match(out,/href="#"/);
  assert.doesNotMatch(out,/<script>|<img /);
  assert.match(out,/&lt;script&gt;/);
});

test('md renders subset: headings, lists, tables, code, bold',()=>{
  const o=md('# T\n\n**b** `c`\n\n- a\n- b\n\n| h | i |\n|---|---|\n| 1 | 2 |\n\n```\nraw\n```');
  assert.match(o,/<h1[^>]*>T<\/h1>/);assert.match(o,/<strong>b<\/strong>/);
  assert.match(o,/<li>a<\/li>/);assert.match(o,/<td>1<\/td>/);assert.match(o,/raw/);
});

test('no mutation verbs or POST in app source',()=>{
  const s=fs.readFileSync(new URL('../src/v5/app.mjs',import.meta.url),'utf8');
  for(const verb of ['blueprint_task','cycle_open','issue_resolve','cortex_write','blueprint_create'])
    assert.ok(!s.includes(`'${verb}'`),verb);
  assert.doesNotMatch(s,/method:\s*'POST'|method:\s*"POST"/);
});
