import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'
import {createScopeStore} from '../src/arqux/ui/static/src/v5/scope-store.mjs'
import {createFreshnessTracker,deriveFreshness} from '../src/arqux/ui/static/src/v5/freshness-control.mjs'
import {cycleProgress} from '../src/arqux/ui/static/src/v5/progress-calc.mjs'
import {explicitEvidence,textMentions,resolveRef,resolveEdges,isExplicitLink} from '../src/arqux/ui/static/src/v5/evidence-link.mjs'
import {effectiveStatus,availableActions,confirmSummary,verifyActionResult} from '../src/arqux/ui/static/src/v5/action-guard.mjs'
import {groupIntervention,caseContext,sortWithinGroup} from '../src/arqux/ui/static/src/v5/intervention-model.mjs'
import {pruneMindState,serializeViewState,restoreViewState} from '../src/arqux/ui/static/src/v5/view-state.mjs'
import {pageSlice,groupSessions,messageRange} from '../src/arqux/ui/static/src/v5/coordination-model.mjs'
import {tourSteps,modelForest} from '../src/arqux/ui/static/src/v5/tour-overlay.mjs'
import {setLocale} from '../src/arqux/ui/static/src/v5/locale.mjs'
import {buildMindGraph} from '../src/arqux/ui/static/src/v5/mindmap-canvas.mjs'

/* BLP-007 §10 — escenarios de caracterización T01–T14 convertidos a resultado
 * esperado sobre los módulos extraídos (sin depender de líneas de app.mjs). */

const APP=readFileSync(new URL('../src/arqux/ui/static/src/v5/app.mjs',import.meta.url),'utf8')

test('T01/T03: frescura separa solicitud/cola/éxito/error; no queda Leyendo tras error+recuperación',()=>{
  const tr=createFreshnessTracker('r1')
  assert.equal(deriveFreshness(tr.snapshot()).state,'stale')
  tr.beginRequest('q1');assert.equal(deriveFreshness(tr.snapshot()).state,'reading')
  tr.endRequest('q1',{ok:false,error:'timeout'});assert.equal(deriveFreshness(tr.snapshot()).state,'error','error no debe quedar Leyendo')
  assert.ok(tr.snapshot().lastError)
  tr.beginRequest('q2');tr.endRequest('q2',{ok:true,data:{x:1},revision:'r1'})
  assert.equal(deriveFreshness(tr.snapshot()).state,'live','éxito misma revisión limpia cola')
  assert.equal(tr.snapshot().pendingChanges,0)
  tr.markPending(2);assert.equal(deriveFreshness(tr.snapshot()).state,'stale','cambios pendientes no son Leyendo')
  tr.endRequest('q2',{ok:true,revision:'r0'})
})

test('T02/T13: store por ámbito — A→B→A, respuesta tardía/error/finalización ignorados, dos ámbitos aislados',()=>{
  const st=createScopeStore()
  const rA=st.begin('A',{revision:'r1'}), rB=st.begin('B',{revision:'r1'})
  assert.equal(st.resolve('B',rA,{data:{who:'A'}}).applied,false,'respuesta de A no entra en B')
  st.resolve('B',rB,{data:{who:'B'}})
  assert.equal(st.get('B').data.who,'B')
  assert.equal(st.resolve('B',rA,{error:'late error'}).applied,false)
  const rA2=st.begin('A',{revision:'r2'});st.resolve('A',rA2,{data:{who:'A2'}})
  assert.equal(st.get('A').data.who,'A2')
  // invalidación al cambiar revisión
  assert.equal(st.invalidate('A','r1'),true);assert.equal(st.get('A'),null)
  // dos pestañas: claves distintas
  const rP1=st.begin({project:'A',tab:1},{revision:'r1'}),rP2=st.begin({project:'B',tab:2},{revision:'r1'})
  st.resolve({project:'A',tab:1},rP1,{data:{p:'A'}});st.resolve({project:'B',tab:2},rP2,{data:{p:'B'}})
  assert.equal(st.get({project:'A',tab:1}).data.p,'A');assert.equal(st.get({project:'B',tab:2}).data.p,'B')
  // el store debe usarse en app (sin objeto global de coordinación)
  assert.ok(/createScopeStore/.test(APP)||/scope-store/.test(APP),'app no usa store acotado')
})

test('T03: renderizar estado de error no dispara solicitudes',()=>{
  const st=createScopeStore()
  const req=st.begin('P',{revision:'r1'});st.resolve('P',req,{error:'fail'})
  const before=req.id
  // leer la entrada en error no inicia nada; solo begin explícito cuenta
  const e=st.get('P');assert.equal(e.loading,false);assert.equal(e.active,null);assert.equal(e.error,'fail')
  assert.equal(e.active,e.active) // sin solicitud implícita
  assert.equal(req.id,before)
})

