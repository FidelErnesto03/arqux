import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app = readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');
const detail = readFileSync(new URL('../src/v5/knowledge-detail.mjs', import.meta.url), 'utf8');
const shared = readFileSync(new URL('../src/v5/cortex-contract.mjs', import.meta.url), 'utf8');

test('knowledge is a governed learning circuit, not a flat library', () => {
  assert.match(app, /function knowledgeCircuit\(/);
  assert.match(app, /Captura/);
  assert.match(app, /Consolidación KNW/);
  assert.match(app, /Aplicación declarada/);
  assert.match(app, /no forman un embudo 1:1/);
});

test('candidates are read-only and never apply elevation', () => {
  assert.match(app, /function knowledgeCandidates\(/);
  assert.match(app, /apiCall\(token,'cortex_learn'/);
  assert.match(app, /Sin botón de aplicar/);
  assert.doesNotMatch(app, /data-knowapply|cortex_learn_elevate/);
});

test('knowledge explorer separates list and detail with filters', () => {
  assert.match(app, /function knowledgeExplorer\(/);
  assert.match(app, /function knowDetail\(/);
  assert.match(app, /data-knowsel=/);
  assert.match(app, /data-knowfilter=/);
  assert.match(app, /data-knowmore=/);
  assert.match(app, /evidence_ref/);
  assert.match(app, /source_lesson/);
});

test('knowledge capabilities reuse skill and loop fiches', () => {
  assert.match(app, /function knowledgeCapabilities\(/);
  assert.match(app, /data-knowcap=/);
  assert.match(app, /renderSkillFicha/);
  assert.match(app, /renderLoopFicha/);
});

test('master-detail exposes a human title and explicit selection', () => {
  assert.match(app, /function knowTitle\(/);
  assert.match(app, /aria-current=/);
  assert.match(app, /Nombre canónico/);
  assert.match(app, /hideHeader:true,detail:true/);
  assert.match(detail, /k-detail-fields/);
});

test('knowledge auth is not cached before the ambient bootstrap', () => {
  assert.match(app, /function knowLoad\(key,load\)\{[\s\S]*?if\(!token\)return \{state:'auth'\};[\s\S]*?if\(KNOW\[key\]\)/);
  assert.match(app, /skills\.state==='auth'\|\|loops\.state==='auth'/);
});

test('entry detail uses the markdown reader and capabilities expose two modes', () => {
  assert.match(app, /mdReaderSection\('Detalle de la entrada'/);
  assert.match(app, /modeToggle\('contract-mode',mode\)/);
  assert.match(app, /Proyectando el contrato HCORTEX/);
  assert.match(app, /cortex_read',\{path:rec\.data\.path,mode:'cortex'\}/);
  assert.match(app, /function skillProjection/);
  assert.match(shared, /export function entryCard/);
  assert.match(shared, /class="contract-entry"/);
  assert.match(shared, /contract-section-toggle/);
  assert.match(shared, /data-contract-filter/);
  assert.match(app, /Fuente original CORTEX/);
  assert.match(app, /function skillReadable/);
  assert.match(app, /md\(skillReadable/);
  assert.doesNotMatch(app, /function skillCurated/);
  assert.doesNotMatch(app, /function skillIdentity/);
  // BLP-005: «Curado» deja de existir como vista en toda la app.
  assert.equal((app.match(/\['curado','Curado'\]/g) || []).length, 0);
});

test('capabilities mode control lives in the content toolbar, not an external bar', () => {
  assert.match(app, /function mdReaderSection\(title,subtitle,body,tools='',mode=''\)/);
  assert.match(app, /class="row md-tools"/);
  assert.match(app, /class="md-mode"/);
  assert.match(shared, /aria-label="Vista del contrato"/);
  assert.match(app, /mode=cur\(\)\.knowledgeCapMode==='cortex'\?'cortex':'hcortex'/);
  assert.doesNotMatch(app, /aria-label="Modo de capacidad"/);
  // Both views render inside the same reader, so the toolbar survives the switch.
  const html = app.slice(app.indexOf('function knowledgeCapabilities'), app.indexOf('function knowledge('));
  assert.doesNotMatch(html, /panel\('CORTEX · fuente original'/);
  assert.equal((html.match(/mdReaderSection\(/g) || []).length, 6);
});

test('projection toolbar owns the filters panel, with no duplicate label', () => {
  assert.match(app, /function skillProjection\(name,res,content,tools=''\)/);
  assert.match(app, /normalizeCortex\(\{sections:plan,raw:content\}\)/);
  assert.match(app, /filtersToggle\(filtersOpen,body\.active\)/);
  assert.match(shared, /aria-controls="contractFilters"/);
  assert.match(shared, /id="contractFilters" \$\{filtersOpen \? '' : 'hidden'\}/);
  // Closed by default: only an explicit `true` opens the panel.
  assert.match(app, /contractFiltersOpen===true/);
  assert.match(app, /case'contract-filters-toggle':\{const p=document\.getElementById\('contractFilters'\)/);
  // The toolbar button already says "Filtros"; the panel must not repeat the label.
  assert.doesNotMatch(app, /contract-filters-fold/);
  assert.doesNotMatch(app, /contract-filters-head/);
});

test('expanded sigil renders its full body and glossary labels as pills', () => {
  assert.match(shared, /export function entryText/);
  assert.match(shared, /export function parseGlossary/);
  assert.match(shared, /contract-entry-body/);
  assert.match(shared, /Riesgo \$\{esc\(RISK_LABEL\[entry\.risk\] \|\| entry\.risk\)\}/);
  // the $0 glossary table is read too, not just the declared contracts
  assert.match(shared, /body\.split\('\|'\)\.map\(c => c\.trim\(\)\)/);
});

test('sources coverage never reports lessons as zero/unknown detail', () => {
  assert.match(app, /'Lecciones',null,A\.lessons,'knowledge',false/);
  assert.match(app, /reportadas · sin detalle individual/);
  assert.doesNotMatch(app, /Array\.isArray\(S\.knowledge\.lessons\)\?S\.knowledge\.lessons\.length:0/);
});
