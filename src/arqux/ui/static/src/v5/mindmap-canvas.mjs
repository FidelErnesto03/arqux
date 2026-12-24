import {uiText} from './locale.mjs'

/* MindmapCanvas — BLP-004 · §spec.9 / §spec.7.
 * Un solo mecanismo para la jerarquía proyecto→ciclo→BLP→tarea→evidencia
 * y el grafo de relaciones (sustituye el árbol indentado y los mecanismos v4).
 *
 * D-2 tidy-tree determinista L→R: hojas en filas secuenciales, padre centrado
 *   en sus hijos — posiciones derivadas de la estructura, nunca absolutas.
 * D-3 tarjetas por kind + leyenda + conectores bezier.
 * D-4 badges +/− + presets N-1/N-2/expandir + colapso persistente (estado
 *   en UI.mind del app — aquí se lee, no se guarda).
 * D-5 clic en nodo = data-go (navegación); data-mind-toggle = colapso.
 * D-6 pan por arrastre + Ctrl+wheel zoom + botones +/−/fit (hydrateMindmaps).
 * D-7 TableFallback: misma data como árbol de texto en <details> (a11y).
 *
 * Nodo: {id, name, kind, status, sub, kids:[], total, go, load}
 *   go   → portal id navegable (data-go)            load → proyecto a cargar (data-drill)
 * Extra edges (grafo): {from:id, to:id, type} — se dibujan sobre el bosque
 * como aristas etiquetadas, no alteran el layout (el árbol es de expansión).
 */

export const NW=186, NH=46, LX=170, GY=14, PADX=20, PADY=16;

/* Acento de tarjeta = SOLO kind (§spec.9 leyenda didáctica; el estado va como
 * texto traducido en la sub-línea — un solo canal de color, fácil de seguir). */
export const KIND_COL = Object.freeze({
  proyecto:'var(--ink)', workspace:'var(--ink)',
  ciclo:'var(--teal)', blp:'var(--blue)', tarea:'var(--green)',
  evidencia:'var(--muted)', room:'var(--teal)', host:'var(--blue)',
  run:'var(--green)', asg:'var(--amber)', rel:'var(--teal)', other:'var(--muted)'
});
export const KIND_ORDER = ['workspace','proyecto','ciclo','blp','tarea','evidencia','room','host','run','asg','rel','other'];

const esc=s=>String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');

/* clamp por preset: 'all' sin límite; N-1/N-2 = profundidad máxima visible. */
const limitOf=p=>p==='all'?Infinity:Math.max(1,+p||2);

/* Tidy-tree: devuelve y del nodo; asigna n._x/n._y/n._vis (hijos visibles).
 * Determinista: mismo (forest, collapsed, expanded, preset) ⇒ mismas posiciones.
 *
 * Colapso (corregido): un nodo con hijos está ABIERTO si
 *   - su id no está en `collapsed` (cierre manual), y
 *   - su profundidad < límite del preset, O su id está en `expanded` (apertura
 *     manual más allá del preset).
 * Sus hijos visibles son entonces sus kids; un nodo colapsado SIGUE visible
 * (solo se ocultan sus hijos). */
export function tidyLayout(forest,{collapsed=new Set(),expanded=new Set(),preset='all'}={}){
  const lim=limitOf(preset),cur={y:PADY};let maxX=0;
  const isOpen=(n,d)=>!!(n.kids||[]).length&&!collapsed.has(n.id)&&(d<lim||expanded.has(n.id));
  const lay=(n,x,d)=>{
    const vis=isOpen(n,d)?(n.kids||[]):[];
    if(!vis.length){cur.y+=NH/2;n._y=cur.y;cur.y+=NH/2+GY}
    else{const ys=vis.map(k=>lay(k,x+NW+LX,d+1));n._y=(ys[0]+ys[ys.length-1])/2}
    n._x=x;n._vis=vis;n._open=isOpen(n,d);maxX=Math.max(maxX,x+NW);return n._y;
  };
  for(const r of forest)lay(r,PADX,0);
  return {w:maxX+PADX,h:Math.max(200,cur.y+PADY-GY)};
}

