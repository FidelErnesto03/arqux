import { snapshot } from '../snapshot.mjs';
import { normalizeSnapshot, readSnapshot, readDrill, apiCall, apiPost } from './model.mjs';
import { md } from './vendor/md.mjs';
import { projectPath, selectScoped, validateDrill, requireArray, requireText, resourceStore, attentionCounts, coverageLabel, sortAttention, attentionCoverage, attentionEmpty, confidenceGroups, confidenceView, searchScope, corpusHits, searchIsCurrent, evidenceRef, glosario, mayNavigateAfterRead } from './audit-state.mjs';
import { d3Adapter, attachTooltip, ENGINE, engineMode } from './charts.mjs';
import { orderHtml, LEVEL_ORDER } from './hierarchy.mjs';
import { buildHierarchy, renderHierarchy, levelOf } from './relations-tree.mjs';
import { parseIssueLink } from './deep-link.mjs';
import { renderBrainView } from './brain-view.mjs';
import { parseBlueprintDetail, evidenceSummary, resolutionCoverage } from './blueprint-detail.mjs';
import { normalizeSessionSets, sessionStats, renderSessionsPanel, formatDuration } from './sessions.mjs';
import { renderSessionFicha, sessionView } from './session-detail.mjs';
import { renderEventFicha } from './event-detail.mjs';
import { renderKnowledgeEntry, renderSkillFicha, renderLoopFicha } from './knowledge-detail.mjs';
import { normalizeCortex, parseGlossary, contractBody, entryCard, modeToggle, filtersToggle } from './cortex-contract.mjs';
let S=normalizeSnapshot(snapshot), W=S.workspace,A=S.arqUX;
function resolveBase(){if(S.project?.id)return S.project.id;const arq=S.projects.find(p=>p.id==='ARQUX');if(arq)return arq.id;return S.projects.length===1?S.projects[0].id:'ARQUX'}
let BASE=resolveBase();
let token = new URLSearchParams(location.search).get('token');
if(new URLSearchParams(location.search).get('engine')==='custom')globalThis.__ARQUX_CHART_ENGINE__='custom';
let connection = token ? 'loading' : 'offline', lastRead='', autoTimer=null, autoMs=0;
let sourceError = '';
let pending = false, authDenied=false, lastRenderedId=null, lastRenderedView=null;
// Keep bootstrap credential only in memory; never put it in links or logs.
if(token){const u=new URL(location.href);u.searchParams.delete('token');history.replaceState(null,'',u.pathname+u.search+u.hash);}
const $=id=>document.getElementById(id),esc=v=>String(v??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),fmt=v=>v==null?'—':typeof v==='number'?v.toLocaleString('es-AR'):esc(v),sum=o=>Object.entries(o||{}).filter(([k,v])=>k!=='total'&&typeof v==='number').reduce((s,[k,v])=>s+v,0),stateLabel={done:'Finalizado',closed:'Cerrado',open:'Abierto',draft:'Borrador',ready:'Listo',in_progress:'En curso',blocked:'Bloqueado',cancelled:'Cancelado',pass:'Pass',warn:'Warn',fail:'Fail',current:'Vigente',complete:'Completo',partial:'Parcial',missing:'Ausente'}, stateClass=s=>['done','closed','pass','current','complete'].includes(s)?'ok':['blocked','fail','missing'].includes(s)?'bad':['warn','open','partial','in_progress'].includes(s)?'warn':'',pill=s=>`<span class="pill ${stateClass(s)}">${esc((Object.hasOwn(stateLabel,s)?stateLabel[s]:s)||'Desconocido')}</span>`;
const STATUS_GLYPH={done:'✓',closed:'✓',pass:'✓',complete:'✓',current:'•',in_progress:'◐',open:'●',ready:'◆',draft:'○',blocked:'✕',fail:'✕',missing:'✕',cancelled:'⊘',warn:'!',partial:'◐'};
const statusIcon=s=>{const label=Object.hasOwn(stateLabel,s)?stateLabel[s]:s;return `<span class="status-ico ${stateClass(s)}" data-tip="${esc('Estado: '+label)}" title="${esc(label)}" role="img" aria-label="${esc('Estado: '+label)}">${STATUS_GLYPH[s]||'?'}</span>`};
const paths={home:'M3 10 12 3l9 7v10H3z M9 20v-7h6v7',inbox:'M4 5h16l2 12v3H2v-3z M2 17h6l2 3h4l2-3h6',folder:'M3 5h7l2 3h9v12H3z',users:'M15 20v-3a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v3 M8 10a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M17 13a4 4 0 0 1 5 4v3 M16 3a4 4 0 0 1 0 7',brain:'M12 4c-5-5-9 1-7 4-5 3-3 9 1 9 0 4 6 5 6 1V4z M12 4c5-5 9 1 7 4 5 3 3 9-1 9 0 4-6 5-6 1',trace:'M10 7l3-3a5 5 0 0 1 7 7l-3 3 M14 17l-3 3a5 5 0 0 1-7-7l3-3 M8 16l8-8',shield:'M12 2 3 6v6c0 5 5 8 9 10 4-2 9-5 9-10V6z M8 12l3 3 5-6',search:'M15 15l6 6 M10 17a7 7 0 1 0 0-14 7 7 0 0 0 0 14',alert:'M12 3 2 21h20z M12 9v5 M12 17v1',file:'M5 2h10l4 4v16H5z M14 2v6h5 M8 12h8 M8 16h8',clock:'M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20z M12 6v6l4 2',star:'m12 2 3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z',arrow:'M4 12h15m-6-6 6 6-6 6',chart:'M3 3v18h18 M7 17v-5 M12 17V8 M17 17V4',branch:'M6 4v16 M6 12h8a4 4 0 0 0 4-4V4 M4 2h4v4H4z M16 2h4v4h-4z M4 18h4v4H4z',check:'M4 12l5 5L20 6',layers:'m12 3 10 5-10 5L2 8z M2 12l10 5 10-5 M2 16l10 5 10-5'};const icon=k=>`<span class="ico" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="${paths[k]||paths.file}"/></svg></span>`;document.querySelectorAll('[data-icon]').forEach(x=>x.outerHTML=icon(x.dataset.icon));
/* 'projects' is not a page (Architect directive): Inicio is unique — the
 * Proyectos ficha inside Inicio IS the workspace's children inventory.
 * 'projects' is not an entity: projects hang directly under 'home', any
 * persisted state pointing at it migrates to home+Proyectos view, and
 * Subir/Volver from a project lands on Inicio. */
const E=new Map(),roots=[['home','Inicio','home'],['attention','Mi intervención','inbox'],['agents','Agentes','users'],['knowledge','Conocimiento','brain'],['trace','Trazabilidad','trace'],['governance','Gobierno','shield'],['sources','Fuentes y confianza','chart']];const add=(id,name,type,parent,raw,source,sub='',scope=null)=>E.set(id,{id,name,type,parent,raw,source,sub,scope});const pid=p=>'p:'+p, cid=c=>'cycle:'+BASE+'/'+c, bid=(c,b)=>'blp:'+BASE+'/'+c+'/'+b,tid=(c,t)=>'task:'+BASE+'/'+c+'/'+t, scid=(p,c)=>'cycle:'+p+'/'+c, sbid=(p,c,b)=>'blp:'+p+'/'+c+'/'+b, stid=(p,c,t)=>'task:'+p+'/'+c+'/'+t;
const MISSING=new Map(); let missingGeneration=0;
let SCOPED=Object.create(null), DRILLING=new Map(), VIRTUAL=Object.create(null), scopeEpoch=0; const scopedMeta=new Map();
/* T-007: project-level indicator cache (indicators.project). Lazy per project:
 * fetched when a project detail opens, invalidated on refresh/revoke. Values:
 * null=loading sentinel {state}, error object, or the live indicator block. */
const PI=Object.create(null);
const CI=Object.create(null); // T-008: indicators.cycle cache — same lifecycle as PI
const BI=Object.create(null); // T-009: indicators.blueprint cache — same lifecycle
const TI=Object.create(null); // T-010: indicators.task cache — same lifecycle
const KB=Object.create(null); // Iteración 2: conteo de sigilos del brain por proyecto
const BD=Object.create(null); // Cuerpo del BLP parseado (§12/§14) por proyecto/ciclo/BLP
const CM=Object.create(null); // Cuerpo MANIFEST.md por proyecto/ciclo (ficha de contenido)
const REL_EV=new Map(); // Eventos PULSE relacionados al BLP, por id
const BRAIN_TOTAL_HINT=600, LNG_ELEVATE_MIN=10, LNG_ELEVATE_RATIO=2;
const colId=(kind,project,cycle=null)=>project===BASE&&!cycle?kind:`inventory:${JSON.stringify([kind,project,cycle])}`;
const inventoryKinds=[['cycles','Ciclos','clock'],['blueprints','Blueprints','file'],['tasks','Tareas','check']];
function registerInventories(project,cycle=null){for(const [kind,name,type] of inventoryKinds){if(cycle&&kind==='cycles')continue;add(colId(kind,project,cycle),name,type,cycle?scid(project,cycle):pid(project),null,null,'',{kind:'inventory',collection:kind,project,cycle});}}
function registerScoped(name){let d=SCOPED[name];if(!d)return;let peid=pid(name);for(const c of d.cycles){add(scid(name,c.id),c.id,'clock',peid,c,'cycle.list (scope)','',{kind:'cycles',project:name,cycle:c.id});registerInventories(name,c.id)}for(const b of d.blps)add(sbid(name,b.cycle,b.id),b.id,'file',E.has(scid(name,b.cycle))?scid(name,b.cycle):colId('blueprints',name),b,'blueprint.list (scope)',b.title,{kind:'blueprints',project:name,cycle:b.cycle});for(const t of d.tasks)add(stid(name,t.cycle,t.id),t.id,'check',E.has(scid(name,t.cycle))?scid(name,t.cycle):colId('tasks',name),t,'task.list (scope)',(t.assignee||'—'),{kind:'tasks',project:name,cycle:t.cycle})}
function rebuild(){E.clear(); roots.forEach(([id,n,k])=>add(id,n,k,id==='home'?null:'home',null,null));for(const p of S.projects)add(pid(p.id),p.name,'folder',p.parent&&S.projects.some(x=>x.id===p.parent)?pid(p.parent):'home',p,'workspace.status / project.status',p.parent?'Subproyecto de '+p.parent:'Proyecto');for(const p of S.projects)registerInventories(p.id);for(const c of S.cycles){add(cid(c.id),c.id,'clock',pid(BASE),c,'cycle.list','',{kind:'cycles',project:BASE,cycle:c.id});registerInventories(BASE,c.id)}for(const b of S.blps)add(bid(b.cycle,b.id),b.id,'file',S.cycles.some(c=>c.id===b.cycle)?cid(b.cycle):'blueprints',b,'blueprint.list',b.title,{kind:'blueprints',project:BASE,cycle:b.cycle});for(const t of S.tasks)add(tid(t.cycle,t.id),t.id,'check',S.cycles.some(c=>c.id===t.cycle)?cid(t.cycle):'tasks',t,'task.list',t.assignee||'—',{kind:'tasks',project:BASE,cycle:t.cycle});for(const e of S.events)add('event:'+e.id,e.id,'trace','trace',e,'evidence.list',e.kind,{kind:'evidence',project:BASE});for(const i of S.identities)add('identity:'+i.id,i.name,'users','agents',i,'identity.get',i.role);for(const s of S.sessions)add('session:'+s.id,s.id,'clock','agents',s,'session.status / timelog.query');for(const sk of S.knowledge.skills)add('skill:'+sk,sk,'file','knowledge',{name:sk},'skill.list');for(const l of S.knowledge.loops)add('loop:'+l.name,l.name,'clock','knowledge',l,'loop.list');for(const d of S.drift)add('drift:'+d.id,d.id+' · '+d.kind,'alert','sources',d,'Deriva reportada por la fuente activa',d.detail);for(const h of S.governance.health)add('health:'+h.name,h.name,'shield','governance',h,'governance.health');add('compare','Comparar proyectos','chart','home',null,null);add('ajustes','Ajustes','gear',null,null,null,'Personalización local — no muta governance');for(const n of Object.keys(SCOPED))registerScoped(n);for(const [vid,vd] of Object.entries(VIRTUAL))add(vid,vd.name,vd.type,vd.parent,vd.raw,vd.source,vd.sub);add('issues','Incidencias','alert','trace',S.intervention.issues_open_by_project,'issue.list');
}
rebuild();
/* T-006: opt-in personalization (Ajustes). Curated palettes keep verified
 * contrast; a custom accent tints the active states only. Prefs persist via
 * portal-state — the portal's single write surface. */
/* Portal style.css token set — the ArqUX palette maps 1:1 to these values. */
const PORTAL_TOKENS={
  ink950:'#0A1420',ink900:'#101F2C',ink800:'#192B38',ink700:'#22394A',
  paper100:'#FAF9F5',paper200:'#F3F1EA',mist300:'#DCE2E3',mist500:'#B6C0C5',
  slate600:'#596772',slate700:'#48545F',slate800:'#39434E',
  amber500:'#FFB547',amber700:'#D77A00',amber900:'#8A4B00',
  teal400:'#61D9C6',teal500:'#2E9C8B',teal600:'#1F7A6B',
  green600:'#167A55',red600:'#A83C42'
};
const ARQUX_PAL={
  done:PORTAL_TOKENS.green600,closed:PORTAL_TOKENS.green600,pass:PORTAL_TOKENS.green600,
  ready:PORTAL_TOKENS.teal400,in_progress:PORTAL_TOKENS.amber700,open:PORTAL_TOKENS.teal500,
  draft:PORTAL_TOKENS.mist500,blocked:PORTAL_TOKENS.red600,cancelled:PORTAL_TOKENS.slate600,
  warn:PORTAL_TOKENS.amber700,fail:PORTAL_TOKENS.red600,rest:PORTAL_TOKENS.mist300
};
const PALETTES={
  arqux:{label:'ArqUX — identidad del producto',pal:ARQUX_PAL},
  sumi:{label:'Sumi — reposo japonés',pal:{done:'#3d7560',closed:'#3d7560',pass:'#3d7560',ready:'#569489',in_progress:'#a58453',open:'#6f8ba3',draft:'#9aa5a0',blocked:'#a5666a',cancelled:'#8a9390',warn:'#a58453',fail:'#a5666a',rest:'#b9c2bd'}},
  bosque:{label:'Bosque — verdes y tierra',pal:{done:'#2f6f4e',closed:'#2f6f4e',pass:'#2f6f4e',ready:'#4d9a6d',in_progress:'#a3702e',open:'#4a7fa5',draft:'#98a29a',blocked:'#a04a42',cancelled:'#8a8f8a',warn:'#a3702e',fail:'#a04a42',rest:'#b2bcb4'}},
  oceano:{label:'Océano — fríos profundos',pal:{done:'#3a7d8c',closed:'#3a7d8c',pass:'#3a7d8c',ready:'#5ba3ae',in_progress:'#a0713f',open:'#5b87c9',draft:'#9aa8ae',blocked:'#a55560',cancelled:'#8a9590',warn:'#a0713f',fail:'#a55560',rest:'#b6c0c4'}},
};
const PREFS_DEF={palette:'arqux',accent:'#D77A00',scale:100,family:'system',ink:'',muted:'',theme:'light'};
/* Custom accent: tints the *active* statuses only — done/blocked/fail keep
 * their semantics so color never lies about state. */
function customPal(a){return{...PALETTES.arqux.pal,in_progress:a,warn:a,ready:a,open:a}}
const FAMILIES={system:"system-ui,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif",serif:"Georgia,'Times New Roman',serif",mono:"ui-monospace,SFMono-Regular,Consolas,monospace",rounded:"'Trebuchet MS','Segoe UI',Verdana,sans-serif"};
function applyPrefs(){const p=UI.prefs;Object.assign(HPAL,p.palette==='custom'?customPal(p.accent):(PALETTES[p.palette]?.pal||PALETTES.arqux.pal));const body=document.body;body.classList.toggle('dark',p.theme==='dark');for(const [k,v] of[['--ink',p.ink],['--muted',p.muted]])v?body.style.setProperty(k,v):body.style.removeProperty(k);const inner=$('inner');if(inner)inner.style.zoom=p.scale===100?'':String(Number(p.scale)/100);const content=document.querySelector('.content');if(content)content.style.fontFamily=p.family==='system'?'':(FAMILIES[p.family]||'')}
function setPref(k,v,rerender=true){UI.prefs[k]=v;applyPrefs();if(rerender)render();else _persist()}
function resetPrefs(){UI.prefs={...PREFS_DEF};applyPrefs();render();toast('Ajustes restablecidos a fábrica')}
const UI={tabs:[{id:1,stack:[{id:'home',view:'overview',q:'',filter:'all',scroll:0}],pos:0}],active:1,next:2,favorites:[],recent:[],preview:null,compare:null,dialog:null,prefs:{...PREFS_DEF}};
// --- workspace-level persistence (Architect directive 2026-11-29) -------------
// The personalized portal state (open tabs, position, favorites, compare,
// showHidden) is saved to <workspace>/.arqux/portal-state.json via the portal's
// single write surface and restored on open, so the user returns to where they
// left off — then refreshLive() re-reads real data on top.
const _persist=(()=>{let t;return()=>{clearTimeout(t);t=setTimeout(async()=>{if(!token)return;try{await fetch('/api/portal-state',{method:'PUT',headers:{'Content-Type':'application/json','X-Arqux-Token':token},credentials:'same-origin',body:JSON.stringify({tabs:UI.tabs,active:UI.active,next:UI.next,favorites:UI.favorites,recent:UI.recent,compare:UI.compare,showHidden:UI.showHidden,prefs:UI.prefs,saved_at:new Date().toISOString()})})}catch{}},600)}})();
async function _restoreState(){if(!token)return;const rev=navigationRevision;try{const r=await fetch('/api/portal-state',{headers:{'X-Arqux-Token':token},credentials:'same-origin',cache:'no-store'});if(!r.ok)return;const d=await r.json(),s=d?.state;if(!s||!Array.isArray(s.tabs)||navigationRevision!==rev)return;UI.tabs=s.tabs.filter(t=>Array.isArray(t.stack));if(!UI.tabs.length)UI.tabs=[{id:1,stack:[{id:'home',view:'overview',q:'',filter:'all',scroll:0}],pos:0}];UI.active=s.active||UI.tabs[0].id;UI.next=s.next||(Math.max(...UI.tabs.map(t=>t.id))+1);if(Array.isArray(s.favorites))UI.favorites=s.favorites;if(Array.isArray(s.recent))UI.recent=s.recent;if(Array.isArray(s.compare))UI.compare=s.compare;if(typeof s.showHidden==='boolean')UI.showHidden=s.showHidden;if(s.prefs&&typeof s.prefs==='object')UI.prefs={...PREFS_DEF,...s.prefs};applyPrefs()}catch{}}const tab=()=>UI.tabs.find(t=>t.id===UI.active),cur=()=>tab().stack[tab().pos],entity=()=>E.get(cur().id), children=id=>[...E.values()].filter(x=>x.parent===id),record=(id)=>E.get(id),newState=id=>({id,label:E.get(id)?.name||id,parent:E.get(id)?.parent||'home',project:E.get(id)?.scope?.project||null,view:'overview',q:'',filter:'all',scroll:0});let navigationRevision=0;for(const event of ['click','input','change','keydown'])document.addEventListener(event,ev=>{if(ev.isTrusted)navigationRevision++;},true);function save(){navigationRevision++;cur().scroll=$('content').scrollTop}function remember(id){UI.recent=[id,...UI.recent.filter(x=>x!==id)].slice(0,8)}function up(){let p=entity()?.parent;if(p&&E.has(p))go(p);else go('home')}
function go(id,nt=false){if(!E.has(id))return;if(!$('zoomback')||!$('zoomback').hidden)closeZoom();save();const from=cur().id;if(nt){UI.tabs.push({id:UI.next,stack:[newState(id)],pos:0});UI.active=UI.next++}else if(cur().id!==id){let t=tab();t.stack=t.stack.slice(0,t.pos+1);t.stack.push(newState(id));t.pos++}UI.preview=null;remember(id);$('sidebar').classList.remove('open');if(from!==cur().id||nt){try{history.pushState({tab:UI.active,pos:tab().pos},'', '#'+encodeURIComponent(cur().id))}catch{}}render(true);focusHeading();announce((E.get(cur().id)?.name||'Vista')+' · vista actualizada');}function move(n){let t=tab();if(t.pos+n<0||t.pos+n>=t.stack.length)return;save();t.pos+=n;UI.preview=cur().preview||null;render(true);focusHeading();announce((E.get(cur().id)?.name||'Vista')+' · vista actualizada')}function chain(id){let out=[],seen=new Set();while(id&&E.has(id)&&!seen.has(id)){seen.add(id);out.unshift(E.get(id));id=E.get(id).parent}return out}const btn=(id,label,cls='button')=>`<button class="${cls}" data-go="${esc(id)}">${label} ${icon('arrow')}</button>`, preview=id=>`<button class="iconbtn" data-preview="${esc(id)}" aria-label="Vista rápida" title="Vista rápida">↗</button>`, heading=(ey,title,sub,actions='')=>`<div class="head"><div><div class="eyebrow">${esc(ey)}</div><h1>${esc(title)}</h1><p class="muted">${esc(sub)}</p></div><div class="row">${actions}</div></div>`, metric=(id,n,l,note,cl='')=>{let body=`<div class="num ${cl}">${fmt(n)}</div><div class="label">${esc(l)}</div><div class="note">${esc(note)}</div>`;return id&&id!==cur().id&&E.has(id)?`<button class="metric" data-go="${esc(id)}"><span class="arrow">↗</span>${body}</button>`:`<div class="metric static-metric">${body}</div>`}, panel=(t,html,action='')=>`<section class="panel section"><div class="sectionhead"><h2>${esc(t)}</h2>${action}</div>${html}</section>`, facts=o=>`<div class="facts">${Object.entries(o).map(([k,v])=>`<div class="fact"><span>${esc(k)}</span><b>${fmt(v)}</b></div>`).join('')}</div>`,notice=(t,neutral=false)=>`<div class="notice ${neutral?'neutral':''}">${esc(t)}</div>`, raw=o=>`<pre class="raw">${esc(JSON.stringify(o,null,2))}</pre>`;const cols={done:'#167a55',open:'#477c9d',closed:'#167a55',pass:'#167a55',ready:'#2e9c8b',in_progress:'#d49a37',draft:'#a3adb0',blocked:'#a83c42',cancelled:'#69747b',warn:'#d49a37',fail:'#a83c42'};
/* Desaturated home palette — sumi-ink restraint (T-003): same status semantics,
 * lower chroma. Single accent reserved for alerts. */
const HPAL={...PALETTES.arqux.pal};
/* Aggregate status distribution across all project rows (blps|tasks), merged
 * with the reported arqUX totals when those aren't already carried as a row.
 * Missing values never coerce to zero — the merge is explicitly partial. */
function aggDist(kind,cmap){const a=aggRest(kind),d=Object.fromEntries(Object.entries(a.counts));if(a.total)d.total=a.total;return (a.part?notice('Agregado parcial: hay filas sin desglose de estados; las ausencias no son ceros.',true):'')+dist(d,cmap)}
/* Merged status counts (blps|tasks) across project rows + arqUX when it isn't
 * a row itself. Returns {counts, total, part, named statuses, other}. */
function aggRest(kind){const keys=kind==='blps'?['done','ready','in_progress','draft','blocked','cancelled']:['done','open','draft','blocked'];let counts=Object.fromEntries(keys.map(k=>[k,null])),total=0,part=false,merge=c=>{if(!c){part=true;return}keys.forEach(k=>{if(typeof c[k]==='number')counts[k]=(counts[k]||0)+c[k];else part=true});if(typeof c.total==='number')total+=c.total};S.projects.forEach(p=>merge(p[kind]));if(!S.projects.some(p=>p.id==='ARQUX'))merge(A[kind]);const named=kind==='blps'?['done','in_progress','blocked']:['done','open','blocked'],other=total-named.reduce((s,k)=>s+(counts[k]||0),0);return{counts,total,part,other,...Object.fromEntries(named.map(k=>[k,counts[k]??0]))}}
/* Horizontal bar chart: names only as axis labels (never detail tables). */
function hbars(rows,max=8,color='var(--amber)'){const list=rows||[],segments=list.filter(x=>typeof x.v==='number'&&x.v>0).map(x=>({label:x.l,value:x.v,go:x.g&&E.has(x.g)?x.g:null}));if(!segments.length)return notice('Sin señales agregadas de atención. Esto no demuestra su ausencia.',true);return d3Adapter.html({kind:'bars',title:'Señales agregadas',segments,max,color,totalRows:list.filter(x=>x.v>0).length})}
/* SVG donut with a central figure. segs = [{v, c, l}]: value (>=0), color,
 * legend label. The adapter owns render, layout and interaction; the view only
 * hands over the ChartSpec. Zero/negative values never coerce into slices. */
function donut(segs,center,{size=280,rest=null}={}){const list=segs||[],segments=list.map(s=>({label:s.l,value:s.v,color:s.c})),hasData=segments.some(s=>typeof s.value==='number'&&s.value>0),hasRest=!!(rest&&typeof rest.v==='number'&&rest.v>0);return d3Adapter.html({kind:'donut',segments,center,size,state:hasData?(hasRest?'partial':'ready'):'empty',rest:hasRest?{value:rest.v,label:rest.l||'Sin desglose'}:null})}
/* Per-card source labels removed (Architect directive): every number already
 * comes from the indicators.* family — provenance lives in the dedicated
 * Fuentes/Procedencia panels, not repeated under each donut. */
