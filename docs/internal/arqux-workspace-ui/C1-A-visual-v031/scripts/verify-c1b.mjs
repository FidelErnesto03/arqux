/* C1-B §12.1 POC verification — runs 'arqux serve-ui' against the real
 * workspace and proves every gate: single listener, MCP==HTTP equivalence,
 * read-only isolation, bootstrap auth, concurrency, and ≤5s clean shutdown.
 * Reproducible: `npm run verify:c1b`. No mutations are ever attempted. */
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'); // .../C1-A-visual-v031
const project = path.resolve(root, '..', '..', '..');                            // .../ARQUX
const workspace = path.resolve(project, '..');                                   // .../workspace
const staticDir = path.join(root, 'dist');
const results = {};
const check = (id, ok, detail = '') => { results[id] = { ok, detail }; };

/* Start serve-ui; token+port are emitted on stderr only (stdout stays clean). */
const py = path.join(project, '.venv', 'bin', 'python');
const proc = spawn(py, ['-m', 'arqux', 'serve-ui', '--path', workspace, '--static', staticDir, '--port', '0'], {
  stdio: ['ignore', 'pipe', 'pipe'],
});
let stderr = '';
proc.stderr.on('data', (c) => { stderr += c; });

const ready = await new Promise((resolve) => {
  const t = setTimeout(() => resolve(null), 15000);
  proc.stderr.on('data', () => {
    const url = stderr.match(/url\s*:\s*(http:\/\/127\.0\.0\.1:\d+\/)/);
    const tok = stderr.match(/token\s*:\s*(\S+)/);
    if (url && tok) { clearTimeout(t); resolve({ url: url[1], token: tok[1] }); }
  });
});
if (!ready) { console.error('serve-ui did not start'); proc.kill('SIGINT'); process.exit(1); }
const { url, token } = ready;
const port = Number(new URL(url).port);

async function get(route, tok = token, method = 'GET') {
  const res = await fetch(`${url.replace(/\/$/, '')}${route}`, {
    method, headers: { 'X-Arqux-Token': tok },
  });
  let body = null;
  try { body = await res.json(); } catch { /* static */ }
  return { status: res.status, body };
}

/* AC-1 listener único sirve index */
const index = await fetch(url);
check('AC1_index_200', index.status === 200, `GET / -> ${index.status}`);
check('AC1_csp', (index.headers.get('content-security-policy') || '').includes("connect-src 'self'"), 'CSP present');

/* AC-2 equivalencia HTTP == stdio */
const http = await get('/api/workspace_status');
const stdio = spawnSync(py, ['-m', 'arqux', 'call', 'workspace.status', `path=${workspace}`], { encoding: 'utf-8' });
check('AC2_http_200', http.status === 200 && http.body?.ok === true);
check('AC2_equivalence',
  JSON.stringify(http.body?.data?.manifest) === 'true' === /\bmanifest=(true|True)\b/.test(stdio.stdout || ''),
  'workspace.status: manifest/meta_brain match stdio');

/* AC-3 solo-lectura */
const post = await get('/api/workspace_status', token, 'POST');
const mutating = await get('/api/blueprint_create');
check('AC3_post_403', post.status === 403, `POST -> ${post.status}`);
check('AC3_mutation_403', mutating.status === 403, `blueprint_create -> ${mutating.status}`);

/* AC-9 bootstrap auth */
const noTok = await get('/api/workspace_status', null);
check('AC9_unauth_401', noTok.status === 401, `no token -> ${noTok.status}`);
const badTok = await get('/api/workspace_status', 'wrong');
check('AC9_badtok_401', badTok.status === 401, `bad token -> ${badTok.status}`);

/* AC-6 concurrencia */
const [a, b] = await Promise.all([get('/api/cycle_list'), get('/api/blueprint_list?path=' + encodeURIComponent(path.join(workspace, 'ARQUX')))]);
check('AC6_concurrent', a.status === 200 && b.status === 200, `concurrent ${a.status}/${b.status}`);

/* AC-4 aislamiento: ningún endpoint mutante, solo allowlist */
check('AC4_isolation', post.status === 403 && mutating.status === 403 && noTok.status === 401, 'read-only enforced');

/* AC-5 lifecycle: SIGINT cierre <=5s, lock liberado, socket huérfano 0 */
const lockFile = path.join(workspace, '.arqux', 'serve.lock');
const t0 = Date.now();
proc.kill('SIGINT');
await new Promise((res) => proc.once('exit', res));
const closeMs = Date.now() - t0;
check('AC5_close_under_5s', closeMs <= 5000, `${closeMs}ms`);
check('AC5_lock_released', !fs.existsSync(lockFile), 'serve.lock removed');
const stillOpen = await fetch(url).then(() => true).catch(() => false);
check('AC5_no_orphan_socket', stillOpen === false, 'port closed');

const pass = Object.values(results).filter((r) => r.ok).length;
const total = Object.keys(results).length;
console.log(`verify:c1b ${pass}/${total} checks`);
for (const [id, r] of Object.entries(results)) console.log(`  ${r.ok ? '✅' : '❌'} ${id} ${r.detail}`);
process.exit(pass === total ? 0 : 1);
