import {uiText} from './locale.mjs'

/* Estados didácticos unificados — BLP-005 · §spec.6.
 * UN solo modelo de estados reutilizable por vista:
 *   loading → skeleton de altura reservada (no desplaza, no banner)
 *   vacío   → .empty-state: icono + qué es + acción sugerida (nunca «Sin X»)
 *   error   → aviso inline en el panel + Reintentar (.btn-secondary)
 *   fresco  → FreshnessIndicator único (BLP-001)
 * WCAG: estado nunca solo por color — icono + texto (+ .pill con etiqueta).
 */

const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))

export const STATE_ICON=Object.freeze({
  loading:'◌', empty:'◈', error:'!', ok:'✓', info:'i', warn:'▲', pending:'…'
})

/* loading: reserva la altura del contenido con líneas skeleton + etiqueta
 * accesible (aria-busy + texto sr). No inserta/quita bloques que empujen. */
export function skeleton({lines=3,label=uiText('Cargando…'),minH=110}={}){
  const widths=[92,74,86,62,78]
  const rows=Array.from({length:Math.max(1,lines)},(_,i)=>`<span class="sk sk-line" style="width:${widths[i%widths.length]}%"></span>`).join('')
  return `<div class="state-skeleton" role="status" aria-live="polite" aria-busy="true" style="min-height:${Number(minH)||110}px"><span class="sr">${esc(label)}</span>${rows}</div>`
}

/* vacío didáctico: icono + título (qué es) + explicación + acción sugerida. */
export function emptyState({icon=STATE_ICON.empty,title,what,actionLabel,actionAttrs='',actionHref,actionClass='btn-secondary'}={}){
  const t=title||uiText('Sin datos en esta sección')
  const w=what||uiText('Esta sección reúne los elementos de este ámbito. Cuando el ámbito reporte datos aparecerán aquí.')
  const action=actionHref
    ? `<a class="${esc(actionClass)}" ${actionAttrs} href="${esc(actionHref)}">${esc(actionLabel||uiText('Ver más'))}</a>`
    : actionLabel
      ? `<button class="${esc(actionClass)}" type="button" ${actionAttrs}>${esc(actionLabel)}</button>`
      : ''
  return `<div class="empty-state" role="status"><span class="eico" aria-hidden="true">${esc(icon)}</span><p class="empty-title">${esc(t)}</p><p class="empty-what">${esc(w)}</p>${action}</div>`
}

/* error inline en el panel afectado + reintentar. Sin banner global. */
export function inlineError({title=uiText('Lectura no disponible'),message='',retryKey='',retryLabel=uiText('Reintentar'),retryAttrs=''}={}){
  const retry=retryKey
    ? `<button class="btn-secondary" type="button" data-retry="${esc(retryKey)}">${esc(retryLabel)}</button>`
    : retryAttrs ? `<button class="btn-secondary" type="button" ${retryAttrs}>${esc(retryLabel)}</button>` : ''
  return `<div class="state-error" role="alert"><span class="state-ico" aria-hidden="true">${esc(STATE_ICON.error)}</span><div class="state-error-body"><b>${esc(title)}</b>${message?` <span>${esc(message)}</span>`:''}</div>${retry}</div>`
}

/* pill con icono + texto: el estado nunca depende solo del color. */
export function statePill({icon=STATE_ICON.info,label='',cls=''}={}){
  return `<span class="pill ${esc(cls)}"><span class="pill-ico" aria-hidden="true">${esc(icon)}</span>${esc(label)}</span>`
}

/* Componente de estados unificado: un solo punto de entrada por estado. */
export function stateView(state,opts={}){
  if(state==='loading')return skeleton(opts)
  if(state==='empty')return emptyState(opts)
  if(state==='error')return inlineError(opts)
  if(state==='pill')return statePill(opts)
  return opts.html||''
}
