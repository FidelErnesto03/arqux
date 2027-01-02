import {uiText,locale as uiLocale} from './locale.mjs'
import {tr,setLocale,locale,translateShell,loadLocale,language} from './locale.mjs'
import {freshnessState,freshnessMeta,freshnessDetail} from './freshness-indicator.mjs'
import {skeleton,emptyState,inlineError,statePill,stateView,STATE_ICON} from './states.mjs';
import {stateMap} from './state-map.mjs';
import {startTour} from './tour-overlay.mjs';
import {createScopeStore} from './scope-store.mjs';
import {createFreshnessTracker,deriveFreshness} from './freshness-control.mjs';
import {cycleProgress} from './progress-calc.mjs';
import {explicitEvidence,resolveRef,resolveEdges} from './evidence-link.mjs';
import {confirmSummary,verifyActionResult,availableActions,effectiveStatus} from './action-guard.mjs';
import {groupIntervention,caseContext} from './intervention-model.mjs';
import {pruneMindState,savePersistedViewState,loadPersistedViewState} from './view-state.mjs';
import {pageSlice,groupSessions,messageRange,COORD_PAGE} from './coordination-model.mjs';
import {diffPanels} from './dom-reconcile.mjs'
import {captureAnchor,resolveAnchor} from './scroll-anchor.mjs'
import {widgetController} from './widgets.mjs'
import {copy,workbench,projectState,restore,pair,count,storage,contrast} from './state.mjs'
import {watchAuthorization} from './model.mjs'
const preferred=(navigator.language||'es').toLowerCase().split('-')[0]
let ready=false,editor,store,dirty='',saving='',undo=null,soft=false,composing=false
let observed=null,recheck=null,retries=0,polling=false,refreshQueued=false,first=true
const bootHash=location.hash, bootIssue=(()=>{try{return parseIssueLink(location.hash,location.search)}catch{return null}})()
let lastState=null,activeCard=null,scrollTimer
import { snapshot } from '../snapshot.mjs';
import { normalizeSnapshot, readSnapshot, readDrill, apiCall, apiPost } from './model.mjs';
import { md } from './vendor/md.mjs';
import { projectPath, selectScoped, validateDrill, requireArray, requireText, resourceStore, attentionCounts, coverageLabel, sortAttention, attentionCoverage, attentionEmpty, confidenceGroups, confidenceView, searchScope, corpusHits, searchIsCurrent, evidenceRef, glosario, mayNavigateAfterRead } from './audit-state.mjs';
import { d3Adapter, attachTooltip, ENGINE, engineMode } from './charts.mjs';
import { orderHtml, LEVEL_ORDER } from './hierarchy.mjs';
import { buildHierarchy, renderHierarchy, levelOf } from './relations-tree.mjs';
import { mindmapCanvas, buildMindGraph, hydrateMindmaps } from './mindmap-canvas.mjs';
import { parseIssueLink } from './deep-link.mjs';
import { renderBrainView } from './brain-view.mjs';
import { parseBlueprintDetail, evidenceSummary, resolutionCoverage } from './blueprint-detail.mjs';
import { normalizeSessionSets, sessionStats, renderSessionsPanel, formatDuration } from './sessions.mjs';
import { renderSessionFicha, sessionView } from './session-detail.mjs';
import { renderEventFicha } from './event-detail.mjs';
import { renderKnowledgeEntry, renderSkillSummary, renderLoopFicha } from './knowledge-detail.mjs';
import { normalizeCortex, parseGlossary, contractBody, entryCard, modeToggle, filtersToggle } from './cortex-contract.mjs';
let S=normalizeSnapshot(snapshot), W=S.workspace,A=S.arqUX;
function resolveBase(){if(S.project?.id)return S.project.id;const arq=S.projects.find(p=>p.id==='ARQUX');if(arq)return arq.id;return S.projects.length===1?S.projects[0].id:'ARQUX'}
let BASE=resolveBase();
let token = new URLSearchParams(location.search).get('token');
if(new URLSearchParams(location.search).get('engine')==='custom')globalThis.__ARQUX_CHART_ENGINE__='custom';
let connection = token ? 'loading' : 'offline', lastRead='', autoTimer=null, autoMs=0;
let sourceError = '';
let pending = false, authDenied=false, lastRenderedId=null, lastRenderedView=null;
const FRESH=createFreshnessTracker('');
// Keep bootstrap credential only in memory; never put it in links or logs.
if(token){const u=new URL(location.href);u.searchParams.delete('token');history.replaceState(null,'',u.pathname+u.search+u.hash);}
const $=id=>document.getElementById(id),esc=v=>String(v??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),fmt=v=>v==null?'—':typeof v==='number'?v.toLocaleString(locale()):esc(v),sum=o=>Object.entries(o||{}).filter(([k,v])=>k!=='total'&&typeof v==='number').reduce((s,[k,v])=>s+v,0),stateLabel={get done(){return uiText("Finalizado")},get closed(){return uiText("Cerrado")},get open(){return uiText("Abierto")},get draft(){return uiText("Borrador")},get ready(){return uiText("Listo")},get in_progress(){return uiText("En curso")},get blocked(){return uiText("Bloqueado")},get cancelled(){return uiText("Cancelado")},pass:'Pass',warn:'Warn',fail:'Fail',get current(){return uiText("Vigente")},get complete(){return uiText("Completo")},get partial(){return uiText("Parcial")},get missing(){return uiText("Ausente")}}, stateClass=s=>['done','closed','pass','current','complete'].includes(s)?'ok':['blocked','fail','missing'].includes(s)?'bad':['warn','open','partial','in_progress'].includes(s)?'warn':'',pill=s=>`<span class="pill ${stateClass(s)}"><span class="pill-ico" aria-hidden="true">${STATUS_GLYPH[s]||'•'}</span>${esc((Object.hasOwn(stateLabel,s)?stateLabel[s]:s)||uiText("Desconocido"))}</span>`;
const STATUS_GLYPH={done:'✓',closed:'✓',pass:'✓',complete:'✓',current:'•',in_progress:'◐',open:'●',ready:'◆',draft:'○',blocked:'✕',fail:'✕',missing:'✕',cancelled:'⊘',warn:'!',partial:'◐'};
const statusIcon=s=>{const label=Object.hasOwn(stateLabel,s)?stateLabel[s]:s;return `<span class="status-ico ${stateClass(s)}" data-tip="${esc(`${uiText("Estado:")} `+label)}" title="${esc(label)}" role="img" aria-label="${esc(`${uiText("Estado:")} `+label)}">${STATUS_GLYPH[s]||'?'}</span>`};
const paths={home:'M3 10 12 3l9 7v10H3z M9 20v-7h6v7',inbox:'M4 5h16l2 12v3H2v-3z M2 17h6l2 3h4l2-3h6',folder:'M3 5h7l2 3h9v12H3z',users:'M15 20v-3a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v3 M8 10a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M17 13a4 4 0 0 1 5 4v3 M16 3a4 4 0 0 1 0 7',brain:'M12 4c-5-5-9 1-7 4-5 3-3 9 1 9 0 4 6 5 6 1V4z M12 4c5-5 9 1 7 4 5 3 3 9-1 9 0 4-6 5-6 1',trace:'M10 7l3-3a5 5 0 0 1 7 7l-3 3 M14 17l-3 3a5 5 0 0 1-7-7l3-3 M8 16l8-8',shield:'M12 2 3 6v6c0 5 5 8 9 10 4-2 9-5 9-10V6z M8 12l3 3 5-6',search:'M15 15l6 6 M10 17a7 7 0 1 0 0-14 7 7 0 0 0 0 14',alert:'M12 3 2 21h20z M12 9v5 M12 17v1',file:'M5 2h10l4 4v16H5z M14 2v6h5 M8 12h8 M8 16h8',clock:'M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20z M12 6v6l4 2',star:'m12 2 3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z',arrow:'M4 12h15m-6-6 6 6-6 6',chart:'M3 3v18h18 M7 17v-5 M12 17V8 M17 17V4',branch:'M6 4v16 M6 12h8a4 4 0 0 0 4-4V4 M4 2h4v4H4z M16 2h4v4h-4z M4 18h4v4H4z',check:'M4 12l5 5L20 6',layers:'m12 3 10 5-10 5L2 8z M2 12l10 5 10-5 M2 16l10 5 10-5'};const icon=k=>`<span class="ico" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="${paths[k]||paths.file}"/></svg></span>`;document.querySelectorAll('[data-icon]').forEach(x=>x.outerHTML=icon(x.dataset.icon));
/* 'projects' is not a page (Architect directive): Inicio is unique — the
 * Proyectos ficha inside Inicio IS the workspace's children inventory.
 * 'projects' is not an entity: projects hang directly under 'home', any
 * persisted state pointing at it migrates to home+Proyectos view, and
 * Subir/Volver from a project lands on Inicio. */
const E=new Map(),roots=()=>[['home',uiText("Inicio"),'home'],['attention',uiText("Mi intervención"),'inbox'],['agents',uiText("Agentes"),'users'],['knowledge',uiText("Conocimiento"),'brain'],['trace',uiText("Trazabilidad"),'trace'],['governance',uiText("Gobierno"),'shield'],['sources',uiText("Fuentes y confianza"),'chart']];const add=(id,name,type,parent,raw,source,sub='',scope=null)=>E.set(id,{id,name,type,parent,raw,source,sub,scope});const pid=p=>'p:'+p, cid=c=>'cycle:'+BASE+'/'+c, bid=(c,b)=>'blp:'+BASE+'/'+c+'/'+b,tid=(c,t)=>'task:'+BASE+'/'+c+'/'+t, scid=(p,c)=>'cycle:'+p+'/'+c, sbid=(p,c,b)=>'blp:'+p+'/'+c+'/'+b, stid=(p,c,t)=>'task:'+p+'/'+c+'/'+t;
const MISSING=new Map(); let missingGeneration=0;
function projectFromId(id){
  id=String(id||'');
  if(id.startsWith('p:')){const p=id.slice(2);return S.projects.some(x=>x.id===p)?p:null}
  if(id.startsWith('inventory:')){try{const a=JSON.parse(id.slice(10));if(Array.isArray(a)&&typeof a[1]==='string'&&S.projects.some(x=>x.id===a[1]))return a[1]}catch{}}
  return S.projects.map(p=>p.id).sort((a,b)=>b.length-a.length).find(p=>id.includes(':'+p+'/'))||null
}
function routeProject(st,id=String(st?.id||'')){const p=projectFromId(id);if(p)return p;const q=String(st?.project||'');return S.projects.some(x=>x.id===q)?q:null}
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
const inventoryKinds=()=>[['cycles',uiText("Ciclos"),'clock'],['blueprints','Blueprints','file'],['tasks',uiText("Tareas"),'check']];
function registerInventories(project,cycle=null){for(const [kind,name,type] of inventoryKinds()){if(cycle&&kind==='cycles')continue;add(colId(kind,project,cycle),name,type,cycle?scid(project,cycle):pid(project),null,null,'',{kind:'inventory',collection:kind,project,cycle});}}
function registerScoped(name){let d=SCOPED[name];if(!d)return;let peid=pid(name);for(const c of d.cycles){add(scid(name,c.id),c.id,'clock',peid,c,'cycle.list (scope)','',{kind:'cycles',project:name,cycle:c.id});registerInventories(name,c.id)}for(const b of d.blps)add(sbid(name,b.cycle,b.id),b.id,'file',E.has(scid(name,b.cycle))?scid(name,b.cycle):colId('blueprints',name),b,'blueprint.list (scope)',b.title,{kind:'blueprints',project:name,cycle:b.cycle});for(const t of d.tasks)add(stid(name,t.cycle,t.id),t.id,'check',E.has(scid(name,t.cycle))?scid(name,t.cycle):colId('tasks',name),t,'task.list (scope)',(t.assignee||'—'),{kind:'tasks',project:name,cycle:t.cycle})}
function rebuild(){E.clear(); roots().forEach(([id,n,k])=>add(id,n,k,id==='home'?null:'home',null,null));for(const p of S.projects)add(pid(p.id),p.name,'folder',p.parent&&S.projects.some(x=>x.id===p.parent)?pid(p.parent):'home',p,'workspace.status / project.status',p.parent?`${uiText("Subproyecto de")} `+p.parent:uiText("Proyecto"));for(const p of S.projects)registerInventories(p.id);for(const c of S.cycles){add(cid(c.id),c.id,'clock',pid(BASE),c,'cycle.list','',{kind:'cycles',project:BASE,cycle:c.id});registerInventories(BASE,c.id)}for(const b of S.blps)add(bid(b.cycle,b.id),b.id,'file',S.cycles.some(c=>c.id===b.cycle)?cid(b.cycle):'blueprints',b,'blueprint.list',b.title,{kind:'blueprints',project:BASE,cycle:b.cycle});for(const t of S.tasks)add(tid(t.cycle,t.id),t.id,'check',S.cycles.some(c=>c.id===t.cycle)?cid(t.cycle):'tasks',t,'task.list',t.assignee||'—',{kind:'tasks',project:BASE,cycle:t.cycle});for(const e of S.events)add('event:'+e.id,e.id,'trace','trace',e,'evidence.list',e.kind,{kind:'evidence',project:BASE});for(const i of S.identities)add('identity:'+i.id,i.name,'users','agents',i,'identity.get',i.role);for(const s of S.sessions)add('session:'+s.id,s.id,'clock','agents',s,'session.status / timelog.query');for(const sk of S.knowledge.skills)add('skill:'+sk,sk,'file','knowledge',{name:sk},'skill.list');for(const l of S.knowledge.loops)add('loop:'+l.name,l.name,'clock','knowledge',l,'loop.list');for(const d of S.drift)add('drift:'+d.id,d.id+' · '+d.kind,'alert','sources',d,uiText("Deriva reportada por la fuente activa"),d.detail);for(const h of S.governance.health)add('health:'+h.name,h.name,'shield','governance',h,'governance.health');add('compare',uiText("Comparar proyectos"),'chart','home',null,null);add('ajustes',uiText("Ajustes"),'gear',null,null,null,uiText("Personalización local — no muta governance"));for(const n of Object.keys(SCOPED))registerScoped(n);for(const [vid,vd] of Object.entries(VIRTUAL))add(vid,vd.name,vd.type,vd.parent,vd.raw,vd.source,vd.sub);add('issues',uiText("Incidencias"),'alert','trace',S.intervention.issues_open_by_project,'issue.list');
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
  arqux:{get label(){return uiText("ArqUX — identidad del producto")},pal:ARQUX_PAL},
  sumi:{get label(){return uiText("Sumi — reposo japonés")},pal:{done:'#3d7560',closed:'#3d7560',pass:'#3d7560',ready:'#569489',in_progress:'#a58453',open:'#6f8ba3',draft:'#9aa5a0',blocked:'#a5666a',cancelled:'#8a9390',warn:'#a58453',fail:'#a5666a',rest:'#b9c2bd'}},
  bosque:{get label(){return uiText("Bosque — verdes y tierra")},pal:{done:'#2f6f4e',closed:'#2f6f4e',pass:'#2f6f4e',ready:'#4d9a6d',in_progress:'#a3702e',open:'#4a7fa5',draft:'#98a29a',blocked:'#a04a42',cancelled:'#8a8f8a',warn:'#a3702e',fail:'#a04a42',rest:'#b2bcb4'}},
  oceano:{get label(){return uiText("Océano — fríos profundos")},pal:{done:'#3a7d8c',closed:'#3a7d8c',pass:'#3a7d8c',ready:'#5ba3ae',in_progress:'#a0713f',open:'#5b87c9',draft:'#9aa8ae',blocked:'#a55560',cancelled:'#8a9590',warn:'#a0713f',fail:'#a55560',rest:'#b6c0c4'}},
};
const PREFS_DEF={palette:'arqux',accent:'#D77A00',scale:100,family:'system',ink:'',muted:'',theme:'light',workbench:workbench({},preferred)};
/* Custom accent: tints the *active* statuses only — done/blocked/fail keep
 * their semantics so color never lies about state. */
function customPal(a){return{...PALETTES.arqux.pal,in_progress:a,warn:a,ready:a,open:a}}
const FAMILIES={system:"system-ui,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif",serif:"Georgia,'Times New Roman',serif",mono:"ui-monospace,SFMono-Regular,Consolas,monospace",rounded:"'Trebuchet MS','Segoe UI',Verdana,sans-serif"};
function applyPrefs(){const p=UI.prefs;Object.assign(HPAL,p.palette==='custom'?customPal(contrast(p.accent,p.theme==='dark'?'#101f2c':'#ffffff')>=3?p.accent:p.theme==='dark'?'#ffb547':'#995403'):(PALETTES[p.palette]?.pal||PALETTES.arqux.pal));const body=document.body;body.classList.toggle('dark',p.theme==='dark');body.dataset.palette=p.palette;for(const [k,v] of[['--ink',p.ink],['--muted',p.muted]])v&&[p.theme==='dark'?'#101f2c':'#ffffff',p.theme==='dark'?'#1b354e':'#e6eff8'].every(bg=>contrast(v,bg)>=4.5)?body.style.setProperty(k,v):body.style.removeProperty(k);const th9=$('theme9');if(th9){th9.setAttribute('aria-pressed',String(p.theme==='dark'));th9.title=p.theme==='dark'?tr('Cambiar a visión clara','Switch to light view'):tr('Cambiar a visión oscura','Switch to dark view')}const tbtn=document.querySelector('#toolbox [data-act="theme"]');if(tbtn)tbtn.setAttribute('aria-pressed',String(p.theme==='dark'));const inner=$('inner');if(inner)inner.style.zoom=p.scale===100?'':String(Number(p.scale)/100);const content=document.querySelector('.content');if(content)content.style.fontFamily=p.family==='system'?'':(FAMILIES[p.family]||'')}
function setPref(k,v,rerender=true){UI.prefs[k]=v;applyPrefs();if(rerender)render();else _persist()}
function resetPrefs(){UI.prefs={...PREFS_DEF,workbench:UI.prefs.workbench};applyPrefs();render();toast(tr('Apariencia restablecida','Appearance reset'))}
const UI={tabs:[{id:1,stack:[{id:'home',view:'overview',q:'',filter:'all',scroll:0}],pos:0}],active:1,next:2,favorites:[],recent:[],preview:null,compare:null,dialog:null,prefs:{...PREFS_DEF}};
// --- workspace-level persistence (Architect directive 2026-11-29) -------------
// The personalized portal state (open tabs, position, favorites, compare,
// showHidden) is saved to <workspace>/.arqux/portal-state.json via the portal's
// single write surface and restored on open, so the user returns to where they
// left off — then refreshLive() re-reads real data on top.

const tab=()=>UI.tabs.find(t=>t.id===UI.active),cur=()=>tab().stack[tab().pos],entity=()=>E.get(cur().id), children=id=>[...E.values()].filter(x=>x.parent===id),record=(id)=>E.get(id),newState=id=>({id,label:E.get(id)?.name||id,parent:E.get(id)?.parent||'home',project:E.get(id)?.scope?.project||projectFromId(id)||null,view:'overview',q:'',filter:'all',scroll:0});let navigationRevision=0;for(const event of ['click','input','change','keydown'])document.addEventListener(event,ev=>{if(ev.isTrusted)navigationRevision++;},true);
/* scrollRestore: restauración pendiente de punto de lectura (scroll-anchor).
 * Se arma en refreshLive y se aplica en cada render hasta que el elemento
 * ancla reaparezca o el usuario interactúe (rev/scroll manual). */
let scrollRestore=null;function save(){navigationRevision++;cur().scroll=$('content').scrollTop}function remember(id){UI.recent=[id,...UI.recent.filter(x=>x!==id)].slice(0,8)}function up(){let p=entity()?.parent;if(p&&E.has(p))go(p);else go('home')}
function go(id,nt=false){if(editor?.directEditing?.())editor.cancel();if(!E.has(id))return;if(!$('zoomback')||!$('zoomback').hidden)closeZoom();save();cur().anchor=id;const from=cur().id;if(nt){UI.tabs.push({id:UI.next,stack:[newState(id)],pos:0});UI.active=UI.next++}else if(cur().id!==id){let t=tab();t.stack=t.stack.slice(0,t.pos+1);t.stack.push(newState(id));t.pos++}UI.preview=null;remember(id);$('sidebar').classList.remove('open');if(from!==cur().id||nt){try{history.pushState({tab:UI.active,pos:tab().pos},'', '#'+encodeURIComponent(cur().id))}catch{}}render(true);if(!cur().anchor)focusHeading();announce((E.get(cur().id)?.name||uiText("Vista"))+` ${uiText("· vista actualizada")}`);}function move(n){if(editor?.directEditing?.())editor.cancel();let t=tab();if(t.pos+n<0||t.pos+n>=t.stack.length)return;save();t.pos+=n;UI.preview=cur().preview||null;render(true);if(!cur().anchor)focusHeading();announce((E.get(cur().id)?.name||uiText("Vista"))+` ${uiText("· vista actualizada")}`)}function chain(id){let out=[],seen=new Set();while(id&&E.has(id)&&!seen.has(id)){seen.add(id);out.unshift(E.get(id));id=E.get(id).parent}return out}const btn=(id,label,cls='btn-secondary')=>`<button class="${cls}" data-go="${esc(id)}">${label} ${icon('arrow')}</button>`, preview=id=>`<button class="btn-icon" data-preview="${esc(id)}" aria-label="${uiText("Vista rápida")}" title="${uiText("Vista rápida")}">↗</button>`, heading=(ey,title,sub,actions='')=>`<div class="head"><div><div class="eyebrow">${esc(ey)}</div><h1>${esc(title)}</h1><p class="muted">${esc(sub)}</p></div><div class="row">${actions}</div></div>`, metric=(id,n,l,note,cl='')=>{let body=`<div class="num ${cl}">${fmt(n)}</div><div class="label">${esc(l)}</div><div class="note">${esc(note)}</div>`;return id&&id!==cur().id&&E.has(id)?`<button class="metric btn-secondary" data-go="${esc(id)}"><span class="arrow">↗</span>${body}</button>`:`<div class="metric static-metric">${body}</div>`}, panel=(t,html,action='')=>`<section class="panel section"><div class="sectionhead"><h2>${esc(t)}</h2>${action}</div>${html}</section>`, facts=o=>`<div class="facts">${Object.entries(o).map(([k,v])=>`<div class="fact"><span>${esc(uiText(k))}</span><b>${fmt(v)}</b></div>`).join('')}</div>`,notice=(t,neutral=false)=>{const s=String(t);if(neutral&&/^(Consultando|Cargando)\b/.test(s))return skeleton({lines:2,label:s,minH:96});if(neutral&&/^Sin\b/.test(s))return emptyState({title:s,what:uiText("Este bloque todavía no tiene elementos reportados en la lectura actual. Puedes actualizar la lectura o abrir otra vista."),actionLabel:uiText("Actualizar datos"),actionAttrs:'data-act="refresh"'});return `<div class="notice ${neutral?'neutral':''}">${esc(t)}</div>`;}, raw=o=>`<pre class="raw">${esc(JSON.stringify(o,null,2))}</pre>`;const cols={done:'#167a55',open:'#477c9d',closed:'#167a55',pass:'#167a55',ready:'#2e9c8b',in_progress:'#d49a37',draft:'#a3adb0',blocked:'#a83c42',cancelled:'#69747b',warn:'#d49a37',fail:'#a83c42'};
function namedSection(id,...args){return panel(...args).replace('<section ','<section data-widget="'+id+'" ')}

/* Desaturated home palette — sumi-ink restraint (T-003): same status semantics,
 * lower chroma. Single accent reserved for alerts. */
const HPAL={...PALETTES.arqux.pal};









/* SVG donut with a central figure. segs = [{v, c, l}]: value (>=0), color,
 * legend label. The adapter owns render, layout and interaction; the view only
 * hands over the ChartSpec. Zero/negative values never coerce into slices. */
function remaining(block,list){
 if(block?.total==null||list.some(s=>s.v==null))return {v:-1}
 const rest=block.total-list.reduce((n,x)=>n+x.v,0)
 const known=Object.entries(block).filter(([k,v])=>typeof v==='number'&&!['total','returned','inconsistent'].includes(k))
 if(block.returned!=null&&block.returned!==block.total||known.reduce((n,[k,v])=>n+v,0)!==block.total)return {v:-1}
 return {v:rest,l:tr('Otros','Other')}
}
function donut(segs,center,{size=280,rest=null}={}){const list=segs||[];
if(list.some(s=>s.v==null||s.v<0)||rest?.v<0)return notice(tr('Desglose incompleto o contradictorio','Incomplete or inconsistent breakdown'),true)+facts(Object.fromEntries(list.map(s=>[s.l,s.v])))
const segments=list.map(s=>({label:s.l,value:s.v,color:s.c})),hasData=segments.some(s=>typeof s.value==='number'&&s.value>0),hasRest=!!(rest&&typeof rest.v==='number'&&rest.v>0);return d3Adapter.html({kind:'donut',segments,center,size,state:hasData?(hasRest?'partial':'ready'):'empty',rest:hasRest?{value:rest.v,label:rest.l||uiText("Sin desglose")}:null})}
/* Per-card source labels removed (Architect directive): every number already
 * comes from the indicators.* family — provenance lives in the dedicated
 * Fuentes/Procedencia panels, not repeated under each donut. */
function donutCard(t,inner,foot='',go2=null){return `<section class="panel donut-card" data-chart="${esc(t)}">${go2&&go2.startsWith('view:')?`<button class="btn-ghost" data-view="${esc(go2.slice(5))}" style="padding:0"><h3>${esc(t)}</h3></button>`:go2&&E.has(go2)?`<button class="btn-ghost" data-go="${esc(go2)}" style="padding:0"><h3>${esc(t)}</h3></button>`:`<h3>${esc(t)}</h3>`}${inner}${foot?`<p class="tiny muted">${esc(foot)}</p>`:''}</section>`}

function dist(o,cmap=cols){if(!o)return notice(uiText("Desglose no suministrado."),true);const entries=Object.entries(o).filter(([k,v])=>k!=='total'&&typeof v==='number'),total=sum(o),den=o.total;if(!entries.length)return notice(uiText("Estados no suministrados."),true);if(den!=null&&total!==den)return notice(tr('Desglose sin reconciliar','Unreconciled breakdown')+' · '+total+' / '+den)+facts(o);const segments=entries.map(([k,v])=>({label:Object.hasOwn(stateLabel,k)?stateLabel[k]:k,value:v,color:Object.hasOwn(cmap,k)?cmap[k]:'#94a3b8'})),partial=Object.entries(o).some(([k,v])=>k!=='total'&&v==null);return d3Adapter.html({kind:'stacked',segments,reportedTotal:den,partial,state:partial?'partial':'ready'})+(partial?notice(uiText("Hay estados sin dato; el desglose es parcial."),true):'')+(den!=null&&total!==den?`<div style="margin-top:10px">${notice(`${total} ${uiText("estados contabilizados /")} ${den} ${uiText("total reportado. No reconciliado; la barra usa la suma de estados.")}`)}</div>`:'')}
const statusP=p=>p.present===false?'missing':p.completeness?`${uiText("Fuente declara:")} ${p.completeness}`:uiText("Cobertura desconocida");
/* BLP-001: provenanceMode() ya no es superficie de frescura — renombrado a
 * provenanceMode(), descriptor de procedencia en el panel «Fuente activa».
 * La frescura vive solo en el FreshnessIndicator (freshnessState/Meta). */
const provenanceMode=()=>S.live?(connection==='error'?uiText("Última lectura válida (no actual)"):uiText("Lectura viva")):uiText("Snapshot congelado");
const sourceLabel=()=>S.live?uiText("Handlers vía /api/snapshot"):'SNAPSHOT/snapshot.json';
const countLabel=(n,t)=>`${fmt(n)} / ${fmt(t)}`;
const inconsistentCycle=(c,project=BASE)=>['closed','done'].includes(c.status)&&selectScoped(E.values(),'tasks',project,c.id).some(t=>['open','blocked'].includes(t.raw.status));
const cycleName=c=>c.id;
function focusHeading(){let h=$('inner').querySelector('h1');if(h){h.tabIndex=-1;h.focus({preventScroll:true})}}
/* BLP-001: freshness() retirado — era una superficie de frescura paralela y sin
 * uso; su estado/detalle vive ahora en freshness-indicator.mjs (único punto). */

const navItem=(id,n,k,count='')=>`<button class="navbtn ${cur().id===id?'active':''}" data-go="${esc(id)}" ${cur().id===id?'aria-current="page"':''}>${icon(k)}<span>${esc(n)}</span>${count!==''?`<span class="count">${esc(count)}</span>`:''}</button>`;
import {mountDesk} from './deliberation.mjs'
mountDesk(()=>token,()=>menu(false))
function nav(){ $('nav').innerHTML=`<div class="navlabel">${uiText("Espacio de trabajo")}</div>${roots().slice(0,3).map(([i,n,k])=>navItem(i,n,k,i==='attention'?workspaceCounts().blocked.value??'—':'')).join('')}<button type="button" class="navbtn" data-desk-open aria-haspopup="dialog">${icon('trace')}<span>${tr('Mesa de criterio','Review desk')}</span></button><div class="navlabel">${uiText("Proyectos destacados")}</div>${S.projects.filter(p=>p.present!==false&&!p.parent).sort((a,b)=>(b.id===BASE)-(a.id===BASE)).slice(0,3).map(p=>navItem(pid(p.id),p.name,'folder')).join('')}<div class="navlabel">${uiText("Conocimiento y control")}</div>${roots().slice(3).map(([i,n,k])=>navItem(i,n,k,i==='sources'?S.drift.length:'')).join('')}<div class="navlabel">${uiText("Favoritos")}</div>${UI.favorites.length?UI.favorites.filter(i=>E.has(i)).map(i=>navItem(i,E.get(i).name,'star')).join(''):`<p class="tiny muted" style="padding:0 10px">${uiText("Marca entidades para tenerlas a mano.")}</p>`}<div class="navlabel">${uiText("Personalizar")}</div>${navItem('ajustes',uiText("Ajustes"),'gear')}`;}
function tabTitle(e,state){return e?e.scope?.cycle?`${e.name} · ${e.scope.project}/${e.scope.cycle}`:e.scope?.project?`${e.name} · ${e.scope.project}`:e.name:(state?.id||state?.label||uiText("Entidad no disponible"));}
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
    if(act==='copy-svg'||act==='download-svg'||act==='zoom'||act==='fit') b.disabled = state!=='ok';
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
  svg.setAttribute('preserveAspectRatio','xMidYMid meet');
  svg.style.transformOrigin='0 0';
  let scale=1, x=0, y=0, dragging=false, sx=0, sy=0, ox=0, oy=0;
  const apply=()=>{ svg.style.transform=`translate(${x}px,${y}px) scale(${scale})`; };
  const clamp=(v,a,b)=>Math.min(b,Math.max(a,v));
  // Inline: plain wheel scrolls the page — zoom only with Ctrl+wheel so the
  // diagram never hijacks page scroll and zooms silently (issue ui-diagramas).
  host.addEventListener('wheel',(e)=>{ if(!e.ctrlKey) return; e.preventDefault(); const r=host.getBoundingClientRect(); const mx=e.clientX-r.left, my=e.clientY-r.top; const old=scale; scale=clamp(scale*(e.deltaY<0?1.12:0.89),0.2,8); const k=scale/old; x=mx-k*(mx-x); y=my-k*(my-y); apply(); },{passive:false});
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
  pumlSetState(node,'loading',`<span class="tiny muted">${uiText("Renderizando PlantUML…")}</span>`);
  try{
    if(PUML_CACHE.has(enc)){
      host.innerHTML=PUML_CACHE.get(enc);
      pumlSetState(node,'ok');
      pumlEnablePanZoom(node);
      return;
    }
    if(!token) throw new Error(uiText("sesión no autorizada"));
    const res = await fetch('/api/plantuml/svg/'+enc, {
      method:'GET',
      headers:{'X-Arqux-Token':token},
      credentials:'same-origin',
      cache:'no-store',
      redirect:'error',
      referrerPolicy:'no-referrer',
      signal:AbortSignal.timeout(15000)
    });
    if(res.status===401){revokeRead();return}    if(!res.ok){
      let detail='';
      try{ const j=await res.json(); detail=j?.detail||j?.error||''; }catch{}
      throw new Error(detail||('http '+res.status));
    }
    const svg = await res.text();
    if(authDenied||!host.isConnected)return;    PUML_CACHE.set(enc, svg);
    host.innerHTML = svg;
    pumlSetState(node,'ok');
    pumlEnablePanZoom(node);
  }catch(e){
    const msg = e?.message ? ': '+esc(String(e.message).slice(0,160)) : '';
    host.innerHTML = `<div class="puml-error"><span class="tiny muted">${uiText("No se pudo renderizar PlantUML")}${msg}.</span><button type="button" class="btn-ghost" data-puml-act="retry" data-puml-target="${esc(node.id||'')}">${uiText("Reintentar")}</button></div>`;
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
  if(act==='copy-src'){ await copyText(pumlSource(node)); toast(uiText("Fuente PlantUML copiada")); return; }
  if(act==='copy-svg'){ const svg=pumlSvgMarkup(node); if(svg){ await copyText(svg); toast(uiText("SVG copiado")); } return; }
  if(act==='download-svg'){ const svg=pumlSvgMarkup(node); if(svg) downloadBlob((node.id||'diagram')+'.svg', new Blob([svg],{type:'image/svg+xml'})); return; }
  if(act==='download-puml'){ downloadBlob((node.id||'diagram')+'.puml', new Blob([pumlSource(node)],{type:'text/plain'})); return; }
  if(act==='fit'){ node._pumlPZ?.reset?.(); return; }
  if(act==='zoom'){
    const svg=pumlSvgMarkup(node); if(!svg) return;
    openZoom(uiText("Diagrama PlantUML"), `<div class="md-puml-zoom"><div class="md-puml-zoom-controls"><button type="button" class="btn-icon" data-puml-zoom="in" aria-label="${uiText('Ampliar diagrama')}" title="${uiText('Ampliar')}">+</button><button type="button" class="btn-icon" data-puml-zoom="out" aria-label="${uiText('Reducir diagrama')}" title="${uiText('Reducir')}">−</button><button type="button" class="btn-ghost" data-puml-zoom="reset">${uiText("Ajustar")}</button></div><div class="md-puml-render pz" data-state="ok">${svg}</div></div>`, node.id||'');
    const host=$('zoombody')?.querySelector?.('.md-puml-render');
    const zsvg=host?.querySelector?.('svg');
    if(host&&zsvg){
      host.dataset.pz='1'; zsvg.style.transformOrigin='0 0';
      zsvg.setAttribute('preserveAspectRatio','xMidYMid meet');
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
/* BLP-001 — contrato de refresco estable (§spec.8, D-1): el render
 * diferencial vive en dom-reconcile.mjs (reconcileChildren/patchNode/diffPanels).
 * renderBase invoca diffPanels($('inner'), hijos del markup fresco) en lugar
 * del reemplazo ciego innerHTML= — preserva scroll/foco/<details> abiertos. */










function renderBase(restore=false){const sameView=lastRenderedId===cur().id&&lastRenderedView===cur().view,liveScroll=$('content').scrollTop;if(sameView&&!restore)cur().scroll=liveScroll;const scrollTarget=sameView?Math.max(liveScroll,Number(cur().scroll)||0):(restore?Number(cur().scroll)||0:0);for(const t of UI.tabs)for(let i=0;i<t.stack.length;i++)if(t.stack[i].id==='projects')t.stack.splice(i,1,newState('home'));for(const t of UI.tabs)if(t.pos>=t.stack.length)t.pos=t.stack.length-1;const focused=document.activeElement,focusId=focused?.id,caret=focused?.selectionStart;
// Restaurar foco por identidad de control (botones de lista/selección sin id estable).
const focusKey=!focusId&&focused?.dataset?['pickProject','traceIssue','traceEvent','issue','knowcap','knowsel','knowmore','tracetab','knowtab','view','filterGo','sesref','retry','evidenceRead','expand','dismiss','issuego','issueProject'].find(k=>focused.dataset[k]!=null):null;
const focusSel=focusKey?'[data-'+focusKey.replace(/[A-Z]/g,c=>'-'+c.toLowerCase())+'="'+CSS.escape(focused.dataset[focusKey])+'"]':'';if(authDenied){$('crumb').innerHTML='';$('inspector').hidden=true;$('inner').innerHTML=heading(uiText("Conexión"),uiText("Lectura no autorizada"),uiText("No se muestran datos de una autorización anterior."))+notice(sourceError||uiText("Reabre el portal autorizado desde ArqUX."))+`<button class="btn-secondary" data-act="refresh">${uiText("Reintentar lectura")}</button>`;renderSource();return;}nav();$('crumb').innerHTML=((c=>c.length>1?c.slice(0,-1):c)(chain(cur().id))).map((e,i)=>`${i?'<span>›</span>':''}<button data-go="${esc(e.id)}">${esc(e.name)}</button>`).join('');$('tabs').innerHTML=UI.tabs.map(t=>`<div class="tab ${t.id===UI.active?'active':''}"><button data-tab="${t.id}" role="tab" aria-selected="${t.id===UI.active}">${esc(tabTitle(E.get(t.stack[t.pos].id),t.stack[t.pos]))}</button>${UI.tabs.length>1?`<button class="close" data-close-tab="${t.id}" aria-label="${uiText("Cerrar pestaña")}">×</button>`:''}</div>`).join('')+`<button class="btn-icon" data-act="new-tab" aria-label="${uiText("Nueva pestaña")}">+</button>`;$('back').disabled=tab().pos===0;$('forward').disabled=tab().pos===tab().stack.length-1;const _up=$('up');if(_up)_up.disabled=!(entity()?.parent);{const fresh=document.createElement('div');fresh.innerHTML=page();diffPanels($('inner'),[...fresh.childNodes]);}
mountLayout();decorateCharts();renderInspector();renderSource();hydratePlantuml();hydrateMindmaps();{const mf=cur().mapFocus;if(mf){const node=document.querySelector('.mnode[data-n="'+CSS.escape(mf)+'"]');if(node){node.classList.add('current');node.scrollIntoView?.({block:'center'})}}}applyMdZoom();$('content').scrollTop=scrollTarget;lastRenderedId=cur().id;lastRenderedView=cur().view;if(focusId&&focused!==document.activeElement){const target=$(focusId);if(target){target.focus({preventScroll:true});if(typeof caret==='number'&&target.type==='text')target.setSelectionRange(caret,caret)}}else if(focusSel&&focused!==document.activeElement){const target=document.querySelector(focusSel);if(target)target.focus({preventScroll:true})}try{history.replaceState({tab:UI.active,pos:tab().pos},'','#'+encodeURIComponent(cur().id))}catch{}}
const TRACE_PAGE=50;
function traceEventsFiltered(){return S.events.filter(e=>(cur().filter==='all'||(cur().filter==='anonymous'?e.actor==='anonymous':e.kind===cur().filter))&&JSON.stringify(e).toLowerCase().includes(cur().q.toLowerCase()))}
function eventsList(){const events=traceEventsFiltered(),pages=Math.max(1,Math.ceil(events.length/TRACE_PAGE)),p=Math.min(Number(cur().tracePage)||0,pages-1),rows=events.slice(p*TRACE_PAGE,p*TRACE_PAGE+TRACE_PAGE),selected=cur().traceEvent||'';const pager=pages>1?`<div class="row" style="margin-top:8px"><button class="btn-secondary" data-act="trace-prev" ${p===0?'disabled':''} aria-label="${uiText("Página anterior de eventos")}">${uiText("← Anterior")}</button><span class="tiny muted">${uiText("página")} ${p+1} ${uiText("de")} ${pages}</span><button class="btn-secondary" data-act="trace-next" ${p>=pages-1?'disabled':''} aria-label="${uiText("Página siguiente de eventos")}">${uiText("Siguiente →")}</button></div>`:'';return `<div class="bp-list knowledge-list">${rows.map(e=>{const active=e.id===selected;return `<button class="bp-item ${active?'active':''}" data-trace-event="${esc(e.id)}" aria-current="${active?'true':'false'}" title="${esc(e.detail||'')}"><span class="bp-item-main"><b>${esc(e.id)} · ${esc(e.kind)}</b><span>${esc(e.detail)}</span></span>${active?`<span class="pill ok">${uiText("Seleccionado")}</span>`:(e.actor==='anonymous'?`<span class="status-ico warn" title="${uiText("Actor no registrado")}" role="img" aria-label="${uiText("Actor no registrado")}">!</span>`:`<span class="status-ico ok" title="${uiText("Actor registrado")}" role="img" aria-label="${uiText("Actor registrado")}">✓</span>`)}</button>`}).join('')}</div>${pager}<p class="tiny muted" style="margin-top:8px">${rows.length} ${uiText("visibles ·")} ${events.length} ${uiText("coinciden con el filtro ·")} ${S.events.length} ${uiText("incluidos de")} ${fmt(A.events)} ${uiText("reportados. Orden de la fuente; no es una serie temporal.")}</p>`+(events.length?'':notice(S.events.length?uiText("Sin coincidencias con los filtros actuales; no equivale a ausencia de registros."):uiText("No hay registros de evidencia incluidos en esta lectura."),true))}
const signal=(id,title,desc)=>`<div class="signal">${icon('alert')}<button data-go="${esc(id)}"><b>${esc(title)}</b><small>${esc(desc)}</small></button>${preview(id)}</div>`;
function confidenceCard(v,compact=false){return `<article class="confidence-card sev-${esc(v.severity)}"><div class="confidence-head"><span class="confidence-badge">${esc(v.label)}</span><span class="tiny muted">${esc(v.ownerLabel)}</span></div><h3>${esc(v.title)}</h3><p>${esc(v.summary)}</p>${v.impact?`<p class="tiny muted"><b>${uiText("Impacto:")}</b> ${esc(v.impact)}</p>`:''}${v.action?`<p class="small"><b>${uiText("Qué hacer:")}</b> ${esc(v.action)}</p>`:''}${compact?'':`<details class="confidence-tech"><summary>${uiText("Ver detalle técnico")}</summary><code>${esc(v.technical)}</code></details>`}</article>`;}
function confidenceCards(drift,{compact=false}={}){return confidenceGroups(drift).map(g=>`<div class="confidence-group"><h3 class="confidence-group-title">${esc(g.label)}</h3>${g.items.map(v=>confidenceCard(v,compact)).join('')}</div>`).join('');}
function confidencePanel(drift,{title=uiText("Avisos de confianza"),compact=false,limit=null,action=''}={}){const all=Array.isArray(drift)?drift:[];const list=limit==null?all:all.slice(0,limit);const body=`<p class="small muted">${uiText("Una señal no es un fallo de salud: es una diferencia entre registros. Te decimos qué pasó, a qué afecta y qué hacer.")}</p>`+(confidenceCards(list,{compact})||notice(uiText("No hay diferencias entre registros en esta lectura."),true))+`<p class="tiny muted" style="margin-top:8px">${all.length} ${uiText("avisos · describen confianza, no salud. No equivalen a decisiones humanas.")}</p>`;return panel(title,body,action);}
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
  if(!token)return notice(uiText("Actividad de sesiones requiere lectura viva."),true);
  if(connection!=='live')return `<section class="panel sessions section"><div class="sectionhead"><h2>${uiText("Actividad de sesiones")}</h2><span class="tiny muted">timelog.summary</span></div><div class="notice neutral">${uiText("Esperando la lectura viva…")}</div></section>`;
  const key=level==='workspace'?SESSION_WORKSPACE_KEY:'sessions:'+project;
  const r=level==='workspace'?workspaceSessionResource():resource(key,async()=>{
    const data=await apiCall(token,'timelog_summary',{period:'project',path:projectPath(S.projects,project)});
    return {rows:normalizeSessionSets([{project,data}]),failed:0};
  });
  if(r.state==='loading')return `<section class="panel sessions section"><div class="sectionhead"><h2>${uiText("Actividad de sesiones")}</h2><span class="tiny muted">timelog.summary</span></div><div class="notice neutral">${uiText("Reuniendo timelogs")}${level==='workspace'?` ${uiText("de los proyectos")}`:''}…</div></section>`;
  if(r.state==='error')return `<section class="panel sessions section"><div class="sectionhead"><h2>${uiText("Actividad de sesiones")}</h2></div><div class="notice">${uiText("Lectura no disponible:")} ${esc(r.error)} <button class="btn-secondary" data-retry="${esc(key)}">${uiText("Reintentar")}</button></div></section>`;
  return renderSessionsPanel(sessionStats(r.data.rows),{level,project,rows:r.data.rows,failed:r.data.failed,at:r.at});
}

function glossaryPanel(){const terms=[['BLP',glosario('BLP')],['AC',glosario('AC')],['HUMAN',glosario('HUMAN')],['PULSE',glosario('PULSE')],['meta-brain',uiText("Registro de proyectos y lecciones a nivel workspace; no es la verdad de cada proyecto.")],['LNG',glosario('LNG')],['KNW',glosario('KNW')]];return `<details data-widget="glossary" class="panel section glossary"><summary><h2>${uiText("Glosario de términos")}</h2></summary><dl>${terms.map(([t,d])=>`<dt>${esc(t)}</dt><dd>${esc(d)}</dd>`).join('')}</dl></details>`}
function workspaceCounts(){
  const per=fn=>count(S.projects.map(p=>p.present===false?null:fn(p)))
  return {blocked:per(p=>p.blps?.blocked),issues:per(p=>p.issues_open),cycles:per(p=>p.cycles_open),
    tasks:per(p=>p.tasks?.open),total:per(p=>p.blps?.total)}
}
function shortCoverage(c){
  return c.total?c.known+' / '+c.total+' '+tr('proyectos con datos','projects reporting'):tr('Sin proyectos','No projects')
}
function jumpInventory(kind,project,filter,label){
  return '<button class="btn-ghost" data-filter-go="'+esc(colId(kind,project))+'" data-status="'+filter+'">'+esc(label)+' '+icon('arrow')+'</button>'
}
function projectActivity(c){
  const st=cur(),field=['blocked','issues','cycles','tasks','total'].includes(st.portfolioMetric)?st.portfolioMetric:'blocked'
  const info={
    blocked:[tr('Blueprints bloqueados','Blocked blueprints'),p=>p.blps?.blocked,'blueprints','blocked'],
    cycles:[tr('Ciclos abiertos','Open cycles'),p=>p.cycles_open,'cycles','open'],
    tasks:[tr('Tareas abiertas','Open tasks'),p=>p.tasks?.open,'tasks','open'],
    total:['Blueprints',p=>p.blps?.total,'blueprints','all'],
    issues:[tr('Incidencias abiertas','Open issues'),p=>p.issues_open,'issues','open']
  }
  const [label,access,kind,filter]=info[field]
  const rows=S.projects.map(p=>({p,v:p.present===false?null:access(p)??null}))
  const ordered=rows.slice().sort((a,b)=>(b.v??-1)-(a.v??-1))
  const limit=Math.max(6,st.portfolioLimit||6),shown=ordered.slice(0,limit)
  const table=st.portfolioMode==='table'
  const chosen=ordered.find(x=>x.p.id===st.portfolioId)||shown[0]
  if(!chosen)return notice(tr('No se recibieron proyectos.','No projects returned.'),true)
  const {p,v}=chosen
  if(!shown.includes(chosen))shown.push(chosen)
  const max=Math.max(1,...rows.map(x=>x.v||0))
  const figures=shown.map(x=>{
    const name=x.p.name
    const attrs='data-pick-project="'+esc(x.p.id)+'" aria-pressed="'+(x===chosen)+'" aria-label="'+esc(name+' · '+label+' · '+(x.v??tr('Sin datos','No data')))+'"'
    return table?'<tr><th scope="row"><button class="rowpick" '+attrs+'>'+esc(name)+'</button></th><td>'+fmt(x.v)+'</td></tr>':
      '<button class="projectbar" '+attrs+'><span>'+esc(name)+'</span><span class="rail '+(x.v==null?'undefined':'')+'" aria-hidden="true"><i style="width:'+((x.v||0)/max*100)+'%"></i></span><b>'+fmt(x.v)+'</b></button>'
  }).join('')
  const available=p.id===BASE||!!SCOPED[p.id]
  const records=available&&kind!=='issues'?selectScoped(E.values(),kind,p.id).filter(e=>filter==='all'||e.raw.status===filter):[]
  const action=kind==='issues'?'<button class="btn-ghost" data-issuego="'+esc(p.id)+'">'+tr('Ver incidencias','View issues')+'</button>':jumpInventory(kind,p.id,filter,tr('Abrir inventario','Open inventory'))
  const entry=records.slice(0,3).map(e=>'<button class="wb-record btn-secondary" title="'+esc(e.sub||e.raw.title||e.raw.status||'')+'" data-go="'+esc(e.id)+'"><small>'+esc(e.scope.cycle===e.name?'':e.scope.cycle||'')+' '+esc(e.name)+'</small><b>'+esc(e.sub||e.raw.title||e.raw.status)+'</b></button>').join('')
  const request=p.present===false?notice(tr('Proyecto ausente','Missing project')):!available&&kind!=='issues'&&token?'<button class="btn-secondary" data-drill="'+esc(p.id)+'">'+tr('Cargar detalle','Load details')+'</button>':''
  return `<section data-widget="activity" class="panel wb-activity"><div class="between"><h2>${tr('Actividad por proyecto','Project activity')}</h2>
  <div class="row"><select id="wb-field" aria-label="${tr('Indicador','Metric')}">${Object.entries(info).map(([k,[v]])=>'<option value="'+k+'" '+(k===field?'selected':'')+'>'+esc(v)+'</option>').join('')}</select>
  <button class="btn-secondary" id="wb-table">${table?tr('Ver barras','Show bars'):tr('Ver tabla','Show table')}</button></div></div>
  <p class="tiny muted">${shortCoverage(c[field])} · ${tr('— Sin dato','— Not supplied')}</p>
  <div class="wb-split"><div class="wb-plots">${table?'<table><caption>'+label+'</caption><thead><tr><th>'+tr('Proyecto','Project')+'</th><th>'+tr('Valor','Value')+'</th></tr></thead><tbody>'+figures+'</tbody></table>':figures}
  ${ordered.length>6?'<button class="btn-ghost" id="wb-limit">'+(limit>=ordered.length?tr('Mostrar menos','Show less'):tr('Ver todos','Show all')+' ('+ordered.length+')')+'</button>':''}</div>
  <section class="wb-detail" id="wb-detail" tabindex="-1" aria-labelledby="wb-selected">
  <span class="eyebrow">${tr('Selección','Selection')}</span><div class="between"><h3 id="wb-selected">${esc(p.name)}</h3>${preview(pid(p.id))}</div>
  <strong>${fmt(v)} · ${label}</strong>${entry}
  ${v===0?'<p class="tiny">'+tr('Sin casos reportados','No cases reported')+'</p>':v==null?'<p class="tiny">'+tr('No se recibió el recuento.','Count not supplied.')+'</p>':''}
  ${available&&kind!=='issues'?'<p class="tiny">'+tr('Incluidos','Included')+' '+records.length+' · '+tr('Visibles','Shown')+' '+Math.min(3,records.length)+'</p>':''}
  <div class="row">${request}${p.present!==false?action:''}</div>
  <div class="between">${btn(pid(p.id),tr('Ver proyecto','Open project'),'button')}<button class="btn-ghost" id="wb-return">${tr('Volver a la fila','Back to row')}</button></div></section></div></section>`
}
function priorityStrip(c){
  const b=c.blocked,r=S.intervention.decision_requests
  return `<section class="wb-alert ${b.value>0?'attention-active':''}" data-fixed=""><div>
    <strong>${b.value==null?tr('Bloqueos sin recuento','Blocker count unavailable'):fmt(b.value)+' '+(b.value===1?tr('BLP bloqueado conocido','known blocked blueprint'):tr('BLP bloqueados conocidos','known blocked blueprints'))}</strong>
    <span>${shortCoverage(b)} · ${r?.available?tr('Decisiones','Decisions')+' '+fmt(r.count):tr('Solicitudes de decisión sin fuente','Decision requests unavailable')}</span>
    </div>${btn('attention',tr('Revisar','Review'),'button')}</section>`
}
function savedCase(){try{return JSON.parse(localStorage.getItem('arqux:last-case:'+BASE)||'null')}catch{return null}}
function resumeCaseCard(){const c=savedCase();if(!c||!E.has(c.id))return '';const en=E.get(c.id),st=en?.raw?.status||'';const diff=c.status&&st&&c.status!==st?tr('Cambió desde tu última consulta:','Changed since your last visit:')+' '+c.status+' → '+st:tr('Sin un punto de comparación confirmado; puedes retomarlo donde lo dejaste.','No confirmed comparison point; you can pick it up where you left it.');return `<section class="panel section" data-resume-case><div class="between"><div><div class="eyebrow">${esc(tr('Retomar','Resume'))}</div><h2>${esc(en.name||c.id)}</h2><p class="small muted">${esc(diff)}</p></div><button class="btn-secondary" data-go="${esc(c.id)}">${esc(tr('Retomar','Resume'))}</button></div></section>`}
function home(){
  const c=workspaceCounts()
  const strip=priorityStrip(c)
  const views=viewTabs(tr('Vistas de inicio','Home views'),[['overview',tr('Indicadores','Indicators')],['projects',tr('Proyectos','Projects')]],'data-view',cur().view)
  const k=(field,l)=>`<button class="metric" data-widget="${field}" data-field="${field}"><span class="label">${l}</span><strong class="num">${fmt(c[field].value)}</strong><span class="note">${shortCoverage(c[field])}</span></button>`
  const indicators=`<div class="grid metrics packing-grid" data-indicators="kpis" data-widget="numbers">
    ${metric('home',S.projects.length,tr('Proyectos','Projects'),tr('Incluidos en el espacio','Included in workspace')).replace('div class="metric static-metric"','button data-view="projects" data-widget="projects" class="metric"').replace(/<\/div>$/,'</button>')}
    ${k('cycles',tr('Ciclos abiertos','Open cycles'))}${k('total','Blueprints')}${k('tasks',tr('Tareas abiertas','Open tasks'))}
    ${metric('governance',W.health.pass,tr('Controles aprobados','Passed checks'),tr('Alertas','Warnings')+' '+fmt(W.health.warn)+' · '+tr('Fallos','Failures')+' '+fmt(W.health.fail))}
  </div>`
  const headingHtml=heading(tr('Espacio de trabajo','Workspace'),tr('Inicio','Home'),'',btn('compare',tr('Comparar proyectos','Compare projects')))
  const hidden=UI.prefs.workbench.groups['home-overview.sections']?.hidden||[]
  const activity=hidden.includes('activity')?'<section class="panel" data-widget="activity"><h2>'+tr('Actividad por proyecto','Project activity')+'</h2></section>':projectActivity(c)
  const session=hidden.includes('sessions')?'<section class="panel sessions"><h2>'+tr('Sesiones','Sessions')+'</h2></section>':sessionPanel('workspace')
  const registry=namedSection('registry',tr('Registro del espacio','Workspace registry'),facts({[tr('Proyectos listados','Listed projects')]:W.registered_projects,'Meta-brain':W.meta_brain_projects,[tr('Raíces gobernadas','Governed roots')]:W.governed_roots,[tr('Subproyectos','Subprojects')]:W.nested_projects}),btn('sources',tr('Ver fuentes','View sources'),'btn-ghost'))
  return '<div class="home">'+headingHtml+views+strip+resumeCaseCard()+'<div role="tabpanel">'+(cur().view==='projects'?projectsBody():indicators+activity+session+registry+glossaryPanel())+'</div></div>'
}
function attentionProjects(){
  return '<section class="panel" data-fixed=""><h2>'+tr('Cobertura por proyecto','Coverage by project')+'</h2>'+
  S.projects.filter(p=>p.blps?.blocked!==0).map(p=>{
    const n=p.blps?.blocked,loaded=p.id===BASE?S.blps.filter(b=>b.status==='blocked').length:PI[p.id]?.attention?.blocked_list?.length
    const load=token&&p.present!==false&&p.id!==BASE&&!PI[p.id]?'<button class="btn-secondary" data-load-att="'+esc(p.id)+'">'+tr('Cargar','Load')+'</button>':''
    return '<div class="between wb-atrow"><strong>'+esc(p.name)+'</strong><span>'+fmt(loaded)+' / '+fmt(n)+' '+tr('incluidos','included')+'</span>'+load+(PI[p.id]?.error?'<button class="btn-secondary" data-load-att="'+esc(p.id)+'">'+tr('Reintentar','Retry')+'</button>':'')+jumpInventory('blueprints',p.id,'blocked',tr('Investigar','Inspect'))+'</div>'
  }).join('')+'<p class="tiny muted">'+tr('Se incluyen hasta ocho por lectura de proyecto. Abre su inventario para consultar el resto.','Project summaries include up to eight. Open the inventory for the remaining records.')+'</p></section>'
}

function projectTable(ps,limit=false){let rows=ps.map(p=>`<tr class="${p.parent?'subrow':''}"><td><div class="tabletitle"><span class="avatar ${p.present===false?'warn':''}" aria-hidden="true">${esc(p.name.slice(0,1).toUpperCase())}</span><button data-go="${esc(pid(p.id))}">${p.parent?'↳ ':''}${esc(p.name)}<span class="sub">${p.parent?`${uiText("Subproyecto de")} `+esc(p.parent):p.sandbox?'Sandbox':p.registered===true?uiText("Registrado"):p.registered===false?uiText("No registrado"):uiText("Registro desconocido")}</span></button></div></td><td class="numcell">${fmt(p.cycles_open)} / ${fmt(p.cycles)}</td><td class="numcell">${fmt(p.blps?.blocked)}</td><td class="numcell">${fmt(p.agents)}</td><td class="numcell">${fmt(p.issues_open)}</td><td>${pill(statusP(p))}</td><td>${preview(pid(p.id))}</td></tr>`).join('');return `<div class="tablewrap"><table><thead><tr><th>${uiText("Proyecto / alcance")}</th><th>${uiText("Ciclos a./total")}</th><th>${uiText("BLP blocked")}</th><th>${uiText("Agentes")}</th><th>Issues</th><th>${uiText("Detalle")}</th><th></th></tr></thead><tbody>${rows||`<tr><td colspan="7">${uiText("Sin coincidencias")}</td></tr>`}</tbody></table></div>`}
function filters(options,placeholder=uiText("Filtrar registros…")){return `<div class="filters"><input type="text" id="filterQ" aria-label="${uiText("Buscar en esta colección")}" placeholder="${esc(placeholder)}" value="${esc(cur().q)}"><select id="filterState" aria-label="${uiText("Filtrar estado")}">${options.map(([v,l])=>`<option value="${esc(v)}" ${cur().filter===v?'selected':''}>${esc(l)}</option>`).join('')}</select><span class="grow"></span><span class="tiny muted">${uiText("Snapshot · sin filas inventadas")}</span></div>`}
function hierarchy(rows){const pending=new Map(rows.map(p=>[p.id,p])),out=[];function visit(p){if(!pending.has(p.id))return;pending.delete(p.id);out.push(p);for(const x of [...pending.values()])if(x.parent===p.id)visit(x)}for(const p of rows)if(!p.parent||!pending.has(p.parent)&&!rows.some(x=>x.id===p.parent))visit(p);for(const p of pending.values())visit(p);return out;}
function projectsBody(){let q=cur().q.toLowerCase(),f=cur().filter,ps=S.projects.filter(p=>(p.name+' '+(p.parent||'')).toLowerCase().includes(q)&&(f==='all'||f==='nested'&&p.nested||f==='missing'&&p.present===false||f==='partial'&&p.completeness==='partial'||f==='registered'&&p.registered===true||f==='unregistered'&&p.registered===false||f==='open'&&p.cycles_open>0||f==='blocked'&&p.blps?.blocked>0));return projectStats(ps)+`<section data-widget="listing" class="panel flush wb-flow">${filters([['all',uiText("Todos")],['open',uiText("Ciclos abiertos")],['blocked',uiText("Con bloqueo")],['nested',uiText("Anidados")],['registered',uiText("Registrados")],['unregistered',uiText("No registrados")],['missing',uiText("Ausentes")],['partial',uiText("Detalle parcial")]],uiText("Buscar proyecto o padre…"))}<div class="scrollhint">${ps.length} ${uiText("de")} ${S.projects.length} registros incluidos · — = no suministrado</div>${projectTable(hierarchy(ps))}</section>`}
// 'projects' page removed (Inicio is unique): projectsBody() is shared by
// the Proyectos ficha inside Inicio only.
function attention(){
  UI.openBlocks=UI.openBlocks||new Set();UI.dismissed=UI.dismissed||new Set();
  const projName=id=>id===BASE?BASE:(S.projects.find(p=>p.id===id)?.name||id);
  const rows=[];
  for(const b of S.blps.filter(b=>b.status==='blocked'))rows.push({project:BASE,projectName:BASE,id:b.id,cycle:b.cycle,title:b.title,origin:'blueprint.list',go:bid(b.cycle,b.id),cycleGo:cid(b.cycle)});
  const consulted=[BASE];
  for(const [name,ind] of Object.entries(PI)){
    if(name===BASE||!ind||ind.error||ind.state==='loading'||!S.projects.some(p=>p.id===name))continue;
    consulted.push(name);
    for(const b of ind.attention?.blocked_list||[])rows.push({project:name,projectName:projName(name),id:b.id,cycle:b.cycle,title:b.title,origin:'indicators.project',go:sbid(name,b.cycle,b.id),cycleGo:scid(name,b.cycle)});
  }
  const ordered=sortAttention([...new Map(rows.map(r=>[JSON.stringify([r.project,r.cycle,r.id]),r])).values()]),key=r=>JSON.stringify([r.project,r.cycle,r.id]),hidden=new Set(ordered.filter(r=>UI.dismissed.has(key(r))).map(key));
  const reported=S.projects.every(p=>typeof p.blps?.blocked==='number')?S.projects.reduce((s,p)=>s+p.blps.blocked,0):null;
  const counts=attentionCounts(reported,ordered.map(r=>({key:key(r)})),hidden);
  const visible=ordered.filter(r=>UI.showHidden||!UI.dismissed.has(key(r)));
  const gvis=groupIntervention({rows:visible.map(r=>({...r,type:'block'})),decisionRequests:S.intervention.decision_requests});
  const incompleteRows=Object.entries(PI).filter(([nm,ind])=>ind&&(ind.error||ind.state==='loading')).map(([nm])=>({project:nm,projectName:projName(nm),id:nm,type:'incomplete',title:uiText('Lectura de proyecto incompleta')}));
  const confidence=[...S.drift].sort((a,b)=>String(a.id).localeCompare(String(b.id),'es'));
  const coverage=attentionCoverage(counts.loaded,counts.reported,consulted)+(counts.reported!=null&&counts.loaded<counts.reported?` ${uiText("· cobertura parcial: el detalle de cada proyecto se incluye al cargarlo")}`:'');
  const card=r=>{const k=key(r),open=UI.openBlocks.has(k),hasGo=E.has(r.go),hasCycle=E.has(r.cycleGo);return `<div class="attention ${open?'open':''}">${icon('alert')}<div class="grow"><button class="blkhead" data-expand="${esc(k)}"><h3>${esc(r.id)} · ${esc(r.title||uiText("Sin título"))}</h3><p class="small muted">${esc(r.projectName)} ${uiText("· Bloqueo reportado · Causa no suministrada ·")} ${open?'▾':'▸'}</p></button><button class="btn-icon" data-dismiss="${esc(k)}" aria-label="${UI.dismissed.has(k)?uiText("Restaurar en vista"):uiText("Ocultar de esta vista")}" title="${uiText("Solo vista, sin mutación")}">×</button></div>${open?`<div class="blkact"><p class="tiny muted">${uiText("Entidad")} ${esc(r.id)} ${uiText("· Proyecto")} ${esc(r.projectName)} ${uiText("· Ciclo")} ${esc(r.cycle)} ${uiText("· Categoría bloqueo reportado · Causa no suministrada · Origen")} ${esc(r.origin)}</p><p class="small"><b>${uiText("Siguiente acción:")}</b> ${uiText("revisar el contrato y su evidencia; acción automática no determinada con los datos disponibles.")}</p><div class="row">${hasGo?btn(r.go,uiText("Abrir")):`<button class="btn-secondary" data-drill="${esc(r.project)}" data-then="${esc(r.go)}">${uiText("Cargar proyecto")}</button>`}${hasCycle?btn(r.cycleGo,`${uiText("Ciclo")} `+esc(r.cycle),'btn-ghost'):''}${hasGo?`<button class="btn-secondary" data-srcview="${esc(r.go)}">${uiText("Registro original")}</button><button class="btn-ghost" data-locate-map="${esc(r.go)}">${esc(uiText('Localizar en el mapa'))}</button>`:''}${hasCycle?`<button class="btn-secondary" data-focus="${esc(r.cycleGo)}">${uiText("Contexto del ciclo")}</button>`:''}</div><p class="tiny muted" style="margin-top:8px">${uiText("Diagnóstico de solo lectura — ninguna acción muta governance. Escalar requiere un gobernador vía MCP.")}</p></div>`:''}</div>`;};
  return heading(uiText("Intervención y diagnóstico"),uiText("Tu atención"),uiText("Bloqueos, solicitudes y consistencia. Ocultar solo afecta esta sesión."))+`<div class="grid metrics packing-grid">${metric('attention',S.intervention.decision_requests?.available?S.intervention.decision_requests.count:'—',uiText("Solicitudes de decisión"),glosario('HUMAN'))}${metric(null,S.intervention.in_progress_blps,uiText("Blueprints en progreso"),uiText("Trabajo reportado en curso"),'warntext')}${metric(null,counts.reported,uiText("Blueprints bloqueados reportados"),glosario('BLP'),'warntext').replace('data-go="blueprints"','data-filter-go="blueprints" data-status="blocked"')}${metric('sources',S.drift.length,uiText("Señales de consistencia"),uiText("No equivalen a decisiones humanas"))}${metric('issues',A.issues_open,`${uiText("Incidencias abiertas ·")} `+BASE,uiText("Separados de intervención"))}</div>${attentionProjects()}<div class="grid columns"><div>${namedSection('requests',uiText("Solicitudes de decisión"),notice(`${uiText("Solicitudes de decisión:")} ${S.intervention.decision_requests?.available?fmt(S.intervention.decision_requests.count):uiText("no disponibles")}. ${esc(S.intervention.decision_requests?.reason||uiText("La fuente no permite confirmarlas; se muestran los bloqueos conocidos."))}`,true))}${namedSection('blockers',uiText("Bloqueos reportados"),`<p class="small muted">${counts.loaded} ${uiText("cargados ·")} ${visible.length} ${uiText("visibles ·")} ${counts.hidden} ${uiText("marcados para ocultar")}</p><button class="btn-secondary" data-act="show-hidden">${UI.showHidden?uiText("No mostrar ocultos"):uiText("Mostrar ocultos (")+counts.hidden+')'}</button>`+(gvis.decisionsUnavailable?`<p class="tiny muted" data-decisions-source>${esc(tr('Decisiones sin fuente','Decisions without source'))}: ${esc(tr('la lectura no habilita el recuento de aprobaciones; consulta el contrato.','this reading does not expose approval counts; check the contract.'))}</p>`:'')+(gvis.blocks.map(g=>`<h3 class="small">${esc(g.label)} · ${g.items.length}</h3>`+g.items.map(card).join('')).join('')+(incompleteRows.length?`<h3 class="small">${esc(tr('Lecturas incompletas','Incomplete reads'))} · ${incompleteRows.length}</h3>`+incompleteRows.map(r=>`<div class="attention"><div class="grow"><b>${esc(r.projectName)}</b> <span class="tiny muted">${esc(tr('lectura fallida o en curso — no equivale a ausencia','read failed or in progress — not equal to absence'))}</span></div><button class="btn-secondary" data-drill="${esc(r.project)}">${esc(tr('Reintentar','Retry'))}</button></div>`).join(''):'')||notice(attentionEmpty(counts.reported,counts.hidden),true))+`<p class="tiny muted" style="margin-top:8px">${esc(coverage)}</p>`)}</div>${confidencePanel(confidence,{compact:true})}</div>`;
}
function tabsFor(e){const id=e?.id||'';if(id.startsWith('p:'))return [['overview',uiText("Resumen")],['coordination',uiText("Coordinación")],['content',uiText("Contenido")],['relations',uiText("Relaciones")],['credentials',uiText("Credenciales")],['grants',uiText("Autorizaciones")]];if(id.startsWith('cycle:')||id.startsWith('blp:')||id.startsWith('task:'))return [['overview',uiText("Resumen")],['content',uiText("Contenido")],['relations',uiText("Relaciones")]];if(id.startsWith('identity:'))return [['overview',uiText("Resumen")],['contract',uiText("Contrato")],['relations',uiText("Relaciones")]];if(id.startsWith('skill:'))return [['overview',uiText("Resumen")],['content',uiText("Contenido")],['relations',uiText("Relaciones")]];if(id.startsWith('content:'))return [['content',uiText("Contenido")]];if(id.startsWith('event:'))return [['overview',uiText("Resumen")],['relations',uiText("Relaciones")]];return [['overview',uiText("Resumen")],['relations',uiText("Relaciones")]]}
// Barra de vistas homologada: role=tablist/tab + aria-selected (auditoría W-1).
/* §spec.2: viewTabs es el ÚNICO conmutador de «pestañas de contenido». Los ids
 * vt-* habilitan la navegación por flechas del keydown global (usa n.id para
 * re-enfocar la pestaña activada). */
const viewTabs=(label,items,attr,current)=>`<div class="viewbar" role="tablist" aria-label="${esc(label)}">${items.map(([v,l,extra=''])=>`<button role="tab" id="vt-${attr.replace(/^data-/,'')}-${esc(v)}" ${attr}="${esc(v)}" aria-selected="${current===v}" class="${current===v?'active':''}"${extra}>${l}</button>`).join('')}</div>`;
function viewbar(e){const tabs=tabsFor(e);if(!tabs.some(([v])=>v===cur().view))cur().view='overview';return viewTabs(uiText("Vistas del detalle"),tabs,'data-view',cur().view)}
/* §spec.2: «Subir» se retira del entityHead — la posición en jerarquía la cubre
 * el breadcrumb (mecanismo único por nivel). Jerarquía fija §spec.1:
 * [secondary][secondary][ghost]* — sin .btn-primary (ninguna acción domina una
 * vista de detalle; CA-02 permite cero primarias). */
function entityHead(e,sub){return heading(e.type==='folder'?uiText("Proyecto"):e.type==='clock'?uiText("Ciclo / sesión"):e.type==='file'?uiText("Entidad de trabajo"):uiText("Detalle de entidad"),e.name,sub||e.sub||e.source||'',`<button class="btn-secondary" data-favorite="${esc(e.id)}">${icon('star')} ${UI.favorites.includes(e.id)?uiText("Quitar favorito"):uiText("Favorito")}</button><button class="btn-secondary" data-new="${esc(e.id)}">${uiText("Abrir en pestaña +")}</button>${mcpCmd(e)?`<button class="btn-ghost" data-mcp="${esc(e.id)}" title="${uiText("Copiar referencia de lectura (no ejecuta)")}">${uiText("⧉ Copiar contexto")}</button>`:''}<button class="btn-ghost" data-act="toggle-source" aria-expanded="${cur().sourceOpen?'true':'false'}">${cur().sourceOpen?uiText("Ocultar registro original"):uiText("Ver registro original")}</button>`)+viewbar(e)}
function configCommand(row){return `config.set(name="${row.name}", value=${JSON.stringify(row.value)}, review=true)`}
function configRow(name){const r=resource('config:list');const list=Array.isArray(r?.data?.params)?r.data.params:[];return list.find(x=>x.name===name)||null}
function configInputValue(name){const el=document.querySelector(`[data-cfg-input="${CSS.escape(name)}"]`);if(!el)return undefined;if(el.type==='checkbox')return el.checked;if(el.dataset.cfgType==='int')return parseInt(el.value,10);if(el.dataset.cfgType==='float')return parseFloat(el.value);return el.value}
async function saveConfig(name){const row=configRow(name);if(!row)return;const v=configInputValue(name);if(v===undefined||Number.isNaN(v)){announce(uiText('Valor inválido para')+' '+name);return}try{await apiPost(token,'config_set',{name,value:v});announce(uiText('Guardado:')+' '+name);READ.retry('config:list');render()}catch(e){announce(uiText('Rechazado:')+' '+String(e?.message||e))}}
async function resetConfig(name){try{await apiPost(token,'config_set',{name,reset:true});announce(uiText('Restablecido:')+' '+name);READ.retry('config:list');render()}catch(e){announce(uiText('Rechazado:')+' '+String(e?.message||e))}}
async function copyConfigCommand(name){const row=configRow(name);if(!row)return;const cmd=configCommand(row);try{await navigator.clipboard.writeText(cmd);announce(uiText('Comando copiado:')+' '+name)}catch{announce(cmd)}}
function cfgOriginLabel(o){return {file:uiText("archivo"),env:uiText("entorno"),default:uiText("por defecto"),error:uiText("inválido")}[o]||o||'—'}
function cfgInput(p){
  const dis=p.locked||!p.editable?' disabled':'',id=`cfg-${p.name}`;
  if(p.type==='bool')return `<input type="checkbox" id="${esc(id)}" data-cfg-input="${esc(p.name)}" data-cfg-type="bool"${p.value===true?' checked':''}${dis}>`;
  if(p.type==='int'||p.type==='float')return `<input type="number" step="${p.type==='int'?'1':'any'}"${p.min!==undefined?` min="${esc(p.min)}"`:''}${p.max!==undefined?` max="${esc(p.max)}"`:''} id="${esc(id)}" data-cfg-input="${esc(p.name)}" data-cfg-type="${esc(p.type)}" value="${esc(p.value)}"${dis}>`;
  return `<input type="text" id="${esc(id)}" data-cfg-input="${esc(p.name)}" data-cfg-type="str" value="${esc(p.value)}"${dis}>`;
}
function cfgDetail(p){
  const editable=p.editable&&!p.locked;
  const range=(p.min!==undefined||p.max!==undefined)?` · ${uiText("rango")} ${esc(p.min??'')}…${esc(p.max??'')}`:'';
  const flags=`${p.hot_reload===false?` <span class="pill">${uiText("requiere reinicio")}</span>`:''}${p.locked?` <span class="pill">${uiText("bloqueado")}</span>`:''}`;
  const editor=editable
    ?`<div class="cfg-edit-row">${cfgInput(p)}<button class="btn-primary" data-cfg-save="${esc(p.name)}">${uiText("Guardar")}</button>${p.origin==='file'?`<button class="btn-secondary" data-cfg-reset="${esc(p.name)}">${uiText("Restablecer")}</button>`:''}</div>`
    :`<div class="cfg-cmd"><code>${esc(configCommand(p))}</code> <button class="btn-ghost" data-cfg-copy="${esc(p.name)}">${uiText("Copiar comando")}</button></div><p class="tiny muted">${uiText("Aprobación en el transporte de revisión (MCP/desktop) ·")} <code>handler.how_to(topic='configuracion')</code></p>`;
  return `<div class="cfg-detail"><div class="cfg-detail-head"><code>${esc(p.name)}</code>${flags}</div><p class="small">${esc(p.description||'')}</p>${editor}<p class="tiny muted">${uiText("Origen:")} ${esc(cfgOriginLabel(p.origin))} · ${uiText("tipo:")} ${esc(p.type)}${range} · ${uiText("por defecto:")} ${esc(String(p.default))}</p></div>`;
}
function configSettings(){
  const key='config:list',head=uiText("Configuración runtime");
  if(!token)return namedSection('runtime-config',head,notice(uiText("La configuración requiere lectura viva autorizada."),true));
  const r=resource(key,()=>apiCall(token,'config_list'));
  if(r.state==='loading')return namedSection('runtime-config',head,notice(uiText("Consultando configuración…"),true));
  if(r.state==='error')return namedSection('runtime-config',head,`<div class="notice" role="status">${uiText("No se pudo leer la configuración:")} ${esc(String(r.error||''))} <button class="btn-secondary" data-retry="${esc(key)}">${uiText("Reintentar")}</button></div>`);
  const data=r.data||{},params=Array.isArray(data.params)?data.params:[];
  if(!params.length)return namedSection('runtime-config',head,notice(uiText("config.list no devolvió parámetros; la ausencia no está confirmada."),true));
  const q=String(cur().cfgQ||'').trim().toLowerCase(),dom=String(cur().cfgDomain||''),only=cur().cfgOverrides===true;
  const domains=[...new Set(params.map(p=>String(p.name||'').split('.')[0]||'otros'))].sort();
  const filtered=params.filter(p=>{
    if(only&&p.origin!=='file')return false;
    if(dom&&String(p.name).split('.')[0]!==dom)return false;
    return !q||(p.name+' '+(p.description||'')).toLowerCase().includes(q);
  });
  const selected=filtered.find(p=>p.name===cur().cfgSel)||filtered[0]||null;
  if(selected)cur().cfgSel=selected.name;
  const dot=p=>`<i class="cfg-dot ${p.origin==='file'?'file':p.origin==='env'?'env':''}" title="${esc(cfgOriginLabel(p.origin))}"></i>`;
  const list=filtered.length
    ?`<div class="knowledge-master-head"><b>${uiText("Parámetros")}</b><span class="tiny muted">${filtered.length} ${uiText("de")} ${params.length} ${uiText("· seleccioná para editar")}</span></div><div class="bp-list knowledge-list">${filtered.map(p=>{const active=p.name===selected?.name;return `<button class="bp-item ${active?'active':''}" data-cfg-sel="${esc(p.name)}" aria-current="${active?'true':'false'}"><span class="bp-item-main"><b>${esc(p.name)}</b><span>${esc(p.description||'')}</span></span><span class="cfg-item-val">${dot(p)}${esc(String(p.value))}</span></button>`}).join('')}</div>`
    :notice(uiText("Ningún parámetro coincide con los filtros; no equivale a ausencia."),true);
  const bar=`<div class="filters knowledge-filters"><label>${uiText("Buscar")}<input type="search" id="cfgQ" value="${esc(cur().cfgQ||'')}" placeholder="${uiText("Nombre o descripción…")}" aria-label="${uiText("Buscar parámetro")}"></label><label>${uiText("Dominio")}<select data-cfg-domain="1"><option value="">${uiText("Todos")}</option>${domains.map(d=>`<option value="${esc(d)}" ${dom===d?'selected':''}>${esc(d)}</option>`).join('')}</select></label><label><input type="checkbox" data-cfg-only="1" ${only?'checked':''}> ${uiText("Solo con override")}</label><span class="tiny muted">${filtered.length} ${uiText("coincidencias /")} ${params.length} ${uiText("cargados")}</span></div>`;
  const detail=selected?cfgDetail(selected):notice(uiText("Seleccioná un parámetro para editarlo."),true);
  return namedSection('runtime-config',head,stamp(r)+bar+`<div class="knowledge-explorer"><div>${list}</div><div>${detail}</div></div>`);
}
function ajustes(){const p=UI.prefs;
const sw=(k,label,pal)=>`<button class="palswatch ${p.palette===k?'active':''}" data-pref-palette="${esc(k)}" title="${esc(label)}"><span class="swdots">${[pal.done,pal.in_progress,pal.open,pal.blocked,pal.rest].map(c=>`<i style="background:${c}"></i>`).join('')}</span><span>${esc(label.split(' — ')[0])}</span><small>${esc(label.split(' — ')[1]||'')}</small></button>`;
const seg=(name,cur,opts)=>`<div class="seg" role="group" aria-label="${esc(name)}">${opts.map(([v,l])=>`<button class="${String(cur)===String(v)?'active':''}" data-pref-seg="${esc(name)}" data-val="${esc(v)}">${esc(l)}</button>`).join('')}</div>`;
const picker=(k,l)=>`<label class="picker"><input type="color" data-pref="${esc(k)}" value="${esc(p[k]||'#142631')}"><span>${esc(l)}</span></label>`;
const preview=`<div data-chart="${uiText("Vista previa de paleta")}">`+donut([{v:8,c:HPAL.done,get l(){return uiText("Hechos")}},{v:5,c:HPAL.in_progress,get l(){return uiText("En curso")}},{v:3,c:HPAL.open,get l(){return uiText("Abiertos")}},{v:2,c:HPAL.blocked,get l(){return uiText("Bloqueados")}}],'8',{rest:{v:4,get l(){return uiText("Otros")}}})+`</div>`;
return heading(uiText("Personalización"),uiText("Ajustes"),uiText("Cambios locales al instante — solo afectan tu vista y se conservan entre sesiones en este equipo. No mutan governance."))+
`<div class="grid columns"><div>
${namedSection('palette',uiText("Paleta de indicadores"),`<p class="tiny muted">${uiText("El acento afecta los estados activos. Si falta contraste se usa el color predeterminado.")}</p><div class="packing-grid palgrid">${Object.entries(PALETTES).map(([k,x])=>sw(k,x.label,x.pal)).join('')}<button class="palswatch ${p.palette==='custom'?'active':''}" data-pref-palette="custom"><span class="swdots"><i style="background:${esc(p.accent)}"></i><i style="background:${esc(p.accent)};opacity:.7"></i><i style="background:${esc(p.accent)};opacity:.45"></i><i style="background:${PALETTES.arqux.pal.done}"></i><i style="background:${PALETTES.arqux.pal.blocked}"></i></span><span>${uiText("Personalizada")}</span><small>${uiText("acento propio")}</small></button></div>${p.palette==='custom'?`<div class="prefrow" style="margin-top:10px">${picker('accent',uiText("Color de acento"))}</div>`:''}`)}
${namedSection('text',uiText("Texto"),`<div class="prefrow"><span>${uiText("Escala")}</span>${seg('scale',p.scale,[['90','90%'],['100','100%'],['110','110%'],['125','125%']])}</div><div class="prefrow"><span>${uiText("Familia")}</span>${seg('family',p.family,[['system',uiText("Sistema")],['serif',uiText("Serifa")],['mono','Mono'],['rounded',uiText("Redonda")]])}</div><p class="tiny muted" style="margin-top:8px">${uiText("La escala agranda todo el contenido (texto y gráficos); la familia cambia la tipografía del portal.")}</p>`)}
${namedSection('theme',uiText("Tinta y tema"),`<div class="prefrow"><span>${uiText("Tema")}</span>${seg('theme',p.theme,[['light',uiText("Claro")],['dark',uiText("Oscuro")]])}</div><div class="prefrow"><span>${uiText("Colores")}</span>${picker('ink',uiText("Tinta principal"))}${picker('muted',uiText("Tinta secundaria"))}</div><p class="tiny muted" style="margin-top:8px">Vacío = el color de fábrica del tema activo.</p>`)}
</div><div>
${namedSection('preview',uiText("Vista previa"),preview+`<p class="tiny muted" style="text-align:center">${uiText("Dona de muestra con la paleta activa.")}</p>`,`<button class="btn-secondary" data-act="reset-prefs">${uiText("Restablecer apariencia")}</button>`)}
${namedSection('persistence',uiText("Persistencia"),notice(uiText("Restablecer conserva el idioma y la distribución. Consulta el estado de guardado en Opciones."),true))}
</div></div>${configSettings()}`}
function projectVision(e,p,ind){const subs=S.projects.filter(x=>x.parent===p.id);
const att=Object.entries({b:ind.attention?.blocked_blps,i:ind.attention?.issues_open,c:ind.cycles?.inconsistent});
const attPart=att.some(([,v])=>typeof v!=='number');
// Compact attention strip (Architect directive): homologated signal chips —
// dot + number + label, one line — instead of a 3-donut tray. Prominence
// comes from position (always first), not size.
const asig=(v,l,c,attr)=>`<button class="attnsig btn-secondary" ${attr}><i style="background:${c}"></i><b>${fmt(v)}</b><span>${esc(l)}</span></button>`;
// Single template: id resolvers collapse by data — scid/bid equal cid/bid
// when p.id===BASE, and colId resolves the right collection id for both.
const eid=c=>scid(p.id,c),bid2=c=>sbid(p.id,c.cycle,c.id),sig=(s,go)=>`<button class="signal"${go?` data-go="${esc(go)}"`:''}>${icon('alert')}<div class="grow">${s}</div></button>`;
const bSegs=[{v:ind.blueprints?.done,c:HPAL.done,get l(){return uiText("Hechos")}},{v:ind.blueprints?.in_progress,c:HPAL.in_progress,get l(){return uiText("En curso")}},{v:ind.blueprints?.blocked,c:HPAL.blocked,get l(){return uiText("Bloqueados")}}];
const bRest=remaining(ind.blueprints,bSegs);
const tSegs=[{v:ind.tasks?.done,c:HPAL.done,get l(){return uiText("Hechas")}},{v:ind.tasks?.open,c:HPAL.open,get l(){return uiText("Abiertas")}},{v:ind.tasks?.blocked,c:HPAL.blocked,get l(){return uiText("Bloqueadas")}}];
const tRest=remaining(ind.tasks,tSegs);
const cSegs=[{v:ind.cycles?.open,c:HPAL.warn,get l(){return uiText("Abiertos")}},{v:ind.cycles?.closed==null||ind.cycles?.inconsistent==null?null:ind.cycles.closed-ind.cycles.inconsistent,c:HPAL.closed,get l(){return uiText("Cerrados")}},{v:ind.cycles?.inconsistent,c:HPAL.blocked,get l(){return uiText("Cierre inc.")}}];
const cycleList=ind.cycles?.list||[];
const selCycle=(()=>{const s=cur().selCycle;if(s&&cycleList.some(c=>c.id===s))return s;return (cycleList.find(c=>c.status==='open')||cycleList[cycleList.length-1])?.id||null})();
if(selCycle)cur().selCycle=selCycle;
const track=cycleList.map(c=>`<button data-cycle-pick="${esc(c.id)}" aria-pressed="${c.id===selCycle}" class="${c.id===selCycle?'sel ':''}${c.status==='open'?'open':c.inconsistent?'inconsistent':''}" title="${esc(c.id)} · ${esc(c.inconsistent?'inconsistente':c.status)}">${esc(c.id.replace('CYCLE-',''))}</button>`).join('');
const cycleBlps=selCycle?selectScoped(E.values(),'blueprints',p.id,selCycle):[];
const cycleBlpList=cycleBlps.length?`<div class="cycle-blps">${cycleBlps.map(b=>`<button class="cycle-blp" data-go="${esc(b.id)}"><span><b>${esc(b.name)}</b>${b.sub?`<small>${esc(b.sub)}</small>`:''}</span>${statusIcon(b.raw?.status||uiText("Reportado"))}</button>`).join('')}</div>`:notice(selCycle?uiText("Sin BLPs incluidos para el ciclo seleccionado."):uiText("Sin ciclos documentados."),true);
const blockedRows=(ind.attention?.blocked_list||[]).map(b=>{const id=bid2(b),lbl=`${b.id} · ${b.title||uiText("sin título")}`,sub=`${b.cycle} ${uiText("· estado bloqueado")}`;return sig(`<div><b>${esc(lbl)}</b><small>${esc(sub)}</small></div>`,E.has(id)?id:null)}).join('');
const driftRows=confidenceCards(ind.drift||[],{compact:true});
return `<div class="attnstrip section"><div class="attnrow">${asig(att[0][1],uiText("Contratos bloqueados"),HPAL.fail,`data-status="blocked" data-filter-go="${esc(colId('blueprints',p.id))}"`)}${asig(att[1][1],uiText("Incidencias abiertas"),HPAL.warn,`data-issuego="${esc(p.id)}"`)}${asig(att[2][1],uiText("Ciclos inconsistentes"),HPAL.open,`data-go="${esc(colId('cycles',p.id))}"`)}<span class="attnnote">${attPart?`${uiText("Cobertura parcial ·")} `:''}${uiText("Señales reportadas — no equivalen a decisiones humanas")}</span></div></div>
<div class="packing-grid donuts section">${orderHtml('project',{blueprints:donutCard('Blueprints',donut(bSegs,fmt(ind.blueprints?.total),{rest:bRest}),`${fmt(ind.blueprints?.total)} documentados`,colId('blueprints',p.id)),tasks:donutCard(uiText("Tareas"),donut(tSegs,fmt(ind.tasks?.total),{rest:tRest}),`${fmt(ind.tasks?.total)} documentadas`,colId('tasks',p.id)),cycles:donutCard(uiText("Ciclos"),donut(cSegs,fmt(ind.cycles?.total),{rest:remaining(ind.cycles,cSegs)}),`${fmt(ind.cycles?.total)} documentados`,colId('cycles',p.id)),knowledge:knowledgeCard(p)})}</div>
${sessionPanel('project',p.id)}
<div class="grid columns"><div>${namedSection('progress',uiText("Evolución por ciclo"),`<p class="tiny muted">${uiText("Secuencia ordinal; sin fechas de inicio/cierre suministradas.")} ${!SCOPED[p.id]?uiText("El primer acceso al proyecto carga el detalle vivo de ciclos y BLPs."):''}</p><div class="cycle-picker"><label class="tiny muted" for="cycleSel">${uiText("Ir a ciclo")}</label><select id="cycleSel" data-cycle-select="1" aria-label="${uiText("Elegir ciclo")}">${cycleList.map(c=>`<option value="${esc(c.id)}" ${c.id===selCycle?'selected':''}>${esc(c.id)}${c.status==='open'?` ${uiText("· abierto")}`:''}${c.inconsistent?` ${uiText("· cierre inconsistente")}`:''}</option>`).join('')}</select><span class="tiny muted">${cycleList.length} ciclos</span><button class="btn-ghost" data-go="${esc(colId('cycles',p.id))}">${uiText("Ver todos")}</button></div><div class="cycletrack" data-chart="${uiText("Evolución por ciclo")}">${track||emptyState({title:uiText("Sin ciclos documentados."),what:uiText("Un ciclo agrupa los blueprints y tareas de un periodo de trabajo. Cuando el proyecto registre ciclos aparecerán aquí."),actionLabel:uiText("Ver ciclos"),actionAttrs:'data-go="cycles"'})}</div><div class="legend"><span><i style="background:#167a55"></i>${uiText("Cerrado")}</span><span><i style="background:#2e9c8b"></i>${uiText("Abierto")}</span><span><i style="background:#d49a37"></i>${uiText("Cierre inconsistente")}</span></div><div class="cycle-blps-head"><h3 class="small">${selCycle?`${uiText("BLPs de")} `+esc(selCycle):uiText("BLPs del ciclo")}</h3>${selCycle&&E.has(eid(selCycle))?`<button class="btn-ghost" data-go="${esc(eid(selCycle))}">${uiText("Abrir ciclo")}</button>`:''}</div>${cycleBlpList}`,btn(colId('cycles',p.id),uiText("Inventario"),'btn-ghost'))}${blockedRows?namedSection('blocked',uiText("Bloqueos documentados"),blockedRows):''}${subs.length?`<section class="panel flush"><div class="panelhead"><h2>${uiText("Subproyectos")}</h2></div>${projectTable(subs)}</section>`:''}</div><div>${namedSection('coverage',uiText("Cobertura y gobierno"),`${pill(statusP(p))}${facts({'Registro':p.registered===true?uiText("Sí"):p.registered===false?'No':null,'Presente':p.present===true?uiText("Sí"):p.present===false?'No':null,'Padre':p.parent,'Eventos reportados':ind.events,'Agentes activos':ind.agents,'Versión del brain':ind.brain_version})}${notice(uiText("Los indicadores de este panel provienen de indicators.project — la misma computación que un agente MCP lee."),true)}`,btn('sources',uiText("Fuentes"),'btn-ghost'))}${driftRows?namedSection('warnings',uiText("Avisos de confianza"),driftRows+`<p class="tiny muted" style="margin-top:8px">${uiText("Avisos de confianza — no equivalen a fallos de salud.")}</p>`):''}${namedSection('provenance',uiText("Procedencia"),facts({'Handler':'indicators.project','Ámbito':ind.project?.scope,'Lectura':ind.generated_at,'Nivel':'proyecto'}))}</div></div>`}
/* Credenciales del proyecto — metadatos + gestión humana tipada (BLP-001 CYCLE-24). */
function credentialKindOf(kinds,id){const list=Array.isArray(kinds)?kinds:[];return list.find(k=>k.id===id)||list[0]||null}
function defaultEnvTemplate(tpl,name){return String(tpl||'').replaceAll('{name}',String(name||'CREDENTIAL'))}
function vaultOnboarding(name,extra){const err=cur().credError?`<div class="notice" role="status" id="credError">${esc(cur().credError)}</div>`:'';return namedSection('vault',uiText("Vault no inicializado"),`<div class="notice" role="status">${uiText("El proyecto")} <b>${esc(name)}</b> ${uiText("todavía no tiene vault inicializado. Podés inicializarlo desde este portal como escritura humana same-site; la clave maestra nunca cruza HTTP.")}</div>${err}<div class="row"><button class="btn-primary" data-vault-init="1">${uiText("Inicializar vault")}</button><button class="btn-secondary" data-retry="secrets:${esc(name)}">${uiText("Reintentar")}</button></div><p class="tiny muted">${uiText("Equivalente CLI:")} <code>arqux vault init --path .</code>.</p>`,`<span class="pill warn">${uiText("SIN VAULT")}</span>`)+(extra||'')}
function projectCredentials(e){
  const name=projectOf(e),base=projectPath(S.projects,name);
  const head=heading(uiText("Seguridad del proyecto"),uiText("Credenciales"),uiText("Alta, edición, rotación y baja por tipo. Los valores nunca se muestran; el agente los usa por binding y política."));
  if(!token)return head+notice(uiText("Lectura viva requerida."),true);
  const key='secrets:'+name,vkey='secrets-verify:'+name,kkey='secrets-kinds:'+name;
  const r=resource(key,()=>apiCall(token,'secret_list',{path:base}));
  const vr=resource(vkey,()=>apiCall(token,'secret_verify',{path:base}));
  const kr=resource(kkey,()=>apiCall(token,'secret_kinds',{path:base}));
  if(r.state==='loading')return head+notice(uiText("Consultando credenciales del proyecto…"),true);
  const kinds=Array.isArray(kr.data?.kinds)?kr.data.kinds:[];
  const errMsg=r.state==='error'?String(r.error||''):String(r.data?.code||'');
  if(/VAULT_INDEX_MISSING|vault index/i.test(errMsg))return head+vaultOnboarding(name,verifyCard(vr,vkey));
  if(r.state==='error')return head+`<div class="notice" role="status">${uiText("Credenciales no disponibles:")} ${esc(errMsg)} <button class="btn-secondary" data-retry="${esc(key)}">${uiText("Reintentar")}</button></div>`+verifyCard(vr,vkey);
  const data=r.data||{};
  if(data.code){if(data.code==='VAULT_METADATA_DENIED')return head+`<div class="notice" role="status">${uiText("Metadatos no autorizados para esta identidad. Añadí una regla read_metadata en vault-policy.cortex (TTY).")} <button class="btn-secondary" data-retry="${esc(key)}">${uiText("Reintentar")}</button></div>`;return head+vaultOnboarding(name,verifyCard(vr,vkey))}
  const counts=data.counts||{},entries=Array.isArray(data.entries)?data.entries:[];
  const today=new Date().toISOString().slice(0,10);
  const verify=verifyCard(vr,vkey);
  const form=cur().credForm||'',editName=cur().credEditName||'';
  if(form&&kr.state==='loading')return head+notice(uiText("Cargando catálogo de tipos de credencial…"),true);
  const formEntry=form==='edit'||form==='rotate'?entries.find(x=>x.name===editName):null;
  const formHtml=form?credentialForm(name,form,formEntry,kinds):'';
  const q=(cur().credQ||'').toLowerCase(),f=cur().credFilter||'all';
  const visible=entries.filter(x=>{const hay=(x.name+' '+(x.kind||'')+' '+(Array.isArray(x.tags)?x.tags.join(' '):'')).toLowerCase().includes(q);const st=f==='all'||(f==='disabled'&&x.disabled)||(f==='expiring'&&x.expires_at&&x.expires_at<=today)||(f==='rotation'&&x.rotation_due);return hay&&st});
  const sel=entries.find(x=>x.name===cur().selCred);
  const rows=visible.length?`<div class="bp-list knowledge-list">${visible.map(x=>{const active=x.name===cur().selCred;const expired=x.expires_at&&x.expires_at<=today;const label=x.disabled?uiText("Deshabilitada"):expired?uiText("Vencida"):uiText("Activa");const cls=x.disabled?'fail':expired?'warn':'ok';const meta=[x.kind||'token',x.updated||uiText("sin fecha"),x.expires_at?'vence '+x.expires_at:'',Array.isArray(x.tags)?x.tags.join(', '):''].filter(Boolean).join(' · ');return `<button class="bp-item ${active?'active':''}" data-cred="${esc(x.name)}" aria-current="${active?'true':'false'}"><span class="bp-item-main"><b>${esc(x.name)}</b><span>${esc(meta)}</span></span><span class="pill ${active?'ok':cls}">${active?uiText("Seleccionada"):esc(label)}</span></button>`}).join('')}</div>`:emptyState({title:uiText("Sin credenciales que coincidan con el filtro."),what:uiText("El vaciado está confirmado; no es un error. Puedes crear una credencial nueva o ajustar el filtro."),actionLabel:uiText("Nueva credencial"),actionAttrs:'data-cred-new="1"'});
  const filter=`<div class="filters"><label class="tiny muted" for="credQ">${uiText("Buscar")}</label><input id="credQ" type="search" value="${esc(cur().credQ||'')}" placeholder="${uiText("nombre, tipo o tag")}" aria-label="${uiText("Buscar credencial")}"><label class="tiny muted" for="credFilter">${uiText("Estado")}</label><select id="credFilter" data-cred-filter="1"><option value="all" ${f==='all'?'selected':''}>${uiText("Todos")}</option><option value="disabled" ${f==='disabled'?'selected':''}>${uiText("Deshabilitadas")}</option><option value="expiring" ${f==='expiring'?'selected':''}>${uiText("Vencidas")}</option><option value="rotation" ${f==='rotation'?'selected':''}>${uiText("Rotación sugerida")}</option></select><span class="tiny muted">${visible.length} ${uiText("de")} ${entries.length} ${uiText("incluidas · sin valores")}</span></div>`;
  const listError=`<div class="notice" role="status" id="credError" ${cur().credError?'':'hidden'}>${esc(cur().credError||'')}</div>`;
  const detail=form?'':sel?credentialDetail(sel,kinds):notice(uiText("Seleccioná una credencial para abrir su ficha, o creá una nueva."),true);
  const empty=entries.length?'':notice(uiText("Vault sin credenciales importadas. 0 entradas confirmadas; el portal no inventa filas."),true);
  return head+`<div class="grid metrics packing-grid">${metric('sources',fmt(counts.total),uiText("Credenciales"),uiText("metadatos del proyecto"))}${metric('alert',fmt(counts.disabled),uiText("Deshabilitadas"),'kill switch')}${metric('blueprints',fmt(counts.expiring),uiText("Vencidas"),'vigencia')}${metric('cycles',fmt(counts.rotation_due),uiText("Rotación sugerida"),'revisar')}</div>`+`<div class="grid columns knowledge-capabilities"><div>${namedSection('credentials',uiText("Credenciales"),listError+filter+rows,`<button class="btn-secondary" data-cred-new="1">${uiText("+ Nueva")}</button>`)}${empty}</div><div>${formHtml||detail}${verify}</div></div>`;
}
function credentialForm(project,mode,entry,kinds){
  const isNew=mode==='new',isRotate=mode==='rotate';
  const selectedKind=isNew?(cur().credKind||'token'):(entry?.kind||cur().credEditKind||'token');
  const spec=credentialKindOf(kinds,selectedKind)||{id:selectedKind,fields:[{name:'token',required:true,secret:true,multiline:false}],env_map_default:{token:'{name}'}};
  const title=isNew?uiText("Nueva credencial"):isRotate?`${uiText("Rotar")} `+((entry&&entry.name)||cur().credEditName||'credencial'):`${uiText("Editar")} `+((entry&&entry.name)||cur().credEditName||'credencial');
  const tags=Array.isArray(entry?.tags)?entry.tags.join(', '):'';
  const err=`<div class="notice full" role="status" id="credError" ${cur().credError?'':'hidden'}>${esc(cur().credError||'')}</div>`;
  const kindField=isNew?`<label class="full">${uiText("Tipo")}<select id="credKind" data-cred-kind="1">${(kinds.length?kinds:[{id:'token',description:'API key or single token'}]).map(k=>`<option value="${esc(k.id)}" ${k.id===selectedKind?'selected':''}>${esc(k.id)}${k.description?' — '+esc(k.description):''}</option>`).join('')}</select></label>`:`<label class="full">${uiText("Tipo")}<input id="credKind" value="${esc(selectedKind)}" readonly></label>`;
  const showFields=isRotate?spec.fields.filter(f=>f.secret):spec.fields;
  const fieldsHtml=showFields.map(f=>{const existing=Array.isArray(entry?.fields)&&entry.fields.includes(f.name);const control=f.multiline?`<textarea id="credField-${esc(f.name)}" data-cred-field="${esc(f.name)}" rows="4" autocomplete="off" spellcheck="false" placeholder="${isNew?uiText("PEM / multilínea"):uiText("Dejar vacío para conservar")}"></textarea>`:`<input id="credField-${esc(f.name)}" data-cred-field="${esc(f.name)}" type="${f.secret?'password':'text'}" autocomplete="${f.secret?'new-password':'off'}" spellcheck="false" placeholder="${isNew?(f.required?uiText("Obligatorio"):uiText("Opcional")):uiText("Dejar vacío para conservar")}">`;const clear=(!isNew&&!isRotate&&f.required===false&&existing)?`<label class="tiny muted"><input type="checkbox" data-cred-clear-field="${esc(f.name)}"> limpiar</label>`:'';return `<label class="full">${esc(f.name)} <span class="tiny muted">(${f.required?'obligatorio':'opcional'}${f.secret?` ${uiText("· secreto")}`:''})</span>${clear}${control}</label>`}).join('');
  const envHtml=(!isRotate)?`<details class="full"><summary class="small muted">${uiText("Mapeo a variables de entorno (env_map)")}</summary><div class="grid columns">${spec.fields.map(f=>{const current=entry?.env_map?.[f.name]||'';const ph=defaultEnvTemplate(spec.env_map_default?.[f.name]||('{name}_'+f.name.toUpperCase()),(isNew?(cur().credNameDraft||''):(entry?.name||'')));return `<label>${esc(f.name)} → variable<input data-cred-envmap="${esc(f.name)}" value="${esc(current)}" placeholder="${esc(ph)}" autocomplete="off" spellcheck="false"></label>`}).join('')}</div><p class="tiny muted">${uiText("Vacío usa el valor por defecto del tipo. Variables reservadas (ARQUX_*, PATH, LD_PRELOAD, etc.) son rechazadas.")}</p></details>`:'';
  const metaFields=isRotate?'':`<label>${uiText("Nota")}<input id="credNote" value="${esc(entry?.note||'')}" autocomplete="off"></label><label>Tags<input id="credTags" value="${esc(tags)}" placeholder="deploy, tst" autocomplete="off"></label><label>${uiText("Vence")}<input id="credExpires" type="date" value="${esc(entry?.expires_at||'')}"></label><label>${uiText("Rotación (días)")}<input id="credRotation" type="number" min="0" value="${esc(entry?.rotation_days||'')}"></label>`;
  const nameField=isNew?`<label class="full">${uiText("Nombre")}<input id="credName" value="" autocomplete="off" spellcheck="false" placeholder="JIRA"></label>`:`<input id="credName" type="hidden" value="${esc(entry?.name||cur().credEditName||'')}">`;
  return panel(title,`<div class="cred-form">${err}${kindField}${nameField}${fieldsHtml}${envHtml}${metaFields}<div class="full row"><button class="btn-primary" id="credSave" data-cred-save="1">${isNew?uiText("Crear credencial"):isRotate?uiText("Rotar"):uiText("Guardar cambios")}</button><button class="btn-secondary" data-cred-cancel="1">${uiText("Cancelar")}</button></div><p class="tiny muted full">${uiText("Los valores se cifran en el vault local y nunca se muestran ni se registran. En edición, los campos vacíos conservan su valor actual.")}</p></div>`,`<span class="pill warn">${uiText("ESCRITURA HUMANA")}</span>`);
}
function credentialDetail(sel,kinds){
  const today=new Date().toISOString().slice(0,10),expired=sel.expires_at&&sel.expires_at<=today,state=sel.disabled?uiText("Deshabilitada"):expired?uiText("Vencida"):uiText("Activa");
  const fields=Array.isArray(sel.fields)?sel.fields.join(', '):'';
  const envMap=Object.entries(sel.env_map||{}).map(([field,variable])=>field+' → '+variable).join(' · ');
  const factsHtml=facts({'Nombre':sel.name,'Tipo':sel.kind||'token','Campos':fields||null,'Variables (env_map)':envMap||null,'Estado':state,'Creada':sel.created||null,'Actualizada':sel.updated||null,'Vence':sel.expires_at||null,'Rotación':sel.rotation_due?uiText("Sugerida"):null,'Tags':Array.isArray(sel.tags)&&sel.tags.length?sel.tags.join(', '):null,'Nota':sel.note||null});
  const confirm=cur().credConfirm===sel.name?`<div class="notice" role="status">${uiText("¿Eliminar")} <b>${esc(sel.name)}</b>${uiText("? Esta acción quita la credencial del vault del proyecto.")} <button class="btn-secondary" data-cred-delete-confirm="${esc(sel.name)}">${uiText("Confirmar eliminación")}</button><button class="btn-secondary" data-cred-cancel-delete="1">${uiText("Cancelar")}</button></div>`:'';
  return namedSection('credential',`${uiText("Credencial ·")} `+sel.name,`<div class="section">${factsHtml}</div>${confirm}<div class="section"><p class="small muted">${uiText("El valor no se muestra. El agente lo usa solo si su binding, la política y el grant lo permiten; la entrega manual sigue siendo CLI/TTY.")}</p><p class="tiny muted">${uiText("Uso gobernado:")} <code>arqux vault exec --binding PERFIL -- comando</code> o <code>arqux vault exec --bind ${esc(sel.name)} -- comando</code>.</p></div><div class="row"><button class="btn-secondary" data-cred-edit="1" data-cred-edit-kind="${esc(sel.kind||'token')}">${uiText("Editar")}</button><button class="btn-secondary" data-cred-rotate="1" data-cred-rotate-kind="${esc(sel.kind||'token')}">${uiText("Rotar")}</button><button class="btn-secondary" data-cred-delete="${esc(sel.name)}">${uiText("Eliminar")}</button></div>`,`<span class="pill warn">${uiText("SOLO METADATOS")}</span>`);
}
async function saveCredential(e){
  const mode=cur().credForm;if(!mode)return;
  const project=projectOf(e),isNew=mode==='new',isRotate=mode==='rotate';
  const credName=(isNew?($('credName')?.value||''):(cur().credEditName||'')).trim();
  const kind=isNew?($('credKind')?.value||'token'):(cur().credEditKind||'token');
  if(!credName){setCredError(uiText("El nombre es obligatorio."));return}
  if(!/^[A-Z][A-Z0-9_]*$/.test(credName)){setCredError(uiText("Nombre de credencial inválido: solo mayúsculas, números y guion bajo (A-Z, 0-9, _); sin guiones ni espacios. El valor secreto no se valida."));return}
  const fields={},clear=[];
  document.querySelectorAll('[data-cred-field]').forEach(el=>{const val=el.value||'';if(val!=='')fields[el.dataset.credField]=val});
  document.querySelectorAll('[data-cred-clear-field]').forEach(el=>{if(el.checked)clear.push(el.dataset.credClearField)});
  if((isNew||isRotate)&&Object.keys(fields).length===0){setCredError(isRotate?uiText("Ingresá al menos un nuevo valor secreto."):uiText("Completá los campos de la credencial."));return}
  const envMap={};document.querySelectorAll('[data-cred-envmap]').forEach(el=>{const val=(el.value||'').trim();if(val)envMap[el.dataset.credEnvmap]=val});
  const tags=($('credTags')?.value||'').split(',').map(x=>x.trim()).filter(Boolean);
  const rotationText=$('credRotation')?.value||'';let rotation=null;
  if(rotationText!==''){rotation=Number(rotationText);if(!Number.isInteger(rotation)||rotation<0){setCredError(uiText("Rotación inválida."));return}}
  const payload={project,name:credName,kind,fields,clear_fields:clear};
  if(Object.keys(envMap).length)payload.env_map=envMap;
  if(!isRotate){payload.note=$('credNote')?.value||'';payload.tags=tags;payload.expires_at=$('credExpires')?.value||'';payload.rotation_days=rotation}
  for(const el of document.querySelectorAll('[data-cred-field],[data-cred-envmap]')){el.value=''}
  const btn=$('credSave');if(btn){btn.disabled=true;btn.textContent=uiText("Guardando…")}
  try{
    await apiPost(token,'secret_set',payload);
    cur().credForm=null;cur().credEditName=null;cur().credEditKind=null;cur().credKind=null;cur().credError='';cur().credConfirm=null;cur().selCred=credName;
    READ.retry('secrets:'+project);READ.retry('secrets-verify:'+project);render(true);toast(isRotate?uiText("Credencial rotada"):isNew?uiText("Credencial creada"):uiText("Credencial guardada"));
  }catch(err){if(btn){btn.disabled=false;btn.textContent=isNew?uiText("Crear credencial"):isRotate?uiText("Rotar"):uiText("Guardar cambios")}setCredError(String(err?.message||err))}
}
async function initVault(e){
  const project=projectOf(e);const btn=document.querySelector('[data-vault-init]');if(btn){btn.disabled=true;btn.textContent=uiText("Inicializando…")}
  try{
    await apiPost(token,'vault_init',{project,confirm:true});
    cur().credError='';READ.retry('secrets:'+project);READ.retry('secrets-verify:'+project);READ.retry('secrets-kinds:'+project);render(true);toast(uiText("Vault inicializado"));
  }catch(err){cur().credError=String(err?.message||err);render()}
}
async function deleteCredential(e,name){
  const project=projectOf(e);
  if(cur().credConfirm!==name){cur().credConfirm=name;cur().credError='';render();return}
  const btn=$('credDeleteConfirm');if(btn){btn.disabled=true;btn.textContent=uiText("Eliminando…")}
  try{
    await apiPost(token,'secret_remove',{project,name,confirm:true});
    cur().credConfirm=null;cur().credError='';if(cur().selCred===name)cur().selCred=null;
    READ.retry('secrets:'+project);READ.retry('secrets-verify:'+project);render(true);toast(uiText("Credencial eliminada"));
  }catch(err){if(btn){btn.disabled=false;btn.textContent=uiText("Confirmar eliminación")}setCredError(String(err?.message||err))}
}
function setCredError(msg){cur().credError=msg;const el=$('credError');if(el){el.textContent=msg;el.hidden=!msg}}
function verifyCard(vr,key){if(vr.state==='loading')return namedSection('verification',uiText("Verificación"),notice(uiText("Consultando verificación del vault…"),true));if(vr.state==='error')return namedSection('verification',uiText("Verificación"),`<div class="notice" role="status">${uiText("Verificación no disponible:")} ${esc(String(vr.error||''))} <button class="btn-secondary" data-retry="${esc(key)}">${uiText("Reintentar")}</button></div>`);const v=vr.data||{};if(v.ok===false)return namedSection('verification',uiText("Verificación"),`<div class="notice" role="status">${uiText("Verificación falló:")} ${esc(String(v.error||'VAULT_VERIFY_FAILED'))}${v.message?' · '+esc(String(v.message)):''} <button class="btn-secondary" data-retry="${esc(key)}">${uiText("Reintentar")}</button></div>`);const warnings=Array.isArray(v.warnings)?v.warnings:[];return namedSection('verification',uiText("Verificación"),facts({'Índice':v.entries,'Política':v.policy_present?uiText("Presente"):null,'Integridad':v.integrity||null,'Cripto':v.crypto_verified?uiText("Verificada"):uiText("Requiere CLI (no se descifra en el portal)")})+(warnings.length?`<ul class="small muted">${warnings.map(w=>`<li>${esc(w)}</li>`).join('')}</ul>`:'')+`<p class="tiny muted">${uiText("Fuente: secret.verify · solo metadatos. La verificación criptográfica profunda corre en CLI con la clave.")}</p>`)}
function grantBinaryLabel(b){if(b==='*')return uiText("Uso abierto (cualquier binario no-shell)");if(!b)return uiText("Según política");return b}
function setGrantError(msg){cur().grantError=msg;for(const id of ['grantError','grantListError']){const el=$(id);if(el){el.textContent=msg;el.hidden=!msg}}}
function sessionSelectOptions(openSessions){
  const auto=`<option value="">${uiText("Automática — la sesión abierta del proyecto o un subproyecto")}</option>`;
  const opts=(openSessions||[]).map(s=>`<option value="${esc(s.id)}" data-project="${esc(s.project||'')}">${esc(s.id)}${s.project?` · ${esc(s.project)}`:''}${s.agent?` · ${esc(s.agent)}`:''}${s.scope?` · ${esc(s.scope)}`:''}${s.opened_at?` · ${esc(s.opened_at)}`:''}</option>`).join('');
  return auto+opts;
}
function grantFormHtml(name,creds,allowedBinaries,agentSuggestions,openSessions,sessionsUnavailable){
  const credSelect=creds.length?`<select id="grantCredential" data-grant-credential="1">${creds.map(x=>`<option value="${esc(x.name)}">${esc(x.name)}</option>`).join('')}</select>`:`<input id="grantCredential" data-grant-credential="1" autocomplete="off" spellcheck="false" placeholder="CONQUISTADORES_WS">`;
  const suggestions=[...new Set([...(Array.isArray(agentSuggestions)?agentSuggestions:[])])];
  const err=`<div class="notice full" role="status" id="grantError" ${cur().grantError?'':'hidden'}>${esc(cur().grantError||'')}</div>`;
  const allowed=(Array.isArray(allowedBinaries)?allowedBinaries:[]).join('|');
  return panel(uiText("Nueva autorización"),`<div class="cred-form grant-form" data-grant-allowed="${esc(allowed)}">${err}
<label>${uiText("Credencial")}${credSelect}</label>
<label>${uiText("Agente")}<input id="grantAgent" data-grant-agent="1" list="grantAgentList" autocomplete="off" spellcheck="false" placeholder="Alfred"><datalist id="grantAgentList">${suggestions.map(x=>`<option value="${esc(x)}"></option>`).join('')}</datalist></label>
<label class="full">${uiText("Propósito")}<input id="grantPurpose" data-grant-purpose="1" autocomplete="off" placeholder="${uiText("para qué se autoriza")}"></label>
<label>${uiText("Duración")}<select id="grantUntilMode" data-grant-until-mode="1"><option value="ttl">${uiText("Por tiempo (minutos)")}</option><option value="session">${uiText("Hasta el cierre de la sesión")}</option></select></label>
<label data-grant-ttl-cell>${uiText("TTL (minutos)")}<input id="grantTtl" type="number" min="1" value="60" data-grant-ttl="1"></label>
<label data-grant-session-cell hidden>${uiText("Sesión")}<select id="grantSession" data-grant-session="1">${sessionSelectOptions(openSessions)}</select></label>
<label class="tiny muted full" data-grant-session-hint hidden><span id="grantSessionHint">${sessionsUnavailable?uiText("Lista de sesiones no disponible en esta lectura; con «Automática» el servidor resuelve la sesión abierta del proyecto o de un subproyecto."):openSessions.length?(openSessions.length>1?uiText("Hay varias sesiones abiertas — «Automática» queda ambigua; elegí la sesión."):''):uiText("No hay sesiones abiertas en el proyecto ni en sus subproyectos — la creación será rechazada hasta que exista una.")}</span></label>
<label>${uiText("Ejecución (opcional)")}<input id="grantExecution" data-grant-execution="1" autocomplete="off" placeholder="exec-..."></label>
<label>${uiText("Binario")}<select id="grantBinaryMode" data-grant-binary-mode="1"><option value="policy">${uiText("Según política (cualquier binario permitido por la política)")}</option><option value="specific">${uiText("Binario específico")}</option><option value="open">${uiText("Uso abierto (cualquier binario no-shell)")}</option></select></label>
<label data-grant-binary-specific hidden>${uiText("Ruta o nombre del binario")}<input id="grantBinary" data-grant-binary="1" autocomplete="off" spellcheck="false" placeholder="/usr/bin/curl"></label>
<label class="tiny muted full" data-grant-binary-hint hidden><span id="grantPolicyHint"></span></label>
<div class="notice full" data-grant-binary-warn hidden><label class="tiny"><input type="checkbox" id="grantOpenConfirm" data-grant-open-confirm="1"> ${uiText("Entiendo que el uso abierto autoriza a cualquier binario no-shell (incluidos intérpretes) a recibir el token en su entorno; el alcance real lo define el token del proveedor. Confirmo crear el grant abierto.")}</label></div>
<div class="full row"><button class="btn-primary" id="grantSave" data-grant-save="1">${uiText("Crear autorización")}</button><button class="btn-secondary" data-grant-cancel="1">${uiText("Cancelar")}</button></div>
<p class="tiny muted full">${uiText("Un binario específico o «según política» solo autoriza si el binario figura en binaries de alguna regla POL; esta UI no edita reglas de política. El uso abierto no requiere allowlist de binarios. Con «hasta el cierre de la sesión» el grant vive lo que viva la sesión referenciada (vacío = la sesión abierta del proyecto o de un subproyecto); el agente accede a los valores por entorno inyectado y en sus comandos usa placeholders {NOMBRE} — nunca el valor literal en argv. Los valores de credenciales nunca se muestran.")}</p>
</div>`,`<span class="pill warn">${uiText("ESCRITURA HUMANA")}</span>`);
}
function projectGrants(e){
  const name=projectOf(e),base=projectPath(S.projects,name);
  const head=heading(uiText("Seguridad del proyecto"),uiText("Autorizaciones"),uiText("Autoriza o revoca el uso de credenciales por agente. Los valores nunca se muestran; el Arquitecto crea y revoca los grants desde aquí."));
  if(!token)return head+notice(uiText("Lectura viva requerida."),true);
  const gkey='grants:'+name,pkey='policy:'+name,skey='secrets:'+name,okey='sessions-open:'+name;
  const gr=resource(gkey,()=>apiCall(token,'secret_grant_list',{path:base,include_revoked:true}));
  const pr=resource(pkey,()=>apiCall(token,'secret_policy_list',{path:base}));
  const sr=resource(skey,()=>apiCall(token,'secret_list',{path:base}));
  const or=resource(okey,()=>apiCall(token,'project_sessions',{project:name}));
  if(gr.state==='loading')return head+notice(uiText("Consultando autorizaciones del proyecto…"),true);
  const gerr=gr.state==='error'?String(gr.error||''):String(gr.data?.code||'');
  if(/VAULT_METADATA_DENIED|read_metadata/i.test(gerr))return head+`<div class="notice" role="status" id="grantMetaDenied">${uiText("Metadatos no autorizados para esta identidad. Se requiere rol governor/auditor o una regla read_metadata en vault-policy.cortex (TTY).")} <button class="btn-secondary" data-retry="${esc(gkey)}">${uiText("Reintentar")}</button></div>`;
  if(gr.state==='error')return head+`<div class="notice" role="status">${uiText("Autorizaciones no disponibles:")} ${esc(gerr)} <button class="btn-secondary" data-retry="${esc(gkey)}">${uiText("Reintentar")}</button></div>`;
  const data=gr.data||{},grants=Array.isArray(data.grants)?data.grants:[];
  const creds=(sr.state==='success'&&Array.isArray(sr.data?.entries))?sr.data.entries:[];
  const policyRules=(pr.state==='success'&&Array.isArray(pr.data?.rules))?pr.data.rules:[];
  const allowedBinaries=[...new Set(policyRules.flatMap(ru=>String(ru.binaries||'').split(',').map(x=>x.trim()).filter(Boolean)))];
  const agentSuggestions=[...new Set([...grants.map(g=>g.agent||''),...(Array.isArray(S.identities)?S.identities.map(x=>typeof x==='string'?x:(x&&(x.name||x.id))||''):[]),'alfred','heimdall'].filter(Boolean))];
  const openSessions=(or.state==='success'&&Array.isArray(or.data?.sessions))?or.data.sessions:[];
  const formHtml=cur().grantForm?grantFormHtml(name,creds,allowedBinaries,agentSuggestions,openSessions,or.state==='error'):'';
  const rows=grants.length?`<div class="bp-list knowledge-list">${grants.map(g=>{
    const st=g.status_effective||g.status||'active';
    const label=st==='active'?uiText("Activa"):st==='revoked'?uiText("Revocada"):st==='expired'?uiText("Expirada"):st;
    const cls=st==='active'?'ok':st==='expired'?'warn':'fail';
    const confirm=cur().grantConfirm===g.id?`<div class="notice" role="status">${uiText("¿Revocar el grant")} <b>${esc(g.id)}</b>${uiText("? El agente dejará de poder usar esa credencial.")} <button class="btn-secondary" id="grantRevokeConfirm" data-grant-revoke-confirm="${esc(g.id)}">${uiText("Confirmar revocación")}</button><button class="btn-secondary" data-grant-cancel-revoke="1">${uiText("Cancelar")}</button></div>`:'';
    const sesClosed=g.until==='session_end'&&g.session_ref&&!openSessions.some(s=>s.id===g.session_ref&&(!g.session_project||s.project===g.session_project));
    const life=g.until==='session_end'?`${uiText("hasta el cierre de")} ${esc(g.session_ref||'—')}${g.session_project?` · ${esc(g.session_project)}`:''}${sesClosed?` ${uiText("(sesión cerrada o inexistente)")}`:''}`:`${uiText("expira")} ${esc(g.expires_at||'—')}`;
    const offPolicy=!!g.binary&&g.binary!=='*'&&allowedBinaries.length&&!allowedBinaries.includes(String(g.binary));
    const offPolicyWarn=g.binary_invalid?`<div class="notice" role="status">${uiText("Binario inválido (contiene espacios): este grant nunca autoriza — recreá la autorización.")}</div>`:offPolicy?`<div class="notice" role="status">${uiText("Binario fuera de política: este grant no autorizará hasta que una regla POL lo permita.")}</div>`:'';
    return `<div class="panel section" data-grant-id="${esc(g.id)}"><div class="row between"><b>${esc(g.credential)}</b><span class="pill ${cls}">${esc(label)}</span></div><div class="tiny muted">${esc(g.id)} · ${uiText("agente")} ${esc(g.agent)} · ${esc(grantBinaryLabel(g.binary))}${g.has_execution?` · ${uiText("ejecución")} ${esc(g.execution_masked||'')}`:''}</div><p class="small">${esc(g.purpose)}</p><div class="tiny muted">${uiText("Concedida")} ${esc(g.granted_at||'—')} ${uiText("por")} ${esc(g.granted_by||'—')} · ${life}</div>${offPolicyWarn}${confirm}<div class="row">${st==='revoked'?'':`<button class="btn-secondary" data-grant-revoke="${esc(g.id)}">${uiText("Revocar")}</button>`}</div></div>`;
  }).join('')}</div>`:emptyState({title:uiText("Sin autorizaciones registradas todavía."),what:uiText("Las autorizaciones permiten acciones acotadas sobre el vault. Crea la primera cuando la necesites."),actionLabel:uiText("Nueva autorización"),actionAttrs:'data-grant-new="1"'});
  const emptyCreds=creds.length?'':`<div class="notice" role="status">${uiText("Lista de credenciales no disponible; escribí el nombre exacto de la credencial.")}</div>`;
  return head+`<div class="grid metrics packing-grid">${metric('sources',fmt(grants.length),uiText("Autorizaciones"),uiText("grants del proyecto"))}${metric('alert',fmt(grants.filter(g=>g.status_effective==='active').length),uiText("Activas"),uiText("autorizando uso"))}</div><div class="grid grant-layout"><div>${namedSection('grants',uiText("Autorizaciones vigentes e históricas"),`<div class="notice" role="status" id="grantListError" ${cur().grantError?'':'hidden'}>${esc(cur().grantError||'')}</div>`+rows,`<button class="btn-secondary" data-grant-new="1">${uiText("+ Nueva autorización")}</button>`)}</div><div>${formHtml||emptyCreds+notice(uiText("Seleccioná «+ Nueva autorización» para otorgar un grant o revocá uno existente."),true)}</div></div>`;
}
async function saveGrant(e){
  if(!cur().grantForm)return;
  const project=projectOf(e);
  const credential=($('grantCredential')?.value||'').trim();
  const agent=($('grantAgent')?.value||'').trim();
  const purpose=($('grantPurpose')?.value||'').trim();
  const ttlText=$('grantTtl')?.value||'60';const ttl=Number(ttlText);
  const execution=($('grantExecution')?.value||'').trim();
  const bMode=$('grantBinaryMode')?.value||'policy';
  const specific=($('grantBinary')?.value||'').trim();
  const openConfirm=!!$('grantOpenConfirm')?.checked;
  const uMode=$('grantUntilMode')?.value||'ttl';
  if(!credential){setGrantError(uiText("La credencial es obligatoria."));return}
  if(!agent){setGrantError(uiText("El agente es obligatorio."));return}
  if(!purpose){setGrantError(uiText("El propósito es obligatorio."));return}
  if(uMode!=='session'&&(!Number.isInteger(ttl)||ttl<1)){setGrantError(uiText("TTL inválido (minutos >= 1)."));return}
  if(bMode==='specific'&&!specific){setGrantError(uiText("Ingresá el binario específico."));return}
  if(bMode==='open'&&!openConfirm){setGrantError(uiText("Confirmá el uso abierto antes de crear la autorización."));return}
  const binary=bMode==='open'?'*':bMode==='specific'?specific:'';
  const payload={project,credential,agent,purpose,ttl_minutes:ttl,binary};
  if(uMode==='session'){payload.until='session_end';const opt=$('grantSession')?.selectedOptions?.[0];const ses=(opt?.value||'').trim();if(ses){payload.session_ref=ses;const sp=(opt?.dataset?.project||'').trim();if(sp)payload.session_project=sp}}
  if(execution)payload.execution=execution;
  if(binary==='*')payload.confirm_open=true;
  const btn=$('grantSave');if(btn){btn.disabled=true;btn.textContent=uiText("Guardando…")}
  try{
    await apiPost(token,'secret_grant',payload);
    cur().grantForm=false;cur().grantError='';cur().grantOpenConfirm=false;cur().grantConfirm=null;
    READ.retry('grants:'+project);READ.retry('policy:'+project);render(true);toast(uiText("Autorización creada"));
  }catch(err){if(btn){btn.disabled=false;btn.textContent=uiText("Crear autorización")}setGrantError(String(err?.message||err))}
}
async function revokeGrant(e,grantId){
  const project=projectOf(e);
  if(cur().grantConfirm!==grantId){cur().grantConfirm=grantId;cur().grantError='';render();return}
  const btn=$('grantRevokeConfirm');if(btn){btn.disabled=true;btn.textContent=uiText("Revocando…")}
  try{
    await apiPost(token,'secret_grant_revoke',{project,grant_id:grantId,confirm:true});
    cur().grantConfirm=null;cur().grantError='';READ.retry('grants:'+project);render(true);toast(uiText("Autorización revocada"));
  }catch(err){if(btn){btn.disabled=false;btn.textContent=uiText("Confirmar revocación")}setGrantError(String(err?.message||err))}
}
function detailProject(e){let p=e.raw;let ind=projectIndicators(p.id),body='';const meta=scopedMeta.get(p.id);if(token&&p.id!==BASE&&!SCOPED[p.id]&&!DRILLING.has(p.id)&&(!meta||meta.state==='stale'))drill(p.id);if(ind&&ind.state==='loading')body=notice(uiText("Consultando indicadores del proyecto vía indicators.project…"),true);else if(ind&&ind.error)body=notice(`${uiText("Indicadores del proyecto no disponibles:")} `+ind.error,true);else if(ind)body=projectVision(e,p,ind);return entityHead(e,p.parent?`${uiText("Subproyecto de")} `+p.parent:`${uiText("Visión por indicadores ·")} `+(p.completeness||uiText("desconocida")))+(cur().sourceOpen?sourceView(e):'')+(p.id!==BASE?scopeCtl(p.id):'')+`<div role="tabpanel">${cur().view==='coordination'?coordinationView(p.id):cur().view==='credentials'?projectCredentials(e):cur().view==='grants'?projectGrants(e):cur().view==='content'?artifactView(e):cur().view==='relations'?relations(e):cur().view==='source'?sourceView(e):body+projectMap(e)}</div>`}
function projectMap(e){
  const hierLevels=new Set(['project','cycle','blueprint','task','evidence']);
  const kidsOf=id=>children(id).filter(x=>hierLevels.has(levelOf(x.id)));
  const seen=new Set();const node=id=>{if(seen.has(id))return null;seen.add(id);const en=E.get(id)||{};const kind=mindKind(levelOf(id));
    const kids=kidsOf(id).map(k=>node(k.id)).filter(Boolean);
    const ex=withExtraMind(id,kids,false,{total:kids.length});
    return {id,name:en.name||id,kind,status:en.raw?.status||'',klabel:mindLabel(kind),slabel:(Object.hasOwn(stateLabel,en.raw?.status)?stateLabel[en.raw?.status]:en.raw?.status)||'',sub:'',kids:ex.all,total:ex.total,lazy:ex.lazy,go:id,root:id===e.id,current:id===e.id}};
  const forest=[node(e.id)].filter(Boolean);
  const treeOf=n=>`<li>${esc(n.name)} <span class="tiny muted">${esc(n.klabel||n.kind)}${n.slabel?' · '+esc(n.slabel):''}</span>${n.go&&E.has(n.go)?` <button class="btn-ghost" data-go="${esc(n.go)}">${esc(tr('Abrir','Open'))}</button>`:''}${(n.kids||[]).length?`<ul>${n.kids.map(treeOf).join('')}</ul>`:''}</li>`;
  const canvas=mindmapCanvas({mind:'map-'+e.id,label:uiText("Mapa del proyecto"),forest,state:pruneMindFor('map-'+e.id,forest),defaultPreset:'1',presetLabels:{1:tr('Hasta ciclos','Up to cycles'),2:tr('Hasta blueprints','Up to blueprints'),all:tr('Expandir','Expand')},fallbackHtml:`<ul class="mind-tree">${forest.map(treeOf).join('')}</ul>`,legend:mindLabel});
  return namedSection('map',uiText("Mapa del proyecto"),`<p class="small muted">${uiText("Modelo mental del proyecto: proyecto → ciclo → blueprint → tarea → evidencia. Solo contención documentada ya cargada.")}</p>`+canvas);
}
function collection(id){const e=E.get(id),{collection:kind,project,cycle}=e.scope,p=E.get(pid(project))?.raw||{},es=selectScoped(E.values(),kind,project,cycle),total=cycle?null:{cycles:p.cycles,blueprints:p.blps?.total,tasks:p.tasks?.total}[kind],q=cur().q.toLowerCase();if(token&&project!==BASE&&!SCOPED[project]&&!DRILLING.has(project)&&!scopedMeta.has(project))drill(project);let arr=es.filter(x=>(x.id+' '+x.sub).toLowerCase().includes(q)&&(cur().filter==='all'||x.raw.status===cur().filter));cur().page=Math.min(cur().page||0,Math.max(0,Math.ceil(arr.length/50)-1));return heading(project+` ${uiText("· inventario")}`+(cycle?' · '+cycle:''),e.name,coverageLabel(es.length,total),btn(pid(project),uiText("Proyecto")))+(project!==BASE?scopeCtl(project):'')+(!cycle?`<section class="panel section">${kind==='blueprints'?dist(p.blps):kind==='tasks'?dist(p.tasks):notice(`${uiText("Ciclos abiertos reportados:")} `+fmt(p.cycles_open),true)}</section>`:'')+`<section data-widget="listing" class="panel flush wb-flow">${filters([['all',uiText("Todos")],...[...new Set(es.map(x=>x.raw.status).filter(Boolean))].map(x=>[x,stateLabel[x]||x])])}<div class="scrollhint">${arr.length} ${uiText("visibles /")} ${es.length} ${uiText("incluidos · sin filas inventadas")}</div>${project!==BASE&&!SCOPED[project]?notice(uiText("Listado no consultado. Carga el detalle para conocer sus miembros."),true):entityTable(arr.slice((cur().page||0)*50,((cur().page||0)+1)*50))}${arr.length>50?`<div class="row section"><button class="btn-secondary" data-act="prev-page" ${!cur().page?'disabled':''}>${uiText("Anterior")}</button><span>${uiText("Página")} ${(cur().page||0)+1} ${uiText("de")} ${Math.ceil(arr.length/50)}</span><button class="btn-secondary" data-act="next-page" ${((cur().page||0)+1)*50>=arr.length?'disabled':''}>${uiText("Siguiente")}</button></div>`:''}</section>`}
function entityTable(es){return `<div class="tablewrap"><table><thead><tr><th>${uiText("Entidad")}</th><th>${uiText("Contexto")}</th><th>${uiText("Estado")}</th><th>${uiText("Procedencia")}</th><th></th></tr></thead><tbody>${es.map(e=>`<tr><td><button data-go="${esc(e.id)}">${esc(e.name)}${e.sub?`<span class="sub">${esc(e.sub)}</span>`:''}</button></td><td>${esc(e.scope?.project?e.scope.project+(e.scope.cycle?' / '+e.scope.cycle:''):e.raw?.cycle||E.get(e.parent)?.name||'—')}</td><td>${pill(e.raw?.status||e.raw?.state||uiText("Reportado"))}</td><td class="muted">${esc(e.source||sourceLabel())}</td><td>${preview(e.id)}</td></tr>`).join('')||`<tr><td colspan="5">${uiText("Sin coincidencias")}</td></tr>`}</tbody></table></div>`}
function sourceView(e){return namedSection('original',uiText("Registro original incluido"),`<p class="small muted" style="margin-bottom:10px">${esc(e.source||sourceLabel())} · ${esc(e.scope?.project&&e.scope.project!==BASE?(scopedMeta.get(e.scope.project)?.at||uiText("Lectura no fechada")):S.generated_at)} · ${esc(e.scope?.project&&e.scope.project!==BASE?(scopedMeta.get(e.scope.project)?.state||'desconocido'):provenanceMode())}</p>${raw(e.raw||{})}`,`<button class="btn-secondary" data-act="toggle-source">${uiText("Cerrar registro original")}</button>`)}
const RELN=new Map();
function relationScope(e){const s=e?.scope;if(s?.project)return s.project;if(e?.id?.startsWith('p:'))return e.raw?.id||e.id.slice(2);return null}
function verifiedRelations(e){const scope=relationScope(e);if(!scope)return notice(uiText("Relaciones verificadas no aplicables a esta entidad sin proyecto."),true);if(!token)return notice(uiText("Relaciones verificadas requieren lectura viva."),true);const st=RELN.get(scope);if(!st){const requestEpoch=scopeEpoch;RELN.set(scope,{state:'loading'});apiCall(token,'relations',{scope}).then(d=>{if(requestEpoch!==scopeEpoch)return;RELN.set(scope,{state:'success',data:d,at:new Date().toISOString()});renderSoft()}).catch(err=>{if(requestEpoch!==scopeEpoch)return;RELN.set(scope,{state:'error',error:String(err?.message||err),at:new Date().toISOString()});renderSoft()});return notice(uiText("Consultando relaciones verificadas vía /api/relations…"),true)}if(st.state==='loading')return notice(uiText("Consultando relaciones verificadas vía /api/relations…"),true);if(st.state==='error')return notice(`${uiText("Relaciones no disponibles:")} `+st.error,true);const edges=st.data?.edges||[];if(!edges.length)return notice(uiText("Sin vínculos verificables en el alcance consultado."),true);return `<p class="small muted">${edges.length} ${uiText("vínculos derivados de cycle.list, blueprint.list y task.list. Sin inferencias.")}</p><div class="tablewrap"><table><thead><tr><th>${uiText("Origen")}</th><th>${uiText("Relación")}</th><th>${uiText("Destino")}</th><th>${uiText("Fuente")}</th></tr></thead><tbody>${edges.map(x=>`<tr><td>${esc(x.from.kind)} · ${esc(x.from.id)}</td><td>${esc(x.type)}</td><td>${esc(x.to.kind)} · ${esc(x.to.id)}</td><td class="muted">${esc(x.source)}</td></tr>`).join('')}</tbody></table></div>`}
/* Estado por lienzo mental: preset de profundidad, colapso y modo texto.
 * Persiste en UI (por sesión) — §spec.9 colapso persistente. */
const mindStoreKey=()=>'arqux:view-state:'+BASE;
const persistMind=()=>{if(UI.mind)savePersistedViewState(UI.mind,mindStoreKey());};
const mindState=m=>{if(!UI.mind)UI.mind=loadPersistedViewState(mindStoreKey());const s=UI.mind[m]=UI.mind[m]||{};s.collapsed=s.collapsed instanceof Set?s.collapsed:new Set(s.collapsed||[]);s.expanded=s.expanded instanceof Set?s.expanded:new Set(s.expanded||[]);return s;};
const pruneMindFor=(m,forest)=>{const ids=new Set();const walk=list=>{for(const k of list||[]){ids.add(k.id);walk(k.kids);}};walk(forest);const st=mindState(m),pr=pruneMindState(st,[...ids]);Object.assign(st,{collapsed:new Set(pr.collapsed),expanded:new Set(pr.expanded),preset:pr.preset,text:pr.text,selection:pr.selection});return st;};
const toggleMindNode=el=>{const id=el.dataset.mindToggle,s=mindState(el.dataset.mind);const open=el.closest('.mnode[data-n]')?.getAttribute('aria-expanded')==='true';if(open){s.collapsed.add(id);s.expanded.delete(id)}else{s.collapsed.delete(id);s.expanded.add(id);const bp=bpParts(id);if(bp&&BD[bp.join('/')]?.state!=='success')blueprintDetail(bp[0],bp[1],bp[2])}persistMind();render()};
const MIND_LEGEND={workspace:'Workspace',proyecto:()=>uiText("Proyecto"),ciclo:()=>uiText("Ciclo"),blp:'Blueprint',tarea:()=>uiText("Tarea"),evidencia:()=>uiText("Evidencia"),room:'ROOM',host:'Host',run:'RUN',asg:()=>uiText("Asignación"),rel:()=>uiText("Relación"),other:()=>uiText("Entidad")};
const MIND_KLABEL={workspace:'Workspace',proyecto:()=>uiText("Proyecto"),ciclo:()=>uiText("Ciclo"),blp:'Blueprint',tarea:()=>uiText("Tarea"),evidencia:()=>uiText("Evidencia"),room:'ROOM',host:'Host',run:'RUN',asg:()=>uiText("Asignación"),other:()=>uiText("Entidad")};
const mindLabel=k=>{const v=MIND_KLABEL[k]||MIND_LEGEND[k];return v?String(typeof v==='function'?v():v):k};
const mindKind=l=>({project:'proyecto',cycle:'ciclo',blueprint:'blp',task:'tarea',evidence:'evidencia',workspace:'workspace'}[l]||l);
/* Enriquecimiento real del árbol (BLP-004): el modelo enlaza BLP→tareas §14
 * por el cuerpo del contrato (BD, carga perezosa) y tarea/BLP→evidencia por
 * S.events.task (+cycle). Antes solo se seguía E.parent y esos nodos con datos
 * quedaban sin acción de expansión. */
const bpParts=id=>{if(!id.startsWith('blp:'))return null;const a=String(id).slice(4).split('/');return a.length===3?a:null};
const evMindNode=ev=>({id:'event:'+ev.id,name:ev.id,kind:'evidencia',status:'',klabel:mindLabel('evidencia'),slabel:ev.kind||'',sub:'',kids:[],total:0,go:'event:'+ev.id});
const mindExtraKids=id=>{
  const out=[];let lazy=false;const MAX=20;
  const bp=bpParts(id);
  if(bp){
    const key=bp.join('/'),rec=BD[key];
    if(rec?.state==='success'){
      const tasks=rec.data?.tasks||[];
      for(const t of tasks)out.push({id:'bptask:'+key+'/'+t.id,name:t.id,kind:'tarea',status:t.done?'done':(t.state==='in_progress'?'in_progress':'open'),klabel:mindLabel('tarea'),slabel:(Object.hasOwn(stateLabel,t.state)?stateLabel[t.state]:t.state)||'',kids:[],total:0,go:null});
      if(!tasks.length)out.push({id:'__notasks__:'+key,name:uiText('Sin tareas declaradas en §14'),kind:'other',status:'',klabel:mindLabel('other'),slabel:'',kids:[],total:0,go:null});
    }else{
      lazy=true;
      if(rec?.state==='loading')out.push({id:'__loading__:'+key,name:uiText('Cargando tareas…'),kind:'other',status:'',klabel:mindLabel('other'),slabel:'',kids:[],total:0,go:null});
      else if(rec?.error)out.push({id:'__error__:'+key,name:uiText('No se pudieron leer las tareas'),kind:'other',status:'blocked',klabel:mindLabel('other'),slabel:'',kids:[],total:0,go:null});
    }
    const bid=(E.get(id)?.raw?.id)||bp[2],seen=new Set(out.map(x=>x.id));
    const linked=explicitEvidence({project:bp[0],cycle:bp[1],kind:'blueprint',id:bid},S.events,{defaultProject:bp[0]});
    for(const ev of linked.items.slice(0,MAX)){if(!seen.has('event:'+ev.id)){out.push(evMindNode(ev));seen.add('event:'+ev.id)}}
  }
  if(String(id).startsWith('task:')){
    const en=E.get(id),raw=en?.raw||{},name=raw.id||String(id).split('/').pop(),cyc=en?.scope?.cycle||raw.cycle||'';
    const seen=new Set(out.map(x=>x.id));
    const linked=explicitEvidence({project:(en?.scope?.project||BASE),cycle:cyc,kind:'task',id:name},S.events,{defaultProject:en?.scope?.project||BASE});
    for(const ev of linked.items.slice(0,MAX)){if(!seen.has('event:'+ev.id)){out.push(evMindNode(ev));seen.add('event:'+ev.id)}}
  }
  return {kids:out,lazy};
};
const withExtraMind=(id,kids,lazy0,meta)=>{
  const ex=mindExtraKids(id),all=[...kids,...ex.kids];
  return {all,lazy:ex.lazy||!!lazy0,total:Math.max(all.length,(meta&&meta.total)||0)};
};
const toMind=(n,currentId,loadable)=>{
  const e=E.get(n.id)||{};const load=loadable(n.id);const kind=mindKind(n.level);
  const base={id:n.id,name:e.name||n.id,kind,status:e.raw?.status||'',klabel:mindLabel(kind),slabel:(Object.hasOwn(stateLabel,e.raw?.status)?stateLabel[e.raw?.status]:e.raw?.status)||'',kids:(n.kids||[]).map(k=>toMind(k,currentId,loadable)),go:(E.has(n.id)||['home','agents'].includes(n.id))?n.id:null,load,root:n.id===(currentId&&chain(currentId).map(x=>x.id)[0]),current:n.id===currentId};
  const ex=withExtraMind(n.id,base.kids,false,{total:n.total||0});
  return {...base,kids:ex.all,total:Math.max(ex.total,ex.all.length),lazy:ex.lazy};
};
function relations(e){if(String(e.id).startsWith('identity:'))return identityRelations(e);const path=chain(e.id).map(x=>x.id);if(UI.relInitFor!==e.id){UI.relInitFor=e.id;UI.relExpanded=new Set(path)}const hierLevels=new Set(['project','cycle','blueprint','task','evidence']);const kidsOf=id=>{const ks=children(id).filter(x=>hierLevels.has(levelOf(x.id)));return ks.sort((a,b)=>{const ac=String(a.id).startsWith('cycle:'),bc=String(b.id).startsWith('cycle:');if(ac&&bc){const ao=a.raw?.status==='open',bo=b.raw?.status==='open';if(ao!==bo)return ao?-1:1;return String(b.id).localeCompare(String(a.id))}return 0})};const nodes=buildHierarchy({pathIds:path,childrenOf:kidsOf,maxChildren:6,depth:2});const loadable=id=>{if(!id.startsWith('p:'))return null;const name=id.slice(2);return name!==BASE&&!SCOPED[name]?name:null};const fallback=renderHierarchy(nodes,{expanded:UI.relExpanded,currentId:e.id,get:id=>E.get(id),icon,esc,loadable});const forest=nodes.map(n=>toMind(n,e.id,loadable));const relMap=mindRelMap(e);const mind=mindmapCanvas({mind:'rel-'+e.id,label:uiText("Jerarquía de contención"),forest,extraEdges:relMap.extraEdges,state:pruneMindFor('rel-'+e.id,forest),presetLabels:{1:tr('Hasta ciclos','Up to cycles'),2:tr('Hasta blueprints','Up to blueprints'),all:tr('Expandir','Expand')},fallbackHtml:fallback,legend:mindLabel});return namedSection('hierarchy',uiText("Jerarquía de contención"),`<p class="small muted">${uiText("Navegación por niveles: proyecto → ciclo → blueprint → tarea → evidencia. Solo contención documentada; un ámbito sin cargar ofrece “Cargar”.")}${relMap.coverage?' · '+esc(relMap.coverage):''}</p>`+mind,btn(e.parent,uiText("↑ Subir"),'btn-ghost'))+namedSection('relations',uiText("Relaciones verificadas"),verifiedRelations(e))}
/* Aristas de relaciones verificadas sobre el árbol de contención (mismo canvas). */
function mindRelMap(e){const scope=relationScope(e);const st=scope&&RELN.get(scope);const edges=st?.state==='success'?(st.data?.edges||[]):[];const seen=new Set(),extra=[];let unresolved=0;for(const x of edges.slice(0,24)){const f=edgePortalId(x.from,scope,e),t=edgePortalId(x.to,scope,e);if(!f||!t){unresolved++;continue}const k=f+'→'+t;if(f!==t&&!seen.has(k)){seen.add(k);extra.push({from:f,to:t,type:x.type||'rel'})}}return {extraEdges:extra,coverage:edges.length?`${extra.length} ${uiText('vínculos dibujados')} / ${edges.length} · ${unresolved} ${uiText('sin resolver')}`:''}}
const edgePortalId=(x,scope,e)=>{if(!x)return null;const kindMap={project:'projects',cycle:'cycles',blueprint:'blueprints',task:'tasks',event:'events',evidence:'events'};const proj=e?.scope?.project||scope||BASE,id=String(x.id||'');if(E.has(id))return id;if(x.kind==='project'&&E.has(pid(id)))return pid(id);if(x.kind==='cycle'){const c1='cycle:'+proj+'/'+id,c2='cycle:'+id;if(E.has(c1))return c1;if(E.has(c2))return c2}const r=resolveRef({kind:kindMap[x.kind]||x.kind,id},{project:proj,cycle:e?.scope?.cycle||'',entities:[...E.values()]});return r.id||null}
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
    ready:{get t(){return uiText("Lista para cerrar")},get s(){return uiText("Sin condiciones abiertas documentadas")},st:'ok'},
    pending:{t:fmt(cl.pending)+' pendientes',get s(){return uiText("Condiciones abiertas documentadas")},st:'pend'},
    closed_sealed:{get t(){return uiText("Cerrado — con sello")},get s(){return uiText("Ciclo cerrado con sello registrado")},st:'ok'},
    closed_unsealed:{get t(){return uiText("Cerrado — sin sello")},get s(){return uiText("Cierre sin sello documentado")},st:'pend'},
    sealed_open:{get t(){return uiText("Sellado pero abierto")},get s(){return uiText("Sello registrado con el ciclo aún abierto — anomalía")},st:'pend'},
    manifest_absent:{get t(){return uiText("Sin manifiesto")},get s(){return uiText("Manifiesto no suministrado — cierre no evaluable")},st:'unknown'},
  };
  const vd=VERDICT[cl.verdict]||{t:fmt(cl.pending)+' pendientes',get s(){return uiText("Condiciones abiertas documentadas")},st:'pend'};
  const flagLines=[
    cl.sealed_open?notice(uiText("Sello registrado pero el ciclo figura abierto — anomalía de cierre. No inferir cierre limpio.")):null,
    cl.closed_unsealed?notice(uiText("Ciclo cerrado sin sello documentado — cierre registrado, sello no suministrado.")):null,
    cl.manifest_absent?notice(uiText("Manifiesto del ciclo no suministrado — compuertas y sello no evaluables.")):null,
    ind.cycle?.inconsistent?notice(uiText("Ciclo cerrado con tareas abiertas/bloqueadas o contratos bloqueados documentados. No inferir cierre limpio.")):null,
  ].filter(Boolean).join('');
  const sealSt=cl.seal_sha256?'ok':(cl.closed_unsealed?'pend':'unknown');
  const blockedRows=(cl.blocked_list||[]).map(b=>{const id=sbid(project,b.cycle||cid,b.id);return `<button class="signal"${E.has(id)?` data-go="${esc(id)}"`:''}>${icon('alert')}<div class="grow"><div><b>${esc(b.id)} · ${esc(b.title||uiText("sin título"))}</b><small>${esc(b.cycle||cid)} ${uiText("· estado")} ${esc(b.status||'bloqueado')}</small></div></div></button>`}).join('');
  const gateItems=mf.present&&mf.gates_total?`<div class="gateitems">${Object.entries(gates).map(([k,v])=>`<div class="gateitem ${v?'ok':'pend'}"><i></i><span>${esc(k.replace(/^aligns_with_/,'aligns with ').replace(/^has_/,'').replace(/_/g,' '))}</span><b>${v?'cumplida':'pendiente'}</b></div>`).join('')}</div>`:mf.present?notice(uiText("El manifiesto no declara compuertas de calidad."),true):notice(uiText("Manifiesto del ciclo no suministrado — compuertas no evaluables."),true);
  const chip=(v,l,st,go)=>go?`<button class="gatchip ${st} btn-secondary" data-go="${esc(go)}"><b>${fmt(v)}</b><span>${esc(l)}</span></button>`:`<div class="gatchip ${st}"><b>${fmt(v)}</b><span>${esc(l)}</span></div>`;
  const meta=(k,v)=>v!=null&&v!==''?`<div class="gmetaitem"><span>${esc(k)}</span><b>${esc(v)}</b></div>`:'';
  const cycStatus=ind.cycle?.status||e.raw.status||'unknown';
  const prog=cycleProgress(ind,bs.length);
  const cycleMap=stateMap({percent:prog.percent,done:prog.done,total:prog.total,blocked:cl.blocked_blps??null,blockedLabel:uiText('Contratos bloqueados'),label:uiText('Blueprints finalizados'),status:{cls:stateClass(cycStatus),label:Object.hasOwn(stateLabel,cycStatus)?stateLabel[cycStatus]:cycStatus,icon:STATUS_GLYPH[cycStatus]||'•'}})+`<p class="tiny muted" data-cycle-progress>${esc(prog.summary)}${prog.detailText?' · '+esc(prog.detailText):''}${prog.partial?' · '+esc(uiText('Cobertura parcial: sin porcentaje global')):''} · <a href="#cycle-gateconds">${esc(uiText('Ver condición de cierre'))}</a></p>`;
  const row=kind=>x=>{const status=x.raw?.status||uiText("Reportado");return `<button class="bp-item ${['done','closed'].includes(status)?'done':''}" data-go="${esc(x.id)}"><span class="bp-item-main"><b>${esc(x.name)}</b><span>${esc(kind==='task'?(x.sub||x.raw?.assignee||'—'):(x.sub||''))}</span></span>${statusIcon(status)}</button>`};
  const list=(arr,kind,empty)=>arr.length?`<div class="bp-list">${arr.map(row(kind)).join('')}</div>`:notice(empty,true);
  return `<section class="panel gcard section"><div class="gatehead"><div><div class="eyebrow">${uiText("Ficha de ciclo")}</div><h2>${esc(ind.cycle?.id||cid)} ${pill(ind.cycle?.status||e.raw.status)}</h2><p class="muted" style="margin:6px 0 0;max-width:70ch">${esc(project)} ${uiText("· cierre y ejecución del ciclo")}</p></div><div class="gateverdict ${vd.st}"><b>${esc(vd.t)}</b><span>${esc(vd.s)}</span></div></div>${cycleMap}<div class="gateconds" id="cycle-gateconds">${chip(cl.tasks_open,uiText("Tareas abiertas"),(cl.tasks_open??0)>0?'pend':'ok',tcol)}${chip(cl.tasks_blocked,uiText("Tareas bloqueadas"),(cl.tasks_blocked??0)>0?'pend':'ok',tcol)}${chip(cl.blocked_blps,uiText("Contratos bloqueados"),(cl.blocked_blps??0)>0?'pend':'ok',bcol)}${chip(gatesTxt,uiText("Compuertas del manifiesto"),gatesSt)}${chip(sealTxt,uiText("Sello del ciclo"),sealSt)}</div><div class="gmeta">${meta(uiText("Proyecto"),ind.project?.id||project)}${meta(uiText("Ámbito"),ind.project?.scope||project)}${meta(uiText("Manifiesto"),mf.present?(mf.status||'presente'):uiText("no suministrado"))}${meta(uiText("Cierre"),mf.closed_at)}${meta(uiText("Sello"),sealTxt)}${meta(uiText("Pendientes"),cl.pending)}${meta(uiText("Inconsistente"),ind.cycle?.inconsistent?uiText("sí"):'no')}</div>${flagLines?`<div class="section">${flagLines}</div>`:''}${blockedRows?`<div class="gateblocked">${blockedRows}</div>`:''}<p class="tiny muted">${uiText("Puerta calculada por indicators.cycle — la misma computación que lee un agente MCP. Ausencia de dato no equivale a condición cumplida.")}</p></section>
<div class="grid columns section"><div>${panel(`${uiText("Blueprints documentados del ciclo ·")} ${bs.length}`,list(bs,'blp',uiText("Sin blueprints incluidos en esta lectura."))+`<p class="tiny muted" style="margin-top:8px">${fmt(ind.blueprints?.total)} ${uiText("por indicators.cycle ·")} ${bs.length} ${uiText("incluidos en esta lectura. Clic para abrir el contrato.")}</p>`)}${panel(`${uiText("Tareas documentadas del ciclo ·")} ${ts.length}`,list(ts,'task',uiText("Sin tareas incluidas en esta lectura."))+`<p class="tiny muted" style="margin-top:8px">${fmt(ind.tasks?.total)} ${uiText("por indicators.cycle ·")} ${ts.length} ${uiText("incluidas en esta lectura. Clic para abrir la tarea.")}</p>`)}</div><div>${namedSection('gates',uiText("Compuertas del manifiesto"),`${mf.present?facts({'Estado del manifiesto':mf.status,'Fecha de cierre':mf.closed_at,'Sello':sealTxt}):''}${gateItems}`)}${blockedRows?namedSection('closure',uiText("Bloqueos del cierre"),blockedRows):''}${namedSection('provenance',uiText("Procedencia"),facts({'Handler':'indicators.cycle','Proyecto':ind.project?.id||project,'Ámbito':ind.project?.scope,'Lectura':ind.generated_at,'Nivel':'ciclo'}),btn(e.parent,uiText("↑ Proyecto"),'btn-ghost'))}</div></div>`;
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
  const evRes=explicitEvidence({project,cycle,kind:'blueprint',id:bpId},S.events,{sourceOk:true,coverage:'complete',defaultProject:project});
  const evR=evRes.status==='error'?{state:'error',error:evRes.error||'error'}:{state:'success',data:evRes.items,status:evRes.status,label:evRes.label};
  if(evR.state==='success')for(const ev of evR.data||[])REL_EV.set(ev.id,ev);
  const cov=resolutionCoverage(tasks,acs||[]),summary=evidenceSummary(ind.evidence||'');
  const status=b.status||e.raw.status||'unknown';
  const blocked=!!att.blocked||status==='blocked';
  const health=blocked?{get t(){return uiText("Bloqueado")},cls:'bad',get sub(){return uiText("Requiere intervención antes de avanzar")}}:(status==='done'||status==='closed')?{get t(){return uiText("Cerrado")},cls:'ok',get sub(){return uiText("Contrato finalizado")}}:(status==='in_progress')?{get t(){return uiText("En curso")},cls:'warn',get sub(){return uiText("Ejecución en progreso")}}:{t:stateLabel[status]||status,cls:stateClass(status)||'',get sub(){return uiText("Estado reportado por indicadores")}};
  const cycleGo=E.has(scid(project,cycle))?scid(project,cycle):null;
  const pct=(d,n)=>n>0?Math.round(d/n*100):null;
  const prog=(label,done,total,source,view)=>{const p=pct(done,total);return `<div class="blp-prog"><div class="between"><b class="small">${esc(label)}</b><span class="tiny muted">${total>0?`${fmt(done)}/${fmt(total)} · ${p}%`:uiText("No reportado")}</span></div><div class="bar" aria-hidden="true"><i style="width:${p??0}%;background:${p===100?'var(--green)':p==null?'var(--line)':'var(--teal)'}"></i></div><div class="between"><span class="tiny muted">${uiText("Fuente:")} ${esc(source)}</span>${view?`<button class="btn-ghost" data-view="${esc(view)}">${uiText("Ver en contenido")}</button>`:''}</div></div>`};
  const evs=evR.state==='success'?(evR.data||[]):[];
  const recent=[...evs].sort((a,b)=>String(b.ts||b.at||'').localeCompare(String(a.ts||a.at||''))).slice(0,5);
  /* §spec.2: los botones data-view se retiraron — la conmutación de vista la
   * da viewTabs (único). Quedan solo acciones: registro original + ir al ciclo. */
  const quick=`<div class="row blp-quick"><button class="btn-ghost" data-act="toggle-source">${uiText("Registro original")}</button>${cycleGo?`<button class="btn-ghost" data-go="${esc(cycleGo)}">${uiText("Ciclo")} ${esc(cycle)}</button>`:''}</div>`;
  const metaFacts=facts({Proyecto:project,Ciclo:cycle,Estado:stateLabel[status]||status,Prioridad:idn.priority,Complejidad:idn.complexity,Gobernador:idn.governor,Ejecutor:idn.executor,Actualizado:idn.updated_at||idn.created_at||'—'});
  const objBlock=det.state==='loading'?`<p class="small muted">${uiText("Cargando objetivo desde el contrato…")}</p>`:objective?`<p class="blp-obj">${esc(objective)}</p><button class="btn-ghost" data-view="content">${uiText("Ver objetivo en contenido")}</button>`:`<p class="small muted">${uiText("Objetivo no disponible en esta lectura.")}</p><button class="btn-ghost" data-view="content">${uiText("Abrir contenido")}</button>`;
  const decisions=[];
  if(att.human_gate||att.human_gates)decisions.push(`${uiText("Solicitud de decisión reportada:")} ${esc(String(att.human_gate||att.human_gates))}`);
  if(idn.verification_loop)decisions.push(`${uiText("Bucle de verificación:")} ${esc(String(idn.verification_loop))}`);
  const blockBlock=blocked?`<div class="notice bad" role="status"><b>${uiText("Bloqueo reportado")}</b><p class="small" style="margin:4px 0 0">${uiText("El contrato figura bloqueado. Causa/dependencia/HUMAN no suministrados en esta lectura; revisar contrato y evidencia antes de actuar.")}</p></div>`:`<p class="small muted">${uiText("Sin bloqueos reportados en esta lectura.")}</p>`;
  const decBlock=decisions.length?`<ul class="blp-mini">${decisions.map(d=>`<li>${d}</li>`).join('')}</ul>`:`<p class="small muted">${uiText("Sin solicitudes de decisión explícitas en esta lectura.")}</p>`;
  const actBody=evR.state==='loading'?notice(uiText("Consultando actividad reciente…"),true):evR.state==='error'?readError(evR,evKey):recent.length?`<div class="bp-list">${recent.map(ev=>`<button class="bp-item" data-ev-id="${esc(ev.id)}"><span class="bp-item-main"><b>${esc(ev.kind||'evento')} · ${esc(ev.id)}</b><span>${esc([ev.ts||ev.at,ev.agent,ev.task].filter(Boolean).join(' · '))}</span></span>${statusIcon('current')}</button>`).join('')}</div><p class="tiny muted">${evs.length} ${uiText("eventos PULSE mencionan")} ${esc(bpId)} ${uiText("en la lectura · fuente: evidence_list/evidence_read.")}</p>`:emptyState({title:evRes.status==='partial'?uiText('Cobertura parcial'):uiText('Sin evidencia vinculada'),what:evRes.status==='partial'?uiText('Algunos eventos no declaran ámbito completo; no se cuentan como vínculo explícito.'):uiText('No hay eventos vinculados explícitamente a este BLP en su ciclo actual. Una mención textual solo cuenta como búsqueda.'),actionLabel:uiText('Actualizar datos'),actionAttrs:'data-act="refresh"'});
  const evProgSource=ind.evidence?'indicators.blueprint.evidence':uiText("evidence no declarada");
  const blpMap=stateMap({percent:pct(doneT,tasks.length),done:doneT,total:tasks.length,blocked:blocked?1:null,blockedLabel:uiText("Bloqueado"),label:uiText("Tareas §14"),status:{cls:health.cls,label:health.t,icon:blocked?'✕':(health.cls==='ok'?'✓':'◐')}});
  return `<section class="panel section blp-summary"><div class="blp-hero"><div><div class="eyebrow">${uiText("Resumen de contrato")}</div><div class="blp-statusline"><span class="pill ${health.cls}">${esc(health.t)}</span><span class="small muted">${esc(health.sub)}</span></div><div style="margin-top:10px">${objBlock}</div></div><div class="blp-hero-side">${quick}</div></div>${blpMap}${metaFacts}</section>
<div class="grid columns section"><div>${namedSection('progress',uiText("Progreso real"),`<div class="blp-proglist">${prog(uiText("Tareas §14"),doneT,tasks.length,'indicators.blueprint + blueprint_read §14','content')}${prog(uiText("Criterios §12"),doneA,acs?acs.length:0,det.state==='success'?'blueprint_read §12':uiText("blueprint_read §12 (pendiente)"),'content')}${prog(uiText("Compuertas de contrato"),ct.gates_passed??null,ct.gates_total??null,'indicators.blueprint.contract.gates','content')}${(()=>{const n=evR.state==='success'?evs.length:null;return `<div class="blp-prog"><div class="between"><b class="small">${uiText("Eventos PULSE vinculados")}</b><span class="tiny muted">${n==null?uiText("No reportado"):fmt(n)+' menciones'}</span></div><div class="bar" aria-hidden="true"><i style="width:${n>0?100:0}%;background:${n>0?'var(--blue)':(n==null?'var(--line)':'var(--line)')}"></i></div><div class="between"><span class="tiny muted">${uiText("Fuente: evidence_list/evidence_read")}</span><button class="btn-ghost" data-view="relations">${uiText("Ver relaciones")}</button></div></div>`})()}</div><p class="tiny muted" style="margin-top:10px">${uiText("§14/§12 se leen del cuerpo del contrato; compuertas desde indicators.blueprint.contract; PULSE son menciones en traza, no evidencia por ítem.")}</p>`)}${namedSection('activity',uiText("Actividad reciente"),actBody)}</div><div>${namedSection('decisions',uiText("Bloqueos y decisiones"),blockBlock+'<div style="margin-top:10px">'+decBlock+'</div>')}${namedSection('shortcuts',uiText("Accesos rápidos"),`<div class="blp-access"><button class="btn-secondary" data-view="content">${uiText("Abrir contenido del BLP")}</button><button class="btn-secondary" data-view="relations">${uiText("Ver relaciones")}</button>${cycleGo?`<button class="btn-secondary" data-go="${esc(cycleGo)}">${uiText("Abrir ciclo")} ${esc(cycle)}</button>`:''}<button class="btn-secondary" data-act="toggle-source">${uiText("Ver registro original")}</button></div><p class="tiny muted" style="margin-top:10px">${uiText("Navegación de solo lectura. La fuente de verdad sigue siendo el contrato y los handlers MCP.")}</p>`)}${namedSection('evidence',uiText("Evidencia declarada"),summary.length?`<div class="ev-summary">${summary.map(s=>`<p class="brain-text">${esc(s)}</p>`).join('')}</div>`:notice(uiText("El contrato no declara evidencia de cierre."),true),`<span class="tiny muted">${uiText("Fuente: indicators.blueprint.evidence")}</span>`)}</div></div>`;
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
  const orderChips=chip(o.objective_supplied?uiText("sí"):null,uiText("Objetivo declarado"),o.objective_supplied?'ok':'pend')
    +chip(o.steps?.length??null,uiText("Pasos del procedimiento"),o.procedure_supplied?'ok':'pend')
    +chip(o.claims?.length??null,uiText("Criterios de aceptación"),o.criteria_supplied?'ok':'pend')
    +chip(evd.present?uiText("sí"):null,uiText("Evidencia registrada"),evd.present?'ok':'pend');
  return `<section class="panel gcard section"><div class="gatehead"><div><div class="eyebrow">${uiText("Orden de trabajo")}</div><h2>${esc(tk.id||e.raw.id)} ${pill(tk.status||e.raw.status)}</h2><p class="muted" style="margin:6px 0 0;max-width:70ch">${esc(o.objective||uiText("Objetivo no declarado en la orden."))}</p></div><div class="gateverdict ${tk.status==='blocked'?'pend':tk.status==='done'?'ok':''}"><b>${esc(stateLabel[tk.status]||tk.status||uiText("Reportado"))}</b><span>${att.claimed?`${uiText("Asignada a")} `+esc(idn.assignee||'—'):uiText("Sin asignación documentada")}</span></div></div><div class="gateconds">${orderChips}</div><p class="tiny muted">${uiText("Orden calculada por indicators.task — la misma computación que lee un agente MCP. Tarea gobernada T-NNN; los ítems T-N.N del contrato viven en el blueprint. Ausencia de dato no equivale a condición cumplida.")}</p></section>
<div class="grid columns section"><div>${namedSection('procedure',uiText("Procedimiento declarado"),o.procedure_supplied?`<div class="exlist">${stepRows}</div>`:notice(uiText("La orden no declara pasos de procedimiento."),true))}${namedSection('acceptance',uiText("Criterios de aceptación"),o.criteria_supplied?`<div class="exlist">${claimRows}</div>`:notice(uiText("La orden no declara criterios de aceptación."),true))}</div><div>${namedSection('responsibility',uiText("Responsabilidad"),facts({'Asignada a':idn.assignee,'Gobernador':idn.governor,'Prioridad':idn.priority,'Complejidad':idn.complexity,'Creada':idn.created,'Actualizada':idn.updated}))}${namedSection('closure-evidence',uiText("Evidencia de cierre"),evd.present?`<p class="small">${esc(evd.text)}</p>`:notice(uiText("Evidencia no registrada — el cierre no está documentado."),true))}${namedSection('provenance',uiText("Procedencia"),facts({'Handler':'indicators.task','Proyecto':ind.project?.id,'Ámbito':ind.project?.scope,'Lectura':ind.generated_at,'Nivel':'tarea'}),btn(e.parent,uiText("↑ Ciclo"),'btn-ghost'))}</div></div>`;
}
function announce(msg){const el=$('status');if(el)el.textContent=msg}
let zoomOrigin=null;
function decorateCharts(){
  for(const el of $('inner').querySelectorAll('[data-chart]')){
    if(el.querySelector(':scope > .zoombtn'))continue;
    if(!el.dataset.chartSpec){const inner=el.querySelector('[data-chart-spec]');if(inner)el.dataset.chartSpec=inner.dataset.chartSpec;}
    el.classList.add('zoomwrap');
    const b=document.createElement('button');b.type='button';b.className='zoombtn';b.dataset.zoom=el.dataset.chart;b.setAttribute('aria-label',`${uiText("Ampliar gráfico:")} `+el.dataset.chart);b.title=uiText("Ampliar");b.textContent='⤢';
    el.appendChild(b);
    if(el.dataset.chartSpec){
      try{
        const spec=JSON.parse(decodeURIComponent(el.dataset.chartSpec))
        if(spec.segments?.length){
          const detail=document.createElement('details')
          detail.className='wb-data'
          detail.innerHTML='<summary>'+tr('Ver datos','Show data')+'</summary>'+d3Adapter.accessibleTable(spec)
          el.append(detail)
        }
      }catch{}
    }
  }
  attachTooltip($('inner'));
}
let zoomClosing=false;
function openZoom(title,html,sub,eyebrow=uiText("Vista ampliada")){
  zoomOrigin=document.activeElement;zoomClosing=false;
  if($('zoomeyebrow'))$('zoomeyebrow').textContent=eyebrow;$('zoomtitle').textContent=title;if($('zoomsub'))$('zoomsub').textContent=sub||'';$('zoombody').innerHTML=html;attachTooltip($('zoombody'));
  const z=$('zoomback');z.classList.remove('closing');z.hidden=false;
  document.querySelector('.app').inert=true;z.querySelector('[data-act=close-zoom]').focus();
  announce(`${uiText("Gráfico ampliado:")} `+title);
}
function closeZoom(){
  const z=$('zoomback');if(!z||z.hidden||zoomClosing)return;zoomClosing=true;
  const finish=()=>{if(authDenied)return;z.classList.remove('closing');z.hidden=true;zoomClosing=false;document.querySelector('.app').inert=false;if(zoomOrigin&&document.contains(zoomOrigin))zoomOrigin.focus();zoomOrigin=null;announce(uiText("Ampliación cerrada"));};
  if(UI.prefs.workbench.motion==='reduce'||matchMedia('(prefers-reduced-motion: reduce)').matches){finish();return}
  z.classList.add('closing');setTimeout(finish,170);
}
function handlerHint(e){const src=String(e?.source||'').split(' / ')[0],t=glosario(src);return t?`<p class="tiny muted" style="margin:-4px 0 12px">${esc(t)}</p>`:''}
function detail(e){let r=e.raw||{},body='';if(e.id.startsWith('cycle:')){let ind=cycleIndicators(e.scope.project,r.id);if(ind&&ind.state==='loading')body=notice(uiText("Consultando indicadores del ciclo vía indicators.cycle…"),true);else if(ind&&ind.error)body=notice(`${uiText("Indicadores del ciclo no disponibles:")} `+ind.error,true);else if(ind)body=cycleVision(e,ind);else body=notice(uiText("Lectura viva requerida para los indicadores del ciclo."),true);}
else if(e.id.startsWith('blp:')){let ind=blpIndicators(e.scope.project,e.scope.cycle,r.id);if(ind&&ind.state==='loading')body=notice(uiText("Consultando indicadores del blueprint vía indicators.blueprint…"),true);else if(ind&&ind.error)body=notice(`${uiText("Indicadores del blueprint no disponibles:")} `+ind.error,true);else if(ind)body=blpVision(e,ind);else body=notice(uiText("Lectura viva requerida para los indicadores del blueprint."),true);}
else if(e.id.startsWith('task:')){let ind=taskIndicators(e.scope.project,e.scope.cycle,r.id);if(ind&&ind.state==='loading')body=notice(uiText("Consultando indicadores de la tarea vía indicators.task…"),true);else if(ind&&ind.error)body=notice(`${uiText("Indicadores de la tarea no disponibles:")} `+ind.error,true);else if(ind)body=taskVision(e,ind);else body=notice(uiText("Lectura viva requerida para los indicadores de la tarea."),true);}else if(e.id.startsWith('event:')){body=eventVision(e);}else if(e.id.startsWith('skill:')){body=skillVision(e);}else if(e.id.startsWith('loop:')){body=loopVision(e);}else if(e.id.startsWith('identity:')){body=identityView(e);}else body=namedSection('detail',uiText("Detalle documentado"),`${facts(Object.fromEntries(Object.entries(r).filter(([k,v])=>typeof v!=='object'||v===null).map(([k,v])=>[k,v])))}${e.id.startsWith('session:')?notice(r.total_seconds==null?uiText("elapsed_seconds representa una ventana; tiempo total no suministrado."):uiText("Tiempo total reportado por la fuente; no se interpreta como productividad.")):notice(uiText("Solo se muestra la información incluida en el paquete."),true)}`);return entityHead(e,e.scope?.project?[e.scope.project,e.scope.cycle,e.name!==e.scope.cycle?e.name:null].filter(Boolean).join(' / '):undefined)+(cur().sourceOpen?sourceView(e):'')+handlerHint(e)+(e.scope?.project&&e.scope.project!==BASE?scopeCtl(e.scope.project):'')+`<div role="tabpanel">${cur().view==='contract'?identityContract(e):cur().view==='content'?artifactView(e):cur().view==='relations'?relations(e):cur().view==='source'?sourceView(e):body}</div>`}
function sources(){const r=S.drift;return heading(uiText("Inteligencia de gobierno"),uiText("Fuentes y confianza"),uiText("Comprueba la procedencia, distingue discrepancias y conoce el límite de cada lectura."))+`<div class="grid columns"><div>${namedSection('inventory',uiText("Reconciliación del inventario"),`<div class="comparebars" data-chart="${uiText("Reconciliación del inventario")}">${[[uiText("Listados"),W.registered_projects],['meta-brain',W.meta_brain_projects],[uiText("Raíces .arqux"),W.governed_roots]].map(([k,v])=>`<div class="compareline"><span>${esc(k)}</span><div class="bar"><i style="width:${typeof v==='number'?v/Math.max(W.registered_projects||0,W.meta_brain_projects||0,W.governed_roots||0,1)*100:0}%;background:var(--teal)"></i></div><b>${fmt(v)}</b></div>`).join('')}</div><div style="margin-top:12px">${notice(uiText("Son conjuntos con definiciones distintas. No se conoce la correspondencia individual; no son una serie temporal."))}</div>`)}${namedSection('consistency',uiText("Consistencia del proyecto"),dist(A.blps))}${confidencePanel(r)}</div><div>${namedSection('coverage',uiText("Cobertura individual"),`<div class="stack" data-chart="${uiText("Cobertura individual")}">${[['Blueprints',S.blps.length,A.blps?.total,'blueprints',true],[uiText("Tareas"),S.tasks.length,A.tasks?.total,'tasks',true],[uiText("Eventos"),S.events.length,A.events,'trace',true],[uiText("Lecciones"),null,A.lessons,'knowledge',false]].map(([k,n,t,id,detail])=>`<div><div class="between"><button class="btn-ghost" data-go="${id}">${k}</button><b class="small">${detail?`${fmt(n)} / ${fmt(t)}`:`${fmt(t)} ${uiText("reportadas · sin detalle individual")}`}</b></div>${detail?`<div class="bar"><i style="width:${typeof t==='number'&&t>0?Math.min(100,n/t*100):0}%;background:var(--teal)"></i></div>`:''}</div>`).join('')}</div><div style="margin-top:12px">${facts({'Filas de proyectos':S.projects.length,'Identidades':S.identities.length,'Sesiones':S.sessions.length,'Ciclos incluidos':S.cycles.length,'Señales de deriva':S.drift.length})}</div><p class="tiny muted" style="margin-top:10px">${uiText("Cobertura del archivo, no completitud del workspace. El detalle individual se incluye solo para el proyecto activo; Lecciones se declara como conteo reportado, sin detalle individual en la lectura.")}</p>`)}${namedSection('active-source',uiText("Fuente activa"),`${facts({'Modo':provenanceMode(),'Fuente':sourceLabel(),'Gráficos':engineMode()==='custom'?'Custom SVG · rollback':ENGINE.id+' · '+ENGINE.license,'Captura':S.generated_at,get 'Autoridad'(){return uiText("Solo lectura")}})}<p class="tiny muted">${uiText("Los datos de otras capturas no se mezclan con la lectura activa.")}</p>`)}</div></div>`}
/* Gobierno (BLP-008): jerarquía salud → controles → capacidades; procedencia
 * visible por bloque; estados explícitos (dato / no suministrado / vacío
 * confirmado / error de lectura); solo lectura, sin acciones mutantes. */
function governance(){
  const src='workspace.status + project.status · snapshot vivo (misma computación que indicators.workspace)';
  const gov=S.governance||{},health=Array.isArray(gov.health)?gov.health:[];
  const controls=health.length?`<div class="bp-list knowledge-list">${health.map(h=>`<div class="bp-item"><span class="bp-item-main"><b>${esc(h.name)}</b><span>${esc(h.detail||uiText("control de salud reportado"))}</span></span>${pill(h.status||'reportado')}</div>`).join('')}</div>`:notice(uiText("La fuente no suministró controles de salud en esta lectura (ausencia reportada, no error)."),true);
  const skills=S.knowledge?.skills||[],loops=S.knowledge?.loops||[];
  const skillsList=skills.length?`<div class="bp-list knowledge-list">${skills.map(s=>{const name=typeof s==='string'?s:s?.name;return `<button class="bp-item" data-go="${esc('skill:'+name)}"><span class="bp-item-main"><b>${esc(name)}</b><span>${uiText("skill listada por la fuente")}</span></span><span class="pill">SKILL</span></button>`}).join('')}</div>`:notice('skill.list no devolvió skills en esta lectura (vacío confirmado).',true);
  const loopsList=loops.length?`<div class="bp-list knowledge-list">${loops.map(l=>`<button class="bp-item" data-go="${esc('loop:'+l.name)}"><span class="bp-item-main"><b>${esc(l.name)}</b><span>${esc(l.state||'—')}${l.recurrence?' · '+esc(l.recurrence):''}</span></span><span class="pill">LOOP</span></button>`).join('')}</div>`:notice('loop.list no devolvió loops en esta lectura (vacío confirmado).',true);
  // Capacidades bajo demanda: handler.list + cycle.list en un solo recurso.
  const capsKey='gov:caps',caps=token?resource(capsKey,async()=>{const [hl,cl]=await Promise.allSettled([apiCall(token,'handler_list',{tier:'FULL',limit:500}),apiCall(token,'cycle_list',{path:projectPath(S.projects,BASE)})]);return {hl,cl}}):null;
  const capsGuard=()=>!caps?notice(uiText("La lectura viva no está autorizada; este bloque no se consultó."),true):caps.state==='loading'?notice(uiText("Consultando handler.list y cycle.list…"),true):caps.state==='error'?readError(caps,capsKey):null;
  const handlersBody=()=>{const g=capsGuard();if(g)return g;const v=caps.data.hl;if(v.status!=='fulfilled')return notice(`handler.list no respondió (${esc(String(v.reason?.message||v.reason))}${uiText("); error de lectura, no ausencia. El resto del tablero se conserva.")}`);const d=v.value||{},cats=Object.entries(d).filter(([k])=>!k.startsWith('_')).map(([k,v])=>({k,n:typeof v?.count==='number'?v.count:Array.isArray(v?.handlers)?v.handlers.length:null}));const total=typeof d._total==='number'?d._total:cats.reduce((s,c)=>s+(c.n||0),0);if(!cats.length)return notice('handler.list respondió sin categorías (vacío confirmado).',true);return `<p class="small muted">${fmt(total)} ${uiText("handlers en")} ${cats.length} dominios.</p><div class="bp-list knowledge-list">${cats.map(c=>`<div class="bp-item"><span class="bp-item-main"><b>${esc(c.k)}</b><span>${c.n==null?uiText("conteo no suministrado"):fmt(c.n)+' handlers'}</span></span><span class="pill">${c.n==null?'—':fmt(c.n)}</span></div>`).join('')}</div><p class="tiny muted">Fuente: handler.list(tier=FULL) · lectura ${esc(caps.at)}</p>`};
  const cyclesBody=()=>{const g=capsGuard();if(g)return g;const v=caps.data.cl;if(v.status!=='fulfilled')return notice(`cycle.list no respondió (${esc(String(v.reason?.message||v.reason))}${uiText("); error de lectura, no ausencia. El resto del tablero se conserva.")}`);const d=v.value||{},arr=Array.isArray(d.cycles)?d.cycles:typeof d.cycles==='string'?d.cycles.split(',').filter(Boolean):[];if(!arr.length)return notice('cycle.list respondió sin ciclos (vacío confirmado).',true);const open=new Set(S.cycles.filter(c=>c.status==='open').map(c=>c.id));return `<div class="bp-list knowledge-list">${arr.map(c=>{const id=typeof c==='string'?c:c?.id,st=typeof c==='object'&&c?.status?c.status:open.has(id)?'open':'closed';const eid=cid(id);return `<button class="bp-item" data-go="${esc(eid)}"><span class="bp-item-main"><b>${esc(id)}</b><span>${uiText("ciclo del proyecto ARQUX")}</span></span>${pill(st)}</button>`}).join('')}</div><p class="tiny muted">${uiText("Fuente: cycle.list (proyecto ARQUX) ·")} ${arr.length} ${uiText("ciclos · lectura")} ${esc(caps.at)}</p>`};
  return heading(uiText("Gobierno"),uiText("Salud y políticas"),uiText("Tablero de gobierno de solo lectura: salud, controles y capacidades con procedencia por bloque."),btn('sources',uiText("Fuentes y confianza"),'button primary'))
    +`<div class="grid metrics packing-grid">${metric(null,W.health.pass,'Pass',uiText("controles de salud"),'greentext')}${metric(null,W.health.warn,'Warn',uiText("controles de salud"),'warntext')}${metric(null,W.health.fail,'Fail',uiText("controles de salud"))}${metric(null,health.length,uiText("Controles"),uiText("reportados por la fuente"))}</div>`
    +`<div class="grid columns"><div>${namedSection('checks',uiText("Controles de salud"),controls)}${namedSection('distribution',uiText("Distribución de salud"),dist(W.health)+`<p class="tiny muted">${uiText("Fuente:")} ${src} · ${health.length} ${uiText("controles reportados.")}</p>`)}</div><div>${namedSection('policies',uiText("Políticas e integración"),facts({'Política reportada':gov.policies==null?uiText("No suministrado por la fuente"):gov.policies,'Integraciones':gov.integrations==null?uiText("No suministrado por la fuente"):gov.integrations})+notice(uiText("Políticas e integraciones se reportan como descripción de la fuente, no como entidades listables; ninguna acción mutante se ofrece."),true)+`<p class="tiny muted">${uiText("Fuente:")} ${src}.</p>`)}</div></div>`
    +`<div class="grid columns"><div>${namedSection('skills','Skills',skillsList+`<p class="tiny muted">${uiText("Fuente: skill.list (snapshot) ·")} ${skills.length} listadas.</p>`)}${namedSection('loops','Loops',loopsList+`<p class="tiny muted">${uiText("Fuente: loop.list (snapshot) ·")} ${loops.length} listados.</p>`)}</div><div>${namedSection('handlers',uiText("Handlers MCP"),handlersBody())}${namedSection('cycles',uiText("Ciclos del proyecto"),cyclesBody())}</div></div>`
    +`<p class="tiny muted">${uiText("Fuente global: snapshot vivo (indicators.collect_workspace)")}${S.generated_at?` ${uiText("· generado")} `+esc(S.generated_at):''} ${uiText("· handler.list y cycle.list bajo demanda · solo lectura: ningún control de este tablero muta governance.")}</p>`;
}
function openSession(project,ref){
  if(!token)return toast(uiText("La ficha de sesión requiere lectura viva."));
  let base;try{base=projectPath(S.projects,project)}catch{toast(uiText("Proyecto sin ruta canónica"));return}
  openZoom(ref,notice(uiText("Consultando sesión y timelog…"),true),`${project} · timelog`,uiText("Sesión"));
  Promise.all([
    apiCall(token,'session_status',{session_ref:ref,path:base}),
    apiCall(token,'timelog_query',{session_ref:ref,view:'session',path:base+'/.arqux'})
  ]).then(([status,timelog])=>{
    const html=renderSessionFicha(status,timelog,{project,at:new Date().toLocaleString(locale())});
    if($('zoombody')){$('zoombody').innerHTML=html;attachTooltip($('zoombody'))}
  }).catch(err=>{
    if($('zoombody'))$('zoombody').innerHTML=`<div class="notice">${uiText("No se pudo leer la sesión")} ${esc(ref)}: ${esc(String(err?.message||err))}</div>`;
  });
}
function eventVision(e,bare=false){
  const ref=evidenceRef(e.raw?.id||e.id,e.scope?.project),rec=ref?EV.get(e.id):null;
  if(ref&&token&&!rec)readEvidence(e.id);
  const live=rec?.state==='success'?rec.event:null;
  const ev=live||{id:e.raw?.id||e.id,kind:e.raw?.kind,agent:e.raw?.actor,payload:e.raw?.detail};
  const project=e.scope?.project,cycle=ev.cycle||e.scope?.cycle,links=[];
  if(ev.task&&cycle&&E.has(stid(project,cycle,ev.task)))links.push(`<button class="btn-secondary" data-go="${esc(stid(project,cycle,ev.task))}">${uiText("Tarea")} ${esc(ev.task)}</button>`);
  if(ev.cycle&&E.has(scid(project,ev.cycle)))links.push(`<button class="btn-secondary" data-go="${esc(scid(project,ev.cycle))}">${uiText("Ciclo")} ${esc(ev.cycle)}</button>`);
  if(ev.ses_ref)links.push(`<button class="btn-secondary" data-sesref="${esc(ev.ses_ref)}" data-sesproject="${esc(project||BASE)}">${uiText("Sesión")} ${esc(ev.ses_ref)}</button>`);
  const sesKey='sesctx:'+(project||BASE)+'/'+String(ev.ses_ref||'');
  return renderEventFicha(ev,{bare,linksHtml:links.join(''),evidenceHtml:evidenceReadPanel(e)+sessionContextPanel(project||BASE,ev.ses_ref||'',sesKey)});
}
function skillSummaryInfo(content,extra={}){
  const text=String(content||''),rawLines=text.split('\n'),lines=text.endsWith('\n')?rawLines.slice(0,-1):rawLines,activation={};
  for(const line of lines){
    if(!/^IDN:[A-Za-z0-9_.-]+\{/.test(line)||!/\bname:"/.test(line))continue;
    const rx=/\b(name|description|version|license|compatibility|trigger):"((?:[^"\\]|\\.)*)"/g;let m;
    while((m=rx.exec(line)))activation[m[1]]=m[2].replace(/\\"/g,'"').replace(/\\\\/g,'\\');
    if(activation.name)break;
  }
  const sections=[];let cur=null,total=0;
  for(const line of lines){
    const sm=line.match(/^\$(\d+)\s*:\s*(.*)$/);
    if(sm){cur=sm[1]==='0'?null:{id:'$'+sm[1],title:sm[2].trim()||'—',entries:0,sigils:[]};if(cur)sections.push(cur);continue}
    if(line.trim()==='$0'){cur=null;continue}
    const em=line.match(/^([A-Z][A-Z0-9_]*):[A-Za-z0-9_.-]+\{/);
    if(!em||!cur)continue;
    total++;cur.entries++;if(!cur.sigils.includes(em[1]))cur.sigils.push(em[1]);
  }
  return {activation,sections,sectionsCount:sections.length,entriesCount:total,lines:lines.length,size:extra.size};
}
function skillVision(e){
  if(!token)return notice(uiText("La ficha de skill requiere lectura viva."),true);
  const key='skill:read:'+e.id,r=resource(key,async()=>{const d=await apiCall(token,'skill_get',{name:e.raw?.name||e.name,path:projectPath(S.projects,projectOf(e))});return d});
  if(r.state==='loading')return notice(uiText("Consultando skill…"),true);
  if(r.state==='error')return readError(r,key);
  const content=requireText(r.data,'content');
  return renderSkillSummary({name:r.data.name||e.name},skillSummaryInfo(content,{size:r.data.size}));
}
function loopVision(e){return renderLoopFicha(e.raw||{})}
function identityCreatePanel(){
  const field=(fid,label,ph='')=>`<label class="field"><span>${label}</span><input id="${fid}" placeholder="${esc(ph)}" /></label>`;
  return `<section class="panel section"><div class="sectionhead"><h2>${uiText("Nueva identidad")}</h2><button class="btn-secondary" data-new-identity-cancel="1">${uiText("Cancelar")}</button></div><div class="packing-grid identity-form">${field('newIdentityId',uiText("ID de agente"),'mi-agente')}${field('newIdentityName',uiText("Nombre"))}${field('newIdentityRole',uiText("Rol"))}${field('newIdentityGroup',uiText("Grupo"))}<label class="field full"><span>${uiText("Propósito")}</span><textarea id="newIdentityPurpose" rows="3"></textarea></label></div><div class="identity-actions"><label class="contract-confirm"><input type="checkbox" id="identityCreateConfirm"> ${uiText("Confirmo el alta de la identidad desde la plantilla.")}</label><div class="row"><button class="btn-primary" data-new-identity-save="1">${uiText("Crear identidad")}</button></div></div><div class="notice" id="identityCreateError" role="status"></div></section>`;
}
function setIdentityCreateError(msg){const el=$('identityCreateError');if(el){el.textContent=msg||'';el.hidden=!msg}}
async function saveIdentityCreate(){
  const agent_id=String($('newIdentityId')?.value||'').trim().toLowerCase();
  const name=String($('newIdentityName')?.value||'').trim();
  const role=String($('newIdentityRole')?.value||'').trim();
  const group=String($('newIdentityGroup')?.value||'').trim();
  const purpose=String($('newIdentityPurpose')?.value||'').trim();
  if(!/^[a-z0-9][a-z0-9_.-]*$/.test(agent_id)){setIdentityCreateError(uiText("ID de agente inválido."));return}
  if(!name||!role||!group||!purpose){setIdentityCreateError(uiText("Completá nombre, rol, grupo y propósito."));return}
  if(!$('identityCreateConfirm')?.checked){setIdentityCreateError(uiText("Confirmá explícitamente el alta."));return}
  try{
    const res=await apiPost(token,'identity_edit',{agent_id, create:true, confirm:true, metadata:{name,role,group,purpose}});
    IDV.delete(agent_id);IDC.delete(agent_id);IDR.delete(agent_id);
    cur().identityCreate=false;setIdentityCreateError('');
    toast(`${uiText("Identidad creada · auditoría")} ${res.event_id||''}`);
    refreshAll();
  }catch(err){setIdentityCreateError(String(err?.message||err))}
}
async function archiveIdentity(id){
  if(!window.confirm(uiText("¿Archivar esta identidad? Se moverá a archive con evidencia.")))return;
  try{
    const res=await apiPost(token,'identity_edit',{agent_id:id,archive:true,confirm:true});
    IDC.delete(id);IDR.delete(id);IDV.delete(id);toast(`${uiText("Identidad archivada · auditoría")} ${res.archive_path||''}`);go('agents');
  }catch(err){toast(String(err?.message||err))}
}
function agents(){const sr=workspaceSessionResource();const stats=sr.state==='success'?sessionStats(sr.data.rows):null;const sVal=stats?String(stats.count):(sr.state==='loading'?'…':'—');const sNote=stats?`${stats.closedCount} ${uiText("cerradas ·")} ${stats.openCount} abiertas${sr.data.failed?` · ${sr.data.failed} fallidas`:''}`:(sr.state==='error'?`${uiText("No disponible:")} ${sr.error}`:uiText("Se calcula desde timelog.summary"));const tNote=stats&&stats.closedSeconds?`${uiText("Tiempo cerrado registrado:")} ${formatDuration(stats.closedSeconds)} ${uiText("· no productivo")}`:uiText("No disponible; una ventana abierta no es tiempo productivo");return heading(uiText("Responsabilidad"),uiText("Agentes e identidades"),uiText("Identidades vigentes y sesiones documentadas; no inferir agentes activos individuales."),`<button class="btn-primary" data-new-identity="1">${uiText("Nueva identidad")}</button>`)+(cur().identityCreate?identityCreatePanel():'')+`<div class="grid metrics packing-grid">${metric('agents',W.identities,uiText("Identidades workspace"),uiText("Identidades vigentes"))}${metric(pid(BASE),A.agents,uiText("Agentes reportados del proyecto"),uiText("Proyecto activo"))}${metric('agents',sVal,uiText("Sesiones incluidas"),sNote)}${metric('agents','—',uiText("Tiempo productivo"),tNote)}</div><section class="panel flush section"><div class="panelhead"><h2>${uiText("Identidades")}</h2></div>${entityTable(children('agents').filter(e=>e.id.startsWith('identity:')))}</section>${sessionPanel('workspace')}<p class="tiny muted">${uiText("Ventana abierta ≠ tiempo productivo. La lista de sesiones agrega por proyecto y une intervalos; no suma totales.")}</p>`}
const KNOW={};
function knowLoad(key,load){
  if(!token)return {state:'auth'};
  if(KNOW[key])return KNOW[key];
  KNOW[key]={state:'loading'};
const requestEpoch=scopeEpoch;  Promise.resolve().then(load).then(d=>{if(requestEpoch!==scopeEpoch)return;KNOW[key]={state:'success',data:d,at:new Date().toISOString()};renderSoft()}).catch(e=>{if(requestEpoch!==scopeEpoch)return;KNOW[key]={state:'error',error:String(e?.message||e)};renderSoft()});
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
  if(v.source_lesson)refs.push(`<span class="pill">${uiText("lección")} ${esc(v.source_lesson)}</span>`);
  const body=`<div class="knowledge-detail-head"><div class="eyebrow">${sigil==='LNG'?uiText("Lección seleccionada"):uiText("Conocimiento seleccionado")}</div><h2>${esc(title)}</h2><p class="small muted">${uiText("Nombre canónico:")} <code>${esc(e?.name||'—')}</code></p><div class="row" style="margin:8px 0">${type?`<span class="pill">${esc(type)}</span>`:''}${status?`<span class="pill ${status==='current'?'ok':''}">${esc(status)}</span>`:''}<span class="pill">${esc(sigil)}</span></div><p class="tiny muted">${uiText("Fuente: brain.cortex §8 · solo campos y referencias declaradas; no se infiere uso ni impacto.")}</p>${refs.length?`<div class="row" style="margin:8px 0">${refs.join('')}</div>`:''}${renderKnowledgeEntry(sigil,{name:e?.name,value:v},{hideHeader:true,detail:true})}</div>`;
  return `<div class="knowledge-detail">${mdReaderSection(uiText("Detalle de la entrada"),uiText("Lector Markdown · índice, zoom y Actualizar."),body)}</div>`;
}
function knowledgeCandidates(learn){
  if(learn.state==='auth')return namedSection('candidates',uiText("Candidatos de aprendizaje"),notice(uiText("Requiere lectura viva autorizada."),true));
  if(learn.state==='loading')return namedSection('candidates',uiText("Candidatos de aprendizaje"),notice(uiText("Consultando cortex.learn…"),true));
  if(learn.state==='error')return namedSection('candidates',uiText("Candidatos de aprendizaje"),notice('cortex.learn no disponible: '+learn.error,true));
  const data=learn.data||{},cands=data.candidates||[];
  if(!cands.length)return namedSection('candidates',uiText("Candidatos de aprendizaje"),notice(uiText("El scan no devolvió candidatos en esta lectura. No equivale a ausencia de aprendizaje."),true));
  return namedSection('candidates-read',uiText("Candidatos de aprendizaje · solo lectura"),`<p class="small muted">${uiText("Señales del motor de aprendizaje. Un candidato no es una elevación aplicada.")}</p><div class="tablewrap"><table><thead><tr><th>Target</th><th>${uiText("Acción")}</th><th>Score</th><th>${uiText("Fuentes")}</th><th>${uiText("Prioridad")}</th></tr></thead><tbody>${cands.slice(0,8).map(c=>`<tr><td>${esc(c.target||'—')}</td><td>${esc(c.suggested_action||'—')}</td><td>${esc(c.promotion_score??c.hotness_score??'—')}</td><td>${fmt((c.source_entries||[]).length)}</td><td>${esc(c.read_priority||'—')}</td></tr>`).join('')}</tbody></table></div>${cands.some(c=>(c.source_entries||[]).length)?`<details><summary>${uiText("Ver fuentes de los candidatos")}</summary>${cands.slice(0,3).map(c=>`<p class="tiny muted">${esc(c.target||'—')} · ${(c.source_entries||[]).slice(0,12).map(esc).join(', ')}${(c.source_entries||[]).length>12?' …':''}</p>`).join('')}</details>`:''}<p class="tiny muted">${uiText("Fuente: cortex.learn ·")} ${fmt(data.total)} ${uiText("entradas escaneadas. Sin botón de aplicar.")}</p>`, `<span class="tiny muted">${fmt(cands.length)} ${uiText("candidato(s)")}</span>`);
}
function knowledgeCircuit(lng,knw,learn,lessons,skills,loops){
  const lngN=knowN(lng,'entries'),knwN=knowN(knw,'entries'),ctxN=knowN(lessons,'count'),skillsN=knowN(skills,'skills'),loopsN=knowN(loops,'loops'),learnN=knowN(learn,'total'),cands=learn.state==='success'?(learn.data.candidates||[]):[];
  const entries=[...knowEntries(lng),...knowEntries(knw)],refs=entries.filter(e=>e.value?.evidence_ref||e.value?.source_lesson).length;
  const diff=lngN!=null&&ctxN!=null?ctxN-lngN:null;
  const stage=(label,n,note,tab)=>{const tag=tab?'button':'article';return `<${tag} class="knowledge-stage"${tab?` data-knowtab="${tab}"`:''}><span class="eyebrow">${esc(label)}</span><b>${n==null?'…':fmt(n)}</b><p>${esc(note)}</p></${tag}>`};
  return `<div class="packing-grid knowledge-circuit">${stage(uiText("Captura"),learn.state==='success'?cands.length:null,`${fmt(learnN)} ${uiText("entradas escaneadas · señal, no elevación")}`)}${stage(uiText("Lecciones LNG"),lngN,uiText("entradas declaradas"),'lng')}${stage(uiText("Consolidación KNW"),knwN,lngN!=null&&knwN!=null?`ratio ${knwN}/${lngN+knwN} declarado`:uiText("conteo separado"),'knw')}${stage(uiText("Capacidades"),skillsN,`${fmt(loopsN)} loops · ${fmt(skillsN)} skills`,'cap')}${stage(uiText("Aplicación declarada"),refs,uiText("entradas con evidence_ref/source_lesson"))}</div>${namedSection('reconciliation',uiText("Reconciliación"),facts({'Lecciones contextuales':ctxN,'Entradas LNG':lngN,'Diferencia':diff==null?'—':diff,'KNW':knwN,'Skills':skillsN,'Loops':loopsN})+`<p class="tiny muted">${uiText("Contextuales y entradas LNG son fuentes distintas: no se suman. La diferencia se declara, no se corrige con una cifra inventada.")}</p>`)}${knowledgeCandidates(learn)}<p class="tiny muted">${uiText("Las etapas no forman un embudo 1:1. Un candidato no es una lección; una lección no es KNW; un KNW no es una skill. La aplicación solo cuenta referencias declaradas.")}</p>`;
}
function knowledgeExplorer(sigil,res,title){
  if(!token)return namedSection('knowledge-explorer',title,notice(`${uiText("El detalle de")} `+sigil+` ${uiText("requiere lectura viva.")}`,true));
  if(res.state==='loading')return namedSection('knowledge-explorer',title,notice(`${uiText("Consultando")} `+sigil+'…',true));
  if(res.state==='error')return namedSection('knowledge-explorer',title,notice(`${uiText("No disponible:")} `+res.error,true));
  const entries=knowEntries(res),f=cur().knowledgeFilter||{},q=String(cur().knowledgeQ||'').trim().toLowerCase();
  const val=e=>e?.value||{};
  const filtered=entries.filter(e=>{const v=val(e);return (!f.type||v.type===f.type)&&(!f.status||v.status===f.status)&&(!q||JSON.stringify(e).toLowerCase().includes(q))});
  const opts=k=>[...new Set(entries.map(e=>val(e)[k]).filter(Boolean))].sort();
  const sel=(key,label,values)=>`<label>${esc(label)}<select data-knowfilter="${key}"><option value="">${uiText("Todos")}</option>${values.map(v=>`<option value="${esc(v)}" ${f[key]===v?'selected':''}>${esc(v)}</option>`).join('')}</select></label>`;
  const limit=Math.max(60,Number(cur().knowledgeLimit)||60),shown=filtered.slice(0,limit);
  const selectedKey=cur().knowledgeSel||(shown[0]?knowKey(sigil,shown[0]):null),selected=entries.find(e=>knowKey(sigil,e)===selectedKey)||shown[0];
  const list=shown.length?`<div class="knowledge-master-head"><b>${uiText("Entradas")}</b><span class="tiny muted">${shown.length} ${uiText("de")} ${filtered.length} ${uiText("· seleccioná para abrir el detalle")}</span></div><div class="bp-list knowledge-list">${shown.map(e=>{const k=knowKey(sigil,e),active=k===selectedKey,human=knowTitle(sigil,e),fullTitle=knowTitle(sigil,e,true),v=val(e);return `<button class="bp-item ${active?'active':''}" data-knowsel="${esc(k)}" aria-current="${active?'true':'false'}" title="${esc(fullTitle+' · '+e.name)}"><span class="bp-item-main"><b>${esc(human)}</b><span>${esc(e.name)} · ${esc(v.type||v.topic||v.status||'—')}</span></span><span class="pill ${active?'ok':''}">${active?uiText("Seleccionada"):esc(sigil)}</span></button>`}).join('')}</div>`:notice(uiText("Ninguna entrada coincide con los filtros actuales; no equivale a ausencia de entradas."),true);
  return namedSection('knowledge-explorer',title+` · ${fmt(knowN(res,'entries'))}`,stamp(res)+`<div class="filters knowledge-filters">${sel('type',uiText("Tipo"),opts('type'))}${sel('status',uiText("Estado"),opts('status'))}<label>${uiText("Texto")}<input type="search" id="knowledgeQ" value="${esc(cur().knowledgeQ||'')}" placeholder="${uiText("Nombre, causa, lección, prevención…")}" aria-label="${uiText("Filtrar conocimiento")}"></label><span class="tiny muted">${filtered.length} ${uiText("coincidencias /")} ${entries.length} cargadas</span></div><div class="knowledge-explorer"><div>${list}${filtered.length>shown.length?`<button class="btn-secondary" data-knowmore="1">${uiText("Ver más ·")} ${Math.min(filtered.length,shown.length+60)} ${uiText("de")} ${filtered.length}</button>`:''}</div><div>${selected?knowDetail(sigil,selected):notice(uiText("Seleccioná una entrada para ver su detalle."),true)}</div></div>`);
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
    footer:`<p class="tiny muted">${uiText("Proyección de solo lectura del contrato CORTEX de la skill. La fuente original está en CORTEX.")}</p>`,
  });
  const toolsBar=filtersToggle(filtersOpen,body.active);
  return mdReaderSection(`${uiText("Contrato curado ·")} `+name,uiText("Proyección del CORTEX · secciones colapsables · herramientas globales de lectura."),body.html,toolsBar,tools);
}
function knowledgeCapabilities(skills,loops){
  if(skills.state==='auth'||loops.state==='auth')return namedSection('capabilities',uiText("Capacidades"),notice(uiText("Requiere lectura viva autorizada."),true));
  if(skills.state==='loading'||loops.state==='loading')return namedSection('capabilities',uiText("Capacidades"),notice(uiText("Consultando skills y loops…"),true));
  if(skills.state==='error'||loops.state==='error')return namedSection('capabilities',uiText("Capacidades"),notice(`${uiText("Capacidades no disponibles:")} `+(skills.error||loops.error),true));
  const sk=skills.data.skills||[],lp=loops.data.loops||[],selected=cur().knowledgeCapSel||'',mode=cur().knowledgeCapMode==='cortex'?'cortex':'hcortex';
  const skillList=sk.length?`<div class="bp-list knowledge-list">${sk.map(s=>{const key='skill:'+s.name;return `<button class="bp-item ${selected===key?'active':''}" data-knowcap="${esc(key)}" aria-current="${selected===key?'true':'false'}"><span class="bp-item-main"><b>${esc(s.name)}</b><span>${fmt(s.size)} bytes${s.imported?` ${uiText("· importada")}`:''}</span></span><span class="pill ${selected===key?'ok':''}">${selected===key?uiText("Seleccionada"):'SKILL'}</span></button>`}).join('')}</div>`:notice(uiText("No se listaron skills en esta lectura."),true);
  const loopList=lp.length?`<div class="bp-list knowledge-list">${lp.map(l=>{const key='loop:'+l.name;return `<button class="bp-item ${selected===key?'active':''}" data-knowcap="${esc(key)}" aria-current="${selected===key?'true':'false'}"><span class="bp-item-main"><b>${esc(l.name)}</b><span>${esc(l.state||'—')} · ${esc(l.recurrence||uiText("sin recurrencia"))}</span></span><span class="pill ${selected===key?'ok':''}">${selected===key?uiText("Seleccionado"):'LOOP'}</span></button>`}).join('')}</div>`:notice(uiText("No se listaron loops en esta lectura."),true);
  let detail=notice(uiText("Seleccioná una skill o un loop."),true);
  if(selected.startsWith('skill:')){
    const name=selected.slice(6),rec=knowLoad('skill:'+name,()=>apiCall(token,'skill_get',{name,path:projectPath(S.projects,BASE)}));
    const tools=modeToggle('contract-mode',mode);
    const title='Skill · '+name;
    if(rec.state==='loading')detail=mdReaderSection(title,uiText("Consultando la skill…"),notice(uiText("Consultando skill…"),true),tools);
    else if(rec.state==='error')detail=mdReaderSection(title,uiText("La skill no está disponible"),notice(`${uiText("Skill no disponible:")} `+rec.error,true),tools);
    else if(mode==='cortex')detail=mdReaderSection(title,uiText("Fuente original CORTEX · skill.md sin interpretación"),`<pre class="raw md-source">${esc(requireText(rec.data,'content'))}</pre>`,tools);
    else{
      const plan=knowLoad('skill-plan:'+name,()=>apiCall(token,'cortex_read',{path:rec.data.path,mode:'cortex'}));
      if(plan.state==='loading')detail=mdReaderSection(title,uiText("Proyectando el contrato HCORTEX…"),notice(uiText("Proyectando el contrato HCORTEX…"),true),tools);
      else if(plan.state==='error')detail=mdReaderSection(title,uiText("No se pudo proyectar el contrato"),notice('cortex.read no disponible: '+plan.error,true),tools);
      else detail=skillProjection(name,plan,requireText(rec.data,'content'),tools)||mdReaderSection(title,uiText("HCORTEX sin secciones declaradas"),md(skillReadable(requireText(rec.data,'content'))),tools);
    }
  }
  else if(selected.startsWith('loop:')){const name=selected.slice(5),loop=lp.find(l=>l.name===name);detail=loop?renderLoopFicha(loop):notice(uiText("Loop no incluido en la lectura."),true)}
  return `<div class="grid columns knowledge-capabilities"><div>${namedSection('skills','Skills',skillList)}${namedSection('loops','Loops',loopList)}</div><div>${detail}</div></div>`;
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
  const bar=viewTabs(uiText("Vistas de Conocimiento"),[['circuito',uiText("Circuito")],['lng',uiText("Lecciones")],['knw',uiText("Conocimiento")],['cap',uiText("Capacidades")]],'data-knowtab',tab);
  const body=tab==='lng'?knowledgeExplorer('LNG',lng,uiText("Lecciones")):tab==='knw'?knowledgeExplorer('KNW',knw,uiText("Conocimiento consolidado")):tab==='cap'?knowledgeCapabilities(skills,loops):knowledgeCircuit(lng,knw,learn,lessons,skills,loops);
  return heading(uiText("Aprendizaje"),uiText("Conocimiento"),uiText("Circuito gobernado: captura, lecciones, consolidación, capacidades y aplicación declarada."))+bar+`<div role="tabpanel">${body}</div><p class="tiny muted">${uiText("Fuente: cortex.entry.list · project.lessons · cortex.learn · skill.list · loop.list. Solo lectura; ninguna elevación se aplica.")}</p>`;
}
const IDV=new Map();
function identityRecord(e){
  const id=e.raw?.id||String(e.id).slice(9);
  if(!token)return {state:'auth'};
  const rec=IDV.get(id);
  if(!rec){
    IDV.set(id,{state:'loading'});
const requestEpoch=scopeEpoch;    apiCall(token,'identity_get',{agent_id:id}).then(d=>{if(requestEpoch!==scopeEpoch)return;IDV.set(id,{state:'success',data:d,at:new Date().toISOString()});renderSoft()}).catch(err=>{if(requestEpoch!==scopeEpoch)return;IDV.set(id,{state:'error',error:String(err?.message||err),at:new Date().toISOString()});renderSoft()});
    return IDV.get(id);
  }
  return rec;
}
function identityStats(content){
  const text=String(content||'');
  const count=sig=>(text.match(new RegExp('^\\s*'+sig+':','gm'))||[]).length;
  const bySigil={};
  for(const m of text.matchAll(/^\s*([A-Z!]{2,8}):[A-Za-z0-9_.-]+/gm)){bySigil[m[1]]=(bySigil[m[1]]||0)+1}
  const secCount=(text.match(/^\$[1-8]\s*:/gm)||[]).length;
  const body=text.includes('$1:')?text.slice(text.indexOf('$1:')):text;
  const idnM=body.match(/^IDN:[A-Za-z0-9_.-]+\{([^}]*)\}/m);
  const idnAttrs=idnM?idnM[1]:'';
  const attr=k=>{const mm=idnAttrs.match(new RegExp('\\b'+k+':"([^"]*)"'));return mm?mm[1]:'—'};
  const prfM=text.match(/^PRF:profile\{([^}]*)\}/m);
  const prf={};
  if(prfM){for(const k of ['tone','language','verbosity','autonomy','output_profile']){const mm=prfM[1].match(new RegExp('\\b'+k+':"([^"]*)"'));prf[k]=mm?mm[1]:'—'}}
  const conformant=secCount===8&&(bySigil.PRF||0)>=1&&(bySigil.SKL||0)>=2&&(bySigil.ARQX||0)>=1&&(bySigil.IDN||0)>=1;
  return {sections:secCount,entries:(text.match(/^[A-Z]{2,5}:[A-Za-z0-9_.-]+/gm)||[]).length,axm:count('AXM'),lim:count('LIM'),lng:count('LNG'),knw:count('KNW'),lines:text?text.split('\n').length:0,bytes:text.length,bySigil,name:attr('name'),role:attr('role'),group:attr('group'),defaultAgent:attr('default_agent'),readOnly:attr('edit')==='false',prf,conformant};
}
const IDR=new Map();
function identityRelationsRecord(e){
  const id=e.raw?.id||String(e.id).slice(9);
  if(!token)return {state:'auth'};
  const rec=IDR.get(id);
  if(!rec){
    IDR.set(id,{state:'loading'});
const requestEpoch=scopeEpoch;    apiCall(token,'identity_relations',{agent_id:id}).then(d=>{if(requestEpoch!==scopeEpoch)return;IDR.set(id,{state:'success',data:d,at:new Date().toISOString()});renderSoft()}).catch(err=>{if(requestEpoch!==scopeEpoch)return;IDR.set(id,{state:'error',error:String(err?.message||err),at:new Date().toISOString()});renderSoft()});
    return IDR.get(id);
  }
  return rec;
}
function identityWeightBody(data){
  const entries=data?.entries||[],tally=(items,key)=>{const out={};for(const item of items){const k=String(key(item)||'—');out[k]=(out[k]||0)+1}return out};
  const risk=tally(entries,e=>e.risk),layer=tally(entries,e=>e.layer),sigil=tally(entries,e=>e.sigil);
  const card=(label,n,note)=>`<div class="metric static-metric"><div class="num">${fmt(n)}</div><div class="label">${esc(label)}</div><div class="note">${esc(note)}</div></div>`;
  return `<div class="grid metrics packing-grid">${card(uiText("Entradas"),entries.length,uiText("Todas las declaradas"))}${card(uiText("Secciones"),(data?.sections||[]).length,uiText("Del contrato"))}${card(uiText("Riesgo alto"),risk.H||0,uiText("Sigilos con riesgo H"))}${card(uiText("Riesgo medio"),risk.M||0,uiText("Sigilos con riesgo M"))}</div><div class="grid columns"><div>${namedSection('sigils',uiText("Por sigilo"),facts(sigil))}</div><div>${namedSection('risks',uiText("Por riesgo declarado"),facts(Object.fromEntries(Object.entries(risk).map(([k,v])=>[ID_RISK[k]||k,v]))))}</div><div>${namedSection('layers',uiText("Por capa cognitiva"),facts(layer))}</div></div><p class="tiny muted">${uiText("Conteos calculados del CORTEX y del glosario; no hay score de criticidad inventado.")}</p>`;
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
  if(rec.state==='auth')return notice(uiText("Participación requiere lectura viva."),true);
  if(rec.state==='loading')return namedSection('participation',uiText("Participación"),notice(uiText("Consultando sesiones y proyectos atribuidos…"),true));
  if(rec.state==='error')return namedSection('participation',uiText("Participación"),notice(`${uiText("Participación no disponible:")} `+rec.error,true));
  const data=rec.data||{},sessions=data.sessions||[],projects=data.projects||[];
  const card=identityParticipantCard;
  const states={};for(const s of sessions){const k=s.state||'—';states[k]=(states[k]||0)+1}
  const stateSegs=Object.entries(states).map(([k,v])=>({v,c:HPAL[k]||'#94a3b8',l:stateLabel[k]||k}));
  const ranked=[...projects].sort((a,b)=>b.sessions-a.sessions),top=ranked.slice(0,5),rest=ranked.slice(5),restN=rest.reduce((n,p)=>n+p.sessions,0);
  const latest=identityDate(sessions[0]?.date,false);
  const bars=projects.length?(()=>{
    const rows=[...top.map(p=>({label:p.id,value:p.sessions,go:E.has(pid(p.id))?pid(p.id):null})),...(restN?[{get label(){return uiText("Otros proyectos")},value:restN,go:null}]:[])];
    const mx=Math.max(1,...rows.map(r=>r.value));
    return `<div class="comparebars" data-chart="${uiText("Sesiones por proyecto")}">${rows.map(r=>`<button class="compareline"${r.go?` data-go="${esc(r.go)}"`:''} aria-label="${esc(r.label+': '+r.value)}"><span>${esc(r.label)}</span><div class="bar"><i style="width:${r.value/mx*100}%;background:${r.go?HPAL.ready:'#94a3b8'}" aria-hidden="true"></i></div><b>${fmt(r.value)}</b></button>`).join('')}</div><p class="tiny muted">${uiText("Top 5 proyectos por sesiones; el resto se agrupa en “Otros proyectos”.")}</p>`;
  })():notice(uiText("Sin proyectos atribuidos para graficar."),true);
  const graph=sessions.length?`<div class="grid identity-participation-grid">${donutCard(uiText("Sesiones por estado"),donut(stateSegs,fmt(sessions.length),{size:220}),'brain.cortex SES · agent exacto','')}${namedSection('sessions',uiText("Sesiones por proyecto"),bars)}</div>`:notice(uiText("Sin sesiones atribuidas con agent exacto en la lectura actual. Esto no demuestra ausencia de participación."),true);
  return namedSection('participation',uiText("Participación"),`<div class="grid metrics packing-grid">${card(uiText("Sesiones atribuidas"),sessions.length,uiText("agent exacto"))}${card(uiText("Proyectos"),projects.length,uiText("proyecto declarado"))}${card(uiText("Sesiones abiertas"),states.open||0,uiText("ventana abierta ≠ tiempo productivo"))}${card(uiText("Última actividad"),latest,uiText("fecha de la sesión más reciente"))}</div>${graph}<p class="tiny muted">${uiText("Fuente:")} ${esc((data.sources||[]).join(' · '))} · ${fmt(data.scanned_projects)} ${uiText("proyectos escaneados. Solo se muestran sesiones con agent coincidente y proyecto declarado.")}</p>`);
}
function identityCard(d,raw,st,c){
  const sigCount=s=>c?(c.entries||[]).filter(x=>x.sigil===s).length:(st[s.toLowerCase()]??0);
  const value=(label,v,extra='')=>`<div class="idfact ${extra}"><span>${esc(label)}</span><b title="${esc(v)}">${esc(v)}</b></div>`;
  const path=String(d.path||'—'),shortPath=path.replace('/home/vatrox/workspace/','');
  const known=['AXM','LIM','KNW','SKL','PRF'];
  const totalEntries=c?(c.entries||[]).length:st.entries;
  const knownTotal=known.reduce((n,s)=>n+Number(sigCount(s)||0),0);
  const otherCount=Math.max(0,Number(totalEntries||0)-knownTotal);
  const otherPill=otherCount?value(uiText("Otros sigilos"),otherCount):'';
  const prf=st.prf||{};
  return `<section class="panel section identity-card"><div class="identity-card-head"><div><div class="eyebrow">${uiText("Identidad")} · <span class="muted">${esc(d.agent_id||'—')}</span></div><h2>${esc(st.name&&st.name!=='—'?st.name:(d.agent_id||'—'))}</h2><div class="row"><span class="pill ok">${esc(raw.status||'—')}</span><span class="pill">${esc(st.role&&st.role!=='—'?st.role:(raw.role||'—'))}</span><span class="pill">${esc(st.group||'—')}</span><span class="pill ${st.conformant?'ok':'warn'}">${st.conformant?uiText("Conforme"):uiText("Sin conformidad")}</span><span class="tiny muted">${esc(d.source||'—')}</span></div></div><div class="row"><button class="btn-secondary" data-view="contract">${uiText("Abrir contrato")}</button><button class="btn-secondary" data-view="relations">${uiText("Ver relaciones")}</button>${(st.readOnly||String(st.defaultAgent).toLowerCase()==='true')?'':`<button class="btn-secondary" data-identity-archive="${esc(d.agent_id||'—')}">${uiText("Archivar")}</button>`}</div></div><div class="packing-grid identity-card-grid">${value(uiText("Entradas"),totalEntries)}${value(uiText("Secciones"),c?(c.sections||[]).length:st.sections)}${value('AXM',sigCount('AXM'))}${value('LIM',sigCount('LIM'))}${value('KNW',sigCount('KNW'))}${value(uiText("Perfil PRF"),`${prf.language||'—'} · ${prf.autonomy||'—'}`)}${otherPill}${value('Bytes',d.size_bytes)}${value(uiText("Líneas"),st.lines)}<div class="idfact wide"><span>${uiText("Archivo")}</span><b title="${esc(path)}">${esc(shortPath)}</b></div></div></section>`;
}
function identityEntriesBySigil(c,sig){return ((c&&c.entries)||[]).filter(e=>e.sigil===sig)}
function identityPrfPanel(d,c){
  if(!c)return namedSection('prf-profile',uiText("Perfil PRF"),notice(uiText("Consultando perfil PRF…"),true));
  const prf=identityEntriesBySigil(c,'PRF').find(e=>e.name==='profile');
  if(!prf)return namedSection('prf-profile',uiText("Perfil PRF"),notice(uiText("Sin PRF:profile declarado en esta lectura."),true));
  const a=prf.attrs||{};
  const core=[['Idioma',a.language??'—'],['Verbosidad',a.verbosity??'—'],['Autonomía',a.autonomy??'—'],['Perfil de salida',a.output_profile??'—']];
  const rest={'Tono':a.tone??'—','Escalación':a.escalation??'—','Habilidades':a.skills??'—','Presupuesto de contexto':a.context_budget??'—'};
  return namedSection('prf-profile',uiText("Perfil PRF"),`<div class="packing-grid identity-prf-grid">${core.map(([k,v])=>`<div class="identity-prf-card"><span>${uiText(k)}</span><b>${esc(v)}</b></div>`).join('')}</div>`+facts(rest)+`<p class="tiny muted">${uiText("Perfil personalizable por el Arquitecto vía identity.edit; AXM/LIM permanecen gobernados.")}</p>`);
}
function identityCapabilitiesPanel(c){
  if(!c)return namedSection('capabilities',uiText("Capacidades"),notice(uiText("Consultando capacidades…"),true));
  const knw=identityEntriesBySigil(c,'KNW');
  const body=knw.length?`<div class="tablewrap"><table><thead><tr><th>${uiText("Capacidad")}</th><th>${uiText("Dominio")}</th><th>${uiText("Contenido")}</th></tr></thead><tbody>${knw.map(e=>{const a=e.attrs||{};return `<tr><td>${esc(a.name||e.name)}</td><td>${esc(a.topic||'—')}</td><td>${esc(a.content||'—')}</td></tr>`}).join('')}</tbody></table></div>`:notice(uiText("Sin capacidades KNW declaradas en esta lectura."),true);
  return namedSection('capabilities',uiText("Capacidades"),body);
}
function identityLearningPanel(c){
  if(!c)return namedSection('learning',uiText("Aprendizaje"),notice(uiText("Consultando política de aprendizaje…"),true));
  const skl=identityEntriesBySigil(c,'SKL');
  const pol=skl.find(e=>e.name==='learning_policy');
  const body=pol?`<div class="brainview md-reader">${md(String((pol.attrs||{}).body||''))}</div><p class="tiny muted">${uiText("Aprendizaje: identity.record → brain $8; elevación vía identity.elevate con aprobación del Arquitecto.")}</p>`:notice(uiText("Sin SKL:learning_policy declarada en esta lectura."),true);
  return namedSection('learning',uiText("Aprendizaje"),body);
}
function identityConformancePanel(d,c){
  if(!c)return namedSection('conformance',uiText("Conformidad IDENTITY-CORTEX"),notice(uiText("Consultando contrato…"),true));
  const st=identityStats(d&&d.content||'');
  const sections=c?(c.sections||[]).length:st.sections,entries=c?(c.entries||[]).length:st.entries,ok=st.conformant||(!!c&&sections===8);
  const m=(num,label,note)=>`<div class="metric static-metric"><div class="num">${num}</div><div class="label">${esc(label)}</div><div class="note">${esc(note)}</div></div>`;
  return namedSection('conformance',uiText("Conformidad IDENTITY-CORTEX"),`<div class="grid metrics packing-grid">${m(ok?'✓':'—',uiText("Compuerta"),ok?uiText("Secciones $0-$8 presentes"):uiText("Sin lectura de contrato"))}${m(fmt(sections),uiText("Secciones"),uiText("Mapa IDENTITY-CORTEX"))}${m(fmt(entries),uiText("Entradas"),uiText("Contrato leído"))}${d&&d.size_bytes!=null?m(fmt(d.size_bytes),'Bytes',uiText("Presupuesto 12 288 B")):''}</div><p class="tiny muted">${uiText("Validación ejecutable: tests/test_identity_cortex_conformance.py; esta tarjeta refleja la lectura viva del contrato.")}</p>`);
}
function identityView(e){
  const id=e.raw?.id||String(e.id).slice(9);
  const raw=e.raw||{};
  if(!token)return notice(uiText("Detalle de identidad requiere lectura viva."),true);
  const rec=identityRecord(e);
  if(rec.state==='loading'||rec.state==='auth')return notice(`${uiText("Consultando identity.get para")} `+id+'…',true);
  if(rec.state==='error')return namedSection('identity',uiText("Identidad"),`${notice(`${uiText("No se pudo leer la identidad:")} `+rec.error,true)}<button class="btn-secondary" data-retry-identity="${esc(id)}">${uiText("Reintentar")}</button>`);
  const d=rec.data||{},st=identityStats(d.content),contract=identityContractRecord(e),relations=identityRelationsRecord(e);
  const c=contract.state==='success'?contract.data:null;
  const weight=c?namedSection('weights',uiText("Mapa de peso"),identityWeightBody(c)):notice(uiText("Mapa de peso: consultando contrato…"),true);
  return `<div class="identity-summary">${identityParticipation(relations)}${identityCard(d,raw,st,c)}${identityPrfPanel(d,c)}${identityCapabilitiesPanel(c)}${identityLearningPanel(c)}${identityConformancePanel(d,c)}${weight}</div>`;
}
function identityRelations(e){
  const id=e.raw?.id||String(e.id).slice(9);
  const rec=identityRelationsRecord(e);
  if(rec.state==='auth')return notice(uiText("Relaciones requieren lectura viva."),true);
  if(rec.state==='loading')return notice(`${uiText("Consultando proyectos y sesiones de")} `+id+'…',true);
  if(rec.state==='error')return notice(`${uiText("Relaciones no disponibles:")} `+rec.error,true);
  const data=rec.data||{},projects=data.projects||[],sessions=data.sessions||[],edges=data.edges||[];
  const projectRows=projects.length?`<div class="tablewrap"><table><thead><tr><th>${uiText("Proyecto")}</th><th>${uiText("Sesiones")}</th><th>${uiText("Abiertas")}</th><th>${uiText("Última actividad")}</th><th></th></tr></thead><tbody>${projects.map(p=>`<tr><td><b>${esc(p.id)}</b></td><td>${fmt(p.sessions)}</td><td>${fmt(p.open)}</td><td>${esc(identityDate(p.latest,true))}</td><td>${E.has(pid(p.id))?`<button class="btn-ghost" data-go="${esc(pid(p.id))}">${uiText("Abrir proyecto")}</button>`:`<span class="tiny muted">${uiText("Proyecto no incluido")}</span>`}</td></tr>`).join('')}</tbody></table></div>`:notice(uiText("Sin proyectos declarados con sesiones de esta identidad. No se infiere participación por nombre ni por nota."),true);
  const sessionRows=sessions.length?`<div class="tablewrap"><table><thead><tr><th>${uiText("Sesión")}</th><th>${uiText("Proyecto")}</th><th>${uiText("Estado")}</th><th>Scope</th><th>${uiText("Fecha")}</th></tr></thead><tbody>${sessions.slice(0,80).map(s=>`<tr data-sesref="${esc(s.id)}" data-sesproject="${esc(s.project)}" tabindex="0" role="button" aria-label="${uiText("Abrir sesión")} ${esc(s.id)} ${uiText("de")} ${esc(s.project)}"><td>${esc(s.id)}</td><td>${esc(s.project)}</td><td>${pill(s.state||'—')}</td><td>${esc(s.scope||'—')}</td><td>${esc(identityDate(s.date,true))}</td></tr>`).join('')}</tbody></table></div>${sessions.length>80?`<p class="tiny muted">${fmt(sessions.length-80)} ${uiText("sesiones adicionales no listadas; el total y los proyectos sí se contabilizan.")}</p>`:''}`:notice(uiText("Sin sesiones atribuidas con agent exacto."),true);
  const visibleEdges=edges.filter(x=>x.type!=='opened');
  const edgeRows=visibleEdges.length?`<div class="tablewrap"><table><thead><tr><th>${uiText("Origen")}</th><th>${uiText("Relación")}</th><th>${uiText("Destino")}</th><th>${uiText("Fuente")}</th></tr></thead><tbody>${visibleEdges.map(x=>`<tr><td>${esc(x.from.kind)} · ${esc(x.from.id)}</td><td>${esc(x.type)}</td><td>${esc(x.to.kind)} · ${esc(x.to.id)}</td><td class="muted">${esc(x.source)}</td></tr>`).join('')}</tbody></table></div><p class="tiny muted">${uiText("Las aristas “opened” se detallan en Sesiones atribuidas. Sin inferencias.")}</p>`:notice(uiText("Sin relaciones verificadas en esta lectura."),true);
  const treeNodes=[{id:'home',level:'workspace',total:1,kids:[{id:'agents',level:'workspace',total:1,kids:[{id:e.id,level:'other',total:projects.length,kids:projects.filter(p=>E.has(pid(p.id))).map(p=>({id:pid(p.id),level:'project',total:0,kids:[]}))}]}]}];
  if(UI.relInitFor!==e.id){UI.relInitFor=e.id;UI.relExpanded=new Set(['home','agents',e.id])}
  const treeNodesMind=treeNodes.map(n=>toMind(n,e.id,()=>null));
  const fallbackHtml=renderHierarchy(treeNodes,{expanded:UI.relExpanded,currentId:e.id,get:id=>E.get(id),icon,esc,loadable:()=>null});
  const tree=mindmapCanvas({mind:'rel-'+e.id,label:uiText("Jerarquía de contención"),forest:treeNodesMind,state:mindState('rel-'+e.id),fallbackHtml,legend:mindLabel});
  return namedSection('hierarchy',uiText("Jerarquía de contención"),tree,btn('agents',uiText("Volver a Agentes"),'btn-ghost'))
   +namedSection('projects',uiText("Proyectos con participación"),projectRows+`<p class="tiny muted">${uiText("Fuente:")} ${esc((data.sources||[]).join(' · '))} · ${fmt(data.scanned_projects)} ${uiText("proyectos escaneados. Solo sesiones con agent exacto y proyecto declarado.")}</p>`)
   +namedSection('attributed',uiText("Sesiones atribuidas"),sessionRows+`<p class="tiny muted">${uiText("Click o Enter abre la ficha de sesión. Una ventana abierta no es tiempo productivo.")}</p>`)
   +namedSection('relations',uiText("Relaciones verificadas"),edgeRows);
}
const IDC=new Map();
function identityContractRecord(e){
  const id=e.raw?.id||String(e.id).slice(9);
  if(!token)return {state:'auth'};
  const rec=IDC.get(id);
  if(!rec){
    IDC.set(id,{state:'loading'});
const requestEpoch=scopeEpoch;    apiCall(token,'identity_contract',{agent_id:id}).then(d=>{if(requestEpoch!==scopeEpoch)return;IDC.set(id,{state:'success',data:d,at:new Date().toISOString()});renderSoft()}).catch(err=>{if(requestEpoch!==scopeEpoch)return;IDC.set(id,{state:'error',error:String(err?.message||err),at:new Date().toISOString()});renderSoft()});
    return IDC.get(id);
  }
  return rec;
}
const ID_RISK={get H(){return uiText("Alto")},get M(){return uiText("Medio")},get B(){return uiText("Bajo")}};
function identityEntrySummary(entry){
  const a=entry?.attrs||{};
  const raw=a.body||a.limit||a.purpose||a.description||Object.values(a).find(v=>typeof v==='string'&&v.length>20)||'';
  const text=String(raw).replace(/\s+/g,' ').trim();
  return text.length>240?text.slice(0,237)+'…':text||uiText("Sin resumen declarado.");
}
function identityContract(e){
  const id=e.raw?.id||String(e.id).slice(9);
  if(!token)return notice(uiText("El contrato de identidad requiere lectura viva."),true);
  const rec=identityContractRecord(e);
  if(rec.state==='loading'||rec.state==='auth')return notice(`${uiText("Consultando identity_contract para")} `+id+'…',true);
  if(rec.state==='error')return namedSection('contract',uiText("Contrato"),`${notice(`${uiText("No se pudo leer el contrato:")} `+rec.error,true)}<button class="btn-secondary" data-view="contract">${uiText("Reintentar")}</button>`);
  const data=rec.data||{},mode=cur().contractViewMode==='cortex'?'cortex':'hcortex';
  if(data.sha256)CONTRACT_SHA['identity:'+id]=data.sha256;
  const tools=modeToggle('contract-view-mode',mode);
  const title=`${uiText("Contrato ·")} `+id;
  const subtitle=uiText("Proyección del CORTEX · secciones colapsables · herramientas globales de lectura.");
  if(mode==='cortex')return mdReaderSection(title,uiText("Fuente original CORTEX · texto crudo de identity_contract"),`<pre class="raw md-source">${esc(data.content||'')}</pre>`,tools,filtersToggle(false,0));
  const canon=normalizeCortex({sections:data.sections||[],glossary:data.glossary||{},raw:data.content||''});
  const filtersOpen=cur().contractFiltersOpen===true;
  const body=contractBody({
    sections:canon,
    filters:{...(cur().contractFilter||{}),q:cur().contractQ||''},
    filtersOpen,
    open:cur().contractOpen||{},
    renderEntry:entry=>identityContractCard(entry,id,data),
    footer:`<p class="tiny muted">${uiText("Ajustes gobernados: cada cambio exige confirmación, verificación y auditoría. La lectura por defecto es de solo lectura.")}</p>`,
  });
  const facts=identityOmissionsPanel(data);
  return mdReaderSection(title,subtitle,body.html,tools+filtersToggle(filtersOpen,body.active))+facts;
}
function identityContractCard(entry,id,data){
  const key=`${entry.sigil}:${entry.name}`;
  const editing=cur().identityEdit===key;
  const editable=!!identityEditableField(entry);
  const locked=entry.sigil==='AXM'||entry.sigil==='LIM';
  const actions=editable?`<button class="btn-ghost" data-idedit="${esc(key)}">${uiText("Editar entrada")}</button>`:`<span class="tiny muted">${uiText(locked?"Solo lectura: mutar vía identity.elevate con aprobación.":"Entrada de contrato: solo lectura en esta superficie.")}</span>`;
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
  const body=om.length?`<div class="tablewrap"><table><thead><tr><th>${uiText("Sección")}</th><th>${uiText("Sigilo")}</th><th>${uiText("Entrada")}</th><th>P-level (perfil)</th><th>${uiText("Motivo")}</th></tr></thead><tbody>${om.map(row=>`<tr><td>${esc(row.section)}</td><td>${esc(row.sigil)}</td><td>${esc(row.name)}</td><td>${esc(row.plevel)}</td><td>${esc(row.reason)}</td></tr>`).join('')}</tbody></table></div>`:notice(uiText("HCORTEX no declaró omisiones de perfil en esta lectura."),true);
  return namedSection('omissions',uiText("Entradas que HCORTEX no muestra"),`<p class="small muted">${uiText("HCORTEX aplica un perfil de lectura (WORK: P0–P2). Las entradas con P-level fuera del perfil no se renderizan en HCORTEX, pero")} <b>${uiText("siguen siendo parte del contrato")}</b>${uiText(": están completas en CORTEX y en la vista por defecto. No son entradas faltantes ni un juicio de valor.")}</p>`+body+`<p class="tiny muted">P-level = nivel de perfil de lectura; no es criticidad. La vista de contrato incluye todas las entradas.</p>`);
}
/* Edición gobernada del contrato (BLP-005). La allowlist vive en el servidor;
 * aquí solo se decide si hay un campo de texto que pueda editarse en pantalla. */
const CONTRACT_EDIT_FIELD={identidad:{}};
const PRF_FIELDS=['tone','language','verbosity','autonomy','output_profile','escalation','skills','context_budget'];
function identityEntryRaw(entry){
  const a=entry.value||entry.attrs||{};
  const attrs=Object.entries(a).map(([k,v])=>`${k}:${typeof v==='string'?JSON.stringify(v):String(v)}`).join(', ');
  return `${entry.sigil}:${entry.name}{${attrs}}`;
}
const IDENTITY_EDITABLE_SIGILS=new Set(['IDN','DESC','KNW','PRF']);
function identityEditableField(entry){
  if(!IDENTITY_EDITABLE_SIGILS.has(entry.sigil))return null;
  return {field:'entry',text:identityEntryRaw(entry)};
}
function identityEditForm(entry,key){
  const target=identityEditableField(entry);
  if(!target)return '';
  return `<div class="contract-edit"><div class="contract-diff"><div><b class="small">${uiText("Antes")}</b><pre class="raw">${esc(target.text)}</pre></div><div><b class="small">${uiText("Después")}</b><textarea id="identityEditText" rows="6" aria-label="${uiText("Línea CORTEX de la entrada")}">${esc(target.text)}</textarea></div></div><p class="tiny muted">${uiText("Edición gobernada por identity.edit; mantén la sintaxis CORTEX de la línea.")}</p><label class="contract-confirm"><input type="checkbox" id="identityConfirm"> ${uiText("Confirmo que este cambio altera")} ${esc(entry.sigil)}:${esc(entry.name)}.</label><div class="row"><button class="btn-primary" id="identitySave" data-ideditsave="${esc(key)}">${uiText("Aplicar ajuste")}</button><button class="btn-secondary" data-ideditcancel="1">${uiText("Cancelar")}</button></div><div class="notice" id="identityEditError" role="status"></div></div>`;
}
function cortexEntryLine(raw,sigil,name){
  const line=String(raw||'').split('\n').find(l=>l.startsWith(`${sigil}:${name}{`));
  return line?line.trim():'';
}
function skillContractCard(entry,skillName,raw){
  const key=`${entry.sigil}:${entry.name}`;
  const editing=cur().identityEdit===key;
  const rawLine=cortexEntryLine(raw,entry.sigil,entry.name)||identityEntryRaw(entry);
  const actions=`<button class="btn-ghost" data-idedit="${esc(key)}">${uiText("Editar entrada")}</button>`;
  const edit=editing?skillEditForm(entry,key,rawLine):'';
  return entryCard(entry,{
    idPrefix:'contract-entry',
    render:x=>`<div class="brainview contract-entry-body md-reader">${md(x.text)}</div>`,
    actions,
    footer:edit,
  });
}
function skillEditForm(entry,key,rawLine){
  return `<div class="contract-edit"><div class="contract-diff"><div><b class="small">${uiText("Antes")}</b><pre class="raw">${esc(rawLine)}</pre></div><div><b class="small">${uiText("Después")}</b><textarea id="identityEditText" rows="6" aria-label="${uiText("Línea CORTEX de la entrada")}">${esc(rawLine)}</textarea></div></div><p class="tiny muted">${uiText("Edición gobernada por skill.edit; mantén la sintaxis CORTEX de la línea.")}</p><label class="contract-confirm"><input type="checkbox" id="identityConfirm"> ${uiText("Confirmo que este cambio altera")} ${esc(entry.sigil)}:${esc(entry.name)}.</label><div class="row"><button class="btn-primary" id="identitySave" data-ideditsave="${esc(key)}">${uiText("Aplicar ajuste")}</button><button class="btn-secondary" data-ideditcancel="1">${uiText("Cancelar")}</button></div><div class="notice" id="identityEditError" role="status"></div></div>`;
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
  if(e.id.startsWith('skill:'))return {kind:'skill',id:e.raw?.name||e.name||String(e.id).slice(6),project:projectOf(e)};
  if(e.scope?.project&&e.view==='content'&&e.id.startsWith('p:'))return {kind:'brain',id:projectOf(e),project:projectOf(e)};
  return null;
}
async function applyContractEdit(key){
  const art=contractArtifact();
  if(!art){setIdentityEditError(uiText("Esta superficie no declara un artefacto editable."));return}
  if(!$('identityConfirm')?.checked){setIdentityEditError(uiText("Confirmá explícitamente el cambio antes de aplicar."));return}
  const text=$('identityEditText')?.value??'';
  if(!text.trim()){setIdentityEditError(uiText("El texto no puede quedar vacío."));return}
  const sep=key.indexOf(':'),sigil=key.slice(0,sep),name=key.slice(sep+1);
  const btn=$('identitySave');if(btn){btn.disabled=true;btn.textContent=uiText("Aplicando…")}
  try{
    if(art.kind==='skill'){
      const res=await apiPost(token,'skill_edit',{name:art.id, entry:{sigil,name,text:text.trim()}, expected_sha256:CONTRACT_SHA['skill:'+art.id], confirm:true});
      READ.clear();cur().identityEdit=null;cur().identityEditError='';toast(`${uiText("Ajuste aplicado · auditoría")} ${res.event_id||''}`);render(true);return;
    }
    if(art.kind==='identity'){
      const res=await apiPost(token,'identity_edit',{agent_id:art.id, entry:{sigil,name,text:text.trim()}, expected_sha256:CONTRACT_SHA['identity:'+art.id], confirm:true});
      IDC.delete(art.id);IDR.delete(art.id);IDV.delete(art.id);identityContractRecord(entity());
      cur().identityEdit=null;cur().identityEditError='';toast(`${uiText("Ajuste aplicado · auditoría")} ${res.event_id||''}`);render(true);return;
    }
    const res=await apiPost(token,'cortex_entry_update',{artifact:{kind:art.kind,id:art.id},sigil,name,text,expected_sha256:CONTRACT_SHA[art.kind+':'+art.id],confirm:true,get reason(){return uiText("Ajuste desde Contrato")}});
    for(const k of Object.keys(KNOW))delete KNOW[k];
    cur().identityEdit=null;cur().identityEditError='';toast(`${uiText("Ajuste aplicado · auditoría")} `+res.event_id);
    render(true);
  }catch(err){
    if(btn){btn.disabled=false;btn.textContent=uiText("Aplicar ajuste")}
    setIdentityEditError(String(err?.message||err));
  }
}
const applyIdentityEdit=applyContractEdit;
function setIdentityEditError(msg){cur().identityEditError=msg;const el=$('identityEditError');if(el){el.textContent=msg;el.hidden=!msg}}
const EV=new Map(),SESS=new Map();
function evidenceReadPanel(e){
  const ref=evidenceRef(e.raw?.id||e.id,e.scope?.project);
  if(!ref)return `<section class="panel section"><div class="sectionhead"><h2 id="event-evidence">${uiText("Lectura de evidencia")}</h2></div>${notice(uiText("Sin vínculo de evidencia verificable: no se ofrece lectura para este registro. La ausencia de enlace no equivale a inexistencia."),true)}</section>`;
  const rec=EV.get(e.id);
  const statePill=rec?.state==='success'?'<span class="pill ok">encontrada</span>':rec?.state==='absent'?`<span class="pill warn">${uiText("ausencia confirmada")}</span>`:rec?.state==='error'?`<span class="pill bad">${uiText("error de lectura")}</span>`:rec?.state==='loading'?`<span class="pill">${uiText("leyendo…")}</span>`:`<span class="pill">${uiText("no consultada")}</span>`;
  const action=rec?.state==='loading'?`<button class="btn-secondary" disabled aria-busy="true">${uiText("Leyendo evidencia…")}</button>`:`<button class="btn-secondary" data-evidence-read="${esc(e.raw?.id||e.id)}">${rec?uiText("Reintentar lectura de evidencia"):uiText("Verificar evidencia")}</button>`;
  const out=!rec?'':rec.state==='loading'?notice(uiText("Consultando evidence.read en el brain…"),true):rec.state==='absent'?notice(`${uiText("La fuente no contiene el evento")} ${ref.event} en ${ref.project} ${uiText("(ausencia confirmada en esta lectura).")}`,true):rec.state==='error'?notice(`${uiText("No se pudo leer la evidencia (")}${rec.error}${uiText("); el registro incluido se conserva y no se afirma ausencia.")}`,true):`<section class="panel section"><div class="sectionhead"><h2 id="event-evidence-ok">${uiText("Evidencia verificada")}</h2></div>${facts({'Proyecto':ref.project,'Evento':rec.event?.id,'Tarea':rec.event?.task,'Ciclo':rec.event?.cycle,'Tipo':rec.event?.kind,'Actor':rec.event?.agent,'Instante':rec.event?.ts||rec.event?.at,'Sesión':rec.event?.ses_ref})}<p class="tiny muted">${uiText("Fuente: brain PULSE · evidence.read · lectura")} ${esc(rec.at)}</p></section>`;
  return `<section class="panel section"><div class="sectionhead"><h2 id="event-evidence">${uiText("Lectura de evidencia")}</h2></div><p class="small muted">${uiText("Referencia completa:")} ${esc(ref.project)} / ${esc(ref.event)}. Se consulta solo este evento en el proyecto indicado${token?'':` ${uiText("· lectura viva no disponible")}`}.</p><p class="small muted">${uiText("Estado:")} ${statePill}</p>${token?action:''}${out?`<div style="margin-top:10px">${out}</div>`:''}</section>`;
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
  const wrap=html=>`<section class="panel section"><div class="sectionhead"><h2 id="event-session-context">${uiText("Contexto de sesión")}</h2></div>${html}</section>`;
  if(!ref)return wrap(notice(uiText("Este evento no declara referencia de sesión (ses_ref). No se infiere contexto."),true));
  if(!token)return wrap(notice(uiText("La referencia de sesión existe; la lectura viva no está autorizada."),true));
  const r=sessionContextResource(project,ref);
  if(r.state==='loading')return wrap(notice(`${uiText("Consultando session.status y timelog.query para")} ${ref}…`,true));
  if(r.state==='error')return wrap(`<div class="notice" role="status">${uiText("No se pudo leer la sesión")} ${esc(ref)} (${esc(r.error)}${uiText("); no se afirma ausencia.")} <button class="btn-secondary" data-retry="${esc(key)}">${uiText("Reintentar")}</button></div>`);
  const v=sessionView(r.data.status,r.data.timelog);
  return wrap(`${facts({'Sesión':v.ref,'Estado':v.open?'abierta':'cerrada','Agente':v.agent,'Apertura':v.opened,'Cierre':v.closed||'abierta','Bloques':v.blocks.length,'Tiempo cerrado':v.closedSeconds?formatDuration(v.closedSeconds):'—'})}<p class="tiny muted">${uiText("Fuente: session.status + timelog.query · lectura")} ${esc(r.at)} ${uiText("· una ventana abierta no es tiempo productivo.")}</p><div class="row" style="margin-top:8px"><button class="btn-secondary" data-sesref="${esc(v.ref)}" data-sesproject="${esc(project)}">${uiText("Ver ficha completa")}</button></div>`);
}
function readEvidence(id){
  if(!token)return;
  const e=E.get(id),ref=e&&evidenceRef(e.raw?.source_id||e.raw?.id||e.id,e.scope?.project);if(!ref)return;
  let rel=null;try{rel=projectPath(S.projects,ref.project)}catch{}
  if(!rel){EV.set(id,{state:'error',get error(){return uiText("proyecto sin ruta canónica")},at:new Date().toISOString()});renderSoft();return}
  EV.set(id,{state:'loading'});renderSoft();
const requestEpoch=scopeEpoch;  apiCall(token,'evidence_read',{event_id:ref.event,path:rel}).then(d=>{if(requestEpoch!==scopeEpoch)return;const ev=d?.event;EV.set(id,ev?{state:'success',event:ev,at:new Date().toISOString()}:{state:'absent',at:new Date().toISOString()});renderSoft();}).catch(err=>{if(requestEpoch!==scopeEpoch)return;const msg=String(err?.message||err);EV.set(id,{state:/not found|NOT_FOUND|404/i.test(msg)?'absent':'error',error:msg,at:new Date().toISOString()});renderSoft();});
}
/* Ficha de evento en trace: mismo chrome lector que issueFicha —
 * mdReaderSection (índice, zoom, Actualizar) envolviendo eventVision
 * (renderEventFicha + verificación evidence.read + contexto de sesión por
 * ses_ref explícito). Selección in-place vía cur().traceEvent. */
function traceEventFicha(){
  const selected=cur().traceEvent||'';
  if(!selected)return notice(uiText("Seleccioná un evento para abrir su ficha."),true);
  const e=E.get('event:'+selected),rec=S.events.find(x=>x.id===selected);
  if(!e||!rec)return notice(uiText("El registro seleccionado no está incluido en esta lectura."),true);
  const live=EV.get(e.id)?.state==='success'?EV.get(e.id).event:null;
  const ev=live||{kind:rec.kind,agent:rec.actor};
  const subtitle=[`${uiText("Tipo")} `+String(ev.kind||'—'),'actor '+String(ev.agent||uiText("no registrado")),'referencia '+String(ev.task||'—'),`${uiText("sesión")} `+String(ev.ses_ref||'—'),'evidence.list + verificación bajo demanda, solo lectura'].join(' · ');
  return mdReaderSection(`${uiText("Evento ·")} `+rec.id,subtitle,eventVision(e,true));
}
/* Incidencias embebidas en trace (solo lectura): misma distribución
 * maestro–detalle que la ficha de Capacidades — panel de lista a la
 * izquierda (bp-item + pill 'Seleccionada'), issueFicha a la derecha.
 * Sin relación implícita evento↔issue — solo referencias explícitas. */
function traceIssuesPanel(){
  if(!token)return namedSection('issues',uiText("Incidencias"),notice(uiText("La lectura viva es requerida para consultar incidencias."),true),btn('issues',uiText("Abrir incidencias"),'btn-ghost'));
  const proj=BASE,key='issues:trace:'+proj,r=resource(key,async()=>requireArray(await apiCall(token,'issue_list',{path:projectPath(S.projects,proj)+'/.arqux'}),'issues'));
  if(r.state==='loading')return namedSection('issues',uiText("Incidencias"),notice(uiText("Consultando incidencias…"),true),btn('issues',uiText("Abrir incidencias"),'btn-ghost'));
  if(r.state==='error')return namedSection('issues',uiText("Incidencias"),`<div class="notice" role="status">${uiText("No se pudo leer la fuente de incidencias (")}${esc(r.error)}${uiText("); no se afirma ausencia.")} <button class="btn-secondary" data-retry="${esc(key)}">${uiText("Reintentar")}</button></div>`,btn('issues',uiText("Abrir incidencias"),'btn-ghost'));
  const issues=r.data,open=issues.filter(i=>i.status==='open'||i.status==='triaged');
  const selected=cur().traceIssue||'',selIssue=issues.find(i=>i.id===selected);
  const issueList=issues.length?`<div class="bp-list knowledge-list">${issues.map(i=>{const active=i.id===selected;return `<button class="bp-item ${active?'active':''}" data-trace-issue="${esc(i.id)}" aria-current="${active?'true':'false'}"><span class="bp-item-main"><b>${esc(i.id)}</b><span>${esc(i.title||i.handler||'—')}${i.date?' · '+esc(i.date):''}</span></span><span class="pill ${active?'ok':''}">${active?uiText("Seleccionada"):esc(i.severity||'issue')}</span></button>`}).join('')}</div>`:notice(`${uiText("La lectura válida no devolvió incidencias para")} `+proj+` ${uiText("(vacío confirmado).")}`,true);
  const detail=selIssue?issueFicha(proj,selIssue):notice(uiText("Seleccioná una incidencia para abrir su ficha."),true);
  return `<div class="grid columns knowledge-capabilities"><div>${namedSection('issues',uiText("Incidencias"),issueList)}</div><div>${detail}</div></div><p class="tiny muted">${uiText("Fuente: issue.list · issue.read ·")} ${open.length} ${uiText("abiertas/triaged ·")} ${issues.length} ${uiText("devueltas · lectura")} ${esc(r.at)} ${uiText("· la relación evento↔incidencia solo se muestra con referencia explícita.")}</p>`;
}
/* Ficha lectora de una incidencia — la misma ficha mdReaderSection que usa la
 * página de Capacidades (índice, zoom, Actualizar; cuerpo issue.read). La
 * consume la página Incidencias; en trace solo hay lista compacta. */
function issueFicha(proj,issue){
  const id=issue.id,key='issue:'+JSON.stringify([proj,id]),d=resource(key,async()=>requireText(await apiCall(token,'issue_read',{issue_id:id,path:projectPath(S.projects,proj)+'/.arqux'}),'content'));
  const title=`${uiText("Incidencia ·")} `+id;
  const subtitle=[`${uiText("Severidad")} `+String(issue.severity||'—'),'estado '+String(issue.status||'—'),String(issue.date||'—'),'handler: '+String(issue.handler||'—')].join(' · ');
  if(d.state==='loading')return mdReaderSection(title,uiText("Consultando la incidencia…"),notice(uiText("Consultando cuerpo de la incidencia…"),true));
  if(d.state==='error')return mdReaderSection(title,uiText("La incidencia no está disponible"),readError(d,key));
  return mdReaderSection(title,subtitle+` ${uiText("· cuerpo issue.read, solo lectura.")}`,stamp(d)+md(d.data));
}
function trace(){const tab=cur().traceTab||'eventos';const bar=viewTabs(uiText("Vistas de Trazabilidad"),[['eventos',uiText("Eventos")],['incidencias',uiText("Incidencias")]],'data-tracetab',tab);const body=tab==='incidencias'?traceIssuesPanel():'<div class="grid columns knowledge-capabilities"><div>'+namedSection('events',uiText("Eventos"),filters([['all',uiText("Todos")],['anonymous',uiText("Actor no registrado")],...[...new Set(S.events.map(e=>e.kind).filter(Boolean))].map(k=>[k,k])],uiText("Buscar en registros incluidos…"))+eventsList())+'</div><div>'+traceEventFicha()+`</div></div><p class="tiny muted">${uiText("Fuente: evidence.list · evidence.read bajo demanda · session.status + timelog.query solo con ses_ref explícito.")}</p>`;return heading(uiText("Verificación"),uiText("Trazabilidad"),uiText("Evidencia disponible, atribución y alcance del registro."),btn('issues',uiText("Ver incidencias")))+`<div class="grid metrics packing-grid">${metric('trace',A.events,uiText("Eventos reportados"),uiText("Proyecto activo · brain PULSE"))}${metric('trace',S.events.length,uiText("Registros incluidos"),uiText("Detalle parcial"))}${metric('trace',S.events.filter(e=>e.actor==='anonymous').length,uiText("Sin actor registrado"),uiText("Solo registros incluidos"),'warntext')}${metric('issues',A.issues_open,uiText("Incidencias del proyecto"),uiText("No equivale a HUMAN"))}</div>`+bar+`<div role="tabpanel">${body}</div>`+namedSection('limits',uiText("Límites de verificación"),notice(uiText("La secuencia de registros no constituye por sí sola una serie histórica completa. No se inventa actividad temporal. El detalle de cada evento se consulta bajo demanda; un fallo de lectura no convierte el registro en inexistente. La relación evento↔incidencia solo se muestra con referencia explícita."),true))}
function compareLink(p,i){
  const k=['cycles','cycles','blueprints','blueprints','tasks','tasks'][i]
  return k?jumpInventory(k,p.id,['all','open','all','blocked','all','open'][i],tr('Investigar','Inspect')):''
}
function compare(){
const selected=pair(S.projects,BASE,cur().compare||UI.compare)
if(!selected)return heading(tr('Análisis','Analysis'),tr('Comparar proyectos','Compare projects'),tr('Necesitas dos proyectos distintos.','Two distinct projects are required.'))
let [x,y]=selected.map(i=>S.projects.find(p=>p.id===i)),fields=[[uiText("Ciclos"),p=>p.cycles],[uiText("Ciclos abiertos"),p=>p.cycles_open],[uiText("BLPs reportados"),p=>p.blps?.total],[uiText("BLPs bloqueados"),p=>p.blps?.blocked],[uiText("Tareas reportadas"),p=>p.tasks?.total],[uiText("Tareas abiertas"),p=>p.tasks?.open],[uiText("Agentes reportados"),p=>p.agents],[uiText("Eventos reportados"),p=>p.events],[uiText("Issues abiertos"),p=>p.issues_open]];cur().compare=selected;return heading(uiText("Análisis comparativo"),uiText("Comparar proyectos"),uiText("Compara magnitudes reportadas sin inventar un ranking de salud o productividad."))+notice(uiText("Comparación no normalizada por tamaño, madurez ni cobertura. No es un ranking de productividad; “—” significa no suministrado, no cero."),true)+`<button class="btn-secondary" data-swap="1">⇄ ${tr("Intercambiar","Swap")}</button><div class="grid compare packing-grid section" data-fixed>${[x,y].map((p,i)=>`<div class="panel"><label class="eyebrow" for="cmp${i}">${uiText("Proyecto")} ${i+1}</label><select id="cmp${i}" style="display:block;width:100%;margin:8px 0 10px">${S.projects.map(z=>`<option value="${esc(z.id)}" ${z.id===p.id?'selected':''} ${z.id===[x,y][1-i].id?'disabled':''}>${esc(z.name)}</option>`).join('')}</select><div class="between">${pill(statusP(p))}${btn(pid(p.id),uiText("Abrir"),'btn-ghost')}</div></div>`).join('')}<section class="panel section span-full" data-chart="${uiText("Comparación directa")}"><div class="sectionhead"><h2>${uiText("Comparación directa")}</h2><div class="legend"><span><i style="background:#167a55"></i>${esc(x.name)}</span><span><i style="background:#d49a37"></i>${esc(y.name)}</span></div></div><div data-indicators="comparison">${fields.map(([l,f],field)=>{let a=f(x),b=f(y),max=Math.max(a??0,b??0,1);return `<div class="summaryrow" style="grid-template-columns:150px 1fr 1fr"><b class="small">${l}</b>${[a,b].map((v,i)=>`<div><div class="between"><span class="tiny muted">${esc(i?y.name:x.name)}</span><strong>${fmt(v)}</strong></div>${compareLink(i?y:x,field)}<div class="bar"><i style="width:${v==null?0:v/max*100}%;background:${i?'#d49a37':'#167a55'}"></i></div></div>`).join('')}</div>`}).join('')}</div><p class="tiny muted" style="margin-top:10px">${uiText("— significa no suministrado, no cero. Cada fila tiene su propia escala; no mide rendimiento relativo.")}</p></section>${[x,y].map(p=>panel(p.name+` ${uiText("· estados BLP")}`,dist(p.blps))).join('')}</div>`}
const COORD_STORE=createScopeStore();
let COORD={section:'all',limit:COORD_PAGE};
const coordRevision=()=>String(S.generated_at||REV||'');
async function loadCoordination(scope=BASE,silent=false,force=false){if(!token)return;const rev=coordRevision(),existing=COORD_STORE.get(scope);if(!force&&existing&&existing.revision===rev)return;if(existing&&existing.revision!==rev)COORD_STORE.invalidate(scope,rev);const req=COORD_STORE.begin(scope,{revision:rev});try{const params=scope&&scope!=='CONTAINER'?{scope}:{};const data=await apiCall(token,'coordination_state',params);COORD_STORE.resolve(scope,req,{data});}catch(e){COORD_STORE.resolve(scope,req,{error:String(e?.message||e)});}if(!silent)render();}
async function refreshCoordination(scope=BASE){if(busy())return;const c=$('content'),top=c?c.scrollTop:0,focused=document.activeElement?.id||null;await loadCoordination(scope,true,true);const c2=$('content');if(c2)c2.scrollTop=top;if(focused&&$(focused))$(focused).focus({preventScroll:true});render();}
async function coordinationAction(action,payload={},scope=BASE){try{if(busy())return;const res=await apiPost(token,'coordination_action',{action,scope:scope&&scope!=='CONTAINER'?scope:undefined,payload});const ver=verifyActionResult(res);if(ver.ok){announce(uiText('Resultado confirmado por el servidor'));await loadCoordination(scope,true,true);}else{announce(uiText('Acción rechazada:')+' '+ver.message);}render();}catch(e){announce(uiText('Acción rechazada:')+' '+String(e?.message||e));}}
function coordinationView(scope=BASE){const entry=COORD_STORE.get(scope);if(!entry)loadCoordination(scope);const d=entry?.data||{},ind=d.indicators||{},assignments=Array.isArray(d.assignments)?d.assignments:[],runs=Array.isArray(d.runs)?d.runs:[],rooms=Array.isArray(d.rooms)?d.rooms:[],adapters=Array.isArray(d.adapters)?d.adapters:[],hosts=ind.room_hosts&&Array.isArray(ind.room_hosts.hosts)?ind.room_hosts.hosts:[],attention=Array.isArray(ind.attention)?ind.attention:[];const state=!entry?notice(uiText("Consultando coordinación…"),true):entry.loading&&!entry.data?notice(uiText("Consultando coordinación…"),true):entry.error?inlineError({message:entry.error,retryLabel:uiText("Reintentar"),retryAttrs:'data-coord-refresh="1"'}):'';const lim=COORD.limit||COORD_PAGE;
const pager=(pg,what)=>`<div class="between" data-coord-pager><span class="tiny muted">${esc(what)}: ${esc(pg.label)}</span>${pg.hasMore?`<button class="btn-secondary" type="button" data-coord-more="1">${esc(uiText("Ver siguientes"))}</button>`:''}</div>`;
const table=(rows,empty,totalKnown=null)=>{if(!rows.length)return emptyState({title:empty,what:uiText("La lectura de coordinación no reporta filas para esta sección."),actionLabel:uiText("Actualizar coordinación"),actionAttrs:'data-coord-refresh="1"'});const cols=[...new Set(rows.flatMap(r=>Object.keys(r)))].slice(0,8);const pg=pageSlice(rows,lim,totalKnown);return `<div class="tablewrap"><table><thead><tr>${cols.map(c=>`<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>${pg.shown.map(r=>`<tr>${cols.map(c=>`<td>${esc(r[c]==null?'—':String(r[c]))}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`+pager(pg,empty);};const roomMessages=d.room_messages&&typeof d.room_messages==='object'?d.room_messages:{};const transcript=r=>{const entry=roomMessages[r.room_id];const msgs=Array.isArray(entry?.messages)?entry.messages:[];if(!msgs.length)return '';const mr=messageRange(msgs,40);return `<div class="room-transcript" data-room-transcript="${esc(r.room_id)}"><div class="tiny muted">${uiText("Transcripción")}${mr.range?' · '+uiText('Mensajes')+' '+esc(mr.range)+' / '+mr.total:''}${mr.older?' · '+mr.omitted+' '+uiText('anteriores no mostrados'):''}</div>${mr.shown.map(x=>`<div class="room-message" data-seq="${esc(x.seq)}"><strong>${esc(x.identity_id)}</strong> <span class="tiny muted">#${esc(x.seq)}${x.run_id?' · '+esc(x.run_id):''}${x.reply_to?' · reply '+esc(x.reply_to):''}</span><div>${esc(x.body)}</div></div>`).join('')}</div>`;};const actBtn=(a,id,label,field='run_id',cls='btn-ghost')=>`<button class="${cls}" data-coord-action="${esc(a)}" data-coord-id="${esc(id)}" data-coord-field="${esc(field)}" data-coord-scope="${esc(scope)}">${esc(label)}</button>`;const DANGER='btn-danger';const runButtons=r=>{const eff=effectiveStatus(r),can=a=>availableActions(r).includes(a),b=(a,l,cls='btn-ghost')=>can(a)?actBtn(a,r.run_id,l,'run_id',cls):'';return b('run.heartbeat',uiText('Latido'))+b('run.pause',uiText('Pausar'))+b('run.resume',uiText('Reanudar'))+b('run.close',uiText('Cerrar'),DANGER)+b('run.release',uiText('Liberar'),DANGER)+(r.status&&eff!==r.status?`<span class="tiny muted">${uiText('Registrado:')} ${esc(r.status)} · ${uiText('Efectivo:')} ${esc(eff)}</span>`:'');};const roomButtons=r=>r.state==='open'?actBtn('room.close',r.room_id,uiText("Cerrar ROOM"),'room_ref',DANGER):'';const safeAssignments=assignments.map(a=>({assignment_id:a.assignment_id,session_id:a.session_id,owner_agent:a.owner_agent,status:a.status,work_kind:a.work_kind}));const safeRooms=rooms.map(r=>({room_id:r.room_id,session_id:r.session_id,conversation_mode:r.conversation_mode,mediator:r.mediator,state:r.state}));const safeHosts=hosts.map(h=>({room_id:h.room_id,identity:h.identity,run_id:h.run_id,state:h.state,lease_until:h.lease_until,cursor_seq:h.cursor_seq,last_error:h.last_error}));const grouped=groupSessions({assignments:safeAssignments,rooms:safeRooms,hosts:safeHosts,runs});
const groupPanel=panel(uiText("Sesiones y ejecuciones"),grouped.sessions.length?`<div class="packing-grid">${grouped.sessions.slice(0,12).map(g=>`<section class="panel"><h3>${esc(g.session_id)}</h3><p class="tiny muted">${uiText("Asignaciones:")} ${g.assignments.length} · ${uiText("ROOM:")} ${g.rooms.length} · ${uiText("Hosts:")} ${g.hosts.length} · ${uiText("RUN:")} ${g.runs.length}</p>${g.exceptions.length?`<div class="state-error">${g.exceptions.map(e=>`<div>${esc(e.type)} · ${esc(e.run_id)} · ${uiText("Registrado:")} ${esc(e.registered||'—')} · ${uiText("Efectivo:")} ${esc(e.effective)}</div>`).join('')}</div>`:''}</section>`).join('')}</div>`:emptyState({title:uiText("Sin sesiones de coordinación"),what:uiText("Agrupa sesión, asignaciones, ejecutor, ejecución y última actividad cuando exista actividad reportada."),actionLabel:uiText("Actualizar coordinación"),actionAttrs:'data-coord-refresh="1"'}));
return heading(uiText("Coordinación"),uiText("Coordinación"),uiText("Sesiones compartidas, asignaciones, RUN/leases, ROOM y adaptadores"))+`<div class="grid metrics packing-grid">`+metric(null,ind.assignments?.total??'—',uiText("Asignaciones"),uiText("Estado de trabajo formal"))+metric(null,ind.runs?.total??'—',uiText("RUN/leases"),uiText("Instancias activas e históricas"))+metric(null,ind.rooms?.total??'—',uiText("ROOM"),uiText("Salas abiertas y cerradas"))+metric(null,ind.adapters?.total??'—',uiText("Adaptadores"),uiText("Capacidades declaradas"))+metric(null,ind.room_hosts?.total??'—',uiText("Hosts ROOM"),uiText("Workers supervisados"))+`</div>`+state+groupPanel+`<div class="row">`+viewTabs(uiText("Secciones de coordinación"),[['all',uiText("Todo")],['assignments',uiText("Asignaciones")],['runs',uiText("RUN/leases")],['rooms',uiText("ROOM")],['hosts',uiText("Hosts")],['adapters',uiText("Adaptadores")]],'data-coord-section',COORD.section)+`<button class="btn-icon" data-coord-refresh="1" aria-label="${uiText("Actualizar coordinación")}" title="${uiText("Actualizar")}">↻</button></div>`+panel(uiText("Atención de coordinación"),attention.length?`<ul>${attention.map(a=>`<li>${esc(a.kind)} ${esc(a.id)} · ${esc(a.reason)}</li>`).join('')}</ul>`:emptyState({title:uiText("Sin señales de atención"),what:uiText("La lectura de coordinación no reporta bloqueos ni avisos activos."),actionLabel:uiText("Actualizar coordinación"),actionAttrs:'data-coord-refresh="1"'}))+coordinationMind({rooms:safeRooms,hosts:safeHosts,runs,assignments:safeAssignments})+(COORD.section==='all'||COORD.section==='assignments'?panel(uiText("Asignaciones"),table(safeAssignments,uiText("Sin asignaciones"),ind.assignments?.total)):'')+(COORD.section==='all'||COORD.section==='runs'?panel(uiText("RUN/leases"),runs.length?`<div class="tablewrap"><table><thead><tr><th>run_id</th><th>identity</th><th>status</th><th>lease</th><th></th></tr></thead><tbody>${pageSlice(runs,lim,ind.runs?.total).shown.map(r=>`<tr><td>${esc(r.run_id)}</td><td>${esc(r.identity_id)}</td><td>${esc(r.effective_status||r.status)}</td><td>${esc(r.lease_until||'—')}</td><td class="row">${runButtons(r)}</td></tr>`).join('')}</tbody></table></div>`+pager(pageSlice(runs,lim,ind.runs?.total),uiText("RUN/leases")):emptyState({title:uiText("Sin RUNs"),what:uiText("Un RUN es una instancia de trabajo con lease. No hay RUNs registrados en esta lectura de coordinación."),actionLabel:uiText("Actualizar coordinación"),actionAttrs:'data-coord-refresh="1"'})):'')+(COORD.section==='all'||COORD.section==='rooms'?panel(uiText("ROOM"),safeRooms.length?`<div class="tablewrap"><table><thead><tr><th>room_id</th><th>modo</th><th>mediator</th><th>estado</th><th></th></tr></thead><tbody>${pageSlice(rooms,lim,ind.rooms?.total).shown.map(r=>`<tr><td>${esc(r.room_id)}</td><td>${esc(r.conversation_mode)}</td><td>${esc(r.mediator||'gobernador/Arquitecto')}</td><td>${esc(r.state)}</td><td>${roomButtons(r)}</td></tr>`).join('')}</tbody></table></div>`+pager(pageSlice(rooms,lim,ind.rooms?.total),uiText("ROOM"))+safeRooms.map(transcript).join(''):emptyState({title:uiText("Sin ROOMs"),what:uiText("Una ROOM es una sala compartida entre identidades. No hay salas abiertas ni cerradas en esta lectura."),actionLabel:uiText("Actualizar coordinación"),actionAttrs:'data-coord-refresh="1"'})):'')+(COORD.section==='all'||COORD.section==='adapters'?panel(uiText("Adaptadores"),table(adapters,uiText("Sin adaptadores"),ind.adapters?.total)):'')+(COORD.section==='all'||COORD.section==='hosts'?panel(uiText("Hosts ROOM"),table(safeHosts,uiText("Sin hosts ROOM"),ind.room_hosts?.total)):'')}
/* §spec.9 — grafo de rooms/handoffs en el mismo MindmapCanvas (D-1/D-7).
 * ROOM → host → run | assignment por session_id; sin ROOM = raíces huérfanas. */
function coordinationMind({rooms=[],hosts=[],runs=[],assignments=[]}){
  const edges=[],roomIds=new Set(rooms.map(r=>r.room_id));
  const hostedRuns=new Set(hosts.map(h=>h.run_id).filter(Boolean));
  for(const r of rooms.slice(0,12))for(const h of hosts.filter(x=>x.room_id===r.room_id).slice(0,8)){
    edges.push({from:{kind:'room',id:r.room_id},to:{kind:'host',id:h.run_id||h.room_id},type:uiText('aloja')});
    if(h.run_id)edges.push({from:{kind:'host',id:h.run_id},to:{kind:'run',id:h.run_id},type:uiText('ejecuta')});}
  for(const a of assignments.slice(0,20)){const room=[...roomIds].find(id=>(a.session_id||'').includes(id));edges.push({from:{kind:room?'room':'coord',id:room||'coord'},to:{kind:'asg',id:a.assignment_id},type:a.work_kind||'asignación'});}
  for(const r of runs.filter(x=>!hostedRuns.has(x.run_id)).slice(0,8))edges.push({from:{kind:'coord',id:'coord'},to:{kind:'run',id:r.run_id},type:'run'});
  const meta=id=>{if(id==='coord')return {name:uiText('Coordinación'),status:'',klabel:mindLabel('workspace')};
    const k=id.split(':')[0],r=id.slice(k.length+1);
    const status=k==='room'?(rooms.find(x=>x.room_id===r)||{}).state||'':k==='run'?(runs.find(x=>x.run_id===r)||{}).status||'':'';
    return {name:k==='room'?r:k==='host'?(hosts.find(h=>(h.run_id||h.room_id)===r)||{}).identity||r:k==='run'?(runs.find(x=>x.run_id===r)||{}).identity_id||r:k==='asg'?(assignments.find(a=>a.assignment_id===r)||{}).owner_agent||r:r,
      status,klabel:mindLabel(k),slabel:(Object.hasOwn(stateLabel,status)?stateLabel[status]:status)||''};};
  const {roots,extraEdges}=buildMindGraph(edges,{idOf:(k,id)=>k==='coord'?'coord':k+':'+id,get:meta,kindOf:k=>k==='coord'?'workspace':k,isolated:rooms.map(r=>({id:'room:'+r.room_id,name:r.room_id,kind:'room',status:r.state||'',klabel:mindLabel('room')}))});
  const treeOf=n=>`<li>${esc(n.name)} <span class="tiny muted">${esc(n.kind)}${n.status?' · '+esc(n.status):''}</span>${(n.kids||[]).length?`<ul>${n.kids.map(treeOf).join('')}</ul>`:''}</li>`;
  const fallback=`<ul class="mind-tree">${roots.map(treeOf).join('')}</ul>`;
  return namedSection('mindmap',uiText("Mapa de coordinación"),rooms.length||hosts.length||runs.length?mindmapCanvas({mind:'coord',label:uiText("Grafo de rooms y handoffs"),forest:roots,extraEdges,state:mindState('coord'),fallbackHtml:fallback,legend:mindLabel}):emptyState({title:uiText("Sin estructura de coordinación para mapear."),what:uiText("El mapa se dibuja con las ROOMs, hosts y asignaciones reportados. Actualiza cuando exista actividad de coordinación."),actionLabel:uiText("Actualizar coordinación"),actionAttrs:'data-coord-refresh="1"'}));
}
function page(){let id=cur().id,e=entity();if(!e){const st=cur(),id=String(st.id||''),project=routeProject(st,id);let meta=project&&scopedMeta.get(project);const check=MISSING.get(id);if(project&&project!==BASE&&token&&!SCOPED[project]&&!DRILLING.has(project)&&(!meta||meta.state==='stale')){drill(project);meta=scopedMeta.get(project)}const loading=!!(project&&(DRILLING.has(project)||meta?.state==='loading'));const parent=st.parent&&E.has(st.parent)?st.parent:(project&&E.has(pid(project))?pid(project):'home');return heading(loading?uiText("Cargando…"):uiText("Entidad no disponible"),st.label||id||uiText("No disponible"),loading?uiText("Consultando detalle del proyecto…"):`${uiText("Referencia:")} `+id+'. No se encuentra en la lectura actual; puede requerir cargar su proyecto.')+notice(check?.state==='absent'?`${uiText("La fuente confirma que el blueprint no existe en este ciclo; lectura")} `+check.at+'.':check?.state==='indeterminate'?uiText("La lectura no confirma que la entidad este ausente."):check?.state==='error'?uiText("No se pudo confirmar la existencia."):meta?.state==='error'?uiText("No se pudo cargar el proyecto. Puedes reintentar."):meta?.state==='success'?uiText("El detalle cargado no incluye esta entidad; su ausencia no esta confirmada."):loading?uiText("Consultando detalle del proyecto…"):uiText("No se ha confirmado que la entidad haya sido eliminada."),true)+(project&&token&&id.startsWith('blp:')?`<button class="btn-secondary" data-check-missing="1" ${check?.state==='loading'||pending?'disabled aria-busy="true"':''}>${check?.state==='loading'?uiText("Comprobando…"):uiText("Comprobar existencia")}</button>`:'')+(project&&token?`<button class="btn-secondary" data-drill="${esc(project)}" data-then="${esc(id)}" ${meta?.state==='loading'?'disabled aria-busy="true"':''}>${meta?.state==='loading'?uiText("Cargando…"):uiText("Cargar o reintentar proyecto")}</button>`:'')+btn(parent,parent==='home'?uiText("Volver a Inicio"):uiText("Volver al contenedor"));}if(e?.scope?.kind==='inventory')return collection(id);switch(id){case'home':return home();case'attention':return attention();case'sources':return sources();case'governance':return governance();case'agents':return agents();case'knowledge':return knowledge();case'trace':return trace();case'compare':return compare();case'cycles':case'blueprints':case'tasks':return collection(id);case'issues':return issuesPage();case'ajustes':return ajustes();default:return id.startsWith('p:')?detailProject(e):detail(e)}}
/* Artifact content viewer — read-only live fetch per entity (T-2.3). */
function projectOf(e){return e?.scope?.project||(e?.id?.startsWith('p:')?e.raw.id:BASE)}
function projPath(e){return projectPath(S.projects,projectOf(e))+'/.arqux'}

const READ=resourceStore(()=>renderSoft(),error=>{if(['401'].includes(error))revokeRead(error);});
const readError=(r,key)=>inlineError({message:r.error,retryKey:key});
function resource(key,load){return READ.get(key,load)}
function stamp(r){return `<p class="tiny muted">${uiText("Leído:")} ${esc(r.at)} ${uiText("· fuente viva del recurso")}</p>`}
async function loadArtifact(e){
  if(e.id.startsWith('blp:')){
    const d=await apiCall(token,'blueprint_read',{bp_id:e.raw.id,cycle:e.scope.cycle,path:projPath(e)});
    if(d?.blueprint_id!==e.raw.id||d.cycle!==e.scope.cycle)throw Error(uiText("Identidad del contrato no confirmada"));
    const content=typeof d.content==='string'?d.content:'';
    return facts({Proyecto:projectOf(e),ID:d.blueprint_id,Ciclo:d.cycle,Estado:d.status,Gobernador:d.governor,Ejecutor:d.executor,Prioridad:d.priority,Complejidad:d.complexity,Actualizado:d.updated_at})
      +(content?mdReaderSection(uiText("Contenido del BLP"),uiText("Lector Markdown · documento completo, solo lectura."),md(content)):notice(uiText("Cuerpo contractual no suministrado por este contrato."),true))
      +`<details class="panel section"><summary class="small muted">${uiText("Ver respuesta estructurada (raw)")}</summary>${raw(d)}</details>`;
  }
  return notice(uiText("Contenido documental no disponible para esta entidad."),true);
}
function entrySummary(v){const short=x=>{const t=x==null?'—':String(x);return t.length>120?t.slice(0,117)+'…':t};if(v==null)return '—';if(typeof v!=='object')return short(v);const out=Object.entries(v).filter(([,x])=>x==null||typeof x!=='object').slice(0,4).map(([k,x])=>k+': '+short(x)).join(' · ');return out?short(out.replace(/\s+/g,' ')):'—'}
function projectBrainPanel(e){
  if(!token)return notice(uiText("La definición central del proyecto requiere lectura viva autorizada."),true);
  const name=projectOf(e);
  if(name!==BASE&&scopedMeta.get(name)?.state!=='success')return notice(uiText("El detalle del proyecto no está cargado; cárgalo para leer su brain."),true)+`<button class="btn-secondary" data-drill="${esc(name)}" data-then="${esc(e.id)}">${uiText("Cargar proyecto")}</button>`;
  const path=projPath(e)+'/brain.cortex',mode=cur().contractViewMode==='cortex'?'cortex':'hcortex';
  const tools=modeToggle('contract-view-mode',mode);
  const title=`${uiText("Definición central ·")} `+name;
  const subtitle=mode==='cortex'?uiText("Fuente original CORTEX · brain.cortex sin interpretación"):uiText("Proyección del CORTEX · secciones colapsables · herramientas globales de lectura.");
  const key=mode==='cortex'?'brain:cortex:'+e.id:'brain:read:'+e.id;
  const load=mode==='cortex'
    ?async()=>requireText(await apiCall(token,'cortex_render',{path}),'content')
    :async()=>{const d=await apiCall(token,'cortex_read',{path,mode:'cortex'});if(!Array.isArray(d?.sections))throw Error(uiText("brain sin secciones"));return d};
  const r=resource(key,load);
  if(r.state==='loading')return mdReaderSection(title,subtitle,notice(mode==='cortex'?uiText("Leyendo CORTEX crudo…"):uiText("Proyectando el contrato…"),true),tools);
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
    footer:`<p class="tiny muted">${uiText("Lectura de solo lectura del brain del proyecto. Cada cifra y cada entrada proviene del artefacto; no se infiere estado.")}</p>`,
  });
  return mdReaderSection(title,subtitle,stamp(r)+body.html,tools+filtersToggle(filtersOpen,body.active));
}

function cortexContentPanel(e, opts={}){
  if(!token)return notice(uiText("La ficha de contenido requiere lectura viva autorizada."),true);
  const name=projectOf(e);
  if(name!==BASE&&scopedMeta.get(name)?.state!=='success')return notice(uiText("El detalle del proyecto no está cargado; cárgalo para leer este contenido."),true)+`<button class="btn-secondary" data-drill="${esc(name)}" data-then="${esc(e.id)}">${uiText("Cargar proyecto")}</button>`;
  const path=opts.path;
  const resolvePath=async()=>typeof opts.resolvePath==='function'?await opts.resolvePath():path;
  const label=opts.label||e.name||e.id;
  const mode=cur().contractViewMode==='cortex'?'cortex':'hcortex';
  const tools=modeToggle('contract-view-mode',mode);
  const title=(opts.title||uiText("Contenido"))+' · '+label;
  const subtitle=mode==='cortex'
    ?uiText("Fuente original CORTEX · sin interpretación")
    :uiText("Proyección del CORTEX · secciones colapsables · herramientas globales de lectura.");
  const keyBase=opts.keyBase||'cortex';
  const key=mode==='cortex'?`${keyBase}:cortex:${e.id}`:`${keyBase}:read:${e.id}`;
  const load=mode==='cortex'
    ?async()=>typeof opts.resolveRaw==='function'?await opts.resolveRaw():requireText(await apiCall(token,'cortex_render',{path:await resolvePath()}),'content')
    :async()=>{const p=await resolvePath();const d=await apiCall(token,'cortex_read',{path:p,mode:'cortex'});if(!Array.isArray(d?.sections))throw Error(uiText("contenido CORTEX sin secciones"));if(opts.editable&&typeof opts.resolveRaw==='function'){d.raw=await opts.resolveRaw()}return d};
  const r=resource(key,load);
  if(r.state==='loading')return mdReaderSection(title,subtitle,notice(mode==='cortex'?uiText("Leyendo CORTEX crudo…"):uiText("Proyectando el contrato…"),true),tools);
  if(r.state==='error')return mdReaderSection(title,subtitle,readError(r,key),tools);
  if(mode==='cortex')return mdReaderSection(title,subtitle,`<pre class="raw md-source">${esc(typeof r.data?.raw==='string'?r.data.raw:r.data)}</pre>`,tools,filtersToggle(false,0));
  const canon=normalizeCortex({sections:r.data.sections||[],glossary:r.data.glossary||{},raw:r.data.raw||''});
  for(const sec of canon)sec.glossary=parseGlossary(r.data.raw||'');
  if(opts.editable&&typeof r.data.raw==='string'){sha256Hex(r.data.raw).then(v=>{if(v)CONTRACT_SHA[opts.editableKind+':'+label]=v})}
  const filtersOpen=cur().contractFiltersOpen===true;
  const body=contractBody({
    sections:canon,
    filters:{...(cur().contractFilter||{}),q:cur().contractQ||''},
    filtersOpen,
    open:cur().contractOpen||{},
    renderEntry:(x,sec)=>opts.editable&&!(sec&&sec.id==='$0')?skillContractCard(x,label,r.data.raw||''):entryCard(x,{idPrefix:'contract-entry',render:y=>`<div class="brainview contract-entry-body md-reader">${md(y.text)}</div>`}),
    footer:opts.editable?`<p class="tiny muted">${uiText("Edición gobernada de la skill por skill.edit; AXM/LIM de identidad siguen gobernados por identity.elevate.")}</p>`:`<p class="tiny muted">${uiText("Lectura de solo lectura de")} ${esc(label)} · ${esc(name)}. Cada entrada proviene del artefacto; no se infiere estado.</p>`,
  });
  return mdReaderSection(title,subtitle,stamp(r)+body.html,tools+filtersToggle(filtersOpen,body.active));
}

function taskContentPanel(e){
  const taskId=e.raw?.id||e.name;
  const cycle=e.scope?.cycle;
  return cortexContentPanel(e,{
    path:projPath(e)+'/cycles/'+cycle+'/tasks/'+taskId+'.cortex',
    label:taskId,
    get title(){return uiText("Contenido de la tarea")},
    keyBase:'task'
  });
}
function knowledgeHint(c){const total=c.AXM+c.KNW+c.LNG+c.LIM,hints=[];if(c.LNG>Math.max(c.KNW*LNG_ELEVATE_RATIO,LNG_ELEVATE_MIN))hints.push(uiText("Sugerencia: elevar lecciones a conocimiento"));if(total>BRAIN_TOTAL_HINT)hints.push(uiText("Sugerencia: evaluar compresión del brain"));return `${hints.length?hints.join(' · '):uiText("Sin acción sugerida")} · ${fmt(total)} ${uiText("entradas (AXM")} ${fmt(c.AXM)} · KNW ${fmt(c.KNW)} · LNG ${fmt(c.LNG)} · LIM ${fmt(c.LIM)}${uiText(") · heurística configurable")}`}
function knowledgeCard(p){const k=projectKnowledge(p.id);let inner,foot;if(k.state==='loading'){inner=donut([],'…');foot=uiText("Consultando el brain del proyecto…");}else if(k.error){inner=donut([],'—');foot=`${uiText("Brain no disponible:")} `+k.error;}else{const c=k.counts;const other=Number(c.OTHER||0);const segs=[{v:c.AXM,c:HPAL.pass,get l(){return uiText("Axiomas")}},{v:c.KNW,c:HPAL.ready,get l(){return uiText("Conocimiento")}},{v:c.LNG,c:HPAL.warn,get l(){return uiText("Lecciones")}},{v:c.LIM,c:HPAL.open,get l(){return uiText("Límites")}}];if(other>0)segs.push({v:other,c:'#94a3b8',get l(){return uiText("Otros sigilos")}});inner=donut(segs,fmt(c.AXM+c.KNW+c.LNG+c.LIM+other));foot=knowledgeHint(c)+(other?` · ${fmt(other)} ${uiText("otros sigilos")}`:'');}return donutCard(uiText("Conocimiento"),inner,foot,p.id===BASE?'knowledge':null)}
function cycleManifestPanel(e){const ind=cycleIndicators(e.scope.project,e.scope.cycle);if(ind&&ind.state==='loading')return notice(uiText("Consultando el manifiesto del ciclo…"),true);if(ind&&ind.error)return notice(`${uiText("Manifiesto del ciclo no disponible:")} `+ind.error,true);const m=ind?.closing?.manifest||{},g=m.gates||{};const rows=m.present?facts({'Estado del manifiesto':m.status,'Fecha de cierre':m.closed_at,'Compuertas':m.gates_total?m.gates_passed+'/'+m.gates_total:'—','Sello':m.closed_at&&ind?.closing?.seal_sha256?String(ind.closing.seal_sha256).slice(0,10)+'…':'—'}):notice(uiText("El ciclo no declara manifiesto."),true);const gates=m.present&&m.gates_total?`<div class="gateitems">${Object.entries(g).map(([k,v])=>`<div class="gateitem ${v?'ok':'pend'}"><i></i><span>${esc(k.replace(/^aligns_with_/,'aligns with ').replace(/^has_/,'').replace(/_/g,' '))}</span><b>${v?'cumplida':'pendiente'}</b></div>`).join('')}</div>`:'';const man=cycleManifest(e.scope.project,e.scope.cycle||e.raw.id);const reader=man.state==='loading'?notice(uiText("Consultando el cuerpo MANIFEST.md…"),true):man.error?notice(`${uiText("Cuerpo MANIFEST.md no disponible:")} `+man.error,true):man.present===false?notice(uiText("El ciclo no declara MANIFEST.md en esta lectura; el resumen de indicadores se conserva y no se afirma ausencia de contenido."),true):typeof man.content==='string'?(()=>{const fm=man.frontmatter||{};const head=facts({'Ciclo':fm.cycle_id,'Nombre':fm.name,'Proyecto':fm.project_ref,'Estado':fm.status,'Gobernador':fm.governor,'Creado':fm.created_at,'Actualizado':fm.updated_at,'Cierre':fm.closed_at||'—','Plantilla':fm._template_ref});return head+mdReaderSection(uiText("Contenido del manifiesto"),uiText("Lector Markdown · documento completo, solo lectura."),md(man.body||man.content))})():notice(uiText("Cuerpo del manifiesto no suministrado."),true);return `<section class="panel section"><h2>${uiText("Manifiesto del ciclo")}</h2><p class="small muted">${uiText("Resumen desde indicators.cycle + cuerpo MANIFEST.md en solo lectura.")}</p>${rows}${gates}</section>`+reader}
function artifactView(e){if(!token)return notice(uiText("Vista de contenido requiere lectura viva autorizada."),true);if(e.id.startsWith('p:'))return projectBrainPanel(e);if(e.id.startsWith('cycle:'))return cycleManifestPanel(e);if(e.id.startsWith('task:'))return taskContentPanel(e);if(e.id.startsWith('skill:')){const skillName=e.raw?.name||e.name||e.id.slice(6);const skillArgs=()=>({name:skillName,path:projectPath(S.projects,projectOf(e))});return cortexContentPanel(e,{label:skillName,get title(){return uiText("Contenido de skill")},keyBase:'skill-content',editable:true,editableKind:'skill',resolvePath:async()=>{const d=await apiCall(token,'skill_get',skillArgs());if(!d?.path)throw Error(uiText("ruta de skill no suministrada"));return d.path;},resolveRaw:async()=>requireText(await apiCall(token,'skill_get',skillArgs()),'content')})}
if(e.id.startsWith('content:')){const rawPath=e.id.slice(8);return cortexContentPanel(e,{path:rawPath,label:rawPath.split('/').pop()||rawPath,get title(){return uiText("Contenido")},keyBase:'content'})}
if(e.scope?.project!==BASE&&e.scope?.project&&scopedMeta.get(e.scope.project)?.state!=='success')return scopeCtl(e.scope.project);const key='artifact:'+e.id,r=resource(key,()=>loadArtifact(e));return `<div class="panel section">${r.state==='loading'?notice(uiText("Consultando el artefacto…"),true):r.state==='error'?readError(r,key):stamp(r)+r.data}</div>`;}

/* Issues browser — real rows via issue.list + per-issue body via issue.read (T-2.5). */
/* Página Incidencias (solo lectura): misma distribución maestro–detalle que
 * la ficha de Capacidades en Conocimiento — panel de lista a la izquierda
 * (bp-item + pill 'Seleccionada'), ficha lectora mdReaderSection a la derecha
 * (issueFicha: índice, zoom, Actualizar; cuerpo issue.read). */
function issuesPage(){const proj=cur().issueProject||BASE,selected=cur().selIssue||'';const issueStatus=cur().issueStatus||'all',issueSeverity=cur().issueSeverity||'all',issueMatch=i=>(issueStatus==='all'||i.status===issueStatus||issueStatus==='open'&&['new','active'].includes(i.status))&&(issueSeverity==='all'||i.severity===issueSeverity);let base=heading(uiText("Incidencias"),uiText("Incidencias por proyecto"),uiText("Consulta de solo lectura, con ámbito explícito."));const choose=`<label for="issueProject">${uiText("Proyecto")}</label> <select id="issueProject">${S.projects.filter(p=>p.present!==false).map(p=>`<option value="${esc(p.id)}" ${p.id===proj?'selected':''}>${esc(p.name)}</option>`).join('')}</select> <label for="issueStatus">${uiText("Estado")}</label><select id="issueStatus">${[['all',uiText("Todos")],['open',uiText("Abiertas")],['verified',uiText("Verificadas")]].map(([v,l])=>`<option value="${v}" ${issueStatus===v?'selected':''}>${l}</option>`).join('')}</select>`;if(!token)return base+choose+notice(uiText("Lectura viva requerida."),true);const key='issues:'+proj,r=resource(key,async()=>requireArray(await apiCall(token,'issue_list',{path:projectPath(S.projects,proj)+'/.arqux'}),'issues'));let severity=r.state==='success'?` <label for="issueSeverity">${uiText("Severidad")}</label><select id="issueSeverity"><option value="all">${uiText("Todas")}</option>${[...new Set(r.data.map(i=>i.severity).filter(Boolean))].map(x=>`<option value="${esc(x)}" ${x===issueSeverity?'selected':''}>${esc(x)}</option>`).join('')}</select>`:'';let body=r.state==='loading'?notice(uiText("Consultando incidencias…"),true):r.state==='error'?readError(r,key):(()=>{const visible=r.data.filter(issueMatch),selIssue=r.data.find(i=>i.id===selected);const issueList=visible.length?`<div class="bp-list knowledge-list">${visible.map(i=>{const active=i.id===selected;return `<button class="bp-item ${active?'active':''}" data-issue="${esc(i.id)}" aria-current="${active?'true':'false'}"><span class="bp-item-main"><b>${esc(i.id)}</b><span>${esc(i.title||i.handler||'—')}${i.date?' · '+esc(i.date):''}</span></span><span class="pill ${active?'ok':''}">${active?uiText("Seleccionada"):esc(i.severity||'issue')}</span></button>`}).join('')}</div>`:notice(r.data.length?uiText("Ninguna incidencia coincide con los filtros activos."):`${uiText("La lectura válida no devolvió incidencias para")} `+proj+` ${uiText("(vacío confirmado).")}`,true);const detail=selIssue?issueFicha(proj,selIssue):notice(uiText("Seleccioná una incidencia para abrir su ficha."),true);return `<p class="tiny muted">${uiText("Fuente: issue.list · issue.read ·")} ${visible.length} ${uiText("visibles /")} ${r.data.length} ${uiText("registros devueltos · lectura")} ${esc(r.at)}</p>${selIssue&&!visible.some(i=>i.id===selIssue.id)?notice(`${uiText("La incidencia")} ${esc(selIssue.id)} ${uiText("está abierta en el detalle pero no coincide con los filtros activos.")}`,true):''}<div class="grid columns knowledge-capabilities"><div>${namedSection('issues',uiText("Incidencias"),issueList)}</div><div>${detail}</div></div>`})();return base+`<div class="row section">${choose}${severity}</div><div class="grid metrics packing-grid">${Object.entries(S.intervention.issues_open_by_project||{}).map(([p,n])=>`<button class="metric" data-issue-project="${esc(p)}"><div class="num">${fmt(n)}</div><div class="label">${esc(p)}</div><div class="note">${uiText("Incidencias abiertas reportadas · consultar listado")}</div></button>`).join('')}</div>`+body;}

/* Lessons browser — real LNG entries via cortex.entry.list sigil=LNG (T-2.6). */

/* Agent sessions → timelog via corpus.list ∩ timelog/SES* → timelog.query (T-2.8). */

/* Copy-MCP bridge — exact stdio payload for the entity; never executes (T-2.9). */
function mcpCmd(e){if(!e)return null;try{const scope=e.scope;let req=null;if(e.id.startsWith('blp:'))req={handler:'blueprint.read',args:{path:projPath(e),bp_id:e.raw.id,cycle:scope.cycle}};else if(e.id.startsWith('p:'))req={handler:'project.status',args:{path:projPath(e)}};else if(e.id.startsWith('identity:'))req={get intent(){return uiText("inspeccionar identidad; validar ámbito de workspace y contrato antes de ejecutar")},identity:e.id.slice(9)};else if(e.id.startsWith('content:'))req={get intent(){return uiText("inspeccionar archivo autorizado; validar contrato antes de ejecutar")},path:e.id.slice(8)};else if(e.id.startsWith('task:'))req={handler:'task.read',args:{path:projPath(e)+'/cycles/'+scope?.cycle,task_id:e.raw.id,format:'hcortex'}};
else if(e.id.startsWith('cycle:'))req={get intent(){return uiText("inspeccionar ciclo exacto; validar contrato del handler antes de ejecutar")},project:projectOf(e),cycle:scope?.cycle};return req?JSON.stringify(req,null,2):null;}catch{return null;}}

function copyMcp(e){
  let cmd;try{cmd=mcpCmd(e)}catch{toast(uiText("Referencia no disponible para este ámbito"));return}if(!cmd)return;
  const done=()=>toast(uiText("Referencia de lectura copiada · validar contrato antes de ejecutar"));
  if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(cmd).then(done).catch(()=>{if(fallbackCopy(cmd))done()})}else{if(fallbackCopy(cmd))done()}
}
function fallbackCopy(t){const ta=document.createElement('textarea');ta.value=t;ta.setAttribute('aria-label',uiText("Referencia para copiar manualmente"));document.body.appendChild(ta);ta.select();let ok=false;try{ok=document.execCommand('copy')}catch{}if(ok)ta.remove();else{ta.className='manual-copy';ta.addEventListener('blur',()=>ta.remove(),{once:true});toast(uiText("No se pudo copiar automáticamente; selecciona y copia el texto."))}return ok;}
function renderInspector(){let el=$('inspector');if(!UI.preview||!E.has(UI.preview)){el.hidden=true;return}let e=E.get(UI.preview);el.hidden=false;el.innerHTML=`<div class="between"><span class="eyebrow">${uiText("Vista rápida")}</span><button class="btn-icon" data-act="close-preview" aria-label="${uiText("Cerrar vista rápida")}">×</button></div><h2>${esc(e.name)}</h2><p class="small muted">${esc(e.sub||e.source||'')}</p><div class="row" style="margin:12px 0">${btn(e.id,uiText("Abrir"),'button primary')}<button class="btn-secondary" data-new="${esc(e.id)}">${uiText("Nueva pestaña +")}</button></div>${e.raw?facts(Object.fromEntries(Object.entries(e.raw).filter(([k,v])=>typeof v!=='object'||v===null))):''}<hr><div class="eyebrow">${uiText("Ruta")}</div><div class="stack" style="margin-top:8px">${chain(e.id).map(x=>btn(x.id,esc(x.name),'btn-ghost')).join('')}</div><hr><div class="eyebrow">${uiText("Fuente")}</div><p class="small muted">${esc(e.source||sourceLabel())} · ${esc(e.scope?.project&&e.scope.project!==BASE?(scopedMeta.get(e.scope.project)?.at||uiText("Lectura no fechada"))+' · '+(scopedMeta.get(e.scope.project)?.state||'desconocido'):S.generated_at)}</p>${e.raw?`<details style="margin-top:10px"><summary>${uiText("Ver registro original")}</summary>${raw(e.raw)}</details>`:''}`}
let dialogOrigin=null;function openDialog(kind){if(authDenied)return;dialogOrigin=document.activeElement;UI.dialog=kind;$('overlay').hidden=false;document.querySelector('.app').inert=true;const eb=$('dialogEyebrow'),dsub=$('dialogSub');
if(kind==='search'){if(eb)eb.textContent=uiText("Búsqueda");$('dialogTitle').textContent=uiText("Buscar en el alcance actual");const sc=searchScope(entity(),S.projects,BASE);if(dsub)dsub.textContent=`${uiText("Entidades cargadas y documentos de")} `+sc.project+(sc.path?' ('+sc.path+')':'');}
else{if(eb)eb.textContent=uiText("Ayuda");$('dialogTitle').textContent=uiText("Atajos y navegación");if(dsub)dsub.textContent=uiText("Teclado, pestañas y vista rápida.");}$('searchSlot').innerHTML=kind==='search'?`<input type="search" id="globalQ" placeholder="${uiText("Proyecto, ciclo, BLP, tarea…")}" aria-label="${uiText("Buscar globalmente")}" style="margin-top:9px">`:'';if(kind==='search'){searchResults('');$('globalQ').focus()}else {$('overlay').querySelector('button').focus();$('results').innerHTML=`<div class="panel"><p><kbd>Ctrl K</kbd> ${uiText("Búsqueda global")}</p><p><kbd>Alt ←</kbd> / <kbd>Alt →</kbd> ${uiText("Historial de pestaña")}</p><p><kbd>${uiText("Ctrl + clic")}</kbd> ${uiText("Abre entidad en otra pestaña")}</p><p><kbd>Esc</kbd> ${uiText("Cierra diálogo o inspector")}</p><p style="margin-top:12px" class="muted">${uiText("Las pestañas y favoritos se guardan en el espacio local. Revisa el guardado en Opciones.")}</p><div class="row" style="margin-top:12px"><button class="btn-primary" data-tour-start="1" type="button">${uiText("Iniciar tour del modelo mental")}</button><a class="btn-secondary" href="./tour.html" target="_blank" rel="noopener">${uiText("Guía de primeros pasos")}</a><button class="btn-secondary" type="button" data-go="ajustes">${uiText("Configuración runtime")}</button></div></div>`}}
let searchGeneration=0,searchTimer=null,searchAbort=null;function cancelSearch(){searchGeneration++;clearTimeout(searchTimer);searchAbort?.abort();searchAbort=null;}
function searchResults(q){
  cancelSearch();
  const request=searchGeneration,scope=searchScope(entity(),S.projects,BASE),loaded=[...E.values()];
  const list=q.trim()?loaded.filter(e=>(e.id+' '+e.name+' '+e.sub).toLowerCase().includes(q.toLowerCase())).slice(0,35):[...new Set([...UI.favorites,...UI.recent,'projects','sources','compare'])].map(id=>E.get(id)).filter(Boolean);
  const ent=list.map(e=>`<button class="result" data-go="${esc(e.id)}">${icon(e.type)}<div><b>${esc(e.name)}</b><div class="tiny muted">${esc([e.scope?.project,e.scope?.cycle,e.sub||chain(e.id).map(x=>x.name).join(' / ')].filter(Boolean).join(' · '))}</div></div><span class="type">${esc(e.scope?.kind||({get check(){return uiText("Tarea")},get file(){return uiText("Documento")},get folder(){return uiText("Proyecto")},get clock(){return uiText("Ciclo / sesión")},get alert(){return uiText("Alerta")}}[e.type]||e.type))}</span></button>`).join('');
  const scopeText=`${q.trim()?list.length+` ${uiText("coincidencias de")} `+loaded.length+` ${uiText("entidades cargadas")}`:loaded.length+` ${uiText("entidades cargadas")}`} ${uiText("· documentos de")} ${esc(scope.project)}${scope.path?' ('+esc(scope.path)+')':''}${token?'':` ${uiText("· documental no disponible en lectura congelada")}`}`+` ${uiText("· Los documentos son archivos del corpus del proyecto.")}`;
  $('results').innerHTML=`<p class="tiny muted" id="searchScope">${uiText("Alcance:")} ${scopeText}</p>${ent||`<div class="empty">${q.trim()?uiText("Sin coincidencias de entidad"):uiText("Escribe para buscar en el alcance indicado")}</div>`}<p class="tiny muted" id="searchDocStatus" role="status"></p>`;
  if(q.trim()&&token&&!authDenied&&scope.path){searchTimer=setTimeout(()=>{
    if(!searchIsCurrent(request,searchGeneration,UI.dialog,q,$('globalQ')?.value))return;
    searchAbort=new AbortController();const status=$('searchDocStatus');if(status)status.textContent=uiText("Buscando documentos…");
    apiCall(token,'cortex_corpus_query',{pattern:q.trim(),path:scope.path},(u,o)=>fetch(u,{...o,signal:AbortSignal.any([o.signal,searchAbort.signal])})).then(d=>{
      if(!searchIsCurrent(request,searchGeneration,UI.dialog,q,$('globalQ')?.value))return;
      const {hits,total,partial}=corpusHits(requireArray(d,'matches'),scope.path);
      const st=$('searchDocStatus');if(st)st.textContent=`${uiText("Documentos:")} ${total===0?uiText("sin coincidencias"):total+' coincidencias'} en ${scope.project}${partial?` ${uiText("· mostrando")} `+hits.length:''}`;
      if(hits.length)$('results').insertAdjacentHTML('beforeend',`<div class="navlabel" style="margin:9px 4px 3px">${uiText("Archivos del corpus (por ruta)")}</div>`+hits.map(f=>`<button class="result" data-corpus="${esc(scope.path+'/'+f)}">${icon('file')}<div><b>${esc(f.split('/').pop())}</b><div class="tiny muted">${esc(scope.path+'/'+f)}</div></div><span class="type">archivo</span></button>`).join(''));
    }).catch(e=>{
      if(!searchIsCurrent(request,searchGeneration,UI.dialog,q,$('globalQ')?.value))return;
      const st=$('searchDocStatus');if(st)st.textContent=`${uiText("Búsqueda documental no disponible (")}${String(e?.message||e)}${uiText("); se conservan")} ${list.length} ${uiText("coincidencias locales.")}`;
    });
  },300);}
}
function closeDialog(){cancelSearch();if(!UI.dialog)return;UI.dialog=null;$('overlay').hidden=true;document.querySelector('.app').inert=false;dialogOrigin?.focus();dialogOrigin=null}function toast(t){if(authDenied)return;$('toast').textContent=t;$('toast').hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>$('toast').hidden=true,2000)}
document.addEventListener('click',ev=>{if(!ready||authDenied)return;if(ev.target.closest?.('[data-tour-start]')){ev.preventDefault();closeDialog();startTour();return}const locate=ev.target.closest?.('[data-locate-map]');if(locate){ev.preventDefault();const id=locate.dataset.locateMap;if(E.has(id)){if(cur().id!==id)go(id);cur().view='relations';cur().mapFocus=id;render();}return}const mindEl=ev.target.closest?.('[data-mind-toggle],[data-mind-preset],[data-mind-zoom],[data-mind-text]');if(mindEl&&!ev.target.closest?.('.mopen')){ev.preventDefault();const s=mindState(mindEl.dataset.mind);if(mindEl.dataset.mindToggle){toggleMindNode(mindEl);return}if(mindEl.dataset.mindPreset){s.preset=mindEl.dataset.mindPreset;s.collapsed.clear();s.expanded.clear();persistMind();render();return}if(mindEl.dataset.mindText){s.text=!s.text;persistMind();render();return}if(mindEl.dataset.mindZoom){const host=mindEl.closest('.mind-wrap')?.querySelector('.mind-scroll')?._mindPZ;if(host){if(mindEl.dataset.mindZoom==='in')host.zoomIn();else if(mindEl.dataset.mindZoom==='out')host.zoomOut();else host.fit()}return}}const pumlBtn=ev.target.closest('[data-puml-act]');if(pumlBtn){ev.preventDefault();const node=document.getElementById(pumlBtn.dataset.pumlTarget)||pumlBtn.closest('.md-puml');handlePumlAction(pumlBtn.dataset.pumlAct,node);return;}const tocA=ev.target.closest('a[data-toc-id]');if(tocA){ev.preventDefault();const id=tocA.dataset.tocId,el=document.getElementById(id);if(el){const sec=el.closest('[data-contract-section]'),body=el.closest('.contract-section-body');if(sec&&body&&body.hidden){cur().contractOpen={[sec.dataset.contractSection]:true};render();requestAnimationFrame(()=>{document.getElementById(id)?.scrollIntoView({block:'start',behavior:'smooth'});const b=document.querySelector(`[data-contract-sec="${CSS.escape(sec.dataset.contractSection)}"]`);if(b)b.focus({preventScroll:true});});return}el.scrollIntoView({block:'start',behavior:'smooth'});document.querySelectorAll('.md-toc-item.active').forEach(x=>x.classList.remove('active'));tocA.classList.add('active');}return;}if(ev.target.closest('input,select,textarea,summary'))return;let b=ev.target.closest('button,[data-go],[data-drill],[data-issue],[data-sesref]');if(!b)return;let d=b.dataset;if(d.filterGo){if(!E.has(d.filterGo))return;go(d.filterGo);cur().q='';cur().page=0;cur().filter=d.status||'all';render();return}if(d.zoom){const w=b.closest('[data-chart]');if(w){let zhtml='';if(w.dataset.chartSpec){try{const holder=document.createElement('div');d3Adapter.renderForZoom(holder,JSON.parse(decodeURIComponent(w.dataset.chartSpec)));zhtml=holder.innerHTML}catch{}}if(!zhtml){const c=w.cloneNode(true);c.querySelectorAll('.zoombtn').forEach(x=>x.remove());const hd=[...c.querySelectorAll('h2,h3')].find(x=>(x.textContent||'').trim()===d.zoom);if(hd){const pb=hd.closest('button');if(pb&&pb.textContent.trim()===d.zoom)pb.remove();else hd.remove()}zhtml=c.innerHTML}const pageTitle=$('inner').querySelector('h1')?.textContent?.trim()||uiText("Vista actual");const sc=entity()?.scope;const where=sc?.project?sc.project+(sc.cycle?' / '+sc.cycle:''):(cur().id==='home'?'Workspace':'');openZoom(d.zoom,zhtml,`${uiText("Desde")} `+pageTitle+(where?' · '+where:'')+` ${uiText("· escala ampliada")}`)}return}if(d.relToggle){UI.relExpanded=UI.relExpanded||new Set();UI.relExpanded.has(d.relToggle)?UI.relExpanded.delete(d.relToggle):UI.relExpanded.add(d.relToggle);render();return}if(d.brainMode){cur().brainMode=d.brainMode;render();return}if(d.brainFilter){const f={...(cur().brainFilter||{})};f[d.brainFilter]=!f[d.brainFilter];cur().brainFilter=f;render();return}if(d.brainClear){cur().brainFilter={};cur().brainQ='';render();return}if(d.brainExpand){cur().brainExpanded={...(cur().brainExpanded||{}),[d.brainExpand]:true};render();return}if(d.brainJump){const t=document.getElementById('brain-sec-'+d.brainJump);if(t)t.scrollIntoView({block:'start'});return}if(d.cyclePick){cur().selCycle=d.cyclePick;render();return}if(d.bpTask){openBlueprintItem('task',d.bpTask);return}if(d.bpAc){openBlueprintItem('ac',d.bpAc);return}if(d.evId){openEvidenceEvent(d.evId);return}if(d.go){if(E.has(d.go)&&String(d.go).startsWith('blp:')){try{const en=E.get(d.go);localStorage.setItem('arqux:last-case:'+BASE,JSON.stringify({id:d.go,at:new Date().toISOString(),status:en?.raw?.status||''}))}catch{}}closeDialog();go(d.go,ev.ctrlKey||ev.metaKey);return}if(d.new){go(d.new,true);return}if(d.expand){UI.openBlocks=UI.openBlocks||new Set();UI.openBlocks.has(d.expand)?UI.openBlocks.delete(d.expand):UI.openBlocks.add(d.expand);render();return}if(d.dismiss){UI.dismissed=UI.dismissed||new Set();UI.dismissed.has(d.dismiss)?UI.dismissed.delete(d.dismiss):UI.dismissed.add(d.dismiss);render();toast(uiText("Visibilidad local actualizada; el estado reportado no cambia"));return}if(d.srcview){closeDialog();go(d.srcview);cur().sourceOpen=true;render(true);return}if(d.focus){closeDialog();go(d.focus);return}if(d.evidenceRead){readEvidence('event:'+d.evidenceRead);return}if(d.corpus){const path=d.corpus;const veid='content:'+path;if(!E.has(veid)){VIRTUAL[veid]={name:path.split('/').pop(),type:'file',parent:'sources',raw:{path},source:'corpus.query',sub:path};add(veid,VIRTUAL[veid].name,VIRTUAL[veid].type,VIRTUAL[veid].parent,VIRTUAL[veid].raw,VIRTUAL[veid].source,VIRTUAL[veid].sub)}closeDialog();go(veid);cur().view='content';render(true);return}
if(d.retry){READ.retry(d.retry);render();return}if(d.cfgSel){cur().cfgSel=d.cfgSel;render();return}if(d.cfgSave){saveConfig(d.cfgSave);return}if(d.cfgReset){resetConfig(d.cfgReset);return}if(d.cfgCopy){copyConfigCommand(d.cfgCopy);return}if(d.vaultInit){initVault(entity());return}if(d.credNew){cur().credForm='new';cur().credEditName=null;cur().credEditKind=null;cur().credKind='token';cur().credError='';cur().credConfirm=null;cur().selCred=null;render();return}if(d.credEdit){cur().credForm='edit';cur().credEditName=cur().selCred;cur().credEditKind=d.credEditKind||'token';cur().credError='';cur().credConfirm=null;render();return}if(d.credRotate){cur().credForm='rotate';cur().credEditName=cur().selCred;cur().credEditKind=d.credRotateKind||'token';cur().credError='';cur().credConfirm=null;render();return}if(d.credCancel){cur().credForm=null;cur().credEditName=null;cur().credEditKind=null;cur().credKind=null;cur().credError='';render();return}if(d.credSave){saveCredential(entity());return}if(d.credDelete){deleteCredential(entity(),d.credDelete);return}if(d.credDeleteConfirm){deleteCredential(entity(),d.credDeleteConfirm);return}if(d.credCancelDelete){cur().credConfirm=null;render();return}if(d.cred){cur().selCred=d.cred;cur().credForm=null;cur().credEditName=null;cur().credConfirm=null;cur().credError='';render();return}if(d.grantNew){cur().grantForm=true;cur().grantError='';cur().grantOpenConfirm=false;cur().grantConfirm=null;render();return}if(d.grantSave){saveGrant(entity());return}if(d.grantCancel){cur().grantForm=false;cur().grantError='';cur().grantOpenConfirm=false;render();return}if(d.grantRevoke){revokeGrant(entity(),d.grantRevoke);return}if(d.grantRevokeConfirm){revokeGrant(entity(),d.grantRevokeConfirm);return}if(d.grantCancelRevoke){cur().grantConfirm=null;render();return}if(d.retryIdentity){IDV.delete(d.retryIdentity);render();return}if(d.issueProject){cur().issueProject=d.issueProject;cur().issueStatus='open';cur().issueSeverity='all';cur().selIssue=null;render();return}if(d.issue){cur().selIssue=d.issue;render();return}if(d.tracetab){cur().traceTab=d.tracetab;render();return}if(d.traceIssue){cur().traceIssue=d.traceIssue;render();return}if(d.traceEvent){cur().traceEvent=d.traceEvent;render();return}
if(d.checkMissing){checkMissing();return}if(d.mcp){copyMcp(E.get(d.mcp));return}if(d.sesref){openSession(d.sesproject,d.sesref);return}if(d.drill){drill(d.drill,d.then);return}if(d.issuego){go('issues');cur().issueProject=d.issuego;cur().issueStatus='open';cur().issueSeverity='all';cur().selIssue=null;render();return}if(d.preview){UI.preview=d.preview;cur().preview=d.preview;renderInspector();return}if(d.view){cur().view=d.view;render();$('content').scrollTop=0;return}if(d.knowtab){cur().knowledgeTab=d.knowtab;cur().knowledgeSel=null;cur().knowledgeFilter={};cur().knowledgeQ='';render();return}if(d.knowsel){cur().knowledgeSel=d.knowsel;render();return}if(d.knowmore){cur().knowledgeLimit=(Number(cur().knowledgeLimit)||60)+60;render();return}if(d.knowcap){cur().knowledgeCapSel=d.knowcap;render();return}if(d.contractSec){const wasOpen=!!(cur().contractOpen||{})[d.contractSec];const next={};if(!wasOpen)next[d.contractSec]=true;cur().contractOpen=next;const scrollTop=$('content')?.scrollTop||0;render();const c=$('content');if(c)c.scrollTop=scrollTop;requestAnimationFrame(()=>{const btn=document.querySelector(`[data-contract-sec="${CSS.escape(d.contractSec)}"]`);if(btn){btn.focus({preventScroll:true});const sec=btn.closest('[data-contract-section]');if(sec&&!wasOpen){const r=sec.getBoundingClientRect(),cr=c?.getBoundingClientRect();if(c&&cr&&(r.top<cr.top||r.bottom>cr.bottom))sec.scrollIntoView({block:'nearest'})}}});return}if(d.contractReset){cur().contractFilter={};cur().contractQ='';render();return}if(d.contractMode){cur().knowledgeCapMode=d.contractMode;render();return}if(d.contractViewMode){cur().contractViewMode=d.contractViewMode;render();return}if(d.idmode){cur().identityMode=d.idmode;render();return}if(d.idreset){cur().identityFilter={};cur().identityQ='';render();return}if(d.idsec){cur().identityOpen={...(cur().identityOpen||{}),[d.idsec]:!(cur().identityOpen||{})[d.idsec]};render();return}if(d.newIdentity){cur().identityCreate=true;render();return}if(d.newIdentityCancel){cur().identityCreate=false;render();return}if(d.newIdentitySave){saveIdentityCreate();return}if(d.identityArchive){archiveIdentity(d.identityArchive);return}if(d.idedit){cur().identityEdit=d.idedit;cur().identityEditError='';render();return}if(d.ideditcancel){cur().identityEdit=null;cur().identityEditError='';render();return}if(d.ideditsave){applyIdentityEdit(d.ideditsave);return}if(d.tab){save();UI.active=Number(d.tab);UI.preview=cur().preview||null;render(true);announce(`${uiText("Pestaña")} `+(E.get(tab().stack[tab().pos].id)?.name||UI.active));return}if(d.closeTab){let id=Number(d.closeTab),i=UI.tabs.findIndex(t=>t.id===id);if(UI.tabs.length===1)return;save();UI.tabs.splice(i,1);if(UI.active===id)UI.active=UI.tabs[Math.max(0,i-1)].id;UI.preview=null;render(true);return}if(d.favorite){let i=d.favorite;UI.favorites=UI.favorites.includes(i)?UI.favorites.filter(x=>x!==i):[...UI.favorites,i];render();toast(uiText("Favoritos actualizados"));return}if(d.prefPalette){setPref('palette',d.prefPalette);return}if(d.prefSeg){setPref(d.prefSeg,d.prefSeg==='scale'?Number(d.val):d.val);return}switch(d.act){case'close-zoom':closeZoom();break;case'md-toc':{const lay=document.querySelector('.md-layout.has-toc');if(lay){lay.classList.toggle('toc-collapsed');const on=!lay.classList.contains('toc-collapsed');const b=document.querySelector('[data-act="md-toc"]');if(b)b.setAttribute('aria-pressed',on?'true':'false');}}break;case'md-zoom-in':MD_ZOOM=Math.min(200,MD_ZOOM+10);applyMdZoom();break;case'md-zoom-out':MD_ZOOM=Math.max(70,MD_ZOOM-10);applyMdZoom();break;case'md-zoom-reset':MD_ZOOM=100;applyMdZoom();break;case'contract-filters-toggle':{const p=document.getElementById('contractFilters'),b=document.querySelector('[data-act="contract-filters-toggle"]');if(p){const open=p.hidden;p.hidden=!open;if(b){b.setAttribute('aria-expanded',String(open));b.classList.toggle('active',open)}cur().contractFiltersOpen=open;if(open)p.querySelector('select,input')?.focus()}break}case'md-refresh':refreshMarkdown();break;case'reset-prefs':resetPrefs();break;case'prev-page':cur().page=Math.max(0,(cur().page||0)-1);render();break;case'next-page':cur().page=(cur().page||0)+1;render();break;case'trace-prev':cur().tracePage=Math.max(0,(cur().tracePage||0)-1);render();break;case'trace-next':cur().tracePage=(cur().tracePage||0)+1;render();break;case'show-hidden':UI.showHidden=!UI.showHidden;render();break;case'back':move(-1);break;case'forward':move(1);break;case'up':up();break;case'new-tab':go('home',true);break;case'search':openDialog('search');break;case'help':openDialog('help');break;case'close-dialog':closeDialog();break;case'close-preview':UI.preview=null;cur().preview=null;renderInspector();break;case'toggle-source':cur().sourceOpen=!cur().sourceOpen;render();break;case'toggle-brain-mode':cur().brainMode=cur().brainMode==='cortex'?'hcortex':'cortex';render();break;case'refresh':refreshAll();break;case'theme':setPref('theme',document.body.classList.contains('dark')?'light':'dark',false);break;case'focus':ergonomics.focusMode();break;case'menu':menu(!$('sidebar').classList.contains('open'));break}});
document.addEventListener('input',ev=>{if(composing||!ready)return;if(ev.target.id==='grantBinary'){const f=ev.target.closest('.grant-form'),hint=$('grantPolicyHint');if(f&&hint){const wrap=hint.closest('[data-grant-binary-hint]');const allowed=(f.dataset.grantAllowed||'').split('|').filter(Boolean);const v=(ev.target.value||'').trim();const miss=!!v&&!!allowed.length&&!allowed.includes(v);if(wrap)wrap.hidden=!miss;hint.textContent=miss?uiText("Este binario no figura en ninguna regla de política: el grant específico no autorizará hasta que la política lo permita."):''}return}if(ev.target.id==='globalQ')searchResults(ev.target.value);if(ev.target.id==='filterQ'){let pos=ev.target.selectionStart;cur().q=ev.target.value;cur().page=0;cur().tracePage=0;render();$('filterQ').focus();$('filterQ').setSelectionRange(pos,pos)}if(ev.target.id==='brainQ'){let pos=ev.target.selectionStart;cur().brainQ=ev.target.value;render();const el=$('brainQ');if(el){el.focus();el.setSelectionRange(pos,pos)}}if(ev.target.id==='knowledgeQ'){let pos=ev.target.selectionStart;cur().knowledgeQ=ev.target.value;render();const el=$('knowledgeQ');if(el){el.focus();el.setSelectionRange(pos,pos)}}if(ev.target.id==='cfgQ'){let pos=ev.target.selectionStart;cur().cfgQ=ev.target.value;render();const el=$('cfgQ');if(el){el.focus();el.setSelectionRange(pos,pos)}}if(ev.target.id==='contractQ'){let pos=ev.target.selectionStart;cur().contractQ=ev.target.value;render();const el=$('contractQ');if(el){el.focus();el.setSelectionRange(pos,pos)}}if(ev.target.id==='credQ'){let pos=ev.target.selectionStart;cur().credQ=ev.target.value;render();const el=$('credQ');if(el){el.focus();el.setSelectionRange(pos,pos)}}if(ev.target.id==='identityQ'){let pos=ev.target.selectionStart;cur().identityQ=ev.target.value;render();const el=$('identityQ');if(el){el.focus();el.setSelectionRange(pos,pos)}}if(ev.target.id==='identityConfirm'){const b=$('identitySave');if(b)b.disabled=!ev.target.checked}if(ev.target.dataset?.pref){UI.prefs[ev.target.dataset.pref]=ev.target.value;applyPrefs()}});document.addEventListener('change',ev=>{if(ev.target.dataset?.cfgDomain!==undefined){cur().cfgDomain=ev.target.value;render();return}if(ev.target.dataset?.cfgOnly!==undefined){cur().cfgOverrides=ev.target.checked;render();return}if(ev.target.dataset?.grantBinaryMode){const f=ev.target.closest('.grant-form');if(f){const m=ev.target.value;const spec=f.querySelector('[data-grant-binary-specific]'),warn=f.querySelector('[data-grant-binary-warn]');if(spec)spec.hidden=m!=='specific';if(warn)warn.hidden=m!=='open';const b=$('grantSave');if(b)b.disabled=(m==='open'&&!($('grantOpenConfirm')?.checked));}return}if(ev.target.dataset?.grantUntilMode){const f=ev.target.closest('.grant-form');if(f){const m=ev.target.value;const t=f.querySelector('[data-grant-ttl-cell]'),s=f.querySelector('[data-grant-session-cell]'),sh=f.querySelector('[data-grant-session-hint]');if(t)t.hidden=m!=='ttl';if(s)s.hidden=m!=='session';if(sh)sh.hidden=m!=='session';}return}if(ev.target.id==='grantOpenConfirm'){const b=$('grantSave');if(b)b.disabled=!ev.target.checked;return}if(ev.target.dataset?.credFilter){cur().credFilter=ev.target.value;cur().selCred=null;render();return}if(ev.target.dataset?.credKind){cur().credKind=ev.target.value;cur().credError='';render();return}if(ev.target.dataset?.cycleSelect){cur().selCycle=ev.target.value;render();return}if(ev.target.dataset?.contractFilter){cur().contractFilter={...(cur().contractFilter||{}),[ev.target.dataset.contractFilter]:ev.target.value};render();return}if(ev.target.dataset?.knowfilter){cur().knowledgeFilter={...(cur().knowledgeFilter||{}),[ev.target.dataset.knowfilter]:ev.target.value};render();return}if(ev.target.dataset?.idfilter){cur().identityFilter={...(cur().identityFilter||{}),[ev.target.dataset.idfilter]:ev.target.value};render();return}if(ev.target.dataset?.pref){UI.prefs[ev.target.dataset.pref]=ev.target.value;applyPrefs();render();return}if(ev.target.id==='issueSeverity'){cur().issueSeverity=ev.target.value;cur().selIssue=null;render()}if(ev.target.id==='issueStatus'){cur().issueStatus=ev.target.value;cur().selIssue=null;render()}if(ev.target.id==='issueProject'){cur().issueProject=ev.target.value;cur().issueSeverity='all';cur().selIssue=null;render()}if(ev.target.id==='filterState'){cur().filter=ev.target.value;cur().page=0;cur().tracePage=0;render()}if(/^cmp[01]$/.test(ev.target.id)){cur().compare=pair(S.projects,BASE,cur().compare);if(!cur().compare)return;cur().compare[Number(ev.target.id.slice(-1))]=ev.target.value;render()}});document.addEventListener('keydown',ev=>{const row=ev.target.closest?.('[data-go]');if(row&&(ev.key==='Enter'||ev.key===' ')&&(row.matches('g')||row.matches('div,tr,span'))&&!ev.target.matches('button,a,input,select,textarea')){ev.preventDefault();go(row.dataset.go);return}const mbadge=ev.target.closest?.('[data-mind-toggle]');if(mbadge&&!ev.target.closest?.('.mopen')&&(ev.key==='Enter'||ev.key===' ')){ev.preventDefault();toggleMindNode(mbadge);return}const sesrow=ev.target.closest?.('[data-sesref]');if(sesrow&&(ev.key==='Enter'||ev.key===' ')){ev.preventDefault();openSession(sesrow.dataset.sesproject,sesrow.dataset.sesref);return}if((ev.ctrlKey||ev.metaKey)&&ev.key.toLowerCase()==='k'){ev.preventDefault();openDialog('search')}if(ev.key==='Escape'){if(!$('zoomback').hidden)closeZoom();else if(UI.dialog)closeDialog();else{UI.preview=null;renderInspector()}}if(ev.altKey&&['ArrowLeft','ArrowRight'].includes(ev.key)){ev.preventDefault();move(ev.key==='ArrowLeft'?-1:1)}if(ev.altKey&&ev.key==='ArrowUp'){ev.preventDefault();up()}if(UI.dialog==='search'&&['ArrowDown','ArrowUp'].includes(ev.key)){let items=[...$('results').querySelectorAll('button')];if(items.length){ev.preventDefault();let i=items.indexOf(document.activeElement);items[Math.max(0,Math.min(items.length-1,i+(ev.key==='ArrowDown'?1:-1)))].focus()}}if(UI.dialog==='search'&&ev.target.id==='globalQ'&&ev.key==='Enter'){let b=$('results').querySelector('button');if(b&&$('results').querySelectorAll('button').length===1)b.click();else if(b)b.focus()}if(UI.dialog&&ev.key==='Tab'){let nodes=[...$('overlay').querySelectorAll('button,input')],first=nodes[0],last=nodes.at(-1);if(ev.shiftKey&&document.activeElement===first){ev.preventDefault();last.focus()}else if(!ev.shiftKey&&document.activeElement===last){ev.preventDefault();first.focus()}}});$('overlay').addEventListener('click',e=>{if(e.target===$('overlay'))closeDialog()});$('zoomback').addEventListener('click',e=>{if(e.target===$('zoomback'))closeZoom()});window.addEventListener('popstate',ev=>{if(!ready)return;const st=ev.state,t=UI.tabs.find(x=>x.id===st?.tab);if(t&&Number.isInteger(st.pos)&&t.stack[st.pos]){save();UI.active=t.id;t.pos=st.pos;UI.preview=null;render(true);focusHeading();}});
/* §spec.1: .btn-danger exige confirmación inline — el primer click arma el
 * botón («Confirmar …»), el segundo ejecuta; se desarma a los 2.5s. */
document.addEventListener('click',ev=>{const scope=entity()?.raw?.id||(cur().id?.startsWith('p:')?cur().id.slice(2):BASE);const c=ev.target.closest?.('[data-coord-action]');if(c){ev.preventDefault();if(c.dataset.coordScope&&c.dataset.coordScope!==scope){announce(uiText('La acción pertenece a otro proyecto; no se envía.'));return}const action=c.dataset.coordAction;const field=c.dataset.coordField||'run_id';const payload={[field]:c.dataset.coordId};if(['run.release','run.close','room.close','run.pause','run.resume'].includes(action))payload.reason='UI action';const cs=confirmSummary({action,project:scope,object:c.dataset.coordId});const cell=c.parentElement;if(cell)cell.querySelectorAll('.coord-confirm').forEach(x=>x.remove());const pop=document.createElement('span');pop.className='coord-confirm';pop.dataset.act=action;pop.dataset.id=c.dataset.coordId;pop.dataset.field=field;pop.dataset.scope=scope;pop.dataset.payload=JSON.stringify(payload);pop.innerHTML=`<span class="tiny">${esc(cs.prompt)}</span> <button class="btn-primary" type="button" data-coord-confirm="1">${esc(uiText('Confirmar'))}</button> <button class="btn-secondary" type="button" data-coord-cancel="1">${esc(uiText('Cancelar'))}</button>`;c.dataset.armed='1';c.insertAdjacentElement('afterend',pop);return;}const cfc=ev.target.closest?.('[data-coord-confirm]');if(cfc){ev.preventDefault();const pop=cfc.closest('.coord-confirm');if(!pop)return;coordinationAction(pop.dataset.act,JSON.parse(pop.dataset.payload||'{}'),pop.dataset.scope);pop.remove();return;}const cca=ev.target.closest?.('[data-coord-cancel]');if(cca){ev.preventDefault();cca.closest('.coord-confirm')?.remove();return;}if(ev.target.closest?.('[data-coord-refresh]')){ev.preventDefault();refreshCoordination(scope);return;}if(ev.target.closest?.('[data-coord-more]')){ev.preventDefault();COORD.limit=(COORD.limit||COORD_PAGE)+COORD_PAGE;render();return;}const sec=ev.target.closest?.('[data-coord-section]');if(sec){ev.preventDefault();COORD.section=sec.dataset.coordSection;render();}});
window.addEventListener('focus',()=>{checkRevision()});
document.addEventListener('visibilitychange',()=>{if(!document.hidden)checkRevision()});
/* Scroll manual (rueda/touch) no eleva navigationRevision: suelta la
 * restauración pendiente para no pelear la posición con el usuario. */
for(const ev of ['wheel','touchstart','pointerdown'])document.addEventListener(ev,e=>{if(e.isTrusted&&scrollRestore)scrollRestore=null},{passive:true,capture:true});












/* BLP-001 (§spec.8 D-3): scopeCtl() por proyecto retirado como superficie de
 * frescura — el estado por proyecto vive en el popover del FreshnessIndicator.
 * scopeCtl() solo conserva el aviso INLINE + acción de reintento cuando el
 * detalle del proyecto falla/quedó obsoleto (error inline del panel, §spec.6);
 * success/loading/pending no emiten nada (sin bloque que desplace, D-4). */
function scopeCtl(name){const r=scopedMeta.get(name);if(!r||r.state==='success'||r.state==='loading')return '';if(r.state!=='error'&&r.state!=='stale')return '';return `<div class="section">${notice(r.state==='error'?`${uiText("Detalle no disponible:")} `+r.error+(r.at?` ${uiText("· última lectura anterior")} `+r.at+` ${uiText("(hora local)")}`:''):`${uiText("Detalle anterior; revalidación requerida. Última lectura:")} `+(r.at||uiText("desconocida")))}<button class="btn-secondary" data-drill="${esc(name)}" ${!token?'disabled':''}>${uiText("Cargar / reintentar detalle")}</button></div>`}
function currentProjectName(){const e=entity();if(!e)return null;if(e.id.startsWith('p:'))return e.raw?.id||e.id.slice(2);return e.scope?.project||null}
async function refreshAll(){await refreshLive()}
async function checkMissing(){if(pending)return;const owner=tab(),st=cur(),id=String(st.id||''),project=st.project||S.projects.map(p=>p.id).sort((a,b)=>b.length-a.length).find(p=>id.startsWith('blp:'+p+'/'));if(!project||!id.startsWith('blp:'+project+'/')){MISSING.set(id,{state:'error'});renderSoft();return;}const parts=id.slice(('blp:'+project+'/').length).split('/');if(parts.length!==2||!/^CYCLE-\d+$/.test(parts[0])||!/^BLP-\d+$/.test(parts[1]))return;const g=scopeEpoch,mg=missingGeneration;MISSING.set(id,{state:'loading'});renderSoft();try{const rel=projectPath(S.projects,project),data=await apiCall(token,'blueprint_read',{path:rel,cycle:parts[0],bp_id:parts[1]});if(g!==scopeEpoch||mg!==missingGeneration)return;const absent=data.absence_confirmed===true&&data.cycle===parts[0]&&data.blueprint_id===parts[1]&&data.project_scope===rel;MISSING.set(id,{state:absent?'absent':'indeterminate',at:new Date().toLocaleTimeString(locale())});}catch(e){if(g!==scopeEpoch||mg!==missingGeneration)return;if(['401','403'].includes(e.message)){revokeRead(e.message);render(true);return;}MISSING.set(id,{state:'error'});}finally{if(g===scopeEpoch&&mg===missingGeneration&&tab()===owner&&cur()===st)renderSoft();}}
function invalidateProjectCaches(name){delete KB[name];delete PI[name];READ.retry('secrets:'+name);READ.retry('secrets-verify:'+name);READ.retry('sessions:'+name);READ.retry('sessions:__workspace__');for(const map of [CI,BI,TI,CM])for(const k of Object.keys(map))if(k.startsWith(name+'/'))delete map[k];for(const k of Object.keys(BD))if(k.startsWith(name+'/'))delete BD[k]}
async function drill(name,then){if(!token||DRILLING.has(name))return;const owner=tab(),origin=cur(),revision=navigationRevision;const g=scopeEpoch;DRILLING.set(name,g);scopedMeta.set(name,{...(scopedMeta.get(name)||{}),state:'loading'});try{let rel=projectPath(S.projects,name),d=validateDrill(await readDrill(token,rel),rel,name);if(g!==scopeEpoch)return;invalidateProjectCaches(name);SCOPED[name]=d;scopedMeta.set(name,{state:'success',at:new Date().toISOString()});rebuild();if(then&&E.has(then)&&mayNavigateAfterRead(owner,origin,tab(),cur(),revision,navigationRevision))go(then);renderSoft();}catch(e){if(g!==scopeEpoch)return;if(['401','403'].includes(e.message)){revokeRead(e.message);render();return;}scopedMeta.set(name,{...scopedMeta.get(name),state:'error',error:String(e.message||e)});renderSoft();}finally{if(g===scopeEpoch)DRILLING.delete(name)}}
function projectIndicators(name){const rec=PI[name];if(rec)return rec;if(!token){PI[name]={get error(){return uiText("sin lectura viva")}};return PI[name]}PI[name]={state:'loading'};const p=S.projects.find(x=>x.id===name);const rel=p?.relpath||(p?.parent?p.parent+'/'+name:name);const g=scopeEpoch;(async()=>{try{const result=await apiCall(token,'indicators_project',{path:rel});if(g===scopeEpoch)PI[name]=result}catch(e){if(g!==scopeEpoch)return;PI[name]={error:String(e?.message||e)}}finally{if(g===scopeEpoch)renderSoft()}})();return PI[name]}
// T-008: cycle level — indicators.cycle; explicit cycle id (ambiguous default
// is resolved server-side, the portal always knows its own cycle).
function cycleIndicators(project,cycleId){const key=project+'/'+cycleId,rec=CI[key];if(rec)return rec;if(!token){CI[key]={get error(){return uiText("sin lectura viva")}};return CI[key]}CI[key]={state:'loading'};const p=S.projects.find(x=>x.id===project);const rel=p?.relpath||(p?.parent?projectPath(S.projects,project):project);const g=scopeEpoch;(async()=>{try{const result=await apiCall(token,'indicators_cycle',{path:rel,cycle:cycleId});if(g===scopeEpoch)CI[key]=result}catch(e){if(g!==scopeEpoch)return;CI[key]={error:String(e?.message||e)}}finally{if(g===scopeEpoch)renderSoft()}})();return CI[key]}
// Cuerpo MANIFEST.md del ciclo — lectura viva autorizada, solo lectura.
function cycleManifest(project,cycleId){const key=project+'/'+cycleId,rec=CM[key];if(rec)return rec;if(!token){CM[key]={get error(){return uiText("sin lectura viva")}};return CM[key]}CM[key]={state:'loading'};const p=S.projects.find(x=>x.id===project);const rel=p?.relpath||(p?.parent?projectPath(S.projects,project):project);const g=scopeEpoch;(async()=>{try{const result=await apiCall(token,'cycle_manifest',{path:rel,cycle:cycleId});if(g===scopeEpoch)CM[key]=result}catch(e){if(g!==scopeEpoch)return;CM[key]={error:String(e?.message||e)}}finally{if(g===scopeEpoch)renderSoft()}})();return CM[key]}
// Lector Markdown reutilizable (BLP y MANIFEST): índice, zoom y documento completo.
function mdReaderSection(title,subtitle,body,tools='',mode=''){const toc=[];const re=/<h([1-3]) id="([^"]+)"[^>]*>(.*?)<\/h\1>/g;let m;while((m=re.exec(body))){toc.push({level:Number(m[1]),id:m[2],text:String(m[3]).replace(/<[^>]+>/g,'').replace(/&amp;/g,'&').replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&quot;/g,'"')});}const tocHtml=toc.length?`<details class="md-toc" open><summary class="md-toc-head"><b>${uiText("Índice")}</b><span class="tiny muted">${toc.length} secciones</span></summary><div class="md-toc-body">${toc.map(t=>`<a class="md-toc-item lv${t.level}" href="#${esc(t.id)}" data-toc-id="${esc(t.id)}">${esc(t.text)}</a>`).join('')}</div></details>`:'';return `<section class="panel section md-panel"><div class="sectionhead"><div><h3>${esc(title)}</h3><p class="small muted">${esc(subtitle)}</p></div><div class="row md-tools"><span class="md-mode">${mode}</span><button type="button" class="btn-ghost" data-act="md-toc" aria-pressed="false" ${toc.length?'':'disabled title="Esta vista no tiene secciones" aria-disabled="true"'}>${uiText("Índice")}</button>${tools}<button type="button" class="btn-icon" data-act="md-refresh" aria-label="${uiText("Actualizar contenido Markdown")}" title="${uiText("Volver a leer el documento")}">↻</button><span class="tiny muted md-zoom-label">Zoom 100%</span><button type="button" class="btn-icon" data-act="md-zoom-out" aria-label="${uiText('Reducir zoom')}" title="${uiText('Reducir zoom')}">A−</button><button type="button" class="btn-icon" data-act="md-zoom-reset" aria-label="${uiText('Restablecer zoom')}" title="${uiText('Restablecer zoom')}">A</button><button type="button" class="btn-icon" data-act="md-zoom-in" aria-label="${uiText('Ampliar zoom')}" title="${uiText('Ampliar zoom')}">A+</button></div></div>${UI.mdError?`<div class="notice" role="status">${uiText("No se pudo actualizar:")} ${esc(UI.mdError)} ${uiText("· se conserva la lectura anterior.")}</div>`:''}<div class="md-layout${toc.length?' has-toc toc-collapsed':''}">${tocHtml}<div class="brainview md-reader">${body}</div></div></section>`}
async function refreshMarkdown(){const editEpoch=scopeEpoch;
  const e=entity();if(!e||!token)return;
  const btn=document.querySelector('[data-act="md-refresh"]');
  if(btn){btn.disabled=true;btn.setAttribute('aria-busy','true')}
  UI.mdError='';
  try{
    if(String(e.id)==='knowledge'){
      for(const key of Object.keys(KNOW))delete KNOW[key];
    }else if(String(e.id).startsWith('identity:')){
      const id=e.raw?.id||String(e.id).slice(9);
      const d=await apiCall(token,'identity_contract',{agent_id:id});if(editEpoch!==scopeEpoch)return;
      IDC.set(id,{state:'success',data:d,at:new Date().toISOString()});
      IDR.delete(id);IDV.delete(id);
    }else if(String(e.id).startsWith('cycle:')){
      const project=e.scope?.project||BASE,cycle=e.scope?.cycle||e.raw?.id;
      const p=S.projects.find(x=>x.id===project);const rel=p?.relpath||(p?.parent?p.parent+'/'+project:project);
      const d=await apiCall(token,'cycle_manifest',{path:rel,cycle});if(editEpoch!==scopeEpoch)return;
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
      READ.retry('skill-content:read:'+e.id);
      READ.retry('skill-content:cortex:'+e.id);
      READ.retry('artifact:'+e.id);
    }else if(String(e.id).startsWith('content:')){
      READ.retry('content:read:'+e.id);
      READ.retry('content:cortex:'+e.id);
      READ.retry('artifact:'+e.id);
    }else if(String(e.id)==='issues'){
      const sel=cur().selIssue;
      if(sel)READ.retry('issue:'+JSON.stringify([cur().issueProject||BASE,sel]));
    }else if(String(e.id)==='trace'){
      const sel=cur().traceIssue;
      if(sel)READ.retry('issue:'+JSON.stringify([BASE,sel]));
      const evSel=cur().traceEvent,evRec=evSel&&S.events.find(x=>x.id===evSel);
      if(evRec){const live=EV.get('event:'+evSel);const sr=(live?.state==='success'?live.event?.ses_ref:null)||evRec.ses_ref||'';if(sr)READ.retry('sesctx:'+BASE+'/'+sr);readEvidence('event:'+evSel);}
    }else{
      const data=await loadArtifact(e);if(editEpoch!==scopeEpoch)return;READ.set('artifact:'+e.id,data);
    }
  }catch(err){UI.mdError=String(err?.message||err)}
  finally{
    if(btn&&document.contains(btn)){btn.disabled=false;btn.removeAttribute('aria-busy');btn.textContent='↻'}
    renderSoft();
  }
}
// T-009: blueprint level — indicators.blueprint; cycle disambiguates the id.
function blpIndicators(project,cycleId,bpId){const key=project+'/'+cycleId+'/'+bpId,rec=BI[key];if(rec)return rec;if(!token){BI[key]={get error(){return uiText("sin lectura viva")}};return BI[key]}BI[key]={state:'loading'};const p=S.projects.find(x=>x.id===project);const rel=p?.relpath||(p?.parent?projectPath(S.projects,project):project);const g=scopeEpoch;(async()=>{try{const result=await apiCall(token,'indicators_blueprint',{path:rel,blueprint:bpId,cycle:cycleId});if(g===scopeEpoch)BI[key]=result}catch(e){if(g!==scopeEpoch)return;BI[key]={error:String(e?.message||e)}}finally{if(g===scopeEpoch)renderSoft()}})();return BI[key]}
// T-010: task level — indicators.task; governed T-NNN only (contract T-N.N
// items live in the blueprint's §14 and are served by indicators.blueprint).
function taskIndicators(project,cycleId,taskId){const key=project+'/'+cycleId+'/'+taskId,rec=TI[key];if(rec)return rec;if(!token){TI[key]={get error(){return uiText("sin lectura viva")}};return TI[key]}TI[key]={state:'loading'};const p=S.projects.find(x=>x.id===project);const rel=p?.relpath||(p?.parent?projectPath(S.projects,project):project);const g=scopeEpoch;(async()=>{try{const result=await apiCall(token,'indicators_task',{path:rel,task:taskId,cycle:cycleId});if(g===scopeEpoch)TI[key]=result}catch(e){if(g!==scopeEpoch)return;TI[key]={error:String(e?.message||e)}}finally{if(g===scopeEpoch)renderSoft()}})();return TI[key]}
function projectKnowledge(name){const rec=KB[name];if(rec)return rec;if(!token){KB[name]={get error(){return uiText("sin lectura viva")}};return KB[name]}KB[name]={state:'loading'};let path;try{path=projectPath(S.projects,name)+'/.arqux/brain.cortex'}catch(e){KB[name]={error:String(e?.message||e)};return KB[name]}const g=scopeEpoch;(async()=>{try{const counts={};for(const sigil of ['AXM','KNW','LNG','LIM']){const d=await apiCall(token,'cortex_entry_list',{path,sigil,limit:1});counts[sigil]=Number(d?.total??d?.count??(Array.isArray(d?.entries)?d.entries.length:0))||0}
let other=0;try{const all=await apiCall(token,'cortex_entry_list',{path,limit:1});const total=Number(all?.total??all?.count??0)||0;other=Math.max(0,total-(counts.AXM+counts.KNW+counts.LNG+counts.LIM));}catch{}
if(g!==scopeEpoch)return;KB[name]={state:'success',counts:{...counts,OTHER:other},at:new Date().toISOString()}}catch(e){if(g!==scopeEpoch)return;KB[name]={error:String(e?.message||e)}}finally{if(g===scopeEpoch)renderSoft()}})();return KB[name]}
function blueprintDetail(project,cycle,bp){const key=project+'/'+cycle+'/'+bp,rec=BD[key];if(rec)return rec;if(!token){BD[key]={get error(){return uiText("sin lectura viva")}};return BD[key]}BD[key]={state:'loading'};const g=scopeEpoch;let path;try{path=projectPath(S.projects,project)+'/.arqux'}catch(e){if(g!==scopeEpoch)return;BD[key]={error:String(e?.message||e)};return BD[key]}(async()=>{try{const d=await apiCall(token,'blueprint_read',{path,cycle,bp_id:bp,format:'hcortex'});if(typeof d?.content!=='string')throw Error(uiText("cuerpo del contrato no disponible"));if(g!==scopeEpoch)return;BD[key]={state:'success',data:parseBlueprintDetail(d.content),at:new Date().toISOString()}}catch(e){if(g!==scopeEpoch)return;BD[key]={error:String(e?.message||e)}}finally{if(g===scopeEpoch)renderSoft()}})();return BD[key]}
function openEvidenceEvent(id){const ev=REL_EV.get(id);if(!ev)return;openZoom(ev.id,`<div class="bp-detail"><p><b>${esc(ev.kind||'evento')}</b> · ${esc(ev.task||'—')} · ${esc(ev.agent||'—')}</p><p class="tiny muted">${esc(ev.ts||'')}${ev.ses_ref?' · '+esc(ev.ses_ref):''}</p><p class="brain-text">${esc(ev.payload||'')}</p></div>`,ev.cycle||'',uiText("Evidencia operativa"))}
function openBlueprintItem(kind,id){const e=entity();if(!e||!e.id.startsWith('blp:'))return;const key=`${e.scope.project}/${e.scope.cycle}/${e.raw.id}`,det=BD[key],data=det?.state==='success'?det.data:null;if(!data)return toast(uiText("Cuerpo del contrato aún no disponible"));const list=kind==='task'?data.tasks:data.acs,item=list.find(x=>x.id===id);if(!item)return;const stateTxt=item.done?uiText("Resuelta"):(item.state==='in_progress'?uiText("En curso"):uiText("Pendiente")),notes=item.notes.length?item.notes.map(n=>`<p class="brain-text">${esc(n)}</p>`).join(''):notice(uiText("Sin nota de resolución registrada en el contrato."),true);openZoom(`${id} · ${e.raw.id}`,`<div class="bp-detail"><p class="brain-text">${esc(item.text)}</p><p><span class="brain-badge ${item.done?'ok':'warn'}">${stateTxt}</span></p><h3>${uiText("Resolución")}</h3>${notes}</div>`,`${e.scope.project} / ${e.scope.cycle} · ${kind==='task'?uiText("Tarea del contrato"):uiText("Criterio de aceptación")}`,uiText("Detalle del contrato"))}

function projectStats(ps){
  const numbers=[
    ['all',ps.length,tr('En la selección','Selected')],
    ['blocked',ps.filter(p=>p.blps?.blocked>0).length,tr('Con bloqueo conocido','Known blockers')],
    ['open',ps.filter(p=>p.cycles_open>0).length,tr('Con ciclos abiertos','With open cycles')],
    ['nested',ps.filter(p=>p.nested).length,tr('Anidados','Nested')]
  ]
  return '<section class="grid metrics packing-grid" data-widget="project-stats" data-indicators="summary" data-label="'+tr('Resumen','Summary')+'">'+numbers.map(([key,n,l])=>'<div class="metric" data-widget="'+key+'"><span class="label">'+l+'</span><strong class="num">'+fmt(n)+'</strong></div>').join('')+'</section>'
}
function mountLayout(){
  const root=$('inner'),e=entity(),st=cur()
  for(const node of root.querySelectorAll('.sessions'))node.dataset.widget='sessions'
  const panel=root.querySelector('[role=tabpanel]')||root
  // On dense record, search and document pages the record itself stays intact.
  // Supporting context is its own configurable group, scoped by view.
  if(!panel.querySelector('.metrics,.facts,[data-indicators]')&&st.id!=='compare'&&!sensitive()){
    const project=e?.scope?.project||st.issueProject||(e?.id.startsWith('p:')?e.raw.id:null)
    const p=S.projects.find(x=>x.id===project)
    const c=workspaceCounts()
    const items=[
      ['cycles',tr('Ciclos abiertos','Open cycles'),p?p.cycles_open:c.cycles.value],
      ['blocked',tr('BLP bloqueados','Blocked blueprints'),p?p.blps?.blocked:c.blocked.value],
      ['tasks',tr('Tareas abiertas','Open tasks'),p?p.tasks?.open:c.tasks.value],
      ['issues',tr('Incidencias abiertas','Open issues'),p?p.issues_open:c.issues.value]
    ]
    const key=p?p.name:tr('Espacio · valores conocidos','Workspace · known counts')
    const box=document.createElement('section')
    box.dataset.widget='context';box.dataset.ephemeral='1';box.dataset.label=tr('Contexto','Context');box.className='wb-context'
    box.innerHTML='<h2>'+esc(key)+'</h2><div data-indicators="context">'+items.map(([id,l,n])=>'<div class="metric" data-widget="'+id+'"><span class="label">'+l+'</span><b>'+fmt(n)+'</b></div>').join('')+'</div>'
    panel.append(box)
    if(!panel.querySelector(".panel:not([data-fixed])")||["contract","relations","content","credentials"].includes(st.view))localNavigation(panel,e,project)
  }
  editor.mount(root,st,e)
  if(sensitive())$('customize').hidden=true
}

function localNavigation(panel,e,project){
  const items=[['home',tr('Inicio','Home')],['attention',tr('Revisar bloqueos','Review blockers')],['compare',tr('Comparar proyectos','Compare projects')],['sources',tr('Consultar fuentes','Check sources')]]
  if(project&&E.has(pid(project)))items.unshift([pid(project),tr('Volver al proyecto','Back to project')])
  const wrapper=document.createElement('section')
  wrapper.className='wb-jumps panel'
  wrapper.dataset.widget='shortcuts';wrapper.dataset.ephemeral='1'
  wrapper.innerHTML='<h2>'+tr('Accesos rápidos','Shortcuts')+'</h2><div data-indicators="jumps">'+items.filter(([id])=>id!==e?.id).map(([id,label],i)=>'<button class="btn-secondary" data-widget="'+(id.startsWith('p:')?'parent':id)+'" data-label="'+esc(label)+'" data-go="'+esc(id)+'">'+esc(label)+'</button>').join('')+'</div>'
  panel.append(wrapper)
}

function chromeUI(){
  const w=UI.prefs.workbench
  setLocale(w.locale)
  document.documentElement.lang=locale()
  document.body.dataset.density=w.density
  document.body.dataset.motion=w.motion
  $('language').value=w.locale
  $('density').textContent=tr('Vista compacta','Compact view')
  $('density').setAttribute('aria-pressed',String(w.density==='compact'))
  $('motion').textContent=tr('Reducir movimiento','Reduce motion')
  $('motion').setAttribute('aria-pressed',String(w.motion==='reduce'))
  $('language').setAttribute('aria-label',tr('Idioma','Language'))
  $('tools').textContent=tr('Opciones','Options')
  $('autoref').value=String(w.interval)
  translateShell(document)
  initI18n().then(restoreLocalePref).then(()=>{const l=$('language');if(l)l.value=language()})
  rebuildLanguageOptions()
  ergonomics.locale()
  if(autoMs!==w.interval){autoMs=w.interval;scheduleAuto()}
}
let i18nManifest=null
async function initI18n(){
  if(i18nManifest)return
  try{
    const r=await fetch('i18n/manifest.json')
    i18nManifest=r.ok?await r.json():{locales:[{code:'en',name:'English',bcp47:'en-US'}]}
  }catch{i18nManifest={locales:[{code:'en',name:'English',bcp47:'en-US'}]}}
  if(!i18nManifest.locales.some(l=>l.code==='es'))i18nManifest.locales.unshift({code:'es',name:'Español',bcp47:'es-AR'})
  await loadLocale(preferred)
  rebuildLanguageOptions()
}
/* Persistencia: la elección guardada manda sobre navigator.language. Corre en
 * cada chromeUI — sin flag de "ya restaurado": el primer chromeUI puede correr
 * antes de que installState traiga los prefs del servidor, y un idioma lazy
 * (zz,…) exige importar el pack antes de re-aplicar setLocale. Idempotente:
 * si el idioma activo ya coincide con el guardado, no hace nada. */
async function restoreLocalePref(){
  if(!i18nManifest)return
  const saved=UI.prefs.workbench.locale
  if(!saved||language()===saved)return
  await loadLocale(saved)
  setLocale(saved)
  if(language()===saved){
    document.documentElement.lang=locale()
    translateShell(document)
    rebuildLanguageOptions()
    rebuild();feedback()
  }
}
function rebuildLanguageOptions(){
  const sel=$('language');if(!sel||!i18nManifest)return
  const cur2=UI.prefs.workbench.locale
  sel.innerHTML=i18nManifest.locales.map(l=>'<option value="'+esc(l.code)+'" lang="'+esc(l.bcp47||l.code)+'">'+esc(l.name||l.code)+(l.experimental?' ·exp':'')+'</option>').join('')
  sel.value=[...sel.options].some(o=>o.value===cur2)?cur2:language()
}
function textAction(box,label,fn){
  const b=document.createElement('button')
  b.className='button';b.textContent=label;b.onclick=fn;box.append(b)
}
function feedback(state=saving){
  if(authDenied)return
  saving=state
  const el=$('savebar'),label=$('save-label')
  const msg={
    saving:tr('Guardando…','Saving…'),saved:tr('Guardado local','Saved locally'),
    failed:tr('Cambios sin guardar','Changes not saved'),size:tr('Estado demasiado grande. Cierra pestañas y reintenta.','State too large. Close tabs and retry.'),
    blocked:tr('Preferencias protegidas. No se pudo leer el archivo. Los cambios son temporales.','Preferences unavailable. Changes are temporary.'),
    conflict:tr('Otra ventana modificó los mismos ajustes. Elige qué conservar.','Another window changed the same settings. Choose what to keep.')
  }
  label.textContent=msg[state]||''
  el.replaceChildren()
  if(['failed','size','conflict','blocked'].includes(state))el.append(msg[state])
  if(state==='blocked')textAction(el,tr('Recargar','Reload'),()=>location.reload())
  if(['size','failed'].includes(state))textAction(el,tr('Reintentar','Retry'),()=>store.retry())
  if(state==='conflict'){
    textAction(el,tr('Esta ventana','This window'),()=>store.retry('local'))
    textAction(el,tr('Archivo local','Saved file'),()=>store.retry('remote'))
  }
  if(undo){
    el.append(tr('Distribución aplicada','Layout applied'))
    textAction(el,tr('Deshacer','Undo'),()=>{
      const p=UI.prefs.workbench
      for(const [key,{before,after}] of Object.entries(undo))if(JSON.stringify(p.groups[key])===after){
        if(before)p.groups[key]=before;else delete p.groups[key]
      }
      undo=null;feedback();render()
    })
    textAction(el,tr('Cerrar','Close'),()=>{undo=null;feedback()})
  }
  el.hidden=!el.childNodes.length
}
async function stateRequest(body,etag){
  const headers={'X-Arqux-Token':token}
  const opts={credentials:'same-origin',redirect:'error',cache:'no-store',headers,signal:AbortSignal.timeout(15000)}
  if(body){headers['If-Match']=etag;headers['Content-Type']='application/json';opts.method='PUT';opts.body=JSON.stringify(body)}
  const r=await fetch('/api/portal-state',opts)
  if([401,403].includes(r.status))revokeRead()
  const data=await r.json()
  if(!body&&(!r.ok||!data.ok))throw Error('unavailable')
  return {...data,ok:r.ok&&data.ok===true,status:r.status,etag:r.headers.get('etag')||data.etag}
}
function _persist(){
  if(!ready||editor?.editing()||!store||authDenied||saving==='blocked')return
  const data=projectState(UI),signature=JSON.stringify(data)
  if(signature===dirty)return
  dirty=signature;store.write(data)
}
function installState(s){
  const saved=restore(s,preferred)
  if(!ready||JSON.stringify(saved.tabs.map(t=>t.id))!==JSON.stringify(UI.tabs.map(t=>t.id))||
     JSON.stringify(projectState(UI).tabs)!==JSON.stringify(s.tabs)||s.active!==UI.active){
    Object.assign(UI,saved);UI.preview=null
  }else{const {tabs,...rest}=saved;Object.assign(UI,rest)}
  dirty=JSON.stringify(projectState(UI))
  applyPrefs();chromeUI()
  if(ready){rebuild();renderSoft()}
}
function changeLayout(next,old){
  const w=UI.prefs.workbench
  undo={}
  for(const [k,v] of Object.entries(next.groups)){
    if(JSON.stringify((old||w).groups[k])===JSON.stringify(v))continue
    undo[k]={before:w.groups[k],after:JSON.stringify(v)}
    w.groups[k]=v
  }
  if(!Object.keys(undo).length)undo=null
  feedback();render()
}
function sensitive(){
  return !!(editor?.editing?.()||cur().credForm||cur().credConfirm||cur().identityEdit||cur().idEdit||document.querySelector('#inner textarea:not([readonly]),#inner input[type=password]'))
}
function busy(){
  return document.hidden||composing||editor.editing()||!!UI.dialog||!$('zoomback').hidden||
    !!UI.preview||sensitive()||!!document.activeElement?.matches('input,textarea,[contenteditable=true]')||!!window.getSelection()?.toString()
}
function renderSoft(){
  if(!ready||authDenied)return
  if(busy()){soft=true;return}
  soft=false;render()
}
/* FreshnessIndicator único (§spec.8 D-3): un punto en la topbar comunica
 * vivo|obsoleto|error|leyendo con aria-live y un popover de detalle bajo
 * demanda. Sustituye al banner source-warning, freshness(), provenanceMode(),
 * scopeCtl() por proyecto, #readbar y los notices de «lectura no disponible»
 * — el aviso de «última lectura válida» vive aquí como atributo, no desplaza. */
function renderSource(){
  if(authDenied)return
  const badge=$('sourceBadge'),pop=$('freshPop')
  const dt=S.generated_at?new Date(S.generated_at):null
  const date=ready&&dt?dt.toLocaleString(locale(),{dateStyle:'short',timeStyle:'short'}):''
  const short=ready&&dt?dt.toLocaleTimeString(locale(),{hour:'2-digit',minute:'2-digit'}):''
  const frev=String(S.generated_at||'');FRESH.setRevision(frev);const fsnap=FRESH.snapshot();
  if(pending&&!fsnap.activeRequest)FRESH.beginRequest('render');else if(!pending&&fsnap.activeRequest==='render')FRESH.endRequest('render',{ok:connection!=='error',error:connection==='error'?'error':null,revision:frev});
  const fder=deriveFreshness({...FRESH.snapshot(),pendingChanges:refreshQueued?1:0},{connection,hasToken:!!token,example:!!S._portal?.example});
  const state=fder.state==='live'?'live':fder.state==='reading'?'reading':fder.state==='error'?'error':fder.state==='demo'?'demo':fder.state==='frozen'?'frozen':'stale'
  const meta=freshnessMeta(state,tr)
  badge.innerHTML=`<span class="dot ${meta.cls}" aria-hidden="true"></span><span class="fresh-label">${esc(meta.label)}${short?' · '+esc(short):''}</span>`
  badge.setAttribute('aria-label',tr('Estado de los datos','Data freshness')+' · '+badge.textContent)
  pop?.setAttribute('aria-label',tr('Detalle de la lectura','Reading details'))
  badge.dataset.freshness=state
  badge.dataset.stale=String(state==='stale'||state==='error'||state==='frozen'||refreshQueued)
  badge.title=freshnessDetail([
    tr('Generado','Generated')+' '+date,
    (state==='stale'||state==='error')?tr('Se conserva la última lectura válida.','Showing the previous reading.'):null,
    refreshQueued?tr('Hay cambios por cargar.','Updates available.'):null,
  ]).join(' · ')
  badge.setAttribute('aria-expanded',pop&&!pop.hidden?'true':'false')
  if(pop){
    const savedAction=pop.contains(document.activeElement)?document.activeElement.dataset.act||document.activeElement.dataset.go:null
    const scoped=[...scopedMeta.entries()].map(([n,r])=>`${esc(n)}: ${esc(r.state||'?')}${r.at?' · '+esc(String(r.at).slice(11,16)):''}`).join('<br>')
    pop.innerHTML=`<div class="fresh-detail">
      <p class="between"><b>${esc(meta.label)}</b><span class="pill ${state==='live'?'ok':state==='error'?'bad':'warn'}">${esc(state)}</span></p>
      <p class="tiny muted">${esc(tr('Generado','Generated'))} ${esc(date||'—')} · ${esc(engineMode())} · ${esc(sourceLabel())}</p>
      ${(state==='stale'||state==='error')?`<p class="tiny">${esc(tr('Se conserva la última lectura válida; el contenido no es una lectura actual.','The last valid reading is kept; the content is not current.'))}</p>`:''}
      ${refreshQueued?`<p class="tiny">${esc(tr('Hay cambios por cargar; se aplican al refrescar sin reconstruir la vista.','Updates are pending; they apply in place on refresh.'))}</p>`:''}
      ${sourceError?`<p class="tiny badtext">${esc(sourceError)}</p>`:''}
      ${scoped?`<p class="tiny muted" style="margin-top:6px">${esc(tr('Detalle por proyecto','Per-project detail'))}:<br>${scoped}</p>`:''}
      <div class="row" style="margin-top:10px">
        <button class="btn-ghost" data-act="refresh" ${pending?'disabled':''}>${uiText('↻ Actualizar')}</button>
        <button class="btn-ghost" data-go="sources">${uiText('Ver fuentes')}</button>
      </div>
    </div>`
    if(savedAction&&!pop.hidden){
      const control=[...pop.querySelectorAll('button:enabled')].find(b=>(b.dataset.act||b.dataset.go)===savedAction)
      ;(control||badge).focus({preventScroll:true})
    }
  }
  $('sourceFoot').textContent=tr('Base','Base')+' · '+BASE+' · '+date+' · '+engineMode()+' · UI v0.10.0'
  $('livectl').hidden=!token
  $('refresh').disabled=pending
}
// Toggle del popover de frescura: clic en el indicador abre/cierra; clic fuera
// o una acción dentro (refresh/ver fuentes) lo cierra. No desplaza contenido —
// el popover es un overlay sobre la topbar, altura reservada = 0.
document.addEventListener('click',ev=>{
  const badge=$('sourceBadge'),pop=$('freshPop')
  if(!badge||!pop)return
  if(badge.contains(ev.target)){
    pop.hidden=!pop.hidden
    badge.setAttribute('aria-expanded',String(!pop.hidden))
    return
  }
  if(pop.hidden)return
  if(!pop.contains(ev.target))pop.hidden=true,badge.setAttribute('aria-expanded','false')
  else if(ev.target.closest('[data-go],[data-act]'))pop.hidden=true,badge.setAttribute('aria-expanded','false')
})
function tabLinks(){
  document.querySelectorAll('[role=tablist]').forEach((list,i)=>{
    const items=[...list.querySelectorAll('[role=tab]')]
    if(!items.length)return
    let panel=list.id==='tabs'?$('content'):list.parentElement.querySelector('[role=tabpanel]')
    if(!panel&&list.nextElementSibling){panel=list.nextElementSibling;panel.setAttribute('role','tabpanel')}
    if(!panel)return
    if(!panel.id)panel.id='wb-panel-'+i
    let active=items.find(x=>x.getAttribute('aria-selected')==='true')||items[0]
    for(const [j,x] of items.entries()){
      x.id='wb-tab-'+i+'-'+j
      x.tabIndex=x===active?0:-1
      x.setAttribute('aria-selected',String(x===active))
      x.setAttribute('aria-controls',panel.id)
    }
    panel.setAttribute('aria-labelledby',active.id)
  })
  document.querySelector('.mobilemenu').setAttribute('aria-expanded',String($('sidebar').classList.contains('open')))
}
function markFocus(){
  const el=document.activeElement
  if(!el||!el.closest('#inner,#tabs,#nav'))return
  const query=Object.keys(el.dataset).find(k=>!['tip','unit','widget','label'].includes(k))
  if(!query)return
  const selector='[data-'+query.replace(/[A-Z]/g,c=>'-'+c.toLowerCase())+'="'+CSS.escape(el.dataset[query])+'"]'
  return [selector,[...document.querySelectorAll(selector)].indexOf(el)]
}
function render(back=false){
  if(!ready||authDenied||editor?.editing())return
  const before=markFocus(),row=cur(),same=lastState===row,was=document.activeElement
  const scroll=same&&!back?$('content').scrollTop:back?row.scroll||0:0
  const caret=[was?.selectionStart,was?.selectionEnd]
  lastState=row
  renderBase(back)
  tabLinks()
  ergonomics.sync()
  if(before&&document.activeElement===document.body){
    const target=document.querySelectorAll(before[0])[before[1]]
    if(target)target.focus({preventScroll:true})
    else if(same)focusHeading()
  }
  if(caret[0]!=null&&was.id&&$(was.id)?.setSelectionRange)$(was.id).setSelectionRange(...caret)
  const pane=$('content')
  pane.scrollTop=scroll
  /* Punto de lectura pendiente (scroll-anchor): si el refresco dejó una
   * restauración armada y el elemento ancla reapareció tras el diff, se
   * reubica en su offset original. Si aún no está (skeletons), queda para
   * el próximo render; si el usuario interactuó (rev) o navegó, se suelta. */
  if(scrollRestore){
    if(scrollRestore.id!==row.id||scrollRestore.rev!==navigationRevision)scrollRestore=null
    else{
      const el=resolveAnchor(pane,scrollRestore.path)
      if(el){pane.scrollTop+=el.getBoundingClientRect().top-pane.getBoundingClientRect().top-scrollRestore.dy;scrollRestore=null}
    }
  }
  if(back&&row.anchor){
    const link=[...$('inner').querySelectorAll('[data-go]')].find(x=>x.dataset.go===row.anchor)
    if(link)link.focus({preventScroll:true})
  }
  if(!first)_persist()
  first=false
}
function purge(){
  sessionRootsPromise=null;scopeEpoch++;missingGeneration++
  for(const map of [PUML_CACHE,MISSING,DRILLING,scopedMeta,READ,REL_EV,EV,SESS,RELN,IDV,IDR,IDC])map.clear()
  for(const map of [PI,CI,BI,TI,KB,BD,CM,KNOW])for(const key of Object.keys(map))delete map[key]
  SCOPED=Object.create(null);VIRTUAL=Object.create(null);cancelSearch()
}
function recovery(message){
  const card=document.createElement('main');card.className='recovery'
  const h=document.createElement('h1');h.textContent='ArqUX · 0.10.0'
  const p=document.createElement('p');p.textContent=message
  card.append(h,p)
  textAction(card,tr('Reintentar','Retry'),()=>location.reload())
  document.body.replaceChildren(card);card.querySelector('button').focus()
}
function revokeRead(){
  if(authDenied)return
  authDenied=true;ready=false;token=null;clearInterval(autoTimer);clearTimeout(recheck);clearTimeout(toast.timer)
  store?.close();editor?.clear()
  recovery(tr('Se necesita una nueva autorización. Abre el portal desde ArqUX.','Authorization required. Open the portal from ArqUX.'))
  history.replaceState(null,'',location.pathname)
  purge();E.clear();UI.dialog=UI.preview=null;UI.tabs=[];UI.favorites=[];UI.recent=[]
  S=W=A=null
}
async function checkRevision(){
  if(!ready||!token||document.hidden||pending||polling||authDenied)return
  polling=true
  try{
    const d=await apiCall(token,'rev',{})
    if(authDenied||!d?.rev)return
    observed=d.rev
    if(observed!==REV){
      refreshQueued=true;renderSource()
      if(!recheck&&!busy())refreshLive(true)
    }
  }catch{}finally{polling=false}
}
function scheduleAuto(){
  clearInterval(autoTimer);clearTimeout(recheck);recheck=null;retries=0
  if(autoMs&&token)autoTimer=setInterval(()=>{if(!pending&&!busy()&&!recheck)refreshLive(true)},autoMs)
}
function retryReading(silent){
  if(retries>=4||authDenied)return
  clearTimeout(recheck)
  recheck=setTimeout(()=>{
    recheck=null
    if(!document.hidden&&(!silent||autoMs))refreshLive(silent,true)
  },[2000,5000,10000,15000][retries++])
}
function routeOnBoot(){
  let id=''
  try{id=decodeURIComponent(bootHash.slice(1))}catch{}
  if(bootIssue){
    if(cur().id!=='issues') {tab().stack.splice(tab().pos+1,Infinity,newState('issues'));tab().pos++}
    cur().issueProject=bootIssue.scope;cur().selIssue=bootIssue.id
  }else if(id&&id!==cur().id&&(E.has(id)||id==='projects'||projectFromId(id))){
    const st=newState(id==='projects'?'home':id)
    if(id==='projects')st.view='projects'
    tab().stack.splice(tab().pos+1,Infinity,st);tab().pos++
  }
}
async function refreshLive(silent=false,retry=false){
  if(!token||authDenied||pending)return
  if(!retry){retries=0;clearTimeout(recheck);recheck=null}
  if(ready&&busy()){refreshQueued=true;renderSource();announce(tr('Termina la edición para actualizar','Finish editing before refresh'));return}
  pending=true
  if(ready)renderSource()
  try{
    const data=await readSnapshot(token)
    if(authDenied)return
    const meta=data._portal||{}
    const sameRevision=!!(ready&&REV&&meta.revision&&meta.revision===REV&&!meta.refreshing)
    if(sameRevision&&!retry){
      S={...S,_portal:meta,generated_at:data.generated_at||S.generated_at}
      observed=meta.revision||observed;connection='live';sourceError=''
      lastRead=new Date(S.generated_at).toLocaleTimeString(locale())
      if(ready)renderSource()
      return
    }
    if(ready&&(busy()||meta.refreshing||observed&&meta.revision!==observed&&meta.generation===S._portal?.generation)){
      refreshQueued=true
      if(!busy())retryReading(silent)
      return
    }
    const keepScroll=ready?$('content').scrollTop:0
    const keepWindowX=typeof window!=='undefined'?window.scrollX:0
    const keepWindowY=typeof window!=='undefined'?window.scrollY:0
    /* Ancla de lectura capturada ANTES del re-render (después el DOM ya son
     * skeletons): elemento visible en el viewport + su offset (scroll-anchor). */
    const keepAnchor=ready?captureAnchor($('content')):null
    if(ready)save()
    const initial=!ready
    purge()
    S=data;W=S.workspace;A=S.arqUX;BASE=resolveBase()
    REV=meta.revision||null;observed=REV
    refreshQueued=!!meta.refreshing||!REV
    if(refreshQueued)retryReading(silent)
    connection='live';lastRead=new Date(S.generated_at).toLocaleTimeString(locale());sourceError=''
    rebuild()
    if(initial)routeOnBoot()
    ready=true
    document.querySelector('.app').removeAttribute('inert')
    document.body.classList.remove('starting');$('splash').hidden=true
    if(initial)dirty=JSON.stringify(projectState(UI))
    render(false)
    if(!initial){
      cur().scroll=keepScroll
      const content=$('content');if(content)content.scrollTop=keepScroll
      if(typeof window!=='undefined'&&(window.scrollX!==keepWindowX||window.scrollY!==keepWindowY))window.scrollTo({left:keepWindowX,top:keepWindowY,behavior:'instant'})
      /* El re-render muestra skeletons (purge invalidó READ/cachés): el
       * documento es provisionalmente más corto y keepScroll ya se habrá
       * clampeado. Se ancla la restauración al elemento que ocupaba el
       * viewport y render() la re-aplica en cada renderSoft hasta que
       * reaparezca — el punto de lectura sobrevive a la fase de carga. */
      if(keepAnchor&&keepScroll>0){
        scrollRestore={id:cur().id,rev:navigationRevision,path:keepAnchor.path,dy:keepAnchor.dy}
        /* Si el documento no colapsó (recursos en caché), resuelve ya — no
         * espera al próximo renderSoft. Si faltó, queda pendiente. */
        const el=resolveAnchor(content,keepAnchor.path)
        if(el){content.scrollTop+=el.getBoundingClientRect().top-content.getBoundingClientRect().top-keepAnchor.dy;scrollRestore=null}
      }
      requestAnimationFrame(()=>{if(!busy()){const c=$('content');if(c&&!scrollRestore)c.scrollTop=Math.max(c.scrollTop,keepScroll)}})
    }
    if(initial)dirty=JSON.stringify(projectState(UI))
    if(!authDenied)loadSessionRoots().catch(()=>{})
  }catch(err){
    if(authDenied)return
    if(!ready){recovery(tr('No se pudo validar la primera lectura. Revisa el servicio local.','Unable to verify the first reading. Check the local service.'));return}
    connection='error';refreshQueued=true
    if(!silent){announce(tr('No se pudo actualizar la lectura; se conserva la anterior.','Could not update; showing the previous reading.'))}
  }finally{pending=false;if(ready)renderSource()}
}
import {workspaceControls} from './workspace-controls.mjs'
const ergonomics=workspaceControls(tr)
async function boot(){
  watchAuthorization(revokeRead)
  editor=widgetController({preferences:()=>UI.prefs.workbench,onSave:changeLayout,refresh:()=>render(),speak:announce,onExit:()=>{if(refreshQueued)refreshLive(true)}})
  if(!token){
    try{const r=await fetch('/api/session',{credentials:'same-origin',cache:'no-store',redirect:'error',signal:AbortSignal.timeout(15000)})
      if(r.ok)token=(await r.json()).token}catch{}
  }
  if(!token){revokeRead();return}
  store=storage({read:()=>stateRequest(),write:stateRequest,status:feedback,apply:installState,lang:preferred})
  try{const s=await store.start();if(authDenied)return;installState(s)}
  catch{if(authDenied)return;chromeUI();feedback('blocked')}
  await refreshLive()
  if(ready){scheduleAuto();setInterval(checkRevision,8000)}
}

function toolToggle(open){
  $('tools').setAttribute('aria-expanded',String(open))
  $('toolbox').classList.toggle('expanded',open)
}
function menu(open){
  $('sidebar').classList.toggle('open',open)
  const t=document.querySelector('.mobilemenu')
  t.setAttribute('aria-expanded',String(open))
  if(open)$('sidebar').querySelector('button').focus()
  else t.focus()
}
function customize(k,v){
  if(sensitive()){chromeUI();announce(tr('Termina primero la edición','Finish editing first'));return}
  UI.prefs.workbench[k]=v
  chromeUI()
  if(k==='locale'){rebuild();feedback()}
  render()
}
$('density').onclick=()=>customize('density',UI.prefs.workbench.density==='compact'?'comfortable':'compact')
$('motion').onclick=()=>customize('motion',UI.prefs.workbench.motion==='reduce'?'system':'reduce')
$('language').onchange=async e=>{await loadLocale(e.target.value);customize('locale',e.target.value)}
$('autoref').onchange=e=>customize('interval',Number(e.target.value))
$('tools').onclick=()=>toolToggle(!$('toolbox').classList.contains('expanded'))
document.addEventListener('click',ev=>{
  if(!ready)return
  const b=ev.target.closest('button')
  if(!b)return
  if(!b.closest('#toolbox,#tools'))toolToggle(false)
  const d=b.dataset,st=cur()
  if(d.pickProject){
    st.portfolioId=d.pickProject;render()
    if(innerWidth<760){$('wb-detail').focus();$('wb-detail').scrollIntoView({block:'nearest'})}
    else announce($('wb-selected').textContent)
  }
  if(b.id==='wb-return')$('inner').querySelector('[data-pick-project][aria-pressed=true]')?.focus()
  if(b.id==='wb-limit'){st.portfolioLimit=(st.portfolioLimit||6)>6?6:S.projects.length;render()}
  if(b.id==='wb-table'){st.portfolioMode=st.portfolioMode==='table'?'bars':'table';render()}
  if(d.field){
    st.portfolioMetric=d.field;render()
    let activity=$('inner').querySelector('[data-widget=activity]')
    if(activity?.hidden){
      const tmp=document.createElement('div');tmp.innerHTML=projectActivity(workspaceCounts())
      if(tmp.firstElementChild)activity.replaceWith(tmp.firstElementChild)
    }
    $('wb-field')?.focus()
  }
  if(d.loadAtt){delete PI[d.loadAtt];projectIndicators(d.loadAtt);render()}
  if(d.swap){st.compare=st.compare.slice().reverse();render()}
},true)
document.addEventListener('change',e=>{if(e.target.id==='wb-field'){cur().portfolioMetric=e.target.value;render()}})
document.addEventListener('compositionstart',()=>composing=true)
document.addEventListener('compositionend',ev=>{composing=false;ev.target.dispatchEvent(new Event('input',{bubbles:true}))})
document.addEventListener('keydown',ev=>{
  if(!ready||composing||ev.isComposing){ev.stopImmediatePropagation();return}
  if(document.querySelector('#review-desk[open]'))return
  const stop=()=>{ev.preventDefault();ev.stopImmediatePropagation()}
  const modal=['arrange','zoomback','overlay'].map($).find(n=>!n.hidden)
  if(modal){
    if(ev.key==='Escape'){
      stop()
      if(editor.editing())editor.cancel()
      else if(!$('zoomback').hidden)closeZoom()
      else closeDialog()
    }else if(ev.key==='Tab'){
      const nodes=[...modal.querySelectorAll('button,a[href],input,textarea,select,summary,[tabindex]')].filter(x=>x.tabIndex>=0&&!x.disabled&&x.getClientRects().length)
      const i=nodes.indexOf(document.activeElement)
      stop();nodes[(i+(ev.shiftKey?-1:1)+nodes.length)%nodes.length]?.focus()
    }else if(ev.altKey||(ev.ctrlKey||ev.metaKey)&&ev.key.toLowerCase()==='k')stop()
    return
  }
  if(ev.key==='Escape'){
    if(!$('freshPop').hidden){
      stop();$('freshPop').hidden=true;$('sourceBadge').setAttribute('aria-expanded','false');$('sourceBadge').focus();return
    }
    if($('sidebar').classList.contains('open')){stop();menu(false)}
    else if($('toolbox').classList.contains('expanded')){stop();toolToggle(false);$('tools').focus()}
    else if(UI.preview){stop();const id=UI.preview;UI.preview=null;renderInspector();document.querySelector('[data-preview="'+CSS.escape(id)+'"]')?.focus()}
  }
  const item=ev.target.closest?.('[role=tab]')
  if(item&&['Home','End','ArrowLeft','ArrowRight'].includes(ev.key)){
    stop()
    const nodes=[...item.closest('[role=tablist]').querySelectorAll('[role=tab]')]
    const next=ev.key==='Home'?0:ev.key==='End'?nodes.length-1:(nodes.indexOf(item)+(ev.key==='ArrowLeft'?-1:1)+nodes.length)%nodes.length
    const key=nodes[next].id;nodes[next].click();$(key)?.focus()
  }
},true)
$('content').addEventListener('scroll',()=>{
  if(!ready||editor.editing())return
  const target=cur()
  clearTimeout(scrollTimer)
  scrollTimer=setTimeout(()=>{if(ready&&!editor.editing()&&target===cur()&&target.scroll!==$('content').scrollTop){target.scroll=$('content').scrollTop;_persist()}},400)
},{passive:true})
window.addEventListener('beforeunload',ev=>{if(store?.pending()&&!authDenied){ev.preventDefault();ev.returnValue=''}})
setInterval(()=>{if(ready&&soft&&!busy())renderSoft()},500)
boot()
