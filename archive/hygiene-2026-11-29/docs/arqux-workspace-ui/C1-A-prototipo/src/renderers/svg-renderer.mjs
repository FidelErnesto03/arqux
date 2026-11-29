import { findNodeInDirection } from '../layout.mjs';

const SVG_NS = 'http://www.w3.org/2000/svg';

function svgElement(name, attributes = {}) {
  const element = document.createElementNS(SVG_NS, name);
  for (const [key, value] of Object.entries(attributes)) {
    element.setAttribute(key, String(value));
  }
  return element;
}

export function createSvgRenderer() {
  let containerRef = null;
  let graphRef = null;
  let onSelectRef = null;
  let announceRef = null;

  function select(node) {
    if (typeof onSelectRef === 'function') onSelectRef(node);
    if (typeof announceRef === 'function') announceRef(`Seleccionado: ${node.label}`);
  }

  function mount(container, graph, options = {}) {
    container.replaceChildren();
    containerRef = container;
    graphRef = graph;
    onSelectRef = options.onSelect;
    announceRef = options.announce;

    const svg = svgElement('svg', {
      viewBox: '0 0 900 520',
      role: 'group',
      'aria-label': 'Mapa del workspace'
    });

    const edgeLayer = svgElement('g', { 'aria-hidden': 'true' });
    for (const edge of graph.edges) {
      const from = graph.nodes.find((node) => node.id === edge.from);
      const to = graph.nodes.find((node) => node.id === edge.to);
      if (!from || !to) continue;
      edgeLayer.append(svgElement('line', {
        x1: from.x,
        y1: from.y,
        x2: to.x,
        y2: to.y,
        class: 'graph-edge'
      }));
    }
    svg.append(edgeLayer);

    for (const node of graph.nodes) {
      const group = svgElement('g', {
        class: 'graph-node',
        tabindex: '0',
        role: 'button',
        'aria-label': `${node.label}, ${node.type}, ${node.status}`,
        'data-node-id': node.id
      });
      const width = node.w || 150;
      const height = node.h || 44;
      group.append(svgElement('rect', {
        x: node.x - width / 2,
        y: node.y - height / 2,
        width,
        height,
        rx: 8
      }));
      const label = svgElement('text', {
        x: node.x,
        y: node.y + 4,
        'text-anchor': 'middle'
      });
      label.textContent = node.label;
      group.append(label);

      group.addEventListener('click', () => select(node));
      group.addEventListener('focus', () => {
        if (typeof announceRef === 'function') {
          announceRef(`${node.label}, ${node.type}, ${node.status}`);
        }
      });
      group.addEventListener('keydown', (event) => {
        const directions = {
          ArrowRight: 'right',
          ArrowLeft: 'left',
          ArrowDown: 'down',
          ArrowUp: 'up'
        };
        if (directions[event.key]) {
          event.preventDefault();
          const nextId = findNodeInDirection(graph.nodes, node.id, directions[event.key]);
          if (nextId) {
            const next = Array.from(svg.querySelectorAll('.graph-node'))
              .find((element) => element.getAttribute('data-node-id') === nextId);
            if (next) next.focus();
          }
          return;
        }
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          select(node);
        }
      });

      svg.append(group);
    }

    container.append(svg);
  }

  function destroy() {
    if (containerRef) containerRef.replaceChildren();
    containerRef = null;
    graphRef = null;
  }

  return {
    name: 'svg',
    mount,
    destroy,
    getGraph: () => graphRef
  };
}
