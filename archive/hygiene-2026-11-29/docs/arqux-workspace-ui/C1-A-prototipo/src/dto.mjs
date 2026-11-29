import { sanitizeLabel } from './security/sanitize.mjs';

const SUSPICIOUS = [
  /password/i,
  /secret/i,
  /api[_-]?key/i,
  /BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY/i,
  /AKIA[0-9A-Z]{16}/,
  /\/home\//,
  /\/Users\//,
  /[A-Z]:\\Users\\/,
  /[\w.+-]+@[\w.-]+\.[a-z]{2,}/i,
  /https?:\/\//
];

function textOf(value) {
  return JSON.stringify(value);
}

export function containsSuspicious(value) {
  const text = textOf(value);
  return SUSPICIOUS.filter((pattern) => pattern.test(text)).map((pattern) => String(pattern));
}

export function validateFixtures(data) {
  const errors = [];
  const required = ['workspace', 'cycles', 'blps', 'decisions', 'evidence', 'loops', 'scenarios'];
  for (const key of required) {
    if (data[key] === undefined) errors.push(`missing ${key}`);
  }
  if (!data.workspace || data.workspace.synthetic !== true) {
    errors.push('workspace.synthetic must be true');
  }
  if (!Array.isArray(data.cycles)) errors.push('cycles must be an array');
  if (!Array.isArray(data.blps)) errors.push('blps must be an array');
  if (!Array.isArray(data.decisions)) errors.push('decisions must be an array');
  if (!Array.isArray(data.evidence)) errors.push('evidence must be an array');
  if (!Array.isArray(data.loops)) errors.push('loops must be an array');
  if (!Array.isArray(data.scenarios)) errors.push('scenarios must be an array');

  const requireFields = (rows, name, fields) => {
    if (!Array.isArray(rows)) return;
    rows.forEach((row, index) => {
      if (row.synthetic !== true) errors.push(`${name}[${index}].synthetic must be true`);
      for (const field of fields) {
        if (row[field] === undefined || row[field] === '') {
          errors.push(`${name}[${index}].${field} is required`);
        }
      }
    });
  };

  requireFields(data.cycles, 'cycles', ['id', 'project', 'name', 'status']);
  requireFields(data.blps, 'blps', ['id', 'cycle', 'title', 'status']);
  requireFields(data.decisions, 'decisions', ['id', 'capability', 'target_type', 'target_id', 'status']);
  requireFields(data.evidence, 'evidence', ['id', 'type', 'status']);
  requireFields(data.loops, 'loops', ['id', 'name', 'trigger', 'action']);
  requireFields(data.scenarios, 'scenarios', ['id', 'name']);

  const suspicious = containsSuspicious(data);
  if (suspicious.length > 0) {
    errors.push(`suspicious content: ${suspicious.join(', ')}`);
  }

  return {
    ok: errors.length === 0,
    errors,
    counts: {
      cycles: Array.isArray(data.cycles) ? data.cycles.length : 0,
      blps: Array.isArray(data.blps) ? data.blps.length : 0,
      decisions: Array.isArray(data.decisions) ? data.decisions.length : 0,
      evidence: Array.isArray(data.evidence) ? data.evidence.length : 0,
      loops: Array.isArray(data.loops) ? data.loops.length : 0,
      scenarios: Array.isArray(data.scenarios) ? data.scenarios.length : 0
    }
  };
}

export function adaptWorkspace(data) {
  const blpsByCycle = new Map();
  for (const blp of data.blps) {
    if (!blpsByCycle.has(blp.cycle)) blpsByCycle.set(blp.cycle, []);
    blpsByCycle.get(blp.cycle).push(blp);
  }
  return {
    workspace: data.workspace,
    cycles: data.cycles.map((cycle) => ({
      ...cycle,
      blps: blpsByCycle.get(cycle.id) || []
    })),
    blps: data.blps,
    decisions: data.decisions,
    evidence: data.evidence,
    loops: data.loops,
    scenarios: data.scenarios,
    counts: {
      projects: Array.isArray(data.workspace.projects) ? data.workspace.projects.length : 0,
      cycles: data.cycles.length,
      blps: data.blps.length,
      pendingDecisions: data.decisions.filter((decision) => decision.status === 'pending').length,
      passingEvidence: data.evidence.filter((item) => item.status === 'pass').length,
      loops: data.loops.length,
      scenarios: data.scenarios.length
    }
  };
}

export function buildGraph(data) {
  const nodes = [];
  const edges = [];

  nodes.push({
    id: data.workspace.id,
    label: sanitizeLabel(data.workspace.name),
    type: 'workspace',
    status: 'active',
    parent: null
  });

  for (const project of data.workspace.projects || []) {
    nodes.push({
      id: project.id,
      label: sanitizeLabel(project.name),
      type: 'project',
      status: project.status || 'active',
      parent: data.workspace.id
    });
    edges.push({ from: data.workspace.id, to: project.id });
  }

  for (const cycle of data.cycles) {
    nodes.push({
      id: cycle.id,
      label: sanitizeLabel(cycle.name),
      type: 'cycle',
      status: cycle.status,
      parent: cycle.project
    });
    edges.push({ from: cycle.project, to: cycle.id });
  }

  for (const blp of data.blps) {
    nodes.push({
      id: blp.id,
      label: sanitizeLabel(blp.title),
      type: 'blp',
      status: blp.status,
      parent: blp.cycle
    });
    edges.push({ from: blp.cycle, to: blp.id });
  }

  return { nodes, edges };
}
