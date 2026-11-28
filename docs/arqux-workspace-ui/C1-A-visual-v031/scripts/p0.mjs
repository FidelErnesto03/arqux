import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { launchChrome, newTarget, CDP, sleep } from './cdp.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const demo = spawn(process.execPath, ['scripts/demo.mjs'], { cwd: root, stdio: ['ignore', 'pipe', 'pipe'] });
let demoOutput = '';
const portPromise = new Promise((resolve, reject) => {
  const timer = setTimeout(() => reject(new Error('demo timeout')), 5000);
  demo.stdout.on('data', (chunk) => {
    demoOutput += chunk.toString();
    const match = demoOutput.match(/demo local: http:\/\/127\.0\.0\.1:(\d+)\//);
    if (match) { clearTimeout(timer); resolve(Number(match[1])); }
  });
  demo.stderr.on('data', (chunk) => { demoOutput += chunk.toString(); });
  demo.on('exit', (code) => { if (code !== null) reject(new Error(`demo exited ${code}`)); });
});

const routes = [
  ['inicio', '#/inicio', 'Tu espacio de trabajo'],
  ['proyectos', '#/proyectos', 'Proyectos'],
  ['intervencion', '#/intervencion', 'Mi intervención'],
  ['agentes', '#/agentes', 'Agentes'],
  ['conocimiento', '#/conocimiento', 'Conocimiento'],
  ['trazabilidad', '#/trazabilidad', 'Trazabilidad'],
  ['gobierno', '#/gobierno', 'Gobierno'],
  ['proyecto', '#/e/arq', 'ARQUX'],
  ['ciclo', '#/ciclo/CYCLE-18', 'CYCLE-18'],
  ['blp', '#/blp/BLP-004', 'BLP-004'],
  ['tarea', '#/tarea/CYCLE-02/T-002', 'T-002'],
  ['mapa', '#/inicio~graph', 'Mapa del workspace']
];
const widths = [1440, 1024, 768, 390, 320];

let chrome;
let cdp;
try {
  const port = await portPromise;
  const launched = await launchChrome();
  chrome = launched.chrome;
  const target = await newTarget(launched.port, `http://127.0.0.1:${port}/?theme=light#/inicio`);
  cdp = new CDP(target.webSocketDebuggerUrl);
  await cdp.send('Page.enable');
  await cdp.send('Runtime.enable');
  await cdp.send('Accessibility.enable');
  await sleep(600);

  const responsive = [];
  for (const width of widths) {
    await cdp.send('Emulation.setDeviceMetricsOverride', { width, height: 900, deviceScaleFactor: 1, mobile: false });
    for (const [name, route, expected] of routes) {
      await cdp.send('Page.navigate', { url: `http://127.0.0.1:${port}/?theme=light${route}` });
      await sleep(320);
      const metrics = await cdp.evaluate(`(() => ({
        width: innerWidth,
        scrollWidth: document.documentElement.scrollWidth,
        title: document.querySelector('.intro h1')?.textContent || document.title
      }))()`);
      const ok = metrics.scrollWidth <= metrics.width + 1 && metrics.title.includes(expected);
      responsive.push({ width, name, route, expected, ...metrics, ok });
    }
  }

  const workflows = [];
  async function checkWorkflow(id, route, expected, action) {
    await cdp.send('Page.navigate', { url: `http://127.0.0.1:${port}/?theme=light#/inicio` });
    await sleep(320);
    if (action) {
      const clicked = await cdp.evaluate(action);
      await sleep(420);
      if (clicked === false) {
        workflows.push({ id, route, expected, actual: 'click failed', ok: false });
        return;
      }
    } else if (route) {
      await cdp.send('Page.navigate', { url: `http://127.0.0.1:${port}/?theme=light${route}` });
      await sleep(320);
    }
    const actual = await cdp.evaluate(`(() => ({
      title: document.querySelector('.intro h1')?.textContent || '',
      hash: location.hash,
      hasBody: Boolean(document.querySelector('#inner .metricgrid, #inner .inventory, #inner .graph, #inner .projecttable, #inner .detailbox, #inner .focuscard')),
      hasChrome: Boolean(document.getElementById('crumb')?.children.length) && Boolean(document.getElementById('tabs')?.children.length)
    }))()`);
    const ok = actual.title.includes(expected) && actual.hasBody && actual.hasChrome;
    workflows.push({ id, route: route || actual.hash, expected, actual: actual.title, ok });
  }

  const navGo = (id) => `[...document.querySelectorAll('#nav .navbtn')].find(b => b.dataset.go === '${id}')?.click(); true`;
  await checkWorkflow('WF-01', '#/inicio', 'Tu espacio de trabajo');
  await checkWorkflow('WF-02', null, 'Proyectos', navGo('allProjects'));
  await checkWorkflow('WF-03', null, 'ARQUX', `[...document.querySelectorAll('#nav .navbtn')].find(b => b.dataset.go === 'arq')?.click(); true`);
  await checkWorkflow('WF-04', '#/ciclo/CYCLE-18', 'CYCLE-18');
  await checkWorkflow('WF-05', '#/blp/BLP-004', 'BLP-004');
  await checkWorkflow('WF-06', '#/tarea/CYCLE-02/T-002', 'T-002');
  await checkWorkflow('WF-07', null, 'Mi intervención', navGo('attentionRoot'));
  await checkWorkflow('WF-08', null, 'Conocimiento', navGo('knowledge'));
  await checkWorkflow('WF-09', null, 'Trazabilidad', navGo('trace'));
  await checkWorkflow('WF-10', null, 'Gobierno', navGo('gov'));

  await cdp.send('Page.navigate', { url: `http://127.0.0.1:${port}/?theme=light#/inicio` });
  await sleep(500);
  const latency = await cdp.evaluate(`(async () => {
    const times = [];
    const targets = [...document.querySelectorAll('#inner .item, #inner .metric')].slice(0, 8);
    for (const el of targets) {
      el.click();
      await new Promise((resolve) => requestAnimationFrame(resolve));
      times.push(window.__lastRenderMs || 0);
    }
    document.getElementById('back')?.click();
    times.push(window.__lastRenderMs || 0);
    return times;
  })()`);
  const sorted = [...latency].sort((a, b) => a - b);
  const p95 = sorted[Math.floor(sorted.length * 0.95)] || 0;

  const tree = await cdp.send('Accessibility.getFullAXTree');
  const interactive = (tree.nodes || []).filter((node) => ['button', 'link'].includes(node.role?.value));
  const unnamed = interactive.filter((node) => !(node.name?.value || '').trim());
  const unnamedDetails = unnamed.slice(0, 10).map((node) => ({
    role: node.role?.value || '',
    name: node.name?.value || '',
    description: node.description?.value || ''
  }));
  const domButtons = await cdp.evaluate(`[...document.querySelectorAll('button')].map((button) => ({
    id: button.id,
    label: button.getAttribute('aria-label') || '',
    text: (button.textContent || '').trim(),
    hidden: button.hidden
  }))`);
  const roleButtons = await cdp.evaluate(`[...document.querySelectorAll('[role="button"]')].map((element) => ({
    tag: element.tagName,
    label: element.getAttribute('aria-label') || '',
    text: (element.textContent || '').trim().slice(0, 30),
    cls: element.getAttribute('class') || ''
  }))`);
  const described = [];
  for (const node of unnamed.slice(0, 10)) {
    if (!node.backendDOMNodeId) continue;
    try {
      const info = await cdp.send('DOM.describeNode', { backendNodeId: node.backendDOMNodeId });
      described.push({ nodeName: info.node.nodeName, attributes: info.node.attributes });
    } catch { /* ignore */ }
  }

  const responsiveFailures = responsive.filter((row) => !row.ok);
  const workflowFailures = workflows.filter((row) => !row.ok);
  const latencyOk = p95 <= 100;
  const axOk = unnamed.length === 0;

  const markdown = `# P0 AUDIT — C1-A v0.31

- **Fecha:** ${new Date().toISOString().slice(0, 10)}
- **Método:** Chrome headless + CDP; demo loopback efímero; contraste WCAG aparte.

## Contraste

Ver \`A11Y-CONTRAST.md\`: **PASS** 15/15 pares (4.5:1 normal).

## Responsive

| Viewport | Ruta | innerWidth | scrollWidth | Estado |
|---|---:|---:|---:|---|
${responsive.map((row) => `| ${row.width}px | ${row.name} | ${row.width} | ${row.scrollWidth} | ${row.ok ? 'PASS' : 'FAIL'} |`).join('\n')}

**Fallos:** ${responsiveFailures.length}.

## WF-01..WF-10

| ID | Ruta | Esperado | Actual | Estado |
|---|---|---|---|---|
${workflows.map((row) => `| ${row.id} | ${row.route} | ${row.expected} | ${row.actual} | ${row.ok ? 'PASS' : 'FAIL'} |`).join('\n')}

**Fallos:** ${workflowFailures.length}.

## Interacción

- Muestras: ${latency.map((value) => value.toFixed(1)).join(' · ')} ms.
- p95 render: **${p95.toFixed(1)} ms** (umbral 100 ms).
- Estado: ${latencyOk ? 'PASS' : 'FAIL'}.

## Accesibilidad estructural

- Nodos interactivos AX: ${interactive.length}.
- Botones/enlaces sin nombre accesible: ${unnamed.length}.
- Detalle AX: ${JSON.stringify(unnamedDetails)}.
- Botones DOM: ${JSON.stringify(domButtons)}.
- Role button DOM: ${JSON.stringify(roleButtons.slice(0, 30))}.
- AX sin nombre (DOM): ${JSON.stringify(described)}.
- Estado: ${axOk ? 'PASS' : 'FAIL'}.

## Pendiente manual

- Lector de pantalla real.
- Zoom 200% y reflow 320 (capturas + inspección visual).
- FPS de pan/zoom con hardware real.
- Prueba UX 5+10.
- Auditoría de gates VF/AC-V/AC-FP (ver \`GATE-AUDIT.md\`).
`;
  fs.writeFileSync(path.join(root, 'P0-AUDIT.md'), markdown, 'utf8');
  console.log(`p0 responsive_failures=${responsiveFailures.length} wf_failures=${workflowFailures.length} p95=${p95.toFixed(1)}ms unnamed_ax=${unnamed.length}`);
  if (responsiveFailures.length || workflowFailures.length || !latencyOk || !axOk) process.exitCode = 1;
} finally {
  cdp?.close();
  chrome?.kill('SIGKILL');
  demo.kill('SIGINT');
  setTimeout(() => demo.kill('SIGKILL'), 1000);
}
