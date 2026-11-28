const CONTROL_CHARS = /[\u0000-\u001F\u007F]/g;

export function escapeText(value) {
  return String(value ?? '').replace(/[&<>"']/g, (character) => {
    if (character === '&') return '&amp;';
    if (character === '<') return '&lt;';
    if (character === '>') return '&gt;';
    if (character === '"') return '&quot;';
    return '&#39;';
  });
}

export function sanitizeLabel(value) {
  return String(value ?? '')
    .replace(CONTROL_CHARS, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 200);
}

export function isSafeUrl(value) {
  try {
    const parsed = new URL(String(value));
    return parsed.protocol === 'https:';
  } catch {
    return false;
  }
}

export function assertSafeUrl(value) {
  if (!isSafeUrl(value)) throw new Error('unsafe url');
  return String(value);
}

export function safeJson(value) {
  return JSON.stringify(value, null, 2);
}
