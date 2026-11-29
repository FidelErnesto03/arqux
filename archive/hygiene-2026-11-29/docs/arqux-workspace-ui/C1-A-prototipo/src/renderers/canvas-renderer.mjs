export function createCanvasRenderer() {
  let containerRef = null;

  function mount(container, graph, options = {}) {
    container.replaceChildren();
    containerRef = container;

    const canvas = document.createElement('canvas');
    canvas.width = 900;
    canvas.height = 520;
    canvas.className = 'graph-canvas';
    canvas.setAttribute('aria-hidden', 'true');

    const note = document.createElement('p');
    note.className = 'hint';
    note.textContent = 'Canvas no interactivo: usá la lista accesible para navegar.';

    container.append(canvas, note);

    const context = canvas.getContext('2d');
    if (!context) return;

    context.clearRect(0, 0, canvas.width, canvas.height);
    context.strokeStyle = '#c7c7d1';
    context.lineWidth = 2;
    for (const edge of graph.edges) {
      const from = graph.nodes.find((node) => node.id === edge.from);
      const to = graph.nodes.find((node) => node.id === edge.to);
      if (!from || !to) continue;
      context.beginPath();
      context.moveTo(from.x, from.y);
      context.lineTo(to.x, to.y);
      context.stroke();
    }

    context.font = '13px system-ui';
    context.textAlign = 'center';
    context.textBaseline = 'middle';
    for (const node of graph.nodes) {
      const width = node.w || 150;
      const height = node.h || 44;
      context.fillStyle = '#eef4fb';
      context.strokeStyle = '#0b4f9c';
      context.lineWidth = 2;
      context.beginPath();
      context.rect(node.x - width / 2, node.y - height / 2, width, height);
      context.fill();
      context.stroke();
      context.fillStyle = '#111111';
      context.fillText(node.label, node.x, node.y);
    }

    canvas.addEventListener('click', (event) => {
      const rect = canvas.getBoundingClientRect();
      const x = (event.clientX - rect.left) * (canvas.width / rect.width);
      const y = (event.clientY - rect.top) * (canvas.height / rect.height);
      const node = graph.nodes.find((candidate) => {
        const width = candidate.w || 150;
        const height = candidate.h || 44;
        return x >= candidate.x - width / 2
          && x <= candidate.x + width / 2
          && y >= candidate.y - height / 2
          && y <= candidate.y + height / 2;
      });
      if (node && typeof options.onSelect === 'function') options.onSelect(node);
    });
  }

  function destroy() {
    if (containerRef) containerRef.replaceChildren();
    containerRef = null;
  }

  return {
    name: 'canvas',
    mount,
    destroy
  };
}
