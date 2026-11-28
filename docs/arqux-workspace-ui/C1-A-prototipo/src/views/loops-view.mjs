import { previewLoop, LOOP_TRIGGERS } from '../loops.mjs';

export function renderLoops(container, loops, announce) {
  container.replaceChildren();

  const form = document.createElement('form');
  form.className = 'card';

  const inputs = {};
  const fields = [
    ['name', 'Nombre'],
    ['condition', 'Condición'],
    ['action', 'Acción'],
    ['schedule', 'Calendario']
  ];

  for (const [name, label] of fields) {
    const wrapper = document.createElement('p');
    const labelElement = document.createElement('label');
    labelElement.htmlFor = `loop-${name}`;
    labelElement.textContent = label;
    const input = document.createElement('input');
    input.id = `loop-${name}`;
    input.name = name;
    input.type = 'text';
    inputs[name] = input;
    wrapper.append(labelElement, input);
    form.append(wrapper);
  }

  const triggerWrapper = document.createElement('p');
  const triggerLabel = document.createElement('label');
  triggerLabel.htmlFor = 'loop-trigger';
  triggerLabel.textContent = 'Disparador';
  const trigger = document.createElement('select');
  trigger.id = 'loop-trigger';
  trigger.name = 'trigger';
  for (const value of LOOP_TRIGGERS) {
    const option = document.createElement('option');
    option.value = value;
    option.textContent = value;
    trigger.append(option);
  }
  inputs.trigger = trigger;
  triggerWrapper.append(triggerLabel, trigger);
  form.append(triggerWrapper);

  const previewButton = document.createElement('button');
  previewButton.type = 'submit';
  previewButton.textContent = 'Previsualizar (sin guardar)';
  form.append(previewButton);

  const result = document.createElement('div');
  result.setAttribute('aria-live', 'polite');
  const badge = document.createElement('p');
  badge.className = 'badge sim';
  badge.textContent = 'NO GUARDADO / NO CORTEX';
  badge.hidden = true;
  const pre = document.createElement('pre');
  pre.hidden = true;
  result.append(badge, pre);

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    const input = {
      name: inputs.name.value,
      trigger: inputs.trigger.value,
      condition: inputs.condition.value,
      action: inputs.action.value,
      schedule: inputs.schedule.value
    };
    const output = previewLoop(input);
    result.replaceChildren();
    if (!output.ok) {
      const error = document.createElement('p');
      error.className = 'banner';
      error.textContent = `Errores: ${output.errors.join('; ')}`;
      result.append(error);
      announce('Preview de loop inválido');
      return;
    }
    pre.textContent = output.json;
    pre.hidden = false;
    badge.hidden = false;
    result.append(badge, pre);
    announce('Preview de loop efímero generado; no guardado');
  });

  container.append(form, result);

  const existing = document.createElement('section');
  const heading = document.createElement('h3');
  heading.textContent = 'Loops de ejemplo';
  existing.append(heading);
  const list = document.createElement('ul');
  for (const loop of loops) {
    const item = document.createElement('li');
    item.textContent = `${loop.id} — ${loop.name} (${loop.trigger}; ${loop.action})`;
    list.append(item);
  }
  existing.append(list);
  container.append(existing);
}
