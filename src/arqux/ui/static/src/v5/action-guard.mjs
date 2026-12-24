/* action-guard — alcance, vigencia, confirmación y verificación de acciones
 * gobernadas (BLP-007 A · T05). No deduce permisos del estado visual: usa el
 * estado efectivo y la disponibilidad declarada por el servidor. */

export const ACTION_EFFECT = Object.freeze({
  'run.heartbeat': {label: 'Latido', effect: 'Renueva la señal de vida de la ejecución sin cambiar su estado.'},
  'run.pause': {label: 'Pausar', effect: 'Pausa la ejecución; deja de avanzar hasta reanudarla.'},
  'run.resume': {label: 'Reanudar', effect: 'Reanuda una ejecución en pausa.'},
  'run.close': {label: 'Cerrar ejecución', effect: 'Cierra la ejecución y libera su trabajo.'},
  'run.release': {label: 'Liberar ejecución', effect: 'Libera el lease de la ejecución.'},
  'room.close': {label: 'Cerrar ROOM', effect: 'Cierra la sala compartida a nuevos mensajes.'}
})

export function effectiveStatus(run){
  if (!run) return 'unknown'
  return run.effective_status || run.status || 'unknown'
}

/* Disponibilidad: si el servidor declara available_actions se respeta;
 * si no, se deriva del estado EFECTIVO (nunca del registrado). */
export function availableActions(run){
  if (!run) return []
  if (Array.isArray(run.available_actions)) return run.available_actions
  const st = effectiveStatus(run)
  if (st === 'active') return ['run.heartbeat', 'run.pause', 'run.close', 'run.release']
  if (st === 'paused') return ['run.resume', 'run.close', 'run.release']
  if (st === 'stale') return ['run.close', 'run.release']
  if (st === 'closed' || st === 'released') return []
  return []
}

export function isAvailable(action, run){
  return availableActions(run).includes(action)
}

export function confirmSummary({action, project, object, target}){
  const meta = ACTION_EFFECT[action] || {label: action, effect: 'Efecto no documentado por la fuente.'}
  return {
    operation: action, label: meta.label, effect: meta.effect,
    project: project || '—', object: object || target || '—',
    prompt: `${meta.label} (${action}) · proyecto ${project || '—'} · objeto ${object || target || '—'} · ${meta.effect}`
  }
}

export function verifyActionResult(res){
  if (!res || typeof res !== 'object') return {ok: false, verified: false, message: 'Sin respuesta del servidor'}
  if (res.ok === true) return {ok: true, verified: true, result: res, message: 'Resultado confirmado por el servidor'}
  return {ok: false, verified: false, result: res, message: res.error || res.code || 'Acción rechazada o no verificada'}
}
