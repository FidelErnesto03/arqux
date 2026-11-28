export function renderCycleView(container, data) {
  container.replaceChildren();

  for (const cycle of data.cycles) {
    const card = document.createElement('article');
    card.className = 'card';

    const heading = document.createElement('h3');
    heading.textContent = `${cycle.id} — ${cycle.name}`;

    const badge = document.createElement('span');
    badge.className = `badge ${cycle.status === 'active' ? 'ok' : ''}`;
    badge.textContent = cycle.status;

    const meta = document.createElement('p');
    meta.className = 'meta';
    meta.textContent = `Proyecto: ${cycle.project} · BLPs: ${cycle.blps.length}`;

    const list = document.createElement('ul');
    for (const blp of cycle.blps) {
      const item = document.createElement('li');
      item.textContent = `${blp.id} — ${blp.title} (${blp.status}; tareas ${blp.tasks_done}/${blp.tasks_total}; criterios ${blp.acs_verified}/${blp.acs_total})`;
      list.append(item);
    }

    card.append(heading, badge, meta, list);
    container.append(card);
  }
}
