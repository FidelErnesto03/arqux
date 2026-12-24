/* Workbench controller ported from ArqUX_UX_Prototype_v4.
 * C1-A constraints honoured: read-only, no mutations, NO browser storage —
 * volatile state is serialised into the URL (hash + query params) so deep
 * links survive reload without any storage API.
 */
import { mount, esc, raw } from './safe-html.mjs';
import { icon } from './icons.mjs';
import { D, canonical, labels, buildData } from './data.mjs';
import { UI, tab, state, current } from './ui-state.mjs';
import { home, collection, detail, previewHtml, workspaceMap, attention } from './views.mjs';
import { route, serializeState, parseHash, applyUrlPrefs } from './router.mjs';

const $ = (id) => document.getElementById(id);
const unique = (arr) => [...new Set(arr)].filter((id) => D[id]);

const roots = [
  ['w', 'Inicio', 'home'],
  ['attentionRoot', 'Mi intervención', 'inbox'],
  ['allProjects', 'Proyectos', 'projects'],
  ['ident', 'Agentes', 'users'],
  ['knowledge', 'Conocimiento', 'brain'],
  ['trace', 'Trazabilidad', 'link'],
  ['gov', 'Gobierno', 'shield']
];

/* ---------- URL sync (replaces browser storage; C1-A has no persistence) ----- */
function syncUrl(replace = false) {
  if (UI.suppressSync) return;
  const url = serializeState(state(), UI.prefs);
  const method = replace ? 'replaceState' : 'pushState';
  try { history[method]({ tab: UI.active, pos: tab().pos }, '', url); } catch { /* file:// */ }
}

function bootFromUrl() {
  applyUrlPrefs(UI.prefs);
  document.body.classList.toggle('dark', UI.prefs.dark);
  const resolved = parseHash();
  if (resolved && resolved.id !== 'w') {
    state().id = resolved.id;
    state().view = resolved.view;
  } else if (resolved) {
    state().view = resolved.view;
  }
}

function markRecent(id) {
  if (id === 'w') return;
  UI.prefs.recent = [id, ...UI.prefs.recent.filter((x) => x !== id)].slice(0, 10);
}

function storeScroll() {
  state().scroll = $('content').scrollTop;
  const reason = $('reason');
  if (reason) UI.drafts[current()] = reason.value;
  state().filter = state().filter;
}

/* ---------- Navigation core (ported) ------------------------------------- */
function go(id, newTab = false) {
  if (!D[id]) return;
  storeScroll();
  if (newTab) {
    UI.tabs.push({ id: UI.nextTab, stack: [{ id, view: 'overview', scroll: 0 }], pos: 0 });
    UI.active = UI.nextTab;
    UI.nextTab += 1;
  } else if (current() !== id) {
    const t = tab();
    t.stack = t.stack.slice(0, t.pos + 1);
    t.stack.push({ id, view: 'overview', scroll: 0 });
    t.pos += 1;
  }
  UI.preview = null;
  state().rowFilter = 'all';
  state().query = '';
  markRecent(id);
  $('sidebar').classList.remove('show');
  syncUrl();
  render(true);
}

function move(n) {
  const t = tab();
  if (t.pos + n < 0 || t.pos + n >= t.stack.length) return;
  storeScroll();
  t.pos += n;
  UI.preview = null;
  syncUrl();
  render(true);
}

function switchTab(id) {
  if (UI.active === id) return;
  storeScroll();
  UI.active = id;
  UI.preview = null;
  syncUrl();
  render(true);
}

function closeTab(id) {
  if (UI.tabs.length === 1) return;
  const i = UI.tabs.findIndex((t) => t.id === id);
  UI.tabs.splice(i, 1);
  if (UI.active === id) {
    UI.active = UI.tabs[Math.max(0, i - 1)].id;
    UI.preview = null;
  }
  syncUrl();
  render(true);
}

function view(v) {
  storeScroll();
  state().view = v;
  state().scroll = 0;
  syncUrl();
  render(true);
}

function toast(text) {
  const box = $('toast');
  box.textContent = text;
  box.hidden = false;
  $('status').textContent = text;
  clearTimeout(UI.toastTimer);
  UI.toastTimer = setTimeout(() => { box.hidden = true; }, 2600);
}

