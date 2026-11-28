export function buildListRows(graph) {
  return graph.nodes.map((node) => ({
    id: node.id,
    label: node.label,
    type: node.type,
    status: node.status,
    parent: node.parent || '—'
  }));
}

export function renderList(tbody, graph) {
  tbody.replaceChildren();
  for (const row of buildListRows(graph)) {
    const tr = document.createElement('tr');
    for (const value of [row.label, row.type, row.status, row.parent]) {
      const td = document.createElement('td');
      td.textContent = String(value);
      tr.append(td);
    }
    tbody.append(tr);
  }
}