/* SVG del bosque: aristas bezier + tarjetas + badges +/− + aristas extra. */
export function mindmapSVG(forest,{label='',collapsed=new Set(),expanded=new Set(),preset='all',extraEdges=[],mind=''}={}){
  const {w,h}=tidyLayout(forest,{collapsed,expanded,preset});
  const byId=new Map();let g='';
  const edges=n=>{for(const k of n._vis||[]){
    g+=`<path class="medge" d="M ${n._x+NW} ${n._y} C ${n._x+NW+40} ${n._y}, ${k._x-40} ${k._y}, ${k._x} ${k._y}"/>`;edges(k);}};
  const nodes=n=>{
    byId.set(n.id,n);
    const hasKids=(n.kids||[]).length>0||((n.total||0)>(n._vis||[]).length)||!!n.lazy;
    const open=!!n._open;
    const hidden=(n.kids||[]).length-(n._vis||[]).length;
    const c=KIND_COL[n.kind]||'var(--line)';
    const sub=n.sub||`${esc(n.klabel||n.kind)}${n.slabel?' · '+esc(n.slabel):''}${hidden>0?' · +'+hidden:''}`;
    /* UX real: la tarjeta expande/colapsa (data-mind-toggle si tiene hijos);
     * navegar es acción dedicada en .mopen — el clic no expulsa del mapa. */
    const cardAct=hasKids?` data-mind-toggle="${esc(n.id)}" data-mind="${esc(mind)}" role="treeitem"`:' role="treeitem"';
    g+=`<g class="mnode${n.root?' root':''}${n.current?' current':''}" data-n="${esc(n.id)}"${cardAct} tabindex="0" aria-label="${esc(n.name)} — ${esc(n.klabel||n.kind)}${n.slabel?', '+esc(n.slabel):''}"${hasKids?` aria-expanded="${open}"`:''} transform="translate(${n._x},${n._y-NH/2})">`
      +`<rect width="${NW}" height="${NH}" rx="9"></rect><rect class="mk" width="6" height="${NH}" rx="3" fill="${c}"></rect>`
      +`<text x="14" y="20" font-weight="700">${esc(n.name)}</text><text class="sub" x="14" y="35">${sub}</text>`
      +(hasKids?`<g class="mbadge" data-mind-toggle="${esc(n.id)}" data-mind="${esc(mind)}" role="button" tabindex="0" aria-label="${open?esc(uiText('Contraer')):esc(uiText('Expandir'))} ${esc(n.name)}" aria-expanded="${open}"><rect x="${NW-27}" y="4" width="18" height="18" rx="5"></rect><text x="${NW-18}" y="17" text-anchor="middle">${open?'−':'+'}</text></g>`:'')
      +(n.go?`<g class="mopen" data-go="${esc(n.go)}" role="button" tabindex="0" aria-label="${esc(uiText('Abrir'))} ${esc(n.name)}"><circle cx="${NW-16}" cy="${NH-12}" r="8.5"></circle><text x="${NW-16}" y="${NH-8}" text-anchor="middle">↗</text></g>`
        :n.load?`<g class="mopen load" data-drill="${esc(n.load)}" data-then="${esc(n.id)}" role="button" tabindex="0" aria-label="${esc(uiText('Cargar'))} ${esc(n.name)}"><circle cx="${NW-16}" cy="${NH-12}" r="8.5"></circle><text x="${NW-16}" y="${NH-8}" text-anchor="middle">⤓</text></g>`:'')
      +`</g>`;
    for(const k of n._vis||[])nodes(k);
  };
  for(const r of forest){edges(r);nodes(r);}
  for(const e of extraEdges){
    const a=byId.get(e.from),b=byId.get(e.to);if(!a||!b)continue;
    const x1=a._x+NW/2,y1=a._y+NH/2,x2=b._x,y2=b._y;
    g+=`<path class="medge extra" marker-end="url(#mArrow)" d="M ${x1} ${y1} C ${x1+60} ${y1+26}, ${x2-60} ${y2-26}, ${x2} ${y2}"><title>${esc(e.type)}</title></path>`
      +`<text class="medgelabel" x="${(x1+x2)/2}" y="${(y1+y2)/2-6}">${esc(e.type)}</text>`;
  }
  return `<svg class="mind-canvas" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="tree" aria-label="${esc(label)}"><defs><marker id="mArrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L8 4L0 8z" fill="var(--muted)"/></marker></defs>${g}</svg>`;
}

/* Canvas completo: toolbar (presets + zoom + texto) + scroll + fallback + leyenda.
 * fallbackHtml: misma data como árbol de texto (D-7). */
