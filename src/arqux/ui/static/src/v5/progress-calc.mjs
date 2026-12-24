/* progress-calc — avance de la MISMA respuesta de indicators (BLP-007 A · T06).
 * Numerador y denominador salen de ind.blueprints; la lista incluida se
 * informa aparte («K de M incluidos en el detalle»). Sin cobertura → parcial
 * y sin porcentaje global. */

export function cycleProgress(ind, listed = null){
  const b = (ind && ind.blueprints) || {}
  const total = Number.isFinite(b.total) ? b.total : null
  const done = Number.isFinite(b.done) ? b.done : null
  const cancelled = Number.isFinite(b.cancelled) ? b.cancelled : 0
  const partial = total == null || done == null
  const percent = partial || total === 0 ? null : Math.round((done / total) * 100)
  const included = listed == null ? null : listed
  const detailText = included == null || total == null
    ? (included == null ? '' : `${included} incluidos en el detalle`)
    : `${included} de ${total} incluidos en el detalle`
  return {
    done, total, percent, partial, cancelled, included,
    summary: total == null || done == null ? 'Avance no reportado' : `${done} de ${total} finalizados`,
    detailText,
    percentLabel: partial ? '—' : percent + '%'
  }
}
