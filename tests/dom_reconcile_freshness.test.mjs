import test from 'node:test'
import assert from 'node:assert/strict'
import {diffPanels,reconcileChildren,patchNode} from '../src/arqux/ui/static/src/v5/dom-reconcile.mjs'
import {freshnessState,freshnessMeta,freshnessDetail} from '../src/arqux/ui/static/src/v5/freshness-indicator.mjs'

/* Minimal fake-DOM — only what dom-reconcile touches: nodeType/nodeName/
 * childNodes/attributes/dataset/className/id/textContent/parentNode + the four
 * mutators (remove/insertBefore/cloneNode/replaceWith/set/removeAttribute). */
class FAttr{constructor(n,v){this.name=n;this.value=v}}
class FNode{constructor(t){this.nodeType=t;this.parentNode=null;this.childNodes=[]}
  get nextSibling(){if(!this.parentNode)return null;const i=this.parentNode.childNodes.indexOf(this);return this.parentNode.childNodes[i+1]||null}
  get firstChild(){return this.childNodes[0]||null}
  remove(){if(this.parentNode){const i=this.parentNode.childNodes.indexOf(this);if(i>=0)this.parentNode.childNodes.splice(i,1);this.parentNode=null}}
  replaceWith(n){const p=this.parentNode;if(!p)return;const i=p.childNodes.indexOf(this);if(i>=0){n.parentNode=p;p.childNodes[i]=n}this.parentNode=null}
  insertBefore(node,ref){if(node.parentNode)node.remove();node.parentNode=this;const i=ref?this.childNodes.indexOf(ref):-1;
    if(i<0)this.childNodes.push(node);else this.childNodes.splice(i,0,node);return node}
  append(c){return this.insertBefore(c,null)}}
class FText extends FNode{constructor(t){super(3);this.nodeName='#text';this.textContent=t}
  cloneNode(){return new FText(this.textContent)}}
class FEl extends FNode{
  constructor(tag,attrs={},html=''){
    super(1);this.nodeName=tag.toUpperCase();this._attrs=new Map();this.dataset={};
    this.id='';this.className='';this.textContent=''
    for(const [k,v] of Object.entries(attrs))this.setAttribute(k,v)
    if(html)this.innerHTML=html
  }
  get attributes(){return [...this._attrs].map(([name,value])=>new FAttr(name,value))}
  get childElementCount(){return this.childNodes.filter(n=>n.nodeType===1).length}
  set innerHTML(html){this.childNodes=[];const re=/<(\w+)([^>]*)>([^<]*)<\/\1>|([^<]+)/g;let m;
    while((m=re.exec(html))){if(m[4]!=null&&m[4].trim()){const t=new FText(m[4]);t.parentNode=this;this.childNodes.push(t)}
      else if(m[1]){const el=new FEl(m[1]);const at=/([\w-]+)="([^"]*)"/g;let a;while((a=at.exec(m[2])))el.setAttribute(a[1],a[2]);
        if(m[3]){const t=new FText(m[3]);t.parentNode=el;el.childNodes.push(t)}el.parentNode=this;this.childNodes.push(el)}}}
  setAttribute(k,v){this._attrs.set(k,String(v));if(k==='id')this.id=String(v);if(k==='class')this.className=String(v);
    if(k.startsWith('data-'))this.dataset[k.slice(5).replace(/-(\w)/g,(_,c)=>c.toUpperCase())]=String(v)}
  removeAttribute(k){this._attrs.delete(k);if(k==='id')this.id='';if(k==='class')this.className='';
    if(k.startsWith('data-'))delete this.dataset[k.slice(5).replace(/-(\w)/g,(_,c)=>c.toUpperCase())]}
  cloneNode(deep){const c=new FEl(this.nodeName);for(const [k,v] of this._attrs)c.setAttribute(k,v);c.textContent=this.textContent;
    if(deep)for(const ch of this.childNodes)c.append(ch.cloneNode(true));return c}
}
const el=(tag,attrs,html)=>new FEl(tag,attrs,html)
const sigs=r=>r.childNodes.filter(n=>n.nodeType===1).map(n=>n.nodeName+'.'+(n.dataset?.widget||n.className||n.id||''))

// ——— diffPanels / reconcileChildren ———
test('diffPanels conserva el nodo vivo con clave (data-widget) y parchea su contenido',()=>{
  const root=el('div');const live=el('section',{'data-widget':'vision'});live.append(el('p',{},'old'));root.append(live)
  const fresh=el('section',{'data-widget':'vision'});fresh.append(el('p',{},'new'))
  diffPanels(root,[fresh])
  assert.equal(root.childNodes[0],live,'el panel keyed se conserva (no reemplaza)')
  assert.equal(live.childNodes[0].childNodes[0].textContent,'new','contenido parcheado in-situ')
})

