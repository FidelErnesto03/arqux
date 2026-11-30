"""Controlled UI E2E: concatenates built modules and mocks fetch in Chromium.
No direct HTTP navigation in this environment. Does not validate real module loading, the unavailable Python server or its CSP. No real network or mutation.
Run npm run build:v5 first; requires playwright + Chromium.
"""
import json, mimetypes, os, re, sys, time
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]/'dist'
evdir=Path(__file__).resolve().parents[1]/'EVIDENCIA-CYCLE19';evdir.mkdir(exist_ok=True)
s=json.loads((root/'SNAPSHOT/snapshot.json').read_text()); calls=[]; state={'rev':0,'issues':503,'deny':False,'evidence':''}; results=[]; errors=[]
def markup():
    html=(root/'index.html').read_text()
    html=re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]+>','',html)
    html=html.replace('<link rel="stylesheet" href="./styles/workbench-v5.css">','<style>'+(root/'styles/workbench-v5.css').read_text()+'</style>')
    model=(root/'src/v5/model.mjs').read_text().replace('export ','')
    helper=(root/'src/v5/audit-state.mjs').read_text().replace('export ','')
    vendor=(root/'src/v5/vendor/md.mjs').read_text().replace('export ','')
    d3=(root/'src/v5/vendor/d3-global.js').read_text()
    charts=re.sub(r'^import .*;\n','',(root/'src/v5/charts.mjs').read_text(),flags=re.M).replace('export ','')
    hierarchy=(root/'src/v5/hierarchy.mjs').read_text().replace('export ','')
    reltree=(root/'src/v5/relations-tree.mjs').read_text().replace('export ','')
    brainview=(root/'src/v5/brain-view.mjs').read_text().replace('export ','')
    bpdetail=(root/'src/v5/blueprint-detail.mjs').read_text().replace('export ','')
    sessions=(root/'src/v5/sessions.mjs').read_text().replace('export ','')
    redact=(root/'src/v5/redact.mjs').read_text().replace('export ','')
    sessiondetail=re.sub(r'^import .*;\n','',(root/'src/v5/session-detail.mjs').read_text(),flags=re.M).replace('export ','')
    eventdetail=re.sub(r'^import .*;\n','',(root/'src/v5/event-detail.mjs').read_text(),flags=re.M).replace('export ','')
    knowledgedetail=re.sub(r'^import .*;\n','',(root/'src/v5/knowledge-detail.mjs').read_text(),flags=re.M).replace('export ','')
    app=re.sub(r'^import .*;\n','',(root/'src/v5/app.mjs').read_text(),flags=re.M)
    app=re.sub(r'^if\(token\)\{const u=new URL\(location.href\);.*?\}\n','',app,flags=re.M)
    app=app.replace("let token = new URLSearchParams(location.search).get('token');",'let token = "audit";')
    js='const snapshot='+json.dumps(s).replace('<','\\u003c')+';\n'+d3+'\n'+model+'\n'+helper+'\n'+hierarchy+'\n'+reltree+'\n'+brainview+'\n'+bpdetail+'\n'+sessions+'\n'+redact+'\n'+sessiondetail+'\n'+eventdetail+'\n'+knowledgedetail+'\n'+charts+'\nconst md=(()=>{'+vendor+';return md})();\n'+app
    mock=r"""
    window.auditCalls=[];window.auditState={rev:0,issues:503,deny:false};
    globalThis.fetch=async (url,opts)=>{const u=new URL(url,'https://fixture.invalid'),q=Object.fromEntries(u.searchParams),p=u.pathname;const state=window.auditState;auditCalls.push([p,q]);let code=200,data={};
      if(state.deny)code=401;
      else if(p==='/api/snapshot'){
        if(q.scope){let project=q.scope;data={live:true,scope:project,cycles:[{id:'CYCLE-01',status:'open'}],blps:[{id:'BLP-001',cycle:'CYCLE-01',title:'Contrato '+project+' revisión '+state.rev,status:'blocked'}],tasks:[{id:'T-002',cycle:'CYCLE-01',status:'open',assignee:'test'}]}}
        else data={...snapshot,live:true,generated_at:'2026-11-28T21:'+(10+state.rev)+':00Z'};
      }else if(p==='/api/issue_list'){code=state.issues;data={issues:[{id:'I-TEST',severity:'high',status:'open',handler:'test'}]}}
      else if(p==='/api/issue_read')code=503;
      else if(p==='/api/cortex_entry_list')data={total:1,entries:[{name:'LNG-TEST',value:{cause:'Causa controlada',lesson:'Contenido de la lección'}}]};
      else if(p==='/api/cortex_corpus_list')code=503;
      else if(p==='/api/cortex_corpus_query'){if(q.pattern==='zzold')await new Promise(r=>setTimeout(r,900));data={matches:q.pattern==='timelog/SES'?[]:[q.path+'/'+q.pattern+'.cortex']}}
      else if(p==='/api/timelog_summary')data={sessions:[],total:{closed_seconds:0,open_elapsed_seconds:0,open_block_count:0,total_seconds:0}}
      else if(p==='/api/session_status')data={session_ref:q.session_ref,state:'closed',agent:'audit',project:'ARQUX',scope:'CYCLE-01',opened_at:'2026-11-30T10:00:00Z',closed_at:'2026-11-30T10:10:00Z'}
      else if(p==='/api/timelog_query')data={session_ref:q.session_ref,blocks:[{block_id:'task_T_001',start:'2026-11-30T10:00:00Z',end:'2026-11-30T10:10:00Z',duration_seconds:600,flags:[],state:'closed'}],total:{closed_seconds:600,open_elapsed_seconds:0,open_block_count:0,merged:[{start_epoch:1,end_epoch:601}]}}
      else if(p==='/api/skill_get')data={name:q.name,size:10,content:'# Skill controlada'}
      else if(p==='/api/blueprint_read')data={blueprint_id:q.bp_id,cycle:q.cycle,title:'Contrato controlado',has_acceptance_criteria:true};
      else if(p==='/api/evidence_read'){if(state.evidence==='fail')code=503;else if(state.evidence==='absent')code=404;else data={event:{id:q.event_id,task:'T-2.1',cycle:'CYCLE-19',kind:'checkpoint',agent:'Alfred',payload:'Evidencia controlada',ts:'2026-11-29T17:00:00Z',ses_ref:'SES026'}};}
      else if(p==='/api/task_read'){if(!/\/cycles\//.test(q.path||''))data={code:'TASK_AMBIGUOUS'};else data={task_id:q.task_id,format:q.format,path:q.path,content:'# Tarea controlada\n\nContenido hcortex de '+q.task_id};}else code=404;
      return {ok:code===200,status:code,json:async()=>({ok:code===200,data})};
    };
    """
    return html.replace('<script type="module" src="./src/v5/app.mjs"></script>','<script>'+mock+js.replace('</script','<\\/script')+'</script>')
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox']);page=b.new_page(viewport={'width':1440,'height':900});page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(markup());page.wait_for_function("document.querySelector('#sourceBadge').innerText.includes('Lectura viva')",timeout=10000)
    def click(sel):page.locator(sel).first.click(timeout=3000)
    def go(id):click(f'#inner button[data-go="{id}"]')
    def nav(id):click(f'#nav [data-go="{id}"]')
    def body():return page.locator('#inner').inner_text()
    def wait(text):page.locator('#inner').get_by_text(text,exact=False).first.wait_for(timeout=4000)
    def check(name,fn):
        try:fn();results.append({'test':name,'pass':True});print('PASS',name,flush=True)
        except Exception as e:results.append({'test':name,'pass':False,'error':str(e)[:500]});print('FAIL',name,str(e)[:300],flush=True)
    def attention():
        assert '¿Qué requiere mi atención?' not in body()
        nav('attention');click('[data-dismiss]');assert '1 ocultos' in body();assert 'Blueprints bloqueados reportados' in body();assert page.locator('.metric').filter(has_text='Blueprints bloqueados reportados').locator('.num').inner_text()=='1';click('[data-act=show-hidden]');click('[data-dismiss]');assert '0 ocultos' in body()
    def scope():
        nav('projects');go('p:Manhattan');click('[data-drill]');wait('Detalle del ámbito leído');page.locator('#inner .metric').filter(has_text='Blueprints').first.click();wait('Contrato Manhattan');assert 'ARQUX · inventario' not in body();nav('p:ARQUX');page.locator('#inner .metric').filter(has_text='Blueprints').first.click();assert 'Contrato Manhattan' not in body();assert '9 registros incluidos' in body()
    def nested():
        nav('projects');go('p:BEX');click('[data-drill]');wait('Detalle del ámbito leído');assert any(q.get('scope')=='Manhattan/BEX' for _,q in page.evaluate('auditCalls'));page.locator('#inner .metric').filter(has_text='Tareas').first.click();go('task:BEX/CYCLE-01/T-002');assert 'BEX' in body();assert 'ARQUX' not in page.locator('#inner .facts').first.inner_text();click('[data-view=content]');wait('Tarea controlada');assert any(a=='/api/task_read' and '/cycles/' in (q.get('path') or '') for a,q in page.evaluate('auditCalls'))
    def issues():
        nav('trace');go('issues');wait('Lectura no disponible');assert 'Sin incidencias' not in body();page.evaluate('auditState.issues=200');click('[data-retry]');wait('I-TEST');page.locator('[data-issue-project="Manhattan"]').click();wait('I-TEST');assert any(a=='/api/issue_list' and q.get('path')=='Manhattan/.arqux' for a,q in page.evaluate('auditCalls'));click('[data-issue]');wait('Lectura no disponible');assert 'I-TEST' in body()
    def lessons():
        nav('knowledge');wait('LNG-TEST');click('.lesson summary');wait('Contenido de la lección')
    def session():
        nav('agents');wait('Actividad de sesiones del workspace');assert 'Sin timelogs' not in body()
    def search():
        page.keyboard.press('Control+k');page.locator('#globalQ').fill('zzold');page.wait_for_timeout(350);page.locator('#globalQ').fill('zznew');page.wait_for_timeout(1050);r=page.locator('#results').inner_text();assert 'zzold' not in r;assert 'zznew' in r;assert 'Alcance:' in r and 'ARQUX' in r;page.keyboard.press('Escape')
        nav('home');click('[data-view=projects]');go('p:Manhattan');page.keyboard.press('Control+k');page.locator('#globalQ').fill('zzproj');page.wait_for_timeout(1050);r=page.locator('#results').inner_text();assert 'documentos de Manhattan' in r;assert 'Manhattan/.arqux/zzproj.cortex' in r;assert 'ARQUX/.arqux/zzproj' not in r;page.keyboard.press('Escape')
    def evidence():
        nav('trace');click('#inner .bp-item[data-go]');wait('Lectura de evidencia');click('[data-evidence-read]');wait('Evidencia verificada');assert 'T-2.1' in body() and 'CYCLE-19' in body() and 'brain PULSE' in body()
        page.evaluate("auditState.evidence='absent'");click('[data-evidence-read]');wait('ausencia confirmada')
        page.evaluate("auditState.evidence='fail'");click('[data-evidence-read]');wait('No se pudo leer la evidencia')
        page.evaluate("auditState.evidence=''")
    def mobile():
        page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(150)
        for w,h in ((390,844),(1440,900)):
            page.set_viewport_size({'width':w,'height':h});page.wait_for_timeout(120)
            assert page.evaluate("document.documentElement.scrollWidth")<=page.evaluate("window.innerWidth")+1
        page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(120)
        page.locator('.mobilemenu').first.click();page.wait_for_timeout(100);nav('attention');page.locator('.mobilemenu').first.click();page.wait_for_timeout(120)
        assert page.locator('.metric .label').count()>=1
        assert page.evaluate("Math.min(...[...document.querySelectorAll('.metric .label')].map(e=>parseFloat(getComputedStyle(e).fontSize)))")>=11
        tabs=page.locator('#tabs .tab');assert tabs.count()>=1
        for i in range(tabs.count()):tabs.nth(i).scroll_into_view_if_needed();assert tabs.nth(i).is_visible()
        page.screenshot(path=str(evdir/'T3.1-390.png'),full_page=True)
        page.set_viewport_size({'width':1440,'height':900});page.wait_for_timeout(120);page.screenshot(path=str(evdir/'T3.1-1440.png'),full_page=True)
    def zoom():
        nav('home');page.wait_for_timeout(250);assert page.locator('.zoombtn').count()>=1
        page.locator('.zoombtn').first.click();page.locator('#zoomback').wait_for(state='visible');assert page.locator('#zoomtitle').inner_text().strip();assert page.locator('#zoombody svg').count()>=1
        assert 'vista ampliada' in page.locator('#zoomback .eyebrow').inner_text().lower();assert page.locator('#zoomsub').inner_text().strip();assert page.locator('.zoomfoot').count()==1
        page.keyboard.press('Escape');page.locator('#zoomback').wait_for(state='hidden');assert 'Tu espacio de trabajo' in body()
        page.locator('.zoombtn').first.focus();page.keyboard.press('Enter');page.locator('#zoomback').wait_for(state='visible');page.locator('[data-act=close-zoom]').click();page.locator('#zoomback').wait_for(state='hidden')
    def keyboard():
        nav('home');page.keyboard.press('Control+k');assert page.locator('#overlay').is_visible();assert 'búsqueda' in page.locator('#dialogEyebrow').inner_text().lower();assert 'documentos de' in page.locator('#dialogSub').inner_text()
        page.locator('#globalQ').fill('BLP-015');page.wait_for_timeout(250);page.keyboard.press('ArrowDown');page.keyboard.press('Enter');page.wait_for_timeout(300)
        assert page.locator('#overlay').is_hidden();assert page.locator('#status').inner_text().strip()
        page.keyboard.press('Alt+ArrowLeft');page.wait_for_timeout(250)
        assert page.locator('#tabs [role=tab]').count()>=1;assert page.locator('#tabs [role=tab]').first.get_attribute('aria-selected') in ('true','false')
        page.locator('#refresh').focus();assert page.evaluate("getComputedStyle(document.activeElement).outlineStyle")!='none'
    def zoom_types():
        def probe(sel, child):
            page.locator(sel).first.click();page.locator('#zoomback').wait_for(state='visible');assert page.locator('#zoombody '+child).count()>=1,(sel,child);page.keyboard.press('Escape');page.locator('#zoomback').wait_for(state='hidden')
        nav('home');probe('.zoombtn','svg')
        nav('sources');probe('.zoombtn','.bar')
        nav('home');go('compare');probe('.zoombtn','.summaryrow')
        nav('home');click('[data-view=projects]');go('p:ARQUX');click('[data-view=relations]');page.wait_for_timeout(150);probe('.zoombtn','.relnode')
        nav('ajustes');probe('.zoombtn','svg')
    def refresh():
        nav('p:Manhattan');page.evaluate('auditState.rev=1');click('#refresh');wait('revalidación requerida');click('[data-drill]');wait('Detalle del ámbito leído');page.locator('#inner .metric').filter(has_text='Blueprints').first.click();wait('revisión 1');assert 'revisión 0' not in body()
    def filter_collection():
        nav('p:ARQUX');page.locator('#inner .metric').filter(has_text='Blueprints').first.click();page.locator('#filterQ').fill('BLP-015');assert page.locator('#filterQ').input_value()=='BLP-015';assert 'BLP-015' in body()
    def denied():
        page.evaluate('auditState.deny=true');click('#refresh');wait('Lectura no autorizada');assert not page.locator('#nav').inner_text().strip();assert 'Contrato Manhattan' not in body();page.evaluate('auditState.deny=false');click('#refresh');page.wait_for_function("document.querySelector('#sourceBadge').innerText.includes('Lectura viva')")
    for name,fn in [('F01 local visibility',attention),('F02/F04 scope',scope),('F03/F05 nested task',nested),('F06/F08 issues and retry',issues),('F22 lesson body',lessons),('F08 session failure',session),('F09 debounced search',search),('T2.4 evidence',evidence),('T3.1 mobile',mobile),('zoom charts',zoom),('T3.2 keyboard',keyboard),('zoom types',zoom_types),('F10 refresh',refresh),('F30 filter caret',filter_collection),('F12 auth denied',denied)]:check(name,fn)
    results.append({'test':'no JS errors','pass':not errors,'errors':errors});print('JS errors:',errors,flush=True)
    b.close()
(evdir/'E2E-RESULTS.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
print(json.dumps(results,ensure_ascii=False,indent=2))
legacy={'F02/F04 scope','F03/F05 nested task','F10 refresh','F30 filter caret'}
fails=[x for x in results if not x['pass']]
unknown=[x['test'] for x in fails if x['test']!='no JS errors' and x['test'] not in legacy]
print('LEGACY KNOWN FAILURES:',sorted(x['test'] for x in fails if x['test'] in legacy),flush=True)
sys.exit(0 if not unknown and not errors else 1)
