import { tr as t, language } from './locale.mjs'
import { apiCall, apiPost } from './model.mjs'

const safe = (v) =>
  String(v ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  )
const words = {
  closed: ['Cerrada', 'Closed'],
  check_source: [
    'Comprueba la disponibilidad e integridad de la fuente',
    'Check source availability and integrity',
  ],
  reformulate: [
    'Incorpora la corrección y vuelve a presentar el texto',
    'Incorporate feedback and submit again',
  ],
  compare_change: [
    'Compara el cambio observado con el acuerdo',
    'Compare the observed change with the agreement',
  ],
  recheck_revision: ['Revisa la nueva versión antes de continuar', 'Review the new revision first'],
  observe_outcome: [
    'Contrasta el resultado con la experiencia siguiente',
    'Check the outcome against the next experience',
  ],
  use_governed_route: ['Aplica el criterio por la vía autorizada', 'Apply via the authorized workflow'],
  review_together: ['Revisa la propuesta y sus excepciones', 'Review the proposal and exceptions'],
  behavioral: ['Conducta', 'Behavior'],
  contextual: ['Contexto', 'Context'],
  operational: ['Operación', 'Operations'],
  institutional: ['Normas', 'Standards'],
  evidence: ['Evidencia', 'Evidence'],
  sealed: ['Sello válido', 'Valid seal'],
  registered: ['Coincide con registro', 'Registry matches'],
  untracked: ['Sin referencia', 'No baseline'],
  mismatch: ['Revisar integridad', 'Check integrity'],
  missing: ['Fuente no disponible', 'Source unavailable'],
  open: ['Por revisar', 'For review'],
  agreed: ['Acuerdo pendiente de aplicar', 'Agreed, awaiting change'],
  returned: ['Reformular', 'Revise'],
  dismissed: ['Descartada', 'Dismissed'],
  withdrawn: ['Retirada', 'Withdrawn'],
  verified: ['Cambio observado', 'Change observed'],
  evaluated: ['Evaluada', 'Evaluated'],
  unreadable: ['Revisión ilegible', 'Unreadable review'],
  propose: ['Proponer', 'Propose'],
  amend: ['Reformular', 'Revise'],
  return: ['Pedir ajustes', 'Request changes'],
  agree: ['Acordar criterio', 'Agree on intent'],
  dismiss: ['Descartar', 'Dismiss'],
  assess: ['Evaluar', 'Evaluate'],
  verify: ['Verificar cambio', 'Verify change'],
  withdraw: ['Retirar', 'Withdraw'],
  helped: ['Ayudó', 'Helped'],
  mixed: ['Resultado mixto', 'Mixed'],
  contradicted: ['Contradijo la pauta', 'Contradicted'],
  add: ['Alta', 'Added'],
  retire: ['Retiro', 'Retired'],
  replace: ['Sustitución', 'Replaced'],
  consolidate: ['Consolidación', 'Merged'],
  observation: ['Qué ocurrió', 'What happened'],
  proposal: ['Criterio propuesto', 'Proposed guidance'],
  when: ['Cuándo aplicaría', 'When it applies'],
  exception: ['Excepción', 'Exception'],
  comment: ['Motivo de la decisión', 'Reason for this decision'],
}
const label = (k) => (Object.hasOwn(words, k) ? t(...words[k]) : String(k || ''))
const btn = (op, text, cl = '', value = '') =>
  `<button type="button" class="rd-btn ${cl}" data-rd="${op}" data-value="${safe(value)}">${safe(text)}</button>`
const opt = (v, n, selected) =>
  `<option value="${safe(v)}" ${v === selected ? 'selected' : ''}>${safe(n)}</option>`
const tag = (k) => `<span class="rd-tag rd-${safe(k)}">${safe(label(k))}</span>`
const txt = (head, body) =>
  body ? `<div class="rd-note"><b>${safe(head)}</b><p>${safe(body)}</p></div>` : ''
const date = (v) =>
  v ? new Date(v).toLocaleString(language(), { dateStyle: 'medium', timeStyle: 'short' }) : ''
