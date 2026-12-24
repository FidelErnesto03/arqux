import {uiText} from './locale.mjs'
import {mindmapSVG, KIND_COL} from './mindmap-canvas.mjs'

/* Tour de onboarding — BLP-005 · §spec.10 / D-6.
 * 5 pasos: qué es el espacio de trabajo → modelo mental (mapa) → qué ve
 * (estado/frescura) → solo lectura → dónde pedir ayuda.
 * Usa el propio portal como ejemplo con un proyecto sintético; el paso del
 * modelo usa MindmapCanvas (BLP-004) y tiene fallback textual accesible.
 * Overlay anclado a selectores estables; si un ancla no existe, centra. */

const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))

/* Proyecto sintético del propio portal (no un dominio ajeno). */
export function modelForest(){
  const ev={id:'ev:demo',name:'Evidencia',kind:'evidencia',klabel:uiText('Evidencia'),slabel:uiText('prueba de cierre'),kids:[],total:0,go:null};
  const task={id:'task:demo',name:'T-1.1',kind:'tarea',klabel:uiText('Tarea'),slabel:uiText('paso del plan'),kids:[ev],total:1,go:null};
  const blp={id:'blp:demo',name:'BLP-001',kind:'blp',klabel:'Blueprint',slabel:uiText('plan con tareas'),kids:[task],total:1,go:null};
  const cyc={id:'cycle:demo',name:'CICLO-01',kind:'ciclo',klabel:uiText('Ciclo'),slabel:uiText('periodo de trabajo'),kids:[blp],total:1,go:null};
  return [{id:'proj:demo',name:'mi-proyecto',kind:'proyecto',klabel:uiText('Proyecto'),slabel:uiText('espacio de trabajo'),kids:[cyc],total:1,go:null,root:true}];
}

export function modelSvg(label=uiText('Modelo mental ArqUX')){return mindmapSVG(modelForest(),{label,preset:'all',mind:'tour'})}

export function modelLegend(){
  const kinds=['proyecto','ciclo','blp','tarea','evidencia']
  const names={proyecto:()=>uiText('Proyecto'),ciclo:()=>uiText('Ciclo'),blp:'Blueprint',tarea:()=>uiText('Tarea'),evidencia:()=>uiText('Evidencia')}
  return kinds.map(k=>`<span><i style="background:${KIND_COL[k]}"></i>${esc(String(typeof names[k]==='function'?names[k]():names[k]))}</span>`).join('')
}

export function modelFallback(){
  return `<details class="mind-fallback"><summary>${esc(uiText('Vista de texto accesible — modelo mental'))}</summary><ul class="mind-tree"><li>mi-proyecto (${esc(uiText('Proyecto'))})<ul><li>CICLO-01 (${esc(uiText('Ciclo'))})<ul><li>BLP-001 (Blueprint)<ul><li>T-1.1 (${esc(uiText('Tarea'))})<ul><li>${esc(uiText('Evidencia'))}</li></ul></li></ul></li></ul></li></ul></li></ul></details>`
}

export function modelBlock(){
  return `<div class="mind-wrap tour-model"><div class="mind-scroll tour-model-scroll">${modelSvg()}</div><div class="mlegend">${modelLegend()}</div>${modelFallback()}</div>`
}

/* 5 pasos del tour. `anchor` selectores estables del portal; `fallback` si falta. */
export function tourSteps(){
  return [
    {id:'proyecto',title:()=>uiText('Qué es el espacio de trabajo'),body:()=>uiText('Cada proyecto es un espacio de trabajo con su gobierno: ciclos, blueprints (BLP), tareas y evidencia. La barra lateral te lleva por las secciones del portal.'),anchor:'#sidebar'},
    {id:'modelo',title:()=>uiText('El modelo mental'),body:()=>uiText('Todo ArqUX se lee igual: un proyecto contiene ciclos; un ciclo contiene blueprints (planes); un blueprint contiene tareas; una tarea se cierra con evidencia.'),anchor:'#content',mind:true,wide:true},
    {id:'estado',title:()=>uiText('Qué ves aquí'),body:()=>uiText('Cada entidad muestra su estado con icono + texto (nunca solo color) y la frescura de la lectura vive en un único indicador en la barra superior.'),anchor:'#sourceBadge'},
    {id:'solo-lectura',title:()=>uiText('Solo lectura'),body:()=>uiText('El portal observa y consulta; no modifica el gobierno. Las acciones de escritura se hacen desde ArqUX con autorización.'),anchor:'#inspector'},
    {id:'ayuda',title:()=>uiText('Dónde pedir ayuda'),body:()=>uiText('Abre Ayuda (?) para atajos y navegación, o vuelve a la guía de primeros pasos y a este tour cuando quieras.'),anchor:'[data-act="help"]'}
  ]
}

