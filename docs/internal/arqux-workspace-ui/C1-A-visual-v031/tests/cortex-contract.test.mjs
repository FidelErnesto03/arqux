import test from 'node:test';
import assert from 'node:assert/strict';
import {
  parseGlossary, entryText, entryFields, normalizeCortex, summarize,
  modeToggle, filtersToggle, contractBody, entryCard, glow,
} from '../src/v5/cortex-contract.mjs';

/* ---- Las dos formas reales de lectura (BLP-005 §8.2) ---- */

// identity_contract: metadatos ya aplanados por el servidor.
const IDENTITY = {
  sections: [{
    id: '$2', title: 'AXIOMS',
    entries: [{
      sigil: 'AXM', name: 'architect_first',
      attrs: { name: 'architect_first', body: 'El usuario es "el Arquitecto".', status: 'current' },
      risk: 'H', layer: 'Prefrontal', type: 'attrs', description: 'Non-negotiable principles',
    }],
  }],
};

// cortex.read: value sin metadatos + glosario en el $0 comentado.
const CORTEX = {
  sections: [{
    id: '$2', title: 'NATIVE MEMORY',
    entries: [{ sigil: 'AXM', name: 'memory_format', value: ' While operating under Arqux governance… ' }],
  }],
  raw: [
    '$0',
    '$0:format{cortex:1.0, encoding:UTF-8}',
    'IDN:idn_contract{type:"cuerpo", weight:"B", desc:"Skill identity", open:true}',
    'AXM:axm_contract{type:"cuerpo", weight:"H", desc:"Non-negotiable rule", open:true}',
    '# -- $0: CORTEX SKILL GLOSSARY --',
    '# Sigil | Name | Type | Risk | Cognitive Layer | Description',
    '# IDN   | identity   | attrs      | B | Semantic       | Concept definition',
    '# AXM   | axiom      | attrs      | H | Prefrontal     | Non-negotiable rule',
  ].join('\n'),
};

test('parseGlossary reads both declared contracts and the $0 table', () => {
  const g = parseGlossary(CORTEX.raw);
  assert.equal(g.IDN.type, 'cuerpo');
  assert.equal(g.IDN.desc, 'Skill identity');
  assert.equal(g.AXM.risk, 'H');
  assert.equal(g.AXM.layer, 'Prefrontal');
  assert.equal(g.IDN.desc, 'Skill identity', 'declared contract wins over the table');
});

test('normalizeCortex yields the same shape for both sources', () => {
  const fromIdentity = normalizeCortex(IDENTITY);
  const fromCortex = normalizeCortex(CORTEX);
  for (const norm of [fromIdentity, fromCortex]) {
    assert.equal(norm.length, 1);
    const e = norm[0].entries[0];
    for (const k of ['sigil', 'name', 'value', 'text', 'fields', 'type', 'risk', 'layer', 'desc']) {
      assert.ok(Object.hasOwn(e, k), `missing canonical field ${k}`);
    }
    assert.equal(e.sigil, 'AXM');
    assert.equal(e.risk, 'H');
    assert.equal(e.layer, 'Prefrontal');
  }
  // Cada fuente conserva sus metadatos: no se pisan entre sí.
  assert.equal(fromIdentity[0].entries[0].type, 'attrs', 'identity_contract flattens type');
  assert.equal(fromCortex[0].entries[0].type, 'cuerpo', 'cortex.read resolves type from the $0');
  assert.match(fromIdentity[0].entries[0].text, /el Arquitecto/);
  assert.match(fromCortex[0].entries[0].text, /Arqux governance/);
});

test('entryText accepts string, object and nested shapes', () => {
  assert.equal(entryText('  hola  '), 'hola');
  assert.equal(entryText({ body: 'cuerpo' }), 'cuerpo');
  assert.equal(entryText({ value: { body: 'anidado' } }), 'anidado');
  assert.equal(entryText(null), '');
  assert.equal(entryText({ nada: 1 }), '');
});

test('entryFields keeps only scalars', () => {
  assert.deepEqual(entryFields({ status: 'current', n: 2, ok: true, obj: {} }), { status: 'current', n: 2, ok: true });
  assert.deepEqual(entryFields('texto'), {});
});

test('summarize strips glossary comments and fences', () => {
  const s = summarize('# comentario\n```cortex\n$0\nCuerpo real de la entrada.\n');
  assert.equal(s, 'Cuerpo real de la entrada.');
  assert.ok(summarize('x'.repeat(400), 100).endsWith('…'));
});

test('modeToggle and filtersToggle use the toolbar language', () => {
  const modes = modeToggle('contract-mode', 'cortex');
  assert.match(modes, /data-contract-mode="hcortex"/);
  assert.match(modes, /data-contract-mode="cortex" class="active" aria-pressed="true"/);
  assert.match(filtersToggle(false, 0), /aria-expanded="false"/);
  assert.match(filtersToggle(false, 0), /aria-controls="contractFilters"/);
  assert.match(filtersToggle(true, 2), /Filtros · 2/);
});

test('contractBody owns a hidden filters panel and collapses sections', () => {
  const canon = normalizeCortex(IDENTITY);
  const closed = contractBody({ sections: canon, open: {}, renderEntry: e => entryCard(e, { render: x => x.text }) });
  assert.match(closed.html, /id="contractFilters" hidden/);
  assert.equal(closed.active, 0);
  assert.match(closed.html, /aria-expanded="false"/);

  const filtered = contractBody({ sections: canon, filters: { sigil: 'AXM' }, filtersOpen: true, open: { $2: true }, renderEntry: e => entryCard(e, { render: x => x.text }) });
  assert.match(filtered.html, /id="contractFilters" >/);
  assert.equal(filtered.active, 1);
  assert.match(filtered.html, /aria-expanded="true"/);
  assert.match(filtered.html, /1 visibles \/ 1 declaradas/);
});

test('contractBody declares empty filters as no matches, not absence', () => {
  const out = contractBody({ sections: normalizeCortex(IDENTITY), filters: { sigil: 'LNG' }, renderEntry: () => '' });
  // 「No coincide» es un estado de filtro; 「ausencia de entradas» sería otra afirmación.
  assert.match(out.html, /Ninguna entrada coincide con los filtros actuales; no equivale a ausencia de entradas/);
  assert.equal(out.active, 1);
  assert.match(out.html, /0 visibles \/ 1 declaradas/);
});

test('entryCard renders sigil badge, pills and full body', () => {
  const e = normalizeCortex(IDENTITY)[0].entries[0];
  const html = entryCard(e, { render: x => x.text });
  assert.match(html, /class="sigil-badge">AXM</);
  assert.match(html, /contract-entry-name">architect_first</);
  assert.match(html, /Riesgo Alto/);
  assert.match(html, /Prefrontal/);
  assert.match(html, /el Arquitecto/);
  assert.match(html, /Atributos declarados/);
});

test('pills translate state without inventing it', () => {
  assert.match(glow.pill('current'), /Vigente/);
  assert.equal(glow.pill(''), '');
  assert.match(glow.pill('raro'), /raro/);
});
