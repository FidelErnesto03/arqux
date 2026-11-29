import { spawn } from 'node:child_process';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const child = spawn(process.execPath, ['scripts/demo.mjs'], {
  cwd: root,
  stdio: ['ignore', 'pipe', 'pipe']
});

let output = '';
const portPromise = new Promise((resolve, reject) => {
  const timer = setTimeout(() => reject(new Error('demo timeout')), 5000);
  child.stdout.on('data', (chunk) => {
    output += chunk.toString();
    const match = output.match(/demo local: http:\/\/127\.0\.0\.1:(\d+)\//);
    if (match) {
      clearTimeout(timer);
      resolve(Number(match[1]));
    }
  });
  child.stderr.on('data', (chunk) => {
    output += chunk.toString();
  });
  child.on('exit', (code) => {
    if (code !== null) reject(new Error(`demo exited ${code}: ${output}`));
  });
});

function get(port, pathname) {
  return new Promise((resolve, reject) => {
    const request = http.get({ host: '127.0.0.1', port, path: pathname }, (response) => {
      let body = '';
      response.on('data', (chunk) => { body += chunk; });
      response.on('end', () => resolve({
        status: response.statusCode,
        headers: response.headers,
        body
      }));
    });
    request.on('error', reject);
  });
}

try {
  const port = await portPromise;
  const index = await get(port, '/');
  const main = await get(port, '/src/main.mjs');
  const missing = await get(port, '/no-existe');
  const traversal = await get(port, '/%2e%2e/%2e%2e/package.json');

  const checks = {
    index_200: index.status === 200,
    title: index.body.includes('Prototipo offline'),
    csp: String(index.headers['content-security-policy'] || '').includes("default-src 'self'"),
    csp_connect_none: String(index.headers['content-security-policy'] || '').includes("connect-src 'none'"),
    csp_no_unsafe: !/unsafe-inline|unsafe-eval/.test(String(index.headers['content-security-policy'] || '')),
    nosniff: index.headers['x-content-type-options'] === 'nosniff',
    no_referrer: index.headers['referrer-policy'] === 'no-referrer',
    no_store: index.headers['cache-control'] === 'no-store',
    module_200: main.status === 200,
    missing_404: missing.status === 404,
    traversal_404: traversal.status === 404,
    no_owner_lock: !fs.existsSync(path.join(root, 'owner.lock'))
  };

  const failed = Object.entries(checks).filter(([, value]) => !value).map(([key]) => key);
  if (failed.length > 0) {
    console.error('smoke:demo FAIL', failed);
    process.exitCode = 1;
  } else {
    console.log('smoke:demo PASS', JSON.stringify(checks));
  }
} finally {
  child.kill('SIGINT');
  setTimeout(() => child.kill('SIGKILL'), 1000);
}
