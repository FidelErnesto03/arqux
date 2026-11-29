export function renderDecisions(container, decisions, announce) {
  container.replaceChildren();

  const banner = document.createElement('div');
  banner.className = 'banner';
  banner.setAttribute('role', 'status');
  banner.textContent = 'SIMULADO — NO EJECUTA. No se escribe human_decision.record ni journal.';
  container.append(banner);

  const grid = document.createElement('div');
  grid.className = 'cards';
  container.append(grid);

  for (const decision of decisions) {
    const card = document.createElement('article');
    card.className = 'card';

    const heading = document.createElement('h3');
    heading.textContent = `${decision.id} — ${decision.capability}`;

    const badge = document.createElement('span');
    badge.className = 'badge sim';
    badge.textContent = decision.status;

    const summary = document.createElement('p');
    summary.textContent = decision.summary;

    const meta = document.createElement('p');
    meta.className = 'meta';
    meta.textContent = `Target: ${decision.target_type} ${decision.target_id} · Revisión: ${decision.expected_revision} · Solicitado por: ${decision.requested_by}`;

    const actions = document.createElement('div');
    actions.className = 'actions';

    const approve = document.createElement('button');
    approve.type = 'button';
    approve.textContent = 'Aprobar (simulado)';

    const deny = document.createElement('button');
    deny.type = 'button';
    deny.className = 'danger';
    deny.textContent = 'Denegar (simulado)';

    const apply = (status) => {
      decision.status = status;
      badge.textContent = status;
      approve.disabled = true;
      deny.disabled = true;
      banner.textContent = `SIMULADO — NO EJECUTA. Estado: ${status}. No se escribió human_decision.record.`;
      announce(`Decisión ${decision.id} ${status} en modo simulación`);
    };

    approve.addEventListener('click', () => apply('simulado-aprobado'));
    deny.addEventListener('click', () => apply('simulado-denegado'));

    actions.append(approve, deny);
    card.append(heading, badge, summary, meta, actions);
    grid.append(card);
  }
}
