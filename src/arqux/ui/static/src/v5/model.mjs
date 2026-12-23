/* C1B read-only boundary. Validate shape before replacing the active dataset.
 * Missing values are not zeros. No fixture/live merge and no generated rows.
 */
const obj = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const fail = msg => { throw new TypeError(msg); };
const count = v => Number.isSafeInteger(v) && v >= 0 ? v : null;
const counts = (v, keys) => obj(v) ? Object.fromEntries(keys.map(k => [k,count(v[k])])) : null;
const BLP = ['done','ready','in_progress','draft','blocked','cancelled','total'];
const TASK = ['done','open','draft','blocked','total'];
const ID = v => typeof v === 'string' && v.length > 0 && v.length <= 1024;
const part = v => ID(v) && !v.includes('/');
function rows(v, name, id, normalize = x=>x) {
  if(!Array.isArray(v)) fail(`${name}: array required`);
  const seen = new Set();
  return v.map(x=>{
    if(!obj(x)) fail(`${name}: invalid row`);
    const key=id(x); if(!key || seen.has(key)) fail(`${name}: missing or duplicate identifier`);
    seen.add(key); return normalize(x);
  });
}
const numeric = (v,keys) => ({...v,...Object.fromEntries(keys.map(k=>[k,count(v[k])]))});
/* Events may share an id in legacy/malformed PULSE entries. The first keeps
 * the source id; later rows get a unique key and keep source_id for
 * evidence.read, so one bad row never blocks the whole snapshot. */
function eventRows(v){
  if(!Array.isArray(v)) fail('events: array required');
  const seen = new Map();
  return v.map(x=>{
    if(!obj(x)) fail('events: invalid row');
    if(!ID(x.id)) fail('events: missing identifier');
    const n=(seen.get(x.id)||0)+1; seen.set(x.id,n);
    return n===1?x:{...x,id:`${x.id}#${n}`,source_id:x.id};
  });
}
const flag = v => typeof v === 'boolean' ? v : null;
const label = (v,fallback) => ID(v)?v:fallback;
let unauthorized=()=>{}
export function watchAuthorization(fn){unauthorized=fn}
export function normalizeSnapshot(data) {
  if(!obj(data)||!obj(data.workspace)||!obj(data.arqUX)||!obj(data.knowledge)||!obj(data.governance)||!obj(data.intervention)) fail('invalid snapshot envelope');
  if(typeof data.generated_at!=='string'||!Number.isFinite(Date.parse(data.generated_at))) fail('invalid snapshot timestamp');
  const w=numeric(data.workspace,['registered_projects','meta_brain_projects','governed_roots','nested_projects','sandbox_roots','workspace_roots','identities']);
  w.health=counts(w.health,['pass','warn','fail'])||{pass:null,warn:null,fail:null};
  const a=numeric(data.arqUX,['cycles','cycles_open','cycles_closed','events','issues_open','lessons','skills','loops','agents']);
  a.blps=counts(a.blps,BLP);a.tasks=counts(a.tasks,TASK);
  const projects=rows(data.projects,'projects',p=>ID(p.id)&&p.id,p=>({...numeric(p,['cycles','cycles_open','agents','events','issues_open']),name:label(p.name,p.id),parent:ID(p.parent)?p.parent:null,registered:flag(p.registered),present:flag(p.present),nested:flag(p.nested),sandbox:flag(p.sandbox),blps:counts(p.blps,BLP),tasks:counts(p.tasks,TASK)}));
  const base=data.project?.id||(projects.length===1?projects[0].id:'ARQUX')
  const scope=x=>x.project==null||x.project===base
  for(const k of ['cycles','blps','tasks','events']) {
    if(!Array.isArray(data[k])||data[k].some(x=>!obj(x)||!scope(x))) fail(`${k}: unexpected project scope`);
  }
  const cycles=rows(data.cycles,'cycles',c=>part(c.id)&&c.id);
  const blps=rows(data.blps,'blps',b=>part(b.cycle)&&part(b.id)&&`${b.cycle}/${b.id}`,b=>numeric(b,['tasks_done','tasks_total']));
  const tasks=rows(data.tasks,'tasks',t=>part(t.cycle)&&part(t.id)&&`${t.cycle}/${t.id}`);
  const events=eventRows(data.events);
  const identities=rows(data.identities,'identities',i=>ID(i.id)&&i.id,i=>({...i,name:label(i.name,i.id)}));
  const sessions=rows(data.sessions,'sessions',s=>ID(s.id)&&s.id);
  const drift=rows(data.drift,'drift',d=>ID(d.id)&&d.id);
  const health=rows(data.governance.health,'health',h=>ID(h.name)&&h.name);
  if(!Array.isArray(data.knowledge.skills)) fail('skills: array required');
  const skills=data.knowledge.skills.map(s=>typeof s==='string'?s:obj(s)?s.name??s.id:null);
  if(skills.some(s=>!ID(s))||new Set(skills).size!==skills.length)fail('skills: missing or duplicate name');
  const loops=rows(data.knowledge.loops,'loops',l=>ID(l.name)&&l.name);
  const intervention=numeric(data.intervention,['blocked_blps','human_gates','in_progress_blps']);
  intervention.issues_open_by_project=obj(intervention.issues_open_by_project)?Object.fromEntries(Object.entries(intervention.issues_open_by_project).map(([k,v])=>[k,count(v)])):{};
  const requests=obj(data.intervention.decision_requests)?data.intervention.decision_requests:null;
  intervention.decision_requests=requests?{
    available:requests.available===true,
    count:count(requests.count),
    scope:ID(requests.scope)?requests.scope:null,
    source:label(requests.source,'No suministrado'),
    reason:label(requests.reason,'No suministrado'),
  }:{available:false,count:null,scope:null,source:'No suministrado',reason:'No explicit-request source supplied'};
  const project=obj(data.project)?{
    id:ID(data.project.id)?data.project.id:null,
    path:ID(data.project.path)?data.project.path:null,
    source:label(data.project.source,'project.status'),
  }:null;
  return {...data,live:data.live===true,project,workspace:w,arqUX:a,projects,cycles,blps,tasks,events,identities,sessions,drift,knowledge:{...data.knowledge,skills,loops},governance:{...data.governance,health},intervention,blpDetail:obj(data.blpDetail)?data.blpDetail:null};
}
export async function readSnapshot(token, fetcher=globalThis.fetch) {
  if(!token) fail('401');
  const res=await fetcher('/api/snapshot',{method:'GET',headers:{'X-Arqux-Token':token},credentials:'same-origin',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(15000)});
  if(res.status===401||res.status===403)unauthorized()
  if(!res.ok)throw new Error(String(res.status));
  const payload=await res.json();
  if(payload?.ok!==true||payload.data?.live!==true)fail('invalid live response');
  return normalizeSnapshot(payload.data);
}

