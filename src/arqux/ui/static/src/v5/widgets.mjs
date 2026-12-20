import {group,modify,copy} from './state.mjs'
import {tr} from './locale.mjs'

const el=(tag,cls='')=>{const x=document.createElement(tag);x.className=cls;return x}
const txt=(tag,label,cls='')=>{const x=el(tag,cls);x.textContent=label;return x}
const safe=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'')
const byId=id=>document.getElementById(id)
const cardSelector='.panel,.donutcard,.donut-card,.metric,.knowledge-stage,.blp-prog,.sref,.idfact,.fact,[data-widget],.gatchip,.summaryrow'
const labelSelector='.label,h2,h3,.eyebrow,.small,b,span'
const fixed='.gcard,.blp-summary,.source-warning,.statusnow,.attnstrip,[data-fixed],.identity-edit,.credential-form,.cred-form'
const nested='.metrics,.donuts,.knowledge-circuit,.sessionref,.facts,.gateconds,.blp-proglist,.identity-card-grid,[data-indicators]'
const validMain=x=>!x.matches(fixed)&&!x.closest('form,.md-body,.raw,.contract-section-body,pre,.credential-form')
export function layoutName(st,e){
  const type=e?.scope?.kind==='inventory'?'inventory-'+e.scope.collection:
    st.id.startsWith('p:')?'project':st.id.startsWith('blp:')?'blueprint':st.id.split(':')[0]
  const view=type==='knowledge'?st.knowledgeTab||'circuito':type==='trace'?st.traceTab||'eventos':st.view
  return safe(type+'.'+(view||'overview')).slice(0,55)||'detail'
}
export function widgetController({preferences,onSave,refresh,speak}){
  let originScroll=0,catalog=[],draft=null,original=null,origin=null,drag=null,layout='',selectedGroup=''
  const editor=byId('arrange'),list=byId('widgetList'),trigger=byId('customize')
  function renderGroup(key,nodes,title,grid,kind){
    if(!nodes.length)return
    const seen=new Set(), items=new Map()
    nodes.forEach((node,i)=>{
      const label=node.dataset.label||node.querySelector(labelSelector)?.textContent.trim().split(' · ')[0]||title
      const target=node.dataset.go||node.dataset.view
      const base=node.dataset.widget||node.dataset.unit||
        (target&&/^[a-z][a-z-]{1,29}$/.test(target)?'route-'+target:'slot-'+i)
      let id=base
      for(let j=2;seen.has(id);j++)id=base+'-'+j
      seen.add(id)
      items.set(id,{node,label:label.slice(0,75)})
    })
    const pref=group(preferences().groups[key],Array.from(items.keys()))
    catalog.push({key,title,items,kind,grid})
    grid.classList.add('wb-grid','wb-'+kind)
    grid.dataset.group=key
    let n=0
    for(const id of pref.order){
      const row=items.get(id)
      if(!row)continue
      const {node,label}=row
      node.dataset.unit=id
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
  }
  // Resolve one group per semantic region. Never use entity IDs or translated titles for storage.
  function mount(root,st,e){
    catalog=[];layout=layoutName(st,e)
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
  function open(key){
    if(!catalog.length||draft)return
    originScroll=byId('content').scrollTop;document.body.classList.add('arranging');origin=document.activeElement;original=copy(preferences());draft=copy(original)
    selectedGroup=key||catalog[catalog.length-1].key
    editor.hidden=false;document.querySelector('.app').inert=true
    for(const c of catalog)draft.groups[c.key]=group(draft.groups[c.key],[...c.items.keys()])
    byId('wg-message').textContent=''
    paint();byId('wg-select').focus()
  }
  function close(commit=false){
    const value=draft
    document.body.classList.remove('arranging');editor.hidden=true;document.querySelector('.app').inert=false
    draft=null;drag=null;list.replaceChildren()
    if(commit)onSave(value,original)
    else refresh()
    byId('content').scrollTop=originScroll
    ;(origin?.isConnected?origin:trigger).focus({preventScroll:true})
  }
  function applyMove(id,op,target){
    const c=catalog.find(c=>c.key===selectedGroup)
    const g=draft.groups[c.key],shown=g.order.filter(k=>c.items.has(k))
    const i=shown.indexOf(id)
    const source=op
    if(op==='up'||op==='down'){target=shown[i+(op==='up'?-1:1)];op='move'}
    draft.groups[c.key]=modify(g,id,op,target)
    const pos=draft.groups[c.key].order.filter(k=>c.items.has(k)).indexOf(id)+1
    const key=op==='move'?'position':op
    paint(id,['up','down'].includes(source)?source:key)
    byId('wg-message').textContent=c.items.get(id).label+' · '+pos+' / '+shown.length
  }
  function preview(current,id){
    for(const {key,items,grid,kind} of catalog){
      grid.querySelectorAll(':scope > .wb-resume,:scope > .wb-preview,:scope > button:not(.wb-unit)').forEach(e=>e.remove())
      const prefs=draft.groups[key]
      for(const unit of prefs.order){
        if(!items.has(unit))continue
        const {node,label}=items.get(unit)
        grid.append(node)
        node.hidden=prefs.hidden.includes(unit)
        node.classList.toggle('wb-wide',prefs.wide.includes(unit))
        node.classList.toggle('wb-selected',current===key&&id===unit)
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
    const c=catalog.find(c=>c.key===selectedGroup)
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
      row.classList.add('wb-flash')
      const selected=row.querySelector('[data-cmd="'+action+'"]')
      const next=selected?.disabled?row.querySelector('[data-cmd="'+(action==='up'?'down':'up')+'"]'):selected
      next?.focus({preventScroll:true})
      row.scrollIntoView({block:'nearest'})
    }
    byId('wg-title').textContent=tr('Organizar esta vista','Arrange this view')
    byId('wg-hint').textContent=tr('Mueve con el asa, las flechas o el número de posición. El orden se comparte entre vistas del mismo tipo.','Use the handle, arrows or position number. Views of the same type share this order.')
    byId('wg-save').textContent=tr('Guardar','Save')
    byId('wg-cancel').textContent=tr('Cancelar','Cancel')
    byId('wg-reset').textContent=tr('Restaurar vista','Reset view')
    select.setAttribute('aria-label',tr('Grupo de elementos','Widget group'))
  }
  byId('wg-select').onchange=e=>{selectedGroup=e.target.value;list.scrollTop=0;paint()}
  byId('wg-save').onclick=()=>close(true)
  byId('wg-cancel').onclick=()=>close()
  byId('wg-reset').onclick=()=>{
    for(const c of catalog)draft.groups[c.key]=group({},[...c.items.keys()])
    paint();byId('wg-message').textContent=tr('Orden inicial restaurado. Guarda para aplicar.','Default order restored. Save to apply.')
  }
  trigger.onclick=()=>open()
  return {mount,editing:()=>!!draft,cancel:()=>draft&&close(),clear:()=>{draft=original=origin=drag=null;catalog=[];list.replaceChildren();editor.hidden=true}}
}
