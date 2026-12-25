// The persisted object is a projection. Never persist the live UI graph or a form.
export const isMap = o => !!o && typeof o === 'object' && !Array.isArray(o)
const validKey = id => typeof id === 'string' && /^[a-z][a-z0-9.-]{0,86}$/.test(id)
const only = (v, list, fallback=list[0]) => list.includes(v) ? v : fallback
const ids = a => [...new Set((Array.isArray(a)?a:[]).filter(validKey))].slice(0,128)
const strings = a => (Array.isArray(a)?a:[]).filter(v=>typeof v==='string'&&v.length>0&&v.length<=4096)
export const copy = x => JSON.parse(JSON.stringify(x))
export function group(g={}, offered=[]){
  const order=ids([ ...ids(g?.order), ...offered ])
  const part=k=>ids(g?.[k]).filter(i=>order.includes(i))
  return {order,hidden:part('hidden'),wide:part('wide'),collapsed:part('collapsed')}
}
export function modify(g,id,action,to,position){
  const x=group(g), i=x.order.indexOf(id)
  if(i<0)throw new RangeError('widget')
  if(['hidden','collapsed','wide'].includes(action)){
    x[action]=x[action].includes(id)?x[action].filter(k=>k!==id):[...x[action],id]
  }else if(action==='move'&&(position==='before'||position==='after')){
    const rest=x.order.filter(k=>k!==id)
    const t=rest.indexOf(to)
    if(t>=0){rest.splice(position==='after'?t+1:t,0,id);x.order=rest}
  }else{
    const j=action==='up'?i-1:action==='down'?i+1:action==='move'?x.order.indexOf(to):-1
    if(j>=0&&j<x.order.length)x.order.splice(j,0,...x.order.splice(i,1))
  }
  return x
}
export function workbench(raw,lang='es'){
  const p=isMap(raw)?raw:{}
  if(p.version!=null&&p.version!==1)throw Error('future')
  const entries=Object.entries(isMap(p.groups)?p.groups:{}).filter(([k])=>validKey(k))
  if(entries.length>96)throw Error('groups')
  /* BLP-009: el locale persistido acepta cualquier código corto de pack
   * (i18n/<code>.mjs); la whitelist ya no conoce los idiomas — el registro sí. */
  const validLocale=v=>typeof v==='string'&&/^[a-z]{2,3}(-[a-zA-Z0-9]{2,8}){0,2}$/.test(v)
  return {version:1, locale:validLocale(p.locale)?p.locale:lang,density:only(p.density,['comfortable','compact']),
    motion:only(p.motion,['system','reduce']),interval:only(p.interval,[0,15000,30000,60000,300000]),
    groups:Object.fromEntries(entries.map(([k,g])=>[k,group(g)]))}
}
export function appearance(p,lang){
  p=isMap(p)?p:{}
  const color=(v,d='')=>typeof v==='string'&&/^#[\da-f]{6}$/i.test(v)?v:d
  return {palette:only(p.palette,['arqux','sumi','bosque','oceano','custom']),accent:color(p.accent,'#D77A00'),
    theme:only(p.theme,['light','dark']),scale:only(p.scale,[100,90,110,125]),family:only(p.family,['system','serif','mono','rounded']),
    ink:color(p.ink),muted:color(p.muted),workbench:workbench(p.workbench,lang)}
}
const keys='project view filter traceTab knowledgeTab selCycle issueProject issueStatus issueSeverity selIssue traceEvent traceIssue brainMode contractViewMode identityMode knowledgeCapMode portfolioMode portfolioId portfolioMetric'.split(' ')
export function route(row){
  const id=strings([row?.id])[0]
  if(!id||id.startsWith('content:/')||id.includes('\u0000'))return null
  const r={id,view:'overview',filter:'all',scroll:0}
  for(const k of keys)if(strings([row[k]]).length)r[k]=row[k]
  if(id==='projects'){r.id='home';r.view='projects'}
  for(const k of ['scroll','page','tracePage','portfolioLimit'])if(Number.isFinite(row[k]))r[k]=Math.min(2147483647,Math.max(0,Math.floor(row[k])))
  if(strings(row.compare).length===2)r.compare=strings(row.compare)
  if(row.sourceOpen===true)r.sourceOpen=true
  return r
}
export function projectState(s,lang='es'){
  if(s?.schema_version!=null&&s.schema_version!==1)throw Error('future')
  const tabs=[],used=new Set()
  for(const t of Array.isArray(s?.tabs)?s.tabs:[]){
    if(!Number.isSafeInteger(t?.id)||t.id<=0||used.has(t.id)||!Array.isArray(t.stack))continue
    const stack=t.stack.map(route).filter(Boolean)
    if(stack.length){tabs.push({id:t.id,stack,pos:Math.max(0,Math.min(stack.length-1,Number.isInteger(t.pos)?t.pos:0))});used.add(t.id)}
  }
  if(!tabs.length)tabs.push({id:1,stack:[route({id:'home'})],pos:0})
  const max=Math.max(...tabs.map(t=>t.id))
  return {schema_version:1,tabs,active:used.has(s?.active)?s.active:tabs[0].id,next:Number.isSafeInteger(s?.next)&&s.next>max?s.next:max+1,
    favorites:strings(s?.favorites),recent:strings(s?.recent).slice(0,8),showHidden:s?.showHidden===true,
    compare:strings(s?.compare).length===2?strings(s.compare):null,prefs:appearance(s?.prefs,lang)}
}
export function restore(s,lang){
  const r=projectState(s,lang)
  for(const t of r.tabs)for(const row of t.stack)row.q=''
  return r
}
export function pair(projects,base,candidate){
  const all=[...new Set(projects.map(p=>p.id))]
  if(all.length<2)return null
  const a=only(candidate?.[0],all,only(base,all))
  return [a,only(candidate?.[1],all.filter(x=>x!==a))]
}
export function count(values){
  const v=values.filter(x=>Number.isSafeInteger(x)&&x>=0)
  const sum=v.reduce((s,n)=>s+n,0)
  const overflow=!Number.isSafeInteger(sum)
  return {value:v.length&&!overflow?sum:null,known:v.length,total:values.length,partial:overflow||v.length!==values.length}
}
export function contrast(a,b){
  function l(x){return x.slice(1).match(/../g).map(n=>parseInt(n,16)/255).reduce((s,n,i)=>s+[.2126,.7152,.0722][i]*(n<=.04045?n/12.92:((n+.055)/1.055)**2.4),0)}
  const x=l(a),y=l(b)
  return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)
}
const eq=(x,y)=>JSON.stringify(x)===JSON.stringify(y)
export function merge(base,local,server,choose=''){
  const conflicts=[]
  function resolve(a,b,c,path){
    if(eq(a,b))return c
    if(eq(a,c)||eq(b,c))return b
    if(['','prefs','prefs.workbench','prefs.workbench.groups'].includes(path)&&[a,b,c].every(isMap)){
      const o={}
      for(const k of new Set([...Object.keys(a),...Object.keys(b),...Object.keys(c)])){
        const value=resolve(a[k],b[k],c[k],path?path+'.'+k:k)
        if(value!==undefined)o[k]=value
      }
      return o
    }
    conflicts.push(path)
    return choose==='remote'?c:b
  }
  // The navigation stack and its pointers must always come from the same writer.
  function split(s){
    const {tabs,active,next,...rest}=s
    return {...rest,navigation:{tabs,active,next}}
  }
  const {navigation,...value}=resolve(split(base),split(local),split(server),'')
  return {value:{...value,...navigation},conflicts}
}
export function storage({read,write,status,apply,lang}){
  let base,tag,queue,paused=false,running=false,conflict=null,closed=false
  async function start(){
    const result=await read()
    if(closed)return
    if(!result.etag)throw Error('revision')
    tag=result.etag
    base=projectState(result.state,result.state?'es':lang)
    return copy(base)
  }
  async function flush(){
    if(closed||running||paused||!queue||!tag)return
    running=true
    let tries=0
    try{
      while(queue&&!closed){
        const local=queue
        if(eq(base,local)){queue=null;status('saved');break}
        status('saving')
        if(new TextEncoder().encode(JSON.stringify(local)).length>262144)throw Error('size')
        const res=await write(local,tag)
        if(closed)return
        if(res.status===412&&tries++<3){
          const r=await read()
          if(closed)return
          if(!r.etag)throw Error('revision')
          const remote=projectState(r.state)
          const m=merge(base,queue,remote)
          if(m.conflicts.length){paused=true;conflict={remote,etag:r.etag};status('conflict',m.conflicts);break}
          base=remote;tag=r.etag;queue=m.value;apply(copy(queue));continue
        }
        if(!res.ok||!res.saved||!res.etag)throw Error(res.status===413?'size':'save')
        tag=res.etag;base=local
        if(queue===local)queue=null
        if(!queue)status('saved')
      }
    }catch(e){if(!closed){paused=true;status(e.message==='size'?'size':'failed')}}
    finally{running=false}
  }
  return {start,write(value){
    if(closed||!base)return
    queue=projectState(value);return flush()
  },retry(choice){
    if(conflict){
      if(!['remote','local'].includes(choice))return
      queue=merge(base,queue,conflict.remote,choice).value
      base=conflict.remote;tag=conflict.etag;conflict=null;apply(copy(queue))
    }
    paused=false;return flush()
  },pending:()=>!!queue,close(){closed=true;base=queue=conflict=null;tag=''}}
}
