import { sanitizeLabel, safeJson } from './security/sanitize.mjs';

export const LOOP_TRIGGERS = ['manual', 'schedule', 'event'];

export function validateLoop(input) {
  const errors = [];
  if (!input || typeof input !== 'object') {
    return ['loop input is required'];
  }
  if (!sanitizeLabel(input.name)) errors.push('name is required');
  if (!LOOP_TRIGGERS.includes(input.trigger)) {
    errors.push(`trigger must be one of: ${LOOP_TRIGGERS.join(', ')}`);
  }
  if (!sanitizeLabel(input.action)) errors.push('action is required');
  if (input.trigger === 'schedule' && !sanitizeLabel(input.schedule)) {
    errors.push('schedule is required for schedule trigger');
  }
  return errors;
}

export function previewLoop(input) {
  const errors = validateLoop(input);
  if (errors.length > 0) {
    return { ok: false, errors };
  }
  const normalized = {
    name: sanitizeLabel(input.name),
    trigger: input.trigger,
    condition: sanitizeLabel(input.condition),
    action: sanitizeLabel(input.action),
    schedule: sanitizeLabel(input.schedule)
  };
  return {
    ok: true,
    normalized,
    json: safeJson(normalized),
    persisted: false,
    writesCortex: false
  };
}