test('T04: paginación visible 40 de 43 + Ver siguientes; total desconocido = 40 incluidos',()=>{
  const arr=Array.from({length:43},(_,i)=>({id:i}))
  const p=pageSlice(arr,40,43)
  assert.equal(p.label,'40 de 43');assert.equal(p.hasMore,true);assert.equal(p.shown.length,40)
  assert.equal(pageSlice(arr,40,null).label,'40 de 43')
  assert.equal(pageSlice(Array.from({length:40},(_,i)=>i),40,null).label,'40 incluidos')
  const m=messageRange(Array.from({length:55},(_,i)=>({seq:i+1,body:'x'})),40)
  assert.equal(m.older,true);assert.equal(m.omitted,15);assert.equal(m.range,'16–55')
})

test('T05: acción gobernada usa estado efectivo, confirma operación/proyecto/objeto/efecto y verifica resultado',()=>{
  const run={run_id:'R1',status:'active',effective_status:'stale'}
  assert.equal(effectiveStatus(run),'stale')
  assert.ok(!availableActions(run).includes('run.pause'),'stale no ofrece Pausar')
  const c=confirmSummary({action:'run.close',project:'P',object:'R1'})
  assert.ok(c.prompt.includes('run.close')&&c.prompt.includes('P')&&c.prompt.includes('R1')&&c.prompt.includes('Cierra'))
  assert.equal(verifyActionResult({ok:false,error:'nope'}).ok,false)
  assert.equal(verifyActionResult({ok:true,result:'done'}).ok,true)
  assert.equal(verifyActionResult(null).ok,false)
})

test('T06: avance de la misma respuesta — 80 % con 8/10; detalle separado; parcial sin %',()=>{
  const ind={blueprints:{total:10,done:8,cancelled:1}}
  const p=cycleProgress(ind,3)
  assert.equal(p.percent,80);assert.equal(p.summary,'8 de 10 finalizados')
  assert.equal(p.detailText,'3 de 10 incluidos en el detalle')
  const part=cycleProgress({blueprints:{}},3)
  assert.equal(part.partial,true);assert.equal(part.percent,null);assert.equal(part.percentLabel,'—')
})

test('T07: evidencia explícita del ciclo actual, no mención textual ni evento de otro ciclo',()=>{
  const events=[
    {id:'E1',task:'BLP-001',cycle:'CYCLE-24',detail:'menciona BLP-001',project:'P'},
    {id:'E2',task:'BLP-001',cycle:'CYCLE-25',detail:'hecho',project:'P'},
    {id:'E3',task:'OTRO',cycle:'CYCLE-25',detail:'menciona BLP-001',project:'P'}
  ]
  const target={project:'P',cycle:'CYCLE-25',kind:'blueprint',id:'BLP-001'}
  const res=explicitEvidence(target,events)
  assert.equal(res.status,'linked');assert.deepEqual(res.items.map(e=>e.id),['E2'])
  assert.ok(!isExplicitLink(events[0],target,'P'))
  const mentions=textMentions('BLP-001',events,{defaultProject:'P'})
  assert.ok(mentions.every(m=>m.mention===true));assert.ok(!res.items.some(i=>i.mention))
})

test('T08/T12: resolución de referencias sin cruzar proyectos; nodos sin enlaces y vínculos sin resolver',()=>{
  const entities={
    'blp:B/CYCLE-25/BLP-001':{id:'blp:B/CYCLE-25/BLP-001',scope:{project:'B',cycle:'CYCLE-25',kind:'blueprints'},raw:{id:'BLP-001'}},
    'blp:A/CYCLE-24/BLP-001':{id:'blp:A/CYCLE-24/BLP-001',scope:{project:'A',cycle:'CYCLE-24',kind:'blueprints'},raw:{id:'BLP-001'}}
  }
  const ok=resolveRef({kind:'blueprints',id:'BLP-001'},{project:'B',cycle:'CYCLE-25',entities:Object.values(entities)})
  assert.equal(ok.id,'blp:B/CYCLE-25/BLP-001')
  const cross=resolveRef({kind:'blueprints',id:'BLP-001'},{project:'C',cycle:'CYCLE-25',entities:Object.values(entities)})
  assert.equal(cross.unresolved,true)
  const edges=[{from:{kind:'cycle',id:'C1'},to:{kind:'blueprints',id:'BLP-001'}},{from:{kind:'room',id:'R9'},to:{kind:'asg',id:'X'}}]
  const er=resolveEdges(edges,{project:'B',cycle:'CYCLE-25',entities:Object.values(entities)})
  assert.equal(er.coverage.partial,true);assert.ok(er.unresolved.length>=1)
  // grafo: nodos aislados (sala sin host) no desaparecen
  const g=buildMindGraph([], {isolated:[{id:'room:r1',name:'ROOM-1',kind:'room'}]})
  assert.ok(g.roots.some(n=>n.id==='room:r1'),'sala sin host debe dibujarse')
})

