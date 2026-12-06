import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const app = fs.readFileSync(new URL('../src/v5/app.mjs', import.meta.url), 'utf8');

test('tab matrix hides Fuente as a tab and maps content by entity type', () => {
  assert.match(app, /function tabsFor\(e\)/);
  assert.match(app, /\['overview','Resumen'\],\['content','Contenido'\],\['relations','Relaciones'\]/);
  assert.match(app, /id\.startsWith\('event:'\)\)return \[\['overview','Resumen'\],\['relations','Relaciones'\]\]/);
  assert.doesNotMatch(app, /\['source','Fuente'\]/);
  assert.match(app, /data-act="toggle-source"/);
});

test('project content defaults to the curated view with optional HCORTEX/CORTEX and multiline-safe text', () => {
  assert.match(app, /id\.startsWith\('p:'\)\)return projectBrainPanel\(e\)/);
  assert.match(app, /id\.startsWith\('cycle:'\)\)return cycleManifestPanel\(e\)/);
  // BLP-005: dos modos desde la barra compartida; el brain se proyecta como contrato.
  assert.match(app, /const path=projPath\(e\)\+'\/brain\.cortex',mode=cur\(\)\.contractViewMode==='cortex'\?'cortex':'hcortex'/);
  assert.match(app, /cortex_read',\{path,mode:'cortex'\}\)/);
  assert.match(app, /cortex_render',\{path\}/);
  assert.match(app, /contractBody\(\{/);
  assert.match(app, /modeToggle\('contract-view-mode',mode\)/);
  assert.match(app, /cycle_manifest/);
  assert.match(app, /Contenido del manifiesto/);
  // YAML frontmatter rendered as a facts table (BLP parity), body alone in the reader.
  assert.match(app, /man\.frontmatter/);
  assert.match(app, /fm\.cycle_id/);
  assert.match(app, /md\(man\.body\|\|man\.content\)/);
  assert.doesNotMatch(app, /MANIFEST\.md no está servido/);
});

test('UX 2 integrates session/event/knowledge modules and removes raw surfaces', () => {
  assert.match(app, /renderSessionFicha/);
  assert.match(app, /renderEventFicha/);
  assert.match(app, /renderKnowledgeEntry/);
  assert.match(app, /renderSkillFicha/);
  assert.match(app, /renderLoopFicha/);
  assert.match(app, /if\(d\.sesref\)\{openSession/);
  assert.doesNotMatch(app, /function sessionsPanel\(/);
  assert.doesNotMatch(app, /function lessonsPanel\(/);
  assert.doesNotMatch(app, /data-ses=/);
  assert.doesNotMatch(app, /raw\(e\.value\|\|\{\}\)/);
  assert.match(app, /sigil:'LNG',limit:500/);
  assert.match(app, /data-knowmore/);
  assert.doesNotMatch(app, /data-knowledge-more/);
  assert.doesNotMatch(app, /function knowledgeEntriesPanel\(/);
});

test('sessions indicator is mounted at workspace and project levels', () => {
  assert.match(app, /import \{ normalizeSessionSets, sessionStats, renderSessionsPanel(?:, formatDuration)? \} from '\.\/sessions\.mjs'/);
  assert.match(app, /sessionPanel\('workspace'\)/);
  assert.match(app, /sessionPanel\('project',p\.id\)/);
  assert.match(app, /apiCall\(token,'timelog_summary'/);
  assert.match(app, /cortex_corpus_query',\{pattern:'timelog\/SES'\}/);
});

test('cycle layout homologates the BLP card: identity chips, clickable lists and lateral gates', () => {
  assert.match(app, /Ficha de ciclo/);
  assert.match(app, /Blueprints documentados del ciclo · \$\{bs\.length\}/);
  assert.match(app, /Tareas documentadas del ciclo · \$\{ts\.length\}/);
  assert.match(app, /const row=kind=>x=>/);
  assert.match(app, /class="bp-item \$\{\['done','closed'\]\.includes\(status\)\?'done':''\}"/);
  assert.match(app, /panel\('Compuertas del manifiesto'/);
});

test('BLP evidence panel: closure summary, resolution coverage and PULSE mentions', () => {
  assert.match(app, /import \{ parseBlueprintDetail, evidenceSummary, resolutionCoverage \}/);
  assert.match(app, /panel\('Evidencia declarada',summary\.length\?/);
  assert.match(app, /const cov=resolutionCoverage\(tasks,acs\|\|\[\]\)/);
  assert.match(app, /data-ev-id="\$\{esc\(ev\.id\)\}"/);
  assert.match(app, /openEvidenceEvent\(d\.evId\)/);
  assert.match(app, /REL_EV\.set\(ev\.id,ev\)/);
});

test('BLP card: contract summary with progress, activity and evidence', () => {
  assert.match(app, /const det=blueprintDetail\(project/);
  assert.match(app, /Resumen de contrato/);
  assert.match(app, /Progreso real/);
  assert.match(app, /Tareas §14/);
  assert.match(app, /Criterios §12/);
  assert.match(app, /Compuertas de contrato/);
  assert.match(app, /Actividad reciente/);
  assert.match(app, /data-ev-id="\$\{esc\(ev\.id\)\}"/);
  assert.doesNotMatch(app, /donutCard\('Completitud del contrato'/);
});

test('project layout: cycle selector lists its BLPs and subprojects get a selector', () => {
  assert.match(app, /data-cycle-pick="\$\{esc\(c\.id\)\}"/);
  assert.match(app, /aria-pressed="\$\{c\.id===selCycle\}"/);
  assert.match(app, /const cycleBlps=selCycle\?selectScoped\(E\.values\(\),'blueprints',p\.id,selCycle\)/);
  assert.match(app, /class="cycle-blp"/);
  assert.match(app, /class="cycle-blps-head"/);
  assert.match(app, /const STATUS_GLYPH=/);
  assert.match(app, /statusIcon\(b\.raw\?\.status/);
  assert.match(app, /class="status-ico/);
  assert.match(app, /d\.cyclePick/);
  assert.match(app, /id="subprojSel"/);
  assert.match(app, /ev\.target\.id==='subprojSel'.*go\(pid\(ev\.target\.value\)\)/);
});

test('project detail refresh is a compact status line and equals the global refresh', () => {
  assert.match(app, /class="scope-line"/);
  assert.match(app, /data-act="refresh"/);
  assert.match(app, /async function refreshAll\(\)/);
  assert.match(app, /case'refresh':refreshAll\(\);break;/);
  assert.doesNotMatch(app, /Actualizar detalle/);
});

test('knowledge indicator counts AXM/KNW/LNG/LIM and suggests compression or learning', () => {
  assert.match(app, /function projectKnowledge\(name\)/);
  assert.match(app, /\['AXM','KNW','LNG','LIM'\]/);
  assert.match(app, /function knowledgeCard\(p\)/);
  assert.match(app, /function knowledgeHint\(c\)/);
  assert.match(app, /BRAIN_TOTAL_HINT/);
  assert.match(app, /LNG_ELEVATE_RATIO/);
  assert.match(app, /elevar lecciones a conocimiento/);
  assert.match(app, /evaluar compresión del brain/);
  assert.match(app, /knowledge:knowledgeCard\(p\)/);
});

test('relations view is a navigable tree, not decorative columns', () => {
  assert.match(app, /buildHierarchy\(\{pathIds:path/);
  assert.match(app, /renderHierarchy\(nodes/);
  assert.match(app, /role="tree"/);
  assert.match(app, /data-chart="Jerarquía de contención"/);
  assert.doesNotMatch(app, /class="gnode center"/);
});

test('iteration adds no storage, eval or new Function', () => {
  assert.doesNotMatch(app, /localStorage|sessionStorage|indexedDB|document\.cookie/);
  assert.doesNotMatch(app, /eval\(|new Function/);
});
