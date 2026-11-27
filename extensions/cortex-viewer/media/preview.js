/* preview.js — client-side webview logic (loaded with CSP nonce).
   - receives rendered HCORTEX body + badges via postMessage
   - scroll sync: scrollToSection (ext→view), header click (view→ext)
   - copy full SHA-256 to clipboard via extension
   - inline table edit emitter: edits a data cell, rebuilds the HCORTEX
     source line and emits applyHcortexEdit for the SEC-06 gate */
(function () {
  const vscode = acquireVsCodeApi();
  let hcortexSource = '';
  const undoStack = [];
  let pendingUndo = null;
  const UNDO_CAP = 20;

  const bodyEl = document.getElementById('hc-body');
  const badgeState = document.getElementById('badge-state');
  const badgeCanon = document.getElementById('badge-canon');
  const badgeHash = document.getElementById('badge-hash');
  const hashShort = document.getElementById('hash-short');
  const copyBtn = document.getElementById('copy-hash');
  const badgeLoss = document.getElementById('badge-loss');
  const badgeRuntime = document.getElementById('badge-runtime');
  const editResult = document.getElementById('edit-result');
  const filterEl = document.getElementById('hc-filter');
  const gotoEl = document.getElementById('hc-goto');
  const saveBtn = document.getElementById('hc-save');

  let lastHash = '';

  window.addEventListener('message', (event) => {
    const msg = event.data;
    switch (msg.type) {
      case 'update':
        applyUpdate(msg);
        break;
      case 'scrollToSection': {
        revealElement(document.getElementById(msg.section));
        break;
      }
      case 'active': {
        markActive(msg.sec, msg.sigil);
        break;
      }
      case 'editResult': {
        editResult.hidden = false;
        editResult.textContent = msg.detail;
        editResult.className = msg.ok ? 'ok' : 'err';
        if (msg.ok && pendingUndo !== null) {
          undoStack.push(pendingUndo);
          if (undoStack.length > UNDO_CAP) { undoStack.shift(); }
        }
        if (msg.ok && saveBtn) { saveBtn.disabled = false; }
        pendingUndo = null;
        break;
      }
      case 'saveResult': {
        if (saveBtn) {
          const label = msg.ok ? 'Guardado' : 'Error al guardar';
          saveBtn.title = label;
          saveBtn.setAttribute('aria-label', label);
          saveBtn.disabled = !!msg.ok;
          saveBtn.classList.toggle('save-ok', !!msg.ok);
          saveBtn.classList.toggle('save-err', !msg.ok);
          setTimeout(() => {
            saveBtn.title = 'Guardar .cortex en disco';
            saveBtn.setAttribute('aria-label', 'Guardar .cortex en disco');
            saveBtn.classList.remove('save-ok', 'save-err');
          }, 1800);
        }
        break;
      }
    }
  });

  // Deterministic remediation entry point (error panel button).
  bodyEl.addEventListener('click', (event) => {
    const target = event.target;
    if (target && target.closest && target.closest('[data-action="remediate"]')) {
      vscode.postMessage({ type: 'remediate' });
    }
  });

  /** Open every ancestor <details> then scroll the element into view. */
  function revealElement(el) {
    if (!el) { return; }
    let node = el.parentElement;
    while (node) {
      if (node.tagName === 'DETAILS') { node.open = true; }
      node = node.parentElement;
    }
    el.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }

  /** Cursor-follow highlight: card of the sigil under cursor + its §N. */
  function markActive(sec, sigil) {
    bodyEl.querySelectorAll('.active').forEach((e) => e.classList.remove('active'));
    if (sigil) {
      const card = bodyEl.querySelector(
        '.hc-card[data-sigil="' + String(sigil).replace(/"/g, '') + '"]');
      if (card) {
        card.classList.add('active');
        let node = card.parentElement;
        while (node) {
          if (node.tagName === 'DETAILS') { node.open = true; }
          node = node.parentElement;
        }
      }
    }
    if (sec) {
      const h = document.getElementById('sec-' + sec);
      if (h) { h.classList.add('active'); }
    }
  }

  function applyUpdate(msg) {
    const b = msg.badges || {};
    hcortexSource = msg.hcortex || '';
    bodyEl.innerHTML = msg.bodyHtml || '';

    badgeState.textContent = 'Estado: ' + (b.valid ? 'VALID' : 'INVALID');
    badgeState.className = 'badge ' + (b.valid ? 'valid' : 'invalid');

    badgeCanon.textContent = 'Canon: ' + (b.canon || 'C14N-1.0');

    lastHash = b.hashFull || '';
    hashShort.textContent = b.hashShort || '—';
    badgeHash.title = lastHash ? 'sha256:' + lastHash : 'SHA-256 canónico';

    const n = b.lossCount;
    badgeLoss.textContent = 'Loss-Report: ' +
      (n === -1 || n === undefined ? '—' : n + ' pérdida(s)');
    badgeLoss.className = 'badge ' + (n > 0 ? 'loss-warn' : 'loss-ok');

    badgeRuntime.textContent = 'Runtime: ' + (b.runtime || '—');
    if (saveBtn) {
      saveBtn.disabled = !msg.dirty;
      saveBtn.title = 'Guardar .cortex en disco';
      saveBtn.setAttribute('aria-label', 'Guardar .cortex en disco');
      saveBtn.classList.remove('save-ok', 'save-err');
    }

    wireInteractions();
    populateGoto();
    applyFilter(filterEl.value);
  }

  /** Rebuild the §N jump dropdown from the rendered chapter anchors. */
  function populateGoto() {
    const prev = gotoEl.value;
    gotoEl.innerHTML = '<option value="">§ Ir a…</option>';
    bodyEl.querySelectorAll('.hc-sec[data-sec]').forEach((h) => {
      const opt = document.createElement('option');
      opt.value = h.dataset.sec;
      opt.textContent = '§' + h.dataset.sec + ' ' +
        h.textContent.replace(/^§\d+(?:\.\d+)?\s*[:·]?\s*/, '');
      gotoEl.appendChild(opt);
    });
    if ([...gotoEl.options].some((o) => o.value === prev)) {
      gotoEl.value = prev;
    }
  }

  gotoEl.addEventListener('change', () => {
    if (!gotoEl.value) { return; }
    revealElement(document.getElementById('sec-' + gotoEl.value));
    gotoEl.value = '';
  });

  filterEl.addEventListener('input', () => applyFilter(filterEl.value));

  /** Show only cards/chips/glossary rows matching the query. */
  function applyFilter(q) {
    const needle = String(q || '').trim().toLowerCase();
    const match = (el) => !needle ||
      el.textContent.toLowerCase().includes(needle);
    bodyEl.querySelectorAll('.hc-card, .g-chip').forEach((el) => {
      el.hidden = !match(el);
    });
    bodyEl.querySelectorAll('.g-sigils tbody tr').forEach((tr) => {
      tr.hidden = !match(tr);
    });
  }

  copyBtn.addEventListener('click', () => {
    if (lastHash) {
      vscode.postMessage({ type: 'copyHash', hash: lastHash });
    }
  });

  if (saveBtn) {
    saveBtn.addEventListener('click', () => {
      saveBtn.disabled = true;
      saveBtn.title = 'Guardando…';
      saveBtn.setAttribute('aria-label', 'Guardando…');
      vscode.postMessage({ type: 'saveCortex' });
    });
  }

  function wireInteractions() {
    // view → ext scroll sync: click a §N header to reveal the editor line.
    bodyEl.querySelectorAll('.hc-sec').forEach((h) => {
      h.addEventListener('click', () => {
        vscode.postMessage({ type: 'revealSection', section: h.dataset.sec });
      });
    });

    // inline table edit emitter — double-click a data cell to edit.
    // Schema tables only: the glossary panel (.g-sigils) is read-only.
    bodyEl.querySelectorAll('table:not(.g-sigils)').forEach((table, tableIdx) => {
      const rows = table.querySelectorAll('tr');
      // rows[0] is the header row; data rows follow.
      rows.forEach((tr, rowIdx) => {
        if (rowIdx === 0) { return; }
        const dataRow = rowIdx - 1;
        tr.querySelectorAll('td').forEach((td, colIdx) => {
          td.addEventListener('dblclick', (e) => {
            e.stopPropagation();
            beginCellEdit(td, tableIdx, dataRow, colIdx);
          });
        });
      });
    });

    // Entry edit (BLP-006 T-1): dblclick card head opens full entry editor.
    bodyEl.querySelectorAll('.hc-card[data-entry]').forEach((card) => {
      const head = card.querySelector('.hc-card-head');
      if (!head) { return; }
      head.addEventListener('dblclick', (e) => {
        e.stopPropagation();
        const idx = Number(card.dataset.entry);
        if (Number.isFinite(idx)) { beginEntryEdit(card, idx); }
      });
    });
  }

  function beginCellEdit(td, tableIdx, dataRow, colIdx) {
    if (td.classList.contains('editing')) { return; }
    const original = td.textContent;
    td.classList.add('editing');
    // Hide the cell text without collapsing the row: transparent color
    // keeps the text's box model so the table layout never shifts.
    td.style.color = 'transparent';
    // Textarea (not input): cortex values run to hundreds of chars — a
    // single-line box truncates them unreadably. The editor is a FIXED
    // OVERLAY on document.body, not a cell child: an in-flow editor widens
    // its column and pushes the whole table past the card boundary.
    // It FOLLOWS the cell on scroll so the edit anchor never detaches.
    const reposition = () => {
      const r = td.getBoundingClientRect();
      area.style.left = r.left + 'px';
      area.style.top = r.top + 'px';
    };
    const area = document.createElement('textarea');
    area.value = original;
    area.wrap = 'soft';
    area.spellcheck = false;
    area.setAttribute('aria-label', 'cell editor');

    const card = td.closest('.hc-card');
    const avail = card
      ? card.clientWidth - 36 // borders + padding
      : document.documentElement.clientWidth - 48;
    const maxW = Math.max(160, Math.min(1400, avail));

    const autoSize = () => {
      const wantW = Math.min(maxW, Math.max(160, area.value.length * 7 + 48));
      area.style.width = wantW + 'px';
      area.style.height = 'auto';
      area.style.height = area.scrollHeight + 'px';
    };

    area.style.position = 'fixed';
    area.style.zIndex = '100';
    area.style.boxSizing = 'border-box';
    area.style.padding = '4px 10px';
    area.style.font = 'inherit';
    area.style.fontFamily = 'var(--vscode-editor-font-family, monospace)';
    area.style.color = 'var(--vscode-foreground)';
    area.style.background = 'var(--vscode-input-background)';
    area.style.border = '2px solid var(--vscode-focusBorder)';
    area.style.borderRadius = '4px';
    area.style.resize = 'none';
    area.style.overflow = 'hidden';
    area.style.whiteSpace = 'pre-wrap';
    area.style.overflowWrap = 'break-word';
    area.style.lineHeight = '1.4';
    area.style.boxShadow = '0 4px 16px rgba(0,0,0,0.35)';
    document.body.appendChild(area);

    reposition();
    autoSize();
    // Follow the cell through scroll/resize — capture phase catches
    // scrolls on any inner container, not just window.
    window.addEventListener('scroll', reposition, true);
    window.addEventListener('resize', reposition);
    area.addEventListener('input', autoSize);
    area.focus();
    area.setSelectionRange(area.value.length, area.value.length);

    let done = false;
    const finish = (commitEdit) => {
      if (done) { return; }
      done = true;
      window.removeEventListener('scroll', reposition, true);
      window.removeEventListener('resize', reposition);
      td.classList.remove('editing');
      td.style.color = '';
      area.remove();
      const raw = area.value;
      if (commitEdit) {
        const value = raw;
        td.textContent = value;
        if (value !== original) {
          emitTableEdit(tableIdx, dataRow, colIdx, sanitizeCellValue(value));
        }
      } else {
        td.textContent = original;
      }
    };
    area.addEventListener('blur', () => finish(true));
    area.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') { e.preventDefault(); finish(false); }
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); finish(true); }
    });
  }

  /**
   * Markdown table cells are single-line `|`-delimited. A pasted/typed
   * newline or pipe would corrupt the row structure — escape both so the
   * rebuilt HCORTEX stays parseable (the extension validates downstream).
   */
  function sanitizeCellValue(v) {
    return v.replace(/\|/g, '\\|').replace(/\r?\n/g, '\\n');
  }

  /**
   * Rebuild the HCORTEX source: locate the `tableIdx`-th markdown table,
   * rewrite cell `colIdx` of data row `dataRow`, then emit the whole
   * updated source so the extension can run from-hcortex + validate +
   * loss-report before touching the editor buffer (SEC-06).
   */
  function emitTableEdit(tableIdx, dataRow, colIdx, newValue) {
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
        // cells[0] and cells[cells.length-1] are the outer margins.
        const inner = cells.slice(1, -1);
        if (colIdx < inner.length) {
          inner[colIdx] = ' ' + newValue.trim() + ' ';
          lines[i] = '|' + inner.join('|') + '|';
          pendingUndo = hcortexSource;
          vscode.postMessage({
            type: 'applyHcortexEdit',
            hcortex: lines.join('\n'),
          });
        }
        return;
      }
      row++;
    }
  }

  function parseSchemaEntry(source, cardIdx) {
    const lines = source.split('\n');
    const headings = [];
    for (let i = 0; i < lines.length; i++) {
      if (/^###\s+[A-Z][A-Z0-9_]*:[A-Za-z_][\w-]*\s*$/.test(lines[i])) headings.push(i);
    }
    if (cardIdx < 0 || cardIdx >= headings.length) return null;
    const start = headings[cardIdx];
    let end = lines.length;
    for (let i = start + 1; i < lines.length; i++) {
      if (/^###\s+[A-Z][A-Z0-9_]*:[A-Za-z_][\w-]*\s*$/.test(lines[i])) { end = i; break; }
      if (/^<!--\s*\/schema:\d+\s*-->/.test(lines[i])) { end = i; break; }
      if (/^##\s+\S/.test(lines[i])) { end = i; break; }
    }
    const heading = lines[start];
    const bodyLines = lines.slice(start + 1, end);
    const fields = [];
    const bodyOut = [];
    let i = 0;
    // skip leading blanks
    while (i < bodyLines.length && !bodyLines[i].trim()) i++;
    // parse markdown table if present
    if (i < bodyLines.length && /^\s*\|/.test(bodyLines[i])) {
      // header
      i++;
      // separator
      if (i < bodyLines.length && /^\s*\|[\s:|-]+\|\s*$/.test(bodyLines[i])) i++;
      while (i < bodyLines.length && /^\s*\|/.test(bodyLines[i])) {
        const cells = bodyLines[i].split('|').slice(1, -1).map(c => c.trim());
        if (cells.length >= 2) fields.push({ key: cells[0], value: cells.slice(1).join(' | ') });
        i++;
      }
    }
    // rest is body
    while (i < bodyLines.length) { bodyOut.push(bodyLines[i]); i++; }
    // trim trailing blank lines
    while (bodyOut.length && !bodyOut[bodyOut.length - 1].trim()) bodyOut.pop();
    while (bodyOut.length && !bodyOut[0].trim()) bodyOut.shift();
    return { heading, fields, body: bodyOut.join('\n'), start, end };
  }

  function emitSchemaEditSource(source, cardIdx, fields, body) {
    const lines = source.split('\n');
    const headings = [];
    for (let i = 0; i < lines.length; i++) {
      if (/^###\s+[A-Z][A-Z0-9_]*:[A-Za-z_][\w-]*\s*$/.test(lines[i])) headings.push(i);
    }
    if (cardIdx < 0 || cardIdx >= headings.length) return null;
    const start = headings[cardIdx];
    let end = lines.length;
    for (let i = start + 1; i < lines.length; i++) {
      if (/^###\s+[A-Z][A-Z0-9_]*:[A-Za-z_][\w-]*\s*$/.test(lines[i])) { end = i; break; }
      if (/^<!--\s*\/schema:\d+\s*-->/.test(lines[i])) { end = i; break; }
      if (/^##\s+\S/.test(lines[i])) { end = i; break; }
    }
    const rebuilt = [lines[start]];
    const cleanFields = fields.filter(f => String(f.key || '').trim() !== '');
    if (cleanFields.length > 0) {
      rebuilt.push('');
      rebuilt.push('| key | value |');
      rebuilt.push('| --- | --- |');
      for (const f of cleanFields) {
        const k = sanitizeCellValue(String(f.key || '').trim());
        const v = sanitizeCellValue(String(f.value || '').trim());
        rebuilt.push('| ' + k + ' | ' + v + ' |');
      }
    }
    const bodyTrimmed = String(body || '').replace(/\r\n/g, '\n').trim();
    if (bodyTrimmed.length > 0) {
      rebuilt.push('');
      rebuilt.push(bodyTrimmed);
    }
    rebuilt.push('');
    return lines.slice(0, start).concat(rebuilt, lines.slice(end)).join('\n');
  }

  function beginEntryEdit(card, cardIdx) {
    if (card.classList.contains('editing-entry')) return;
    const parsed = parseSchemaEntry(hcortexSource, cardIdx);
    if (!parsed) return;
    card.classList.add('editing-entry');

    const overlay = document.createElement('div');
    overlay.className = 'hc-entry-editor';

    const title = document.createElement('div');
    title.className = 'hc-entry-editor-title';
    title.textContent = parsed.heading.replace(/^###\s+/, '');
    overlay.appendChild(title);

    const fieldsWrap = document.createElement('div');
    fieldsWrap.className = 'hc-entry-fields';
    const fieldRows = [];
    function addFieldRow(k, v) {
      const row = document.createElement('div');
      row.className = 'hc-entry-field-row';
      const kIn = document.createElement('input');
      kIn.className = 'hc-entry-key';
      kIn.value = k;
      kIn.placeholder = 'campo';
      const vIn = document.createElement('textarea');
      vIn.className = 'hc-entry-val';
      vIn.value = v;
      vIn.rows = 1;
      vIn.placeholder = 'valor';
      const del = document.createElement('button');
      del.type = 'button';
      del.className = 'hc-entry-del';
      del.textContent = '×';
      del.title = 'Eliminar campo';
      del.addEventListener('click', () => { row.remove(); });
      row.appendChild(kIn);
      row.appendChild(vIn);
      row.appendChild(del);
      fieldsWrap.appendChild(row);
      fieldRows.push({ row, kIn, vIn });
    }
    for (const f of parsed.fields) addFieldRow(f.key, f.value);
    overlay.appendChild(fieldsWrap);

    const addBtn = document.createElement('button');
    addBtn.type = 'button';
    addBtn.className = 'hc-entry-add';
    addBtn.textContent = '+ campo';
    addBtn.addEventListener('click', () => addFieldRow('', ''));
    overlay.appendChild(addBtn);

    const bodyLabel = document.createElement('div');
    bodyLabel.className = 'hc-entry-label';
    bodyLabel.textContent = 'Cuerpo';
    overlay.appendChild(bodyLabel);
    const bodyArea = document.createElement('textarea');
    bodyArea.className = 'hc-entry-body';
    bodyArea.value = parsed.body || '';
    bodyArea.rows = Math.max(3, Math.min(14, (parsed.body || '').split('\n').length + 1));
    overlay.appendChild(bodyArea);

    const actions = document.createElement('div');
    actions.className = 'hc-entry-actions';
    const hint = document.createElement('span');
    hint.className = 'hc-entry-hint';
    hint.textContent = 'Ctrl/Cmd+Enter guarda · Esc cancela';
    const cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.className = 'hc-entry-cancel';
    cancel.textContent = 'Cancelar';
    const save = document.createElement('button');
    save.type = 'button';
    save.className = 'hc-entry-save';
    save.textContent = 'Aplicar';
    actions.appendChild(hint);
    actions.appendChild(cancel);
    actions.appendChild(save);
    overlay.appendChild(actions);

    const close = (commit) => {
      if (!overlay.isConnected) return;
      overlay.remove();
      card.classList.remove('editing-entry');
      document.removeEventListener('keydown', onKey, true);
      if (!commit) return;
      const fields = fieldRows
        .filter(r => r.row.isConnected)
        .map(r => ({ key: r.kIn.value, value: r.vIn.value }))
        .filter(f => String(f.key || '').trim() !== '');
      const next = emitSchemaEditSource(hcortexSource, cardIdx, fields, bodyArea.value);
      if (next && next !== hcortexSource) {
        pendingUndo = hcortexSource;
        vscode.postMessage({ type: 'applyHcortexEdit', hcortex: next });
      }
    };
    const onKey = (e) => {
      if (e.key === 'Escape') { e.preventDefault(); close(false); }
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); close(true); }
    };
    cancel.addEventListener('click', () => close(false));
    save.addEventListener('click', () => close(true));
    document.addEventListener('keydown', onKey, true);

    card.appendChild(overlay);
    const first = overlay.querySelector('input, textarea');
    if (first) first.focus();
  }

  document.addEventListener('keydown', (e) => {
    if (!(e.ctrlKey || e.metaKey) || e.key.toLowerCase() !== 'z' || e.shiftKey) return;
    const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : '';
    if (tag === 'input' || tag === 'textarea' || tag === 'select' || (e.target && e.target.isContentEditable)) return;
    if (undoStack.length === 0) return;
    e.preventDefault();
    const prev = undoStack.pop();
    pendingUndo = hcortexSource;
    vscode.postMessage({ type: 'applyHcortexEdit', hcortex: prev });
  });

  vscode.postMessage({ type: 'ready' });
})();