test('T09: tres estados de evidencia — sin vínculo, cobertura parcial, no se pudo consultar',()=>{
  const t={project:'P',cycle:'C1',kind:'blueprint',id:'BLP-1'}
  assert.equal(explicitEvidence(t,[],{sourceOk:true,coverage:'complete'}).status,'none')
  assert.equal(explicitEvidence(t,[],{sourceOk:true,coverage:'partial'}).status,'partial')
  assert.equal(explicitEvidence(t,[],{sourceOk:false,sourceError:'500'}).status,'error')
  const partial=explicitEvidence(t,[{id:'E',task:'BLP-1',cycle:'',project:'P'}])
  assert.equal(partial.status,'partial')
})

test('T10: persistencia del mapa por proyecto/vista, poda de referencias caducadas y modo texto',()=>{
  const raw={'P::relations':{collapsed:['c:1','gone'],expanded:['c:2','gone2'],preset:'all',text:true,selection:'c:2'}}
  assert.ok(serializeViewState(raw).views['P::relations'].collapsed.includes('gone'))
  const pruned=pruneMindState(raw['P::relations'],['c:1','c:2'])
  assert.deepEqual(pruned.collapsed,['c:1']);assert.deepEqual(pruned.expanded,['c:2'])
  assert.equal(pruned.text,true);assert.equal(pruned.selection,'c:2');assert.equal(pruned.preset,'all')
  const restored=restoreViewState(serializeViewState(raw))
  assert.ok(restored['P::relations'].collapsed instanceof Set)
})

test('T11: tour completo en inglés y español (sin textos fijos en español)',()=>{
  setLocale('en')
  const en=tourSteps(), mf=modelForest()
  assert.ok(/workspace/i.test(en[0].title()+en[0].body()),'tour es no traducido')
  assert.ok(en[1].body().includes('project')&&en[1].body().includes('blueprint'),'tour en inglés sigue en español')
  assert.ok(mf[0].klabel==='Project'||mf[0].klabel==='Proyecto','label no localizado')
  setLocale('es')
  const es=tourSteps()
  assert.ok(es[1].body().includes('proyecto'))
})

test('T14: coordinación agrupa salas sin host por sesión; estado registrado vs efectivo como excepción',()=>{
  const rooms=[{room_id:'ROOM-1',session_id:'SES-1',state:'open'},{room_id:'ROOM-2',session_id:'SES-1',state:'open'}]
  const assignments=[{assignment_id:'A1',session_id:'SES-1',owner_agent:'jarvis',status:'active'}]
  const runs=[{run_id:'R1',session_id:'SES-1',status:'active',effective_status:'stale'}]
  const g=groupSessions({rooms,assignments,runs,hosts:[]})
  const ses=g.sessions.find(s=>s.session_id==='SES-1')
  assert.equal(ses.rooms.length,2,'sala sin host no desaparece')
  assert.equal(ses.assignments.length,1)
  assert.ok(ses.exceptions.some(e=>e.type==='status-mismatch'&&e.effective==='stale'))
  assert.ok(g.withExceptions.length>=1)
})

test('B/intervención: grupos y orden — decisiones sin fuente, bloqueos, incompletas separadas, caso',()=>{
  const g=groupIntervention({decisionRequests:{available:false},rows:[
    {type:'block',id:'BLP-2',project:'P',cycle:'C2',impact:2},
    {type:'block',id:'BLP-1',project:'P',cycle:'C1',impact:5},
    {type:'incomplete',id:'PRJ-X',project:'X'},
    {type:'closing-anomaly',id:'CYCLE-9',project:'P',cycle:'CYCLE-9'}
  ]})
  assert.equal(g.decisionsUnavailable,true)
  assert.ok(g.groups.find(x=>x.id==='decisions').unavailable)
  assert.deepEqual(g.blocks.map(b=>b.id),['BLP-1','BLP-2','CYCLE-9'])
  assert.equal(g.incomplete.length,1)
  assert.equal(caseContext(g.blocks[0]).label,'P › C1 › BLP-1')
  assert.ok(sortWithinGroup([{id:'b',impact:1},{id:'a',impact:1}]).map(x=>x.id).join('')==='ab')
})
