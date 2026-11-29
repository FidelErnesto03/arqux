import { workspace, cycles, blps, decisions, evidence, loops, scenarios } from './generated/fixtures-data.mjs';
import { validateFixtures, adaptWorkspace, buildGraph } from './dto.mjs';
import { layoutGraph } from './layout.mjs';
import { renderDemoBanner } from './demo/banner.mjs';
import { initWorkspaceMap } from './views/workspace-map.mjs';
import { renderCycleView } from './views/cycle-view.mjs';
import { renderDecisions } from './views/decisions-view.mjs';
import { renderEvidence } from './views/evidence-view.mjs';
import { renderLoops } from './views/loops-view.mjs';

const data = { workspace, cycles, blps, decisions, evidence, loops, scenarios };

function announce(message) {
  const status = document.getElementById('status');
  if (status) status.textContent = message;
}

function setupTabs() {
  const tabs = Array.from(document.querySelectorAll('.tab'));
  const views = Array.from(document.querySelectorAll('.view'));

  const show = (name) => {
    for (const view of views) {
      view.hidden = view.id !== `view-${name}`;
    }
    for (const tab of tabs) {
      if (tab.dataset.view === name) tab.setAttribute('aria-current', 'page');
      else tab.removeAttribute('aria-current');
    }
    const heading = document.querySelector(`#view-${name} h2`);
    if (heading) {
      heading.setAttribute('tabindex', '-1');
      heading.focus();
    }
    announce(`Vista ${name}`);
  };

  for (const tab of tabs) {
    tab.addEventListener('click', () => show(tab.dataset.view));
  }
}

function init() {
  const validation = validateFixtures(data);
  if (!validation.ok) {
    const main = document.getElementById('main');
    main.replaceChildren();
    const error = document.createElement('p');
    error.className = 'banner';
    error.textContent = `Fixtures inválidos: ${validation.errors.join('; ')}`;
    main.append(error);
    return;
  }

  const viewModel = adaptWorkspace(data);
  const graph = layoutGraph(buildGraph(data));

  renderDemoBanner(document.getElementById('demo-banner'));

  initWorkspaceMap({
    graph,
    rendererSelect: document.getElementById('renderer'),
    toggleButton: document.getElementById('toggle-list'),
    graphEl: document.getElementById('graph'),
    listWrap: document.getElementById('workspace-list-wrap'),
    listBody: document.querySelector('#workspace-list tbody'),
    detailEl: document.getElementById('node-detail'),
    announce
  });

  renderCycleView(document.getElementById('cycle-cards'), viewModel);
  renderDecisions(document.getElementById('decision-cards'), viewModel.decisions, announce);
  renderEvidence(document.getElementById('evidence-list'), viewModel.evidence);
  renderLoops(document.getElementById('loops-view'), viewModel.loops, announce);

  setupTabs();
  announce('Prototipo C1-A listo. Datos sintéticos, sin red, sin mutaciones.');
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}
