import test from 'node:test';
import assert from 'node:assert/strict';
import { renderBrainView, SIGIL_META } from '../src/v5/brain-view.mjs';

const artifact = {
  sections: [
    { id: '$1', title: 'IDENTITY', entries: [{ sigil: 'IDN', name: 'governor', value: { project: 'EXPERTA', governor: 'Alfred' } }] },
    { id: '$2', title: 'AXIOMS', entries: [{ sigil: 'AXM', name: 'architect_first', value: { body: 'El usuario es el Arquitecto', status: 'current', severity: 'blocking' } }] },
    { id: '$8', title: 'LESSONS', entries: [
      { sigil: 'LNG', name: 'uno', value: { type: 'process', lesson: 'Lección uno', cause: 'Causa', prevention: 'Prevención' } },
      { sigil: 'LNG', name: 'dos', value: { type: 'security', lesson: 'Lección dos' } }
    ] },
    { id: '$11', title: 'PULSE', entries: Array.from({ length: 5 }, (_, i) => ({ sigil: 'AUD', name: 'E_' + i, value: { event: 'E-' + i, kind: 'checkpoint' } })) }
  ]
};

test('brain view renders sections, counts and semantic cards', () => {
  const html = renderBrainView(artifact);
  assert.match(html, /9 entradas/);
  assert.match(html, /IDENTITY/);
  assert.match(html, /AXIOMS/);
  assert.match(html, /brain-sigil">AXM/);
  assert.match(html, /El usuario es el Arquitecto/);
  assert.match(html, /status: current/);
  assert.match(html, /Lección uno/);
  assert.match(html, /data-brain-jump="\$2"/);
  assert.match(html, /data-brain-filter="LNG"/);
});

test('brain view filters by sigil and searches by content', () => {
  const onlyLng = renderBrainView(artifact, { filter: { LNG: true } });
  assert.match(onlyLng, /Lección uno/);
  assert.doesNotMatch(onlyLng, /El usuario es el Arquitecto/);
  const search = renderBrainView(artifact, { q: 'arquitecto' });
  assert.match(search, /El usuario es el Arquitecto/);
  assert.doesNotMatch(search, /Lección uno/);
  const none = renderBrainView(artifact, { q: 'inexistente-zzz' });
  assert.match(none, /Sin entradas que coincidan/);
});

test('brain view limits long sections and expands on demand', () => {
  const limited = renderBrainView(artifact, { limit: 2 });
  assert.match(limited, /Ver 3 más de PULSE/);
  assert.equal((limited.match(/data-sigil="AUD"/g) || []).length, 2);
  const expanded = renderBrainView(artifact, { limit: 2, expanded: { $11: true } });
  assert.equal((expanded.match(/data-sigil="AUD"/g) || []).length, 5);
  assert.doesNotMatch(expanded, /Ver 3 más de PULSE/);
});

test('brain view escapes hostile content and never injects HTML', () => {
  const hostile = { sections: [{ id: '$1', title: '<img onerror=x>', entries: [{ sigil: 'KNW', name: '<script>alert(1)</script>', value: { content: '<b>x</b>' } }] }] };
  const html = renderBrainView(hostile);
  assert.doesNotMatch(html, /<script>|<img /);
  assert.match(html, /&lt;script&gt;/);
  assert.match(html, /&lt;b&gt;x&lt;\/b&gt;/);
});

test('brain view tolerates missing artifact and declares sigil semantics', () => {
  assert.match(renderBrainView({}), /no devolvió entradas/);
  assert.equal(SIGIL_META.AXM.layer, 'Prefrontal');
  assert.equal(SIGIL_META.LNG.layer, 'Episodic');
  assert.equal(SIGIL_META.KNW.label, 'Conocimiento');
});

test('project brain uses the shared contract viewer with two modes', async () => {
  const fs = await import('node:fs');
  const app = fs.readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');
  const shared = fs.readFileSync(new URL('../src/v5/cortex-contract.mjs', import.meta.url), 'utf8');
  // BLP-005: el brain deja de tener selector propio; usa la barra compartida.
  assert.match(app, /function projectBrainPanel/);
  assert.match(app, /normalizeCortex\(\{sections:r\.data\.sections\|\|\[\]/);
  assert.match(app, /modeToggle\('contract-view-mode',mode\)/);
  assert.match(shared, /aria-label="Vista del contrato"/);
  assert.doesNotMatch(app, /data-brain-mode=/);
  assert.doesNotMatch(app, /\['curated','Curado'\]/);
});

test('refreshing a project detail invalidates its knowledge/indicator caches', async () => {
  const fs = await import('node:fs');
  const app = fs.readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');
  assert.match(app, /function invalidateProjectCaches\(name\)\{delete KB\[name\];delete PI\[name\]/);
  assert.match(app, /async function drill\(name,then\)\{if\(!token\|\|DRILLING\.has\(name\)\)return;invalidateProjectCaches\(name\);/);
});
