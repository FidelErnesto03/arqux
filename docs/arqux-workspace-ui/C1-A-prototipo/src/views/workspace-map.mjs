import { createRenderer } from '../renderers/renderer-adapter.mjs';
import { renderList } from '../a11y/list-view.mjs';

export function initWorkspaceMap({
  graph,
  rendererSelect,
  toggleButton,
  graphEl,
  listWrap,
  listBody,
  detailEl,
  announce
}) {
  let currentRenderer = createRenderer('svg');
  let listRendered = false;

  const options = {
    onSelect: showDetail,
    announce
  };

  function showDetail(node) {
    detailEl.replaceChildren();
    const heading = document.createElement('h3');
    heading.textContent = node.label;
    const meta = document.createElement('p');
    meta.textContent = `Tipo: ${node.type} · Estado: ${node.status}`;
    const parent = document.createElement('p');
    parent.className = 'meta';
    parent.textContent = `Padre: ${node.parent || '—'}`;
    detailEl.append(heading, meta, parent);
    announce(`Detalle de ${node.label}`);
  }

  currentRenderer.mount(graphEl, graph, options);
  showDetail(graph.nodes[0]);

  rendererSelect.addEventListener('change', () => {
    currentRenderer.destroy();
    currentRenderer = createRenderer(rendererSelect.value);
    currentRenderer.mount(graphEl, graph, options);
    announce(`Motor ${rendererSelect.value} activo`);
  });

  toggleButton.addEventListener('click', () => {
    const showingList = toggleButton.getAttribute('aria-pressed') !== 'true';
    toggleButton.setAttribute('aria-pressed', String(showingList));
    toggleButton.textContent = showingList ? 'Ver grafo' : 'Ver lista accesible';
    listWrap.hidden = !showingList;
    graphEl.hidden = showingList;
    if (showingList && !listRendered) {
      renderList(listBody, graph);
      listRendered = true;
    }
    announce(showingList ? 'Lista accesible visible' : 'Grafo visible');
  });
}