const sections = ['behavioral', 'contextual', 'operational', 'institutional', 'evidence']
const states = [
  'open',
  'returned',
  'agreed',
  'verified',
  'evaluated',
  'dismissed',
  'withdrawn',
  'unreadable',
]
const line = (item) => (item.line ? ' · L' + item.line : '')
const ref = (item) => `<code>${safe(item.file)}${line(item)} · ${safe(item.revision?.slice(0, 10))}</code>`
const errorText = (e) => {
  const code = String(e.message || e)
    .split(': ')
    .at(-1)
  const reason = {
    STALE_SOURCE: [
      'La fuente cambió. Vuelve a leerla antes de decidir.',
      'The source changed. Read it again.',
    ],
    STALE_REVIEW: [
      'Otra persona modificó la revisión. Actualiza antes de continuar.',
      'The review changed. Refresh first.',
    ],
    PRIVATE_CONTENT: ['Retira los datos sensibles antes de enviar.', 'Remove sensitive information first.'],
    DUPLICATE_REVIEW: ['Esta propuesta ya está en revisión.', 'This proposal is already under review.'],
    CHANGE_NOT_OBSERVED: [
      'Todavía no se detecta un cambio en esta entrada.',
      'No change detected on this entry yet.',
    ],
    INVALID_TEXT: [
      'Usa una sola línea de texto sin caracteres de control.',
      'Use one line without control characters.',
    ],
    'permission-denied': [
      'El rol actual no permite enviar revisiones.',
      'Your role cannot submit reviews.',
    ],
  }
  return Object.hasOwn(reason, code)
    ? t(...reason[code])
    : t(
        'No se pudo completar la operación. Revisa la conexión local y los permisos.',
        'Unable to complete. Check local access and permissions.',
      ) +
        ' · ' +
        code
}

