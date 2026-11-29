import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

function rgb(hex) {
  const clean = hex.replace('#', '');
  return [0, 2, 4].map((offset) => parseInt(clean.slice(offset, offset + 2), 16) / 255);
}
function luminance(hex) {
  return rgb(hex).map((value) => (value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4))
    .reduce((sum, value, index) => sum + value * [0.2126, 0.7152, 0.0722][index], 0);
}
function contrast(a, b) {
  const la = luminance(a);
  const lb = luminance(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

/* Palette from ArqUX_UX_Prototype_v4 (normative): styles/app.css tokens. */
const pairs = [
  ['light', 'ink/bg', '#152a32', '#f6f7f4', 4.5],
  ['light', 'ink/panel', '#152a32', '#ffffff', 4.5],
  ['light', 'muted/panel', '#5f6b71', '#ffffff', 4.5],
  ['light', 'muted/bg', '#5f6b71', '#f6f7f4', 4.5],
  ['light', 'green/panel', '#167a55', '#ffffff', 4.5],
  ['light', 'green/mint (nav activo)', '#167a55', '#e5f2eb', 4.5],
  ['light', 'amber/warn', '#98600d', '#fff4de', 4.5],
  ['light', 'amber/panel', '#98600d', '#ffffff', 4.5],
  ['light', 'red/bad', '#a83c42', '#fae9e9', 4.5],
  ['light', 'red/panel', '#a83c42', '#ffffff', 4.5],
  ['light', 'white/primary', '#ffffff', '#167a55', 4.5],
  ['light', 'muted/rail', '#5f6b71', '#f0f3ef', 4.5],
  ['light', 'amber/rail (count)', '#98600d', '#f0f3ef', 4.5],
  ['light', 'muted/soft', '#5f6b71', '#eef2ee', 4.5],
  ['light', 'green/soft (hover)', '#167a55', '#eef2ee', 4.5],
  ['light', 'root node text', '#ffffff', '#183d35', 4.5],
  ['light', 'root node small', '#aadcc6', '#183d35', 4.5],
  ['light', 'eyebrow amber/card', '#98600d', '#ffffff', 4.5],
  ['dark', 'ink/bg', '#f0f3f0', '#101f2c', 4.5],
  ['dark', 'ink/panel', '#f0f3f0', '#192b38', 4.5],
  ['dark', 'muted/panel', '#aebdc4', '#192b38', 4.5],
  ['dark', 'muted/bg', '#aebdc4', '#101f2c', 4.5],
  ['dark', 'green/panel', '#61d9a9', '#192b38', 4.5],
  ['dark', 'green/mint (nav activo)', '#61d9a9', '#21463d', 4.5],
  ['dark', 'amber/warn', '#ffbf70', '#493b26', 4.5],
  ['dark', 'amber/panel', '#ffbf70', '#192b38', 4.5],
  ['dark', 'red/bad', '#ff9ca0', '#462f39', 4.5],
  ['dark', 'red/panel', '#ff9ca0', '#192b38', 4.5],
  ['dark', 'white/primary', '#ffffff', '#167a55', 4.5],
  ['dark', 'muted/rail', '#aebdc4', '#142530', 4.5],
  ['dark', 'muted/soft', '#aebdc4', '#223744', 4.5],
  ['dark', 'root node text', '#ffffff', '#183d35', 4.5],
  ['dark', 'eyebrow amber/panel', '#ffbf70', '#192b38', 4.5]
];

const rows = pairs.map(([theme, name, fg, bg, min]) => {
  const ratio = contrast(fg, bg);
  return { theme, name, fg, bg, ratio: Number(ratio.toFixed(2)), min, pass: ratio >= min };
});
const failed = rows.filter((row) => !row.pass);
const markdown = `# A11Y CONTRAST — C1-A v0.31

- **Fecha:** ${new Date().toISOString().slice(0, 10)}
- **Método:** WCAG 2.x contrast ratio sobre los tokens de la paleta normativa (prototipo UX v4, \`styles/app.css\`); 4.5:1 para texto normal (1.4.3).
- **Resultado:** ${failed.length ? `${failed.length} fallos` : 'PASS'}.

| Tema | Par | Ratio | Mínimo | Estado |
|---|---|---:|---:|---|
${rows.map((row) => `| ${row.theme} | ${row.name} (${row.fg} / ${row.bg}) | ${row.ratio} | ${row.min} | ${row.pass ? 'PASS' : 'FAIL'} |`).join('\n')}

## Lectura

Los ratios se calculan sobre los tokens de \`styles/app.css\`. Un cambio de paleta requiere volver a ejecutar \`npm run a11y:contrast\`. La verificación con lector de pantalla y zoom 200% sigue siendo manual.
`;
fs.writeFileSync(path.join(root, 'A11Y-CONTRAST.md'), markdown, 'utf8');
console.log(`a11y:contrast ${failed.length ? 'FAIL' : 'PASS'} pairs=${rows.length} failures=${failed.length}`);
if (failed.length) process.exitCode = 1;
