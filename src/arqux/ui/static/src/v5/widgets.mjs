import {group,modify,copy} from './state.mjs'
import {tr} from './locale.mjs'

const el=(tag,cls='')=>{const x=document.createElement(tag);x.className=cls;return x}
const txt=(tag,label,cls='')=>{const x=el(tag,cls);x.textContent=label;return x}
const safe=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'')
const byId=id=>document.getElementById(id)
const cardSelector='.panel,.donutcard,.donut-card,.metric,.knowledge-stage,.blp-prog,.sref,.idfact,.fact,[data-widget],.gatchip,.summaryrow'
const labelSelector='.label,h2,h3,.eyebrow,.small,b,span'
const fixed='.gcard,.blp-summary,.attnstrip,[data-fixed],.identity-edit,.credential-form,.cred-form,.grant-form'
const nested='.metrics,.donuts,.knowledge-circuit,.sessionref,.facts,.gateconds,.blp-proglist,.identity-card-grid,[data-indicators]'
const validMain=x=>!x.matches(fixed)&&!x.closest('form,.md-body,.raw,.contract-section-body,pre,.credential-form')
const stableHash=text=>{
  let h=2166136261
  const s=String(text||'')
  for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}
  return (h>>>0).toString(36).slice(0,9)||'x'
}

/* ==== Empaquetado masonry (sin huecos entre widgets) ====
 * Las secciones se posicionan en la columna más corta en lugar de alinearse
 * por filas de grid — la fila fija era la causa de los espacios inutilizados
 * (un widget alto estiraba toda la fila). .wb-packing activa posición absoluta
 * vía --mx/--my/--mw; sin JS o con 1 columna el grid CSS normal sigue activo.
 * Los elementos de ancho completo (wide, charts, context…) cruzan columnas.
 * El orden del DOM (y del usuario) se conserva: solo cambian las coordenadas. */
