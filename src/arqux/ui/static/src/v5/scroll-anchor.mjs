// scroll-anchor — punto de lectura por elemento, no por píxeles (BLP-001, D-1).
//
// Regresión detectada en el smoke humano v1.2.0: refreshLive() purga los
// recursos asíncronos (READ/cachés) antes de re-renderizar; mientras vuelven,
// la vista muestra skeletons «Consultando…» mucho más bajos que el documento
// real y el scrollTop preservado se clampa a ~0. Cuando el recurso llega,
// renderSoft() re-renderiza ya con scroll 0 → el usuario pierde su punto.
//
// En lugar de píxeles se ancla al primer elemento visible del viewport y se
// restaura su offset en cada render hasta que reaparezca — así el punto se
// recupera aunque el documento pase por una fase provisionalmente más corta.
// El ancla es un camino de índices (tag+posición), estable frente a un
// re-render del mismo markup; no son ids, que las vistas no garantizan.

const SEL='h1,h2,h3,p,li,tr,td,summary,article,section.panel,pre,.wb-record,.bp-item'

// Primer elemento con área visible dentro del viewport de `content`.
// Devuelve {path:[[tag,index]…], dy} — dy = offset del top del elemento
// respecto al top del viewport, para restaurar la posición exacta.
export function captureAnchor(content){
  if(!content||!content.getBoundingClientRect)return null
  const cr=content.getBoundingClientRect()
  for(const el of content.querySelectorAll(SEL)){
    const r=el.getBoundingClientRect()
    if(r.height>0&&r.bottom>cr.top+4&&r.top<cr.bottom){
      const path=[]
      for(let n=el;n&&n!==content;n=n.parentElement){
        const p=n.parentElement
        if(!p)break
        path.unshift([n.tagName,[...p.children].indexOf(n)])
      }
      return path.length?{path,dy:r.top-cr.top}:null
    }
  }
  return null
}

// Resuelve el camino de índices contra el DOM actual. Devuelve null si la
// estructura ya no coincide (el ancla sigue pendiente para el próximo render).
export function resolveAnchor(content,path){
  let n=content
  for(const [tag,i] of path||[]){
    const k=n&&n.children?n.children[i]:null
    if(!k||k.tagName!==tag)return null
    n=k
  }
  return n&&n!==content?n:null
}
