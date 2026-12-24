import {uiText} from './locale.mjs'

/* StateMap — §spec.7 (BLP-006 ajuste fino derivado de E-1).
 * Anillo de estado + progreso (%) + hechos clave (avance, bloqueados, estado)
 * comunicados con icono + texto (nunca solo color). Sustituye la lectura de
 * chips/gmeta crudos para responder «¿cómo va el ciclo/BLP?» de un vistazo.
 * Función pura: devuelve HTML; el porcentaje se calcula en la vista con los
 * indicadores ya existentes (misma fuente que indicators.*).
 */

const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))

export function stateMap({percent=null,done=null,total=null,blocked=null,blockedLabel='',label='',status=null,unit='' }={}){
  const p=Number.isFinite(percent)?Math.max(0,Math.min(100,Math.round(percent))):null
  const r=46,c=2*Math.PI*r,dash=p==null?0:c*p/100
  const center=p==null?'—':p+'%'
  const parts=[`${label||uiText('Estado')}: ${center}`]
  if(total!=null)parts.push(`${uiText('Avance')} ${done??0}/${total}${unit}`)
  if(blocked!=null)parts.push(`${blockedLabel||uiText('Bloqueados')}: ${blocked}`)
  if(status?.label)parts.push(`${status.label}`)
  const statusArg=status?{cls:status.cls||'',label:status.label,icon:status.icon||'•'}:null
  return `<div class="state-map" role="img" aria-label="${esc(parts.join(' · '))}">`
    +`<svg viewBox="0 0 120 120" aria-hidden="true"><circle class="sm-bg" cx="60" cy="60" r="${r}"></circle>`
    +(p==null?'':`<circle class="sm-ring" cx="60" cy="60" r="${r}" stroke-dasharray="${c.toFixed(2)}" stroke-dashoffset="${(c-dash).toFixed(2)}" transform="rotate(-90 60 60)"></circle>`)
    +`<text class="sm-num" x="60" y="60" text-anchor="middle">${esc(center)}</text>`
    +(label?`<text class="sm-lbl" x="60" y="78" text-anchor="middle">${esc(label)}</text>`:'')
    +`</svg><div class="sm-facts">`
    +(total!=null?`<span class="sm-fact"><span class="pill-ico" aria-hidden="true">✓</span>${esc(uiText('Avance'))}: <b>${esc(done??0)} / ${esc(total)}${esc(unit)}</b></span>`:'')
    +(blocked!=null?`<span class="sm-fact ${Number(blocked)>0?'bad':'ok'}"><span class="pill-ico" aria-hidden="true">${Number(blocked)>0?'✕':'✓'}</span>${esc(blockedLabel||uiText('Bloqueados'))}: <b>${esc(blocked)}</b></span>`:'')
    +(statusArg?`<span class="pill ${esc(statusArg.cls)}"><span class="pill-ico" aria-hidden="true">${esc(statusArg.icon)}</span>${esc(statusArg.label)}</span>`:'')
    +`</div></div>`
}