/* ---------- Chrome (sidebar, crumb, tabs) — ported ----------------------- */
function nav() {
  const r = route(current(), D, canonical);
  const n = (id, label, icoName, mark = false) =>
    `<button class="navbtn ${(id === 'w' ? current() === 'w' : r.includes(id)) ? 'active' : ''}" data-go="${id}" ${current() === id ? 'aria-current="page"' : ''}>${mark ? `<span class="projectmark">${esc(label.slice(0, 1))}</span>` : icon(icoName)}<span>${esc(label)}</span>${id === 'attentionRoot' ? `<span class="count">${attention().length}</span>` : ''}</button>`;
  const projectNav = ['arq', 'man', 'codec'].filter((id) => D[id]);
  mount($('nav'), raw(
    `<div class="navgroup"><div class="navtitle">Espacio personal</div>${roots.slice(0, 3).map((x) => n(...x)).join('')}</div>`
    + `<div class="navgroup" style="margin-top:20px"><div class="navtitle">Proyectos</div>${projectNav.map((id) => n(id, D[id].name, '', true)).join('')}</div>`
    + `<div class="navgroup" style="margin-top:20px"><div class="navtitle">Conocimiento y control</div>${roots.slice(3).map((x) => n(...x)).join('')}</div>`
    + (UI.prefs.favorites.length ? `<div class="navgroup" style="margin-top:20px"><div class="navtitle">Favoritos</div>${UI.prefs.favorites.filter((id) => D[id]).map((id) => n(id, D[id].name, 'target')).join('')}</div>` : '')));
  mount($('searchButton'), raw(`${icon('search')}<span>Buscar todo</span><kbd>Ctrl K</kbd>`));
  mount($('crumb'), raw(r.map((id, i) => `${i ? icon('chev') : ''}<button class="${i === r.length - 1 ? 'current' : ''}" data-go="${id}">${esc(id === 'w' ? 'Workspace' : D[id].name)}</button>`).join('')));
  $('back').disabled = tab().pos === 0;
  $('forward').disabled = tab().pos === tab().stack.length - 1;
  mount($('tabs'), raw(UI.tabs.map((t) =>
    `<div class="tab ${UI.active === t.id ? 'active' : ''}"><button data-tab="${t.id}" style="display:flex;gap:7px;align-items:center;padding:0">${icon(D[t.stack[t.pos].id].icon || '')}${esc(D[t.stack[t.pos].id].name)}</button>${UI.tabs.length > 1 ? `<button class="tabclose" data-close-tab="${t.id}" aria-label="Cerrar pestaña">×</button>` : ''}</div>`).join('')
    + `<button class="btn-icon" data-act="new-tab" aria-label="Nueva pestaña" title="Nueva pestaña">+</button>`));
}

/* ---------- Render -------------------------------------------------------- */
function renderPreview() {
  const el = $('inspector');
  el.hidden = !UI.preview;
  if (!UI.preview) return;
  mount(el, raw(previewHtml(UI.preview)));
}

function render(restore = false) {
  const started = performance.now();
  nav();
  const id = current();
  const markup = id === 'w'
    ? (state().view === 'graph' ? workspaceMap() : home())
    : (state().view === 'graph' ? detail(id) : collection(id) || detail(id));
  mount($('inner'), raw(markup));
  renderPreview();
  if (restore) $('content').scrollTop = state().scroll || 0;
  // Relationship view: keep the current entity visible at open instead of
  // forcing a scroll through tall worlds (collections can reach ~1000 px).
  const scroll = document.querySelector('.graphscroll');
  const rootNode = document.querySelector('.gn.root');
  if (scroll && rootNode) {
    const rect = rootNode.getBoundingClientRect();
    const srect = scroll.getBoundingClientRect();
    scroll.scrollTop += rect.top - srect.top - (scroll.clientHeight - rect.height) / 2;
    scroll.scrollLeft += rect.left - srect.left - (scroll.clientWidth - rect.width) / 2;
  }
  window.__lastRenderMs = performance.now() - started;
}

/* ---------- Search & help dialogs (ported) -------------------------------- */
function openDialog(type) {
  UI.returnFocus = document.activeElement;
  UI.dialogType = type;
  $('dialogback').hidden = false;
  $('dialogtitle').textContent = type === 'search' ? 'Ir a cualquier lugar' : 'Navegación y atajos';
  if (type === 'search') {
    mount($('dialogbody'), raw('<input class="searchinput" id="q" type="search" placeholder="Proyecto, tarea, evidencia, criterio…" autocomplete="off" aria-label="Buscar entidades"><div id="results"></div>'));
    $('q').addEventListener('input', () => { UI.searchIdx = 0; searchRender(); });
    UI.searchIdx = 0;
    searchRender();
    $('q').focus();
  } else {
    mount($('dialogbody'), raw('<div class="detailbody"><p>Un clic abre la entidad. Las conexiones rápidas permiten consultar detalles sin perder la ubicación. Las pestañas conservan recorridos independientes.</p><p><kbd>Ctrl K</kbd> Buscar · <kbd>Alt ←</kbd> Atrás · <kbd>Alt →</kbd> Adelante · <kbd>Ctrl clic</kbd> Abrir en pestaña nueva · <kbd>Esc</kbd> Cerrar vista rápida o diálogo.</p><p class="muted small">Prototipo C1-A de solo lectura. Snapshot documental; las filas de muestra no son registros reales. No hay conexión a MCP ni almacenamiento: el estado vive en la URL.</p></div>'));
    $('dialogback').querySelector('button').focus();
  }
}