/* Lazy per-project drill — {scope,project,cycles,blps,tasks}, NOT the full
 * normalized schema. Used to hydrate one project's detail on demand. */
export async function readDrill(token, scope, fetcher=globalThis.fetch) {
  if(!token) fail('401');
  const res=await fetcher('/api/snapshot?scope='+encodeURIComponent(scope),{method:'GET',headers:{'X-Arqux-Token':token},credentials:'same-origin',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(15000)});
  if(res.status===401||res.status===403)unauthorized()
  if(!res.ok)throw new Error(String(res.status));
  const payload=await res.json();
  if(payload?.ok!==true||payload.data?.live!==true)fail('invalid drill response');
  return payload.data;
}

/* Generic read-only handler call — /api/<tool>?<qs> → envelope {tool,ok,data}. */
export async function apiCall(token, tool, qs={}, fetcher=globalThis.fetch) {
  if(!token) fail('401');
  const q=new URLSearchParams(qs).toString();
  const res=await fetcher('/api/'+tool+(q?'?'+q:''),{method:'GET',headers:{'X-Arqux-Token':token},credentials:'same-origin',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(15000)});
  if(res.status===401||res.status===403&&tool==="rev")unauthorized()
  if(!res.ok){
    let code='';
    try{const p=await res.json();code=p?.error||''}catch{}
    throw new Error(code==='not-exposed'?`${res.status}:not-exposed`:String(res.status));
  }
  const payload=await res.json();
  if(payload?.ok!==true)throw new Error(payload?.error||'handler-error');
  return payload.data;
}

export async function apiPost(token, tool, body={}, fetcher=globalThis.fetch) {
  if(!token) fail('401');
  const res=await fetcher('/api/'+tool,{method:'POST',headers:{'Content-Type':'application/json','X-Arqux-Token':token},body:JSON.stringify(body),credentials:'same-origin',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(20000)});
  if(res.status===401)unauthorized()
  if(!res.ok){
    let detail='';
    try{const p=await res.json();detail=p?.detail||p?.error||''}catch{}
    throw new Error(detail?`${res.status}: ${detail}`:String(res.status));
  }
  const payload=await res.json();
  if(payload?.ok!==true)throw new Error(payload?.detail||payload?.error||'handler-error');
  return payload.data;
}
