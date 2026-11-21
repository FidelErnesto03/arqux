/**
 * remediation.ts — deterministic remediation plans for CORTEX parse errors.
 *
 * Pure module: no vscode, no I/O. `buildPlan` reads the document text plus
 * codec diagnostics and proposes candidate texts; it never writes. The
 * extension host validates every candidate through the codec gate before
 * offering it as applicable (see remediationGate.ts).
 *
 * Catalog is intentionally narrow and versioned: an error without a safe,
 * provable transform is reported for manual decision, never auto-fixed.
 */

import type { CodecDiagnostic } from './diagnostics';

export interface TextEdit {
  startLine: number;
  startCol: number;
  endLine: number;
  endCol: number;
  newText: string;
}

export interface EntryDelta {
  removed: string[];
  added: string[];
}

export interface Finding {
  code: string;
  /** 0-based line reported by the codec. */
  line: number;
  section?: string;
  message: string;
  cause: string;
  risk: 'low' | 'medium' | 'high';
  confidence: number;
  applicable: boolean;
  reason?: string;
  candidateText?: string;
  edits?: TextEdit[];
  expectedEntryDelta?: EntryDelta;
}

export interface RemediationPlan {
  findings: Finding[];
}

const FORMAT_DECL = '$0:format{cortex:1.0, encoding:UTF-8}';

/** Canonical declarations, mirroring formats._sigil_declarations(). */
export const CANONICAL_DECLS: Readonly<Record<string, string>> = {
  ARQX: 'ARQX:artifact{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"ArqUX artifact metadata", open:true}',
  IDN: 'IDN:identity{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"Actor identity", open:true}',
  FCS: 'FCS:focus{type:"attrs", weight:"H", fields:"value:any?", focus:"value", desc:"Active attention anchor", open:true}',
  OBJ: 'OBJ:objective{type:"attrs", weight:"H", fields:"value:any?", focus:"value", desc:"Active goal with success criterion", open:true}',
  WRK: 'WRK:work{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"Current execution state", open:true}',
  SES: 'SES:session{type:"attrs", weight:"M", fields:"value:any?", focus:"value", desc:"Compressed I/O/R episode", open:true}',
  HDL: 'HDL:handler{type:"attrs-pos", weight:"M", fields:"value:any?", focus:"desc", desc:"Handoff descriptor", open:true, pos:"from:text|to:text|task:text|desc:text|date:text"}',
  HND: 'HND:handoff{type:"attrs", weight:"M", fields:"value:any?", focus:"value", desc:"Pending handoff to another agent", open:true}',
  DEC: 'DEC:decision{type:"attrs", weight:"M", fields:"value:any?", focus:"value", desc:"Session decision record", open:true}',
  LOOP: 'LOOP:loop{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"Autonomous loop declaration", open:true}',
  ISS: 'ISS:issue{type:"attrs", weight:"M", fields:"value:any?", focus:"value", desc:"Tracked issue entry", open:true}',
  AUD: 'AUD:audit{type:"attrs", weight:"M", fields:"value:any?", focus:"value", desc:"Verification/audit record", open:true}',
  LNG: 'LNG:lesson{type:"attrs", weight:"M", fields:"value:any?", focus:"value", desc:"Learned lesson or pattern", open:true}',
  STP: 'STP:step{type:"attrs", weight:"M", fields:"value:any?", focus:"value", desc:"Task procedure step", open:true}',
  CNST: 'CNST:constraint{type:"attrs", weight:"H", fields:"value:any?", focus:"value", desc:"Hard constraint or precondition", open:true}',
  CLAIM: 'CLAIM:claim{type:"attrs", weight:"M", fields:"value:any?", focus:"value", desc:"Acceptance criterion", open:true}',
  BLK: 'BLK:blocker{type:"attrs", weight:"H", fields:"value:any?", focus:"value", desc:"Blocking condition", open:true}',
  RSK: 'RSK:risk{type:"attrs", weight:"M", fields:"value:any?", focus:"value", desc:"Identified risk with mitigation", open:true}',
  KNW: 'KNW:knowledge{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"Stable or promoted knowledge", open:true}',
  DOM: 'DOM:domain{type:"attrs", weight:"B", fields:"value:any?", focus:"value", desc:"Project/scope descriptor", open:true}',
  ERR: 'ERR:error{type:"attrs", weight:"M", fields:"value:any?", focus:"value", desc:"Concurrency / state info", open:true}',
  DESC: 'DESC:description{type:"cuerpo", weight:"B", fields:"value:any?", focus:"value", desc:"Structured textual description", open:true}',
};