function searchRender() {
  const q = $('q').value.trim().toLowerCase();
  UI.searchItems = q
    ? Object.values(D).filter((d) => [d.name, d.id, d.sub, labels[d.type]].join(' ').toLowerCase().includes(q)).slice(0, 18).map((d) => d.id)
    : unique([...UI.prefs.recent, ...UI.prefs.favorites, ...roots.map((x) => x[0])]).slice(0, 12);
  UI.searchIdx = Math.max(0, Math.min(UI.searchIdx, UI.searchItems.length - 1));
  mount($('results'), raw(
    `<p class="small muted" style="margin:0 7px 8px">${q ? 'Resultados' : 'Accesos recientes y secciones'}</p>`
    + UI.searchItems.map((id, i) => `<button class="item result ${i === UI.searchIdx ? 'active' : ''}" data-result="${id}" title="${esc(D[id].name)}">${icon(D[id].icon || 'file')}<span class="copy"><b>${esc(D[id].name)}</b><small>${esc(labels[D[id].type])} · ${esc(route(id, D, canonical).slice(0, -1).map((x) => D[x].name).join(' / '))}</small></span>${icon('chev')}</button>`).join('')
    + (UI.searchItems.length ? '' : '<p class="empty">Sin coincidencias.</p>')));
}

function closeDialog() {
  $('dialogback').hidden = true;
  UI.dialogType = '';
  if (UI.returnFocus) UI.returnFocus.focus();
  UI.returnFocus = null;
}

/* ---------- Event delegation (ported) ------------------------------------- */
document.addEventListener('click', (event) => {
  const button = event.target.closest('button');
  if (!button) {
    if (event.target === $('dialogback')) closeDialog();
    return;
  }
  const data = button.dataset;
  if (data.page !== undefined) { state().page = Number(data.page); render(); return; }
  if (data.result) { const id = data.result; closeDialog(); go(id, event.ctrlKey || event.metaKey); return; }
  if (data.go) { go(data.go, event.ctrlKey || event.metaKey); return; }
  if (data.preview) { UI.preview = data.preview; renderPreview(); return; }
  if (data.tab) { switchTab(Number(data.tab)); return; }
  if (data.closeTab) { closeTab(Number(data.closeTab)); return; }
  if (data.view) { view(data.view); return; }
  if (data.filter) { state().filter = data.filter; render(); return; }
  switch (data.act) {
    case 'search': openDialog('search'); break;
    case 'help': openDialog('help'); break;
    case 'close-dialog': closeDialog(); break;
    case 'back': move(-1); break;
    case 'forward': move(1); break;
    case 'theme':
      UI.prefs.dark = !UI.prefs.dark;
      document.body.classList.toggle('dark', UI.prefs.dark);
      syncUrl(true);
      break;
    case 'menu': $('sidebar').classList.toggle('show'); break;
    case 'new-tab': go(data.id || 'w', true); break;
    case 'favorite': {
      storeScroll();
      const id = current();
      UI.prefs.favorites = UI.prefs.favorites.includes(id)
        ? UI.prefs.favorites.filter((x) => x !== id)
        : [...UI.prefs.favorites, id];
      syncUrl(true);
      render();
      toast(UI.prefs.favorites.includes(id) ? 'Guardado en favoritos' : 'Eliminado de favoritos');
      break;
    }
    case 'preview': UI.preview = data.id || current(); renderPreview(); break;
    case 'close-preview': UI.preview = null; renderPreview(); break;
    case 'view-graph': view('graph'); break;
    case 'home-overview': view('overview'); break;
    case 'decision': {
      const reason = $('reason');
      if (!reason || !reason.value.trim()) {
        if (reason) reason.focus();
        toast('Escribe el motivo de tu decisión.');
        break;
      }
      UI.reasons[current()] = reason.value.trim();
      UI.demoStatus[current()] = data.choice;
      delete UI.drafts[current()];
      render();
      toast('Decisión simulada registrada. Sin cambios en ArqUX.');
      break;
    }
  }
});

