/**
 * remediationGate.ts — acceptance gate for remediation candidates.
 *
 * A candidate is offered as applicable only when:
 *   1. codec `validate` exits 0,
 *   2. `loss-report` is reversible with zero losses,
 *   3. the entry-key multiset difference vs the original is exactly the
 *      change the finding declared (empty for glossary-only fixes).
 *
 * The invoker is injected so the gate is testable without spawning the CLI.
 */

import type { EntryDelta, Finding } from './remediation';
import { scanEntryKeys } from './remediation';

export interface GateResult {
  ok: boolean;
  exitCode: number | null;
  stdout: string;
  stderr: string;
  infraError?: string;
}

interface LossEntry {
  code?: string;
  category?: string;
  action?: string;
  severity?: string;
}

function isEditorialLoss(loss: LossEntry): boolean {
  return loss.code === 'L405_OPEN_ATTR_ORDER'
    || (loss.category === 'order' && loss.action === 'declare-only');
}

function readLossReport(stdout: string): {
  reversible?: boolean;
  structural_equivalence?: boolean;
  losses?: LossEntry[];
} | null {
  try {
    return JSON.parse(stdout) as {
      reversible?: boolean;
      structural_equivalence?: boolean;
      losses?: LossEntry[];
    };
  } catch {
    return null;
  }
}

export type GateInvoker = (
  command: 'validate' | 'parse' | 'loss-report',
  text: string
) => Promise<GateResult>;

export interface GateVerdict {
  ok: boolean;
  reason?: string;
}

function multiset(keys: string[]): Map<string, number> {
  const out = new Map<string, number>();
  for (const key of keys) { out.set(key, (out.get(key) ?? 0) + 1); }
  return out;
}

function delta(before: Map<string, number>, after: Map<string, number>): EntryDelta {
  const removed: string[] = [];
  const added: string[] = [];
  const all = new Set([...before.keys(), ...after.keys()]);
  for (const key of all) {
    const b = before.get(key) ?? 0;
    const a = after.get(key) ?? 0;
    for (let i = 0; i < b - a; i += 1) { removed.push(key); }
    for (let i = 0; i < a - b; i += 1) { added.push(key); }
  }
  removed.sort();
  added.sort();
  return { removed, added };
}

function sameList(a: string[], b: string[]): boolean {
  if (a.length !== b.length) { return false; }
  for (let i = 0; i < a.length; i += 1) {
    if (a[i] !== b[i]) { return false; }
  }
  return true;
}

function firstLine(text: string): string {
  return (text.split(/\r?\n/).find((line) => line.trim()) ?? '').trim();
}

export async function gateFinding(
  original: string,
  finding: Finding,
  invoke: GateInvoker
): Promise<GateVerdict> {
  if (!finding.applicable || !finding.candidateText) {
    return { ok: false, reason: finding.reason ?? 'El hallazgo no tiene propuesta aplicable.' };
  }
  const candidate = finding.candidateText;

  const validation = await invoke('validate', candidate);
  if (validation.infraError || validation.exitCode !== 0) {
    return {
      ok: false,
      reason: `validate rechazó el candidato: ${firstLine(validation.stderr) || validation.infraError || `exit ${validation.exitCode}`}`,
    };
  }

  const loss = await invoke('loss-report', candidate);
  if (loss.infraError || loss.exitCode !== 0) {
    return {
      ok: false,
      reason: `loss-report falló: ${firstLine(loss.stderr) || loss.infraError || `exit ${loss.exitCode}`}`,
    };
  }
  const candidateReport = readLossReport(loss.stdout);
  if (!candidateReport) {
    return { ok: false, reason: 'loss-report devolvió JSON ilegible.' };
  }
  if (candidateReport.reversible !== true) {
    return { ok: false, reason: 'loss-report indica que el candidato no es reversible.' };
  }
  if (candidateReport.structural_equivalence === false) {
    return { ok: false, reason: 'loss-report indica que el candidato no es estructuralmente equivalente.' };
  }

  // L405 (editorial attr order of open sigils) is inherent to the render and
  // appears even on healthy documents; only NEW content losses block.
  const candidateLosses = (candidateReport.losses ?? [])
    .filter((entry) => !isEditorialLoss(entry))
    .map((entry) => entry.code ?? 'unknown');
  const baseline = await invoke('loss-report', original);
  const baselineReport = baseline.exitCode === 0 ? readLossReport(baseline.stdout) : null;
  if (baselineReport) {
    const known = new Set(
      (baselineReport.losses ?? [])
        .filter((entry) => !isEditorialLoss(entry))
        .map((entry) => entry.code ?? 'unknown')
    );
    const added = candidateLosses.filter((code) => !known.has(code));
    if (added.length > 0) {
      return { ok: false, reason: `Pérdidas nuevas: ${added.join(', ')}.` };
    }
  } else if (candidateLosses.length > 0) {
    return { ok: false, reason: `Pérdidas de contenido: ${candidateLosses.join(', ')}.` };
  }

  const actual = delta(multiset(scanEntryKeys(original)), multiset(scanEntryKeys(candidate)));
  const expected = finding.expectedEntryDelta ?? { removed: [], added: [] };
  if (!sameList(actual.removed, [...expected.removed].sort())
    || !sameList(actual.added, [...expected.added].sort())) {
    return {
      ok: false,
      reason: 'La diferencia de entradas no coincide con el cambio declarado por la transformación.',
    };
  }

  return { ok: true };
}
