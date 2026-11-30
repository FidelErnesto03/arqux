"""Isolated browser check: a delayed scope response cannot steal navigation."""
import asyncio
import functools
import json
import os
import shutil
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
snapshot = json.loads((ROOT / 'SNAPSHOT/snapshot.json').read_text())
snapshot['live'] = True
html = (ROOT / 'dist/index.html').read_text().replace("connect-src 'none'", "connect-src 'self'")
state = {'tabs': [{'id': 1, 'stack': [{'id': 'blp:Manhattan/CYCLE-01/BLP-999', 'project': 'Manhattan', 'label': 'BLP-999', 'parent': 'p:Manhattan', 'view': 'overview', 'q': '', 'filter': 'all', 'scroll': 0}], 'pos': 0}], 'active': 1}
server = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(SimpleHTTPRequestHandler, directory=str(ROOT / 'dist')))
threading.Thread(target=server.serve_forever, daemon=True).start()

async def main():
    ready, release = asyncio.Event(), asyncio.Event()
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('google-chrome') or shutil.which('chromium'), args=['--no-sandbox'])
        page = await browser.new_page()
        await page.route('**/?token=test', lambda r: r.fulfill(content_type='text/html', body=html))
        await page.route('**/api/portal-state', lambda r: r.fulfill(json={'state': state}))
        async def snapshots(route):
            if 'scope=' not in route.request.url:
                await route.fulfill(json={'ok': True, 'data': snapshot})
                return
            ready.set()
            await release.wait()
            await route.fulfill(json={'ok': True, 'data': {'live': True, 'scope': 'Manhattan', 'project': {'id': 'Manhattan'}, 'cycles': [{'id': 'CYCLE-01'}], 'blps': [{'id': 'BLP-999', 'cycle': 'CYCLE-01'}], 'tasks': []}})
        await page.route('**/api/snapshot*', snapshots)
        await page.goto(f'http://127.0.0.1:{server.server_port}/?token=test', wait_until='domcontentloaded')
        await page.locator('#sourceBadge').get_by_text('Lectura viva', exact=False).wait_for(timeout=5000)
        await page.get_by_role('button', name='Cargar o reintentar proyecto').click()
        await asyncio.wait_for(ready.wait(), 5)
        await page.get_by_role('button', name='Inicio', exact=True).first.click()
        release.set()
        await page.wait_for_timeout(500)
        assert await page.locator('#inner h1').inner_text() == 'Tu espacio de trabajo'
        print('PASS delayed drill cannot steal navigation')
        await browser.close()

try:
    asyncio.run(main())
finally:
    server.shutdown()