function donutCard(t,inner,foot='',go2=null){return `<section class="panel donut-card" data-chart="${esc(t)}">${go2&&go2.startsWith('view:')?`<button class="link" data-view="${esc(go2.slice(5))}" style="padding:0"><h3>${esc(t)}</h3></button>`:go2&&E.has(go2)?`<button class="link" data-go="${esc(go2)}" style="padding:0"><h3>${esc(t)}</h3></button>`:`<h3>${esc(t)}</h3>`}${inner}${foot?`<p class="tiny muted">${esc(foot)}</p>`:''}</section>`}
function aggCycles(){let open=0,total=0,part=false;for(const p of S.projects){const o=p.cycles_open,t=p.cycles;if(typeof o==='number'&&typeof t==='number'&&t>=o){open+=o;total+=t}else part=true}if(!S.projects.some(p=>p.id==='ARQUX')&&typeof A.cycles_open==='number'&&typeof A.cycles==='number'&&A.cycles>=A.cycles_open){open+=A.cycles_open;total+=A.cycles}else if(!S.projects.some(p=>p.id==='ARQUX')&&(A.cycles_open!=null||A.cycles!=null))part=true;return{open,closed:total-open,total,part}}
function dist(o,cmap=cols){if(!o)return notice('Desglose no suministrado.',true);const entries=Object.entries(o).filter(([k,v])=>k!=='total'&&typeof v==='number'),total=sum(o),den=o.total;if(!entries.length)return notice('Estados no suministrados.',true);const segments=entries.map(([k,v])=>({label:Object.hasOwn(stateLabel,k)?stateLabel[k]:k,value:v,color:Object.hasOwn(cmap,k)?cmap[k]:'#94a3b8'})),partial=Object.entries(o).some(([k,v])=>k!=='total'&&v==null);return d3Adapter.html({kind:'stacked',segments,reportedTotal:den,partial,state:partial?'partial':'ready'})+(partial?notice('Hay estados sin dato; el desglose es parcial.',true):'')+(den!=null&&total!==den?`<div style="margin-top:10px">${notice(`${total} estados contabilizados / ${den} total reportado. No reconciliado; la barra usa la suma de estados.`)}</div>`:'')}
const statusP=p=>p.present===false?'missing':p.completeness?`Fuente declara: ${p.completeness}`:'Cobertura desconocida';
const sourceMode=()=>S.live?(connection==='error'?'Última lectura válida (no actual)':'Lectura viva'):'Snapshot congelado';
const sourceLabel=()=>S.live?'Handlers vía /api/snapshot':'SNAPSHOT/snapshot.json';
const countLabel=(n,t)=>`${fmt(n)} / ${fmt(t)}`;
const inconsistentCycle=(c,project='ARQUX')=>['closed','done'].includes(c.status)&&selectScoped(E.values(),'tasks',project,c.id).some(t=>['open','blocked'].includes(t.raw.status));
const cycleName=c=>c.id;
function focusHeading(){let h=$('inner').querySelector('h1');if(h){h.tabIndex=-1;h.focus({preventScroll:true})}}
function freshness(){let ago='';const g=S.generated_at;if(g){const ms=Date.now()-Date.parse(g);if(Number.isFinite(ms)){const m=Math.max(0,Math.round(ms/60000));ago=m<1?'ahora':m<60?'hace '+m+' min':'hace '+Math.round(m/60)+' h'}}if(!token)return{t:'Sin token · lectura congelada',cls:'warn',detail:'No se restaura una sesión previa automáticamente.'};if(connection==='loading')return{t:'Conectando…',cls:'warn',detail:'Consultando la fuente viva.'};if(connection==='error')return{t:'Lectura no disponible',cls:'warn',detail:sourceError||'Se conserva la última lectura válida.'};return{t:'Vivo · '+(ago||'ahora'),cls:'ok',detail:'Generado '+String(S.generated_at||'')+(lastRead?' · última lectura '+lastRead:'')}}
function renderSource(){const label=sourceMode(),fr=freshness(),badge=$('sourceBadge');if(badge){badge.innerHTML=`<span class="dot ${fr.cls}"></span>${esc(fr.t)}`;badge.title=fr.detail;badge.setAttribute('aria-label',fr.t+' — '+fr.detail);}$('sourceFoot').innerHTML=`<span class="dot ${fr.cls}"></span>${esc(fr.t)} · consulta<br><span style="display:block;margin-top:7px">${esc(label)} · ${esc(S.generated_at)}${lastRead?' · última lectura '+esc(lastRead)+' (hora local)':''}</span><br><span style="display:block;margin-top:7px">${esc(fr.detail)}</span><br><span style="display:block;margin-top:7px">Gráficos: ${engineMode()==='custom'?'Custom (rollback)':'D3 modular · ISC'}</span>`;if($('livectl'))$('livectl').hidden=!token;if($('refresh'))$('refresh').disabled=pending;}
const navItem=(id,n,k,count='')=>`<button class="navbtn ${cur().id===id?'active':''}" data-go="${esc(id)}" ${cur().id===id?'aria-current="page"':''}>${icon(k)}<span>${esc(n)}</span>${count!==''?`<span class="count">${esc(count)}</span>`:''}</button>`;
function nav(){ $('nav').innerHTML=`<div class="navlabel">Espacio de trabajo</div>${roots.slice(0,3).map(([i,n,k])=>navItem(i,n,k,i==='attention'?S.intervention.blocked_blps:'')).join('')}<div class="navlabel">Proyectos destacados</div>${S.projects.filter(p=>p.present!==false&&!p.parent).sort((a,b)=>(b.id===BASE)-(a.id===BASE)).slice(0,3).map(p=>navItem(pid(p.id),p.name,'folder')).join('')}<div class="navlabel">Conocimiento y control</div>${roots.slice(3).map(([i,n,k])=>navItem(i,n,k,i==='sources'?S.drift.length:'')).join('')}<div class="navlabel">Favoritos</div>${UI.favorites.length?UI.favorites.filter(i=>E.has(i)).map(i=>navItem(i,E.get(i).name,'star')).join(''):'<p class="tiny muted" style="padding:0 10px">Marca entidades para tenerlas a mano.</p>'}<div class="navlabel">Personalizar</div>${navItem('ajustes','Ajustes','gear')}`;}
function tabTitle(e,state){return e?e.scope?.cycle?`${e.name} · ${e.scope.project}/${e.scope.cycle}`:e.scope?.project?`${e.name} · ${e.scope.project}`:e.name:(state?.id||state?.label||'Entidad no disponible');}
let MD_ZOOM = 100;let REV=null;
// Zoom se aplica a todos los lectores visibles; sin ids duplicados (W-5).
// Se usa `zoom` (reflowea y crece el layout) y no `transform: scale()`: la
// transformación no altera el layout y el documento desbordaba el panel.
function applyMdZoom(){
  const z=MD_ZOOM/100;
  document.querySelectorAll('.md-reader').forEach(r=>{
    const target=r.querySelector('pre.md-source')||r;
    target.style.zoom = z===1 ? '' : String(z);
  });
  document.querySelectorAll('.md-zoom-label').forEach(l=>{ l.textContent = 'Zoom '+MD_ZOOM+'%'; });
}
const PUML_CACHE = new Map();
let PUML_IO = null;
function pumlObserver(){
  if(PUML_IO) return PUML_IO;
  if(!('IntersectionObserver' in window)) return null;
  PUML_IO = new IntersectionObserver((entries)=>{
    for(const e of entries){
      if(e.isIntersecting){
        PUML_IO.unobserve(e.target);
        hydratePlantumlNode(e.target);
      }
    }
  }, {rootMargin:'200px 0px'});
  return PUML_IO;
}
function pumlSource(node){
  const code = node.querySelector?.('.md-puml-src code');
  return code ? code.textContent.replace(/\n$/,'') : '';
}
function pumlSetActions(node, state){
  node.querySelectorAll?.('[data-puml-act]').forEach(b=>{
    const act=b.dataset.pumlAct;
    if(act==='copy-svg'||act==='download-svg'||act==='zoom') b.disabled = state!=='ok';
    if(act==='retry') b.disabled = state==='loading';
  });
}
function pumlSetState(node, state, msg=''){
  const host=node.querySelector?.('.md-puml-render');
  node.dataset.pumlState=state;
  if(host){ host.dataset.state=state; if(msg) host.innerHTML=msg; }
  pumlSetActions(node,state);
}
function downloadBlob(name, blob){
  const a=document.createElement('a');
  const url=URL.createObjectURL(blob);
  a.href=url; a.download=name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(()=>URL.revokeObjectURL(url), 1000);
}
async function copyText(text){
  if(navigator.clipboard?.writeText) return navigator.clipboard.writeText(text);
  const ta=document.createElement('textarea'); ta.value=text; ta.style.position='fixed'; ta.style.opacity='0';
  document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove();
}
function pumlSvgMarkup(node){
  const svg=node.querySelector?.('.md-puml-render svg');
  return svg ? new XMLSerializer().serializeToString(svg) : '';
}
function pumlEnablePanZoom(node){
  const host=node.querySelector?.('.md-puml-render');
  const svg=host?.querySelector?.('svg');
  if(!host||!svg||host.dataset.pz==='1') return;
  host.dataset.pz='1';
  host.classList.add('pz');
  svg.style.transformOrigin='0 0';
  let scale=1, x=0, y=0, dragging=false, sx=0, sy=0, ox=0, oy=0;
  const apply=()=>{ svg.style.transform=`translate(${x}px,${y}px) scale(${scale})`; };
  const clamp=(v,a,b)=>Math.min(b,Math.max(a,v));
  host.addEventListener('wheel',(e)=>{ e.preventDefault(); const r=host.getBoundingClientRect(); const mx=e.clientX-r.left, my=e.clientY-r.top; const old=scale; scale=clamp(scale*(e.deltaY<0?1.12:0.89),0.2,8); const k=scale/old; x=mx-k*(mx-x); y=my-k*(my-y); apply(); },{passive:false});
  host.addEventListener('pointerdown',(e)=>{ if(e.button!==0) return; dragging=true; sx=e.clientX; sy=e.clientY; ox=x; oy=y; host.setPointerCapture?.(e.pointerId); host.classList.add('dragging'); });
  host.addEventListener('pointermove',(e)=>{ if(!dragging) return; x=ox+(e.clientX-sx); y=oy+(e.clientY-sy); apply(); });
  const end=()=>{ dragging=false; host.classList.remove('dragging'); };
  host.addEventListener('pointerup',end); host.addEventListener('pointerleave',end);
  node._pumlPZ={reset(){scale=1;x=0;y=0;apply();}, zoomIn(){scale=clamp(scale*1.2,0.2,8);apply();}, zoomOut(){scale=clamp(scale/1.2,0.2,8);apply();}};
}
async function hydratePlantumlNode(node){
  if(!node || node.dataset.pumlHydrating==='1') return;
  const enc=node.dataset.puml;
  const host=node.querySelector?.('.md-puml-render');
  if(!enc||!host) return;
  node.dataset.pumlHydrating='1';
  pumlSetState(node,'loading','<span class="tiny muted">Renderizando PlantUML…</span>');
  try{
    if(PUML_CACHE.has(enc)){
      host.innerHTML=PUML_CACHE.get(enc);
      pumlSetState(node,'ok');
      pumlEnablePanZoom(node);
      return;
    }
    if(!token) throw new Error('sesión no autorizada');
    const res = await fetch('/api/plantuml/svg/'+enc, {
      method:'GET',
      headers:{'X-Arqux-Token':token},
      credentials:'same-origin',
      cache:'no-store',
      redirect:'error',
      referrerPolicy:'no-referrer',
      signal:AbortSignal.timeout(15000)
    });
    if(!res.ok){
      let detail='';
      try{ const j=await res.json(); detail=j?.detail||j?.error||''; }catch{}
      throw new Error(detail||('http '+res.status));
    }
    const svg = await res.text();
    PUML_CACHE.set(enc, svg);
    host.innerHTML = svg;
    pumlSetState(node,'ok');
    pumlEnablePanZoom(node);
  }catch(e){
    const msg = e?.message ? ': '+esc(String(e.message).slice(0,160)) : '';
    host.innerHTML = `<div class="puml-error"><span class="tiny muted">No se pudo renderizar PlantUML${msg}.</span><button type="button" class="button tinybtn" data-puml-act="retry" data-puml-target="${esc(node.id||'')}">Reintentar</button></div>`;
    pumlSetState(node,'error');
  }finally{
    node.dataset.pumlHydrating='0';
  }
}
async function hydratePlantuml(root=document){
  const nodes = (root||document).querySelectorAll?.('.md-puml[data-puml]')||[];
  if(!nodes.length) return;
  const io=pumlObserver();
  for(const node of nodes){
    if(node.dataset.pumlState==='ok'||node.dataset.pumlState==='loading') continue;
    if(io) io.observe(node); else hydratePlantumlNode(node);
  }
}
async function handlePumlAction(act, node){
  if(!node) return;
  if(act==='retry'){ node.dataset.pumlState=''; hydratePlantumlNode(node); return; }
  if(act==='copy-src'){ await copyText(pumlSource(node)); toast('Fuente PlantUML copiada'); return; }
  if(act==='copy-svg'){ const svg=pumlSvgMarkup(node); if(svg){ await copyText(svg); toast('SVG copiado'); } return; }
  if(act==='download-svg'){ const svg=pumlSvgMarkup(node); if(svg) downloadBlob((node.id||'diagram')+'.svg', new Blob([svg],{type:'image/svg+xml'})); return; }
  if(act==='download-puml'){ downloadBlob((node.id||'diagram')+'.puml', new Blob([pumlSource(node)],{type:'text/plain'})); return; }
  if(act==='zoom'){
    const svg=pumlSvgMarkup(node); if(!svg) return;
    openZoom('Diagrama PlantUML', `<div class="md-puml-zoom"><div class="md-puml-zoom-controls"><button type="button" class="button tinybtn" data-puml-zoom="in">+</button><button type="button" class="button tinybtn" data-puml-zoom="out">−</button><button type="button" class="button tinybtn" data-puml-zoom="reset">Ajustar</button></div><div class="md-puml-render pz" data-state="ok">${svg}</div></div>`, node.id||'');
    const host=$('zoombody')?.querySelector?.('.md-puml-render');
    const zsvg=host?.querySelector?.('svg');
    if(host&&zsvg){
      host.dataset.pz='1'; zsvg.style.transformOrigin='0 0';
      let scale=1,x=0,y=0,dragging=false,sx=0,sy=0,ox=0,oy=0;
      const apply=()=>{ zsvg.style.transform=`translate(${x}px,${y}px) scale(${scale})`; };
      const clamp=(v,a,b)=>Math.min(b,Math.max(a,v));
      host.addEventListener('wheel',(e)=>{ e.preventDefault(); const r=host.getBoundingClientRect(); const mx=e.clientX-r.left,my=e.clientY-r.top; const old=scale; scale=clamp(scale*(e.deltaY<0?1.12:0.89),0.2,8); const k=scale/old; x=mx-k*(mx-x); y=my-k*(my-y); apply(); },{passive:false});
      host.addEventListener('pointerdown',(e)=>{ if(e.button!==0) return; dragging=true; sx=e.clientX; sy=e.clientY; ox=x; oy=y; host.setPointerCapture?.(e.pointerId); host.classList.add('dragging'); });
      host.addEventListener('pointermove',(e)=>{ if(!dragging) return; x=ox+(e.clientX-sx); y=oy+(e.clientY-sy); apply(); });
      const end=()=>{ dragging=false; host.classList.remove('dragging'); };
      host.addEventListener('pointerup',end); host.addEventListener('pointerleave',end);
      $('zoombody')?.querySelectorAll?.('[data-puml-zoom]').forEach(b=>{
        b.addEventListener('click',()=>{ const z=b.dataset.pumlZoom; if(z==='in')scale=clamp(scale*1.2,0.2,8); if(z==='out')scale=clamp(scale/1.2,0.2,8); if(z==='reset'){scale=1;x=0;y=0;} apply(); });
      });
    }
    return;
  }
}
function patchNodes(oldRoot,newRoot){
  if(!oldRoot||!newRoot)return;
  const oldKids=[...oldRoot.childNodes],newKids=[...newRoot.childNodes];
  if(oldKids.length!==newKids.length){oldRoot.replaceChildren(...newKids.map(n=>n.cloneNode(true)));return;}
  for(let i=0;i<oldKids.length;i++)patchNode(oldKids[i],newKids[i]);
}
function patchNode(oldNode,newNode){
  if(!oldNode||!newNode)return;
  if(oldNode.nodeType!==newNode.nodeType||oldNode.nodeName!==newNode.nodeName){oldNode.replaceWith(newNode.cloneNode(true));return;}
  if(oldNode.nodeType===3){if(oldNode.textContent!==newNode.textContent)oldNode.textContent=newNode.textContent;return;}
  if(oldNode.nodeType!==1)return;
  const oldAttrs=new Map([...oldNode.attributes].map(a=>[a.name,a.value])),newAttrs=new Map([...newNode.attributes].map(a=>[a.name,a.value]));
  for(const [k,v] of newAttrs)if(oldAttrs.get(k)!==v)oldNode.setAttribute(k,v);
  for(const k of oldAttrs.keys())if(!newAttrs.has(k))oldNode.removeAttribute(k);
  patchNodes(oldNode,newNode);
}
function renderSoft(){
  const inner=$('inner');if(!inner)return render(true);
  const scroll=$('content')?.scrollTop||0,activeId=document.activeElement?.id;
  const wrapper=document.createElement('div');wrapper.innerHTML=page();
  if(wrapper.innerHTML===inner.innerHTML){renderSource();return;}
  patchNodes(inner,wrapper);
  if($('content'))$('content').scrollTop=scroll;
  if(activeId)document.getElementById(activeId)?.focus({preventScroll:true});
  decorateCharts();renderInspector();renderSource();hydratePlantuml();applyMdZoom();
}
function render(restore=false){const sameView=lastRenderedId===cur().id&&lastRenderedView===cur().view,liveScroll=$('content').scrollTop;if(sameView&&liveScroll>0)cur().scroll=liveScroll;const scrollTarget=sameView?Math.max(liveScroll,Number(cur().scroll)||0):(restore?Number(cur().scroll)||0:0);for(const t of UI.tabs)for(let i=0;i<t.stack.length;i++)if(t.stack[i].id==='projects')t.stack.splice(i,1,newState('home'));for(const t of UI.tabs)if(t.pos>=t.stack.length)t.pos=t.stack.length-1;const focused=document.activeElement,focusId=focused?.id,caret=focused?.selectionStart;
// Restaurar foco por identidad de control (botones de lista/selección sin id estable).
const focusKey=!focusId&&focused?.dataset?['traceIssue','traceEvent','issue','knowcap','knowsel','knowmore','tracetab','knowtab','view','filterGo','sesref','retry','evidenceRead','expand','dismiss','issuego','issueProject'].find(k=>focused.dataset[k]!=null):null;
const focusSel=focusKey?'[data-'+focusKey.replace(/[A-Z]/g,c=>'-'+c.toLowerCase())+'="'+CSS.escape(focused.dataset[focusKey])+'"]':'';if(authDenied){$('crumb').innerHTML='';$('inspector').hidden=true;$('inner').innerHTML=heading('Conexión','Lectura no autorizada','No se muestran datos de una autorización anterior.')+notice(sourceError||'Reabre el portal autorizado desde ArqUX.')+`<button class="button" data-act="refresh">Reintentar lectura</button>`;renderSource();return;}nav();$('crumb').innerHTML=((c=>c.length>1?c.slice(0,-1):c)(chain(cur().id))).map((e,i)=>`${i?'<span>›</span>':''}<button data-go="${esc(e.id)}">${esc(e.name)}</button>`).join('');$('tabs').innerHTML=UI.tabs.map(t=>`<div class="tab ${t.id===UI.active?'active':''}"><button data-tab="${t.id}" role="tab" aria-selected="${t.id===UI.active}">${esc(tabTitle(E.get(t.stack[t.pos].id),t.stack[t.pos]))}</button>${UI.tabs.length>1?`<button class="close" data-close-tab="${t.id}" aria-label="Cerrar pestaña">×</button>`:''}</div>`).join('')+'<button class="iconbtn" data-act="new-tab" aria-label="Nueva pestaña">+</button>';$('back').disabled=tab().pos===0;$('forward').disabled=tab().pos===tab().stack.length-1;const _up=$('up');if(_up)_up.disabled=!(entity()?.parent);$('inner').innerHTML=(!token?`<div class="source-warning frozen">${notice('Datos del paquete empaquetado — lectura congelada, no es la realidad actual. Sesión viva no autorizada en esta pestaña. Reabre el portal desde el comando autorizado; no se restaura una sesión previa automáticamente.')}</div>`:'')+(connection==='error'?`<div class="source-warning">${notice(sourceError+' · Se conserva la última fuente válida, no es una lectura actual.')}</div>`:connection==='loading'?`<div class="source-warning">${notice('Consultando fuente viva. Los datos visibles corresponden a la fuente indicada.',true)}</div>`:'')+page();decorateCharts();renderInspector();renderSource();hydratePlantuml();applyMdZoom();$('content').scrollTop=scrollTarget;lastRenderedId=cur().id;lastRenderedView=cur().view;if(focusId&&focused!==document.activeElement){const target=$(focusId);if(target){target.focus({preventScroll:true});if(typeof caret==='number'&&target.type==='text')target.setSelectionRange(caret,caret)}}else if(focusSel&&focused!==document.activeElement){const target=document.querySelector(focusSel);if(target)target.focus({preventScroll:true})}try{history.replaceState({tab:UI.active,pos:tab().pos},'','#'+encodeURIComponent(cur().id))}catch{}}
const TRACE_PAGE=50;
function traceEventsFiltered(){return S.events.filter(e=>(cur().filter==='all'||(cur().filter==='anonymous'?e.actor==='anonymous':e.kind===cur().filter))&&JSON.stringify(e).toLowerCase().includes(cur().q.toLowerCase()))}
function eventsList(){const events=traceEventsFiltered(),pages=Math.max(1,Math.ceil(events.length/TRACE_PAGE)),p=Math.min(Number(cur().tracePage)||0,pages-1),rows=events.slice(p*TRACE_PAGE,p*TRACE_PAGE+TRACE_PAGE),selected=cur().traceEvent||'';const pager=pages>1?`<div class="row" style="margin-top:8px"><button class="button" data-act="trace-prev" ${p===0?'disabled':''} aria-label="Página anterior de eventos">← Anterior</button><span class="tiny muted">página ${p+1} de ${pages}</span><button class="button" data-act="trace-next" ${p>=pages-1?'disabled':''} aria-label="Página siguiente de eventos">Siguiente →</button></div>`:'';return `<div class="bp-list knowledge-list">${rows.map(e=>{const active=e.id===selected;return `<button class="bp-item ${active?'active':''}" data-trace-event="${esc(e.id)}" aria-current="${active?'true':'false'}" title="${esc(e.detail||'')}"><span class="bp-item-main"><b>${esc(e.id)} · ${esc(e.kind)}</b><span>${esc(e.detail)}</span></span>${active?'<span class="pill ok">Seleccionado</span>':(e.actor==='anonymous'?'<span class="status-ico warn" title="Actor no registrado" role="img" aria-label="Actor no registrado">!</span>':'<span class="status-ico ok" title="Actor registrado" role="img" aria-label="Actor registrado">✓</span>')}</button>`}).join('')}</div>${pager}<p class="tiny muted" style="margin-top:8px">${rows.length} visibles · ${events.length} coinciden con el filtro · ${S.events.length} incluidos de ${fmt(A.events)} reportados. Orden de la fuente; no es una serie temporal.</p>`+(events.length?'':notice(S.events.length?'Sin coincidencias con los filtros actuales; no equivale a ausencia de registros.':'No hay registros de evidencia incluidos en esta lectura.',true))}
const signal=(id,title,desc)=>`<div class="signal">${icon('alert')}<button data-go="${esc(id)}"><b>${esc(title)}</b><small>${esc(desc)}</small></button>${preview(id)}</div>`;
function confidenceCard(v,compact=false){return `<article class="confidence-card sev-${esc(v.severity)}"><div class="confidence-head"><span class="confidence-badge">${esc(v.label)}</span><span class="tiny muted">${esc(v.ownerLabel)}</span></div><h3>${esc(v.title)}</h3><p>${esc(v.summary)}</p>${v.impact?`<p class="tiny muted"><b>Impacto:</b> ${esc(v.impact)}</p>`:''}${v.action?`<p class="small"><b>Qué hacer:</b> ${esc(v.action)}</p>`:''}${compact?'':`<details class="confidence-tech"><summary>Ver detalle técnico</summary><code>${esc(v.technical)}</code></details>`}</article>`;}
function confidenceCards(drift,{compact=false}={}){return confidenceGroups(drift).map(g=>`<div class="confidence-group"><h3 class="confidence-group-title">${esc(g.label)}</h3>${g.items.map(v=>confidenceCard(v,compact)).join('')}</div>`).join('');}
function confidencePanel(drift,{title='Avisos de confianza',compact=false,limit=null,action=''}={}){const all=Array.isArray(drift)?drift:[];const list=limit==null?all:all.slice(0,limit);const body=`<p class="small muted">Una señal no es un fallo de salud: es una diferencia entre registros. Te decimos qué pasó, a qué afecta y qué hacer.</p>`+(confidenceCards(list,{compact})||notice('No hay diferencias entre registros en esta lectura.',true))+`<p class="tiny muted" style="margin-top:8px">${all.length} avisos · describen confianza, no salud. No equivalen a decisiones humanas.</p>`;return panel(title,body,action);}
let sessionRootsPromise=null;
function loadSessionRoots(){
  if(sessionRootsPromise)return sessionRootsPromise;
  sessionRootsPromise=apiCall(token,'cortex_corpus_query',{pattern:'timelog/SES'}).then(q=>{
    const matches=requireArray(q,'matches').filter(x=>typeof x==='string');
    const root=String(q.root||'').replace(/\\/g,'/');
    return [...new Set(matches.map(m=>{const i=m.indexOf('/.arqux/timelog/');return i>0?m.slice(0,i):null}).filter(Boolean))].map(rel=>root&&rel.startsWith(root+'/')?rel.slice(root.length+1):rel);
  }).catch(e=>{sessionRootsPromise=null;throw e});
  return sessionRootsPromise;
}
const SESSION_WORKSPACE_KEY='sessions:__workspace__';
function workspaceSessionResource(){
  return resource(SESSION_WORKSPACE_KEY,async()=>{
    const rels=await loadSessionRoots();
    const settled=await Promise.allSettled(rels.map(async relPath=>{
      const data=await apiCall(token,'timelog_summary',{period:'project',path:relPath});
      const found=S.projects.find(x=>{try{return projectPath(S.projects,x.id)===relPath}catch{return false}});
      return {project:found?.id||relPath.split('/').pop(),data};
    }));
    const sets=settled.filter(x=>x.status==='fulfilled').map(x=>x.value);
    return {rows:normalizeSessionSets(sets),failed:settled.filter(x=>x.status==='rejected').length};
  });
}
function sessionPanel(level, project=null){
  if(!token)return notice('Actividad de sesiones requiere lectura viva.',true);
  if(connection!=='live')return `<section class="panel sessions section"><div class="sectionhead"><h2>Actividad de sesiones</h2><span class="tiny muted">timelog.summary</span></div><div class="notice neutral">Esperando la lectura viva…</div></section>`;
  const key=level==='workspace'?SESSION_WORKSPACE_KEY:'sessions:'+project;
  const r=level==='workspace'?workspaceSessionResource():resource(key,async()=>{
    const data=await apiCall(token,'timelog_summary',{period:'project',path:projectPath(S.projects,project)});
    return {rows:normalizeSessionSets([{project,data}]),failed:0};
  });
  if(r.state==='loading')return `<section class="panel sessions section"><div class="sectionhead"><h2>Actividad de sesiones</h2><span class="tiny muted">timelog.summary</span></div><div class="notice neutral">Reuniendo timelogs${level==='workspace'?' de los proyectos':''}…</div></section>`;
  if(r.state==='error')return `<section class="panel sessions section"><div class="sectionhead"><h2>Actividad de sesiones</h2></div><div class="notice">Lectura no disponible: ${esc(r.error)} <button class="button" data-retry="${esc(key)}">Reintentar</button></div></section>`;
  return renderSessionsPanel(sessionStats(r.data.rows),{level,project,rows:r.data.rows,failed:r.data.failed,at:r.at});
}
function statusNow(){const fr=freshness(),n=v=>typeof v==='number'?fmt(v):'—';return `<section class="panel section statusnow" aria-labelledby="nowtitle"><div class="sectionhead"><h2 id="nowtitle">Estado ahora</h2><span class="pill ${fr.cls==='ok'?'ok':fr.cls==='warn'?'warn':'bad'}">${esc(fr.t)}</span></div><div class="grid metrics">${metric('governance',W.health.pass,'Controles pass','Fail '+n(W.health.fail)+' · Warn '+n(W.health.warn),'greentext')}${metric('attention',S.intervention.decision_requests?.available?S.intervention.decision_requests.count:'—','Solicitudes de decisión','Bloqueos '+n(S.intervention.blocked_blps)+' · planes en curso '+n(S.intervention.in_progress_blps),'warntext')}${metric('sources',A.cycles_open,'Ciclos abiertos del proyecto','de '+n(A.cycles)+' reportados')}${metric('sources',S.events.length,'Eventos incluidos','de '+n(A.events)+' reportados')}</div><p class="tiny muted">Frescura: ${esc(fr.detail)} · “—” significa no suministrado, no cero.</p></section>`}
function glossaryPanel(){const terms=[['BLP',glosario('BLP')],['AC',glosario('AC')],['HUMAN',glosario('HUMAN')],['PULSE',glosario('PULSE')],['meta-brain','Registro de proyectos y lecciones a nivel workspace; no es la verdad de cada proyecto.'],['LNG',glosario('LNG')],['KNW',glosario('KNW')]];return `<details class="panel section glossary"><summary><h2>Glosario de términos</h2></summary><dl>${terms.map(([t,d])=>`<dt>${esc(t)}</dt><dd>${esc(d)}</dd>`).join('')}</dl></details>`}
function home(){const att=Object.entries({g:S.intervention.decision_requests?.available?S.intervention.decision_requests.count:null,b:S.intervention.blocked_blps,d:S.drift.length}),attTot=att.reduce((s,[,v])=>s+(typeof v==='number'?v:0),0),attPart=att.some(([,v])=>typeof v!=='number');const minid=(v,l,c,go2)=>{const rest=typeof v==='number'?Math.max(attTot-v,0):null;return donutCard(l,donut([{v:v??0,c,l}],fmt(v),{rest:rest!=null?{v:rest,l:'Otras señales'}:null}),'',go2)};const cyc=aggCycles(),bRest=aggRest('blps'),tRest=aggRest('tasks');const stat=(d,k)=>d.counts[k];return `<div class="home">`+heading('Visión operativa','Tu espacio de trabajo','Indicadores del proyecto activo y del espacio; cada cifra declara su ámbito.',btn('compare','Comparar proyectos'))+statusNow()+viewTabs('Vista de Inicio',[['overview','Indicadores'],['projects','Proyectos',' title="Vista del inventario dentro de Inicio (no es un destino del menú)"']],'data-view',cur().view||'overview')+`<p class="tiny muted" style="margin:-4px 0 12px">${esc(glosario('BLP'))} ${esc(glosario('AC'))}</p><div role="tabpanel">`+(cur().view==='projects'?projectsBody():`<div class="donuts section">${orderHtml('home',{health:donutCard('Salud del workspace',donut([{v:W.health.pass,c:HPAL.pass,l:'Pass'},{v:W.health.warn,c:HPAL.warn,l:'Warn'},{v:W.health.fail,c:HPAL.fail,l:'Fail'}],fmt(W.health.pass)),'Controles de governance','governance'),projects:donutCard('Proyectos',donut([{v:W.meta_brain_projects,c:HPAL.ready,l:'Meta-brain'}],fmt(W.registered_projects),{rest:{v:W.registered_projects-W.meta_brain_projects,l:'Solo listados'}}),`${fmt(W.governed_roots)} raíces gobernadas`,'view:projects'),cycles:donutCard('Ciclos',donut([{v:cyc.open,c:HPAL.warn,l:'Abiertos'},{v:cyc.closed,c:HPAL.closed,l:'Cerrados'}],fmt(cyc.open)),(cyc.part?'Agregado parcial · ':'')+`${fmt(cyc.total)} reportados`,'cycles'),blueprints:donutCard('Blueprints',donut([{v:stat(bRest,'in_progress'),c:HPAL.warn,l:'En curso'},{v:stat(bRest,'done'),c:HPAL.done,l:'Hechos'},{v:stat(bRest,'blocked'),c:HPAL.blocked,l:'Bloqueados'}],stat(bRest,'done')==null?'—':fmt(stat(bRest,'done')),{rest:{v:bRest.other,l:'Otros'}}),(bRest.part?'Agregado parcial · ':'')+`${fmt(bRest.total)} reportados`,'blueprints'),tasks:donutCard('Tareas',donut([{v:stat(tRest,'open'),c:HPAL.open,l:'Abiertas'},{v:stat(tRest,'done'),c:HPAL.done,l:'Hechas'},{v:stat(tRest,'blocked'),c:HPAL.blocked,l:'Bloqueadas'}],stat(tRest,'done')==null?'—':fmt(stat(tRest,'done')),{rest:{v:tRest.other,l:'Otros'}}),tRest.part?'Sin desglose suministrado en la mayoría de proyectos':`${fmt(tRest.total)} reportadas`,'tasks')})}</div>${sessionPanel('workspace')}${panel('Señales de atención agregadas',`<p class="tiny muted">BLPs bloqueados reportados + incidencias abiertas por fila de proyecto. Los nombres etiquetan las barras; el detalle se explora por proyecto.</p>${hbars(S.projects.map(p=>({l:p.name,v:(p.blps?.blocked||0)+(p.issues_open||0),g:pid(p.id)})),8,HPAL.warn)}`,btn('attention','Mi intervención','link'))}${`<details class="panel section"><summary><h2>Distribución agregada por estado</h2></summary><p class="tiny muted">Desglose secundario; se despliega bajo demanda para no competir con la atención.</p><h3 class="small">Blueprints · suma de estados reportados por proyecto</h3><div style="margin:6px 0 14px">${aggDist('blps',HPAL)}</div><h3 class="small">Tareas · suma de estados reportados por proyecto</h3><div style="margin-top:6px">${aggDist('tasks',HPAL)}</div></details>`}<div class="grid split">${panel('Reconciliación del workspace',facts({'Proyectos listados':W.registered_projects,'En meta-brain':W.meta_brain_projects,'Raíces gobernadas':W.governed_roots,'Subproyectos anidados':W.nested_projects,'Raíces sandbox':W.sandbox_roots})+notice('Inventario vs registro — las diferencias son señales de reconciliación, no errores.',true),btn('governance','Gobernanza','link'))}${confidencePanel(S.drift,{compact:true,limit:3,action:btn('sources','Ver fuentes','link')})}</div>`)+'</div>'+glossaryPanel()+'</div>'}
function projectTable(ps,limit=false){let rows=ps.map(p=>`<tr class="${p.parent?'subrow':''}"><td><div class="tabletitle"><span class="avatar ${p.present===false?'warn':''}" aria-hidden="true">${esc(p.name.slice(0,1).toUpperCase())}</span><button data-go="${esc(pid(p.id))}">${p.parent?'↳ ':''}${esc(p.name)}<span class="sub">${p.parent?'Subproyecto de '+esc(p.parent):p.sandbox?'Sandbox':p.registered===true?'Registrado':p.registered===false?'No registrado':'Registro desconocido'}</span></button></div></td><td class="numcell">${fmt(p.cycles_open)} / ${fmt(p.cycles)}</td><td class="numcell">${fmt(p.blps?.blocked)}</td><td class="numcell">${fmt(p.agents)}</td><td class="numcell">${fmt(p.issues_open)}</td><td>${pill(statusP(p))}</td><td>${preview(pid(p.id))}</td></tr>`).join('');return `<div class="tablewrap"><table><thead><tr><th>Proyecto / alcance</th><th>Ciclos a./total</th><th>BLP blocked</th><th>Agentes</th><th>Issues</th><th>Detalle</th><th></th></tr></thead><tbody>${rows||'<tr><td colspan="7">Sin coincidencias</td></tr>'}</tbody></table></div>`}
function filters(options,placeholder='Filtrar registros…'){return `<div class="filters"><input type="text" id="filterQ" aria-label="Buscar en esta colección" placeholder="${esc(placeholder)}" value="${esc(cur().q)}"><select id="filterState" aria-label="Filtrar estado">${options.map(([v,l])=>`<option value="${esc(v)}" ${cur().filter===v?'selected':''}>${esc(l)}</option>`).join('')}</select><span class="grow"></span><span class="tiny muted">Snapshot · sin filas inventadas</span></div>`}
function hierarchy(rows){const pending=new Map(rows.map(p=>[p.id,p])),out=[];function visit(p){if(!pending.has(p.id))return;pending.delete(p.id);out.push(p);for(const x of [...pending.values()])if(x.parent===p.id)visit(x)}for(const p of rows)if(!p.parent||!pending.has(p.parent)&&!rows.some(x=>x.id===p.parent))visit(p);for(const p of pending.values())visit(p);return out;}
function projectsBody(){let q=cur().q.toLowerCase(),f=cur().filter,ps=S.projects.filter(p=>(p.name+' '+(p.parent||'')).toLowerCase().includes(q)&&(f==='all'||f==='nested'&&p.nested||f==='missing'&&p.present===false||f==='partial'&&p.completeness==='partial'||f==='registered'&&p.registered===true||f==='unregistered'&&p.registered===false||f==='open'&&p.cycles_open>0||f==='blocked'&&p.blps?.blocked>0));return `<section class="panel flush">${filters([['all','Todos'],['open','Ciclos abiertos'],['blocked','Con bloqueo'],['nested','Anidados'],['registered','Registrados'],['unregistered','No registrados'],['missing','Ausentes'],['partial','Detalle parcial']],'Buscar proyecto o padre…')}<div class="scrollhint">${ps.length} de ${S.projects.length} registros incluidos · — = no suministrado</div>${projectTable(hierarchy(ps))}</section>`}
// 'projects' page removed (Inicio is unique): projectsBody() is shared by
// the Proyectos ficha inside Inicio only.
function attention(){
  UI.openBlocks=UI.openBlocks||new Set();UI.dismissed=UI.dismissed||new Set();
  const projName=id=>id==='ARQUX'?'ARQUX':(S.projects.find(p=>p.id===id)?.name||id);
  const rows=[];
  for(const b of S.blps.filter(b=>b.status==='blocked'))rows.push({project:BASE,projectName:BASE,id:b.id,cycle:b.cycle,title:b.title,origin:'blueprint.list',go:bid(b.cycle,b.id),cycleGo:cid(b.cycle)});
  const consulted=['ARQUX'];
  for(const [name,ind] of Object.entries(PI)){
    if(name==='ARQUX'||ind?.state!=='success')continue;
    consulted.push(name);
    for(const b of ind.attention?.blocked_list||[])rows.push({project:name,projectName:projName(name),id:b.id,cycle:b.cycle,title:b.title,origin:'indicators.project',go:sbid(name,b.cycle,b.id),cycleGo:scid(name,b.cycle)});
  }
  const ordered=sortAttention(rows),key=r=>r.project+'/'+r.cycle+'/'+r.id,hidden=new Set(ordered.filter(r=>UI.dismissed.has(key(r))).map(key));
  const reported=S.projects.every(p=>typeof p.blps?.blocked==='number')?S.projects.reduce((s,p)=>s+p.blps.blocked,0):null;
  const counts=attentionCounts(reported,ordered.map(r=>({key:key(r)})),hidden);
  const visible=ordered.filter(r=>UI.showHidden||!UI.dismissed.has(key(r)));
  const confidence=[...S.drift].sort((a,b)=>String(a.id).localeCompare(String(b.id),'es'));
  const coverage=attentionCoverage(counts.loaded,counts.reported,consulted)+(counts.reported!=null&&counts.loaded<counts.reported?' · cobertura parcial: el detalle de cada proyecto se incluye al cargarlo':'');
  const card=r=>{const k=key(r),open=UI.openBlocks.has(k),hasGo=E.has(r.go),hasCycle=E.has(r.cycleGo);return `<div class="attention ${open?'open':''}">${icon('alert')}<div class="grow"><button class="blkhead" data-expand="${esc(k)}"><h3>${esc(r.id)} · ${esc(r.title||'Sin título')}</h3><p class="small muted">${esc(r.projectName)} · Bloqueo reportado · Causa no suministrada · ${open?'▾':'▸'}</p></button><button class="iconbtn" data-dismiss="${esc(k)}" aria-label="${UI.dismissed.has(k)?'Restaurar en vista':'Ocultar de esta vista'}" title="Solo vista, sin mutación">×</button></div>${open?`<div class="blkact"><p class="tiny muted">Entidad ${esc(r.id)} · Proyecto ${esc(r.projectName)} · Ciclo ${esc(r.cycle)} · Categoría bloqueo reportado · Causa no suministrada · Origen ${esc(r.origin)}</p><p class="small"><b>Siguiente acción:</b> revisar el contrato y su evidencia; acción automática no determinada con los datos disponibles.</p><div class="row">${hasGo?btn(r.go,'Abrir'):`<button class="button" data-drill="${esc(r.project)}" data-then="${esc(r.go)}">Cargar proyecto</button>`}${hasCycle?btn(r.cycleGo,'Ciclo '+esc(r.cycle),'link'):''}${hasGo?`<button class="button" data-srcview="${esc(r.go)}">Registro original</button>`:''}${hasCycle?`<button class="button" data-focus="${esc(r.cycleGo)}">Contexto del ciclo</button>`:''}</div><p class="tiny muted" style="margin-top:8px">Diagnóstico de solo lectura — ninguna acción muta governance. Escalar requiere un gobernador vía MCP.</p></div>`:''}</div>`;};
  return heading('Intervención y diagnóstico','Tu atención','Ordena por categoría: solicitudes de decisión explícitas, bloqueos reportados y confianza de datos. Cada fila muestra entidad, proyecto, causa u origen disponible; ocultar es local y no muta governance.')+`<div class="grid metrics">${metric('attention',S.intervention.decision_requests?.available?S.intervention.decision_requests.count:'—','Solicitudes de decisión',glosario('HUMAN'))}${metric('blueprints',counts.reported,'Blueprints bloqueados reportados',glosario('BLP'),'warntext').replace('data-go="blueprints"','data-filter-go="blueprints" data-status="blocked"')}${metric('sources',S.drift.length,'Señales de consistencia','No equivalen a decisiones humanas')}${metric('issues',A.issues_open,'Incidencias abiertas ARQUX','Separados de intervención')}</div><div class="grid columns"><div>${panel('Solicitudes de decisión',notice(`Solicitudes de decisión: ${S.intervention.decision_requests?.available?fmt(S.intervention.decision_requests.count):'no disponibles'}. ${esc(S.intervention.decision_requests?.reason||'La fuente no permite confirmarlas; se muestran los bloqueos conocidos.')}`,true))}${panel('Bloqueos reportados',`<p class="small muted">${counts.loaded} cargados · ${counts.visible} visibles sin ocultos · ${counts.hidden} ocultos</p><button class="button" data-act="show-hidden">${UI.showHidden?'No mostrar ocultos':'Mostrar ocultos ('+counts.hidden+')'}</button>`+(visible.map(card).join('')||notice(attentionEmpty(counts.reported,counts.hidden),true))+`<p class="tiny muted" style="margin-top:8px">${esc(coverage)}</p>`)}</div>${confidencePanel(confidence,{compact:true})}</div>`;
}
function tabsFor(e){const id=e?.id||'';if(id.startsWith('p:'))return [['overview','Resumen'],['content','Contenido'],['relations','Relaciones'],['credentials','Credenciales']];if(id.startsWith('cycle:')||id.startsWith('blp:')||id.startsWith('task:'))return [['overview','Resumen'],['content','Contenido'],['relations','Relaciones']];if(id.startsWith('identity:'))return [['overview','Resumen'],['contract','Contrato'],['relations','Relaciones']];if(id.startsWith('skill:'))return [['overview','Resumen'],['content','Contenido'],['relations','Relaciones']];if(id.startsWith('content:'))return [['content','Contenido']];if(id.startsWith('event:'))return [['overview','Resumen'],['relations','Relaciones']];return [['overview','Resumen'],['relations','Relaciones']]}
// Barra de vistas homologada: role=tablist/tab + aria-selected (auditoría W-1).
const viewTabs=(label,items,attr,current)=>`<div class="viewbar" role="tablist" aria-label="${esc(label)}">${items.map(([v,l,extra=''])=>`<button role="tab" ${attr}="${esc(v)}" aria-selected="${current===v}" class="${current===v?'active':''}"${extra}>${l}</button>`).join('')}</div>`;
function viewbar(e){const tabs=tabsFor(e);if(!tabs.some(([v])=>v===cur().view))cur().view='overview';return viewTabs('Vistas del detalle',tabs,'data-view',cur().view)}
function entityHead(e,sub){return heading(e.type==='folder'?'Proyecto':e.type==='clock'?'Ciclo / sesión':e.type==='file'?'Entidad de trabajo':'Detalle de entidad',e.name,sub||e.sub||e.source||'',`<button class="button" data-act="up" ${e.parent?'':'disabled'} title="Subir al contenedor">↑ ${e.parent?'Subir a '+esc(E.get(e.parent)?.name||''):'Subir'}</button><button class="button" data-favorite="${esc(e.id)}">${icon('star')} ${UI.favorites.includes(e.id)?'Quitar favorito':'Favorito'}</button><button class="button" data-new="${esc(e.id)}">Abrir en pestaña +</button>${mcpCmd(e)?`<button class="button" data-mcp="${esc(e.id)}" title="Copiar referencia de lectura (no ejecuta)">⧉ Copiar contexto</button>`:''}<button class="button" data-act="toggle-source" aria-expanded="${cur().sourceOpen?'true':'false'}">${cur().sourceOpen?'Ocultar registro original':'Ver registro original'}</button>`)+viewbar(e)}
function ajustes(){const p=UI.prefs;
const sw=(k,label,pal)=>`<button class="palswatch ${p.palette===k?'active':''}" data-pref-palette="${esc(k)}" title="${esc(label)}"><span class="swdots">${[pal.done,pal.in_progress,pal.open,pal.blocked,pal.rest].map(c=>`<i style="background:${c}"></i>`).join('')}</span><span>${esc(label.split(' — ')[0])}</span><small>${esc(label.split(' — ')[1]||'')}</small></button>`;
const seg=(name,cur,opts)=>`<div class="seg" role="group" aria-label="${esc(name)}">${opts.map(([v,l])=>`<button class="${String(cur)===String(v)?'active':''}" data-pref-seg="${esc(name)}" data-val="${esc(v)}">${esc(l)}</button>`).join('')}</div>`;
const picker=(k,l)=>`<label class="picker"><input type="color" data-pref="${esc(k)}" value="${esc(p[k]||'#142631')}"><span>${esc(l)}</span></label>`;
const preview=`<div data-chart="Vista previa de paleta">`+donut([{v:8,c:HPAL.done,l:'Hechos'},{v:5,c:HPAL.in_progress,l:'En curso'},{v:3,c:HPAL.open,l:'Abiertos'},{v:2,c:HPAL.blocked,l:'Bloqueados'}],'8',{rest:{v:4,l:'Otros'}})+`</div>`;
return heading('Personalización','Ajustes','Cambios locales al instante — solo afectan tu vista y se conservan entre sesiones en este equipo. No mutan governance.')+
`<div class="grid columns"><div>
${panel('Paleta de indicadores',`<p class="tiny muted">Las paletas curadas conservan el contraste verificado. El acento personalizado tiñe solo los estados activos; hecho/bloqueado/fallo conservan su semántica.</p><div class="palgrid">${Object.entries(PALETTES).map(([k,x])=>sw(k,x.label,x.pal)).join('')}<button class="palswatch ${p.palette==='custom'?'active':''}" data-pref-palette="custom"><span class="swdots"><i style="background:${esc(p.accent)}"></i><i style="background:${esc(p.accent)};opacity:.7"></i><i style="background:${esc(p.accent)};opacity:.45"></i><i style="background:${PALETTES.arqux.pal.done}"></i><i style="background:${PALETTES.arqux.pal.blocked}"></i></span><span>Personalizada</span><small>acento propio</small></button></div>${p.palette==='custom'?`<div class="prefrow" style="margin-top:10px">${picker('accent','Color de acento')}</div>`:''}`)}
${panel('Texto',`<div class="prefrow"><span>Escala</span>${seg('scale',p.scale,[['90','90%'],['100','100%'],['110','110%'],['125','125%']])}</div><div class="prefrow"><span>Familia</span>${seg('family',p.family,[['system','Sistema'],['serif','Serifa'],['mono','Mono'],['rounded','Redonda']])}</div><p class="tiny muted" style="margin-top:8px">La escala agranda todo el contenido (texto y gráficos); la familia cambia la tipografía del portal.</p>`)}
${panel('Tinta y tema',`<div class="prefrow"><span>Tema</span>${seg('theme',p.theme,[['light','Claro'],['dark','Oscuro']])}</div><div class="prefrow"><span>Colores</span>${picker('ink','Tinta principal')}${picker('muted','Tinta secundaria')}</div><p class="tiny muted" style="margin-top:8px">Vacío = el color de fábrica del tema activo.</p>`)}
</div><div>
${panel('Vista previa',preview+`<p class="tiny muted" style="text-align:center">Dona de muestra con la paleta activa.</p>`,`<button class="button" data-act="reset-prefs">Restablecer fábrica</button>`)}
${panel('Persistencia',notice('Los ajustes se guardan en el estado del portal de este workspace — sobreviven recargas y nuevas pestañas. Restablecer devuelve todo a fábrica.',true))}
</div></div>`}
function projectVision(e,p,ind){const subs=S.projects.filter(x=>x.parent===p.id);
const att=Object.entries({b:ind.attention?.blocked_blps,i:ind.attention?.issues_open,c:ind.cycles?.inconsistent});
const attPart=att.some(([,v])=>typeof v!=='number');
// Compact attention strip (Architect directive): homologated signal chips —
// dot + number + label, one line — instead of a 3-donut tray. Prominence
// comes from position (always first), not size.
const asig=(v,l,c,attr)=>`<button class="attnsig" ${attr}><i style="background:${c}"></i><b>${fmt(v)}</b><span>${esc(l)}</span></button>`;
// Single template: id resolvers collapse by data — scid/bid equal cid/bid
// when p.id==='ARQUX', and colId resolves the right collection id for both.
const eid=c=>scid(p.id,c),bid2=c=>sbid(p.id,c.cycle,c.id),sig=(s,go)=>`<button class="signal"${go?` data-go="${esc(go)}"`:''}>${icon('alert')}<div class="grow">${s}</div></button>`;
const bSegs=[{v:ind.blueprints?.done,c:HPAL.done,l:'Hechos'},{v:ind.blueprints?.in_progress,c:HPAL.in_progress,l:'En curso'},{v:ind.blueprints?.blocked,c:HPAL.blocked,l:'Bloqueados'}];
const bRest={v:(ind.blueprints?.total??0)-(ind.blueprints?.done??0)-(ind.blueprints?.in_progress??0)-(ind.blueprints?.blocked??0),l:'Otros'};
const tSegs=[{v:ind.tasks?.done,c:HPAL.done,l:'Hechas'},{v:ind.tasks?.open,c:HPAL.open,l:'Abiertas'},{v:ind.tasks?.blocked,c:HPAL.blocked,l:'Bloqueadas'}];
const tRest={v:(ind.tasks?.total??0)-(ind.tasks?.done??0)-(ind.tasks?.open??0)-(ind.tasks?.blocked??0),l:'Otros'};
const cSegs=[{v:ind.cycles?.open,c:HPAL.warn,l:'Abiertos'},{v:(ind.cycles?.closed??0)-(ind.cycles?.inconsistent??0),c:HPAL.closed,l:'Cerrados'},{v:ind.cycles?.inconsistent,c:HPAL.blocked,l:'Cierre inc.'}];
const cycleList=ind.cycles?.list||[];
const selCycle=(()=>{const s=cur().selCycle;if(s&&cycleList.some(c=>c.id===s))return s;return (cycleList.find(c=>c.status==='open')||cycleList[cycleList.length-1])?.id||null})();
if(selCycle)cur().selCycle=selCycle;
const track=cycleList.map(c=>`<button data-cycle-pick="${esc(c.id)}" aria-pressed="${c.id===selCycle}" class="${c.id===selCycle?'sel ':''}${c.status==='open'?'open':c.inconsistent?'inconsistent':''}" title="${esc(c.id)} · ${esc(c.inconsistent?'inconsistente':c.status)}">${esc(c.id.replace('CYCLE-',''))}</button>`).join('');
const cycleBlps=selCycle?selectScoped(E.values(),'blueprints',p.id,selCycle):[];
const cycleBlpList=cycleBlps.length?`<div class="cycle-blps">${cycleBlps.map(b=>`<button class="cycle-blp" data-go="${esc(b.id)}"><span><b>${esc(b.name)}</b>${b.sub?`<small>${esc(b.sub)}</small>`:''}</span>${statusIcon(b.raw?.status||'Reportado')}</button>`).join('')}</div>`:notice(selCycle?'Sin BLPs incluidos para el ciclo seleccionado.':'Sin ciclos documentados.',true);
const blockedRows=(ind.attention?.blocked_list||[]).map(b=>{const id=bid2(b),lbl=`${b.id} · ${b.title||'sin título'}`,sub=`${b.cycle} · estado bloqueado`;return sig(`<div><b>${esc(lbl)}</b><small>${esc(sub)}</small></div>`,E.has(id)?id:null)}).join('');
const driftRows=confidenceCards(ind.drift||[],{compact:true});
return `<div class="attnstrip section"><div class="attnrow">${asig(att[0][1],'Contratos bloqueados',HPAL.fail,`data-go="${esc(colId('blueprints',p.id))}"`)}${asig(att[1][1],'Incidencias abiertas',HPAL.warn,`data-issuego="${esc(p.id)}"`)}${asig(att[2][1],'Ciclos inconsistentes',HPAL.open,`data-go="${esc(colId('cycles',p.id))}"`)}<span class="attnnote">${attPart?'Cobertura parcial · ':''}Señales reportadas — no equivalen a decisiones humanas</span></div></div>
<div class="donuts section">${orderHtml('project',{blueprints:donutCard('Blueprints',donut(bSegs,fmt(ind.blueprints?.done),{rest:bRest}),`${fmt(ind.blueprints?.total)} documentados`,colId('blueprints',p.id)),tasks:donutCard('Tareas',donut(tSegs,fmt(ind.tasks?.done),{rest:tRest}),`${fmt(ind.tasks?.total)} documentadas`,colId('tasks',p.id)),cycles:donutCard('Ciclos',donut(cSegs,fmt(ind.cycles?.open)),`${fmt(ind.cycles?.total)} documentados`,colId('cycles',p.id)),knowledge:knowledgeCard(p)})}</div>
${sessionPanel('project',p.id)}
<div class="grid columns"><div>${panel('Evolución por ciclo',`<p class="tiny muted">Secuencia ordinal; sin fechas de inicio/cierre suministradas. ${!SCOPED[p.id]?'El primer acceso al proyecto carga el detalle vivo de ciclos y BLPs.':''}</p><div class="cycle-picker"><label class="tiny muted" for="cycleSel">Ir a ciclo</label><select id="cycleSel" data-cycle-select="1" aria-label="Elegir ciclo">${cycleList.map(c=>`<option value="${esc(c.id)}" ${c.id===selCycle?'selected':''}>${esc(c.id)}${c.status==='open'?' · abierto':''}${c.inconsistent?' · cierre inconsistente':''}</option>`).join('')}</select><span class="tiny muted">${cycleList.length} ciclos</span><button class="link" data-go="${esc(colId('cycles',p.id))}">Ver todos</button></div><div class="cycletrack" data-chart="Evolución por ciclo">${track||notice('Sin ciclos documentados.',true)}</div><div class="legend"><span><i style="background:#167a55"></i>Cerrado</span><span><i style="background:#2e9c8b"></i>Abierto</span><span><i style="background:#d49a37"></i>Cierre inconsistente</span></div><div class="cycle-blps-head"><h3 class="small">${selCycle?'BLPs de '+esc(selCycle):'BLPs del ciclo'}</h3>${selCycle&&E.has(eid(selCycle))?`<button class="link" data-go="${esc(eid(selCycle))}">Abrir ciclo</button>`:''}</div>${cycleBlpList}`,btn(colId('cycles',p.id),'Inventario','link'))}${blockedRows?panel('Bloqueos documentados',blockedRows):''}${subs.length?`<section class="panel flush"><div class="panelhead"><h2>Subproyectos</h2></div>${projectTable(subs)}</section>`:''}</div><div>${panel('Cobertura y gobierno',`${pill(statusP(p))}${facts({'Registro':p.registered===true?'Sí':p.registered===false?'No':null,'Presente':p.present===true?'Sí':p.present===false?'No':null,'Padre':p.parent,'Eventos reportados':ind.events,'Agentes activos':ind.agents,'Versión del brain':ind.brain_version})}${subs.length?`<div class="subproj-pick"><label class="tiny muted" for="subprojSel">Subproyecto</label><select id="subprojSel"><option value="">Elegir subproyecto…</option>${subs.map(s=>`<option value="${esc(s.id)}">${esc(s.name)}</option>`).join('')}</select></div>`:''}${notice('Los indicadores de este panel provienen de indicators.project — la misma computación que un agente MCP lee.',true)}`,btn('sources','Fuentes','link'))}${driftRows?panel('Avisos de confianza',driftRows+`<p class="tiny muted" style="margin-top:8px">Avisos de confianza — no equivalen a fallos de salud.</p>`):''}${panel('Procedencia',facts({'Handler':'indicators.project','Ámbito':ind.project?.scope,'Lectura':ind.generated_at,'Nivel':'proyecto'}))}</div></div>`}
/* Credenciales del proyecto — metadatos + gestión humana tipada (BLP-001 CYCLE-24). */
function credentialKindOf(kinds,id){const list=Array.isArray(kinds)?kinds:[];return list.find(k=>k.id===id)||list[0]||null}
function defaultEnvTemplate(tpl,name){return String(tpl||'').replaceAll('{name}',String(name||'CREDENTIAL'))}
function vaultOnboarding(name,extra){const err=cur().credError?`<div class="notice" role="status" id="credError">${esc(cur().credError)}</div>`:'';return panel('Vault no inicializado',`<div class="notice" role="status">El proyecto <b>${esc(name)}</b> todavía no tiene vault inicializado. Podés inicializarlo desde este portal como escritura humana same-site; la clave maestra nunca cruza HTTP.</div>${err}<div class="row"><button class="button primary" data-vault-init="1">Inicializar vault</button><button class="button" data-retry="secrets:${esc(name)}">Reintentar</button></div><p class="tiny muted">Equivalente CLI: <code>arqux vault init --path .</code>.</p>`,`<span class="pill warn">SIN VAULT</span>`)+(extra||'')}
function projectCredentials(e){
  const name=projectOf(e),base=projectPath(S.projects,name);
  const head=heading('Seguridad del proyecto','Credenciales','Alta, edición, rotación y baja por tipo. Los valores nunca se muestran; el agente los usa por binding y política.');
  if(!token)return head+notice('Lectura viva requerida.',true);
  const key='secrets:'+name,vkey='secrets-verify:'+name,kkey='secrets-kinds:'+name;
  const r=resource(key,()=>apiCall(token,'secret_list',{path:base}));
  const vr=resource(vkey,()=>apiCall(token,'secret_verify',{path:base}));
  const kr=resource(kkey,()=>apiCall(token,'secret_kinds',{path:base}));
  if(r.state==='loading')return head+notice('Consultando credenciales del proyecto…',true);
  const kinds=Array.isArray(kr.data?.kinds)?kr.data.kinds:[];
  const errMsg=r.state==='error'?String(r.error||''):String(r.data?.code||'');
  if(/VAULT_INDEX_MISSING|vault index/i.test(errMsg))return head+vaultOnboarding(name,verifyCard(vr,vkey));
  if(r.state==='error')return head+`<div class="notice" role="status">Credenciales no disponibles: ${esc(errMsg)} <button class="button" data-retry="${esc(key)}">Reintentar</button></div>`+verifyCard(vr,vkey);
  const data=r.data||{};
  if(data.code){if(data.code==='VAULT_METADATA_DENIED')return head+`<div class="notice" role="status">Metadatos no autorizados para esta identidad. Añadí una regla read_metadata en vault-policy.cortex (TTY). <button class="button" data-retry="${esc(key)}">Reintentar</button></div>`;return head+vaultOnboarding(name,verifyCard(vr,vkey))}
  const counts=data.counts||{},entries=Array.isArray(data.entries)?data.entries:[];
  const today=new Date().toISOString().slice(0,10);
  const verify=verifyCard(vr,vkey);
  const form=cur().credForm||'',editName=cur().credEditName||'';
  if(form&&kr.state==='loading')return head+notice('Cargando catálogo de tipos de credencial…',true);
  const formEntry=form==='edit'||form==='rotate'?entries.find(x=>x.name===editName):null;
  const formHtml=form?credentialForm(name,form,formEntry,kinds):'';
  const q=(cur().credQ||'').toLowerCase(),f=cur().credFilter||'all';
  const visible=entries.filter(x=>{const hay=(x.name+' '+(x.kind||'')+' '+(Array.isArray(x.tags)?x.tags.join(' '):'')).toLowerCase().includes(q);const st=f==='all'||(f==='disabled'&&x.disabled)||(f==='expiring'&&x.expires_at&&x.expires_at<=today)||(f==='rotation'&&x.rotation_due);return hay&&st});
  const sel=entries.find(x=>x.name===cur().selCred);
  const rows=visible.length?`<div class="bp-list knowledge-list">${visible.map(x=>{const active=x.name===cur().selCred;const expired=x.expires_at&&x.expires_at<=today;const label=x.disabled?'Deshabilitada':expired?'Vencida':'Activa';const cls=x.disabled?'fail':expired?'warn':'ok';const meta=[x.kind||'token',x.updated||'sin fecha',x.expires_at?'vence '+x.expires_at:'',Array.isArray(x.tags)?x.tags.join(', '):''].filter(Boolean).join(' · ');return `<button class="bp-item ${active?'active':''}" data-cred="${esc(x.name)}" aria-current="${active?'true':'false'}"><span class="bp-item-main"><b>${esc(x.name)}</b><span>${esc(meta)}</span></span><span class="pill ${active?'ok':cls}">${active?'Seleccionada':esc(label)}</span></button>`}).join('')}</div>`:notice('Sin credenciales que coincidan con el filtro. Vaciado confirmado, no error.',true);
  const filter=`<div class="filters"><label class="tiny muted" for="credQ">Buscar</label><input id="credQ" type="search" value="${esc(cur().credQ||'')}" placeholder="nombre, tipo o tag" aria-label="Buscar credencial"><label class="tiny muted" for="credFilter">Estado</label><select id="credFilter" data-cred-filter="1"><option value="all" ${f==='all'?'selected':''}>Todos</option><option value="disabled" ${f==='disabled'?'selected':''}>Deshabilitadas</option><option value="expiring" ${f==='expiring'?'selected':''}>Vencidas</option><option value="rotation" ${f==='rotation'?'selected':''}>Rotación sugerida</option></select><span class="tiny muted">${visible.length} de ${entries.length} incluidas · sin valores</span></div>`;
  const listError=`<div class="notice" role="status" id="credError" ${cur().credError?'':'hidden'}>${esc(cur().credError||'')}</div>`;
  const detail=form?'':sel?credentialDetail(sel,kinds):notice('Seleccioná una credencial para abrir su ficha, o creá una nueva.',true);
  const empty=entries.length?'':notice('Vault sin credenciales importadas. 0 entradas confirmadas; el portal no inventa filas.',true);
  return head+`<div class="grid metrics">${metric('sources',fmt(counts.total),'Credenciales','metadatos del proyecto')}${metric('alert',fmt(counts.disabled),'Deshabilitadas','kill switch')}${metric('blueprints',fmt(counts.expiring),'Vencidas','vigencia')}${metric('cycles',fmt(counts.rotation_due),'Rotación sugerida','revisar')}</div>`+`<div class="grid columns knowledge-capabilities"><div>${panel('Credenciales',listError+filter+rows,`<button class="button" data-cred-new="1">+ Nueva</button>`)}${empty}</div><div>${formHtml||detail}${verify}</div></div>`;
}
function credentialForm(project,mode,entry,kinds){
  const isNew=mode==='new',isRotate=mode==='rotate';
  const selectedKind=isNew?(cur().credKind||'token'):(entry?.kind||cur().credEditKind||'token');
  const spec=credentialKindOf(kinds,selectedKind)||{id:selectedKind,fields:[{name:'token',required:true,secret:true,multiline:false}],env_map_default:{token:'{name}'}};
  const title=isNew?'Nueva credencial':isRotate?'Rotar '+((entry&&entry.name)||cur().credEditName||'credencial'):'Editar '+((entry&&entry.name)||cur().credEditName||'credencial');
  const tags=Array.isArray(entry?.tags)?entry.tags.join(', '):'';
  const err=`<div class="notice" role="status" id="credError" ${cur().credError?'':'hidden'}>${esc(cur().credError||'')}</div>`;
  const kindField=isNew?`<label class="full">Tipo<select id="credKind" data-cred-kind="1">${(kinds.length?kinds:[{id:'token',description:'API key or single token'}]).map(k=>`<option value="${esc(k.id)}" ${k.id===selectedKind?'selected':''}>${esc(k.id)}${k.description?' — '+esc(k.description):''}</option>`).join('')}</select></label>`:`<label class="full">Tipo<input id="credKind" value="${esc(selectedKind)}" readonly></label>`;
  const showFields=isRotate?spec.fields.filter(f=>f.secret):spec.fields;
  const fieldsHtml=showFields.map(f=>{const existing=Array.isArray(entry?.fields)&&entry.fields.includes(f.name);const control=f.multiline?`<textarea id="credField-${esc(f.name)}" data-cred-field="${esc(f.name)}" rows="4" autocomplete="off" spellcheck="false" placeholder="${isNew?'PEM / multilínea':'Dejar vacío para conservar'}"></textarea>`:`<input id="credField-${esc(f.name)}" data-cred-field="${esc(f.name)}" type="${f.secret?'password':'text'}" autocomplete="${f.secret?'new-password':'off'}" spellcheck="false" placeholder="${isNew?(f.required?'Obligatorio':'Opcional'):'Dejar vacío para conservar'}">`;const clear=(!isNew&&!isRotate&&f.required===false&&existing)?`<label class="tiny muted"><input type="checkbox" data-cred-clear-field="${esc(f.name)}"> limpiar</label>`:'';return `<label class="full">${esc(f.name)} <span class="tiny muted">(${f.required?'obligatorio':'opcional'}${f.secret?' · secreto':''})</span>${clear}${control}</label>`}).join('');
  const envHtml=(!isRotate)?`<details class="full"><summary class="small muted">Mapeo a variables de entorno (env_map)</summary><div class="grid columns">${spec.fields.map(f=>{const current=entry?.env_map?.[f.name]||'';const ph=defaultEnvTemplate(spec.env_map_default?.[f.name]||('{name}_'+f.name.toUpperCase()),(isNew?(cur().credNameDraft||''):(entry?.name||'')));return `<label>${esc(f.name)} → variable<input data-cred-envmap="${esc(f.name)}" value="${esc(current)}" placeholder="${esc(ph)}" autocomplete="off" spellcheck="false"></label>`}).join('')}</div><p class="tiny muted">Vacío usa el valor por defecto del tipo. Variables reservadas (ARQUX_*, PATH, LD_PRELOAD, etc.) son rechazadas.</p></details>`:'';
  const metaFields=isRotate?'':`<label>Nota<input id="credNote" value="${esc(entry?.note||'')}" autocomplete="off"></label><label>Tags<input id="credTags" value="${esc(tags)}" placeholder="deploy, tst" autocomplete="off"></label><label>Vence<input id="credExpires" type="date" value="${esc(entry?.expires_at||'')}"></label><label>Rotación (días)<input id="credRotation" type="number" min="0" value="${esc(entry?.rotation_days||'')}"></label>`;
  const nameField=isNew?`<label class="full">Nombre<input id="credName" value="" autocomplete="off" spellcheck="false" placeholder="JIRA"></label>`:`<input id="credName" type="hidden" value="${esc(entry?.name||cur().credEditName||'')}">`;
  return panel(title,`<div class="cred-form">${err}${kindField}${nameField}${fieldsHtml}${envHtml}${metaFields}<div class="full row"><button class="button primary" id="credSave" data-cred-save="1">${isNew?'Crear credencial':isRotate?'Rotar':'Guardar cambios'}</button><button class="button" data-cred-cancel="1">Cancelar</button></div><p class="tiny muted full">Los valores se cifran en el vault local y nunca se muestran ni se registran. En edición, los campos vacíos conservan su valor actual.</p></div>`,`<span class="pill warn">ESCRITURA HUMANA</span>`);
}
function credentialDetail(sel,kinds){
  const today=new Date().toISOString().slice(0,10),expired=sel.expires_at&&sel.expires_at<=today,state=sel.disabled?'Deshabilitada':expired?'Vencida':'Activa';
  const fields=Array.isArray(sel.fields)?sel.fields.join(', '):'';
  const envMap=Object.entries(sel.env_map||{}).map(([field,variable])=>field+' → '+variable).join(' · ');
  const factsHtml=facts({'Nombre':sel.name,'Tipo':sel.kind||'token','Campos':fields||null,'Variables (env_map)':envMap||null,'Estado':state,'Creada':sel.created||null,'Actualizada':sel.updated||null,'Vence':sel.expires_at||null,'Rotación':sel.rotation_due?'Sugerida':null,'Tags':Array.isArray(sel.tags)&&sel.tags.length?sel.tags.join(', '):null,'Nota':sel.note||null});
  const confirm=cur().credConfirm===sel.name?`<div class="notice" role="status">¿Eliminar <b>${esc(sel.name)}</b>? Esta acción quita la credencial del vault del proyecto. <button class="button" data-cred-delete-confirm="${esc(sel.name)}">Confirmar eliminación</button><button class="button" data-cred-cancel-delete="1">Cancelar</button></div>`:'';
  return panel('Credencial · '+sel.name,`<div class="section">${factsHtml}</div>${confirm}<div class="section"><p class="small muted">El valor no se muestra. El agente lo usa solo si su binding, la política y el grant lo permiten; la entrega manual sigue siendo CLI/TTY.</p><p class="tiny muted">Uso gobernado: <code>arqux vault exec --binding PERFIL -- comando</code> o <code>arqux vault exec --bind ${esc(sel.name)} -- comando</code>.</p></div><div class="row"><button class="button" data-cred-edit="1" data-cred-edit-kind="${esc(sel.kind||'token')}">Editar</button><button class="button" data-cred-rotate="1" data-cred-rotate-kind="${esc(sel.kind||'token')}">Rotar</button><button class="button" data-cred-delete="${esc(sel.name)}">Eliminar</button></div>`,`<span class="pill warn">SOLO METADATOS</span>`);
}
async function saveCredential(e){
  const mode=cur().credForm;if(!mode)return;
  const project=projectOf(e),isNew=mode==='new',isRotate=mode==='rotate';
  const credName=(isNew?($('credName')?.value||''):(cur().credEditName||'')).trim();
  const kind=isNew?($('credKind')?.value||'token'):(cur().credEditKind||'token');
  if(!credName){setCredError('El nombre es obligatorio.');return}
  if(!/^[A-Z][A-Z0-9_]*$/.test(credName)){setCredError('Nombre inválido: mayúsculas, números y _.');return}
  const fields={},clear=[];
  document.querySelectorAll('[data-cred-field]').forEach(el=>{const val=el.value||'';if(val!=='')fields[el.dataset.credField]=val});
  document.querySelectorAll('[data-cred-clear-field]').forEach(el=>{if(el.checked)clear.push(el.dataset.credClearField)});
  if((isNew||isRotate)&&Object.keys(fields).length===0){setCredError(isRotate?'Ingresá al menos un nuevo valor secreto.':'Completá los campos de la credencial.');return}
  const envMap={};document.querySelectorAll('[data-cred-envmap]').forEach(el=>{const val=(el.value||'').trim();if(val)envMap[el.dataset.credEnvmap]=val});
  const tags=($('credTags')?.value||'').split(',').map(x=>x.trim()).filter(Boolean);
  const rotationText=$('credRotation')?.value||'';let rotation=null;
  if(rotationText!==''){rotation=Number(rotationText);if(!Number.isInteger(rotation)||rotation<0){setCredError('Rotación inválida.');return}}
  const payload={project,name:credName,kind,fields,clear_fields:clear};
  if(Object.keys(envMap).length)payload.env_map=envMap;
  if(!isRotate){payload.note=$('credNote')?.value||'';payload.tags=tags;payload.expires_at=$('credExpires')?.value||'';payload.rotation_days=rotation}
  for(const el of document.querySelectorAll('[data-cred-field],[data-cred-envmap]')){el.value=''}
  const btn=$('credSave');if(btn){btn.disabled=true;btn.textContent='Guardando…'}
  try{
    await apiPost(token,'secret_set',payload);
    cur().credForm=null;cur().credEditName=null;cur().credEditKind=null;cur().credKind=null;cur().credError='';cur().credConfirm=null;cur().selCred=credName;
    READ.retry('secrets:'+project);READ.retry('secrets-verify:'+project);render(true);toast(isRotate?'Credencial rotada':isNew?'Credencial creada':'Credencial guardada');
  }catch(err){if(btn){btn.disabled=false;btn.textContent=isNew?'Crear credencial':isRotate?'Rotar':'Guardar cambios'}setCredError(String(err?.message||err))}
}
async function initVault(e){
  const project=projectOf(e);const btn=document.querySelector('[data-vault-init]');if(btn){btn.disabled=true;btn.textContent='Inicializando…'}
  try{
    await apiPost(token,'vault_init',{project,confirm:true});
    cur().credError='';READ.retry('secrets:'+project);READ.retry('secrets-verify:'+project);READ.retry('secrets-kinds:'+project);render(true);toast('Vault inicializado');
  }catch(err){cur().credError=String(err?.message||err);render()}
}
async function deleteCredential(e,name){
  const project=projectOf(e);
  if(cur().credConfirm!==name){cur().credConfirm=name;cur().credError='';render();return}
  const btn=$('credDeleteConfirm');if(btn){btn.disabled=true;btn.textContent='Eliminando…'}
  try{
    await apiPost(token,'secret_remove',{project,name,confirm:true});
    cur().credConfirm=null;cur().credError='';if(cur().selCred===name)cur().selCred=null;
    READ.retry('secrets:'+project);READ.retry('secrets-verify:'+project);render(true);toast('Credencial eliminada');
  }catch(err){if(btn){btn.disabled=false;btn.textContent='Confirmar eliminación'}setCredError(String(err?.message||err))}
}
function setCredError(msg){cur().credError=msg;const el=$('credError');if(el){el.textContent=msg;el.hidden=!msg}}
function verifyCard(vr,key){if(vr.state==='loading')return panel('Verificación',notice('Consultando verificación del vault…',true));if(vr.state==='error')return panel('Verificación',`<div class="notice" role="status">Verificación no disponible: ${esc(String(vr.error||''))} <button class="button" data-retry="${esc(key)}">Reintentar</button></div>`);const v=vr.data||{};if(v.ok===false)return panel('Verificación',`<div class="notice" role="status">Verificación falló: ${esc(String(v.error||'VAULT_VERIFY_FAILED'))}${v.message?' · '+esc(String(v.message)):''} <button class="button" data-retry="${esc(key)}">Reintentar</button></div>`);const warnings=Array.isArray(v.warnings)?v.warnings:[];return panel('Verificación',facts({'Índice':v.entries,'Política':v.policy_present?'Presente':null,'Integridad':v.integrity||null,'Cripto':v.crypto_verified?'Verificada':'Requiere CLI (no se descifra en el portal)'})+(warnings.length?`<ul class="small muted">${warnings.map(w=>`<li>${esc(w)}</li>`).join('')}</ul>`:'')+`<p class="tiny muted">Fuente: secret.verify · solo metadatos. La verificación criptográfica profunda corre en CLI con la clave.</p>`)}
function detailProject(e){let p=e.raw;let ind=projectIndicators(p.id),body='';const meta=scopedMeta.get(p.id);if(token&&!SCOPED[p.id]&&!DRILLING.has(p.id)&&(!meta||meta.state==='stale'))drill(p.id);if(ind&&ind.state==='loading')body=notice('Consultando indicadores del proyecto vía indicators.project…',true);else if(ind&&ind.error)body=notice('Indicadores del proyecto no disponibles: '+ind.error,true);else if(ind)body=projectVision(e,p,ind);return entityHead(e,p.parent?'Subproyecto de '+p.parent:'Visión por indicadores · '+(p.completeness||'desconocida'))+(cur().sourceOpen?sourceView(e):'')+(p.id!=='ARQUX'?scopeStatus(p.id):'')+`<div role="tabpanel">${cur().view==='credentials'?projectCredentials(e):cur().view==='content'?artifactView(e):cur().view==='relations'?relations(e):cur().view==='source'?sourceView(e):body}</div>`}
function collection(id){const e=E.get(id),{collection:kind,project,cycle}=e.scope,p=E.get(pid(project))?.raw||{},es=selectScoped(E.values(),kind,project,cycle),total=cycle?null:{cycles:p.cycles,blueprints:p.blps?.total,tasks:p.tasks?.total}[kind],q=cur().q.toLowerCase();let arr=es.filter(x=>(x.id+' '+x.sub).toLowerCase().includes(q)&&(cur().filter==='all'||x.raw.status===cur().filter));cur().page=Math.min(cur().page||0,Math.max(0,Math.ceil(arr.length/50)-1));return heading(project+' · inventario'+(cycle?' · '+cycle:''),e.name,coverageLabel(es.length,total),btn(pid(project),'Proyecto'))+(project!=='ARQUX'?scopeStatus(project):'')+(!cycle?`<section class="panel section">${kind==='blueprints'?dist(p.blps):kind==='tasks'?dist(p.tasks):notice('Ciclos abiertos reportados: '+fmt(p.cycles_open),true)}</section>`:'')+`<section class="panel flush">${filters([['all','Todos'],...[...new Set(es.map(x=>x.raw.status).filter(Boolean))].map(x=>[x,stateLabel[x]||x])])}<div class="scrollhint">${arr.length} visibles / ${es.length} incluidos · sin filas inventadas</div>${project!=='ARQUX'&&!SCOPED[project]?notice('Listado no consultado. Carga el detalle para conocer sus miembros.',true):entityTable(arr.slice((cur().page||0)*50,((cur().page||0)+1)*50))}${arr.length>50?`<div class="row section"><button class="button" data-act="prev-page" ${!cur().page?'disabled':''}>Anterior</button><span>Página ${(cur().page||0)+1} de ${Math.ceil(arr.length/50)}</span><button class="button" data-act="next-page" ${((cur().page||0)+1)*50>=arr.length?'disabled':''}>Siguiente</button></div>`:''}</section>`}
function entityTable(es){return `<div class="tablewrap"><table><thead><tr><th>Entidad</th><th>Contexto</th><th>Estado</th><th>Procedencia</th><th></th></tr></thead><tbody>${es.map(e=>`<tr><td><button data-go="${esc(e.id)}">${esc(e.name)}${e.sub?`<span class="sub">${esc(e.sub)}</span>`:''}</button></td><td>${esc(e.scope?.project?e.scope.project+(e.scope.cycle?' / '+e.scope.cycle:''):e.raw?.cycle||E.get(e.parent)?.name||'—')}</td><td>${pill(e.raw?.status||e.raw?.state||'Reportado')}</td><td class="muted">${esc(e.source||sourceLabel())}</td><td>${preview(e.id)}</td></tr>`).join('')||'<tr><td colspan="5">Sin coincidencias</td></tr>'}</tbody></table></div>`}
function sourceView(e){return panel('Registro original incluido',`<p class="small muted" style="margin-bottom:10px">${esc(e.source||sourceLabel())} · ${esc(e.scope?.project&&e.scope.project!=='ARQUX'?(scopedMeta.get(e.scope.project)?.at||'Lectura no fechada'):S.generated_at)} · ${esc(e.scope?.project&&e.scope.project!=='ARQUX'?(scopedMeta.get(e.scope.project)?.state||'desconocido'):sourceMode())}</p>${raw(e.raw||{})}`,`<button class="button" data-act="toggle-source">Cerrar registro original</button>`)}
const RELN=new Map();
function relationScope(e){const s=e?.scope;if(s?.project)return s.project;if(e?.id?.startsWith('p:'))return e.raw?.id||e.id.slice(2);return null}
function verifiedRelations(e){const scope=relationScope(e);if(!scope)return notice('Relaciones verificadas no aplicables a esta entidad sin proyecto.',true);if(!token)return notice('Relaciones verificadas requieren lectura viva.',true);const st=RELN.get(scope);if(!st){RELN.set(scope,{state:'loading'});apiCall(token,'relations',{scope}).then(d=>{RELN.set(scope,{state:'success',data:d,at:new Date().toISOString()});renderSoft()}).catch(err=>{RELN.set(scope,{state:'error',error:String(err?.message||err),at:new Date().toISOString()});renderSoft()});return notice('Consultando relaciones verificadas vía /api/relations…',true)}if(st.state==='loading')return notice('Consultando relaciones verificadas vía /api/relations…',true);if(st.state==='error')return notice('Relaciones no disponibles: '+st.error,true);const edges=st.data?.edges||[];if(!edges.length)return notice('Sin vínculos verificables en el alcance consultado.',true);return `<p class="small muted">${edges.length} vínculos derivados de cycle.list, blueprint.list y task.list. Sin inferencias.</p><div class="tablewrap"><table><thead><tr><th>Origen</th><th>Relación</th><th>Destino</th><th>Fuente</th></tr></thead><tbody>${edges.map(x=>`<tr><td>${esc(x.from.kind)} · ${esc(x.from.id)}</td><td>${esc(x.type)}</td><td>${esc(x.to.kind)} · ${esc(x.to.id)}</td><td class="muted">${esc(x.source)}</td></tr>`).join('')}</tbody></table></div>`}
function relations(e){if(String(e.id).startsWith('identity:'))return identityRelations(e);const path=chain(e.id).map(x=>x.id);if(UI.relInitFor!==e.id){UI.relInitFor=e.id;UI.relExpanded=new Set(path)}const hierLevels=new Set(['project','cycle','blueprint','task','evidence']);const kidsOf=id=>{const ks=children(id).filter(x=>hierLevels.has(levelOf(x.id)));return ks.sort((a,b)=>{const ac=String(a.id).startsWith('cycle:'),bc=String(b.id).startsWith('cycle:');if(ac&&bc){const ao=a.raw?.status==='open',bo=b.raw?.status==='open';if(ao!==bo)return ao?-1:1;return String(b.id).localeCompare(String(a.id))}return 0})};const nodes=buildHierarchy({pathIds:path,childrenOf:kidsOf,maxChildren:6,depth:2});const html=renderHierarchy(nodes,{expanded:UI.relExpanded,currentId:e.id,get:id=>E.get(id),icon,esc,loadable:id=>{if(!id.startsWith('p:'))return null;const name=id.slice(2);return name!=='ARQUX'&&!SCOPED[name]?name:null}});return panel('Jerarquía de contención',`<p class="small muted">Navegación por niveles: proyecto → ciclo → blueprint → tarea → evidencia. Solo contención documentada; un ámbito sin cargar ofrece “Cargar”.</p><div class="reltree" data-chart="Jerarquía de contención" role="tree" aria-label="Jerarquía de contención">${html}</div>`,btn(e.parent,'↑ Subir','link'))+panel('Relaciones verificadas',verifiedRelations(e))}
// T-008: cycle level — its own attention form, the "closing gate". The level's
// question is not 'what needs attention in general' but 'what is missing to
// close THIS cycle': open/blocked tasks, blocked contracts, manifest gates and
// seal — one condition per slot, each honest when not supplied. All numbers
// come from indicators.cycle (a slice of collect_project): the same
// computation an agent reads.
function cycleVision(e,ind){
  const project=e.scope.project,cid=e.raw.id,cl=ind.closing||{},mf=cl.manifest||{},gates=mf.gates||{};
  const bs=selectScoped(E.values(),'blueprints',project,cid),ts=selectScoped(E.values(),'tasks',project,cid);
  const tcol=E.has(colId('tasks',project,cid))?colId('tasks',project,cid):null;
  const bcol=E.has(colId('blueprints',project,cid))?colId('blueprints',project,cid):null;
  const gatesTxt=mf.present?(mf.gates_total?mf.gates_passed+'/'+mf.gates_total:'0/'+mf.gates_total):null;
  const gatesSt=!mf.present?'unknown':(mf.gates_total>0&&mf.gates_passed===mf.gates_total?'ok':'pend');
  const sealTxt=cl.seal_sha256?String(cl.seal_sha256).slice(0,10)+'…':null;
  const VERDICT={
    ready:{t:'Lista para cerrar',s:'Sin condiciones abiertas documentadas',st:'ok'},
    pending:{t:fmt(cl.pending)+' pendientes',s:'Condiciones abiertas documentadas',st:'pend'},
    closed_sealed:{t:'Cerrado — con sello',s:'Ciclo cerrado con sello registrado',st:'ok'},
    closed_unsealed:{t:'Cerrado — sin sello',s:'Cierre sin sello documentado',st:'pend'},
    sealed_open:{t:'Sellado pero abierto',s:'Sello registrado con el ciclo aún abierto — anomalía',st:'pend'},
    manifest_absent:{t:'Sin manifiesto',s:'Manifiesto no suministrado — cierre no evaluable',st:'unknown'},
  };
  const vd=VERDICT[cl.verdict]||{t:fmt(cl.pending)+' pendientes',s:'Condiciones abiertas documentadas',st:'pend'};
  const flagLines=[
    cl.sealed_open?notice('Sello registrado pero el ciclo figura abierto — anomalía de cierre. No inferir cierre limpio.'):null,
    cl.closed_unsealed?notice('Ciclo cerrado sin sello documentado — cierre registrado, sello no suministrado.'):null,
    cl.manifest_absent?notice('Manifiesto del ciclo no suministrado — compuertas y sello no evaluables.'):null,
    ind.cycle?.inconsistent?notice('Ciclo cerrado con tareas abiertas/bloqueadas o contratos bloqueados documentados. No inferir cierre limpio.'):null,
  ].filter(Boolean).join('');
  const sealSt=cl.seal_sha256?'ok':(cl.closed_unsealed?'pend':'unknown');
  const blockedRows=(cl.blocked_list||[]).map(b=>{const id=sbid(project,b.cycle||cid,b.id);return `<button class="signal"${E.has(id)?` data-go="${esc(id)}"`:''}>${icon('alert')}<div class="grow"><div><b>${esc(b.id)} · ${esc(b.title||'sin título')}</b><small>${esc(b.cycle||cid)} · estado ${esc(b.status||'bloqueado')}</small></div></div></button>`}).join('');
  const gateItems=mf.present&&mf.gates_total?`<div class="gateitems">${Object.entries(gates).map(([k,v])=>`<div class="gateitem ${v?'ok':'pend'}"><i></i><span>${esc(k.replace(/^aligns_with_/,'aligns with ').replace(/^has_/,'').replace(/_/g,' '))}</span><b>${v?'cumplida':'pendiente'}</b></div>`).join('')}</div>`:mf.present?notice('El manifiesto no declara compuertas de calidad.',true):notice('Manifiesto del ciclo no suministrado — compuertas no evaluables.',true);
  const chip=(v,l,st,go)=>go?`<button class="gatchip ${st}" data-go="${esc(go)}"><b>${fmt(v)}</b><span>${esc(l)}</span></button>`:`<div class="gatchip ${st}"><b>${fmt(v)}</b><span>${esc(l)}</span></div>`;
  const meta=(k,v)=>v!=null&&v!==''?`<div class="gmetaitem"><span>${esc(k)}</span><b>${esc(v)}</b></div>`:'';
  const row=kind=>x=>{const status=x.raw?.status||'Reportado';return `<button class="bp-item ${['done','closed'].includes(status)?'done':''}" data-go="${esc(x.id)}"><span class="bp-item-main"><b>${esc(x.name)}</b><span>${esc(kind==='task'?(x.sub||x.raw?.assignee||'—'):(x.sub||''))}</span></span>${statusIcon(status)}</button>`};
  const list=(arr,kind,empty)=>arr.length?`<div class="bp-list">${arr.map(row(kind)).join('')}</div>`:notice(empty,true);
  return `<section class="panel gcard section"><div class="gatehead"><div><div class="eyebrow">Ficha de ciclo</div><h2>${esc(ind.cycle?.id||cid)} ${pill(ind.cycle?.status||e.raw.status)}</h2><p class="muted" style="margin:6px 0 0;max-width:70ch">${esc(project)} · cierre y ejecución del ciclo</p></div><div class="gateverdict ${vd.st}"><b>${esc(vd.t)}</b><span>${esc(vd.s)}</span></div></div><div class="gateconds">${chip(cl.tasks_open,'Tareas abiertas',(cl.tasks_open??0)>0?'pend':'ok',tcol)}${chip(cl.tasks_blocked,'Tareas bloqueadas',(cl.tasks_blocked??0)>0?'pend':'ok',tcol)}${chip(cl.blocked_blps,'Contratos bloqueados',(cl.blocked_blps??0)>0?'pend':'ok',bcol)}${chip(gatesTxt,'Compuertas del manifiesto',gatesSt)}${chip(sealTxt,'Sello del ciclo',sealSt)}</div><div class="gmeta">${meta('Proyecto',ind.project?.id||project)}${meta('Ámbito',ind.project?.scope||project)}${meta('Manifiesto',mf.present?(mf.status||'presente'):'no suministrado')}${meta('Cierre',mf.closed_at)}${meta('Sello',sealTxt)}${meta('Pendientes',cl.pending)}${meta('Inconsistente',ind.cycle?.inconsistent?'sí':'no')}</div>${flagLines?`<div class="section">${flagLines}</div>`:''}${blockedRows?`<div class="gateblocked">${blockedRows}</div>`:''}<p class="tiny muted">Puerta calculada por indicators.cycle — la misma computación que lee un agente MCP. Ausencia de dato no equivale a condición cumplida.</p></section>
<div class="grid columns section"><div>${panel(`Blueprints documentados del ciclo · ${bs.length}`,list(bs,'blp','Sin blueprints incluidos en esta lectura.')+`<p class="tiny muted" style="margin-top:8px">${fmt(ind.blueprints?.total)} por indicators.cycle · ${bs.length} incluidos en esta lectura. Clic para abrir el contrato.</p>`)}${panel(`Tareas documentadas del ciclo · ${ts.length}`,list(ts,'task','Sin tareas incluidas en esta lectura.')+`<p class="tiny muted" style="margin-top:8px">${fmt(ind.tasks?.total)} por indicators.cycle · ${ts.length} incluidas en esta lectura. Clic para abrir la tarea.</p>`)}</div><div>${panel('Compuertas del manifiesto',`${mf.present?facts({'Estado del manifiesto':mf.status,'Fecha de cierre':mf.closed_at,'Sello':sealTxt}):''}${gateItems}`)}${blockedRows?panel('Bloqueos del cierre',blockedRows):''}${panel('Procedencia',facts({'Handler':'indicators.cycle','Proyecto':ind.project?.id||project,'Ámbito':ind.project?.scope,'Lectura':ind.generated_at,'Nivel':'ciclo'}),btn(e.parent,'↑ Proyecto','link'))}</div></div>`;
}
// T-009: blueprint level — its own attention form is the CONTRACT CARD. The
// level's question is not 'what is missing to close' (cycle) but 'what did
// this contract promise and where does it stand': completeness gates, §14
// execution, identity and evidence — every number from indicators.blueprint,
// the same computation an agent reads.
function blpVision(e,ind){
  const project=e.scope?.project||ind.project?.id;
  const b=ind.blueprint||{},ct=ind.contract||{},ex=ind.execution||{},idn=ind.identity||{},att=ind.attention||{},gates=ct.gates||{};
  const bpId=b.id||e.raw.id;
  const cycle=b.cycle||e.scope?.cycle;
  const det=blueprintDetail(project,cycle,bpId);
  const tasks=det.state==='success'?det.data.tasks:(ex.tasks||[]).map(t=>({id:t.id,text:t.text||'',done:t.state==='done',state:t.state,notes:[]}));
  const acs=det.state==='success'?det.data.acs:null;
  const objective=det.state==='success'?det.data.objective:'';
  const doneT=tasks.filter(t=>t.done).length,doneA=acs?acs.filter(a=>a.done).length:0;
  const evKey='bp-evidence:'+project+'/'+cycle+'/'+bpId;
  const evR=resource(evKey,async()=>{const base=projectPath(S.projects,project);const ids=new Set();for(const args of [{path:base,cycle,limit:200},{path:base,limit:200}]){try{const d=await apiCall(token,'evidence_list',args);for(const id of requireArray(d,'events'))ids.add(id)}catch{}}const out=[];for(const id of [...ids].slice(0,120)){try{const r=await apiCall(token,'evidence_read',{event_id:id,path:base});const ev=r?.event;if(ev&&String(ev.payload||'').includes(bpId))out.push(ev)}catch{}}return out});
  if(evR.state==='success')for(const ev of evR.data||[])REL_EV.set(ev.id,ev);
  const cov=resolutionCoverage(tasks,acs||[]),summary=evidenceSummary(ind.evidence||'');
  const status=b.status||e.raw.status||'unknown';
  const blocked=!!att.blocked||status==='blocked';
  const health=blocked?{t:'Bloqueado',cls:'bad',sub:'Requiere intervención antes de avanzar'}:(status==='done'||status==='closed')?{t:'Cerrado',cls:'ok',sub:'Contrato finalizado'}:(status==='in_progress')?{t:'En curso',cls:'warn',sub:'Ejecución en progreso'}:{t:stateLabel[status]||status,cls:stateClass(status)||'',sub:'Estado reportado por indicadores'};
  const cycleGo=E.has(scid(project,cycle))?scid(project,cycle):null;
  const pct=(d,n)=>n>0?Math.round(d/n*100):null;
  const prog=(label,done,total,source,view)=>{const p=pct(done,total);return `<div class="blp-prog"><div class="between"><b class="small">${esc(label)}</b><span class="tiny muted">${total>0?`${fmt(done)}/${fmt(total)} · ${p}%`:'No reportado'}</span></div><div class="bar" aria-hidden="true"><i style="width:${p??0}%;background:${p===100?'var(--green)':p==null?'var(--line)':'var(--teal)'}"></i></div><div class="between"><span class="tiny muted">Fuente: ${esc(source)}</span>${view?`<button class="link tiny" data-view="${esc(view)}">Ver en contenido</button>`:''}</div></div>`};
  const evs=evR.state==='success'?(evR.data||[]):[];
  const recent=[...evs].sort((a,b)=>String(b.ts||b.at||'').localeCompare(String(a.ts||a.at||''))).slice(0,5);
  const quick=`<div class="row blp-quick"><button class="button tinybtn" data-view="content">Contenido</button><button class="button tinybtn" data-view="relations">Relaciones</button><button class="button tinybtn" data-act="toggle-source">Registro original</button>${cycleGo?`<button class="button tinybtn" data-go="${esc(cycleGo)}">Ciclo ${esc(cycle)}</button>`:''}</div>`;
  const metaFacts=facts({Proyecto:project,Ciclo:cycle,Estado:stateLabel[status]||status,Prioridad:idn.priority,Complejidad:idn.complexity,Gobernador:idn.governor,Ejecutor:idn.executor,Actualizado:idn.updated_at||idn.created_at||'—'});
  const objBlock=det.state==='loading'?`<p class="small muted">Cargando objetivo desde el contrato…</p>`:objective?`<p class="blp-obj">${esc(objective)}</p><button class="link tiny" data-view="content">Ver objetivo en contenido</button>`:`<p class="small muted">Objetivo no disponible en esta lectura.</p><button class="link tiny" data-view="content">Abrir contenido</button>`;
  const decisions=[];
  if(att.human_gate||att.human_gates)decisions.push(`Solicitud de decisión reportada: ${esc(String(att.human_gate||att.human_gates))}`);
  if(idn.verification_loop)decisions.push(`Bucle de verificación: ${esc(String(idn.verification_loop))}`);
  const blockBlock=blocked?`<div class="notice bad" role="status"><b>Bloqueo reportado</b><p class="small" style="margin:4px 0 0">El contrato figura bloqueado. Causa/dependencia/HUMAN no suministrados en esta lectura; revisar contrato y evidencia antes de actuar.</p></div>`:`<p class="small muted">Sin bloqueos reportados en esta lectura.</p>`;
  const decBlock=decisions.length?`<ul class="blp-mini">${decisions.map(d=>`<li>${d}</li>`).join('')}</ul>`:`<p class="small muted">Sin solicitudes de decisión explícitas en esta lectura.</p>`;
  const actBody=evR.state==='loading'?notice('Consultando actividad reciente…',true):evR.state==='error'?readError(evR,evKey):recent.length?`<div class="bp-list">${recent.map(ev=>`<button class="bp-item" data-ev-id="${esc(ev.id)}"><span class="bp-item-main"><b>${esc(ev.kind||'evento')} · ${esc(ev.id)}</b><span>${esc([ev.ts||ev.at,ev.agent,ev.task].filter(Boolean).join(' · '))}</span></span>${statusIcon('current')}</button>`).join('')}</div><p class="tiny muted">${evs.length} eventos PULSE mencionan ${esc(bpId)} en la lectura · fuente: evidence_list/evidence_read.</p>`:notice(`Sin actividad PULSE reciente que mencione ${bpId} en esta lectura.`,true);
  const evProgSource=ind.evidence?'indicators.blueprint.evidence':'evidence no declarada';
  return `<section class="panel section blp-summary"><div class="blp-hero"><div><div class="eyebrow">Resumen de contrato</div><div class="blp-statusline"><span class="pill ${health.cls}">${esc(health.t)}</span><span class="small muted">${esc(health.sub)}</span></div><div style="margin-top:10px">${objBlock}</div></div><div class="blp-hero-side">${quick}</div></div>${metaFacts}</section>
<div class="grid columns section"><div>${panel('Progreso real',`<div class="blp-proglist">${prog('Tareas §14',doneT,tasks.length,'indicators.blueprint + blueprint_read §14','content')}${prog('Criterios §12',doneA,acs?acs.length:0,det.state==='success'?'blueprint_read §12':'blueprint_read §12 (pendiente)','content')}${prog('Compuertas de contrato',ct.gates_passed??null,ct.gates_total??null,'indicators.blueprint.contract.gates','content')}${(()=>{const n=evR.state==='success'?evs.length:null;return `<div class="blp-prog"><div class="between"><b class="small">Eventos PULSE vinculados</b><span class="tiny muted">${n==null?'No reportado':fmt(n)+' menciones'}</span></div><div class="bar" aria-hidden="true"><i style="width:${n>0?100:0}%;background:${n>0?'var(--blue)':(n==null?'var(--line)':'var(--line)')}"></i></div><div class="between"><span class="tiny muted">Fuente: evidence_list/evidence_read</span><button class="link tiny" data-view="relations">Ver relaciones</button></div></div>`})()}</div><p class="tiny muted" style="margin-top:10px">§14/§12 se leen del cuerpo del contrato; compuertas desde indicators.blueprint.contract; PULSE son menciones en traza, no evidencia por ítem.</p>`)}${panel('Actividad reciente',actBody)}</div><div>${panel('Bloqueos y decisiones',blockBlock+'<div style="margin-top:10px">'+decBlock+'</div>')}${panel('Accesos rápidos',`<div class="blp-access"><button class="button" data-view="content">Abrir contenido del BLP</button><button class="button" data-view="relations">Ver relaciones</button>${cycleGo?`<button class="button" data-go="${esc(cycleGo)}">Abrir ciclo ${esc(cycle)}</button>`:''}<button class="button" data-act="toggle-source">Ver registro original</button></div><p class="tiny muted" style="margin-top:10px">Navegación de solo lectura. La fuente de verdad sigue siendo el contrato y los handlers MCP.</p>`)}${panel('Evidencia declarada',summary.length?`<div class="ev-summary">${summary.map(s=>`<p class="brain-text">${esc(s)}</p>`).join('')}</div>`:notice('El contrato no declara evidencia de cierre.',true),`<span class="tiny muted">Fuente: indicators.blueprint.evidence</span>`)}</div></div>`;
}
// T-010: task level — its own attention form is the WORK ORDER. The most
// operational level: 'what am I asked to do, who owns it, and how is done
// proven' — objective, procedure steps, acceptance criteria, evidence. All
// numbers come from indicators.task (slice of collect_project + the task's
// own .cortex via cortex.entry.list), the same computation an agent reads.
// Governed T-NNN only; contract T-N.N items live in the blueprint's §14.
function taskVision(e,ind){
  const tk=ind.task||{},o=ind.order||{},idn=ind.identity||{},att=ind.attention||{},evd=ind.evidence||{};
  const chip=(v,l,st)=>`<div class="gatchip ${st}"><b>${fmt(v)}</b><span>${esc(l)}</span></div>`;
  const stepRows=(o.steps||[]).map(s=>`<div class="exrow"><i></i><b>${esc(s.name||'')}</b><span>${esc(s.action||'')}</span></div>`).join('');
  const claimRows=(o.claims||[]).map(c=>`<div class="exrow"><i></i><b>${esc(c.name||'')}</b><span>${esc(c.criterion||'')}</span></div>`).join('');
  const orderChips=chip(o.objective_supplied?'sí':null,'Objetivo declarado',o.objective_supplied?'ok':'pend')
    +chip(o.steps?.length??null,'Pasos del procedimiento',o.procedure_supplied?'ok':'pend')
    +chip(o.claims?.length??null,'Criterios de aceptación',o.criteria_supplied?'ok':'pend')
    +chip(evd.present?'sí':null,'Evidencia registrada',evd.present?'ok':'pend');
  return `<section class="panel gcard section"><div class="gatehead"><div><div class="eyebrow">Orden de trabajo</div><h2>${esc(tk.id||e.raw.id)} ${pill(tk.status||e.raw.status)}</h2><p class="muted" style="margin:6px 0 0;max-width:70ch">${esc(o.objective||'Objetivo no declarado en la orden.')}</p></div><div class="gateverdict ${tk.status==='blocked'?'pend':tk.status==='done'?'ok':''}"><b>${esc(stateLabel[tk.status]||tk.status||'Reportado')}</b><span>${att.claimed?'Asignada a '+esc(idn.assignee||'—'):'Sin asignación documentada'}</span></div></div><div class="gateconds">${orderChips}</div><p class="tiny muted">Orden calculada por indicators.task — la misma computación que lee un agente MCP. Tarea gobernada T-NNN; los ítems T-N.N del contrato viven en el blueprint. Ausencia de dato no equivale a condición cumplida.</p></section>
<div class="grid columns section"><div>${panel('Procedimiento declarado',o.procedure_supplied?`<div class="exlist">${stepRows}</div>`:notice('La orden no declara pasos de procedimiento.',true))}${panel('Criterios de aceptación',o.criteria_supplied?`<div class="exlist">${claimRows}</div>`:notice('La orden no declara criterios de aceptación.',true))}</div><div>${panel('Responsabilidad',facts({'Asignada a':idn.assignee,'Gobernador':idn.governor,'Prioridad':idn.priority,'Complejidad':idn.complexity,'Creada':idn.created,'Actualizada':idn.updated}))}${panel('Evidencia de cierre',evd.present?`<p class="small">${esc(evd.text)}</p>`:notice('Evidencia no registrada — el cierre no está documentado.',true))}${panel('Procedencia',facts({'Handler':'indicators.task','Proyecto':ind.project?.id,'Ámbito':ind.project?.scope,'Lectura':ind.generated_at,'Nivel':'tarea'}),btn(e.parent,'↑ Ciclo','link'))}</div></div>`;
}
function announce(msg){const el=$('status');if(el)el.textContent=msg}
let zoomOrigin=null;
function decorateCharts(){
  for(const el of $('inner').querySelectorAll('[data-chart]')){
    if(el.querySelector(':scope > .zoombtn'))continue;
    if(!el.dataset.chartSpec){const inner=el.querySelector('[data-chart-spec]');if(inner)el.dataset.chartSpec=inner.dataset.chartSpec;}
    el.classList.add('zoomwrap');
    const b=document.createElement('button');b.type='button';b.className='zoombtn';b.dataset.zoom=el.dataset.chart;b.setAttribute('aria-label','Ampliar gráfico: '+el.dataset.chart);b.title='Ampliar';b.textContent='⤢';
    el.appendChild(b);
  }
  attachTooltip($('inner'));
}
let zoomClosing=false;
function openZoom(title,html,sub,eyebrow='Vista ampliada'){
  zoomOrigin=document.activeElement;zoomClosing=false;
  if($('zoomeyebrow'))$('zoomeyebrow').textContent=eyebrow;$('zoomtitle').textContent=title;if($('zoomsub'))$('zoomsub').textContent=sub||'';$('zoombody').innerHTML=html;attachTooltip($('zoombody'));
  const z=$('zoomback');z.classList.remove('closing');z.hidden=false;
  document.querySelector('.app').inert=true;z.querySelector('[data-act=close-zoom]').focus();
  announce('Gráfico ampliado: '+title);
}
function closeZoom(){
  const z=$('zoomback');if(!z||z.hidden||zoomClosing)return;zoomClosing=true;
  const finish=()=>{z.classList.remove('closing');z.hidden=true;zoomClosing=false;document.querySelector('.app').inert=false;if(zoomOrigin&&document.contains(zoomOrigin))zoomOrigin.focus();zoomOrigin=null;announce('Ampliación cerrada');};
  if(matchMedia('(prefers-reduced-motion: reduce)').matches){finish();return}
  z.classList.add('closing');setTimeout(finish,170);
}
function handlerHint(e){const src=String(e?.source||'').split(' / ')[0],t=glosario(src);return t?`<p class="tiny muted" style="margin:-4px 0 12px">${esc(t)}</p>`:''}
function detail(e){let r=e.raw||{},body='';if(e.id.startsWith('cycle:')){let ind=cycleIndicators(e.scope.project,r.id);if(ind&&ind.state==='loading')body=notice('Consultando indicadores del ciclo vía indicators.cycle…',true);else if(ind&&ind.error)body=notice('Indicadores del ciclo no disponibles: '+ind.error,true);else if(ind)body=cycleVision(e,ind);else body=notice('Lectura viva requerida para los indicadores del ciclo.',true);}
else if(e.id.startsWith('blp:')){let ind=blpIndicators(e.scope.project,e.scope.cycle,r.id);if(ind&&ind.state==='loading')body=notice('Consultando indicadores del blueprint vía indicators.blueprint…',true);else if(ind&&ind.error)body=notice('Indicadores del blueprint no disponibles: '+ind.error,true);else if(ind)body=blpVision(e,ind);else body=notice('Lectura viva requerida para los indicadores del blueprint.',true);}
else if(e.id.startsWith('task:')){let ind=taskIndicators(e.scope.project,e.scope.cycle,r.id);if(ind&&ind.state==='loading')body=notice('Consultando indicadores de la tarea vía indicators.task…',true);else if(ind&&ind.error)body=notice('Indicadores de la tarea no disponibles: '+ind.error,true);else if(ind)body=taskVision(e,ind);else body=notice('Lectura viva requerida para los indicadores de la tarea.',true);}else if(e.id.startsWith('event:')){body=eventVision(e);}else if(e.id.startsWith('skill:')){body=skillVision(e);}else if(e.id.startsWith('loop:')){body=loopVision(e);}else if(e.id.startsWith('identity:')){body=identityView(e);}else body=panel('Detalle documentado',`${facts(Object.fromEntries(Object.entries(r).filter(([k,v])=>typeof v!=='object'||v===null).map(([k,v])=>[k,v])))}${e.id.startsWith('session:')?notice(r.total_seconds==null?'elapsed_seconds representa una ventana; tiempo total no suministrado.':'Tiempo total reportado por la fuente; no se interpreta como productividad.'):notice('Solo se muestra la información incluida en el paquete.',true)}`);return entityHead(e,e.scope?.project?[e.scope.project,e.scope.cycle,e.name!==e.scope.cycle?e.name:null].filter(Boolean).join(' / '):undefined)+(cur().sourceOpen?sourceView(e):'')+handlerHint(e)+(e.scope?.project&&e.scope.project!=='ARQUX'?scopeStatus(e.scope.project):'')+`<div role="tabpanel">${cur().view==='contract'?identityContract(e):cur().view==='content'?artifactView(e):cur().view==='relations'?relations(e):cur().view==='source'?sourceView(e):body}</div>`}
function sources(){const r=S.drift;return heading('Inteligencia de gobierno','Fuentes y confianza','Comprueba la procedencia, distingue discrepancias y conoce el límite de cada lectura.')+`<div class="grid columns"><div>${panel('Reconciliación del inventario',`<div class="comparebars" data-chart="Reconciliación del inventario">${[['Listados',W.registered_projects],['meta-brain',W.meta_brain_projects],['Raíces .arqux',W.governed_roots]].map(([k,v])=>`<div class="compareline"><span>${esc(k)}</span><div class="bar"><i style="width:${typeof v==='number'?v/Math.max(W.registered_projects||0,W.meta_brain_projects||0,W.governed_roots||0,1)*100:0}%;background:var(--teal)"></i></div><b>${fmt(v)}</b></div>`).join('')}</div><div style="margin-top:12px">${notice('Son conjuntos con definiciones distintas. No se conoce la correspondencia individual; no son una serie temporal.')}</div>`)}${panel('Consistencia del proyecto',dist(A.blps))}${confidencePanel(r)}</div><div>${panel('Cobertura individual',`<div class="stack" data-chart="Cobertura individual">${[['Blueprints',S.blps.length,A.blps?.total,'blueprints',true],['Tareas',S.tasks.length,A.tasks?.total,'tasks',true],['Eventos',S.events.length,A.events,'trace',true],['Lecciones',null,A.lessons,'knowledge',false]].map(([k,n,t,id,detail])=>`<div><div class="between"><button class="link" data-go="${id}">${k}</button><b class="small">${detail?`${fmt(n)} / ${fmt(t)}`:`${fmt(t)} reportadas · sin detalle individual`}</b></div>${detail?`<div class="bar"><i style="width:${typeof t==='number'&&t>0?Math.min(100,n/t*100):0}%;background:var(--teal)"></i></div>`:''}</div>`).join('')}</div><div style="margin-top:12px">${facts({'Filas de proyectos':S.projects.length,'Identidades':S.identities.length,'Sesiones':S.sessions.length,'Ciclos incluidos':S.cycles.length,'Señales de deriva':S.drift.length})}</div><p class="tiny muted" style="margin-top:10px">Cobertura del archivo, no completitud del workspace. El detalle individual se incluye solo para el proyecto activo; Lecciones se declara como conteo reportado, sin detalle individual en la lectura.</p>`)}${panel('Fuente activa',`${facts({'Modo':sourceMode(),'Fuente':sourceLabel(),'Gráficos':engineMode()==='custom'?'Custom SVG · rollback':ENGINE.id+' · '+ENGINE.license,'Captura':S.generated_at,'Autoridad':'Solo lectura'})}<p class="tiny muted">Los datos de otras capturas no se mezclan con la lectura activa.</p>`)}</div></div>`}
/* Gobierno (BLP-008): jerarquía salud → controles → capacidades; procedencia
 * visible por bloque; estados explícitos (dato / no suministrado / vacío
 * confirmado / error de lectura); solo lectura, sin acciones mutantes. */
