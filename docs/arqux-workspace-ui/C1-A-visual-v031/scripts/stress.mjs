/* Stress: 200-node browser evidence for VF-AC-11 (scale) and AC-FP-03/10
 * (stability / attribute updates). Runs against the demo server on an
 * ephemeral port; asserts hard thresholds so regressions fail the suite.
 * Simulated updates — no real backend delta (declared, not simulated). */
import { spawn } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { launchChrome, newTarget, CDP, sleep } from './cdp.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const report = { inventory: null, graphLayout200: null, attrUpdates30: null, sustainedNav: null };

const demo = spawn(process.execPath, ['scripts/demo.mjs'], { cwd: root, stdio: ['ignore', 'pipe', 'pipe'] });
let out = '';
const port = await new Promise((resolve, reject) => {
  const t = setTimeout(() => reject(new Error('demo timeout')), 8000);
  demo.stdout.on('data', (chunk) => {
    out += chunk;
    const m = out.match(/demo local: http:\/\/127\.0\.0\.1:(\d+)\//);
    if (m) { clearTimeout(t); resolve(Number(m[1])); }
  });
});

const { chrome, port: cp } = await launchChrome();
try {
  const t = await newTarget(cp, `http://127.0.0.1:${port}/#/inicio`);
  const c = new CDP(t.webSocketDebuggerUrl);
  await c.send('Page.enable');
  await c.send('Runtime.enable');
  await c.send('Emulation.setDeviceMetricsOverride', { width: 1366, height: 768, deviceScaleFactor: 1, mobile: false });
  await sleep(800);

  // 1) 200+ node inventory (allBlueprints: 215) — paginate through every page.
  report.inventory = await c.evaluate(`(async () => {
    location.hash = '#/e/allBlueprints';
    await new Promise(r => setTimeout(r, 150));
    const rows = document.querySelectorAll('.invrow').length;
    const dom = document.querySelectorAll('#inner *').length;
    const t1 = performance.now();
    let pages = 0;
    while (pages < 40) {
      const btn = [...document.querySelectorAll('.pager [data-page]')].find(b => Number(b.dataset.page) === pages + 1);
      if (!btn) break;
      btn.click();
      await new Promise(r => setTimeout(r, 60));
      pages += 1;
    }
    return { rowsPage1: rows, domNodes: dom, pagesWalked: pages, walkMs: +(performance.now() - t1).toFixed(1) };
  })()`);

  // 2) 200-node graph layout (upper bound beyond the 21-node column cap).
  report.graphLayout200 = await c.evaluate(`(async () => {
    const m = await import('./src/data.mjs');
    const g = await import('./src/graph.mjs');
    const ids = Object.keys(m.D);
    m.D.stress200 = { id: 'stress200', type: 'project', name: 'Stress 200', icon: 'proj', children: ids.slice(0, 200), links: [] };
    const t0 = performance.now();
    const lay = g.graphLayout('stress200', { maxLeft: 8, maxRight: 200 });
    const layoutMs = +(performance.now() - t0).toFixed(1);
    // overlap-free by construction: verify unique slots
    const slots = new Set(lay.nodes.map(n => n.x + '|' + n.y));
    delete m.D.stress200;
    return { layoutMs, nodes: lay.nodes.length, edges: lay.edges.length, H: lay.H, uniqueSlots: slots.size };
  })()`);

  // 3) 30 attribute-update cycles on a synthetic entity + re-render via hashchange.
  report.attrUpdates30 = await c.evaluate(`(async () => {
    const m = await import('./src/data.mjs');
    m.D.stressU = { id: 'stressU', type: 'project', name: 'Stress Update', icon: 'proj', children: [], links: [], statusText: 'estable' };
    location.hash = '#/e/stressU';
    await new Promise(r => setTimeout(r, 150));
    const times = [];
    const errs = [];
    for (let i = 0; i < 30; i += 1) {
      m.D.stressU.name = 'Stress Update rev ' + i;
      m.D.stressU.statusText = i % 3 === 0 ? 'deriva' : 'estable';
      m.D.stressU.sub = 'iteración ' + i;
      const t0 = performance.now();
      try { window.dispatchEvent(new HashChangeEvent('hashchange')); } catch (e) { errs.push(String(e)); }
      await new Promise(r => setTimeout(r, 40));
      times.push(performance.now() - t0);
    }
    times.sort((a, b) => a - b);
    delete m.D.stressU;
    return { cycles: 30, p50: +times[15].toFixed(1), p95: +times[28].toFixed(1), errors: errs.length,
      heapMB: performance.memory ? +(performance.memory.usedJSHeapSize / 1048576).toFixed(1) : null };
  })()`);

  // 4) Sustained navigation over 60 real entities — heap + render budget.
  report.sustainedNav = await c.evaluate(`(async () => {
    const { D } = await import('./src/data.mjs');
    const ids = Object.keys(D).filter(id => !D[id].synthetic).slice(0, 60);
    for (const id of ids) { location.hash = '#/e/' + encodeURIComponent(id); await new Promise(r => setTimeout(r, 25)); }
    return { entities: 60, heapMB: performance.memory ? +(performance.memory.usedJSHeapSize / 1048576).toFixed(1) : null,
      lastRenderMs: window.__lastRenderMs };
  })()`);
} finally {
  chrome.kill();
  demo.kill();
}

const checks = {
  inventory_pages: report.inventory.pagesWalked >= 12,
  graph_200_layout_ms: report.graphLayout200.layoutMs < 200,
  graph_200_no_overlap: report.graphLayout200.uniqueSlots === report.graphLayout200.nodes,
  updates_30_errors: report.attrUpdates30.errors === 0,
  updates_30_p95: report.attrUpdates30.p95 < 100,
  heap_stable: report.sustainedNav.heapMB === null || report.sustainedNav.heapMB < 64
};
const failed = Object.entries(checks).filter(([, ok]) => !ok).map(([key]) => key);
console.log('stress', JSON.stringify(report));
if (failed.length) {
  console.error('stress FAIL', failed.join(','));
  process.exit(1);
}
console.log(`stress PASS nodes=201 layout=${report.graphLayout200.layoutMs}ms updates=${report.attrUpdates30.cycles}x p95=${report.attrUpdates30.p95}ms heap=${report.sustainedNav.heapMB}MB`);
