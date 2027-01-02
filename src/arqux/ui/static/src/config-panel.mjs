/* BLP-024 T-5.1 — runtime configuration panel.
 *
 * Reads config.list through the read-only /api allowlist and writes through
 * /api/config_set (config.set server-side). Locked parameters are shown
 * read-only: they require the governor role plus the review transport, which
 * this surface never carries. Values are escaped; the page never renders
 * unescaped handler text.
 */

const app = document.getElementById('body');
const meta = document.getElementById('meta');
const statusBox = document.getElementById('status');

const esc = (v) =>
  String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

const T = {
  es: {
    error: 'No se pudo cargar la configuración del portal.',
    unauthorized: 'Abre el portal local desde ArqUX y vuelve a esta página. El acceso se autoriza con la sesión local del portal.',
    retry: 'Reintentar',
    save: 'Guardar',
    reset: 'Restablecer',
    locked: 'Bloqueado · gobernador + revisión',
    reload: 'Requiere reinicio',
    originFile: 'archivo',
    originEnv: 'entorno',
    originDefault: 'por defecto',
    originError: 'inválido',
    orphans: 'Entradas huérfanas en el archivo (ignoradas con aviso):',
    saved: 'Guardado:',
    resetDone: 'Restablecido al valor por defecto:',
    savedHint: 'Cambio aplicado sin reinicio (hot reload).',
    savedHintReload: 'Cambio registrado. Este parámetro requiere reiniciar el proceso para aplicar.',
    copy: 'Copiar comando',
    copied: 'Comando copiado:',
    lockedNext: 'Aprobación en el transporte de revisión (cliente MCP / desktop)',
    invalid: 'Valor rechazado:',
    schema: 'Esquema',
    file: 'Archivo',
    workspace: 'Espacio',
    type: 'Tipo',
    value: 'Valor efectivo',
    desc: 'Descripción',
    count: 'parámetros',
    range: 'rango',
  },
  en: {
    error: 'The portal configuration could not be loaded.',
    unauthorized: 'Open the local ArqUX portal first, then come back. Access is authorized by the local portal session.',
    retry: 'Retry',
    save: 'Save',
    reset: 'Reset',
    locked: 'Locked · governor + review',
    reload: 'Restart required',
    originFile: 'file',
    originEnv: 'env',
    originDefault: 'default',
    originError: 'invalid',
    orphans: 'Orphan entries in the file (ignored with a warning):',
    saved: 'Saved:',
    resetDone: 'Reset to default:',
    savedHint: 'Change applied without restart (hot reload).',
    savedHintReload: 'Change recorded. This parameter requires a process restart to apply.',
    copy: 'Copy command',
    copied: 'Command copied:',
    lockedNext: 'Approval happens on the review transport (MCP client / desktop)',
    invalid: 'Value rejected:',
    schema: 'Schema',
    file: 'File',
    workspace: 'Workspace',
    type: 'Type',
    value: 'Effective value',
    desc: 'Description',
    count: 'parameters',
    range: 'range',
  },
};
const lang = (navigator.language || 'es').toLowerCase().startsWith('en') ? 'en' : 'es';
const t = (k) => T[lang][k] || T.es[k] || k;

let token = null;

async function sessionToken() {
  if (token) return token;
  const response = await fetch('/api/session', { credentials: 'same-origin' });
  if (!response.ok) return null;
  const data = await response.json();
  token = data.token || null;
  return token;
}

async function apiGet(tool, qs = {}) {
  const tok = await sessionToken();
  if (!tok) throw new Error('unauthorized');
  const q = new URLSearchParams(qs).toString();
  const res = await fetch('/api/' + tool + (q ? '?' + q : ''), {
    method: 'GET',
    headers: { 'X-Arqux-Token': tok },
    credentials: 'same-origin',
    cache: 'no-store',
    referrerPolicy: 'no-referrer',
  });
  if (!res.ok) throw new Error(String(res.status));
  const payload = await res.json();
  if (payload?.ok !== true) throw new Error(payload?.error || 'handler-error');
  return payload.data;
}

