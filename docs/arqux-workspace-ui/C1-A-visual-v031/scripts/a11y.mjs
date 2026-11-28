import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const css = fs.readFileSync(path.join(root, 'styles', 'app.css'), 'utf8');
const app = fs.readFileSync(path.join(root, 'src', 'app.mjs'), 'utf8');
const views = fs.readFileSync(path.join(root, 'src', 'views.mjs'), 'utf8');

const checks = {
  lang_es: /<html[^>]+lang="es"/.test(html),
  title: /<title>[^<]+<\/title>/.test(html),
  skip_link: /class="skip-link"/.test(html),
  aria_live: /aria-live="polite"/.test(html),
  dialog_modal: /aria-modal="true"/.test(html),
  crumb_label: /aria-label="Ruta actual"/.test(html),
  icon_buttons_named: ['Menú', 'Atrás', 'Adelante', 'Buscar', 'Cambiar tema', 'Ayuda', 'Cerrar'].every((label) => html.includes(`aria-label="${label}"`)),
  focus_visible: /:focus-visible/.test(css),
  reduced_motion: /prefers-reduced-motion/.test(css),
  responsive: /@media\(max-width:800px\)/.test(css),
  status_text: /status\.warn/.test(css) && /status\.bad/.test(css) && /esc\(text\)/.test(views),
  pager_disabled: /page === 0 \? 'disabled'/.test(views),
  search_aria: /aria-label="Buscar entidades"/.test(app),
  toast_status: /role="status"/.test(html)
};
const failed = Object.entries(checks).filter(([, value]) => !value).map(([key]) => key);
if (failed.length) {
  console.error(`a11y FAIL: ${failed.join(', ')}`);
  process.exit(1);
}
console.log('a11y PASS', JSON.stringify(checks));
