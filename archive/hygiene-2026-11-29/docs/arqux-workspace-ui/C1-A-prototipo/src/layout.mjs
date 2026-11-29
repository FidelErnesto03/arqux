export function layoutGraph(graph) {
  const nodes = graph.nodes.map((node) => ({ ...node }));
  const workspace = nodes.find((node) => node.type === 'workspace');
  const projects = nodes.filter((node) => node.type === 'project');
  const cycles = nodes.filter((node) => node.type === 'cycle');
  const blps = nodes.filter((node) => node.type === 'blp');

  if (workspace) {
    workspace.x = 450;
    workspace.y = 60;
    workspace.w = 200;
    workspace.h = 52;
  }

  projects.forEach((project) => {
    project.x = 450;
    project.y = 175;
    project.w = 200;
    project.h = 46;
  });

  cycles.forEach((cycle, index) => {
    cycle.x = 250 + index * 400;
    cycle.y = 300;
    cycle.w = 170;
    cycle.h = 44;
  });

  for (const blp of blps) {
    const cycle = cycles.find((candidate) => candidate.id === blp.parent) || cycles[0];
    if (!cycle) continue;
    const siblings = blps.filter((candidate) => candidate.parent === cycle.id);
    const index = siblings.findIndex((candidate) => candidate.id === blp.id);
    const total = siblings.length || 1;
    blp.x = cycle.x - ((total - 1) * 95) / 2 + index * 95;
    blp.y = 430;
    blp.w = 155;
    blp.h = 42;
  }

  return { nodes, edges: graph.edges };
}

export function findNodeInDirection(nodes, currentId, direction) {
  const current = nodes.find((node) => node.id === currentId);
  if (!current) return null;

  const candidates = nodes
    .filter((node) => node.id !== currentId)
    .map((node) => {
      const dx = node.x - current.x;
      const dy = node.y - current.y;
      let primary = 0;
      let secondary = 0;
      if (direction === 'right') {
        primary = dx;
        secondary = Math.abs(dy);
      } else if (direction === 'left') {
        primary = -dx;
        secondary = Math.abs(dy);
      } else if (direction === 'down') {
        primary = dy;
        secondary = Math.abs(dx);
      } else if (direction === 'up') {
        primary = -dy;
        secondary = Math.abs(dx);
      } else {
        return null;
      }
      return { node, primary, secondary };
    })
    .filter((candidate) => candidate.primary > 8)
    .sort((a, b) => {
      const scoreA = a.primary + a.secondary * 2;
      const scoreB = b.primary + b.secondary * 2;
      return scoreA - scoreB;
    });

  return candidates.length > 0 ? candidates[0].node.id : null;
}
