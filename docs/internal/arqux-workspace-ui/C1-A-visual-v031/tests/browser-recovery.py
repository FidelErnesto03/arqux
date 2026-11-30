import json, threading, functools, os, shutil
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
snapshot=json.loads((root/'SNAPSHOT/snapshot.json').read_text());snapshot['live']=True
html=(root/'dist/index.html').read_text().replace("connect-src 'none'","connect-src 'self'")
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(root/'dist')));threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('google-chrome') or shutil.which('chromium'),args=['--no-sandbox']);page=b.new_page()
 state={'tabs':[{'id':1,'stack':[{'id':'blp:Manhattan/CYCLE-01/BLP-999','project':'Manhattan','label':'BLP-999','parent':'p:Manhattan','view':'overview','q':'','filter':'all','scroll':0}],'pos':0}],'active':1}
 page.route('**/?token=test',lambda r:r.fulfill(content_type='text/html',body=html))
 page.route('**/api/portal-state',lambda r:r.fulfill(json={'state':state}))
 page.route('**/api/snapshot*',lambda r:r.fulfill(json={'ok':True,'data':snapshot}))
 page.route('**/api/blueprint_read?*',lambda r:r.fulfill(json={'ok':True,'data':{'code':'NOT_FOUND','absence_confirmed':True,'blueprint_id':'BLP-999','cycle':'CYCLE-01','project_scope':'Manhattan'}}))
 page.goto(f'http://127.0.0.1:{server.server_port}/?token=test',wait_until='domcontentloaded');page.locator("#sourceBadge").get_by_text("Lectura viva",exact=False).wait_for(timeout=5000);assert 'blp:Manhattan/CYCLE-01/BLP-999' in page.locator('main').inner_text();page.get_by_role('button',name='Volver al contenedor').click();page.get_by_role('button',name='Atrás').click();page.get_by_role('button',name='Comprobar existencia').click(timeout=5000);page.get_by_text('La fuente confirma que el blueprint no existe en este ciclo',exact=False).wait_for(timeout=5000)
 print('PASS exact scoped confirmed absence')
 page.route('**/api/snapshot*',lambda r:r.fulfill(status=503,json={'error':'test'}));page.get_by_role('button',name='Actualizar').click(timeout=2000);page.wait_for_timeout(500)
 assert page.get_by_text('La fuente confirma que el blueprint no existe en este ciclo',exact=False).count()==0
 print('PASS refresh failure invalidates absence')
 for status in (503,401,403):
  other=b.new_page();other.on('pageerror',lambda e: print('JS ERROR',e))
  other.route('**/?token=test',lambda r:r.fulfill(content_type='text/html',body=html))
  other.route('**/api/portal-state',lambda r:r.fulfill(json={'state':state}))
  def response(route):
   if 'scope=' in route.request.url: route.fulfill(status=status,json={'error':'test'})
   else: route.fulfill(json={'ok':True,'data':snapshot})
  other.route('**/api/snapshot*',response)
  other.goto(f'http://127.0.0.1:{server.server_port}/?token=test',wait_until='domcontentloaded')
  other.locator('#sourceBadge').get_by_text('Lectura viva',exact=False).wait_for(timeout=5000)
  other.get_by_role('button',name='Cargar o reintentar proyecto').click()
  if status==503: other.get_by_text('No se pudo cargar el proyecto. Puedes reintentar.').wait_for(timeout=5000)
  else: other.get_by_text('Autenticación requerida' if status==401 else 'Lectura no autorizada',exact=False).first.wait_for(timeout=5000)
  print('PASS drill failure',status);other.close()
 b.close()
server.shutdown()