export function mindmapCanvas({mind,label,forest,extraEdges=[],state={},fallbackHtml='',legend=k=>k,defaultPreset='2',presetLabels=null}){
  const preset=state.preset??defaultPreset,collapsed=state.collapsed??new Set(),expanded=state.expanded??new Set(),text=!!state.text;
  const plabel=(p,v)=>presetLabels&&presetLabels[p]?presetLabels[p]:(v==='all'?uiText('Expandir'):'N-'+p);
  const kinds=[...new Set(forest.flatMap(function all(n){return [n.kind,...(n.kids||[]).flatMap(all)]}))].sort((a,b)=>KIND_ORDER.indexOf(a)-KIND_ORDER.indexOf(b));
  return `<div class="mind-wrap" data-mind="${esc(mind)}">
  <div class="mind-tools">
    <div class="seg" role="group" aria-label="${esc(uiText('Profundidad del mapa'))}">${['1','2','all'].map(p=>`<button data-mind-preset="${p}" data-mind="${esc(mind)}" class="${String(preset)===p?'on':''}" aria-pressed="${String(preset)===p}">${esc(plabel(p,String(p)))}</button>`).join('')}</div>
    <button class="btn-icon" data-mind-zoom="out" data-mind="${esc(mind)}" aria-label="${esc(uiText('Alejar'))}">−</button>
    <button class="btn-icon" data-mind-zoom="in" data-mind="${esc(mind)}" aria-label="${esc(uiText('Acercar'))}">+</button>
    <button class="btn-icon" data-mind-zoom="fit" data-mind="${esc(mind)}" aria-label="${esc(uiText('Reencuadrar al contenido'))}" title="${esc(uiText('Reencuadrar'))}">⤢</button>
    <span class="grow"></span>
    <span class="mind-hint" aria-hidden="true">${esc(uiText('clic en tarjeta = expandir · ↗ = abrir · arrastrar = mover · Ctrl+rueda = zoom'))}</span>
    <button class="btn-ghost" data-mind-text="1" data-mind="${esc(mind)}" aria-pressed="${text}">${esc(text?uiText('Ver mapa'):uiText('Ver como texto'))}</button>
  </div>
  <div class="mind-scroll" data-mind-host${text?' hidden':''}>${mindmapSVG(forest,{label,collapsed,expanded,preset,extraEdges,mind})}</div>
  <details class="mind-fallback"${text?' open':''}><summary>${esc(uiText('Vista de texto accesible — misma data'))}</summary><div class="mind-fallback-tree" role="list">${fallbackHtml}</div></details>
  <div class="mlegend" aria-hidden="true">${kinds.map(k=>`<span><i style="background:${KIND_COL[k]||'var(--muted)'}"></i>${esc(legend(k))}</span>`).join('')}</div>
</div>`;
}

/* Construye bosque de expansión desde aristas {from,to,type} + extraEdges.
 * idOf(kind,rawId) → portal id navegable (o null). get(id) → {name,status}. */
export function buildMindGraph(edges,{idOf=(k,id)=>id,get=()=>({}),kindOf=(k)=>k,roots=[],isolated=[]}={}){
  const nodes=new Map(),used=new Set(),extra=[];
  for(const sd of isolated||[]){if(!sd||!sd.id)continue;if(!nodes.has(sd.id))nodes.set(sd.id,{id:sd.id,name:sd.name||sd.id,kind:sd.kind||'other',status:sd.status||'',klabel:sd.klabel||'',slabel:sd.slabel||'',kids:[],total:0,go:sd.go??null});}
  const N=(k,id)=>{const pid=idOf(k,id);if(!nodes.has(pid)){const meta=get(pid)||{};nodes.set(pid,{id:pid,name:meta.name||id,kind:kindOf(k),status:meta.status||'',klabel:meta.klabel||'',slabel:meta.slabel||'',kids:[],total:0,go:pid});}return nodes.get(pid);};
  const adj=new Map(),types=new Map();
  for(const e of edges){
    const a=N(e.from.kind,e.from.id),b=N(e.to.kind,e.to.id);
    if(a===b)continue;
    if(!adj.has(a.id))adj.set(a.id,new Set());
    adj.get(a.id).add(b.id);types.set(a.id+'→'+b.id,e.type||'rel');
    used.add(b.id);a.total++;
  }
  // spanning forest BFS desde raíces semánticas o nodos no referenciados
  const seen=new Set(),rootsN=[];
  const rootsIds=roots.length?roots:[...nodes.keys()].filter(id=>!used.has(id));
  if(!rootsIds.length&&nodes.size)rootsIds.push([...nodes.keys()][0]); // ciclo puro: expandir desde el primero
  for(const rid of rootsIds){const n=nodes.get(rid);if(n&&!seen.has(rid)){n.root=rootsN.length===0;seen.add(rid);rootsN.push(n);}}
  for(const rid of rootsIds){const q=[rid];
    while(q.length){const cur=q.shift();const n=nodes.get(cur);
      for(const t of adj.get(cur)||[]){
        if(seen.has(t)){extra.push({from:cur,to:t,type:types.get(cur+'→'+t)||'rel'});continue}
        seen.add(t);const tn=nodes.get(t);n.kids.push(tn);q.push(t);}}}
  // nodos no alcanzados (ciclos aislados): entran como raíz propia
  for(const [id,n] of nodes)if(!seen.has(id)){n.root=false;seen.add(id);rootsN.push(n);
    for(const t of adj.get(id)||[])extra.push({from:id,to:t,type:types.get(id+'→'+t)||'rel'});}
  for(const n of nodes.values())n.total=n.kids.length;
  return {roots:rootsN,extraEdges:extra.filter(e=>nodes.has(e.from)&&nodes.has(e.to))};
}

