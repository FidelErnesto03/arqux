// Localize authored UI strings only. Documents, event payloads, IDs and API keys stay untouched.
// BLP-009: registry-based i18n — one file per language in ./i18n/<code>.mjs, self-registered,
// fallback chain active → en → es. ES remains the canonical key language.
import enPack from './i18n/en.mjs'

const packs=new Map()
let lang='es'

export function registerLocale(code,pack){
  if(!code||!pack)return
  packs.set(code,{code,meta:pack.meta||{code,name:code,bcp47:code},dict:pack.dict||{},shell:pack.shell||{}})
}
export const locales=()=>[...packs.values()].map(p=>p.meta)
export const hasLocale=code=>packs.has(code)

const norm=code=>String(code||'').toLowerCase().split('-')[0]
const resolve=code=>{
  const c=norm(code)
  if(packs.has(c))return c
  for(const k of packs.keys())if(norm(packs.get(k).meta.bcp47)===c||k===code)return k
  return 'es'
}
const activeDict=()=>packs.get(lang)?.dict||{}
const activeShell=()=>packs.get(lang)?.shell||{}
const enDict=()=>packs.get('en')?.dict||{}

export const locale=()=>packs.get(lang)?.meta.bcp47||(lang==='es'?'es-AR':'en-US')
export const language=()=>lang

/* tr(es,en): legacy bilingual switch. En un idioma ≠ es, si existe traducción en
 * el dict activo gana; si no, cae a en y luego a es. La signatura no cambia. */
export const tr=(es,en)=>{
  if(lang==='es')return es
  const d=activeDict()
  if(Object.prototype.hasOwnProperty.call(d,es))return d[es]
  return en??es
}

export function setLocale(code){
  lang=resolve(code)
  if(typeof document!=='undefined')document.documentElement.lang=packs.get(lang)?.meta.bcp47||lang
}

/* uiText(claveES): dict del idioma activo → dict en → clave ES canónica. */
export const uiText=key=>{
  if(lang==='es')return key
  const d=activeDict()
  if(Object.prototype.hasOwnProperty.call(d,key))return d[key]
  const e=enDict()
  if(Object.prototype.hasOwnProperty.call(e,key))return e[key]
  return key
}

/* Pluralización por reglas del idioma activo. forms: {one,few,many,other} o
 * {one,other}; la forma seleccionada puede ser string o función(n). */
export function plural(n,forms){
  const rules=new Intl.PluralRules(locale())
  const f=forms[rules.select(n)]??forms.other??forms.one??''
  return typeof f==='function'?f(n):String(f).replace('{n}',n)
}

const originals=new WeakMap()
export function translateShell(doc){
  for(const el of doc.querySelectorAll('.skip-link,.search,.top *,#toolbox *,#tabs,#inspector,#overlay [data-act],.zoomfoot span,#zoomback [data-act],.top #theme9')){
    for(const node of [...el.childNodes,...el.attributes]){
      if(![2,3].includes(node.nodeType))continue
      const text=originals.get(node)||node.nodeValue
      const sh=activeShell()
      if(Object.prototype.hasOwnProperty.call(sh,text.trim())){
        originals.set(node,text);node.nodeValue=lang==='es'?text:text.replace(text.trim(),sh[text.trim()])
      }else if(lang==='es'&&originals.has(node)){
        node.nodeValue=originals.get(node)
      }
    }
  }
}

/* Carga lazy de un pack adicional: import('./i18n/<code>.mjs') y registro.
 * Devuelve el meta registrado o null si no existe el pack. */
export async function loadLocale(code){
  const c=norm(code)
  if(packs.has(c))return packs.get(c).meta
  try{
    const mod=await import(`./i18n/${c}.mjs`)
    const pack=mod.default||mod
    registerLocale(c,pack)
    return packs.get(c)?.meta||null
  }catch{
    return null
  }
}

registerLocale('en',enPack)
