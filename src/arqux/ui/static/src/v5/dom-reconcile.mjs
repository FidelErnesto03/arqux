/* dom-reconcile — render diferencial por panel (§spec.8, D-1).
 *
 * Extraído de app.mjs (BLP-001 T-1.1): en lugar del reemplazo ciego
 * `inner.innerHTML = page()` —que destruía scroll, foco y <details> abiertos en
 * cada refresco— el árbol se reconcilia por una firma estructural estable y
 * solo se re-pinta lo que cambió: nodos conservados se parchan in-situ, nuevos
 * se clonan en su posición y obsoletos se eliminan.
 *
 * Identidad de un nodo (nodeSig):
 *  - KEYED:  id | data-widget (de namedSection) | data-chart → identidad fuerte;
 *            empareja solo consigo mismo, preserva estado aunque se reordene.
 *  - UNKEYED: tag + 2 clases → identidad débil; empareja por posición y el
 *            patchNode corrige contenido. Suficiente para filas/celdas.
 *  - EPHEMERAL (data-ephemeral): cajas que mountLayout/localNavigation anexan
 *    tras el render (.wb-context/.wb-jumps). Se retiran antes del diff y se
 *    re-montan después — no confunden el emparejado ni el conteo de hijos.
 *  - Texto en blanco (whitespace): se ignora al emparejar — el markup de las
 *    vistas no emite texto inter-elemento significativo y el whitespace rompía
 *    el alineamiento por posición.
 *
 * Puro DOM: sin estado de app ni dependencias — testeable con node:test.
 */

function isWs(n){return n.nodeType===3&&!(n.textContent||'').trim()}
function isEphemeral(n){return n.nodeType===1&&(n.dataset?.ephemeral!=null||n.dataset?.widget==='sessions')}

function nodeSig(n){
  if(n.nodeType===3)return 'text:'+(n.textContent||'').trim().slice(0,24);
  if(n.nodeType!==1)return '';
  const el=n,d=el.dataset||{};
  // Identidad fuerte cuando el markup la declara: id, data-widget de
  // namedSection, data-chart de donutCard, o claves de acción estables.
  const key=el.id||(d.widget&&d.widget!=='sessions'?d.widget:null)||d.chart||['go','tab','view','favorite','trace','know'].map(k=>d[k]).find(Boolean);
  if(key!=null)return 'key:'+key;
  return el.nodeName+'.'+String(el.className||'').split(/\s+/).slice(0,2).join('.');
}

export function reconcileChildren(oldRoot,newNodes){
  if(!oldRoot)return;
  // 1) Retirar efímeros (cajas inyectadas por mountLayout que se re-montan tras
  //    el diff) — no entran en la firma ni en el emparejado.
  for(const n of [...oldRoot.childNodes])if(isEphemeral(n))n.remove();
  const pool=(Array.isArray(newNodes)?newNodes:[...newNodes.childNodes])
    .filter(n=>(n.nodeType===1||n.nodeType===3)&&!isWs(n));
  const olds=[...oldRoot.childNodes].filter(n=>(n.nodeType===1||n.nodeType===3)&&!isWs(n));
  // 2) Partir los vivos en keyed (identidad fuerte por id/data-widget/data-chart)
  //    y unkeyed (alineación por posición).
  const keyed=new Map(),unkeyed=[];
  for(const o of olds){const s=nodeSig(o);if(s.startsWith('key:'))keyed.set(s.slice(4),o);else unkeyed.push(o)}
  const newUnkeyedSigs=new Set(pool.filter(n=>!nodeSig(n).startsWith('key:')).map(nodeSig));
  const consumed=new Set();
  let ui=0,last=null; // cursor unkeyed + último nodo colocado (para reordenar)
  // Avanza el cursor unkeyed retirando los obsoletos (firma ausente del nuevo).
  const skipStale=()=>{while(ui<unkeyed.length){const o=unkeyed[ui];
    if(!newUnkeyedSigs.has(nodeSig(o))){o.remove();ui++;continue}break}}
  // Coloca `node` justo después del último colocado (insertBefore mueve nodos
  // existentes — preserva su estado y reordena sin clonar).
  const place=node=>{const ref=last?last.nextSibling:oldRoot.firstChild;
    if(node!==ref)oldRoot.insertBefore(node,ref||null);last=node};
  for(const nn of pool){
    const sig=nodeSig(nn);
    if(sig.startsWith('key:')){
      const node=keyed.get(sig.slice(4));
      if(node&&!consumed.has(node)){const live=patchNode(node,nn)||node;consumed.add(node);place(live)}
      else place(nn.cloneNode(true));
    }else{
      skipStale();
      const node=unkeyed[ui];
      if(node){const live=patchNode(node,nn)||node;consumed.add(node);ui++;place(live)}
      else place(nn.cloneNode(true));
    }
  }
  // 3) Todo nodo vivo no consumido sobra en el nuevo render → se retira.
  for(const o of olds)if(!consumed.has(o))o.remove();
}

export function patchNode(oldNode,newNode){
  if(!oldNode||!newNode)return;
  if(oldNode.nodeType!==newNode.nodeType||oldNode.nodeName!==newNode.nodeName){const replacement=newNode.cloneNode(true);oldNode.replaceWith(replacement);return replacement;}
  if(oldNode.nodeType===3){if(oldNode.textContent!==newNode.textContent)oldNode.textContent=newNode.textContent;return;}
  if(oldNode.nodeType!==1)return;
  const oldAttrs=new Map([...oldNode.attributes].map(a=>[a.name,a.value])),newAttrs=new Map([...newNode.attributes].map(a=>[a.name,a.value]));
  for(const [k,v] of newAttrs)if(oldAttrs.get(k)!==v)oldNode.setAttribute(k,v);
  // Attrs cuya ausencia en el nuevo markup NO significa "quitar": estado vivo que
  // el usuario abrió/escribió desde el snapshot (open de <details>, valor del
  // input con foco, ganchos de widgets). Quitarlo revertiría estado vivo (D-2).
  const LIVE_ATTRS=new Set(['open','data-state','data-widget','data-fixed','data-ephemeral']);
  for(const k of oldAttrs.keys())if(!newAttrs.has(k)&&!LIVE_ATTRS.has(k))oldNode.removeAttribute(k);
  reconcileChildren(oldNode,newNode);
}

// Punto de entrada del render diferencial por panel (D-1): compara los hijos de
// `root` contra el markup recién pintado y parchea solo lo que cambió.
export function diffPanels(root,newNodes){reconcileChildren(root,newNodes)}