/* Pan/zoom/fit DOM-level (patrón md-puml): Ctrl+wheel zoom, arrastre pan. */
export function hydrateMindmaps(root=document){
  const hosts=(root||document).querySelectorAll?.('[data-mind] .mind-scroll')||[];
  for(const host of hosts){

    const svg=host.querySelector('.mind-canvas');if(!svg)continue;
    if(host._mindPZ?.svg===svg){host._mindPZ.restore();continue}
    host._mindPZ?.dispose()
    const controller=new AbortController()
    const listen=(type,fn,opt={})=>host.addEventListener(type,fn,{...opt,signal:controller.signal})
    const rootNode=svg.querySelector('.mnode.root')
    if(rootNode&&!host.scrollTop&&host.clientHeight){
      const box=rootNode.getBoundingClientRect(),frame=host.getBoundingClientRect()
      host.scrollTop=Math.max(0,box.top-frame.top+(box.height-host.clientHeight)/2)
    }
    let scale=1,x=0,y=0,pnd=false,dragging=false,sx=0,sy=0,ox=0,oy=0;
    const clamp=(v,a,b)=>Math.min(b,Math.max(a,v));
    const apply=()=>{svg.style.transformOrigin='0 0';svg.style.transform=`translate(${x}px,${y}px) scale(${scale})`;};
    const fit=()=>{const cw=+svg.getAttribute('width')||svg.scrollWidth||1,ch=+svg.getAttribute('height')||svg.scrollHeight||1;scale=clamp(Math.min(host.clientWidth/cw,host.clientHeight/ch,1),0.2,8);host.scrollTop=0;host.scrollLeft=0;x=0;y=0;apply();};
    listen('wheel',e=>{if(!e.ctrlKey)return;e.preventDefault();const r=host.getBoundingClientRect(),mx=e.clientX-r.left+host.scrollLeft,my=e.clientY-r.top+host.scrollTop,o=scale;scale=clamp(scale*(e.deltaY<0?1.12:0.89),0.2,8);const k=scale/o;x=mx-k*(mx-x);y=my-k*(my-y);apply();},{passive:false});
    /* Pan sólo tras umbral: setPointerCapture en pointerdown retargeteaba el
     * click al host y rompía data-go/data-mind-toggle (nodo "sin acción"). */
    listen('pointerdown',e=>{if(e.button!==0)return;pnd=true;sx=e.clientX;sy=e.clientY;ox=x;oy=y;});
    listen('pointermove',e=>{if(!pnd)return;const dx=e.clientX-sx,dy=e.clientY-sy;if(!dragging&&Math.hypot(dx,dy)>4){dragging=true;host.setPointerCapture?.(e.pointerId);host.classList.add('dragging');}if(dragging){x=ox+dx;y=oy+dy;apply();}});
    const end=()=>{pnd=false;dragging=false;host.classList.remove('dragging');};
    listen('pointerup',end);listen('pointercancel',end);listen('pointerleave',end);
    host._mindPZ={svg,restore:apply,dispose:()=>controller.abort(),fit,zoomIn(){scale=clamp(scale*1.2,0.2,8);apply();},zoomOut(){scale=clamp(scale/1.2,0.2,8);apply();}};
  }
}