async function apiPost(tool, body) {
  const tok = await sessionToken();
  if (!tok) throw new Error('unauthorized');
  const res = await fetch('/api/' + tool, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Arqux-Token': tok },
    body: JSON.stringify(body),
    credentials: 'same-origin',
    cache: 'no-store',
    referrerPolicy: 'no-referrer',
  });
  let payload = null;
  try {
    payload = await res.json();
  } catch {
    payload = null;
  }
  if (!res.ok || payload?.ok !== true) {
    const detail = payload?.detail || payload?.error || String(res.status);
    throw new Error(detail);
  }
  return payload.data;
}

function banner(kind, text) {
  statusBox.hidden = false;
  statusBox.className = 'banner ' + kind;
  statusBox.textContent = text;
}

function clearBanner() {
  statusBox.hidden = true;
  statusBox.textContent = '';
}

function originBadge(origin) {
  const map = { file: ['origin-file', t('originFile')], env: ['origin-env', t('originEnv')], default: ['', t('originDefault')], error: ['locked', t('originError')] };
  const [cls, label] = map[origin] || ['', origin || '—'];
  return `<span class="badge ${cls}">${esc(label)}</span>`;
}

function inputFor(row) {
  const id = 'cfg-' + row.name;
  const disabled = row.locked || !row.editable;
  if (row.type === 'bool') {
    const checked = row.value === true ? 'checked' : '';
    return `<input type="checkbox" id="${esc(id)}" data-name="${esc(row.name)}" data-type="bool" ${checked} ${disabled ? 'disabled' : ''}>`;
  }
  if (row.type === 'int' || row.type === 'float') {
    const step = row.type === 'int' ? '1' : 'any';
    const min = row.min !== undefined ? `min="${esc(row.min)}"` : '';
    const max = row.max !== undefined ? `max="${esc(row.max)}"` : '';
    return `<input type="number" step="${step}" ${min} ${max} id="${esc(id)}" data-name="${esc(row.name)}" data-type="${esc(row.type)}" value="${esc(row.value)}" ${disabled ? 'disabled' : ''}>`;
  }
  return `<input type="text" id="${esc(id)}" data-name="${esc(row.name)}" data-type="str" value="${esc(row.value)}" ${disabled ? 'disabled' : ''}>`;
}

function lockedCommand(row) {
  return `config.set(name="${row.name}", value=${JSON.stringify(row.value)}, review=true)`;
}

function actionsFor(row) {
  if (row.locked || !row.editable) {
    return `<span class="ro">${esc(t('locked'))}</span>` +
      `<div class="next-step"><code class="locked-cmd" id="cmd-${esc(row.name)}">${esc(lockedCommand(row))}</code>` +
      `<button type="button" data-copy="${esc(row.name)}">${esc(t('copy'))}</button></div>` +
      `<div class="ro tiny">${esc(t('lockedNext'))} · <code>handler.how_to(topic='configuracion')</code></div>`;
  }
  const reset = row.origin === 'file' ? `<button type="button" data-reset="${esc(row.name)}">${esc(t('reset'))}</button>` : '';
  return `<button type="button" data-save="${esc(row.name)}">${esc(t('save'))}</button>${reset}`;
}

function rangeLabel(row) {
  if (row.min === undefined && row.max === undefined) return '';
  return ` <span class="ro">(${esc(t('range'))}: ${esc(row.min ?? '')}…${esc(row.max ?? '')})</span>`;
}

