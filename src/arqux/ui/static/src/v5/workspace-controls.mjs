// Reading aids. Ephemeral navigation only, independent of workspace storage.
export function workspaceControls(tr){
  const id=k=>document.getElementById(k)
  const pane=id('content'),jump=id('jump9'),top=id('top9'),exit=id('exit9')
  const focus=document.querySelector('[data-act="focus"]')
  const label=(node,text)=>{node.title=text;node.setAttribute('aria-label',text)}
  const scrollState=()=>{top.hidden=pane.scrollTop<Math.max(220,pane.clientHeight*.65)}
  const visit=target=>{
    if(!target?.isConnected)return
    if(!target.hasAttribute('tabindex'))target.tabIndex=-1
    target.focus({preventScroll:true})
    target.scrollIntoView({block:'start',inline:'nearest'})
  }
  top.onclick=()=>{
    const title=id('inner').querySelector('h1')||pane
    visit(title);pane.scrollTop=0
  }
  pane.addEventListener('scroll',scrollState,{passive:true})
  const focusState=()=>{
    const on=document.body.classList.contains('focus')
    focus.setAttribute('aria-pressed',String(on));exit.hidden=!on
    exit.textContent=tr('Salir de concentración','Exit focus')
  }
  function focusMode(){
    const on=document.body.classList.toggle('focus')
    focusState()
    if(on){
      id('tools').setAttribute('aria-expanded','false')
      id('toolbox').classList.remove('expanded')
      exit.focus()
    }else id('tools').focus()
  }
  exit.onclick=focusMode
  function locale(){
    label(id('nav'),tr('Navegación principal','Main navigation'))
    label(jump,tr('Ir a sección','Jump to section'))
    label(top,tr('Volver arriba','Back to top'))
    for(const b of document.querySelectorAll('.top button[aria-label]:not(#sourceBadge)'))b.title=b.getAttribute('aria-label')
    focusState()
  }
  function sync(){
    const headings=[...id('inner').querySelectorAll('h2')].filter(h=>h.getClientRects().length&&!h.closest('.md-body,form,[hidden],.raw'))
    const targets=headings.map(h=>[h,h.textContent.trim().replace(/\s+/g,' ').slice(0,85)]).filter(([,s])=>s)
    const labels=targets.map(([,s],i)=>(i+1)+' · '+s)
    const names=[tr('Secciones','Sections'),...labels]
    if(names.length!==jump.length||names.some((s,i)=>jump.options[i]?.text!==s)){
      jump.replaceChildren(...names.map((s,i)=>new Option(s,String(i))))
    }
    jump.hidden=targets.length<2
    jump.onchange=()=>{
      const row=targets[jump.selectedIndex-1]
      jump.selectedIndex=0
      if(row){
        const details=row[0].closest('details')
        if(details)details.open=true
        visit(row[0].closest('summary')||row[0])
      }
    }
    const tab=id('tabs').querySelector('[aria-selected=true]')
    if(tab){
      const rail=id('tabs'),a=tab.getBoundingClientRect(),b=rail.getBoundingClientRect()
      if(a.left<b.left||a.right>b.right)rail.scrollLeft+=a.left-b.left-(b.width-a.width)/2
    }
    scrollState()
  }
  return {sync,locale,focusMode}
}