const packFullSel='.wb-wide,.span-full,.wb-grid,.wb-flow,.wb-context,.wb-activity,[data-chart],.sessions,.knowledge-capabilities'
const packedBound=new WeakSet()
function packGrid(grid){
  if(!grid.isConnected)return
  const kids=[...grid.children].filter(k=>!k.hidden&&k.nodeType===1)
  const W=grid.clientWidth
  const gap=parseFloat(getComputedStyle(grid).rowGap)||16
  const cols=Math.max(1,Math.min(4,Math.floor((W+gap)/(480+gap))))
  if(cols<2||kids.length<2){
    grid.classList.remove('wb-packing');grid.style.height=''
    for(const k of grid.children){k.style.removeProperty('--mx');k.style.removeProperty('--my');k.style.removeProperty('--mw')}
    return
  }
  grid.classList.add('wb-packing')
  const colW=Math.floor((W-(cols-1)*gap)/cols)
  const full=k=>kids.length===1||k.matches(packFullSel)||k.dataset.widget==='knowledge-explorer'||(k.dataset.widget==='map'&&!!k.querySelector?.('.mind-wrap'))
  for(const k of kids){
    k.style.setProperty('--mw',(full(k)?W:colW)+'px')
    k.style.setProperty('--mx','0px');k.style.setProperty('--my','0px')
  }
  const ys=Array(cols).fill(0),counts=Array(cols).fill(0)
  const pos=[],colItems=Array.from({length:cols},()=>[])
  const shortest=()=>{let c=0;for(let i=1;i<cols;i++)if(ys[i]<ys[c]-0.5||(Math.abs(ys[i]-ys[c])<=0.5&&counts[i]<counts[c]))c=i;return c}
  for(const k of kids){
    const h=k.offsetHeight
    if(full(k)){
      const y=Math.max(...ys)
      pos.push({k,x:0,y,w:W})
      ys.fill(y+h+gap)
    }else{
      const c=shortest()
      pos.push({k,x:c*(colW+gap),y:ys[c],w:colW,col:c})
      ys[c]+=h+gap;counts[c]++;colItems[c].push(pos[pos.length-1])
    }
  }
  /* Backfill del último widget de la cola: si queda un hueco por encima de él
   * en otra columna (espacio muerto hasta su posición actual), sube a rellenarlo
   * sin solaparse con nada — el DOM no cambia de orden. */
  {
    const last=pos[pos.length-1]
    if(last&&last.w<W){
      const h=last.k.offsetHeight,src=last.col
      for(let c=0;c<cols;c++){
        if(c===src)continue
        const colEnd=colItems[c].length?colItems[c][colItems[c].length-1].y+colItems[c][colItems[c].length-1].k.offsetHeight+gap:0
        if(colEnd<last.y-0.5&&colEnd+h<=last.y+0.5){
          last.x=c*(colW+gap);last.y=colEnd;last.col=c
          colItems[src].pop();colItems[c].push(last)
          ys[src]-=h+gap;ys[c]=colEnd+h+gap
          break
        }
      }
    }
  }
  for(const p of pos){p.k.style.setProperty('--mx',p.x+'px');p.k.style.setProperty('--my',p.y+'px')}
  grid.style.height=Math.max(0,Math.max(...ys)-gap)+'px'
}
function schedulePack(grid){
  if(typeof requestAnimationFrame==='undefined'){packGrid(grid);return}
  cancelAnimationFrame(grid._packRaf||0)
  grid._packRaf=requestAnimationFrame(()=>packGrid(grid))
}
function bindPacking(grid){
  if(typeof ResizeObserver==='undefined'||packedBound.has(grid))return
  packedBound.add(grid)
  const ro=new ResizeObserver(()=>schedulePack(grid))
  ro.observe(grid)
  for(const k of grid.children)ro.observe(k)
  schedulePack(grid)
}
export function layoutName(st,e){
  const type=e?.scope?.kind==='inventory'?'inventory-'+e.scope.collection:
    st.id.startsWith('p:')?'project':st.id.startsWith('blp:')?'blueprint':st.id.split(':')[0]
  const view=type==='knowledge'?st.knowledgeTab||'circuito':type==='trace'?st.traceTab||'eventos':st.view
  return safe(type+'.'+(view||'overview')).slice(0,55)||'detail'
}
export function widgetController({preferences,onSave,refresh,speak,onExit}){
  let originScroll=0,catalog=[],draft=null,original=null,origin=null,drag=null,layout='',selectedGroup=''
  let mode='',directDrag=null,armed=null,directKeyHandler=null,dialogTab=null,pageTab=null
  const legacyPrefs=Object.create(null)
  const editor=byId('arrange'),list=byId('widgetList'),trigger=byId('customize')

  function renderGroup(key,nodes,title,grid,kind){
    if(!nodes.length)return
    const seen=new Set(), items=new Map()
    nodes.forEach((node,i)=>{
      const label=node.dataset.label||node.querySelector(labelSelector)?.textContent.trim().split(' · ')[0]||title
      const target=node.dataset.go||node.dataset.view
      const base=node.dataset.widget||node.dataset.unit||
        (target&&/^[a-z][a-z-]{1,29}$/.test(target)?'route-'+target:
          'auto-'+stableHash((label||title||'widget')+'|'+(node.className||'')))
      let id=base
      for(let j=2;seen.has(id);j++)id=base+'-'+j
      seen.add(id)
      items.set(id,{node,label:label.slice(0,75)})
    })
    const offered=Array.from(items.keys())
    const raw=preferences().groups[key]||{}
    const mapLegacy=id=>{
      if(items.has(id))return id
      const m=/^slot-(\d+)$/.exec(String(id))
      if(m){const j=Number(m[1]);return j>=0&&j<offered.length?offered[j]:id}
      return id
    }
    const migrated={
      order:(Array.isArray(raw.order)?raw.order:[]).map(mapLegacy),
      hidden:(Array.isArray(raw.hidden)?raw.hidden:[]).map(mapLegacy),
      wide:(Array.isArray(raw.wide)?raw.wide:[]).map(mapLegacy),
      collapsed:(Array.isArray(raw.collapsed)?raw.collapsed:[]).map(mapLegacy),
    }
    const pref=group(migrated,offered)
    legacyPrefs[key]=pref
    catalog.push({key,title,items,kind,grid})
    grid.classList.add('wb-grid','wb-'+kind)
    grid.dataset.group=key
    let n=0
    for(const id of pref.order){
      const row=items.get(id)
      if(!row)continue
      const {node,label}=row
      node.dataset.unit=id
      if(!node.dataset.widget)node.dataset.widget=id
      node.classList.add('wb-unit')
      node.classList.toggle('wb-wide',pref.wide.includes(id))
      node.hidden=pref.hidden.includes(id)
      if(!node.hidden)n++
      if(kind==='sections'&&pref.collapsed.includes(id)&&!node.hidden){
        const b=txt('button','▸ '+label,'wb-resume')
        b.type='button';b.setAttribute('aria-expanded','false')
        b.onclick=()=>{const p=copy(preferences());p.groups[key]=modify(pref,id,'collapsed');onSave(p)}
        grid.append(b);node.hidden=true
      }
      grid.append(node)
    }
    if(!n){
      const recover=txt('button',tr('Recuperar elementos ocultos','Restore hidden items'),'button wb-wide')
      recover.onclick=()=>open(key);grid.append(recover)
    }
    if(kind==='sections')bindPacking(grid)
  }
  function mount(root,st,e){
    catalog=[];layout=layoutName(st,e);Object.keys(legacyPrefs).forEach(k=>delete legacyPrefs[k])
    trigger.hidden=true
    if(st.identityEdit||st.credForm||st.credConfirm)return
    const bases=[...root.querySelectorAll('[role=tabpanel]')].filter(n=>!root.contains(n.parentElement.closest('[role=tabpanel]')))
    const body=bases[0]||root
    const sections=[]
    function collect(box){
      for(const child of [...box.children]){
        if(child.matches(fixed))continue
        if(child.matches('.grid.columns,.grid.split,.grid.compare')&&!child.matches('.knowledge-capabilities')){
          for(const col of [...child.children]){
            if(col.matches('.panel'))sections.push(col)
            else if(col.matches('div')&&col.children.length&&[...col.children].every(c=>c.matches('.panel,details,[data-widget]')))sections.push(...col.children)
            else if(col.children.length)sections.push(col)
          }
          child.dataset.cleanup='1'
        }else if(child.matches('.panel,[data-widget],.grid.metrics,.donuts,.knowledge-circuit,details.panel,.knowledge-capabilities'))sections.push(child)
      }
    }
    if(['credentials','contract','relations','content'].includes(st.view)){sections.push(...body.querySelectorAll('.wb-context,.wb-jumps'))}else collect(body)
    const valid=sections.filter(n=>validMain(n)&&!n.querySelector('input[type=password]'))
    const candidates=[...root.querySelectorAll(nested)].filter(x=>!x.closest('.md-body,form,.contract-section-body,.raw,pre'))
    let j=0
    for(const grid of candidates){
      const nodes=[...grid.children].filter(n=>n.matches(cardSelector)&&validMain(n))
      if(!nodes.length)continue
      const owner=grid.closest('[data-widget]')?.dataset.widget
      const token=grid.dataset.indicators||[owner,Array.from(grid.classList).find(k=>k!=='grid'&&k!=='section')||'metrics'].filter(Boolean).join('-')
      let key=layout+'.'+safe(token).slice(0,24)
      const stem=key
      while(catalog.some(c=>c.key===key))key=stem+'-'+(++j)
      const label=grid.dataset.label||grid.closest('.panel')?.querySelector('h2')?.textContent.trim().split(' · ')[0]||tr('Indicadores','Indicators')
      grid.dataset.label=label
      renderGroup(key,nodes,label,grid,'metrics')
    }
    if(valid.length){
      const grid=el('div')
      const first=valid[0].closest('[data-cleanup]')||valid[0]
      first.before(grid)
      renderGroup(layout+'.sections',valid,tr('Secciones','Sections'),grid,'sections')
      for(const c of body.querySelectorAll('[data-cleanup]'))if(!c.textContent.trim())c.remove()
    }
    trigger.hidden=!catalog.length
    trigger.textContent=tr('Personalizar','Customize')
    const count=catalog.reduce((sum,c)=>sum+[...c.items.keys()].filter(id=>preferences().groups[c.key]?.hidden?.includes(id)).length,0)
    if(count)trigger.textContent+=' · '+count+' '+tr('ocultos','hidden')
  }
  function setModeTabs(m){
    if(dialogTab){dialogTab.classList.toggle('active',m==='modal');dialogTab.setAttribute('aria-selected',String(m==='modal'))}
    if(pageTab){pageTab.classList.toggle('active',m==='direct');pageTab.setAttribute('aria-selected',String(m==='direct'))}
  }
  function open(key){
    if(!catalog.length||draft)return
    originScroll=byId('content')?.scrollTop||0;document.body.classList.add('arranging');origin=document.activeElement
    const source=copy(preferences())
    original=source;draft=copy(original)
    selectedGroup=key||catalog[catalog.length-1].key
    mode='modal';setModeTabs('modal')
    editor.hidden=false;document.querySelector('.app').inert=true
    for(const c of catalog)draft.groups[c.key]=group(legacyPrefs[c.key]||draft.groups[c.key],[...c.items.keys()])
    byId('wg-message').textContent=''
    paint();byId('wg-select').focus()
  }
  function enterDirect(){
    if(!draft||mode==='direct')return
    mode='direct';setModeTabs('direct')
    if(editor)editor.hidden=true
    document.body.classList.remove('arranging');document.body.classList.add('wb-direct-editing')
    const app=document.querySelector('.app');if(app)app.inert=false
    preview('',null)
    createDirectBar();decorateDirect()
    directKeyHandler=ev=>directDocumentKeydown(ev)
    document.addEventListener('keydown',directKeyHandler,true)
    updateDirectMessage(tr('Edición directa: arrastra un asa o enfoca un asa y pulsa Enter/Espacio; flechas mueven, Escape cancela.','Direct edit: drag a handle or focus one and press Enter/Space; arrows move, Escape cancels.'))
    const h=[...document.querySelectorAll('.wb-drag-handle')].find(x=>x.getClientRects().length)
    h?.focus({preventScroll:true})
  }
  function close(commit=false){
    if(mode==='direct'){closeDirect(commit);return}
    const value=draft
    document.body.classList.remove('arranging');if(editor)editor.hidden=true;document.querySelector('.app').inert=false
    draft=null;drag=null;mode='';setModeTabs('modal');list.replaceChildren()
    if(commit)onSave(value,original)
    else refresh()
    const content=byId('content');if(content)content.scrollTop=originScroll
    ;(origin?.isConnected?origin:trigger)?.focus({preventScroll:true})
    if(typeof onExit==='function')onExit()
  }
  function closeDirect(commit){
    if(mode!=='direct')return
    const value=draft,old=original
    cleanupDirectMode()
    draft=null;drag=null;mode='';selectedGroup=''
    if(commit)onSave(value,old)
    else refresh()
    const content=byId('content');if(content)content.scrollTop=originScroll
    ;(origin?.isConnected?origin:trigger)?.focus({preventScroll:true})
    if(typeof onExit==='function')onExit()
  }
  function cleanupDirectDrag(){
    if(!directDrag)return
    const {handle,pointerId,sourceNode,targetEl}=directDrag
    try{
      handle.removeEventListener('pointermove',onDirectPointerMove)
      handle.removeEventListener('pointerup',onDirectPointerUp)
      handle.removeEventListener('pointercancel',onDirectPointerCancel)
      handle.removeEventListener('lostpointercapture',onDirectPointerCancel)
      if(handle.hasPointerCapture?.(pointerId))handle.releasePointerCapture(pointerId)
    }catch{}
    if(sourceNode)sourceNode.classList.remove('wb-drag-source')
    if(targetEl)targetEl.classList.remove('wb-drop-before','wb-drop-after')
    directDrag=null;document.body.classList.remove('wb-dragging')
  }
  function cleanupDirectMode(){
    cleanupDirectDrag()
    if(directKeyHandler){document.removeEventListener('keydown',directKeyHandler,true);directKeyHandler=null}
    document.querySelectorAll('.wb-drag-handle').forEach(x=>x.remove())
    document.querySelectorAll('.wb-direct-unit').forEach(x=>x.classList.remove('wb-direct-unit','wb-drag-source','wb-drop-before','wb-drop-after','wb-selected'))
    const bar=byId('wb-direct-bar');if(bar)bar.remove()
    document.body.classList.remove('wb-direct-editing','wb-dragging','arranging')
    armed=null;directDrag=null;setModeTabs('modal')
    if(editor)editor.hidden=true
    const app=document.querySelector('.app');if(app)app.inert=false
    list.replaceChildren()
  }
  function directDocumentKeydown(ev){
    if(mode!=='direct')return
    if(ev.key!=='Escape')return
    if(directDrag){
      const id=directDrag.id
      cleanupDirectDrag();focusDirectHandle(id)
      updateDirectMessage(tr('Arrastre cancelado.','Drag cancelled.'))
      ev.preventDefault();ev.stopImmediatePropagation();return
    }
    if(armed){clearArmed();ev.preventDefault();ev.stopImmediatePropagation();return}
    closeDirect(false);ev.preventDefault();ev.stopImmediatePropagation()
  }
  function clearArmed(msg){
    if(!armed)return
    const {handle}=armed
    handle.classList.remove('wb-armed');handle.setAttribute('aria-pressed','false')
    armed=null
    if(mode==='direct')updateDirectMessage(msg||tr('Movimiento cancelado.','Move cancelled.'))
  }
  function updateDirectMessage(text){
    const m=byId('wb-direct-msg');if(m)m.textContent=text
    const legacy=byId('wg-message');if(legacy)legacy.textContent=text
  }
  function createDirectBar(){
    const old=byId('wb-direct-bar');if(old)old.remove()
    const bar=el('div','wb-direct-bar');bar.id='wb-direct-bar'
    bar.setAttribute('role','region');bar.setAttribute('aria-label',tr('Edición directa del layout','Direct layout editing'))
    const info=txt('span',tr('Layout','Layout')+' · '+(layout||'detail'),'wb-direct-info')
    const msg=txt('span','','wb-direct-msg');msg.id='wb-direct-msg';msg.setAttribute('role','status');msg.setAttribute('aria-live','polite')
    const help=txt('span',tr('Arrastra desde el asa o enfoca un asa y pulsa Enter/Espacio; usa flechas para mover y Escape para cancelar.','Drag from the handle or focus it and press Enter/Space; use arrows to move and Escape to cancel.'),'sr');help.id='wb-direct-help'
    const reset=txt('button',tr('Restaurar vista','Reset view'),'link');reset.type='button';reset.id='wb-direct-reset'
    reset.onclick=()=>{
      for(const c of catalog)draft.groups[c.key]=group({},[...c.items.keys()])
      preview('',null);updateDirectMessage(tr('Orden inicial restaurado. Guarda para aplicar.','Default order restored. Save to apply.'))
    }
    const cancel=txt('button',tr('Cancelar','Cancel'),'button');cancel.type='button';cancel.id='wb-direct-cancel';cancel.onclick=()=>close(false)
    const save=txt('button',tr('Guardar','Save'),'button primary');save.type='button';save.id='wb-direct-save';save.onclick=()=>close(true)
    bar.append(info,msg,help,reset,cancel,save)
    document.body.append(bar)
  }
  function decorateDirect(){
    for(const c of catalog){
      for(const [id,item] of c.items){
        const node=item.node
        if(!node||node.querySelector(':scope > .wb-drag-handle'))continue
        node.classList.add('wb-direct-unit')
        let host=node
        if(node.matches('button,a,[role="button"]')){
          const wrap=el('div','wb-unit wb-direct-unit wb-direct-wrap')
          wrap.dataset.unit=id
          if(node.dataset.widget)wrap.dataset.widget=node.dataset.widget
          if(node.classList.contains('wb-wide'))wrap.classList.add('wb-wide')
          node.classList.remove('wb-unit','wb-direct-unit','wb-wide')
          node.removeAttribute('data-unit')
          node.before(wrap);wrap.append(node)
          item.node=wrap;host=wrap
        }
        const h=el('button','wb-drag-handle');h.type='button';h.draggable=false
        h.dataset.dragId=id;h.dataset.dragGroup=c.key
        h.setAttribute('aria-label',tr('Mover ','Move ')+item.label)
        h.setAttribute('aria-describedby','wb-direct-help')
        h.title=tr('Arrastrar para mover','Drag to move');h.textContent='⠿'
        h.addEventListener('click',e=>{e.preventDefault();e.stopPropagation()})
        h.addEventListener('pointerdown',e=>startDirectDrag(e,c.key,id,host))
        h.addEventListener('keydown',e=>handleDirectKey(e,c.key,id))
        host.prepend(h)
      }
    }
  }
  function directItem(key,id){
    return catalog.find(c=>c.key===key)?.items.get(id)||null
  }
  function focusDirectHandle(id){
    for(const c of catalog){
      const item=c.items.get(id);if(!item)continue
      const h=item.node.querySelector(':scope > .wb-drag-handle')
      if(h&&h.getClientRects().length){h.focus({preventScroll:true});return}
    }
  }
  function findDirectTarget(key,x,y,excludeId){
    const c=catalog.find(v=>v.key===key);if(!c)return null
    for(const [id,item] of c.items){
      if(id===excludeId)continue
      const n=item.node;if(!n||n.hidden)continue
      const r=n.getBoundingClientRect();if(r.width<=0||r.height<=0)continue
      if(x>=r.left&&x<=r.right&&y>=r.top&&y<=r.bottom)return n
    }
    return null
  }
  function setDirectTarget(node,position){
    if(!directDrag)return
    if(directDrag.targetEl===node&&directDrag.position===position)return
    if(directDrag.targetEl)directDrag.targetEl.classList.remove('wb-drop-before','wb-drop-after')
    directDrag.targetEl=null;directDrag.targetId=null;directDrag.position=null
    if(!node)return
    node.classList.add(position==='after'?'wb-drop-after':'wb-drop-before')
    directDrag.targetEl=node;directDrag.targetId=node.dataset.unit;directDrag.position=position
  }
  function onDirectPointerMove(ev){
    if(!directDrag||ev.pointerId!==directDrag.pointerId)return
    ev.preventDefault()
    const t=findDirectTarget(directDrag.key,ev.clientX,ev.clientY,directDrag.id)
    if(!t){setDirectTarget(null,null);return}
    const r=t.getBoundingClientRect()
    const before=r.height>0?ev.clientY<r.top+r.height/2:true
    setDirectTarget(t,before?'before':'after')
  }
  function onDirectPointerUp(ev){
    if(!directDrag||ev.pointerId!==directDrag.pointerId)return
    ev.preventDefault()
    const {key,id,targetId,position,label}=directDrag
    const move=targetId&&targetId!==id&&(position==='before'||position==='after')
    cleanupDirectDrag()
    if(move)applyMove(id,'move',targetId,{position},key)
    else{focusDirectHandle(id);updateDirectMessage((label||'')+' · '+tr('sin movimiento','no move'))}
  }
  function onDirectPointerCancel(ev){
    if(!directDrag||(ev.pointerId!=null&&ev.pointerId!==directDrag.pointerId))return
    const id=directDrag.id
    cleanupDirectDrag();focusDirectHandle(id);updateDirectMessage(tr('Arrastre cancelado.','Drag cancelled.'))
  }
  function startDirectDrag(ev,key,id,node){
    if(mode!=='direct'||directDrag)return
    if(ev.pointerType==='mouse'&&ev.button!==0)return
    ev.preventDefault();ev.stopPropagation()
    const handle=ev.currentTarget
    handle.focus({preventScroll:true})
    try{handle.setPointerCapture(ev.pointerId)}catch{}
    if(armed)clearArmed()
    const item=directItem(key,id)
    directDrag={key,id,pointerId:ev.pointerId,handle,sourceNode:node,label:item?.label||'',targetEl:null,targetId:null,position:null}
    document.body.classList.add('wb-dragging');node.classList.add('wb-drag-source')
    handle.addEventListener('pointermove',onDirectPointerMove)
    handle.addEventListener('pointerup',onDirectPointerUp)
    handle.addEventListener('pointercancel',onDirectPointerCancel)
    handle.addEventListener('lostpointercapture',onDirectPointerCancel)
    updateDirectMessage((item?.label||'')+' · '+tr('arrastrando','dragging'))
  }
  function handleDirectKey(ev,key,id){
    if(mode!=='direct')return
    const item=directItem(key,id);if(!item)return
    if(ev.key==='Enter'||ev.key===' '){
      ev.preventDefault();ev.stopPropagation()
      const handle=ev.currentTarget
      if(armed&&armed.id===id){clearArmed();return}
      if(armed)clearArmed()
      armed={key,id,handle};handle.classList.add('wb-armed');handle.setAttribute('aria-pressed','true')
      updateDirectMessage(item.label+' · '+tr('mover: flechas arriba/abajo, Escape cancela','move: up/down arrows, Escape cancels'))
      return
    }
    if(ev.key==='Escape'){
      if(armed&&armed.id===id){ev.preventDefault();ev.stopPropagation();clearArmed()}
      return
    }
    if((ev.key==='ArrowUp'||ev.key==='ArrowDown')&&armed&&armed.id===id){
      ev.preventDefault();ev.stopPropagation()
      applyMove(id,ev.key==='ArrowUp'?'up':'down',null,{},key)
    }
  }
  function applyMove(id,op,target,opts={},groupKey=null){
    const c=catalog.find(v=>v.key===groupKey)||catalog.find(v=>v.key===selectedGroup)||catalog.find(v=>v.items.has(id))
    if(!c)return null
    const g=draft.groups[c.key],shown=g.order.filter(k=>c.items.has(k))
    const i=shown.indexOf(id);if(i<0)return null
    const source=op
    let position=opts.position
    if(op==='up'||op==='down'){target=shown[i+(op==='up'?-1:1)];op='move';position=undefined}
    const next=modify(g,id,op,target,position)
    draft.groups[c.key]=next
    const after=next.order.filter(k=>c.items.has(k))
    const pos=after.indexOf(id)+1
    const label=c.items.get(id)?.label||''
    const msg=label+' · '+pos+' / '+after.length
    if(mode==='direct'){
      preview(c.key,id);focusDirectHandle(id);updateDirectMessage(msg)
    }else{
      const action=op==='move'&&position?position:['up','down'].includes(source)?source:'move'
      paint(id,action);byId('wg-message').textContent=msg
    }
    return pos
  }
  function preview(current,id){
    for(const {key,items,grid,kind} of catalog){
      grid.querySelectorAll(':scope > .wb-resume,:scope > .wb-preview,:scope > button:not(.wb-unit)').forEach(e=>e.remove())
      const prefs=draft.groups[key]
      if(!prefs)continue
      for(const unit of prefs.order){
        if(!items.has(unit))continue
        const {node,label}=items.get(unit)
        grid.append(node)
        node.hidden=prefs.hidden.includes(unit)
        node.classList.toggle('wb-wide',prefs.wide.includes(unit))
        node.classList.toggle('wb-selected',!!current&&current===key&&id===unit)
        if(!node.hidden&&kind==='sections'&&prefs.collapsed.includes(unit)){
          grid.append(txt('div','▸ '+label,'wb-resume wb-preview'))
          node.hidden=true
        }
      }
    }
    const row=byId('inner').querySelector('.wb-selected:not([hidden])')
    if(row&&window.innerWidth>=1180)row.scrollIntoView({block:'nearest'})
  }
  function paint(id,action){
    preview(selectedGroup,id)
    const c=catalog.find(c=>c.key===selectedGroup);if(!c)return
    const g=draft.groups[c.key],shown=g.order.filter(k=>c.items.has(k))
    const scroll=list.scrollTop
    const select=byId('wg-select')
    select.replaceChildren(...catalog.slice().reverse().map((v,i)=>new Option(v.title+' · '+v.items.size+'  ('+(i+1)+')',v.key)))
    select.value=c.key
    list.replaceChildren()
    shown.forEach((k,i)=>{
      const {label}=c.items.get(k),row=el('li','wg-row')
      row.dataset.item=k
      const grip=txt('span','⠿','grip');grip.draggable=true
      grip.title=tr('Arrastrar para mover','Drag to move')
      grip.setAttribute('aria-hidden','true')
      const name=txt('strong',label||tr('Elemento','Item')+' '+(i+1))
      const top=el('div','wg-line')
      top.append(grip,name)
      const pos=el('select');pos.dataset.cmd='position';pos.setAttribute('aria-label',tr('Posición de ','Position of ')+label)
      shown.forEach((v,n)=>pos.add(new Option(String(n+1),v)))
      pos.value=k;pos.onchange=()=>applyMove(k,'move',pos.value)
      top.append(pos)
      for(const [op,glyph,name,disabled] of [['up','↑',tr('Subir','Move up'),!i],['down','↓',tr('Bajar','Move down'),i===shown.length-1]]){
        const b=txt('button',glyph,'button')
        b.setAttribute('aria-label',name+' · '+label);b.disabled=disabled
        b.dataset.cmd=op;b.onclick=()=>applyMove(k,op);top.append(b)
      }
      const options=el('div','wg-options')
      for(const [op,title] of [['hidden',tr('Visible','Visible')],['wide',tr('Fila completa','Full row')],['collapsed',tr('Contraída','Collapsed')]]){
        if(op==='collapsed'&&c.kind!=='sections')continue
        const b=el('input');b.type='checkbox';b.dataset.cmd=op
        b.checked=op==='hidden'?!g.hidden.includes(k):g[op].includes(k)
        b.setAttribute('aria-label',title+' · '+label)
        b.onchange=()=>applyMove(k,op)
        const lab=el('label');lab.append(b,document.createTextNode(title));options.append(lab)
      }
      row.append(top,options)
      grip.ondragstart=e=>{drag=k;e.dataTransfer.setData('text/plain',k);e.dataTransfer.effectAllowed='move'}
      grip.ondragend=()=>{drag=null;list.querySelectorAll('.over').forEach(x=>x.classList.remove('over'))}
      row.ondragover=e=>{if(drag){e.preventDefault();row.classList.add('over')}}
      row.ondragleave=()=>row.classList.remove('over')
      row.ondrop=e=>{if(drag){e.preventDefault();applyMove(drag,'move',k);drag=null}}
      list.append(row)
    })
    list.scrollTop=scroll
    if(id){
      const row=list.querySelector('[data-item="'+id+'"]')
      row?.classList.add('wb-flash')
      const selected=row?.querySelector('[data-cmd="'+action+'"]')
      const next=selected?.disabled?row?.querySelector('[data-cmd="'+(action==='up'?'down':'up')+'"]'):selected
      next?.focus({preventScroll:true})
      row?.scrollIntoView({block:'nearest'})
    }
    byId('wg-title').textContent=tr('Organizar esta vista','Arrange this view')
    byId('wg-hint').textContent=tr('Mueve con el asa, las flechas o el número de posición. El orden se comparte entre vistas del mismo tipo.','Use the handle, arrows or position number. Views of the same type share this order.')
    byId('wg-save').textContent=tr('Guardar','Save')
    byId('wg-cancel').textContent=tr('Cancelar','Cancel')
    byId('wg-reset').textContent=tr('Restaurar vista','Reset view')
    select.setAttribute('aria-label',tr('Grupo de elementos','Widget group'))
  }
  const top=editor?.querySelector('.wg-top'),select=byId('wg-select')
  if(top&&select&&!top.querySelector('.wg-tabs')){
    const tabs=el('div','wg-tabs');tabs.setAttribute('role','tablist');tabs.setAttribute('aria-label',tr('Modo de organización','Organization mode'))
    dialogTab=txt('button',tr('En el diálogo','In dialog'),'wg-tab active');dialogTab.type='button';dialogTab.setAttribute('role','tab');dialogTab.setAttribute('aria-selected','true');dialogTab.onclick=e=>{e.preventDefault();e.stopPropagation()}
    pageTab=txt('button',tr('En la página','On page'),'wg-tab');pageTab.type='button';pageTab.setAttribute('role','tab');pageTab.setAttribute('aria-selected','false');pageTab.onclick=e=>{e.preventDefault();e.stopPropagation();enterDirect()}
    tabs.append(dialogTab,pageTab);top.insertBefore(tabs,select)
  }
  byId('wg-select').onchange=e=>{selectedGroup=e.target.value;list.scrollTop=0;paint()}
  byId('wg-save').onclick=()=>close(true)
  byId('wg-cancel').onclick=()=>close()
  byId('wg-reset').onclick=()=>{
    for(const c of catalog)draft.groups[c.key]=group({},[...c.items.keys()])
    paint();byId('wg-message').textContent=tr('Orden inicial restaurado. Guarda para aplicar.','Default order restored. Save to apply.')
  }
  trigger.onclick=()=>open()
  return {mount,editing:()=>!!draft,directEditing:()=>mode==='direct',cancel:()=>draft&&close(),clear:()=>{if(mode==='direct')cleanupDirectMode();else{if(editor)editor.hidden=true;document.body.classList.remove('arranging');const app=document.querySelector('.app');if(app)app.inert=false}mode='';draft=original=origin=drag=null;catalog=[];list.replaceChildren()}}
}