let state=null

function panelHtml(step,i,total){
  return `<div class="tour-head"><div class="eyebrow">${esc(uiText('Tour guiado'))} · ${esc(uiText('Paso'))} ${i+1}/${total}</div><button class="btn-icon" data-tour-act="close" aria-label="${esc(uiText('Cerrar'))}" type="button">×</button></div>`
    +`<h2 id="tourTitle">${esc(step.title())}</h2><p>${esc(step.body())}</p>`
    +(step.mind?modelBlock():'')
    +`<div class="tour-actions"><button class="btn-ghost" data-tour-act="prev" type="button" ${i===0?'disabled':''}>${esc(uiText('Anterior'))}</button><span class="tiny muted">${i+1} / ${total}</span><button class="btn-primary" data-tour-act="next" type="button">${esc(i===total-1?uiText('Terminar'):uiText('Siguiente'))}</button></div>`
}

function place(){
  if(!state)return
  const {layer,panel,spot,steps,i}=state,anchor=steps[i].anchor
  let target=null
  try{target=document.querySelector(anchor)}catch{}
  const r=target&&target.isConnected?target.getBoundingClientRect():null
  const vw=window.innerWidth,vh=window.innerHeight
  if(r&&(r.width||r.height)){
    const pad=6,x=Math.max(4,Math.min(vw-4,r.left-pad)),y=Math.max(4,Math.min(vh-4,r.top-pad))
    const w=Math.min(vw-8,Math.max(8,r.width+pad*2)),h=Math.min(vh-8,Math.max(8,r.height+pad*2))
    spot.hidden=false;spot.style.left=x+'px';spot.style.top=y+'px';spot.style.width=w+'px';spot.style.height=h+'px'
    const pr=panel.getBoundingClientRect()
    let px=Math.min(vw-pr.width-12,Math.max(12,r.left)),py=r.bottom+12
    if(py+pr.height>vh-12)py=Math.max(12,r.top-pr.height-12)
    panel.style.left=px+'px';panel.style.top=py+'px'
  }else{
    spot.hidden=true
    panel.style.left=Math.max(12,(vw-panel.offsetWidth)/2)+'px';panel.style.top=Math.max(12,(vh-panel.offsetHeight)/2)+'px'
  }
}

function render(){
  if(!state)return
  const {panel,steps,i}=state
  panel.className='tour-panel'+(steps[i].wide?' wide':'')
  panel.innerHTML=panelHtml(steps[i],i,steps.length)
  place()
  const first=panel.querySelector('[data-tour-act="next"]');if(first)first.focus()
}

function onKey(ev){
  if(!state)return
  if(ev.key==='Escape'){ev.preventDefault();closeTour();return}
  if(ev.key==='ArrowRight'){ev.preventDefault();move(1);return}
  if(ev.key==='ArrowLeft'){ev.preventDefault();move(-1);return}
  if(ev.key==='Tab'){const f=[...state.panel.querySelectorAll('button,[href],input,select,textarea')].filter(x=>!x.disabled);if(!f.length)return;const first=f[0],last=f[f.length-1];if(ev.shiftKey&&document.activeElement===first){ev.preventDefault();last.focus()}else if(!ev.shiftKey&&document.activeElement===last){ev.preventDefault();first.focus()}}
}

function move(d){
  if(!state)return
  const next=state.i+d
  if(next<0)return
  if(next>=state.steps.length){closeTour();return}
  state.i=next;render()
}

export function closeTour(){
  if(!state)return
  window.removeEventListener('keydown',onKey,true)
  window.removeEventListener('resize',place)
  state.layer.remove()
  const prev=state.prevFocus;state=null
  if(prev&&prev.focus)try{prev.focus()}catch{}
}

export function startTour(){
  if(state)return
  const layer=document.createElement('div')
  layer.className='tour-layer'
  layer.innerHTML='<div class="tour-spot" hidden></div><div class="tour-panel" role="dialog" aria-modal="true" aria-labelledby="tourTitle"></div>'
  document.body.appendChild(layer)
  const panel=layer.querySelector('.tour-panel'),spot=layer.querySelector('.tour-spot')
  state={layer,panel,spot,steps:tourSteps(),i:0,prevFocus:document.activeElement}
  layer.addEventListener('click',ev=>{
    const b=ev.target.closest?.('[data-tour-act]');if(!b)return
    const act=b.dataset.tourAct
    if(act==='close')closeTour();else if(act==='next')move(1);else if(act==='prev')move(-1)
  })
  window.addEventListener('keydown',onKey,true)
  window.addEventListener('resize',place)
  render()
}
