const SENSITIVE = /(token|secret|password|passwd|credential|authorization|cookie|api[_-]?key|private[_-]?key)/i;

const CONTENT_PATTERNS = [
  [/\bBearer\s+[A-Za-z0-9._~+\/-]+=*/gi, 'Bearer [redactado]'],
  [/\b(?:sk-[A-Za-z0-9]{10,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,})\b/g, '[redactado]'],
  [/\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/g, '[redactado]'],
  [/([?&](?:token|key|secret|password)=)[^&\s]+/gi, '$1[redactado]'],
  [/\b(token|secret|password|api[_-]?key|authorization)\s*[:=]\s*(?!\[redactado\])[^\s,;]+/gi, '$1: [redactado]'],
];

export function redactText(value) {
  let text = String(value ?? '');
  for (const [pattern, replacement] of CONTENT_PATTERNS) {
    text = text.replace(pattern, replacement);
  }
  return text;
}

export function redactValue(value, depth = 0, seen = new WeakSet()) {
  if (value == null || depth > 8) return value ?? null;
  if (typeof value === 'string') return redactText(value);
  if (typeof value !== 'object') return value;
  if (seen.has(value)) return '[ciclo]';
  seen.add(value);
  if (Array.isArray(value)) return value.map(item => redactValue(item, depth + 1, seen));
  const out = {};
  for (const [key, item] of Object.entries(value)) {
    out[key] = SENSITIVE.test(key) ? '[redactado]' : redactValue(item, depth + 1, seen);
  }
  return out;
}

export function rawText(value) {
  try {
    return JSON.stringify(redactValue(value), null, 2);
  } catch {
    return '[registro no serializable]';
  }
}
