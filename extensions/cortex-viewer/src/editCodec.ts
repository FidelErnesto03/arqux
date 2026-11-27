/**
 * Pure helpers for HCORTEX preview edit round-trips (BLP-006).
 *
 * No VS Code dependency — covered by mocha unit tests. These rebuild
 * a markdown table row / schema card edit into a full HCORTEX source
 * that the extension then sends through the SEC-06 gate:
 *   from-hcortex → validate → loss-report
 */

/** Markdown table cells are single-line `|`-delimited. */
export function sanitizeCellValue(v: string): string {
  return v.replace(/\|/g, '\\|').replace(/\r?\n/g, '\\n');
}

/**
 * Rebuild HCORTEX by rewriting one cell in the `tableIdx`-th markdown table.
 * `tableIdx` counts tables in document order (header+separator = start).
 * `dataRow` is 0-based among data rows (excludes header+separator).
 */
export function emitTableEdit(
  hcortexSource: string,
  tableIdx: number,
  dataRow: number,
  colIdx: number,
  newValue: string,
): string | null {
  const lines = hcortexSource.split('\n');
  let table = -1;
  let row = -1;
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i];
    if (!/^\s*\|/.test(l)) { row = -1; continue; }
    if (/^\s*\|[\s:|-]+\|\s*$/.test(l)) { continue; } // separator
    if (row === -1) { table++; row = 0; continue; } // header row
    if (table === tableIdx && row === dataRow) {
      const cells = l.split('|');
      const inner = cells.slice(1, -1);
      if (colIdx < 0 || colIdx >= inner.length) { return null; }
      inner[colIdx] = ' ' + sanitizeCellValue(newValue.trim()) + ' ';
      lines[i] = '|' + inner.join('|') + '|';
      return lines.join('\n');
    }
    row++;
  }
  return null;
}

export interface SchemaFieldEdit {
  key: string;
  value: string;
}

/**
 * Rebuild HCORTEX by replacing the attrs/body of a `SIGIL:inst` schema card.
 * The card is identified by its 0-based index among `### SIGIL:inst` headings
 * inside `<!-- schema:N -->` blocks in document order (same order as render).
 *
 * `fields` contains key/value pairs for table-style attrs; `body` is the
 * free-text cuerpo (may be empty). We preserve the heading and rebuild the
 * content as: table rows for fields + blank line + body (if any).
 */
export function emitSchemaEdit(
  hcortexSource: string,
  cardIdx: number,
  fields: SchemaFieldEdit[],
  body: string,
): string | null {
  const lines = hcortexSource.split('\n');
  // Locate schema-card boundaries: lines that are `### SIGIL:inst`
  const headings: number[] = [];
  for (let i = 0; i < lines.length; i++) {
    if (/^###\s+[A-Z][A-Z0-9_]*:[A-Za-z_][\w-]*\s*$/.test(lines[i])) {
      headings.push(i);
    }
  }
  if (cardIdx < 0 || cardIdx >= headings.length) { return null; }
  const start = headings[cardIdx];
  // End = next heading, or next <!-- /schema:N -->, or next ## heading, or EOF
  let end = lines.length;
  for (let i = start + 1; i < lines.length; i++) {
    if (/^###\s+[A-Z][A-Z0-9_]*:[A-Za-z_][\w-]*\s*$/.test(lines[i])) { end = i; break; }
    if (/^<!--\s*\/schema:\d+\s*-->/.test(lines[i])) { end = i; break; }
    if (/^##\s+\S/.test(lines[i])) { end = i; break; }
  }

  const rebuilt: string[] = [lines[start]];
  if (fields.length > 0) {
    rebuilt.push('');
    rebuilt.push('| key | value |');
    rebuilt.push('| --- | --- |');
    for (const f of fields) {
      const k = sanitizeCellValue(f.key.trim());
      const v = sanitizeCellValue(f.value.trim());
      rebuilt.push(`| ${k} | ${v} |`);
    }
  }
  const bodyTrimmed = body.replace(/\r\n/g, '\n').trim();
  if (bodyTrimmed.length > 0) {
    rebuilt.push('');
    rebuilt.push(bodyTrimmed);
  }
  rebuilt.push('');

  const next = [...lines.slice(0, start), ...rebuilt, ...lines.slice(end)];
  return next.join('\n');
}
