export function renderEvidence(container, evidence) {
  container.replaceChildren();

  const table = document.createElement('table');
  const caption = document.createElement('caption');
  caption.textContent = 'Evidencia y verificación (sintética)';

  const thead = document.createElement('thead');
  const headRow = document.createElement('tr');
  for (const label of ['ID', 'Tipo', 'Estado', 'Fuente', 'Verificado por', 'Resumen']) {
    const th = document.createElement('th');
    th.scope = 'col';
    th.textContent = label;
    headRow.append(th);
  }
  thead.append(headRow);

  const tbody = document.createElement('tbody');
  for (const item of evidence) {
    const row = document.createElement('tr');
    for (const value of [item.id, item.type, item.status, item.source, item.verified_by, item.summary]) {
      const td = document.createElement('td');
      td.textContent = String(value);
      row.append(td);
    }
    tbody.append(row);
  }

  table.append(caption, thead, tbody);
  container.append(table);
}