test('diffPanels inserta keyed nuevo entre conservados y reordena keyed',()=>{
  const root=el('div');const a=el('section',{'data-widget':'a'});const b=el('section',{'data-widget':'b'});root.append(a);root.append(b)
  diffPanels(root,[el('section',{'data-widget':'b'}),el('section',{'data-widget':'x'}),el('section',{'data-widget':'a'})])
  assert.deepEqual(sigs(root),['SECTION.b','SECTION.x','SECTION.a'])
  assert.equal(root.childNodes[0],b,'b preservado y movido a la cabeza')
  assert.equal(root.childNodes[2],a,'a preservado')
  assert.equal(root.childNodes[1].dataset.widget,'x','x clonado en medio')
})

test('diffPanels retira efímeros (data-ephemeral / data-widget=sessions) y whitespace',()=>{
  const root=el('div');const a=el('section',{'data-widget':'a'});const w=el('section',{'data-widget':'context','data-ephemeral':'1'})
  const t=new FText('   ');root.append(a);root.append(w);root.append(t)
  diffPanels(root,[el('section',{'data-widget':'a'})])
  assert.deepEqual(sigs(root),['SECTION.a'])
  assert.equal(root.childNodes.includes(w),false,'efímero retirado (se re-monta tras el diff)')
})

test('diffPanels retira texto viejo no consumido (sin duplicar)',()=>{
  const p=el('p',{},'old text');const root=el('div');root.append(p)
  diffPanels(root,[el('p',{},'new text')])
  const texts=p.childNodes.filter(n=>n.nodeType===3).map(n=>n.textContent)
  assert.deepEqual(texts,['new text'],'el texto viejo se retira, no se concatena')
})

test('patchNode preserva open/data-widget/data-ephemeral aunque el clon no los traiga (D-2)',()=>{
  const live=el('details',{'data-widget':'sessions',open:'','data-ephemeral':'1'});const fresh=el('details',{})
  patchNode(live,fresh)
  assert.ok(live._attrs.has('open'),'open preservado')
  assert.equal(live.dataset.widget,'sessions','data-widget preservado')
  assert.equal(live.dataset.ephemeral,'1','data-ephemeral preservado')
})

test('reconcileChildren no toca el DOM cuando nada cambió',()=>{
  const root=el('div');const a=el('section',{'data-widget':'a'});a.append(el('b',{},'x'));root.append(a)
  const fresh=el('section',{'data-widget':'a'});fresh.append(el('b',{},'x'))
  const before=a.childNodes[0]
  reconcileChildren(root,[fresh])
  assert.equal(root.childNodes[0],a);assert.equal(a.childNodes[0],before)
})

// ——— freshness-indicator ———
test('freshnessState mapea conexión+pending a los 4 estados + demo/frozen',()=>{
  assert.equal(freshnessState({connection:'live',hasToken:true}),'live')
  assert.equal(freshnessState({connection:'loading',hasToken:true}),'reading')
  assert.equal(freshnessState({connection:'live',pending:true,hasToken:true}),'reading')
  assert.equal(freshnessState({connection:'live',refreshQueued:true,hasToken:true}),'reading')
  assert.equal(freshnessState({connection:'error',hasToken:true}),'error')
  assert.equal(freshnessState({connection:'offline',hasToken:true}),'stale')
  assert.equal(freshnessState({connection:'live',hasToken:false}),'frozen')
  assert.equal(freshnessState({connection:'live',hasToken:true,example:true}),'demo')
})
test('freshnessMeta: estado nunca solo por color — dot + etiqueta textual (WCAG)',()=>{
  const tr=(es,en)=>es
  for(const s of ['live','stale','error','reading','frozen','demo']){
    const m=freshnessMeta(s,tr);assert.ok(m.cls&&m.label,`${s} tiene dot-cls + etiqueta`)
  }
  assert.equal(freshnessMeta('error',tr).cls,'err')
  assert.equal(freshnessMeta('reading',tr).label,'Leyendo')
})
test('freshnessDetail filtra nulos y ensambla líneas',()=>{
  assert.deepEqual(freshnessDetail(['a',null,'b',false,'c']),['a','b','c'])
})

test('repeated locale changes keep one action icon after text replacement',()=>{
  const button=el('button')
  button.append(new FText('Review'))
  button.append(el('span',{class:'ico'}))
  for(const label of ['Revisar','Review','Revisar']){
    reconcileChildren(button,[new FText(label),el('span',{class:'ico'})])
    assert.equal(button.childNodes.length,2)
    assert.equal(button.childNodes[0].textContent,label)
    assert.deepEqual(sigs(button),['SPAN.ico'])
  }
})
test('keyed node with a different tag is replaced only once',()=>{
  const root=el('section')
  root.append(el('div',{id:'indicator'}))
  reconcileChildren(root,[el('button',{id:'indicator'})])
  assert.deepEqual(sigs(root),['BUTTON.indicator'])
})