function render(data) {
  meta.hidden = false;
  meta.innerHTML =
    `<span>${esc(t('workspace'))}: <code>${esc(data.workspace_root || '—')}</code></span>` +
    `<span>${esc(t('file'))}: <code>${esc(data.config_file || '—')}</code></span>` +
    `<span>${esc(t('schema'))}: <code>${esc(data.schema_version || '—')}</code></span>` +
    `<span>${esc(data.count)} ${esc(t('count'))}</span>`;

  const groups = new Map();
  for (const row of data.params || []) {
    const domain = String(row.name || '').split('.')[0] || 'otros';
    if (!groups.has(domain)) groups.set(domain, []);
    groups.get(domain).push(row);
  }

  let html = '';
  if (Array.isArray(data.orphans) && data.orphans.length) {
    html += `<div class="banner warn">${esc(t('orphans'))} ${data.orphans.map((o) => `<code>${esc(o)}</code>`).join(', ')}</div>`;
  }
  for (const [domain, rows] of groups) {
    html += `<div class="domain">${esc(domain)}</div>`;
    html += '<table><thead><tr>' +
      `<th>${esc(t('value'))}</th><th>${esc(t('type'))}</th><th>${esc(t('desc'))}</th><th></th>` +
      '</tr></thead><tbody>';
    for (const row of rows) {
      const flags =
        (row.hot_reload === false ? `<span class="badge reload">${esc(t('reload'))}</span>` : '') +
        (row.locked ? `<span class="badge locked">${esc(t('locked'))}</span>` : '') +
        (row.error ? `<span class="badge locked">${esc(row.error)}</span>` : '');
      html +=
        '<tr>' +
        `<td class="name"><code>${esc(row.name)}</code>${originBadge(row.origin)}${flags}<br>${inputFor(row)}${rangeLabel(row)}</td>` +
        `<td>${esc(row.type)}</td>` +
        `<td class="desc">${esc(row.description || '')}</td>` +
        `<td>${actionsFor(row)}</td>` +
        '</tr>';
    }
    html += '</tbody></table>';
  }
  app.innerHTML = html;
  wire(data);
}

function typedValue(input) {
  const type = input.dataset.type;
  if (type === 'bool') return input.checked;
  if (type === 'int') {
    const v = Number.parseInt(input.value, 10);
    if (Number.isNaN(v)) throw new Error('expected an integer');
    return v;
  }
  if (type === 'float') {
    const v = Number.parseFloat(input.value);
    if (Number.isNaN(v)) throw new Error('expected a number');
    return v;
  }
  return input.value;
}

function wire(data) {
  const byName = new Map((data.params || []).map((r) => [r.name, r]));
  app.querySelectorAll('button[data-save]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const name = btn.dataset.save;
      const row = byName.get(name);
      const input = app.querySelector(`[data-name="${CSS.escape(name)}"]`);
      if (!row || !input) return;
      btn.disabled = true;
      try {
        let value;
        try {
          value = typedValue(input);
        } catch (err) {
          banner('err', `${t('invalid')} ${err.message}`);
          return;
        }
        await apiPost('config_set', { name, value });
        banner('ok', `${t('saved')} ${name} — ${row.hot_reload === false ? t('savedHintReload') : t('savedHint')}`);
        await load({ quiet: true });
      } catch (err) {
        banner('err', `${t('invalid')} ${String(err.message || err)}`);
      } finally {
        btn.disabled = false;
      }
    });
  });
  app.querySelectorAll('button[data-copy]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const name = btn.dataset.copy;
      const row = byName.get(name);
      if (!row) return;
      const cmd = lockedCommand(row);
      try {
        await navigator.clipboard.writeText(cmd);
      } catch {
        const el = document.getElementById('cmd-' + name);
        if (el) {
          const range = document.createRange();
          range.selectNodeContents(el);
          const sel = window.getSelection();
          sel.removeAllRanges();
          sel.addRange(range);
        }
      }
      banner('ok', `${t('copied')} ${name}`);
    });
  });
  app.querySelectorAll('button[data-reset]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const name = btn.dataset.reset;
      btn.disabled = true;
      try {
        await apiPost('config_set', { name, reset: true });
        banner('ok', `${t('resetDone')} ${name}`);
        await load({ quiet: true });
      } catch (err) {
        banner('err', `${t('invalid')} ${String(err.message || err)}`);
      } finally {
        btn.disabled = false;
      }
    });
  });
}

async function load({ quiet = false } = {}) {
  if (!quiet) clearBanner();
  try {
    const data = await apiGet('config_list');
    render(data);
  } catch (err) {
    if (String(err.message) === '401' || String(err.message) === 'unauthorized') {
      app.innerHTML = `<div class="banner err">${esc(t('unauthorized'))}</div>`;
      return;
    }
    app.innerHTML =
      `<div class="banner err">${esc(t('error'))} <button type="button" id="retry">${esc(t('retry'))}</button></div>`;
    const retry = document.getElementById('retry');
    if (retry) retry.addEventListener('click', () => load());
  }
}

load();