export function mountDesk(getToken, closeMenu) {
  const el = document.createElement('dialog')
  el.id = 'review-desk'
  el.setAttribute('aria-labelledby', 'rd-title')
  document.body.append(el)
  let origin,
    scope,
    mode,
    offset,
    filter,
    query,
    list,
    item,
    selected,
    pin,
    serial = 0,
    posting = false,
    dirty = false
  const $ = (id) => el.querySelector('#rd-' + id)
  const call = (opts) => apiCall(getToken(), 'deliberation', { scope, ...opts })
  const say = (msg, error = false) => {
    $('msg').textContent = msg
    $('msg').classList.toggle('rd-error', error)
  }
  const discard = () =>
    !posting && (!dirty || confirm(t('¿Descartar el texto sin enviar?', 'Discard unsent text?')))
  const back = () => btn('back', t('← Resultados', '← Results'), 'rd-mobile')
  function reset() {
    scope = 'current'
    mode = 'explore'
    offset = 0
    filter = query = ''
    pin = item = list = selected = null
    dirty = false
  }
  function start() {
    reset()
    el.innerHTML = `<header class="rd-top"><div class="rd-logo" aria-hidden="true"><svg width="32" height="34" viewBox="0 0 32 34" fill="none" stroke="currentColor" stroke-width="2.6"><path d="M16 2 29 9v16l-13 7-13-7V9Z"/><path d="M10 17l5 5 8-11" stroke="var(--flow)"/></svg></div><div><p>ARQUX · 1.4.0</p><h1 id="rd-title">${t('Mesa de criterio', 'Review desk')}</h1></div><label>${t('Ámbito', 'Scope')}<select id="rd-scope"></select></label>${btn('reload', t('Actualizar', 'Refresh'))}<button type="button" data-rd="close" class="rd-btn rd-x" aria-label="${t('Cerrar', 'Close')}">×</button></header>
   <div class="rd-nav"><button type="button" data-rd="explore">${t('Explorar fuentes', 'Browse sources')}</button><button type="button" data-rd="reviews">${t('Revisiones', 'Reviews')} <span id="rd-count"></span></button><span id="rd-msg" role="status"></span></div>
   <div class="rd-grid"><aside class="rd-list"><form id="rd-find"><input type="search" id="rd-query" maxlength="200" aria-label="${t('Buscar entradas', 'Search entries')}" placeholder="${t('Buscar en el contenido…', 'Search content…')}"><button class="rd-btn rd-main" id="rd-submit">${t('Buscar', 'Search')}</button><select id="rd-filter" aria-label="${t('Filtrar resultados', 'Filter results')}"></select></form>
   <div id="rd-stat"></div><div id="rd-items"></div><div id="rd-pages"></div></aside>
   <section tabindex="-1" id="rd-detail" aria-label="${t('Detalle', 'Details')}"></section></div>`
    el.classList.remove('rd-reading')
    el.showModal()
    if (!getToken()) {
      $('detail').innerHTML =
        `<h2>${t('Abre el portal local', 'Open the local portal')}</h2><p>${t('Ejecuta arqux ui para consultar tus archivos de gobierno. La captura offline no participa en decisiones.', 'Run arqux ui to inspect live sources. Offline snapshots cannot make decisions.')}</p>`
      el.classList.add('rd-reading')
      el.querySelectorAll('button:not([data-rd="close"]),input,select').forEach((x) => (x.disabled = true))
      return
    }
    load()
  }
  const blank = (msg) => `<div class="rd-blank"><p>${safe(msg)}</p></div>`
  async function load(note = '') {
    const stamp = ++serial
    dirty = false
    item = selected = target = null
    el.classList.remove('rd-reading')
    say(t('Consultando…', 'Loading…'))
    const queue = mode === 'reviews'
    for (const node of el.querySelectorAll('.rd-nav button'))
      node.setAttribute('aria-pressed', node.dataset.rd === mode)
    $('query').hidden = $('submit').hidden = queue
    $('query').value = query
    $('filter').innerHTML =
      opt('', queue ? t('Todos los estados', 'All states') : t('Todos los archivos', 'All files'), filter) +
      (queue ? states : sections).map((k) => opt(k, label(k), filter)).join('')
    for (const k of ['items', 'pages', 'stat', 'detail', 'count']) $(k).replaceChildren()
    try {
      const data = await call({ action: mode, query, layer: filter, offset, limit: 30 })
      if (stamp !== serial) return
      list = data.items
      $('scope').innerHTML = data.scopes
        .map((s) => opt(s.id, s.workspace ? t('Espacio de trabajo', 'Workspace') : s.name, scope))
        .join('')
      const counts = data.states || data.review_counts || {}
      $('count').textContent =
        ['open', 'returned', 'agreed', 'verified'].reduce((sum, k) => sum + (counts[k] || 0), 0) || ''
      const title = queue
        ? t('Revisiones', 'Reviews')
        : filter || query
          ? t('Entradas', 'Entries')
          : t('Archivos', 'Files')
      $('stat').textContent =
        title +
        ' · ' +
        data.total +
        (data.unavailable_total ? ' · ' + data.unavailable_total + t(' sin lectura', ' unavailable') : '')
      $('items').innerHTML =
        list
          .map(
            (r, i) =>
              `<button type="button" class="rd-row" data-rd="pick" data-value="${i}"><small>${safe(label(queue ? r.state : r.layer))}${!queue && r.count != null ? ' · ' + r.count : ''}</small><strong>${safe(queue ? r.proposal || r.id : r.title || r.file.split('/').at(-1))}</strong><span>${safe(r.file)}${line(r)}</span></button>`,
          )
          .join('') || blank(t('Sin coincidencias', 'No matches'))
      $('pages').innerHTML =
        (offset ? btn('prev', t('Anterior', 'Previous')) : '') +
        (offset + list.length < data.total ? btn('next', t('Siguiente', 'Next')) : '')
      $('items').scrollTop = 0
      say(note)
      if (list.length) await pick(0, false)
      else
        $('detail').innerHTML = blank(
          queue
            ? t(
                'No hay revisiones aquí. Abre una fuente para proponer un criterio.',
                'No reviews here. Open a source to propose a change.',
              )
            : t('Cambia el ámbito o los filtros.', 'Try a different scope or filter.'),
        )
    } catch (e) {
      if (stamp === serial) say(errorText(e), true)
    }
  }
  function show(html, focus = true) {
    $('detail').innerHTML = back() + html
    $('detail').scrollTop = 0
    if (focus) {
      el.classList.add('rd-reading')
      $('detail').focus({ preventScroll: true })
    }
  }
  async function pick(i, focus = true, page = 0) {
    const data = list[i]
    if (!data) return
    selected = i
    dirty = false
    const stamp = ++serial
    el.querySelectorAll('.rd-row').forEach((n, j) =>
      n.setAttribute('aria-current', j === i ? 'true' : 'false'),
    )
    show(blank(t('Leyendo fuente…', 'Reading source…')), focus)
    try {
      if (mode === 'reviews') {
        if (data.state === 'unreadable') {
          show(
            blank(
              t('Revisar el recibo local antes de continuar.', 'Check local record before proceeding.'),
            ),
            focus,
          )
          return
        }
        const r = await call({ action: 'reviews', case_id: data.id })
        if (stamp !== serial) return
        target = item = r.items[0]
        review(focus)
        return
      }
      if (data.id) {
        item = data
        point(data, focus)
        return
      }
      const r = await call({ action: 'explore', file: data.file, limit: 30, offset: page })
      if (stamp !== serial) return
      target = item = { ...r.source, points: r.items }
      const a = item.learning
      const evolution = a?.history_total
        ? `<details class="rd-growth"><summary>${t('Evolución de la identidad', 'Identity history')} · ${a.history_total}</summary>${a.reconsider.length ? txt(t('Conviene reconsiderar', 'Reconsider'), a.reconsider.join(', ')) : ''}
       ${a.history.map((v) => `<p><strong>${safe(label(v.action))} · ${safe(v.name)}</strong> ${v.outcome ? tag(v.outcome) : ''}<br><small>${safe(date(v.utc))}</small></p>`).join('')}</details>`
        : ''
      show(
        `${head(item)}${evolution}<div class="rd-tools">${btn('draft', t('Proponer sobre el archivo', 'Propose for file'), 'rd-main')}${btn('copy', t('Copiar referencia', 'Copy reference'))}</div>
      <h3>${t('Puntos de gobierno', 'Governance entries')} · ${r.total}</h3>
      ${r.items.map((p, j) => `<button class="rd-point" type="button" data-rd="point" data-value="${j}"><span>L${p.line}</span><div><strong>${safe(p.title)}</strong>${p.excerpt ? `<p>${safe(p.excerpt)}</p>` : ''}</div><b>›</b></button>`).join('') || blank(t('Solo se ofrece revisión del archivo completo.', 'File-level review only.'))}
      <div class="rd-tools">${page ? btn('entries', t('Anterior', 'Previous'), '', page - 30) : ''}${page + 30 < r.total ? btn('entries', t('Siguiente', 'Next'), '', page + 30) : ''}</div>`,
        focus,
      )
    } catch (e) {
      if (stamp === serial) {
        show(blank(errorText(e)), focus)
        say(t('Lectura incompleta', 'Incomplete read'), true)
      }
    }
  }
  function head(r) {
    return `<div class="rd-tags">${tag(r.layer)}${r.integrity ? tag(r.integrity) : ''}</div><h2>${safe(r.title || r.file.split('/').at(-1))}</h2>${ref(r)}<p class="rd-route">${t('Vía de trabajo', 'Workflow')} · <b>${safe(r.route)}</b></p>`
  }
  function point(r, focus = true) {
    target = r
    const same = pin && pin.file === r.file && pin.id === r.id
    show(
      `${head(r)}${txt(t('Extracto de la fuente', 'Source excerpt'), r.excerpt || t('Consulta el documento antes de decidir.', 'Read the source before deciding.'))}
    ${pin && !same ? `<section class="rd-contrast"><h3>${t('Contrastar con', 'Compare with')} · ${safe(pin.title)}</h3>${ref(pin)}${txt(t('Extracto fijado', 'Pinned excerpt'), pin.excerpt)}${btn('unpin', t('Quitar comparación', 'Remove comparison'))}</section>` : ''}
    <div class="rd-tools">${btn('draft', t('Proponer un cambio', 'Propose a change'), 'rd-main')}${btn(same ? 'unpin' : 'pin', same ? t('Quitar referencia', 'Unpin') : t('Fijar para comparar', 'Pin to compare'))}${btn('copy', t('Copiar referencia', 'Copy reference'))}
    ${item.points ? btn('file', t('Volver al archivo', 'Back to file')) : ''}</div>`,
      focus,
    )
  }
  function review(focus = true) {
    const r = item
    const actions =
      {
        open: ['agree', 'return', 'dismiss'],
        agreed: ['verify', 'return', 'dismiss'],
        returned: ['amend', 'dismiss'],
        verified: ['assess', 'return', 'dismiss'],
      }[r.state] || []
    show(
      `<div class="rd-tags">${tag(r.state)}${tag(r.layer)}${r.outcome ? tag(r.outcome) : ''}</div><h2>${safe(r.title || r.file.split('/').at(-1))}</h2>${ref(r)}
   <p class="rd-route">${safe(r.author)} · ${safe(r.channel)} · ${safe(date(r.updated))}</p>
   ${r.drift ? `<p class="rd-alert">${t('La revisión del archivo cambió. Comprueba la entrada antes de decidir.', 'The file revision changed. Inspect the entry before deciding.')}</p>` : ''}
   ${txt(label('observation'), r.observation)}
   <div class="rd-pair">${txt(t('Texto al proponer', 'Original excerpt'), r.before || t('Archivo completo o entrada sin extracto', 'File or entry without excerpt'))}${txt(label('proposal'), r.proposal)}</div>
   ${r.drift ? txt(t('Extracto actual', 'Current excerpt'), r.current_excerpt) : ''}
   ${txt(label('when'), r.when)}${txt(label('exception'), r.exception)}
   <div class="rd-note"><b>${t('Próximo paso', 'Next step')}</b><p>${safe(label(r.next_step))}</p><code>${safe(r.route)}</code><br><small>${t('Un acuerdo no modifica el archivo. Usa la vía indicada y verifica el resultado.', 'Agreement does not edit the file. Use the workflow and verify its result.')}</small></div>
   <div class="rd-tools">${actions
     .filter(
       (op) =>
         !(
           (op === 'agree' && r.drift) ||
           (op === 'verify' && (!r.drift || !r.point_changed)) ||
           (op === 'assess' && r.drift)
         ),
     )
     .map((op, i) => btn(op, label(op), i === 0 ? 'rd-main' : ''))
     .join('')}${btn('copy', t('Copiar referencia', 'Copy reference'))}</div>
   <h3>${t('Historial', 'History')}</h3><ol class="rd-history">${r.history
     .slice()
     .reverse()
     .map(
       (h) =>
         `<li><b>${safe(label(h.op))}</b> · ${safe(h.actor)} (${safe(h.channel)}) · ${safe(date(h.at))}<p>${safe(h.comment || h.observation)}</p>${h.proposal ? txt(label('proposal'), h.proposal) : ''}</li>`,
     )
     .join('')}</ol>`,
      focus,
    )
  }

  let target
  function draft(op) {
    const r = target
    const fields = (
      op === 'propose' || op === 'amend' ? ['observation', 'proposal', 'when', 'exception'] : []
    ).concat(op !== 'propose' ? ['comment'] : [])
    const warning = t(
      'Se guardará una revisión compartida en este ámbito. El archivo de origen quedará intacto. Evita secretos y datos personales.',
      'Saves a shared review for this scope. The source stays unchanged. Avoid personal data and secrets.',
    )
    show(`<h2>${safe(label(op))} · ${safe(r.title || r.file.split('/').at(-1))}</h2>${ref(r)}
    ${txt(t('Referencia', 'Reference'), r.current_excerpt || r.excerpt || r.proposal)}
    <form id="rd-form" autocomplete="off"><p>${warning}</p>
    ${op === 'assess' ? `<label>${t('Resultado', 'Outcome')}<select required name="outcome"><option value="">${t('Selecciona', 'Choose')}</option>${['helped', 'mixed', 'contradicted'].map((o) => opt(o, label(o))).join('')}</select></label>` : ''}
    ${fields.map((k) => `<label>${safe(label(k))}${['exception', 'when'].includes(k) ? t(' · opcional', ' · optional') : ''}<textarea maxlength="600" rows="${k === 'proposal' ? 3 : 2}" name="${k}" ${['when', 'exception'].includes(k) ? '' : 'required'}>${op === 'amend' && k !== 'comment' ? safe(r[k]) : ''}</textarea></label>`).join('')}
    <label class="rd-check"><input type="checkbox" required>${t('Revisé el alcance y confirmo este registro.', 'I checked the scope and confirm this record.')}</label>
    <div class="rd-tools"><button class="rd-btn rd-main">${safe(label(op))}</button>${btn('cancel', t('Cancelar', 'Cancel'))}</div><p id="rd-error" role="alert"></p></form>`)
    $('form').oninput = () => {
      dirty = true
    }
    $('form').onsubmit = async (e) => {
      e.preventDefault()
      if (posting) return
      const data = Object.fromEntries(new FormData(e.currentTarget))
      const request =
        op === 'propose'
          ? { file: r.file, revision: r.revision, point: r.id || '' }
          : { id: r.id, etag: r.etag }
      if (op === 'amend') request.revision = r.current
      if (['assess', 'verify'].includes(op)) request.current = r.current
      posting = true
      $('form')
        .querySelectorAll('button,textarea,input,select')
        .forEach((b) => (b.disabled = true))
      try {
        const saved = await apiPost(getToken(), 'deliberation', {
          scope,
          review: { op, ...request, ...data, confirm: true },
        })
        mode = 'reviews'
        offset = 0
        filter = query = ''
        dirty = false
        await load(t('Revisión guardada', 'Review saved') + ' · ' + label(saved.state))
        const index = list?.findIndex((row) => row.id === saved.id)
        if (index >= 0) await pick(index)
      } catch (err) {
        if ($('error')) $('error').textContent = errorText(err)
        $('form')
          ?.querySelectorAll('button,textarea,input,select')
          .forEach((b) => (b.disabled = false))
      } finally {
        posting = false
      }
    }
  }
  function close() {
    target = null
    ++serial
    el.close()
    el.replaceChildren()
    reset()
    origin?.focus()
  }
  document.addEventListener('click', (e) => {
    const node = e.target.closest?.('[data-desk-open]')
    if (node && !el.open) {
      origin = node
      if (document.querySelector('#sidebar.open')) {
        closeMenu()
        origin = document.querySelector('.mobilemenu')
      }
      start()
    }
  })
  el.addEventListener('cancel', (e) => {
    e.preventDefault()
    if (discard()) close()
  })
  el.addEventListener('change', (e) => {
    if (e.target === $('scope')) {
      if (!discard()) {
        e.target.value = scope
        return
      }
      scope = e.target.value
      pin = null
      offset = 0
      query = filter = ''
      load()
    } else if (e.target === $('filter')) {
      if (!discard()) {
        e.target.value = filter
        return
      }
      filter = e.target.value
      offset = 0
      load()
    }
  })
  el.addEventListener('submit', (e) => {
    if (e.target !== $('find')) return
    e.preventDefault()
    if (discard()) {
      query = $('query').value.trim()
      offset = 0
      load()
    }
  })
  el.addEventListener('click', async (e) => {
    const node = e.target.closest('[data-rd]')
    if (!node) return
    const op = node.dataset.rd,
      n = Number(node.dataset.value)
    if (!discard()) return
    dirty = false
    if (op === 'close') {
      close()
      return
    }
    if (op === 'reload') {
      load()
      return
    }
    if (op === 'copy') {
      try {
        const row = target || item
        const lookup =
          mode === 'reviews'
            ? { action: 'reviews', case_id: row.id }
            : { action: 'explore', file: row.file }
        await navigator.clipboard.writeText(
          JSON.stringify({
            tool: 'governance_protocol',
            arguments: { ...lookup, scope },
            point: mode === 'reviews' ? row.point || '' : row.id || '',
            revision: row.revision,
          }),
        )
        say(t('Referencia copiada', 'Reference copied'))
      } catch {
        say(t('Copia la ruta visible', 'Copy the visible path'), true)
      }
      return
    }
    if (op === 'back') {
      if ($('form')) pick(selected, false)
      el.classList.remove('rd-reading')
      el.querySelector('[aria-current=true]')?.focus()
      return
    }
    if (['explore', 'reviews'].includes(op)) {
      mode = op
      filter = query = ''
      offset = 0
      load()
      return
    }
    if (op === 'next' || op === 'prev') {
      offset += op === 'next' ? 30 : -30
      load()
      return
    }
    if (op === 'pick' || op === 'file' || op === 'cancel' || op === 'entries') {
      target = null
      pick(op === 'pick' ? n : selected, true, op === 'entries' ? n : 0)
      return
    }
    if (op === 'point') {
      target = { ...item, ...item.points[n] }
      point(target)
      return
    }
    if (op === 'pin' || op === 'unpin') {
      pin = op === 'pin' ? target : null
      say(pin ? t('Referencia fijada. Elige otra entrada.', 'Pinned. Choose another entry.') : '')
      point(target)
      return
    }
    draft(op === 'draft' ? 'propose' : op)
  })
}
