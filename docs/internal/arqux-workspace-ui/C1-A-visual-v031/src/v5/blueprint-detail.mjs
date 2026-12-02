/* Blueprint detail — parser de §12/§14 desde el cuerpo del BLP.
 * Solo interpreta el formato del contrato (checklists y notas de resolución);
 * no inventa ítems. Devuelve tareas y criterios de aceptación contables.
 */

function section(content, n) {
  const marked = content.match(new RegExp(`<!--\\s*BLP:${n}\\s*-->([\\s\\S]*?)<!--\\s*/BLP:${n}\\s*-->`));
  if (marked) return marked[1];
  const heading = content.match(new RegExp(`(?:^|\\n)##\\s*§${n}:[^\\n]*\\n([\\s\\S]*?)(?=\\n##\\s*§|$)`));
  return heading ? heading[1] : '';
}

function parseItems(block, prefix) {
  const items = [];
  let cur = null;
  const pfx = prefix === 'AC' ? '(?:AC|CA)' : prefix;
  const re = new RegExp(`^- \\[([ xX~])\\] \\*\\*(${pfx}-\\d+(?:\\.\\d+)?):\\*\\*\\s*(.*)$`);
  for (const raw of String(block).split('\n')) {
    const line = raw.trimEnd();
    const m = line.match(re);
    if (m) {
      if (cur) items.push(cur);
      const done = /[xX]/.test(m[1]);
      cur = { id: m[2], text: m[3].trim(), done, state: m[1] === '~' ? 'in_progress' : (done ? 'done' : 'pending'), notes: [] };
      continue;
    }
    if (!cur) continue;
    const note = line.match(/^\s*>\s?(.*)$/);
    if (note) {
      const text = note[1].trim();
      if (text) cur.notes.push(text);
    }
  }
  if (cur) items.push(cur);
  return items;
}

export function evidenceSummary(value) {
  const text = String(value || '').trim();
  if (!text) return [];
  return text.split(/(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÑ0-9])/).map(s => s.trim()).filter(Boolean);
}

export function resolutionCoverage(tasks = [], acs = []) {
  const missing = arr => arr.filter(x => !x.notes || !x.notes.length).map(x => x.id);
  return {
    tasksWithNotes: tasks.filter(x => x.notes && x.notes.length).length,
    tasksTotal: tasks.length,
    acsWithNotes: acs.filter(x => x.notes && x.notes.length).length,
    acsTotal: acs.length,
    missingTasks: missing(tasks),
    missingAcs: missing(acs)
  };
}

function plainText(block) {
  return String(block || '')
    .replace(/<!--[\s\S]*?-->/g, ' ')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`[^`]+`/g, ' ')
    .replace(/^>\s?/gm, ' ')
    .replace(/^\s*[-*]\s+/gm, ' ')
    .replace(/^\s*\d+\.\s+/gm, ' ')
    .replace(/\[[^\]]+\]\([^)]+\)/g, '$1')
    .replace(/[*_#]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function extractObjective(content) {
  const text = typeof content === 'string' ? content : '';
  const s2 = section(text, 2);
  const obj = s2.match(/OBJ:\w+\{[^}]*text:"([^"]+)"/);
  if (obj) return obj[1].trim();
  const plain = plainText(s2);
  return plain ? plain.slice(0, 280).trim() : '';
}

export function parseBlueprintDetail(content) {
  const text = typeof content === 'string' ? content : '';
  const title = (text.match(/^#\s+(BLP-\d+:[^\n]*)/m) || text.match(/#\s+(BLP-\d+:[^\n]*)/) || [])[1] || '';
  const tasks = parseItems(section(text, 14), 'T');
  const acs = parseItems(section(text, 12), 'AC');
  const objective = extractObjective(text);
  return { title: title.trim(), tasks, acs, objective };
}
