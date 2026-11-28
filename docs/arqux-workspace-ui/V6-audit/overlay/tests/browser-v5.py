"""Browser harness with embedded assets and simulated C1B response. No live server.
Run from prototype root: python tests/browser-v5.py (Playwright + Chromium).
Tests presentation and client model, not real HTTP/CSP/server integration.
"""
from pathlib import Path
import copy, json, os, re
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
snapshot=json.loads((root/'SNAPSHOT/snapshot.json').read_text())
live=copy.deepcopy(snapshot)
live.update(live=True,generated_at='2026-11-28T18:00:00Z',cycles=[{'id':'CYCLE-19','status':'open'}],blps=[],tasks=[],blpDetail={},drift=[],events=[])
live['arqUX'].update(cycles=1,cycles_open=1,cycles_closed=0)
live['intervention'].update(blocked_blps=0,human_gates=None)
live['projects'][0].update(cycles=1,cycles_open=1)
html=(root/'workbench.html').read_text()
html=re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]+>','',html)
html=html.replace('<link rel="stylesheet" href="./styles/workbench-v5.css">','<style>'+(root/'styles/workbench-v5.css').read_text()+'</style>')
model=(root/'src/v5/model.mjs').read_text().replace('export ', '')
helper=(root/'src/v5/audit-state.mjs').read_text().replace('export ','')
vendor=(root/'src/v5/vendor/md.mjs').read_text().replace('export ','')
app=(root/'src/v5/app.mjs').read_text();app=re.sub(r'^import .*;\n','',app,flags=re.M)
# Test-only substitution for opaque about:blank origin. Production code is unchanged.
app=re.sub(r'^if\(token\)\{const u=new URL\(location.href\);.*?\}\n','',app,flags=re.M)
def markup(token):
 script='const snapshot='+json.dumps(snapshot).replace('<','\\u003c')+';\n'+model+'\n'+helper+'\nconst md=(()=>{'+vendor+';return md})();\n'+app.replace("const token = new URLSearchParams(location.search).get('token');",'const token='+json.dumps(token)+';')
 mock='globalThis.fetch=async (url,opts)=>({ok:opts.headers["X-Arqux-Token"]==="mock-ok",status:401,json:async()=>({ok:true,data:'+json.dumps(live).replace('<','\\u003c')+'})});\n'
 return html.replace('<script type="module" src="./src/v5/app.mjs"></script>','<script>'+mock+script.replace('</script','<\\/script')+'</script>')
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/usr/bin/chromium'),args=['--no-sandbox'])
 def check(token):
  page=b.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(markup(token));page.locator('#inner h1').wait_for(timeout=3000)
  def go(id):
   page.evaluate('(id)=>{const b=document.createElement("button");b.dataset.go=id;document.body.append(b);b.click();b.remove()}',id)
   assert page.locator('#inner h1').count()==1,id
  if token is None:
   assert 'Datos del paquete empaquetado' in page.locator('#inner').inner_text();go('attention');assert 'BLP-015' in page.locator('#inner').inner_text();print('offline home and blocked entity PASS')
   for id in ['projects','attention','agents','knowledge','trace','governance','sources','compare','p:ARQUX','cycles','blueprints','tasks','cycle:ARQUX/CYCLE-18','blp:ARQUX/CYCLE-15/BLP-015','issues']:go(id)
   go('projects');page.locator('#filterQ').fill('Manhattan');assert page.locator('tbody tr').count()==4
   page.keyboard.press('Control+k');page.locator('#globalQ').fill('T-002');assert page.locator('#results button').count()>=2;page.keyboard.press('ArrowDown');page.keyboard.press('Enter');assert page.locator('#inner h1').inner_text()=='T-002'
   page.locator('[data-new]').first.click();assert page.locator('.tab').count()==2;page.locator('[data-favorite]').first.click();assert page.locator('#nav').get_by_text('T-002',exact=True).count()==1
   go('compare');page.locator('#cmp1').select_option('ENVX');print('15 routes + filter, search, tabs, favorites, compare PASS')
  elif token=='mock-ok':
   page.wait_for_function("document.querySelector('#sourceBadge').innerText.includes('Lectura viva')",timeout=3000);go('cycles');assert 'CYCLE-19' in page.locator('#inner').inner_text();go('attention');assert 'BLP-015' not in page.locator('#inner').inner_text();print('live model replacement PASS')
   for id in ['projects','attention','agents','knowledge','trace','governance','sources','compare','p:ARQUX','cycles','blueprints','tasks','cycle:ARQUX/CYCLE-19']:go(id)
   print('13 live routes PASS')
  else:
   page.wait_for_function("document.querySelector('#sourceBadge').innerText.includes('Lectura no disponible')",timeout=3000);assert 'Autenticación requerida' in page.locator('#inner').inner_text();assert 'BLP-015' not in page.locator('#inner').inner_text();assert not page.locator('#nav').inner_text().strip();print('401 fail closed PASS')
  assert not errors,errors;page.close()
 for token in [None,'mock-ok','bad']:check(token)
 b.close();print('No JavaScript errors PASS')