function governance(){
  const src='workspace.status + project.status · snapshot vivo (misma computación que indicators.workspace)';
  const gov=S.governance||{},health=Array.isArray(gov.health)?gov.health:[];
  const controls=health.length?`<div class="bp-list knowledge-list">${health.map(h=>`<div class="bp-item"><span class="bp-item-main"><b>${esc(h.name)}</b><span>${esc(h.detail||'control de salud reportado')}</span></span>${pill(h.status||'reportado')}</div>`).join('')}</div>`:notice('La fuente no suministró controles de salud en esta lectura (ausencia reportada, no error).',true);
  const skills=S.knowledge?.skills||[],loops=S.knowledge?.loops||[];
  const skillsList=skills.length?`<div class="bp-list knowledge-list">${skills.map(s=>{const name=typeof s==='string'?s:s?.name;return `<button class="bp-item" data-go="${esc('skill:'+name)}"><span class="bp-item-main"><b>${esc(name)}</b><span>skill listada por la fuente</span></span><span class="pill">SKILL</span></button>`}).join('')}</div>`:notice('skill.list no devolvió skills en esta lectura (vacío confirmado).',true);
  const loopsList=loops.length?`<div class="bp-list knowledge-list">${loops.map(l=>`<button class="bp-item" data-go="${esc('loop:'+l.name)}"><span class="bp-item-main"><b>${esc(l.name)}</b><span>${esc(l.state||'—')}${l.recurrence?' · '+esc(l.recurrence):''}</span></span><span class="pill">LOOP</span></button>`).join('')}</div>`:notice('loop.list no devolvió loops en esta lectura (vacío confirmado).',true);
  // Capacidades bajo demanda: handler.list + cycle.list en un solo recurso.
  const capsKey='gov:caps',caps=token?resource(capsKey,async()=>{const [hl,cl]=await Promise.allSettled([apiCall(token,'handler_list',{tier:'FULL'}),apiCall(token,'cycle_list',{path:projectPath(S.projects,BASE)})]);return {hl,cl}}):null;
  const capsGuard=()=>!caps?notice('La lectura viva no está autorizada; este bloque no se consultó.',true):caps.state==='loading'?notice('Consultando handler.list y cycle.list…',true):caps.state==='error'?readError(caps,capsKey):null;
  const handlersBody=()=>{const g=capsGuard();if(g)return g;const v=caps.data.hl;if(v.status!=='fulfilled')return notice(`handler.list no respondió (${esc(String(v.reason?.message||v.reason))}); error de lectura, no ausencia. El resto del tablero se conserva.`);const d=v.value||{},cats=Object.entries(d).filter(([k])=>!k.startsWith('_')).map(([k,v])=>({k,n:typeof v?.count==='number'?v.count:Array.isArray(v?.handlers)?v.handlers.length:null}));const total=typeof d._total==='number'?d._total:cats.reduce((s,c)=>s+(c.n||0),0);if(!cats.length)return notice('handler.list respondió sin categorías (vacío confirmado).',true);return `<p class="small muted">${fmt(total)} handlers en ${cats.length} dominios.</p><div class="bp-list knowledge-list">${cats.map(c=>`<div class="bp-item"><span class="bp-item-main"><b>${esc(c.k)}</b><span>${c.n==null?'conteo no suministrado':fmt(c.n)+' handlers'}</span></span><span class="pill">${c.n==null?'—':fmt(c.n)}</span></div>`).join('')}</div><p class="tiny muted">Fuente: handler.list(tier=FULL) · lectura ${esc(caps.at)}</p>`};
  const cyclesBody=()=>{const g=capsGuard();if(g)return g;const v=caps.data.cl;if(v.status!=='fulfilled')return notice(`cycle.list no respondió (${esc(String(v.reason?.message||v.reason))}); error de lectura, no ausencia. El resto del tablero se conserva.`);const d=v.value||{},arr=Array.isArray(d.cycles)?d.cycles:typeof d.cycles==='string'?d.cycles.split(',').filter(Boolean):[];if(!arr.length)return notice('cycle.list respondió sin ciclos (vacío confirmado).',true);const open=new Set(S.cycles.filter(c=>c.status==='open').map(c=>c.id));return `<div class="bp-list knowledge-list">${arr.map(c=>{const id=typeof c==='string'?c:c?.id,st=typeof c==='object'&&c?.status?c.status:open.has(id)?'open':'closed';const eid='cycle:ARQUX/'+id;return `<button class="bp-item" data-go="${esc(eid)}"><span class="bp-item-main"><b>${esc(id)}</b><span>ciclo del proyecto ARQUX</span></span>${pill(st)}</button>`}).join('')}</div><p class="tiny muted">Fuente: cycle.list (proyecto ARQUX) · ${arr.length} ciclos · lectura ${esc(caps.at)}</p>`};
  return heading('Gobierno','Salud y políticas','Tablero de gobierno de solo lectura: salud, controles y capacidades con procedencia por bloque.',btn('sources','Fuentes y confianza','button primary'))
    +`<div class="grid metrics">${metric(null,W.health.pass,'Pass','controles de salud','greentext')}${metric(null,W.health.warn,'Warn','controles de salud','warntext')}${metric(null,W.health.fail,'Fail','controles de salud')}${metric(null,health.length,'Controles','reportados por la fuente')}</div>`
    +`<div class="grid columns"><div>${panel('Controles de salud',controls)}${panel('Distribución de salud',dist(W.health)+`<p class="tiny muted">Fuente: ${src} · ${health.length} controles reportados.</p>`)}</div><div>${panel('Políticas e integración',facts({'Política reportada':gov.policies==null?'No suministrado por la fuente':gov.policies,'Integraciones':gov.integrations==null?'No suministrado por la fuente':gov.integrations})+notice('Políticas e integraciones se reportan como descripción de la fuente, no como entidades listables; ninguna acción mutante se ofrece.',true)+`<p class="tiny muted">Fuente: ${src}.</p>`)}</div></div>`
    +`<div class="grid columns"><div>${panel('Skills',skillsList+`<p class="tiny muted">Fuente: skill.list (snapshot) · ${skills.length} listadas.</p>`)}${panel('Loops',loopsList+`<p class="tiny muted">Fuente: loop.list (snapshot) · ${loops.length} listados.</p>`)}</div><div>${panel('Handlers MCP',handlersBody())}${panel('Ciclos del proyecto',cyclesBody())}</div></div>`
    +`<p class="tiny muted">Fuente global: snapshot vivo (indicators.collect_workspace)${S.generated_at?' · generado '+esc(S.generated_at):''} · handler.list y cycle.list bajo demanda · solo lectura: ningún control de este tablero muta governance.</p>`;
}
function openSession(project,ref){
  if(!token)return toast('La ficha de sesión requiere lectura viva.');
  let base;try{base=projectPath(S.projects,project)}catch{toast('Proyecto sin ruta canónica');return}
  openZoom(ref,notice('Consultando sesión y timelog…',true),`${project} · timelog`,'Sesión');
  Promise.all([
    apiCall(token,'session_status',{session_ref:ref,path:base}),
    apiCall(token,'timelog_query',{session_ref:ref,view:'session',path:base+'/.arqux'})
  ]).then(([status,timelog])=>{
    const html=renderSessionFicha(status,timelog,{project,at:new Date().toLocaleString('es-AR')});
    if($('zoombody')){$('zoombody').innerHTML=html;attachTooltip($('zoombody'))}
  }).catch(err=>{
    if($('zoombody'))$('zoombody').innerHTML=`<div class="notice">No se pudo leer la sesión ${esc(ref)}: ${esc(String(err?.message||err))}</div>`;
  });
}
function eventVision(e,bare=false){
  const ref=evidenceRef(e.raw?.id||e.id,e.scope?.project),rec=ref?EV.get(e.id):null;
  if(ref&&token&&!rec)readEvidence(e.id);
  const live=rec?.state==='success'?rec.event:null;
  const ev=live||{id:e.raw?.id||e.id,kind:e.raw?.kind,agent:e.raw?.actor,payload:e.raw?.detail};
  const project=e.scope?.project,cycle=ev.cycle||e.scope?.cycle,links=[];
  if(ev.task&&cycle&&E.has(stid(project,cycle,ev.task)))links.push(`<button class="button" data-go="${esc(stid(project,cycle,ev.task))}">Tarea ${esc(ev.task)}</button>`);
  if(ev.cycle&&E.has(scid(project,ev.cycle)))links.push(`<button class="button" data-go="${esc(scid(project,ev.cycle))}">Ciclo ${esc(ev.cycle)}</button>`);
  if(ev.ses_ref)links.push(`<button class="button" data-sesref="${esc(ev.ses_ref)}" data-sesproject="${esc(project||'ARQUX')}">Sesión ${esc(ev.ses_ref)}</button>`);
  const sesKey='sesctx:'+(project||'ARQUX')+'/'+String(ev.ses_ref||'');
  return renderEventFicha(ev,{bare,linksHtml:links.join(''),evidenceHtml:evidenceReadPanel(e)+sessionContextPanel(project||'ARQUX',ev.ses_ref||'',sesKey)});
}
function skillVision(e){
  if(!token)return notice('La ficha de skill requiere lectura viva.',true);
  const key='skill:read:'+e.id,r=resource(key,async()=>{const d=await apiCall(token,'skill_get',{name:e.raw?.name||e.name,path:projectPath(S.projects,projectOf(e))});return d});
  if(r.state==='loading')return notice('Consultando skill…',true);
  if(r.state==='error')return readError(r,key);
  return renderSkillFicha({name:r.data.name||e.name},md(requireText(r.data,'content')),{size:r.data.size});
}
function loopVision(e){return renderLoopFicha(e.raw||{})}
function agents(){const sr=workspaceSessionResource();const stats=sr.state==='success'?sessionStats(sr.data.rows):null;const sVal=stats?String(stats.count):(sr.state==='loading'?'…':'—');const sNote=stats?`${stats.closedCount} cerradas · ${stats.openCount} abiertas${sr.data.failed?` · ${sr.data.failed} fallidas`:''}`:(sr.state==='error'?`No disponible: ${sr.error}`:'Se calcula desde timelog.summary');const tNote=stats&&stats.closedSeconds?`Tiempo cerrado registrado: ${formatDuration(stats.closedSeconds)} · no productivo`:'No disponible; una ventana abierta no es tiempo productivo';return heading('Responsabilidad','Agentes e identidades','Identidades vigentes y sesiones documentadas; no inferir agentes activos individuales.')+`<div class="grid metrics">${metric('agents',W.identities,'Identidades workspace','Identidades vigentes')}${metric(pid(BASE),A.agents,'Agentes reportados del proyecto','Proyecto activo')}${metric('agents',sVal,'Sesiones incluidas',sNote)}${metric('agents','—','Tiempo productivo',tNote)}</div><section class="panel flush section"><div class="panelhead"><h2>Identidades</h2></div>${entityTable(children('agents').filter(e=>e.id.startsWith('identity:')))}</section>${sessionPanel('workspace')}<p class="tiny muted">Ventana abierta ≠ tiempo productivo. La lista de sesiones agrega por proyecto y une intervalos; no suma totales.</p>`}
const KNOW={};
function knowLoad(key,load){
  if(!token)return {state:'auth'};
  if(KNOW[key])return KNOW[key];
  KNOW[key]={state:'loading'};
  Promise.resolve().then(load).then(d=>{KNOW[key]={state:'success',data:d,at:new Date().toISOString()};renderSoft()}).catch(e=>{KNOW[key]={state:'error',error:String(e?.message||e)};renderSoft()});
  return KNOW[key];
}
function knowN(res,kind){
  if(!res||res.state!=='success')return null;
  const d=res.data||{};
  if(kind==='entries'||kind==='skills'||kind==='loops')return Number(d.total??d.count??(Array.isArray(d[kind])?d[kind].length:0));
  return Number(d[kind]??d.count??0);
}
function knowEntries(res){return res?.state==='success'?(res.data.entries||[]):[]}
function knowKey(sigil,e){return sigil+':'+(e?.name||'')}
function knowTitle(sigil,e,full=false){
  const v=e?.value||{};
  const raw=sigil==='KNW'?(v.topic||v.content||e?.name):(v.lesson||v.cause||v.prevention||e?.name);
  const text=String(raw||'').replace(/\s+/g,' ').trim();
  if(!text)return e?.name||'—';
  const cut=text.search(/[.!?]\s/);
  const first=cut>20?text.slice(0,cut+1):text;
  const limit=full?260:96;
  return first.length>limit?first.slice(0,limit-3).trim()+'…':first;
}
function knowDetail(sigil,e){
  const v=e?.value||{},refs=[],title=knowTitle(sigil,e,true),type=v.type||v.topic,status=v.status;
  if(v.evidence_ref)refs.push(`<span class="pill">evidencia ${esc(v.evidence_ref)}</span>`);
  if(v.source_lesson)refs.push(`<span class="pill">lección ${esc(v.source_lesson)}</span>`);
  const body=`<div class="knowledge-detail-head"><div class="eyebrow">${sigil==='LNG'?'Lección seleccionada':'Conocimiento seleccionado'}</div><h2>${esc(title)}</h2><p class="small muted">Nombre canónico: <code>${esc(e?.name||'—')}</code></p><div class="row" style="margin:8px 0">${type?`<span class="pill">${esc(type)}</span>`:''}${status?`<span class="pill ${status==='current'?'ok':''}">${esc(status)}</span>`:''}<span class="pill">${esc(sigil)}</span></div><p class="tiny muted">Fuente: brain.cortex §8 · solo campos y referencias declaradas; no se infiere uso ni impacto.</p>${refs.length?`<div class="row" style="margin:8px 0">${refs.join('')}</div>`:''}${renderKnowledgeEntry(sigil,{name:e?.name,value:v},{hideHeader:true,detail:true})}</div>`;
  return `<div class="knowledge-detail">${mdReaderSection('Detalle de la entrada','Lector Markdown · índice, zoom y Actualizar.',body)}</div>`;
}
function knowledgeCandidates(learn){
  if(learn.state==='auth')return panel('Candidatos de aprendizaje',notice('Requiere lectura viva autorizada.',true));
  if(learn.state==='loading')return panel('Candidatos de aprendizaje',notice('Consultando cortex.learn…',true));
  if(learn.state==='error')return panel('Candidatos de aprendizaje',notice('cortex.learn no disponible: '+learn.error,true));
  const data=learn.data||{},cands=data.candidates||[];
  if(!cands.length)return panel('Candidatos de aprendizaje',notice('El scan no devolvió candidatos en esta lectura. No equivale a ausencia de aprendizaje.',true));
  return panel('Candidatos de aprendizaje · solo lectura',`<p class="small muted">Señales del motor de aprendizaje. Un candidato no es una elevación aplicada.</p><div class="tablewrap"><table><thead><tr><th>Target</th><th>Acción</th><th>Score</th><th>Fuentes</th><th>Prioridad</th></tr></thead><tbody>${cands.slice(0,8).map(c=>`<tr><td>${esc(c.target||'—')}</td><td>${esc(c.suggested_action||'—')}</td><td>${esc(c.promotion_score??c.hotness_score??'—')}</td><td>${fmt((c.source_entries||[]).length)}</td><td>${esc(c.read_priority||'—')}</td></tr>`).join('')}</tbody></table></div>${cands.some(c=>(c.source_entries||[]).length)?`<details><summary>Ver fuentes de los candidatos</summary>${cands.slice(0,3).map(c=>`<p class="tiny muted">${esc(c.target||'—')} · ${(c.source_entries||[]).slice(0,12).map(esc).join(', ')}${(c.source_entries||[]).length>12?' …':''}</p>`).join('')}</details>`:''}<p class="tiny muted">Fuente: cortex.learn · ${fmt(data.total)} entradas escaneadas. Sin botón de aplicar.</p>`, `<span class="tiny muted">${fmt(cands.length)} candidato(s)</span>`);
}
function knowledgeCircuit(lng,knw,learn,lessons,skills,loops){
  const lngN=knowN(lng,'entries'),knwN=knowN(knw,'entries'),ctxN=knowN(lessons,'count'),skillsN=knowN(skills,'skills'),loopsN=knowN(loops,'loops'),learnN=knowN(learn,'total'),cands=learn.state==='success'?(learn.data.candidates||[]):[];
  const entries=[...knowEntries(lng),...knowEntries(knw)],refs=entries.filter(e=>e.value?.evidence_ref||e.value?.source_lesson).length;
  const diff=lngN!=null&&ctxN!=null?ctxN-lngN:null;
  const stage=(label,n,note,tab)=>{const tag=tab?'button':'article';return `<${tag} class="knowledge-stage"${tab?` data-knowtab="${tab}"`:''}><span class="eyebrow">${esc(label)}</span><b>${n==null?'…':fmt(n)}</b><p>${esc(note)}</p></${tag}>`};
  return `<div class="knowledge-circuit">${stage('Captura',learn.state==='success'?cands.length:null,`${fmt(learnN)} entradas escaneadas · señal, no elevación`)}${stage('Lecciones LNG',lngN,'entradas declaradas','lng')}${stage('Consolidación KNW',knwN,lngN!=null&&knwN!=null?`ratio ${knwN}/${lngN+knwN} declarado`:'conteo separado','knw')}${stage('Capacidades',skillsN,`${fmt(loopsN)} loops · ${fmt(skillsN)} skills`,'cap')}${stage('Aplicación declarada',refs,'entradas con evidence_ref/source_lesson')}</div>${panel('Reconciliación',facts({'Lecciones contextuales':ctxN,'Entradas LNG':lngN,'Diferencia':diff==null?'—':diff,'KNW':knwN,'Skills':skillsN,'Loops':loopsN})+`<p class="tiny muted">Contextuales y entradas LNG son fuentes distintas: no se suman. La diferencia se declara, no se corrige con una cifra inventada.</p>`)}${knowledgeCandidates(learn)}<p class="tiny muted">Las etapas no forman un embudo 1:1. Un candidato no es una lección; una lección no es KNW; un KNW no es una skill. La aplicación solo cuenta referencias declaradas.</p>`;
}
function knowledgeExplorer(sigil,res,title){
  if(!token)return panel(title,notice('El detalle de '+sigil+' requiere lectura viva.',true));
  if(res.state==='loading')return panel(title,notice('Consultando '+sigil+'…',true));
  if(res.state==='error')return panel(title,notice('No disponible: '+res.error,true));
  const entries=knowEntries(res),f=cur().knowledgeFilter||{},q=String(cur().knowledgeQ||'').trim().toLowerCase();
  const val=e=>e?.value||{};
  const filtered=entries.filter(e=>{const v=val(e);return (!f.type||v.type===f.type)&&(!f.status||v.status===f.status)&&(!q||JSON.stringify(e).toLowerCase().includes(q))});
  const opts=k=>[...new Set(entries.map(e=>val(e)[k]).filter(Boolean))].sort();
  const sel=(key,label,values)=>`<label>${esc(label)}<select data-knowfilter="${key}"><option value="">Todos</option>${values.map(v=>`<option value="${esc(v)}" ${f[key]===v?'selected':''}>${esc(v)}</option>`).join('')}</select></label>`;
  const limit=Math.max(60,Number(cur().knowledgeLimit)||60),shown=filtered.slice(0,limit);
  const selectedKey=cur().knowledgeSel||(shown[0]?knowKey(sigil,shown[0]):null),selected=entries.find(e=>knowKey(sigil,e)===selectedKey)||shown[0];
  const list=shown.length?`<div class="knowledge-master-head"><b>Entradas</b><span class="tiny muted">${shown.length} de ${filtered.length} · seleccioná para abrir el detalle</span></div><div class="bp-list knowledge-list">${shown.map(e=>{const k=knowKey(sigil,e),active=k===selectedKey,human=knowTitle(sigil,e),fullTitle=knowTitle(sigil,e,true),v=val(e);return `<button class="bp-item ${active?'active':''}" data-knowsel="${esc(k)}" aria-current="${active?'true':'false'}" title="${esc(fullTitle+' · '+e.name)}"><span class="bp-item-main"><b>${esc(human)}</b><span>${esc(e.name)} · ${esc(v.type||v.topic||v.status||'—')}</span></span><span class="pill ${active?'ok':''}">${active?'Seleccionada':esc(sigil)}</span></button>`}).join('')}</div>`:notice('Ninguna entrada coincide con los filtros actuales; no equivale a ausencia de entradas.',true);
  return panel(title+` · ${fmt(knowN(res,'entries'))}`,stamp(res)+`<div class="filters knowledge-filters">${sel('type','Tipo',opts('type'))}${sel('status','Estado',opts('status'))}<label>Texto<input type="search" id="knowledgeQ" value="${esc(cur().knowledgeQ||'')}" placeholder="Nombre, causa, lección, prevención…" aria-label="Filtrar conocimiento"></label><span class="tiny muted">${filtered.length} coincidencias / ${entries.length} cargadas</span></div><div class="knowledge-explorer"><div>${list}${filtered.length>shown.length?`<button class="button" data-knowmore="1">Ver más · ${Math.min(filtered.length,shown.length+60)} de ${filtered.length}</button>`:''}</div><div>${selected?knowDetail(sigil,selected):notice('Seleccioná una entrada para ver su detalle.',true)}</div></div>`);
}
function skillReadable(content){
  const lines=String(content||'').split('\n'),start=lines.findIndex(line=>/^(IDN:|##\s)/.test(line.trim()));
  return start>0?lines.slice(start).join('\n'):String(content||'');
}
function skillProjection(name,res,content,tools=''){
  const plan=(res&&res.state==='success'&&res.data&&res.data.sections)||[];
  if(!plan.length)return null;
  const canon=normalizeCortex({sections:plan,raw:content});
  const gloss=parseGlossary(content);
  // El glosario de la skill describe sus sigilos; se adjunta a cada sección
  // para que el componente compartido resuelva la línea de propósito.
  for(const sec of canon)sec.glossary=gloss;
  const filtersOpen=cur().contractFiltersOpen===true;
  const body=contractBody({
    sections:canon,
    filters:{...(cur().contractFilter||{}),q:cur().contractQ||''},
    filtersOpen,
    open:cur().contractOpen||{},
    renderEntry:e=>entryCard(e,{
      idPrefix:'contract-entry',
      render:x=>`<div class="brainview contract-entry-body md-reader">${md(x.text)}</div>`,
    }),
    footer:'<p class="tiny muted">Proyección de solo lectura del contrato CORTEX de la skill. La fuente original está en CORTEX.</p>',
  });
  const toolsBar=filtersToggle(filtersOpen,body.active);
  return mdReaderSection('Contrato curado · '+name,'Proyección del CORTEX · secciones colapsables · herramientas globales de lectura.',body.html,toolsBar,tools);
}
function knowledgeCapabilities(skills,loops){
  if(skills.state==='auth'||loops.state==='auth')return panel('Capacidades',notice('Requiere lectura viva autorizada.',true));
  if(skills.state==='loading'||loops.state==='loading')return panel('Capacidades',notice('Consultando skills y loops…',true));
  if(skills.state==='error'||loops.state==='error')return panel('Capacidades',notice('Capacidades no disponibles: '+(skills.error||loops.error),true));
  const sk=skills.data.skills||[],lp=loops.data.loops||[],selected=cur().knowledgeCapSel||'',mode=cur().knowledgeCapMode==='cortex'?'cortex':'hcortex';
  const skillList=sk.length?`<div class="bp-list knowledge-list">${sk.map(s=>{const key='skill:'+s.name;return `<button class="bp-item ${selected===key?'active':''}" data-knowcap="${esc(key)}" aria-current="${selected===key?'true':'false'}"><span class="bp-item-main"><b>${esc(s.name)}</b><span>${fmt(s.size)} bytes${s.imported?' · importada':''}</span></span><span class="pill ${selected===key?'ok':''}">${selected===key?'Seleccionada':'SKILL'}</span></button>`}).join('')}</div>`:notice('No se listaron skills en esta lectura.',true);
  const loopList=lp.length?`<div class="bp-list knowledge-list">${lp.map(l=>{const key='loop:'+l.name;return `<button class="bp-item ${selected===key?'active':''}" data-knowcap="${esc(key)}" aria-current="${selected===key?'true':'false'}"><span class="bp-item-main"><b>${esc(l.name)}</b><span>${esc(l.state||'—')} · ${esc(l.recurrence||'sin recurrencia')}</span></span><span class="pill ${selected===key?'ok':''}">${selected===key?'Seleccionado':'LOOP'}</span></button>`}).join('')}</div>`:notice('No se listaron loops en esta lectura.',true);
  let detail=notice('Seleccioná una skill o un loop.',true);
  if(selected.startsWith('skill:')){
    const name=selected.slice(6),rec=knowLoad('skill:'+name,()=>apiCall(token,'skill_get',{name,path:projectPath(S.projects,BASE)}));
    const tools=modeToggle('contract-mode',mode);
    const title='Skill · '+name;
    if(rec.state==='loading')detail=mdReaderSection(title,'Consultando la skill…',notice('Consultando skill…',true),tools);
    else if(rec.state==='error')detail=mdReaderSection(title,'La skill no está disponible',notice('Skill no disponible: '+rec.error,true),tools);
    else if(mode==='cortex')detail=mdReaderSection(title,'Fuente original CORTEX · skill.md sin interpretación',`<pre class="raw md-source">${esc(requireText(rec.data,'content'))}</pre>`,tools);
    else{
      const plan=knowLoad('skill-plan:'+name,()=>apiCall(token,'cortex_read',{path:rec.data.path,mode:'cortex'}));
      if(plan.state==='loading')detail=mdReaderSection(title,'Proyectando el contrato HCORTEX…',notice('Proyectando el contrato HCORTEX…',true),tools);
      else if(plan.state==='error')detail=mdReaderSection(title,'No se pudo proyectar el contrato',notice('cortex.read no disponible: '+plan.error,true),tools);
      else detail=skillProjection(name,plan,requireText(rec.data,'content'),tools)||mdReaderSection(title,'HCORTEX sin secciones declaradas',md(skillReadable(requireText(rec.data,'content'))),tools);
    }
  }
  else if(selected.startsWith('loop:')){const name=selected.slice(5),loop=lp.find(l=>l.name===name);detail=loop?renderLoopFicha(loop):notice('Loop no incluido en la lectura.',true)}
  return `<div class="grid columns knowledge-capabilities"><div>${panel('Skills',skillList)}${panel('Loops',loopList)}</div><div>${detail}</div></div>`;
}
function knowledge(){
  const proj=projectPath(S.projects,BASE),brain=proj+'/.arqux/brain.cortex';
  const lng=knowLoad('lng',()=>apiCall(token,'cortex_entry_list',{path:brain,sigil:'LNG',limit:500}));
  const knw=knowLoad('knw',()=>apiCall(token,'cortex_entry_list',{path:brain,sigil:'KNW',limit:500}));
  const learn=knowLoad('learn',()=>apiCall(token,'cortex_learn',{path:proj,scope:'project'}));
  const lessons=knowLoad('lessons',()=>apiCall(token,'project_lessons',{path:proj}));
  const skills=knowLoad('skills',()=>apiCall(token,'skill_list',{path:proj}));
  const loops=knowLoad('loops',()=>apiCall(token,'loop_list',{path:proj}));
  const tab=cur().knowledgeTab||'circuito';
  const bar=viewTabs('Vistas de Conocimiento',[['circuito','Circuito'],['lng','Lecciones'],['knw','Conocimiento'],['cap','Capacidades']],'data-knowtab',tab);
  const body=tab==='lng'?knowledgeExplorer('LNG',lng,'Lecciones'):tab==='knw'?knowledgeExplorer('KNW',knw,'Conocimiento consolidado'):tab==='cap'?knowledgeCapabilities(skills,loops):knowledgeCircuit(lng,knw,learn,lessons,skills,loops);
  return heading('Aprendizaje','Conocimiento','Circuito gobernado: captura, lecciones, consolidación, capacidades y aplicación declarada.')+bar+`<div role="tabpanel">${body}</div><p class="tiny muted">Fuente: cortex.entry.list · project.lessons · cortex.learn · skill.list · loop.list. Solo lectura; ninguna elevación se aplica.</p>`;
}
const IDV=new Map();
function identityRecord(e){
  const id=e.raw?.id||String(e.id).slice(9);
  if(!token)return {state:'auth'};
  const rec=IDV.get(id);
  if(!rec){
    IDV.set(id,{state:'loading'});
    apiCall(token,'identity_get',{agent_id:id}).then(d=>{IDV.set(id,{state:'success',data:d,at:new Date().toISOString()});renderSoft()}).catch(err=>{IDV.set(id,{state:'error',error:String(err?.message||err),at:new Date().toISOString()});renderSoft()});
    return IDV.get(id);
  }
  return rec;
}
function identityStats(content){
  const text=String(content||'');
  const count=sig=>(text.match(new RegExp('^\\s*'+sig+':','gm'))||[]).length;
  const bySigil={};
  for(const m of text.matchAll(/^\s*([A-Z!]{2,8}):[A-Za-z0-9_.-]+/gm)){bySigil[m[1]]=(bySigil[m[1]]||0)+1}
  return {sections:(text.match(/^##\s+\$?\d+/gm)||[]).length,entries:(text.match(/^[A-Z]{2,5}:[A-Za-z0-9_.-]+/gm)||[]).length,axm:count('AXM'),lim:count('LIM'),lng:count('LNG'),knw:count('KNW'),lines:text?text.split('\n').length:0,bytes:text.length,bySigil};
}
const IDR=new Map();
function identityRelationsRecord(e){
  const id=e.raw?.id||String(e.id).slice(9);
  if(!token)return {state:'auth'};
  const rec=IDR.get(id);
  if(!rec){
    IDR.set(id,{state:'loading'});
    apiCall(token,'identity_relations',{agent_id:id}).then(d=>{IDR.set(id,{state:'success',data:d,at:new Date().toISOString()});renderSoft()}).catch(err=>{IDR.set(id,{state:'error',error:String(err?.message||err),at:new Date().toISOString()});renderSoft()});
    return IDR.get(id);
  }
  return rec;
}
function identityWeightBody(data){
  const entries=data?.entries||[],tally=(items,key)=>{const out={};for(const item of items){const k=String(key(item)||'—');out[k]=(out[k]||0)+1}return out};
  const risk=tally(entries,e=>e.risk),layer=tally(entries,e=>e.layer),sigil=tally(entries,e=>e.sigil);
  const card=(label,n,note)=>`<div class="metric static-metric"><div class="num">${fmt(n)}</div><div class="label">${esc(label)}</div><div class="note">${esc(note)}</div></div>`;
  return `<div class="grid metrics">${card('Entradas',entries.length,'Todas las declaradas')}${card('Secciones',(data?.sections||[]).length,'Del contrato')}${card('Riesgo alto',risk.H||0,'Sigilos con riesgo H')}${card('Riesgo medio',risk.M||0,'Sigilos con riesgo M')}</div><div class="grid columns"><div>${panel('Por sigilo',facts(sigil))}</div><div>${panel('Por riesgo declarado',facts(Object.fromEntries(Object.entries(risk).map(([k,v])=>[ID_RISK[k]||k,v]))))}</div><div>${panel('Por capa cognitiva',facts(layer))}</div></div><p class="tiny muted">Conteos calculados del CORTEX y del glosario; no hay score de criticidad inventado.</p>`;
}
function identityDate(iso,withTime=false){
  if(!iso||iso==='—')return '—';
  const d=new Date(iso);
  if(Number.isNaN(d.getTime()))return String(iso);
  const p=n=>String(n).padStart(2,'0');
  const date=`${p(d.getUTCDate())}/${p(d.getUTCMonth()+1)}/${d.getUTCFullYear()}`;
  return withTime?`${date} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())} UTC`:date;
}
function identityParticipantCard(label,n,note){return `<div class="metric static-metric"><div class="num">${fmt(n)}</div><div class="label">${esc(label)}</div><div class="note">${esc(note)}</div></div>`}
function identityParticipation(rec){
  if(rec.state==='auth')return notice('Participación requiere lectura viva.',true);
  if(rec.state==='loading')return panel('Participación',notice('Consultando sesiones y proyectos atribuidos…',true));
  if(rec.state==='error')return panel('Participación',notice('Participación no disponible: '+rec.error,true));
  const data=rec.data||{},sessions=data.sessions||[],projects=data.projects||[];
  const card=identityParticipantCard;
  const states={};for(const s of sessions){const k=s.state||'—';states[k]=(states[k]||0)+1}
  const stateSegs=Object.entries(states).map(([k,v])=>({v,c:HPAL[k]||'#94a3b8',l:stateLabel[k]||k}));
  const ranked=[...projects].sort((a,b)=>b.sessions-a.sessions),top=ranked.slice(0,5),rest=ranked.slice(5),restN=rest.reduce((n,p)=>n+p.sessions,0);
  const latest=identityDate(sessions[0]?.date,false);
  const bars=projects.length?(()=>{
    const rows=[...top.map(p=>({label:p.id,value:p.sessions,go:E.has(pid(p.id))?pid(p.id):null})),...(restN?[{label:'Otros proyectos',value:restN,go:null}]:[])];
    const mx=Math.max(1,...rows.map(r=>r.value));
    return `<div class="comparebars" data-chart="Sesiones por proyecto">${rows.map(r=>`<button class="compareline"${r.go?` data-go="${esc(r.go)}"`:''} aria-label="${esc(r.label+': '+r.value)}"><span>${esc(r.label)}</span><div class="bar"><i style="width:${r.value/mx*100}%;background:${r.go?HPAL.ready:'#94a3b8'}" aria-hidden="true"></i></div><b>${fmt(r.value)}</b></button>`).join('')}</div><p class="tiny muted">Top 5 proyectos por sesiones; el resto se agrupa en “Otros proyectos”.</p>`;
  })():notice('Sin proyectos atribuidos para graficar.',true);
  const graph=sessions.length?`<div class="grid identity-participation-grid">${donutCard('Sesiones por estado',donut(stateSegs,fmt(sessions.length),{size:220}),'brain.cortex SES · agent exacto','')}${panel('Sesiones por proyecto',bars)}</div>`:notice('Sin sesiones atribuidas con agent exacto en la lectura actual. Esto no demuestra ausencia de participación.',true);
  return panel('Participación',`<div class="grid metrics">${card('Sesiones atribuidas',sessions.length,'agent exacto')}${card('Proyectos',projects.length,'proyecto declarado')}${card('Sesiones abiertas',states.open||0,'ventana abierta ≠ tiempo productivo')}${card('Última actividad',latest,'fecha de la sesión más reciente')}</div>${graph}<p class="tiny muted">Fuente: ${esc((data.sources||[]).join(' · '))} · ${fmt(data.scanned_projects)} proyectos escaneados. Solo se muestran sesiones con agent coincidente y proyecto declarado.</p>`);
}
function identityCard(d,raw,st,c){
  const sigCount=s=>c?(c.entries||[]).filter(x=>x.sigil===s).length:(st[s.toLowerCase()]??0);
  const value=(label,v,extra='')=>`<div class="idfact ${extra}"><span>${esc(label)}</span><b title="${esc(v)}">${esc(v)}</b></div>`;
  const path=String(d.path||'—'),shortPath=path.replace('/home/vatrox/workspace/','');
  const known=['AXM','LIM','LNG','KNW'];
  const totalEntries=c?(c.entries||[]).length:st.entries;
  const knownTotal=known.reduce((n,s)=>n+Number(sigCount(s)||0),0);
  const otherCount=Math.max(0,Number(totalEntries||0)-knownTotal);
  const otherPill=otherCount?value('Otros sigilos',otherCount):'';
  return `<section class="panel section identity-card"><div class="identity-card-head"><div><div class="eyebrow">Identidad</div><h2>${esc(d.agent_id||'—')}</h2><div class="row"><span class="pill ok">${esc(raw.status||'—')}</span><span class="pill">${esc(raw.role||'—')}</span><span class="tiny muted">${esc(d.source||'—')}</span></div></div><div class="row"><button class="button" data-view="contract">Abrir contrato</button><button class="button" data-view="relations">Ver relaciones</button></div></div><div class="identity-card-grid">${value('Entradas',totalEntries)}${value('Secciones',c?(c.sections||[]).length:st.sections)}${value('AXM',sigCount('AXM'))}${value('LIM',sigCount('LIM'))}${value('LNG',sigCount('LNG'))}${value('KNW',sigCount('KNW'))}${otherPill}${value('Bytes',d.size_bytes)}${value('Líneas',st.lines)}<div class="idfact wide"><span>Archivo</span><b title="${esc(path)}">${esc(shortPath)}</b></div></div></section>`;
}
function identityView(e){
  const id=e.raw?.id||String(e.id).slice(9);
  const raw=e.raw||{};
  if(!token)return notice('Detalle de identidad requiere lectura viva.',true);
  const rec=identityRecord(e);
  if(rec.state==='loading'||rec.state==='auth')return notice('Consultando identity.get para '+id+'…',true);
  if(rec.state==='error')return panel('Identidad',`${notice('No se pudo leer la identidad: '+rec.error,true)}<button class="button" data-retry-identity="${esc(id)}">Reintentar</button>`);
  const d=rec.data||{},st=identityStats(d.content),contract=identityContractRecord(e),relations=identityRelationsRecord(e);
  const c=contract.state==='success'?contract.data:null;
  const weight=c?panel('Mapa de peso',identityWeightBody(c)):notice('Mapa de peso: consultando contrato…',true);
  return `<div class="identity-summary">${identityParticipation(relations)}${identityCard(d,raw,st,c)}${weight}</div>`;
}
function identityRelations(e){
  const id=e.raw?.id||String(e.id).slice(9);
  const rec=identityRelationsRecord(e);
  if(rec.state==='auth')return notice('Relaciones requieren lectura viva.',true);
  if(rec.state==='loading')return notice('Consultando proyectos y sesiones de '+id+'…',true);
  if(rec.state==='error')return notice('Relaciones no disponibles: '+rec.error,true);
  const data=rec.data||{},projects=data.projects||[],sessions=data.sessions||[],edges=data.edges||[];
  const projectRows=projects.length?`<div class="tablewrap"><table><thead><tr><th>Proyecto</th><th>Sesiones</th><th>Abiertas</th><th>Última actividad</th><th></th></tr></thead><tbody>${projects.map(p=>`<tr><td><b>${esc(p.id)}</b></td><td>${fmt(p.sessions)}</td><td>${fmt(p.open)}</td><td>${esc(identityDate(p.latest,true))}</td><td>${E.has(pid(p.id))?`<button class="button tinybtn" data-go="${esc(pid(p.id))}">Abrir proyecto</button>`:'<span class="tiny muted">Proyecto no incluido</span>'}</td></tr>`).join('')}</tbody></table></div>`:notice('Sin proyectos declarados con sesiones de esta identidad. No se infiere participación por nombre ni por nota.',true);
  const sessionRows=sessions.length?`<div class="tablewrap"><table><thead><tr><th>Sesión</th><th>Proyecto</th><th>Estado</th><th>Scope</th><th>Fecha</th></tr></thead><tbody>${sessions.slice(0,80).map(s=>`<tr data-sesref="${esc(s.id)}" data-sesproject="${esc(s.project)}" tabindex="0" role="button" aria-label="Abrir sesión ${esc(s.id)} de ${esc(s.project)}"><td>${esc(s.id)}</td><td>${esc(s.project)}</td><td>${pill(s.state||'—')}</td><td>${esc(s.scope||'—')}</td><td>${esc(identityDate(s.date,true))}</td></tr>`).join('')}</tbody></table></div>${sessions.length>80?`<p class="tiny muted">${fmt(sessions.length-80)} sesiones adicionales no listadas; el total y los proyectos sí se contabilizan.</p>`:''}`:notice('Sin sesiones atribuidas con agent exacto.',true);
  const visibleEdges=edges.filter(x=>x.type!=='opened');
  const edgeRows=visibleEdges.length?`<div class="tablewrap"><table><thead><tr><th>Origen</th><th>Relación</th><th>Destino</th><th>Fuente</th></tr></thead><tbody>${visibleEdges.map(x=>`<tr><td>${esc(x.from.kind)} · ${esc(x.from.id)}</td><td>${esc(x.type)}</td><td>${esc(x.to.kind)} · ${esc(x.to.id)}</td><td class="muted">${esc(x.source)}</td></tr>`).join('')}</tbody></table></div><p class="tiny muted">Las aristas “opened” se detallan en Sesiones atribuidas. Sin inferencias.</p>`:notice('Sin relaciones verificadas en esta lectura.',true);
  const treeNodes=[{id:'home',level:'workspace',total:1,kids:[{id:'agents',level:'workspace',total:1,kids:[{id:e.id,level:'other',total:projects.length,kids:projects.filter(p=>E.has(pid(p.id))).map(p=>({id:pid(p.id),level:'project',total:0,kids:[]}))}]}]}];
  if(UI.relInitFor!==e.id){UI.relInitFor=e.id;UI.relExpanded=new Set(['home','agents',e.id])}
  const tree=`<div class="reltree" role="tree" aria-label="Jerarquía de contención">${renderHierarchy(treeNodes,{expanded:UI.relExpanded,currentId:e.id,get:id=>E.get(id),icon,esc,loadable:()=>null})}</div>`;
  return panel('Jerarquía de contención',tree,btn('agents','Volver a Agentes','link'))
   +panel('Proyectos con participación',projectRows+`<p class="tiny muted">Fuente: ${esc((data.sources||[]).join(' · '))} · ${fmt(data.scanned_projects)} proyectos escaneados. Solo sesiones con agent exacto y proyecto declarado.</p>`)
   +panel('Sesiones atribuidas',sessionRows+`<p class="tiny muted">Click o Enter abre la ficha de sesión. Una ventana abierta no es tiempo productivo.</p>`)
   +panel('Relaciones verificadas',edgeRows);
}
const IDC=new Map();
function identityContractRecord(e){
  const id=e.raw?.id||String(e.id).slice(9);
  if(!token)return {state:'auth'};
  const rec=IDC.get(id);
  if(!rec){
    IDC.set(id,{state:'loading'});
    apiCall(token,'identity_contract',{agent_id:id}).then(d=>{IDC.set(id,{state:'success',data:d,at:new Date().toISOString()});renderSoft()}).catch(err=>{IDC.set(id,{state:'error',error:String(err?.message||err),at:new Date().toISOString()});renderSoft()});
    return IDC.get(id);
  }
  return rec;
}
const ID_RISK={H:'Alto',M:'Medio',B:'Bajo'};
function identityEntrySummary(entry){
  const a=entry?.attrs||{};
  const raw=a.body||a.limit||a.purpose||a.description||Object.values(a).find(v=>typeof v==='string'&&v.length>20)||'';
  const text=String(raw).replace(/\s+/g,' ').trim();
  return text.length>240?text.slice(0,237)+'…':text||'Sin resumen declarado.';
}
function identityContract(e){
  const id=e.raw?.id||String(e.id).slice(9);
  if(!token)return notice('El contrato de identidad requiere lectura viva.',true);
  const rec=identityContractRecord(e);
  if(rec.state==='loading'||rec.state==='auth')return notice('Consultando identity_contract para '+id+'…',true);
  if(rec.state==='error')return panel('Contrato',`${notice('No se pudo leer el contrato: '+rec.error,true)}<button class="button" data-view="contract">Reintentar</button>`);
  const data=rec.data||{},mode=cur().contractViewMode==='cortex'?'cortex':'hcortex';
  if(data.sha256)CONTRACT_SHA['identity:'+id]=data.sha256;
  const tools=modeToggle('contract-view-mode',mode);
  const title='Contrato · '+id;
  const subtitle='Proyección del CORTEX · secciones colapsables · herramientas globales de lectura.';
  if(mode==='cortex')return mdReaderSection(title,'Fuente original CORTEX · texto crudo de identity_contract',`<pre class="raw md-source">${esc(data.content||'')}</pre>`,tools,filtersToggle(false,0));
  const canon=normalizeCortex({sections:data.sections||[],glossary:data.glossary||{},raw:data.content||''});
  const filtersOpen=cur().contractFiltersOpen===true;
  const body=contractBody({
    sections:canon,
    filters:{...(cur().contractFilter||{}),q:cur().contractQ||''},
    filtersOpen,
    open:cur().contractOpen||{},
    renderEntry:entry=>identityContractCard(entry,id,data),
    footer:`<p class="tiny muted">Ajustes gobernados: cada cambio exige confirmación, verificación y auditoría. La lectura por defecto es de solo lectura.</p>`,
  });
  const facts=identityOmissionsPanel(data);
  return mdReaderSection(title,subtitle,body.html,tools+filtersToggle(filtersOpen,body.active))+facts;
}
function identityContractCard(entry,id,data){
  const key=`${entry.sigil}:${entry.name}`;
  const editing=cur().identityEdit===key;
  const editable=!!identityEditableField(entry);
  const actions=editable?`<button class="button tinybtn" data-idedit="${esc(key)}">Ajustar idea principal</button>`:`<span class="tiny muted">Sin texto editable en esta superficie.</span>`;
  const edit=editing?identityEditForm(entry,key):'';
  return entryCard(entry,{
    idPrefix:'contract-entry',
    render:x=>`<div class="brainview contract-entry-body md-reader">${md(x.text)}</div>`,
    actions,
    footer:edit,
  });
}
function identityOmissionsPanel(data){
  const om=data.omissions||[];
  const body=om.length?`<div class="tablewrap"><table><thead><tr><th>Sección</th><th>Sigilo</th><th>Entrada</th><th>P-level (perfil)</th><th>Motivo</th></tr></thead><tbody>${om.map(row=>`<tr><td>${esc(row.section)}</td><td>${esc(row.sigil)}</td><td>${esc(row.name)}</td><td>${esc(row.plevel)}</td><td>${esc(row.reason)}</td></tr>`).join('')}</tbody></table></div>`:notice('HCORTEX no declaró omisiones de perfil en esta lectura.',true);
  return panel('Entradas que HCORTEX no muestra',`<p class="small muted">HCORTEX aplica un perfil de lectura (WORK: P0–P2). Las entradas con P-level fuera del perfil no se renderizan en HCORTEX, pero <b>siguen siendo parte del contrato</b>: están completas en CORTEX y en la vista por defecto. No son entradas faltantes ni un juicio de valor.</p>`+body+`<p class="tiny muted">P-level = nivel de perfil de lectura; no es criticidad. La vista de contrato incluye todas las entradas.</p>`);
}
/* Edición gobernada del contrato (BLP-005). La allowlist vive en el servidor;
 * aquí solo se decide si hay un campo de texto que pueda editarse en pantalla. */
const CONTRACT_EDIT_FIELD={identidad:{AXM:'body',LIM:'limit',IDN:'purpose',DESC:'body'}};
function identityEditableField(entry){
  const fields=CONTRACT_EDIT_FIELD.identidad||{};
  const field=fields[entry.sigil];
  if(!field)return null;
  const raw=(entry.value||{})[field];
  return typeof raw==='string'&&raw.trim()?{field,text:raw}:null;
}
function identityEditForm(entry,key){
  const target=identityEditableField(entry);
  if(!target)return '';
  return `<div class="contract-edit"><div class="contract-diff"><div><b class="small">Antes</b><pre class="raw">${esc(target.text)}</pre></div><div><b class="small">Después</b><textarea id="identityEditText" rows="6" aria-label="Nuevo texto de la entrada">${esc(target.text)}</textarea></div></div><label class="contract-confirm"><input type="checkbox" id="identityConfirm"> Confirmo que este cambio altera ${esc(entry.sigil)}:${esc(entry.name)}.</label><div class="row"><button class="button primary" id="identitySave" data-ideditsave="${esc(key)}" disabled>Aplicar ajuste</button><button class="button" data-ideditcancel="1">Cancelar</button></div><div class="notice" id="identityEditError" role="status"></div></div>`;
}
/* Guarda de hash del artefacto leído, para que toda edición pase por la misma
 * ruta gobernada (`/api/cortex_entry_update`). La ruta la deriva el servidor. */
const CONTRACT_SHA={};
/* SHA-256 del texto crudo del artefacto, en el mismo formato que espera el
 * servidor. Solo es la guarda anti-carrera del cliente: la escritura la valida
 * el servidor contra los bytes reales del archivo. */
async function sha256Hex(text){
  try{
    const buf=new TextEncoder().encode(String(text||''));
    const d=await crypto.subtle.digest('SHA-256',buf);
    return [...new Uint8Array(d)].map(b=>b.toString(16).padStart(2,'0')).join('');
  }catch{return null}
}
function contractArtifact(){
  const e=entity();
  if(!e)return null;
  if(e.id.startsWith('identity:'))return {kind:'identity',id:e.raw?.id||String(e.id).slice(9),project:BASE};
  if(e.scope?.project&&e.view==='content'&&e.id.startsWith('p:'))return {kind:'brain',id:projectOf(e),project:projectOf(e)};
  return null;
}
async function applyContractEdit(key){
  const art=contractArtifact();
  if(!art){setIdentityEditError('Esta superficie no declara un artefacto editable.');return}
  const sep=key.indexOf(':'),sigil=key.slice(0,sep),name=key.slice(sep+1);
  const text=$('identityEditText')?.value??'';
  if(!$('identityConfirm')?.checked){setIdentityEditError('Confirmá explícitamente el cambio antes de aplicar.');return}
  if(!text.trim()){setIdentityEditError('El texto no puede quedar vacío.');return}
  const btn=$('identitySave');if(btn){btn.disabled=true;btn.textContent='Aplicando…'}
  try{
    const res=await apiPost(token,'cortex_entry_update',{artifact:{kind:art.kind,id:art.id},sigil,name,text,expected_sha256:CONTRACT_SHA[art.kind+':'+art.id],confirm:true,reason:'Ajuste desde Contrato'});
    if(art.kind==='identity'){IDC.delete(art.id);IDR.delete(art.id);IDV.delete(art.id);identityContractRecord(entity())}
    else{for(const k of Object.keys(KNOW))delete KNOW[k]}
    cur().identityEdit=null;cur().identityEditError='';toast('Ajuste aplicado · auditoría '+res.event_id);
    render(true);
  }catch(err){
    if(btn){btn.disabled=false;btn.textContent='Aplicar ajuste'}
    setIdentityEditError(String(err?.message||err));
  }
}
const applyIdentityEdit=applyContractEdit;
function setIdentityEditError(msg){cur().identityEditError=msg;const el=$('identityEditError');if(el){el.textContent=msg;el.hidden=!msg}}
const EV=new Map(),SESS=new Map();
function evidenceReadPanel(e){
  const ref=evidenceRef(e.raw?.id||e.id,e.scope?.project);
  if(!ref)return `<section class="panel section"><div class="sectionhead"><h2 id="event-evidence">Lectura de evidencia</h2></div>${notice('Sin vínculo de evidencia verificable: no se ofrece lectura para este registro. La ausencia de enlace no equivale a inexistencia.',true)}</section>`;
  const rec=EV.get(e.id);
  const statePill=rec?.state==='success'?'<span class="pill ok">encontrada</span>':rec?.state==='absent'?'<span class="pill warn">ausencia confirmada</span>':rec?.state==='error'?'<span class="pill bad">error de lectura</span>':rec?.state==='loading'?'<span class="pill">leyendo…</span>':'<span class="pill">no consultada</span>';
  const action=rec?.state==='loading'?`<button class="button" disabled aria-busy="true">Leyendo evidencia…</button>`:`<button class="button" data-evidence-read="${esc(e.raw?.id||e.id)}">${rec?'Reintentar lectura de evidencia':'Verificar evidencia'}</button>`;
  const out=!rec?'':rec.state==='loading'?notice('Consultando evidence.read en el brain…',true):rec.state==='absent'?notice(`La fuente no contiene el evento ${ref.event} en ${ref.project} (ausencia confirmada en esta lectura).`,true):rec.state==='error'?notice(`No se pudo leer la evidencia (${rec.error}); el registro incluido se conserva y no se afirma ausencia.`,true):`<section class="panel section"><div class="sectionhead"><h2 id="event-evidence-ok">Evidencia verificada</h2></div>${facts({'Proyecto':ref.project,'Evento':rec.event?.id,'Tarea':rec.event?.task,'Ciclo':rec.event?.cycle,'Tipo':rec.event?.kind,'Actor':rec.event?.agent,'Instante':rec.event?.ts||rec.event?.at,'Sesión':rec.event?.ses_ref})}<p class="tiny muted">Fuente: brain PULSE · evidence.read · lectura ${esc(rec.at)}</p></section>`;
  return `<section class="panel section"><div class="sectionhead"><h2 id="event-evidence">Lectura de evidencia</h2></div><p class="small muted">Referencia completa: ${esc(ref.project)} / ${esc(ref.event)}. Se consulta solo este evento en el proyecto indicado${token?'':' · lectura viva no disponible'}.</p><p class="small muted">Estado: ${statePill}</p>${token?action:''}${out?`<div style="margin-top:10px">${out}</div>`:''}</section>`;
}
/* Contexto de sesión por referencia explícita (ses_ref). Solo lectura:
 * session.status + timelog.query; sin inferencia cuando no hay referencia. */
function sessionContextResource(project,ref){
  const key='sesctx:'+project+'/'+ref;
  return resource(key,async()=>{
    const base=projectPath(S.projects,project);
    const [status,timelog]=await Promise.all([
      apiCall(token,'session_status',{session_ref:ref,path:base}),
      apiCall(token,'timelog_query',{session_ref:ref,view:'session',path:base+'/.arqux'}),
    ]);
    return {status,timelog};
  });
}
function sessionContextPanel(project,ref,key){
  const wrap=html=>`<section class="panel section"><div class="sectionhead"><h2 id="event-session-context">Contexto de sesión</h2></div>${html}</section>`;
  if(!ref)return wrap(notice('Este evento no declara referencia de sesión (ses_ref). No se infiere contexto.',true));
  if(!token)return wrap(notice('La referencia de sesión existe; la lectura viva no está autorizada.',true));
  const r=sessionContextResource(project,ref);
  if(r.state==='loading')return wrap(notice(`Consultando session.status y timelog.query para ${ref}…`,true));
  if(r.state==='error')return wrap(`<div class="notice" role="status">No se pudo leer la sesión ${esc(ref)} (${esc(r.error)}); no se afirma ausencia. <button class="button" data-retry="${esc(key)}">Reintentar</button></div>`);
  const v=sessionView(r.data.status,r.data.timelog);
  return wrap(`${facts({'Sesión':v.ref,'Estado':v.open?'abierta':'cerrada','Agente':v.agent,'Apertura':v.opened,'Cierre':v.closed||'abierta','Bloques':v.blocks.length,'Tiempo cerrado':v.closedSeconds?formatDuration(v.closedSeconds):'—'})}<p class="tiny muted">Fuente: session.status + timelog.query · lectura ${esc(r.at)} · una ventana abierta no es tiempo productivo.</p><div class="row" style="margin-top:8px"><button class="button" data-sesref="${esc(v.ref)}" data-sesproject="${esc(project)}">Ver ficha completa</button></div>`);
}
function readEvidence(id){
  if(!token)return;
  const e=E.get(id),ref=e&&evidenceRef(e.raw?.id||e.id,e.scope?.project);if(!ref)return;
  let rel=null;try{rel=projectPath(S.projects,ref.project)}catch{}
  if(!rel){EV.set(id,{state:'error',error:'proyecto sin ruta canónica',at:new Date().toISOString()});renderSoft();return}
  EV.set(id,{state:'loading'});renderSoft();
  apiCall(token,'evidence_read',{event_id:ref.event,path:rel}).then(d=>{const ev=d?.event;EV.set(id,ev?{state:'success',event:ev,at:new Date().toISOString()}:{state:'absent',at:new Date().toISOString()});renderSoft();}).catch(err=>{const msg=String(err?.message||err);EV.set(id,{state:/not found|NOT_FOUND|404/i.test(msg)?'absent':'error',error:msg,at:new Date().toISOString()});renderSoft();});
}
/* Ficha de evento en trace: mismo chrome lector que issueFicha —
 * mdReaderSection (índice, zoom, Actualizar) envolviendo eventVision
 * (renderEventFicha + verificación evidence.read + contexto de sesión por
 * ses_ref explícito). Selección in-place vía cur().traceEvent. */
function traceEventFicha(){
  const selected=cur().traceEvent||'';
  if(!selected)return notice('Seleccioná un evento para abrir su ficha.',true);
  const e=E.get('event:'+selected),rec=S.events.find(x=>x.id===selected);
  if(!e||!rec)return notice('El registro seleccionado no está incluido en esta lectura.',true);
  const live=EV.get(e.id)?.state==='success'?EV.get(e.id).event:null;
  const ev=live||{kind:rec.kind,agent:rec.actor};
  const subtitle=['Tipo '+String(ev.kind||'—'),'actor '+String(ev.agent||'no registrado'),'referencia '+String(ev.task||'—'),'sesión '+String(ev.ses_ref||'—'),'evidence.list + verificación bajo demanda, solo lectura'].join(' · ');
  return mdReaderSection('Evento · '+rec.id,subtitle,eventVision(e,true));
}
/* Incidencias embebidas en trace (solo lectura): misma distribución
 * maestro–detalle que la ficha de Capacidades — panel de lista a la
 * izquierda (bp-item + pill 'Seleccionada'), issueFicha a la derecha.
 * Sin relación implícita evento↔issue — solo referencias explícitas. */
function traceIssuesPanel(){
  if(!token)return panel('Incidencias',notice('La lectura viva es requerida para consultar incidencias.',true),btn('issues','Abrir incidencias','link'));
  const proj=BASE,key='issues:trace:'+proj,r=resource(key,async()=>requireArray(await apiCall(token,'issue_list',{path:projectPath(S.projects,proj)+'/.arqux'}),'issues'));
  if(r.state==='loading')return panel('Incidencias',notice('Consultando incidencias…',true),btn('issues','Abrir incidencias','link'));
  if(r.state==='error')return panel('Incidencias',`<div class="notice" role="status">No se pudo leer la fuente de incidencias (${esc(r.error)}); no se afirma ausencia. <button class="button" data-retry="${esc(key)}">Reintentar</button></div>`,btn('issues','Abrir incidencias','link'));
  const issues=r.data,open=issues.filter(i=>i.status==='open'||i.status==='triaged');
  const selected=cur().traceIssue||'',selIssue=issues.find(i=>i.id===selected);
  const issueList=issues.length?`<div class="bp-list knowledge-list">${issues.map(i=>{const active=i.id===selected;return `<button class="bp-item ${active?'active':''}" data-trace-issue="${esc(i.id)}" aria-current="${active?'true':'false'}"><span class="bp-item-main"><b>${esc(i.id)}</b><span>${esc(i.title||i.handler||'—')}${i.date?' · '+esc(i.date):''}</span></span><span class="pill ${active?'ok':''}">${active?'Seleccionada':esc(i.severity||'issue')}</span></button>`}).join('')}</div>`:notice('La lectura válida no devolvió incidencias para '+proj+' (vacío confirmado).',true);
  const detail=selIssue?issueFicha(proj,selIssue):notice('Seleccioná una incidencia para abrir su ficha.',true);
  return `<div class="grid columns knowledge-capabilities"><div>${panel('Incidencias',issueList)}</div><div>${detail}</div></div><p class="tiny muted">Fuente: issue.list · issue.read · ${open.length} abiertas/triaged · ${issues.length} devueltas · lectura ${esc(r.at)} · la relación evento↔incidencia solo se muestra con referencia explícita.</p>`;
}
/* Ficha lectora de una incidencia — la misma ficha mdReaderSection que usa la
 * página de Capacidades (índice, zoom, Actualizar; cuerpo issue.read). La
 * consume la página Incidencias; en trace solo hay lista compacta. */
function issueFicha(proj,issue){
  const id=issue.id,key='issue:'+JSON.stringify([proj,id]),d=resource(key,async()=>requireText(await apiCall(token,'issue_read',{issue_id:id,path:projectPath(S.projects,proj)+'/.arqux'}),'content'));
  const title='Incidencia · '+id;
  const subtitle=['Severidad '+String(issue.severity||'—'),'estado '+String(issue.status||'—'),String(issue.date||'—'),'handler: '+String(issue.handler||'—')].join(' · ');
  if(d.state==='loading')return mdReaderSection(title,'Consultando la incidencia…',notice('Consultando cuerpo de la incidencia…',true));
  if(d.state==='error')return mdReaderSection(title,'La incidencia no está disponible',readError(d,key));
  return mdReaderSection(title,subtitle+' · cuerpo issue.read, solo lectura.',stamp(d)+md(d.data));
}
function trace(){const tab=cur().traceTab||'eventos';const bar=viewTabs('Vistas de Trazabilidad',[['eventos','Eventos'],['incidencias','Incidencias']],'data-tracetab',tab);const body=tab==='incidencias'?traceIssuesPanel():'<div class="grid columns knowledge-capabilities"><div>'+panel('Eventos',filters([['all','Todos'],['anonymous','Actor no registrado'],...[...new Set(S.events.map(e=>e.kind).filter(Boolean))].map(k=>[k,k])],'Buscar en registros incluidos…')+eventsList())+'</div><div>'+traceEventFicha()+'</div></div><p class="tiny muted">Fuente: evidence.list · evidence.read bajo demanda · session.status + timelog.query solo con ses_ref explícito.</p>';return heading('Verificación','Trazabilidad','Evidencia disponible, atribución y alcance del registro.',btn('issues','Ver incidencias'))+`<div class="grid metrics">${metric('trace',A.events,'Eventos reportados','Proyecto activo · brain PULSE')}${metric('trace',S.events.length,'Registros incluidos','Detalle parcial')}${metric('trace',S.events.filter(e=>e.actor==='anonymous').length,'Sin actor registrado','Solo registros incluidos','warntext')}${metric('issues',A.issues_open,'Incidencias del proyecto','No equivale a HUMAN')}</div>`+bar+`<div role="tabpanel">${body}</div>`+panel('Límites de verificación',notice('La secuencia de registros no constituye por sí sola una serie histórica completa. No se inventa actividad temporal. El detalle de cada evento se consulta bajo demanda; un fallo de lectura no convierte el registro en inexistente. La relación evento↔incidencia solo se muestra con referencia explícita.',true))}
function compareLink(p,label){const k=label.startsWith('Ciclos')?'cycles':label.startsWith('BLPs')?'blueprints':label.startsWith('Tareas')?'tasks':null;if(!k)return '';const filter=label.includes('bloqueados')?'blocked':label.includes('abiert')?'open':'all';return `<button class="link" data-filter-go="${esc(colId(k,p.id))}" data-status="${filter}">Investigar</button>`;}
function compare(){if(!S.projects.length)return heading('Análisis comparativo','Comparar proyectos','No hay proyectos disponibles.')+notice('No se suministraron proyectos.',true);const defaults=S.projects.some(p=>p.id===BASE)&&S.projects.length>1?[BASE,S.projects.find(p=>p.id!==BASE)?.id||BASE]:S.projects.slice(0,2).map(p=>p.id);let [x,y]=(cur().compare||defaults).map((i,j)=>S.projects.find(p=>p.id===i)||S.projects[Math.min(j,S.projects.length-1)]),fields=[['Ciclos',p=>p.cycles],['Ciclos abiertos',p=>p.cycles_open],['BLPs reportados',p=>p.blps?.total],['BLPs bloqueados',p=>p.blps?.blocked],['Tareas reportadas',p=>p.tasks?.total],['Tareas abiertas',p=>p.tasks?.open],['Agentes reportados',p=>p.agents],['Eventos reportados',p=>p.events],['Issues abiertos',p=>p.issues_open]];return heading('Análisis comparativo','Comparar proyectos','Compara magnitudes reportadas sin inventar un ranking de salud o productividad.')+notice('Comparación no normalizada por tamaño, madurez ni cobertura. No es un ranking de productividad; “—” significa no suministrado, no cero.',true)+`<div class="grid compare section">${[x,y].map((p,i)=>`<div class="panel"><label class="eyebrow" for="cmp${i}">Proyecto ${i+1}</label><select id="cmp${i}" style="display:block;width:100%;margin:8px 0 10px">${S.projects.map(z=>`<option value="${esc(z.id)}" ${z.id===p.id?'selected':''} ${z.id===[x,y][1-i].id?'disabled':''}>${esc(z.name)}</option>`).join('')}</select><div class="between">${pill(statusP(p))}${btn(pid(p.id),'Abrir','link')}</div></div>`).join('')}</div><section class="panel section" data-chart="Comparación directa"><div class="sectionhead"><h2>Comparación directa</h2><div class="legend"><span><i style="background:#167a55"></i>${esc(x.name)}</span><span><i style="background:#d49a37"></i>${esc(y.name)}</span></div></div>${fields.map(([l,f])=>{let a=f(x),b=f(y),max=Math.max(a??0,b??0,1);return `<div class="summaryrow" style="grid-template-columns:150px 1fr 1fr"><b class="small">${l}</b>${[a,b].map((v,i)=>`<div><div class="between"><span class="tiny muted">${esc(i?y.name:x.name)}</span><strong>${fmt(v)}</strong></div>${compareLink(i?y:x,l)}<div class="bar"><i style="width:${v==null?0:v/max*100}%;background:${i?'#d49a37':'#167a55'}"></i></div></div>`).join('')}</div>`}).join('')}<p class="tiny muted" style="margin-top:10px">— significa no suministrado, no cero. Cada fila tiene su propia escala; no mide rendimiento relativo.</p></section><div class="grid compare">${[x,y].map(p=>panel(p.name+' · estados BLP',dist(p.blps))).join('')}</div>`}
function page(){let id=cur().id,e=entity();if(!e){const st=cur(),id=String(st.id||''),project=st.project||S.projects.map(p=>p.id).sort((a,b)=>b.length-a.length).find(p=>id.includes(':'+p+'/')),meta=project&&scopedMeta.get(project),check=MISSING.get(id),parent=st.parent&&E.has(st.parent)?st.parent:(project&&E.has(pid(project))?pid(project):'home');return heading('Entidad no disponible',st.label||id||'No disponible','Referencia: '+id+'. No se encuentra en la lectura actual; puede requerir cargar su proyecto.')+notice(check?.state==='absent'?'La fuente confirma que el blueprint no existe en este ciclo; lectura '+check.at+'.':check?.state==='indeterminate'?'La lectura no confirma que la entidad este ausente.':check?.state==='error'?'No se pudo confirmar la existencia.':meta?.state==='error'?'No se pudo cargar el proyecto. Puedes reintentar.':meta?.state==='success'?'El detalle cargado no incluye esta entidad; su ausencia no esta confirmada.':'No se ha confirmado que la entidad haya sido eliminada.',true)+(project&&token&&id.startsWith('blp:')?`<button class="button" data-check-missing="1" ${check?.state==='loading'||pending?'disabled aria-busy="true"':''}>${check?.state==='loading'?'Comprobando…':'Comprobar existencia'}</button>`:'')+(project&&token?`<button class="button" data-drill="${esc(project)}" data-then="${esc(id)}" ${meta?.state==='loading'?'disabled aria-busy="true"':''}>${meta?.state==='loading'?'Cargando…':'Cargar o reintentar proyecto'}</button>`:'')+btn(parent,parent==='home'?'Volver a Inicio':'Volver al contenedor');}if(e?.scope?.kind==='inventory')return collection(id);switch(id){case'home':return home();case'attention':return attention();case'sources':return sources();case'governance':return governance();case'agents':return agents();case'knowledge':return knowledge();case'trace':return trace();case'compare':return compare();case'cycles':case'blueprints':case'tasks':return collection(id);case'issues':return issuesPage();case'ajustes':return ajustes();default:return id.startsWith('p:')?detailProject(e):detail(e)}}
/* Artifact content viewer — read-only live fetch per entity (T-2.3). */
function projectOf(e){return e?.scope?.project||(e?.id?.startsWith('p:')?e.raw.id:BASE)}
function projPath(e){return projectPath(S.projects,projectOf(e))+'/.arqux'}
function revokeRead(error){sessionRootsPromise=null;missingGeneration++;MISSING.clear();authDenied=true;sourceError=error==='401'?'Autenticación requerida':'Lectura no autorizada';connection='error';scopeEpoch++;DRILLING.clear();SCOPED=Object.create(null);scopedMeta.clear();VIRTUAL=Object.create(null);READ.clear();for(const k of Object.keys(PI))delete PI[k];for(const k of Object.keys(CI))delete CI[k];for(const k of Object.keys(BI))delete BI[k];for(const k of Object.keys(TI))delete TI[k];for(const k of Object.keys(KB))delete KB[k];for(const k of Object.keys(BD))delete BD[k];for(const k of Object.keys(CM))delete CM[k];REL_EV.clear();EV.clear();cancelSearch();closeDialog();rebuild();}
const READ=resourceStore(()=>renderSoft(),error=>{if(['401','403'].includes(error))revokeRead(error);});
const readError=(r,key)=>`<div class="notice" role="status">Lectura no disponible: ${esc(r.error)} <button class="button" data-retry="${esc(key)}">Reintentar</button></div>`;
function resource(key,load){return READ.get(key,load)}
function stamp(r){return `<p class="tiny muted">Leído: ${esc(r.at)} · fuente viva del recurso</p>`}
async function loadArtifact(e){
  if(e.id.startsWith('blp:')){
    const d=await apiCall(token,'blueprint_read',{bp_id:e.raw.id,cycle:e.scope.cycle,path:projPath(e)});
    if(d?.blueprint_id!==e.raw.id||d.cycle!==e.scope.cycle)throw Error('Identidad del contrato no confirmada');
    const content=typeof d.content==='string'?d.content:'';
    return facts({Proyecto:projectOf(e),ID:d.blueprint_id,Ciclo:d.cycle,Estado:d.status,Gobernador:d.governor,Ejecutor:d.executor,Prioridad:d.priority,Complejidad:d.complexity,Actualizado:d.updated_at})
      +(content?mdReaderSection('Contenido del BLP','Lector Markdown · documento completo, solo lectura.',md(content)):notice('Cuerpo contractual no suministrado por este contrato.',true))
      +`<details class="panel section"><summary class="small muted">Ver respuesta estructurada (raw)</summary>${raw(d)}</details>`;
  }
  return notice('Contenido documental no disponible para esta entidad.',true);
}
function entrySummary(v){const short=x=>{const t=x==null?'—':String(x);return t.length>120?t.slice(0,117)+'…':t};if(v==null)return '—';if(typeof v!=='object')return short(v);const out=Object.entries(v).filter(([,x])=>x==null||typeof x!=='object').slice(0,4).map(([k,x])=>k+': '+short(x)).join(' · ');return out?short(out.replace(/\s+/g,' ')):'—'}
function projectBrainPanel(e){
  if(!token)return notice('La definición central del proyecto requiere lectura viva autorizada.',true);
  const name=projectOf(e);
  if(name!=='ARQUX'&&scopedMeta.get(name)?.state!=='success')return notice('El detalle del proyecto no está cargado; cárgalo para leer su brain.',true)+`<button class="button" data-drill="${esc(name)}" data-then="${esc(e.id)}">Cargar proyecto</button>`;
  const path=projPath(e)+'/brain.cortex',mode=cur().contractViewMode==='cortex'?'cortex':'hcortex';
  const tools=modeToggle('contract-view-mode',mode);
  const title='Definición central · '+name;
  const subtitle=mode==='cortex'?'Fuente original CORTEX · brain.cortex sin interpretación':'Proyección del CORTEX · secciones colapsables · herramientas globales de lectura.';
  const key=mode==='cortex'?'brain:cortex:'+e.id:'brain:read:'+e.id;
  const load=mode==='cortex'
    ?async()=>requireText(await apiCall(token,'cortex_render',{path}),'content')
    :async()=>{const d=await apiCall(token,'cortex_read',{path,mode:'cortex'});if(!Array.isArray(d?.sections))throw Error('brain sin secciones');return d};
  const r=resource(key,load);
  if(r.state==='loading')return mdReaderSection(title,subtitle,notice(mode==='cortex'?'Leyendo CORTEX crudo…':'Proyectando el contrato…',true),tools);
  if(r.state==='error')return mdReaderSection(title,subtitle,readError(r,key),tools);
  if(mode==='cortex')return mdReaderSection(title,subtitle,`<pre class="raw md-source">${esc(typeof r.data?.raw==='string'?r.data.raw:r.data)}</pre>`,tools,filtersToggle(false,0));
  const canon=normalizeCortex({sections:r.data.sections||[],glossary:r.data.glossary||{},raw:r.data.raw||''});
  for(const sec of canon)sec.glossary=parseGlossary(r.data.raw||'');
  sha256Hex(r.data.raw||'').then(v=>{if(v)CONTRACT_SHA['brain:'+name]=v});
  const filtersOpen=cur().contractFiltersOpen===true;
  const body=contractBody({
    sections:canon,
    filters:{...(cur().contractFilter||{}),q:cur().contractQ||''},
    filtersOpen,
    open:cur().contractOpen||{},
    renderEntry:x=>entryCard(x,{idPrefix:'contract-entry',render:y=>`<div class="brainview contract-entry-body md-reader">${md(y.text)}</div>`}),
    footer:'<p class="tiny muted">Lectura de solo lectura del brain del proyecto. Cada cifra y cada entrada proviene del artefacto; no se infiere estado.</p>',
  });
  return mdReaderSection(title,subtitle,stamp(r)+body.html,tools+filtersToggle(filtersOpen,body.active));
}

function cortexContentPanel(e, opts={}){
  if(!token)return notice('La ficha de contenido requiere lectura viva autorizada.',true);
  const name=projectOf(e);
  if(name!=='ARQUX'&&scopedMeta.get(name)?.state!=='success')return notice('El detalle del proyecto no está cargado; cárgalo para leer este contenido.',true)+`<button class="button" data-drill="${esc(name)}" data-then="${esc(e.id)}">Cargar proyecto</button>`;
  const path=opts.path;
  const label=opts.label||e.name||e.id;
  const mode=cur().contractViewMode==='cortex'?'cortex':'hcortex';
  const tools=modeToggle('contract-view-mode',mode);
  const title=(opts.title||'Contenido')+' · '+label;
  const subtitle=mode==='cortex'
    ?'Fuente original CORTEX · sin interpretación'
    :'Proyección del CORTEX · secciones colapsables · herramientas globales de lectura.';
  const keyBase=opts.keyBase||'cortex';
  const key=mode==='cortex'?`${keyBase}:cortex:${e.id}`:`${keyBase}:read:${e.id}`;
  const load=mode==='cortex'
    ?async()=>requireText(await apiCall(token,'cortex_render',{path}),'content')
    :async()=>{const d=await apiCall(token,'cortex_read',{path,mode:'cortex'});if(!Array.isArray(d?.sections))throw Error('contenido CORTEX sin secciones');return d};
  const r=resource(key,load);
  if(r.state==='loading')return mdReaderSection(title,subtitle,notice(mode==='cortex'?'Leyendo CORTEX crudo…':'Proyectando el contrato…',true),tools);
  if(r.state==='error')return mdReaderSection(title,subtitle,readError(r,key),tools);
  if(mode==='cortex')return mdReaderSection(title,subtitle,`<pre class="raw md-source">${esc(typeof r.data?.raw==='string'?r.data.raw:r.data)}</pre>`,tools,filtersToggle(false,0));
  const canon=normalizeCortex({sections:r.data.sections||[],glossary:r.data.glossary||{},raw:r.data.raw||''});
  for(const sec of canon)sec.glossary=parseGlossary(r.data.raw||'');
  const filtersOpen=cur().contractFiltersOpen===true;
  const body=contractBody({
    sections:canon,
    filters:{...(cur().contractFilter||{}),q:cur().contractQ||''},
    filtersOpen,
    open:cur().contractOpen||{},
    renderEntry:x=>entryCard(x,{idPrefix:'contract-entry',render:y=>`<div class="brainview contract-entry-body md-reader">${md(y.text)}</div>`}),
    footer:`<p class="tiny muted">Lectura de solo lectura de ${esc(label)} · ${esc(name)}. Cada entrada proviene del artefacto; no se infiere estado.</p>`,
  });
  return mdReaderSection(title,subtitle,stamp(r)+body.html,tools+filtersToggle(filtersOpen,body.active));
}

function taskContentPanel(e){
  const taskId=e.raw?.id||e.name;
  const cycle=e.scope?.cycle;
  return cortexContentPanel(e,{
    path:projPath(e)+'/cycles/'+cycle+'/tasks/'+taskId+'.cortex',
    label:taskId,
    title:'Contenido de la tarea',
    keyBase:'task'
  });
}
function knowledgeHint(c){const total=c.AXM+c.KNW+c.LNG+c.LIM,hints=[];if(c.LNG>Math.max(c.KNW*LNG_ELEVATE_RATIO,LNG_ELEVATE_MIN))hints.push('Sugerencia: elevar lecciones a conocimiento');if(total>BRAIN_TOTAL_HINT)hints.push('Sugerencia: evaluar compresión del brain');return `${hints.length?hints.join(' · '):'Sin acción sugerida'} · ${fmt(total)} entradas (AXM ${fmt(c.AXM)} · KNW ${fmt(c.KNW)} · LNG ${fmt(c.LNG)} · LIM ${fmt(c.LIM)}) · heurística configurable`}
function knowledgeCard(p){const k=projectKnowledge(p.id);let inner,foot;if(k.state==='loading'){inner=donut([],'…');foot='Consultando el brain del proyecto…';}else if(k.error){inner=donut([],'—');foot='Brain no disponible: '+k.error;}else{const c=k.counts;const other=Number(c.OTHER||0);const segs=[{v:c.AXM,c:HPAL.pass,l:'Axiomas'},{v:c.KNW,c:HPAL.ready,l:'Conocimiento'},{v:c.LNG,c:HPAL.warn,l:'Lecciones'},{v:c.LIM,c:HPAL.open,l:'Límites'}];if(other>0)segs.push({v:other,c:'#94a3b8',l:'Otros sigilos'});inner=donut(segs,fmt(c.AXM+c.KNW+c.LNG+c.LIM+other));foot=knowledgeHint(c)+(other?` · ${fmt(other)} otros sigilos`:'');}return donutCard('Conocimiento',inner,foot,p.id==='ARQUX'?'knowledge':null)}
function cycleManifestPanel(e){const ind=cycleIndicators(e.scope.project,e.scope.cycle);if(ind&&ind.state==='loading')return notice('Consultando el manifiesto del ciclo…',true);if(ind&&ind.error)return notice('Manifiesto del ciclo no disponible: '+ind.error,true);const m=ind?.closing?.manifest||{},g=m.gates||{};const rows=m.present?facts({'Estado del manifiesto':m.status,'Fecha de cierre':m.closed_at,'Compuertas':m.gates_total?m.gates_passed+'/'+m.gates_total:'—','Sello':m.closed_at&&ind?.closing?.seal_sha256?String(ind.closing.seal_sha256).slice(0,10)+'…':'—'}):notice('El ciclo no declara manifiesto.',true);const gates=m.present&&m.gates_total?`<div class="gateitems">${Object.entries(g).map(([k,v])=>`<div class="gateitem ${v?'ok':'pend'}"><i></i><span>${esc(k.replace(/^aligns_with_/,'aligns with ').replace(/^has_/,'').replace(/_/g,' '))}</span><b>${v?'cumplida':'pendiente'}</b></div>`).join('')}</div>`:'';const man=cycleManifest(e.scope.project,e.scope.cycle||e.raw.id);const reader=man.state==='loading'?notice('Consultando el cuerpo MANIFEST.md…',true):man.error?notice('Cuerpo MANIFEST.md no disponible: '+man.error,true):man.present===false?notice('El ciclo no declara MANIFEST.md en esta lectura; el resumen de indicadores se conserva y no se afirma ausencia de contenido.',true):typeof man.content==='string'?(()=>{const fm=man.frontmatter||{};const head=facts({'Ciclo':fm.cycle_id,'Nombre':fm.name,'Proyecto':fm.project_ref,'Estado':fm.status,'Gobernador':fm.governor,'Creado':fm.created_at,'Actualizado':fm.updated_at,'Cierre':fm.closed_at||'—','Plantilla':fm._template_ref});return head+mdReaderSection('Contenido del manifiesto','Lector Markdown · documento completo, solo lectura.',md(man.body||man.content))})():notice('Cuerpo del manifiesto no suministrado.',true);return `<section class="panel section"><h2>Manifiesto del ciclo</h2><p class="small muted">Resumen desde indicators.cycle + cuerpo MANIFEST.md en solo lectura.</p>${rows}${gates}</section>`+reader}
function artifactView(e){if(!token)return notice('Vista de contenido requiere lectura viva autorizada.',true);if(e.id.startsWith('p:'))return projectBrainPanel(e);if(e.id.startsWith('cycle:'))return cycleManifestPanel(e);if(e.id.startsWith('task:'))return taskContentPanel(e);if(e.id.startsWith('skill:')){const skillName=e.raw?.name||e.name||e.id.slice(6);return cortexContentPanel(e,{path:projPath(e)+'/skills/'+skillName+'.cortex',label:skillName,title:'Contenido de skill',keyBase:'skill'})}
if(e.id.startsWith('content:')){const rawPath=e.id.slice(8);return cortexContentPanel(e,{path:rawPath,label:rawPath.split('/').pop()||rawPath,title:'Contenido',keyBase:'content'})}
if(e.scope?.project!=='ARQUX'&&e.scope?.project&&scopedMeta.get(e.scope.project)?.state!=='success')return scopeStatus(e.scope.project);const key='artifact:'+e.id,r=resource(key,()=>loadArtifact(e));return `<div class="panel section">${r.state==='loading'?notice('Consultando el artefacto…',true):r.state==='error'?readError(r,key):stamp(r)+r.data}</div>`;}

/* Issues browser — real rows via issue.list + per-issue body via issue.read (T-2.5). */
/* Página Incidencias (solo lectura): misma distribución maestro–detalle que
 * la ficha de Capacidades en Conocimiento — panel de lista a la izquierda
 * (bp-item + pill 'Seleccionada'), ficha lectora mdReaderSection a la derecha
 * (issueFicha: índice, zoom, Actualizar; cuerpo issue.read). */
function issuesPage(){const proj=cur().issueProject||BASE,selected=cur().selIssue||'';const issueStatus=cur().issueStatus||'all',issueSeverity=cur().issueSeverity||'all',issueMatch=i=>(issueStatus==='all'||i.status===issueStatus)&&(issueSeverity==='all'||i.severity===issueSeverity);let base=heading('Incidencias','Incidencias por proyecto','Consulta de solo lectura, con ámbito explícito.');const choose=`<label for="issueProject">Proyecto</label> <select id="issueProject">${S.projects.filter(p=>p.present!==false).map(p=>`<option value="${esc(p.id)}" ${p.id===proj?'selected':''}>${esc(p.name)}</option>`).join('')}</select> <label for="issueStatus">Estado</label><select id="issueStatus">${[['all','Todos'],['open','Abiertas'],['verified','Verificadas']].map(([v,l])=>`<option value="${v}" ${issueStatus===v?'selected':''}>${l}</option>`).join('')}</select>`;if(!token)return base+choose+notice('Lectura viva requerida.',true);const key='issues:'+proj,r=resource(key,async()=>requireArray(await apiCall(token,'issue_list',{path:projectPath(S.projects,proj)+'/.arqux'}),'issues'));let severity=r.state==='success'?` <label for="issueSeverity">Severidad</label><select id="issueSeverity"><option value="all">Todas</option>${[...new Set(r.data.map(i=>i.severity).filter(Boolean))].map(x=>`<option value="${esc(x)}" ${x===issueSeverity?'selected':''}>${esc(x)}</option>`).join('')}</select>`:'';let body=r.state==='loading'?notice('Consultando incidencias…',true):r.state==='error'?readError(r,key):(()=>{const visible=r.data.filter(issueMatch),selIssue=r.data.find(i=>i.id===selected);const issueList=visible.length?`<div class="bp-list knowledge-list">${visible.map(i=>{const active=i.id===selected;return `<button class="bp-item ${active?'active':''}" data-issue="${esc(i.id)}" aria-current="${active?'true':'false'}"><span class="bp-item-main"><b>${esc(i.id)}</b><span>${esc(i.title||i.handler||'—')}${i.date?' · '+esc(i.date):''}</span></span><span class="pill ${active?'ok':''}">${active?'Seleccionada':esc(i.severity||'issue')}</span></button>`}).join('')}</div>`:notice(r.data.length?'Ninguna incidencia coincide con los filtros activos.':'La lectura válida no devolvió incidencias para '+proj+' (vacío confirmado).',true);const detail=selIssue?issueFicha(proj,selIssue):notice('Seleccioná una incidencia para abrir su ficha.',true);return `<p class="tiny muted">Fuente: issue.list · issue.read · ${visible.length} visibles / ${r.data.length} registros devueltos · lectura ${esc(r.at)}</p>${selIssue&&!visible.some(i=>i.id===selIssue.id)?notice(`La incidencia ${esc(selIssue.id)} está abierta en el detalle pero no coincide con los filtros activos.`,true):''}<div class="grid columns knowledge-capabilities"><div>${panel('Incidencias',issueList)}</div><div>${detail}</div></div>`})();return base+`<div class="row section">${choose}${severity}</div><div class="grid metrics">${Object.entries(S.intervention.issues_open_by_project||{}).map(([p,n])=>`<button class="metric" data-issue-project="${esc(p)}"><div class="num">${fmt(n)}</div><div class="label">${esc(p)}</div><div class="note">Incidencias abiertas reportadas · consultar listado</div></button>`).join('')}</div>`+body;}

/* Lessons browser — real LNG entries via cortex.entry.list sigil=LNG (T-2.6). */

/* Agent sessions → timelog via corpus.list ∩ timelog/SES* → timelog.query (T-2.8). */

/* Copy-MCP bridge — exact stdio payload for the entity; never executes (T-2.9). */
function mcpCmd(e){if(!e)return null;try{const scope=e.scope;let req=null;if(e.id.startsWith('blp:'))req={handler:'blueprint.read',args:{path:projPath(e),bp_id:e.raw.id,cycle:scope.cycle}};else if(e.id.startsWith('p:'))req={handler:'project.status',args:{path:projPath(e)}};else if(e.id.startsWith('identity:'))req={intent:'inspeccionar identidad; validar ámbito de workspace y contrato antes de ejecutar',identity:e.id.slice(9)};else if(e.id.startsWith('content:'))req={intent:'inspeccionar archivo autorizado; validar contrato antes de ejecutar',path:e.id.slice(8)};else if(e.id.startsWith('task:'))req={handler:'task.read',args:{path:projPath(e)+'/cycles/'+scope?.cycle,task_id:e.raw.id,format:'hcortex'}};
else if(e.id.startsWith('cycle:'))req={intent:'inspeccionar ciclo exacto; validar contrato del handler antes de ejecutar',project:projectOf(e),cycle:scope?.cycle};return req?JSON.stringify(req,null,2):null;}catch{return null;}}

function copyMcp(e){
  let cmd;try{cmd=mcpCmd(e)}catch{toast('Referencia no disponible para este ámbito');return}if(!cmd)return;
  const done=()=>toast('Referencia de lectura copiada · validar contrato antes de ejecutar');
  if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(cmd).then(done).catch(()=>{if(fallbackCopy(cmd))done()})}else{if(fallbackCopy(cmd))done()}
}
function fallbackCopy(t){const ta=document.createElement('textarea');ta.value=t;ta.setAttribute('aria-label','Referencia para copiar manualmente');document.body.appendChild(ta);ta.select();let ok=false;try{ok=document.execCommand('copy')}catch{}if(ok)ta.remove();else{ta.className='manual-copy';ta.addEventListener('blur',()=>ta.remove(),{once:true});toast('No se pudo copiar automáticamente; selecciona y copia el texto.')}return ok;}
function renderInspector(){let el=$('inspector');if(!UI.preview||!E.has(UI.preview)){el.hidden=true;return}let e=E.get(UI.preview);el.hidden=false;el.innerHTML=`<div class="between"><span class="eyebrow">Vista rápida</span><button class="iconbtn" data-act="close-preview" aria-label="Cerrar vista rápida">×</button></div><h2>${esc(e.name)}</h2><p class="small muted">${esc(e.sub||e.source||'')}</p><div class="row" style="margin:12px 0">${btn(e.id,'Abrir','button primary')}<button class="button" data-new="${esc(e.id)}">Nueva pestaña +</button></div>${e.raw?facts(Object.fromEntries(Object.entries(e.raw).filter(([k,v])=>typeof v!=='object'||v===null))):''}<hr><div class="eyebrow">Ruta</div><div class="stack" style="margin-top:8px">${chain(e.id).map(x=>btn(x.id,esc(x.name),'link')).join('')}</div><hr><div class="eyebrow">Fuente</div><p class="small muted">${esc(e.source||sourceLabel())} · ${esc(e.scope?.project&&e.scope.project!=='ARQUX'?(scopedMeta.get(e.scope.project)?.at||'Lectura no fechada')+' · '+(scopedMeta.get(e.scope.project)?.state||'desconocido'):S.generated_at)}</p>${e.raw?`<details style="margin-top:10px"><summary>Ver registro original</summary>${raw(e.raw)}</details>`:''}`}
let dialogOrigin=null;function openDialog(kind){if(authDenied)return;dialogOrigin=document.activeElement;UI.dialog=kind;$('overlay').hidden=false;document.querySelector('.app').inert=true;const eb=$('dialogEyebrow'),dsub=$('dialogSub');
if(kind==='search'){if(eb)eb.textContent='Búsqueda';$('dialogTitle').textContent='Buscar en el alcance actual';const sc=searchScope(entity(),S.projects);if(dsub)dsub.textContent='Entidades cargadas y documentos de '+sc.project+(sc.path?' ('+sc.path+')':'');}
else{if(eb)eb.textContent='Ayuda';$('dialogTitle').textContent='Atajos y navegación';if(dsub)dsub.textContent='Teclado, pestañas y vista rápida.';}$('searchSlot').innerHTML=kind==='search'?'<input type="search" id="globalQ" placeholder="Proyecto, ciclo, BLP, tarea…" aria-label="Buscar globalmente" style="margin-top:9px">':'';if(kind==='search'){searchResults('');$('globalQ').focus()}else {$('overlay').querySelector('button').focus();$('results').innerHTML='<div class="panel"><p><kbd>Ctrl K</kbd> Búsqueda global</p><p><kbd>Alt ←</kbd> / <kbd>Alt →</kbd> Historial de pestaña</p><p><kbd>Ctrl + clic</kbd> Abre entidad en otra pestaña</p><p><kbd>Esc</kbd> Cierra diálogo o inspector</p><p style="margin-top:12px" class="muted">Favoritos y pestañas se mantienen durante esta sesión. Lectura local autenticada cuando está disponible; sin persistencia ni mutaciones.</p></div>'}}
let searchGeneration=0,searchTimer=null,searchAbort=null;function cancelSearch(){searchGeneration++;clearTimeout(searchTimer);searchAbort?.abort();searchAbort=null;}
function searchResults(q){
  cancelSearch();
  const request=searchGeneration,scope=searchScope(entity(),S.projects),loaded=[...E.values()];
  const list=q.trim()?loaded.filter(e=>(e.id+' '+e.name+' '+e.sub).toLowerCase().includes(q.toLowerCase())).slice(0,35):[...new Set([...UI.favorites,...UI.recent,'projects','sources','compare'])].map(id=>E.get(id)).filter(Boolean);
  const ent=list.map(e=>`<button class="result" data-go="${esc(e.id)}">${icon(e.type)}<div><b>${esc(e.name)}</b><div class="tiny muted">${esc([e.scope?.project,e.scope?.cycle,e.sub||chain(e.id).map(x=>x.name).join(' / ')].filter(Boolean).join(' · '))}</div></div><span class="type">${esc(e.scope?.kind||({check:'Tarea',file:'Documento',folder:'Proyecto',clock:'Ciclo / sesión',alert:'Alerta'}[e.type]||e.type))}</span></button>`).join('');
  const scopeText=`${q.trim()?list.length+' coincidencias de '+loaded.length+' entidades cargadas':loaded.length+' entidades cargadas'} · documentos de ${esc(scope.project)}${scope.path?' ('+esc(scope.path)+')':''}${token?'':' · documental no disponible en lectura congelada'}`+' · Los documentos son archivos del corpus del proyecto.';
  $('results').innerHTML=`<p class="tiny muted" id="searchScope">Alcance: ${scopeText}</p>${ent||`<div class="empty">${q.trim()?'Sin coincidencias de entidad':'Escribe para buscar en el alcance indicado'}</div>`}<p class="tiny muted" id="searchDocStatus" role="status"></p>`;
  if(q.trim()&&token&&!authDenied&&scope.path){searchTimer=setTimeout(()=>{
    if(!searchIsCurrent(request,searchGeneration,UI.dialog,q,$('globalQ')?.value))return;
    searchAbort=new AbortController();const status=$('searchDocStatus');if(status)status.textContent='Buscando documentos…';
    apiCall(token,'cortex_corpus_query',{pattern:q.trim(),path:scope.path},(u,o)=>fetch(u,{...o,signal:AbortSignal.any([o.signal,searchAbort.signal])})).then(d=>{
      if(!searchIsCurrent(request,searchGeneration,UI.dialog,q,$('globalQ')?.value))return;
      const {hits,total,partial}=corpusHits(requireArray(d,'matches'),scope.path);
      const st=$('searchDocStatus');if(st)st.textContent=`Documentos: ${total===0?'sin coincidencias':total+' coincidencias'} en ${scope.project}${partial?' · mostrando '+hits.length:''}`;
      if(hits.length)$('results').insertAdjacentHTML('beforeend','<div class="navlabel" style="margin:9px 4px 3px">Archivos del corpus (por ruta)</div>'+hits.map(f=>`<button class="result" data-corpus="${esc(scope.path+'/'+f)}">${icon('file')}<div><b>${esc(f.split('/').pop())}</b><div class="tiny muted">${esc(scope.path+'/'+f)}</div></div><span class="type">archivo</span></button>`).join(''));
    }).catch(e=>{
      if(!searchIsCurrent(request,searchGeneration,UI.dialog,q,$('globalQ')?.value))return;
      const st=$('searchDocStatus');if(st)st.textContent=`Búsqueda documental no disponible (${String(e?.message||e)}); se conservan ${list.length} coincidencias locales.`;
    });
  },300);}
}
function closeDialog(){cancelSearch();if(!UI.dialog)return;UI.dialog=null;$('overlay').hidden=true;document.querySelector('.app').inert=false;dialogOrigin?.focus();dialogOrigin=null}function toast(t){$('toast').textContent=t;$('toast').hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>$('toast').hidden=true,2000)}
document.addEventListener('click',ev=>{const pumlBtn=ev.target.closest('[data-puml-act]');if(pumlBtn){ev.preventDefault();const node=document.getElementById(pumlBtn.dataset.pumlTarget)||pumlBtn.closest('.md-puml');handlePumlAction(pumlBtn.dataset.pumlAct,node);return;}const tocA=ev.target.closest('a[data-toc-id]');if(tocA){ev.preventDefault();const id=tocA.dataset.tocId,el=document.getElementById(id);if(el){const sec=el.closest('[data-contract-section]'),body=el.closest('.contract-section-body');if(sec&&body&&body.hidden){cur().contractOpen={[sec.dataset.contractSection]:true};render();requestAnimationFrame(()=>{document.getElementById(id)?.scrollIntoView({block:'start',behavior:'smooth'});const b=document.querySelector(`[data-contract-sec="${CSS.escape(sec.dataset.contractSection)}"]`);if(b)b.focus({preventScroll:true});});return}el.scrollIntoView({block:'start',behavior:'smooth'});document.querySelectorAll('.md-toc-item.active').forEach(x=>x.classList.remove('active'));tocA.classList.add('active');}return;}if(ev.target.closest('input,select,textarea,summary'))return;let b=ev.target.closest('button,[data-go],[data-issue],[data-sesref]');if(!b)return;let d=b.dataset;if(d.filterGo){go(d.filterGo);cur().filter=d.status||'all';render();return}if(d.zoom){const w=b.closest('[data-chart]');if(w){let zhtml='';if(w.dataset.chartSpec){try{const holder=document.createElement('div');d3Adapter.renderForZoom(holder,JSON.parse(decodeURIComponent(w.dataset.chartSpec)));zhtml=holder.innerHTML}catch{}}if(!zhtml){const c=w.cloneNode(true);c.querySelectorAll('.zoombtn').forEach(x=>x.remove());const hd=[...c.querySelectorAll('h2,h3')].find(x=>(x.textContent||'').trim()===d.zoom);if(hd){const pb=hd.closest('button');if(pb&&pb.textContent.trim()===d.zoom)pb.remove();else hd.remove()}zhtml=c.innerHTML}const pageTitle=$('inner').querySelector('h1')?.textContent?.trim()||'Vista actual';const sc=entity()?.scope;const where=sc?.project?sc.project+(sc.cycle?' / '+sc.cycle:''):(cur().id==='home'?'Workspace':'');openZoom(d.zoom,zhtml,'Desde '+pageTitle+(where?' · '+where:'')+' · escala ampliada')}return}if(d.relToggle){UI.relExpanded=UI.relExpanded||new Set();UI.relExpanded.has(d.relToggle)?UI.relExpanded.delete(d.relToggle):UI.relExpanded.add(d.relToggle);render();return}if(d.brainMode){cur().brainMode=d.brainMode;render();return}if(d.brainFilter){const f={...(cur().brainFilter||{})};f[d.brainFilter]=!f[d.brainFilter];cur().brainFilter=f;render();return}if(d.brainClear){cur().brainFilter={};cur().brainQ='';render();return}if(d.brainExpand){cur().brainExpanded={...(cur().brainExpanded||{}),[d.brainExpand]:true};render();return}if(d.brainJump){const t=document.getElementById('brain-sec-'+d.brainJump);if(t)t.scrollIntoView({block:'start'});return}if(d.cyclePick){cur().selCycle=d.cyclePick;render();return}if(d.bpTask){openBlueprintItem('task',d.bpTask);return}if(d.bpAc){openBlueprintItem('ac',d.bpAc);return}if(d.evId){openEvidenceEvent(d.evId);return}if(d.go){closeDialog();go(d.go,ev.ctrlKey||ev.metaKey);return}if(d.new){go(d.new,true);return}if(d.expand){UI.openBlocks=UI.openBlocks||new Set();UI.openBlocks.has(d.expand)?UI.openBlocks.delete(d.expand):UI.openBlocks.add(d.expand);render();return}if(d.dismiss){UI.dismissed=UI.dismissed||new Set();UI.dismissed.has(d.dismiss)?UI.dismissed.delete(d.dismiss):UI.dismissed.add(d.dismiss);render();toast('Visibilidad local actualizada; el estado reportado no cambia');return}if(d.srcview){closeDialog();go(d.srcview);cur().sourceOpen=true;render(true);return}if(d.focus){closeDialog();go(d.focus);return}if(d.evidenceRead){readEvidence('event:'+d.evidenceRead);return}if(d.corpus){const path=d.corpus;const veid='content:'+path;if(!E.has(veid)){VIRTUAL[veid]={name:path.split('/').pop(),type:'file',parent:'sources',raw:{path},source:'corpus.query',sub:path};add(veid,VIRTUAL[veid].name,VIRTUAL[veid].type,VIRTUAL[veid].parent,VIRTUAL[veid].raw,VIRTUAL[veid].source,VIRTUAL[veid].sub)}closeDialog();go(veid);cur().view='content';render(true);return}
if(d.retry){READ.retry(d.retry);render();return}if(d.vaultInit){initVault(entity());return}if(d.credNew){cur().credForm='new';cur().credEditName=null;cur().credEditKind=null;cur().credKind='token';cur().credError='';cur().credConfirm=null;cur().selCred=null;render();return}if(d.credEdit){cur().credForm='edit';cur().credEditName=cur().selCred;cur().credEditKind=d.credEditKind||'token';cur().credError='';cur().credConfirm=null;render();return}if(d.credRotate){cur().credForm='rotate';cur().credEditName=cur().selCred;cur().credEditKind=d.credRotateKind||'token';cur().credError='';cur().credConfirm=null;render();return}if(d.credCancel){cur().credForm=null;cur().credEditName=null;cur().credEditKind=null;cur().credKind=null;cur().credError='';render();return}if(d.credSave){saveCredential(entity());return}if(d.credDelete){deleteCredential(entity(),d.credDelete);return}if(d.credDeleteConfirm){deleteCredential(entity(),d.credDeleteConfirm);return}if(d.credCancelDelete){cur().credConfirm=null;render();return}if(d.cred){cur().selCred=d.cred;cur().credForm=null;cur().credEditName=null;cur().credConfirm=null;cur().credError='';render();return}if(d.retryIdentity){IDV.delete(d.retryIdentity);render();return}if(d.issueProject){cur().issueProject=d.issueProject;cur().issueStatus='open';cur().issueSeverity='all';cur().selIssue=null;render();return}if(d.issue){cur().selIssue=d.issue;render();return}if(d.tracetab){cur().traceTab=d.tracetab;render();return}if(d.traceIssue){cur().traceIssue=d.traceIssue;render();return}if(d.traceEvent){cur().traceEvent=d.traceEvent;render();return}
if(d.checkMissing){checkMissing();return}if(d.mcp){copyMcp(E.get(d.mcp));return}if(d.sesref){openSession(d.sesproject,d.sesref);return}if(d.drill){drill(d.drill,d.then);return}if(d.issuego){go('issues');cur().issueProject=d.issuego;render();return}if(d.preview){UI.preview=d.preview;cur().preview=d.preview;renderInspector();return}if(d.view){cur().view=d.view;render();$('content').scrollTop=0;return}if(d.knowtab){cur().knowledgeTab=d.knowtab;cur().knowledgeSel=null;cur().knowledgeFilter={};cur().knowledgeQ='';render();return}if(d.knowsel){cur().knowledgeSel=d.knowsel;render();return}if(d.knowmore){cur().knowledgeLimit=(Number(cur().knowledgeLimit)||60)+60;render();return}if(d.knowcap){cur().knowledgeCapSel=d.knowcap;render();return}if(d.contractSec){const wasOpen=!!(cur().contractOpen||{})[d.contractSec];const next={};if(!wasOpen)next[d.contractSec]=true;cur().contractOpen=next;const scrollTop=$('content')?.scrollTop||0;render();const c=$('content');if(c)c.scrollTop=scrollTop;requestAnimationFrame(()=>{const btn=document.querySelector(`[data-contract-sec="${CSS.escape(d.contractSec)}"]`);if(btn){btn.focus({preventScroll:true});const sec=btn.closest('[data-contract-section]');if(sec&&!wasOpen){const r=sec.getBoundingClientRect(),cr=c?.getBoundingClientRect();if(c&&cr&&(r.top<cr.top||r.bottom>cr.bottom))sec.scrollIntoView({block:'nearest'})}}});return}if(d.contractReset){cur().contractFilter={};cur().contractQ='';render();return}if(d.contractMode){cur().knowledgeCapMode=d.contractMode;render();return}if(d.contractViewMode){cur().contractViewMode=d.contractViewMode;render();return}if(d.idmode){cur().identityMode=d.idmode;render();return}if(d.idreset){cur().identityFilter={};cur().identityQ='';render();return}if(d.idsec){cur().identityOpen={...(cur().identityOpen||{}),[d.idsec]:!(cur().identityOpen||{})[d.idsec]};render();return}if(d.idedit){cur().identityEdit=d.idedit;cur().identityEditError='';render();return}if(d.ideditcancel){cur().identityEdit=null;cur().identityEditError='';render();return}if(d.ideditsave){applyIdentityEdit(d.ideditsave);return}if(d.tab){UI.active=Number(d.tab);save();UI.preview=cur().preview||null;render(true);announce('Pestaña '+(E.get(tab().stack[tab().pos].id)?.name||UI.active));return}if(d.closeTab){let id=Number(d.closeTab),i=UI.tabs.findIndex(t=>t.id===id);if(UI.tabs.length===1)return;save();UI.tabs.splice(i,1);if(UI.active===id)UI.active=UI.tabs[Math.max(0,i-1)].id;UI.preview=null;render(true);return}if(d.favorite){let i=d.favorite;UI.favorites=UI.favorites.includes(i)?UI.favorites.filter(x=>x!==i):[...UI.favorites,i];render();toast('Favoritos actualizados');return}if(d.prefPalette){setPref('palette',d.prefPalette);return}if(d.prefSeg){setPref(d.prefSeg,d.prefSeg==='scale'?Number(d.val):d.val);return}switch(d.act){case'close-zoom':closeZoom();break;case'md-toc':{const lay=document.querySelector('.md-layout.has-toc');if(lay){lay.classList.toggle('toc-collapsed');const on=!lay.classList.contains('toc-collapsed');const b=document.querySelector('[data-act="md-toc"]');if(b)b.setAttribute('aria-pressed',on?'true':'false');}}break;case'md-zoom-in':MD_ZOOM=Math.min(200,MD_ZOOM+10);applyMdZoom();break;case'md-zoom-out':MD_ZOOM=Math.max(70,MD_ZOOM-10);applyMdZoom();break;case'md-zoom-reset':MD_ZOOM=100;applyMdZoom();break;case'contract-filters-toggle':{const p=document.getElementById('contractFilters'),b=document.querySelector('[data-act="contract-filters-toggle"]');if(p){const open=p.hidden;p.hidden=!open;if(b){b.setAttribute('aria-expanded',String(open));b.classList.toggle('active',open)}cur().contractFiltersOpen=open;if(open)p.querySelector('select,input')?.focus()}break}case'md-refresh':refreshMarkdown();break;case'reset-prefs':resetPrefs();break;case'prev-page':cur().page=Math.max(0,(cur().page||0)-1);render();break;case'next-page':cur().page=(cur().page||0)+1;render();break;case'trace-prev':cur().tracePage=Math.max(0,(cur().tracePage||0)-1);render();break;case'trace-next':cur().tracePage=(cur().tracePage||0)+1;render();break;case'show-hidden':UI.showHidden=!UI.showHidden;render();break;case'back':move(-1);break;case'forward':move(1);break;case'up':up();break;case'new-tab':go('home',true);break;case'search':openDialog('search');break;case'help':openDialog('help');break;case'close-dialog':closeDialog();break;case'close-preview':UI.preview=null;cur().preview=null;renderInspector();break;case'toggle-source':cur().sourceOpen=!cur().sourceOpen;render();break;case'toggle-brain-mode':cur().brainMode=cur().brainMode==='cortex'?'hcortex':'cortex';render();break;case'refresh':refreshAll();break;case'theme':setPref('theme',document.body.classList.contains('dark')?'light':'dark',false);break;case'focus':document.body.classList.toggle('focus');break;case'menu':$('sidebar').classList.toggle('open');break}});
document.addEventListener('input',ev=>{if(ev.target.id==='globalQ')searchResults(ev.target.value);if(ev.target.id==='filterQ'){let pos=ev.target.selectionStart;cur().q=ev.target.value;cur().page=0;cur().tracePage=0;render();$('filterQ').focus();$('filterQ').setSelectionRange(pos,pos)}if(ev.target.id==='brainQ'){let pos=ev.target.selectionStart;cur().brainQ=ev.target.value;render();const el=$('brainQ');if(el){el.focus();el.setSelectionRange(pos,pos)}}if(ev.target.id==='knowledgeQ'){let pos=ev.target.selectionStart;cur().knowledgeQ=ev.target.value;render();const el=$('knowledgeQ');if(el){el.focus();el.setSelectionRange(pos,pos)}}if(ev.target.id==='contractQ'){let pos=ev.target.selectionStart;cur().contractQ=ev.target.value;render();const el=$('contractQ');if(el){el.focus();el.setSelectionRange(pos,pos)}}if(ev.target.id==='credQ'){let pos=ev.target.selectionStart;cur().credQ=ev.target.value;render();const el=$('credQ');if(el){el.focus();el.setSelectionRange(pos,pos)}}if(ev.target.id==='identityQ'){let pos=ev.target.selectionStart;cur().identityQ=ev.target.value;render();const el=$('identityQ');if(el){el.focus();el.setSelectionRange(pos,pos)}}if(ev.target.id==='identityConfirm'){const b=$('identitySave');if(b)b.disabled=!ev.target.checked}if(ev.target.dataset?.pref){UI.prefs[ev.target.dataset.pref]=ev.target.value;applyPrefs()}});document.addEventListener('change',ev=>{if(ev.target.dataset?.credFilter){cur().credFilter=ev.target.value;cur().selCred=null;render();return}if(ev.target.dataset?.credKind){cur().credKind=ev.target.value;cur().credError='';render();return}if(ev.target.dataset?.cycleSelect){cur().selCycle=ev.target.value;render();return}if(ev.target.dataset?.contractFilter){cur().contractFilter={...(cur().contractFilter||{}),[ev.target.dataset.contractFilter]:ev.target.value};render();return}if(ev.target.dataset?.knowfilter){cur().knowledgeFilter={...(cur().knowledgeFilter||{}),[ev.target.dataset.knowfilter]:ev.target.value};render();return}if(ev.target.dataset?.idfilter){cur().identityFilter={...(cur().identityFilter||{}),[ev.target.dataset.idfilter]:ev.target.value};render();return}if(ev.target.dataset?.pref){UI.prefs[ev.target.dataset.pref]=ev.target.value;applyPrefs();render();return}if(ev.target.id==='issueSeverity'){cur().issueSeverity=ev.target.value;cur().selIssue=null;render()}if(ev.target.id==='issueStatus'){cur().issueStatus=ev.target.value;cur().selIssue=null;render()}if(ev.target.id==='issueProject'){cur().issueProject=ev.target.value;cur().issueSeverity='all';cur().selIssue=null;render()}if(ev.target.id==='filterState'){cur().filter=ev.target.value;cur().page=0;cur().tracePage=0;render()}if(ev.target.id==='subprojSel'&&ev.target.value){go(pid(ev.target.value));return}if(/^cmp[01]$/.test(ev.target.id)){cur().compare=cur().compare||[...UI.compare];cur().compare[Number(ev.target.id.slice(-1))]=ev.target.value;render()}});document.addEventListener('keydown',ev=>{const row=ev.target.closest?.('[data-go]');if(row&&row.matches('div,tr,span')&&!ev.target.matches('button,a,input,select,textarea')&&(ev.key==='Enter'||ev.key===' ')){ev.preventDefault();go(row.dataset.go);return}const sesrow=ev.target.closest?.('[data-sesref]');if(sesrow&&(ev.key==='Enter'||ev.key===' ')){ev.preventDefault();openSession(sesrow.dataset.sesproject,sesrow.dataset.sesref);return}if((ev.ctrlKey||ev.metaKey)&&ev.key.toLowerCase()==='k'){ev.preventDefault();openDialog('search')}if(ev.key==='Escape'){if(!$('zoomback').hidden)closeZoom();else if(UI.dialog)closeDialog();else{UI.preview=null;renderInspector()}}if(ev.altKey&&['ArrowLeft','ArrowRight'].includes(ev.key)){ev.preventDefault();move(ev.key==='ArrowLeft'?-1:1)}if(ev.altKey&&ev.key==='ArrowUp'){ev.preventDefault();up()}if(UI.dialog==='search'&&['ArrowDown','ArrowUp'].includes(ev.key)){let items=[...$('results').querySelectorAll('button')];if(items.length){ev.preventDefault();let i=items.indexOf(document.activeElement);items[Math.max(0,Math.min(items.length-1,i+(ev.key==='ArrowDown'?1:-1)))].focus()}}if(UI.dialog==='search'&&ev.target.id==='globalQ'&&ev.key==='Enter'){let b=$('results').querySelector('button');if(b&&$('results').querySelectorAll('button').length===1)b.click();else if(b)b.focus()}if(UI.dialog&&ev.key==='Tab'){let nodes=[...$('overlay').querySelectorAll('button,input')],first=nodes[0],last=nodes.at(-1);if(ev.shiftKey&&document.activeElement===first){ev.preventDefault();last.focus()}else if(!ev.shiftKey&&document.activeElement===last){ev.preventDefault();first.focus()}}});$('overlay').addEventListener('click',e=>{if(e.target===$('overlay'))closeDialog()});$('zoomback').addEventListener('click',e=>{if(e.target===$('zoomback'))closeZoom()});window.addEventListener('popstate',ev=>{const st=ev.state,t=UI.tabs.find(x=>x.id===st?.tab);if(t&&Number.isInteger(st.pos)&&t.stack[st.pos]){save();UI.active=t.id;t.pos=st.pos;UI.preview=null;render(true);focusHeading();}});
window.addEventListener('focus',()=>{checkRevision()});
document.addEventListener('visibilitychange',()=>{if(!document.hidden)checkRevision()});
setInterval(checkRevision,8000);let initialHash='';try{initialHash=decodeURIComponent(location.hash.slice(1));const issueLink=parseIssueLink(location.hash,location.search);if(issueLink){tab().stack[0]=newState('issues');cur().issueProject=issueLink.scope;cur().selIssue=issueLink.id}else if(initialHash==='projects'){tab().stack[0]=newState('home');tab().stack[0].view='projects'}else if(E.has(initialHash))tab().stack[0]=newState(initialHash)}catch{}render(true);
async function checkRevision(){
  if(!token||pending||authDenied)return;
  try{
    const d=await apiCall(token,'rev',{});
    const rev=d?.rev;
    if(!rev)return;
    if(REV===null){REV=rev;return}
    if(rev!==REV){REV=rev;toast('Cambios detectados; actualizando…');refreshLive(true)}
  }catch{}
}
function scheduleAuto(){if(autoTimer){clearInterval(autoTimer);autoTimer=null}if(autoMs>0&&token)autoTimer=setInterval(()=>{if(!pending)refreshLive(true)},autoMs)}
function scopeStatus(name){const r=scopedMeta.get(name);if(r?.state==='success')return `<div class="scope-line"><span class="tiny muted">Detalle leído ${esc(r.at)} (hora local) · incluye el proyecto actual</span><button class="iconbtn scope-refresh" data-act="refresh" aria-label="Actualizar datos" title="Actualizar datos (workspace y este proyecto)">↻</button></div>`;return `<div class="section">${notice(r?.state==='loading'?'Consultando detalle del proyecto…':r?.state==='error'?'Detalle no disponible: '+r.error+(r.at?' · última lectura anterior '+r.at+' (hora local)':''):r?.state==='stale'?'Detalle anterior; revalidación requerida. Última lectura: '+(r.at||'desconocida'):'Detalle individual pendiente de carga — se consulta al primer acceso.')}<button class="button" data-drill="${esc(name)}" ${!token||r?.state==='loading'?'disabled':''}>Cargar / reintentar detalle</button></div>`}
function currentProjectName(){const e=entity();if(!e)return null;if(e.id.startsWith('p:'))return e.raw?.id||e.id.slice(2);return e.scope?.project||null}
async function refreshAll(){if(pending)return;const name=currentProjectName();await refreshLive();if(name&&SCOPED[name])await drill(name)}
async function checkMissing(){if(pending)return;const owner=tab(),st=cur(),id=String(st.id||''),project=st.project||S.projects.map(p=>p.id).sort((a,b)=>b.length-a.length).find(p=>id.startsWith('blp:'+p+'/'));if(!project||!id.startsWith('blp:'+project+'/')){MISSING.set(id,{state:'error'});renderSoft();return;}const parts=id.slice(('blp:'+project+'/').length).split('/');if(parts.length!==2||!/^CYCLE-\d+$/.test(parts[0])||!/^BLP-\d+$/.test(parts[1]))return;const g=scopeEpoch,mg=missingGeneration;MISSING.set(id,{state:'loading'});renderSoft();try{const rel=projectPath(S.projects,project),data=await apiCall(token,'blueprint_read',{path:rel,cycle:parts[0],bp_id:parts[1]});if(g!==scopeEpoch||mg!==missingGeneration)return;const absent=data.absence_confirmed===true&&data.cycle===parts[0]&&data.blueprint_id===parts[1]&&data.project_scope===rel;MISSING.set(id,{state:absent?'absent':'indeterminate',at:new Date().toLocaleTimeString()});}catch(e){if(g!==scopeEpoch||mg!==missingGeneration)return;if(['401','403'].includes(e.message)){revokeRead(e.message);render(true);return;}MISSING.set(id,{state:'error'});}finally{if(g===scopeEpoch&&mg===missingGeneration&&tab()===owner&&cur()===st)renderSoft();}}
function invalidateProjectCaches(name){delete KB[name];delete PI[name];READ.retry('secrets:'+name);READ.retry('secrets-verify:'+name);READ.retry('sessions:'+name);READ.retry('sessions:__workspace__');for(const map of [CI,BI,TI,CM])for(const k of Object.keys(map))if(k.startsWith(name+'/'))delete map[k];for(const k of Object.keys(BD))if(k.startsWith(name+'/'))delete BD[k]}
async function drill(name,then){if(!token||DRILLING.has(name))return;const owner=tab(),origin=cur(),revision=navigationRevision;const g=scopeEpoch;DRILLING.set(name,g);try{let rel=projectPath(S.projects,name),d=validateDrill(await readDrill(token,rel),rel,name);if(g!==scopeEpoch)return;invalidateProjectCaches(name);SCOPED[name]=d;scopedMeta.set(name,{state:'success',at:new Date().toISOString()});rebuild();if(then&&E.has(then)&&mayNavigateAfterRead(owner,origin,tab(),cur(),revision,navigationRevision))go(then);renderSoft();}catch(e){if(g!==scopeEpoch)return;if(['401','403'].includes(e.message)){revokeRead(e.message);render();return;}scopedMeta.set(name,{...scopedMeta.get(name),state:'error',error:String(e.message||e)});renderSoft();}finally{if(g===scopeEpoch)DRILLING.delete(name)}}
function projectIndicators(name){const rec=PI[name];if(rec)return rec;if(!token){PI[name]={error:'sin lectura viva'};return PI[name]}PI[name]={state:'loading'};const p=S.projects.find(x=>x.id===name);const rel=p?.relpath||(p?.parent?p.parent+'/'+name:name);const g=scopeEpoch;(async()=>{try{PI[name]=await apiCall(token,'indicators_project',{path:rel})}catch(e){PI[name]={error:String(e?.message||e)}}finally{if(g===scopeEpoch)renderSoft()}})();return PI[name]}
// T-008: cycle level — indicators.cycle; explicit cycle id (ambiguous default
// is resolved server-side, the portal always knows its own cycle).
function cycleIndicators(project,cycleId){const key=project+'/'+cycleId,rec=CI[key];if(rec)return rec;if(!token){CI[key]={error:'sin lectura viva'};return CI[key]}CI[key]={state:'loading'};const p=S.projects.find(x=>x.id===project);const rel=p?.relpath||(p?.parent?p.parent+'/'+project:project);const g=scopeEpoch;(async()=>{try{CI[key]=await apiCall(token,'indicators_cycle',{path:rel,cycle:cycleId})}catch(e){CI[key]={error:String(e?.message||e)}}finally{if(g===scopeEpoch)renderSoft()}})();return CI[key]}
// Cuerpo MANIFEST.md del ciclo — lectura viva autorizada, solo lectura.
function cycleManifest(project,cycleId){const key=project+'/'+cycleId,rec=CM[key];if(rec)return rec;if(!token){CM[key]={error:'sin lectura viva'};return CM[key]}CM[key]={state:'loading'};const p=S.projects.find(x=>x.id===project);const rel=p?.relpath||(p?.parent?p.parent+'/'+project:project);const g=scopeEpoch;(async()=>{try{CM[key]=await apiCall(token,'cycle_manifest',{path:rel,cycle:cycleId})}catch(e){CM[key]={error:String(e?.message||e)}}finally{if(g===scopeEpoch)renderSoft()}})();return CM[key]}
// Lector Markdown reutilizable (BLP y MANIFEST): índice, zoom y documento completo.
function mdReaderSection(title,subtitle,body,tools='',mode=''){const toc=[];const re=/<h([1-3]) id="([^"]+)"[^>]*>(.*?)<\/h\1>/g;let m;while((m=re.exec(body))){toc.push({level:Number(m[1]),id:m[2],text:String(m[3]).replace(/<[^>]+>/g,'').replace(/&amp;/g,'&').replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&quot;/g,'"')});}const tocHtml=toc.length?`<details class="md-toc" open><summary class="md-toc-head"><b>Índice</b><span class="tiny muted">${toc.length} secciones</span></summary><div class="md-toc-body">${toc.map(t=>`<a class="md-toc-item lv${t.level}" href="#${esc(t.id)}" data-toc-id="${esc(t.id)}">${esc(t.text)}</a>`).join('')}</div></details>`:'';return `<section class="panel section md-panel"><div class="sectionhead"><div><h3>${esc(title)}</h3><p class="small muted">${esc(subtitle)}</p></div><div class="row md-tools"><span class="md-mode">${mode}</span><button type="button" class="button tinybtn" data-act="md-toc" aria-pressed="false" ${toc.length?'':'disabled title="Esta vista no tiene secciones" aria-disabled="true"'}>Índice</button>${tools}<button type="button" class="button tinybtn" data-act="md-refresh" aria-label="Actualizar contenido Markdown" title="Volver a leer el documento">↻ Actualizar</button><span class="tiny muted md-zoom-label">Zoom 100%</span><button type="button" class="button tinybtn" data-act="md-zoom-out">A−</button><button type="button" class="button tinybtn" data-act="md-zoom-reset">A</button><button type="button" class="button tinybtn" data-act="md-zoom-in">A+</button></div></div>${UI.mdError?`<div class="notice" role="status">No se pudo actualizar: ${esc(UI.mdError)} · se conserva la lectura anterior.</div>`:''}<div class="md-layout${toc.length?' has-toc toc-collapsed':''}">${tocHtml}<div class="brainview md-reader">${body}</div></div></section>`}
async function refreshMarkdown(){
  const e=entity();if(!e||!token)return;
  const btn=document.querySelector('[data-act="md-refresh"]');
  if(btn){btn.disabled=true;btn.setAttribute('aria-busy','true');btn.textContent='Actualizando…'}
  UI.mdError='';
  try{
    if(String(e.id)==='knowledge'){
      for(const key of Object.keys(KNOW))delete KNOW[key];
    }else if(String(e.id).startsWith('identity:')){
      const id=e.raw?.id||String(e.id).slice(9);
      const d=await apiCall(token,'identity_contract',{agent_id:id});
      IDC.set(id,{state:'success',data:d,at:new Date().toISOString()});
      IDR.delete(id);IDV.delete(id);
    }else if(String(e.id).startsWith('cycle:')){
      const project=e.scope?.project||'ARQUX',cycle=e.scope?.cycle||e.raw?.id;
      const p=S.projects.find(x=>x.id===project);const rel=p?.relpath||(p?.parent?p.parent+'/'+project:project);
      const d=await apiCall(token,'cycle_manifest',{path:rel,cycle});
      CM[project+'/'+cycle]=d;delete CI[project+'/'+cycle];
    }else if(String(e.id).startsWith('task:')){
      READ.retry('task:read:'+e.id);
      READ.retry('task:cortex:'+e.id);
      READ.retry('artifact:'+e.id);
    }else if(String(e.id).startsWith('p:')){
      READ.retry('brain:read:'+e.id);
      READ.retry('brain:cortex:'+e.id);
    }else if(String(e.id).startsWith('skill:')){
      READ.retry('skill:read:'+e.id);
      READ.retry('skill:cortex:'+e.id);
      READ.retry('artifact:'+e.id);
    }else if(String(e.id).startsWith('content:')){
      READ.retry('content:read:'+e.id);
      READ.retry('content:cortex:'+e.id);
      READ.retry('artifact:'+e.id);
    }else if(String(e.id)==='issues'){
      const sel=cur().selIssue;
      if(sel)READ.retry('issue:'+JSON.stringify([cur().issueProject||'ARQUX',sel]));
    }else if(String(e.id)==='trace'){
      const sel=cur().traceIssue;
      if(sel)READ.retry('issue:'+JSON.stringify(['ARQUX',sel]));
      const evSel=cur().traceEvent,evRec=evSel&&S.events.find(x=>x.id===evSel);
      if(evRec){const live=EV.get('event:'+evSel);const sr=(live?.state==='success'?live.event?.ses_ref:null)||evRec.ses_ref||'';if(sr)READ.retry('sesctx:ARQUX/'+sr);readEvidence('event:'+evSel);}
    }else{
      const data=await loadArtifact(e);READ.set('artifact:'+e.id,data);
    }
  }catch(err){UI.mdError=String(err?.message||err)}
  finally{
    if(btn&&document.contains(btn)){btn.disabled=false;btn.removeAttribute('aria-busy');btn.textContent='↻ Actualizar'}
    renderSoft();
  }
}
// T-009: blueprint level — indicators.blueprint; cycle disambiguates the id.
function blpIndicators(project,cycleId,bpId){const key=project+'/'+cycleId+'/'+bpId,rec=BI[key];if(rec)return rec;if(!token){BI[key]={error:'sin lectura viva'};return BI[key]}BI[key]={state:'loading'};const p=S.projects.find(x=>x.id===project);const rel=p?.relpath||(p?.parent?p.parent+'/'+project:project);const g=scopeEpoch;(async()=>{try{BI[key]=await apiCall(token,'indicators_blueprint',{path:rel,blueprint:bpId,cycle:cycleId})}catch(e){BI[key]={error:String(e?.message||e)}}finally{if(g===scopeEpoch)renderSoft()}})();return BI[key]}
// T-010: task level — indicators.task; governed T-NNN only (contract T-N.N
// items live in the blueprint's §14 and are served by indicators.blueprint).
function taskIndicators(project,cycleId,taskId){const key=project+'/'+cycleId+'/'+taskId,rec=TI[key];if(rec)return rec;if(!token){TI[key]={error:'sin lectura viva'};return TI[key]}TI[key]={state:'loading'};const p=S.projects.find(x=>x.id===project);const rel=p?.relpath||(p?.parent?p.parent+'/'+project:project);const g=scopeEpoch;(async()=>{try{TI[key]=await apiCall(token,'indicators_task',{path:rel,task:taskId,cycle:cycleId})}catch(e){TI[key]={error:String(e?.message||e)}}finally{if(g===scopeEpoch)renderSoft()}})();return TI[key]}
function projectKnowledge(name){const rec=KB[name];if(rec)return rec;if(!token){KB[name]={error:'sin lectura viva'};return KB[name]}KB[name]={state:'loading'};let path;try{path=projectPath(S.projects,name)+'/.arqux/brain.cortex'}catch(e){KB[name]={error:String(e?.message||e)};return KB[name]}const g=scopeEpoch;(async()=>{try{const counts={};for(const sigil of ['AXM','KNW','LNG','LIM']){const d=await apiCall(token,'cortex_entry_list',{path,sigil,limit:1});counts[sigil]=Number(d?.total??d?.count??(Array.isArray(d?.entries)?d.entries.length:0))||0}
let other=0;try{const all=await apiCall(token,'cortex_entry_list',{path,limit:1});const total=Number(all?.total??all?.count??0)||0;other=Math.max(0,total-(counts.AXM+counts.KNW+counts.LNG+counts.LIM));}catch{}
KB[name]={state:'success',counts:{...counts,OTHER:other},at:new Date().toISOString()}}catch(e){KB[name]={error:String(e?.message||e)}}finally{if(g===scopeEpoch)renderSoft()}})();return KB[name]}
function blueprintDetail(project,cycle,bp){const key=project+'/'+cycle+'/'+bp,rec=BD[key];if(rec)return rec;if(!token){BD[key]={error:'sin lectura viva'};return BD[key]}BD[key]={state:'loading'};let path;try{path=projectPath(S.projects,project)+'/.arqux'}catch(e){BD[key]={error:String(e?.message||e)};return BD[key]}const g=scopeEpoch;(async()=>{try{const d=await apiCall(token,'blueprint_read',{path,cycle,bp_id:bp,format:'hcortex'});if(typeof d?.content!=='string')throw Error('cuerpo del contrato no disponible');BD[key]={state:'success',data:parseBlueprintDetail(d.content),at:new Date().toISOString()}}catch(e){BD[key]={error:String(e?.message||e)}}finally{if(g===scopeEpoch)renderSoft()}})();return BD[key]}
function openEvidenceEvent(id){const ev=REL_EV.get(id);if(!ev)return;openZoom(ev.id,`<div class="bp-detail"><p><b>${esc(ev.kind||'evento')}</b> · ${esc(ev.task||'—')} · ${esc(ev.agent||'—')}</p><p class="tiny muted">${esc(ev.ts||'')}${ev.ses_ref?' · '+esc(ev.ses_ref):''}</p><p class="brain-text">${esc(ev.payload||'')}</p></div>`,ev.cycle||'','Evidencia operativa')}
function openBlueprintItem(kind,id){const e=entity();if(!e||!e.id.startsWith('blp:'))return;const key=`${e.scope.project}/${e.scope.cycle}/${e.raw.id}`,det=BD[key],data=det?.state==='success'?det.data:null;if(!data)return toast('Cuerpo del contrato aún no disponible');const list=kind==='task'?data.tasks:data.acs,item=list.find(x=>x.id===id);if(!item)return;const stateTxt=item.done?'Resuelta':(item.state==='in_progress'?'En curso':'Pendiente'),notes=item.notes.length?item.notes.map(n=>`<p class="brain-text">${esc(n)}</p>`).join(''):notice('Sin nota de resolución registrada en el contrato.',true);openZoom(`${id} · ${e.raw.id}`,`<div class="bp-detail"><p class="brain-text">${esc(item.text)}</p><p><span class="brain-badge ${item.done?'ok':'warn'}">${stateTxt}</span></p><h3>Resolución</h3>${notes}</div>`,`${e.scope.project} / ${e.scope.cycle} · ${kind==='task'?'Tarea del contrato':'Criterio de aceptación'}`,'Detalle del contrato')}

async function refreshLive(silent=false){
  if(!token||pending)return;
  pending=true;
  const generation=scopeEpoch, owner=tab(), state=cur(), entityId=state.id, scroll=$('content')?.scrollTop||0;
  if(!silent){missingGeneration++;MISSING.clear();connection='loading';sourceError='';sessionRootsPromise=null;loadSessionRoots().catch(()=>{});render(true);}
  try{
    const data=await readSnapshot(token);
    if(generation!==scopeEpoch)return;
    authDenied=false;
    save();
    S=data;W=S.workspace;A=S.arqUX;BASE=resolveBase();
    scopeEpoch++;
    // Silent refresh is read-safe: it never wipes the resources the current
    // view is showing, so the page stays stable while data arrives.
    if(!silent){
      MISSING.clear();DRILLING.clear();READ.clear();
      for(const k of Object.keys(PI))delete PI[k];
      for(const k of Object.keys(CI))delete CI[k];
      for(const k of Object.keys(BI))delete BI[k];
      for(const k of Object.keys(TI))delete TI[k];
      for(const k of Object.keys(KB))delete KB[k];
      for(const k of Object.keys(BD))delete BD[k];
      for(const k of Object.keys(CM))delete CM[k];
      REL_EV.clear();EV.clear();cancelSearch();
    }
    for(const [k,m] of scopedMeta){
      if(!S.projects.some(p=>p.id===k&&p.present!==false)){scopedMeta.delete(k);delete SCOPED[k]}
      else scopedMeta.set(k,{...m,state:'stale'});
    }
    rebuild();
    let lost=UI.tabs.some(t=>!E.has(t.stack[t.pos].id));
    UI.favorites=UI.favorites.filter(id=>E.has(id));
    UI.recent=UI.recent.filter(id=>E.has(id));
    if(!E.has(UI.preview))UI.preview=null;
    if(initialHash&&E.has(initialHash)){tab().stack[tab().pos]=newState(initialHash);}
    initialHash='';
    connection='live';lastRead=new Date().toLocaleTimeString();
    if(lost)toast('Algunas entidades ya no están disponibles; se mantiene su referencia para investigación.');
    if(silent){renderSource();if(!E.has(entityId))render(true);return;}
  }catch(e){
    if(generation!==scopeEpoch)return;
    if(['401','403'].includes(e?.message))revokeRead(e.message);
    connection='error';sourceError=e?.message==='401'?'Autenticación requerida':e?.message==='403'?'Lectura no autorizada':'No se pudo validar la lectura viva';
  }finally{
    pending=false;
    if(!silent)render(true);
    else if(owner===tab()&&state===cur()&&$('content'))$('content').scrollTop=scroll;
  }
}
const arEl=$('autoref');if(arEl){arEl.value=String(autoMs);document.addEventListener('change',ev=>{if(ev.target.id==='autoref'){autoMs=Number(ev.target.value)||0;scheduleAuto();if(autoMs>0)toast('Refresco automático: '+ev.target.selectedOptions[0].textContent.trim())}})}
// Ambient bootstrap (BLP-010 follow-up): when no ?token= is carried, redeem the
// SameSite=Strict cookie issued with the shell via /api/session, then read live.
// Result: the portal shows real data on ANY open (new tab / reload / bookmark)
// without the user ever handling a credential. Cross-site requests are gated by
// Sec-Fetch-Site on the server, so the ambient path can't be minted externally.
async function boot(){
  if(!token){
    try{
      const r=await fetch('/api/session',{credentials:'same-origin',cache:'no-store'});
      if(r.ok){const d=await r.json();if(d?.token){token=d.token}}
    }catch{}
  }
  if(token){
    connection='loading';
    await _restoreState();          // where the user left off
    refreshLive();scheduleAuto();   // then real data on top
    return;
  }
  connection='offline';render(true);
}
// Persist personalized state after every render that mutates UI (go/move/tab/
// favorite/etc funnel through render). Cheap, debounced, best-effort.
const _render0=render;render=function(restore=false){_render0(restore);_persist();};
boot();
