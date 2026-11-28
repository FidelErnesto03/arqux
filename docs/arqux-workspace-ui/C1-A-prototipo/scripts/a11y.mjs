import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const css = fs.readFileSync(path.join(root, 'styles', 'app.css'), 'utf8');
const svg = fs.readFileSync(path.join(root, 'src', 'renderers', 'svg-renderer.mjs'), 'utf8');
const list = fs.readFileSync(path.join(root, 'src', 'a11y', 'list-view.mjs'), 'utf8');

const checks = {
  lang_es: /<html[^>]+lang="es"/.test(html),
  title: /<title>[^<]+<\/title>/.test(html),
  skip_link: /class="skip-link"/.test(html),
  aria_live: /aria-live="polite"/.test(html),
  list_table: /id="workspace-list"/.test(html) && /<caption>/.test(html) && /scope="col"/.test(html),
  focus_visible: /:focus-visible/.test(css),
  reduced_motion: /prefers-reduced-motion/.test(css),
  svg_keyboard: /tabindex:\s*'0'/.test(svg) && /role:\s*'button'/.test(svg) && /aria-label/.test(svg),
  list_alternative: /buildListRows/.test(list) && /textContent/.test(list)
};

const failed = Object.entries(checks).filter(([, value]) => !value).map(([key]) => key);
if (failed.length > 0) {
  console.error(`a11y FAIL: ${failed.join(', ')}`);
  process.exit(1);
}

console.log('a11y PASS', JSON.stringify(checks));