const SIGIL_NAMES = new Set(Object.keys(CANONICAL_DECLS));

function splitLines(text: string): string[] {
  return text.replace(/\r\n/g, '\n').split('\n');
}

function joinLines(lines: string[]): string {
  return lines.join('\n');
}

function hasFormat(text: string): boolean {
  return /^\s*\$0:format\{/m.test(text);
}

/** Index of the first real section header ($1..$N), or -1. */
function firstSectionIndex(lines: string[]): number {
  for (let i = 0; i < lines.length; i += 1) {
    if (/^\$[1-9]\d*(?:\.\d+)?\s*:/.test(lines[i].trim())) { return i; }
  }
  return -1;
}

/** Sigils already declared in the $0 block. */
function declaredSigils(text: string): Set<string> {
  const lines = splitLines(text);
  const end = firstSectionIndex(lines);
  const limit = end >= 0 ? end : lines.length;
  const out = new Set<string>();
  for (let i = 0; i < limit; i += 1) {
    const m = /^([A-Z][A-Z0-9_]*):[A-Za-z_][\w.-]*\{/.exec(lines[i].trim());
    if (m) { out.add(m[1]); }
  }
  return out;
}

/** Section-aware entry keys: `section|SIGIL|name`. Tolerant of invalid files. */
export function scanEntryKeys(text: string): string[] {
  const lines = splitLines(text);
  const keys: string[] = [];
  let section = '0';
  for (const raw of lines) {
    const line = raw.trim();
    if (!line) { continue; }
    const sec = /^\$(\d+(?:\.\d+)?)\s*:/.exec(line);
    if (sec) {
      section = sec[1];
      continue;
    }
    if (section === '0' || line.startsWith('#')) { continue; }
    const m = /^([A-Z][A-Z0-9_]*):([A-Za-z_][\w.-]*)\{/.exec(line);
    if (m) { keys.push(`${section}|${m[1]}|${m[2]}`); }
  }
  return keys;
}

function lineDiffEdit(before: string, after: string): TextEdit | undefined {
  if (before === after) { return undefined; }
  const a = splitLines(before);
  const b = splitLines(after);
  let prefix = 0;
  while (prefix < a.length && prefix < b.length && a[prefix] === b[prefix]) {
    prefix += 1;
  }
  let suffix = 0;
  while (
    suffix < a.length - prefix
    && suffix < b.length - prefix
    && a[a.length - 1 - suffix] === b[b.length - 1 - suffix]
  ) {
    suffix += 1;
  }
  const startLine = Math.max(0, prefix - 1);
  const endLine = Math.max(startLine, a.length - suffix);
  const startCol = startLine < a.length ? a[startLine].length : 0;
  const endCol = endLine < a.length ? a[endLine].length : 0;
  return {
    startLine,
    startCol,
    endLine,
    endCol,
    newText: b.slice(startLine, b.length - suffix).join('\n'),
  };
}

function describe(code: string): string {
  if (code.startsWith('G006')) { return 'Declaración $0:format duplicada.'; }
  if (code.startsWith('G010')) { return 'Falta la declaración del dialecto $0:format (o hay BOM antes de ella).'; }
  if (code.startsWith('G015')) { return 'El mismo sigilo está declarado más de una vez en el glosario.'; }
  if (code.startsWith('I001')) { return 'Se usa un sigilo que no está declarado en $0.'; }
  if (code.startsWith('I002') || code.startsWith('I006')) { return 'Dirección de idea duplicada dentro de una sección.'; }
  if (code.startsWith('G001')) { return 'Falta el encabezado $0:KERNEL.'; }
  if (code.startsWith('G020')) { return 'Declaración de sigilo sin descripción.'; }
  return 'Error de formato reportado por el codec.';
}

function makeFinding(
  diag: CodecDiagnostic,
  original: string,
  candidate: string,
  opts: {
    cause: string;
    risk: 'low' | 'medium' | 'high';
    confidence: number;
    expectedEntryDelta?: EntryDelta;
    section?: string;
  }
): Finding {
  return {
    code: diag.code,
    line: diag.line,
    section: opts.section,
    message: diag.message,
    cause: opts.cause,
    risk: opts.risk,
    confidence: opts.confidence,
    applicable: candidate !== original,
    reason: candidate === original ? 'La transformación no produjo cambios.' : undefined,
    candidateText: candidate !== original ? candidate : undefined,
    edits: candidate !== original ? [lineDiffEdit(original, candidate)].filter(
      (e): e is TextEdit => Boolean(e)
    ) : [],
    expectedEntryDelta: opts.expectedEntryDelta,
  };
}

function fixDuplicateFormat(text: string, diag: CodecDiagnostic): Finding | null {
  const lines = splitLines(text);
  const indices: number[] = [];
  lines.forEach((line, i) => { if (/^\s*\$0:format\{/.test(line)) { indices.push(i); } });
  if (indices.length < 2) { return null; }
  const remove = new Set(indices.slice(1));
  const candidate = joinLines(lines.filter((_, i) => !remove.has(i)));
  return makeFinding(diag, text, candidate, {
    cause: describe(diag.code), risk: 'low', confidence: 0.95,
  });
}

function fixMissingFormat(text: string, diag: CodecDiagnostic): Finding | null {
  let base = text;
  if (base.charCodeAt(0) === 0xFEFF) { base = base.slice(1); }
  if (hasFormat(base)) {
    if (base === text) { return null; }
    return makeFinding(diag, text, base, {
      cause: 'BOM al inicio del archivo impide leer $0:format.', risk: 'low', confidence: 0.99,
    });
  }
  const lines = splitLines(base);
  const zero = lines.findIndex((line) => line.trim() === '$0');
  const used = new Set(scanEntryKeys(base).map((key) => key.split('|')[1]));
  const declared = declaredSigils(base);
  const decls = Array.from(used)
    .filter((sigil) => SIGIL_NAMES.has(sigil) && !declared.has(sigil))
    .map((sigil) => CANONICAL_DECLS[sigil]);
  const block = ['', FORMAT_DECL, ...decls, ''];
  if (zero >= 0) {
    lines.splice(zero + 1, 0, ...block);
  } else {
    lines.unshift('$0', ...block);
  }
  return makeFinding(diag, text, joinLines(lines), {
    cause: describe(diag.code), risk: 'low', confidence: 0.9,
  });
}

function fixDuplicateSymbol(text: string, diag: CodecDiagnostic): Finding | null {
  const lines = splitLines(text);
  const end = firstSectionIndex(lines);
  const limit = end >= 0 ? end : lines.length;
  const groups = new Map<string, { name: string; line: number }[]>();
  for (let i = 0; i < limit; i += 1) {
    const m = /^([A-Z][A-Z0-9_]*):([A-Za-z_][\w.-]*)\{/.exec(lines[i].trim());
    if (!m) { continue; }
    const group = groups.get(m[1]) ?? [];
    group.push({ name: m[2], line: i });
    groups.set(m[1], group);
  }
  const remove = new Set<number>();
  for (const group of groups.values()) {
    if (group.length < 2) { continue; }
    const keeper = group.find((d) => !d.name.endsWith('_contract')) ?? group[0];
    for (const declaration of group) {
      if (declaration.line !== keeper.line) { remove.add(declaration.line); }
    }
  }
  if (remove.size === 0) { return null; }
  const candidate = joinLines(lines.filter((_, i) => !remove.has(i)));
  return makeFinding(diag, text, candidate, {
    cause: describe(diag.code), risk: 'low', confidence: 0.9,
  });
}

function fixUndeclaredSigil(text: string, diag: CodecDiagnostic): Finding | null {
  const m = /Undeclared sigil:\s*([A-Z][A-Z0-9_]*)/.exec(diag.message);
  if (!m) { return null; }
  const sigil = m[1];
  if (!SIGIL_NAMES.has(sigil)) {
    return {
      code: diag.code,
      line: diag.line,
      message: diag.message,
      cause: describe(diag.code),
      risk: 'medium',
      confidence: 0,
      applicable: false,
      reason: `El sigilo ${sigil} no tiene declaración canónica conocida; requiere decisión manual.`,
    };
  }
  if (declaredSigils(text).has(sigil)) { return null; }
  const lines = splitLines(text);
  const end = firstSectionIndex(lines);
  let at = end >= 0 ? end : lines.length;
  while (at > 0 && !lines[at - 1].trim()) { at -= 1; }
  lines.splice(at, 0, CANONICAL_DECLS[sigil]);
  return makeFinding(diag, text, joinLines(lines), {
    cause: describe(diag.code), risk: 'low', confidence: 0.85,
  });
}

function fixDuplicateAddress(text: string, diag: CodecDiagnostic): Finding | null {
  const address =
    /Duplicate idea address\s+\$(\d+(?:\.\d+)?):([A-Z][A-Z0-9_]*):([A-Za-z_][\w.-]*)/.exec(diag.message)
    ?? /\$(\d+(?:\.\d+)?):([A-Z][A-Z0-9_]*):([A-Za-z_][\w.-]*)/.exec(diag.message);
  if (!address) { return null; }
  const [, hintSection, sigil, name] = address;
  const lines = splitLines(text);
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const entryRe = new RegExp(`^\\s*${sigil}:${escaped}\\{`);

  // The Go CLI reports `$0` for duplicate addresses (it loses the section).
  // Collect the real occurrences per section and pick the duplicated group,
  // preferring the one that contains the diagnostic line.
  const groups: { id: string; start: number; lines: number[] }[] = [];
  let current: { id: string; start: number; lines: number[] } | null = null;
  lines.forEach((line, i) => {
    const sec = /^\$(\d+(?:\.\d+)?)\s*:/.exec(line.trim());
    if (sec) {
      if (current && current.lines.length > 0) { groups.push(current); }
      current = sec[1] === '0' ? null : { id: sec[1], start: i, lines: [] };
      return;
    }
    if (current && entryRe.test(line)) { current.lines.push(i); }
  });
  // TS cannot see assignments made inside the forEach closure; assert the
  // declared shape instead of the narrowed `null`.
  const last = current as unknown as { id: string; start: number; lines: number[] } | null;
  if (last && last.lines.length > 0) { groups.push(last); }

  const duplicated = groups.filter((group) => group.lines.length >= 2);
  if (duplicated.length === 0) { return null; }
  const chosen = duplicated.find((group) => group.lines.includes(diag.line))
    ?? duplicated.find((group) => group.id === hintSection)
    ?? duplicated[0];

  const removed: string[] = [];
  const added: string[] = [];
  let suffix = 0;
  for (const lineIndex of chosen.lines.slice(1)) {
    suffix += 1;
    const renamed = `${name}_${String(suffix).padStart(3, '0')}`;
    lines[lineIndex] = lines[lineIndex].replace(`${sigil}:${name}{`, `${sigil}:${renamed}{`);
    removed.push(`${chosen.id}|${sigil}|${name}`);
    added.push(`${chosen.id}|${sigil}|${renamed}`);
  }
  return makeFinding(diag, text, joinLines(lines), {
    cause: describe(diag.code),
    risk: 'medium',
    confidence: 0.8,
    section: chosen.id,
    expectedEntryDelta: { removed, added },
  });
}

/**
 * Build the deterministic remediation plan. Findings are de-duplicated by
 * code + line + candidate so a codec stderr with repeated lines yields one
 * proposal.
 */
export function buildPlan(text: string, diagnostics: CodecDiagnostic[]): RemediationPlan {
  const findings: Finding[] = [];
  const seen = new Set<string>();
  for (const diag of diagnostics) {
    if (diag.severity !== 'error') { continue; }
    let finding: Finding | null = null;
    if (diag.code.startsWith('G006')) {
      finding = fixDuplicateFormat(text, diag);
    } else if (diag.code.startsWith('G010')) {
      finding = fixMissingFormat(text, diag);
    } else if (diag.code.startsWith('G015')) {
      finding = fixDuplicateSymbol(text, diag);
    } else if (diag.code.startsWith('I001')) {
      finding = fixUndeclaredSigil(text, diag);
    } else if (
      (diag.code.startsWith('I002') || diag.code.startsWith('I006'))
      && /Duplicate idea address/.test(diag.message)
    ) {
      finding = fixDuplicateAddress(text, diag);
    }
    if (!finding) {
      finding = {
        code: diag.code,
        line: diag.line,
        message: diag.message,
        cause: describe(diag.code),
        risk: 'medium',
        confidence: 0,
        applicable: false,
        reason: 'Sin transformación determinista segura; requiere decisión manual.',
      };
    }
    const key = `${finding.code}|${finding.line}|${finding.candidateText ?? finding.reason ?? ''}`;
    if (seen.has(key)) { continue; }
    seen.add(key);
    findings.push(finding);
  }
  return { findings };
}
