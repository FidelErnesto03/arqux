#!/usr/bin/env node
/* Regenera el vendor D3 del workbench (BLP-002). Requiere esbuild devDependency. */
import { build } from 'esbuild';

await build({
  entryPoints: ['bakeoff/d3-entry.js'],
  bundle: true,
  format: 'iife',
  minify: true,
  globalName: 'ArqUXD3',
  footer: { js: 'globalThis.ArqUXD3=ArqUXD3;' },
  outfile: 'src/v5/vendor/d3-global.js'
});
console.log('charts vendor: src/v5/vendor/d3-global.js');