document.addEventListener('keydown', (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault();
    openDialog('search');
    return;
  }
  if (event.key === 'Escape') {
    if (!$('dialogback').hidden) closeDialog();
    else if (UI.preview) { UI.preview = null; renderPreview(); }
    else $('sidebar').classList.remove('show');
    return;
  }
  if (UI.dialogType === 'search' && !$('dialogback').hidden) {
    if (['ArrowDown', 'ArrowUp'].includes(event.key)) {
      event.preventDefault();
      UI.searchIdx = Math.max(0, Math.min(UI.searchIdx + (event.key === 'ArrowDown' ? 1 : -1), UI.searchItems.length - 1));
      searchRender();
      $('results').querySelector('.active')?.scrollIntoView({ block: 'nearest' });
      return;
    }
    if (event.key === 'Enter' && document.activeElement === $('q') && UI.searchItems[UI.searchIdx]) {
      event.preventDefault();
      const id = UI.searchItems[UI.searchIdx];
      closeDialog();
      go(id);
      return;
    }
  }
  if (!$('dialogback').hidden && event.key === 'Tab') {
    const focusables = [...$('dialogback').querySelectorAll('button,input,textarea')].filter((x) => !x.disabled);
    if (event.shiftKey && document.activeElement === focusables[0]) {
      event.preventDefault();
      focusables.at(-1)?.focus();
    } else if (!event.shiftKey && document.activeElement === focusables.at(-1)) {
      event.preventDefault();
      focusables[0]?.focus();
    }
  }
  if (event.altKey && ['ArrowLeft', 'ArrowRight'].includes(event.key)) {
    event.preventDefault();
    move(event.key === 'ArrowLeft' ? -1 : 1);
  }
});

document.addEventListener('change', (event) => {
  if (event.target.id === 'rowFilter') { state().rowFilter = event.target.value; state().page = 0; render(); }
  if (event.target.id === 'rowQuery') { state().query = event.target.value; state().page = 0; render(); }
});

document.addEventListener('keydown', (event) => {
  if (event.target.id === 'rowQuery' && event.key === 'Enter') {
    state().query = event.target.value;
    state().page = 0;
    render();
    $('rowQuery')?.focus();
  }
});

/* Deep-link & history support: hash encodes entity + view. */
window.addEventListener('hashchange', () => {
  const resolved = parseHash();
  if (!resolved) return;
  if (resolved.id !== current() || resolved.view !== state().view) {
    const t = tab();
    t.stack = t.stack.slice(0, t.pos + 1);
    t.stack.push({ id: resolved.id, view: resolved.view, scroll: 0 });
    t.pos += 1;
    UI.preview = null;
    markRecent(resolved.id);
    render(true);
  }
});
window.addEventListener('popstate', (event) => {
  if (!event.state || event.state.tab === undefined) return;
  const t = UI.tabs.find((x) => x.id === event.state.tab);
  if (!t) return;
  UI.active = event.state.tab;
  t.pos = Math.max(0, Math.min(event.state.pos, t.stack.length - 1));
  UI.preview = null;
  render(true);
});

bootFromUrl();
render(true);
syncUrl(true);

/* C1-B live overlay: when the page is served by `arqux serve-ui` and the
 * bootstrap token is present, hydrate entity state from /api/snapshot —
 * real read-only handlers — and mark the UI "En vivo". When the portal is
 * absent the static snapshot stays; we never invent data. */
async function bootLive() {
  const params = new URLSearchParams(location.search);
  const token = params.get('token');
  if (!token) return;
  try {
    const res = await fetch('/api/snapshot', { headers: { 'X-Arqux-Token': token } });
    if (!res.ok) return;
    // /api/* wraps the handler payload: { tool, ok, data:{...} } — unwrap.
    const payload = await res.json();
    const live = payload && payload.data;
    if (!live || !live.live) return;

    // Rebuild the ENTIRE entity model from the live aggregate — every
    // section (projects, cycles, blueprints, tasks, events, identities,
    // knowledge, governance, sessions, drift) renders real data, not the
    // build-time fixture. buildData() resets D and repopulates.
    buildData(live);

    // Re-render first (it rewrites .snapshotline), then patch the badges so
    // the "En vivo" provenance survives the re-render.
    render(true);

    const when = (live.generated_at || '').replace('T', ' ').slice(0, 19) + 'Z';
    for (const el of document.querySelectorAll('.local')) {
      el.textContent = `En vivo · arqux serve-ui · ${when}`;
    }
    for (const el of document.querySelectorAll('.snapshotline')) {
      const dot = el.querySelector('.dot');
      el.innerHTML = '';
      if (dot) el.appendChild(dot);
      el.append(`En vivo · ${when} · handlers de lectura vía arqux serve-ui · datos reales, sin mutaciones`);
    }
  } catch { /* portal absent -> static snapshot, honestly marked */ }
}
bootLive();
