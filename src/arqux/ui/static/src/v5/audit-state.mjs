import {uiText,locale as uiLocale} from './locale.mjs'
/* V6 audit remediation: pure, read-only scope and resource primitives. */
export function projectPath(projects,id){
  const seen=new Set();
  function resolve(key){
    if(seen.has(key))throw Error(uiText("Ámbito cíclico"));seen.add(key);
    const p=projects.find(x=>x.id===key);
    if(!p||p.present===false)throw Error(uiText("Proyecto no disponible"));
    const path=p.relpath||(p.parent?`${resolve(p.parent)}/${p.id}`:p.id);
    if(typeof path!=='string'||path.startsWith('/')||path.split('/').some(x=>!x||x==='.'||x==='..')||/[\\\x00-\x1f]/.test(path))throw Error(uiText("Ruta de proyecto no válida"));
    return path;
  }
  return resolve(id);
}
export function selectScoped(entities,kind,project,cycle=null){return [...entities].filter(e=>e.scope?.kind===kind&&e.scope.project===project&&(!cycle||e.scope.cycle===cycle));}
export function mayNavigateAfterRead(owner,origin,currentTab,currentState,revision,currentRevision){return owner===currentTab&&origin===currentState&&revision===currentRevision;}
export function validateDrill(data,scope,project){
  if(!data||data.live!==true||data.scope!==scope)throw Error(uiText("Respuesta de otro ámbito o sin ámbito"));
  if(data.project?.id!=null&&data.project.id!==project&&data.project.id!==scope)throw Error(uiText("Proyecto de respuesta no coincide"));
  for(const [key,withCycle] of [['cycles',false],['blps',true],['tasks',true]]){
    if(!Array.isArray(data[key]))throw Error(`${uiText("Colección")} ${key} ${uiText("ausente")}`);
    const seen=new Set();for(const r of data[key]){
      if(!r||typeof r.id!=='string'||!r.id||r.id.includes('/')||(withCycle&&(typeof r.cycle!=='string'||!r.cycle||r.cycle.includes('/'))))throw Error(uiText("Identidad incompleta"));
      if(r.project!=null&&r.project!==project&&r.project!==scope)throw Error(uiText("Fila de otro proyecto"));
      const k=withCycle?`${r.cycle}/${r.id}`:r.id;if(seen.has(k))throw Error(uiText("Identidad duplicada"));seen.add(k);
    }
  }
  return data;
}
export function requireArray(data,key){if(!Array.isArray(data?.[key]))throw Error(`${uiText("Respuesta inválida: falta")} ${key}`);return data[key];}
export function requireText(data,key){if(typeof data?.[key]!=='string')throw Error(`${uiText("Respuesta inválida: falta")} ${key}`);return data[key];}
export function resourceStore(onChange,onError=()=>{}){
  let generation=0;const records=new Map();
  return {get(key,load){if(!records.has(key)){const g=generation,r={state:'loading',at:null};records.set(key,r);Promise.resolve().then(load).then(data=>{if(g!==generation||records.get(key)!==r)return;r.state='success';r.data=data;r.at=new Date().toISOString();onChange();},error=>{if(g!==generation||records.get(key)!==r)return;r.state='error';r.error=String(error?.message||error);onError(r.error);onChange();});}return records.get(key);},set(key,data){records.set(key,{state:'success',data,at:new Date().toISOString()});onChange();},retry(key){records.delete(key);},clear(){generation++;records.clear();}};
}
export function attentionCounts(reported,rows,hidden){return {reported:reported??null,loaded:rows.length,visible:rows.filter(r=>!hidden.has(r.key)).length,hidden:rows.filter(r=>hidden.has(r.key)).length};}
export function coverageLabel(n,total){return `${n} ${uiText("registros incluidos /")} ${total==null?uiText("total desconocido"):total+' reportados'}`;}
export function sortAttention(rows){const name=r=>String(r.projectName||r.project||'');return [...rows].sort((a,b)=>name(a).localeCompare(name(b),'es')||String(a.id).localeCompare(String(b.id),'es')||String(a.cycle||'').localeCompare(String(b.cycle||''),'es'));}
export function attentionCoverage(loaded,reported,consulted){const base=`${loaded} ${uiText("incluidos /")} ${reported==null?uiText("total desconocido"):reported+' reportados'}`;return consulted&&consulted.length?`${base} ${uiText("· proyectos consultados:")} ${consulted.join(', ')}`:base;}
export function attentionEmpty(reported,hidden){if(hidden>0)return `${uiText("No hay filas visibles;")} ${hidden} ${uiText("ocultas localmente. Esto no equivale a cero bloqueos.")}`;if(typeof reported==='number'&&reported>0)return `${uiText("No hay casos confirmados entre las fuentes consultadas;")} ${reported} ${uiText("reportados sin detalle.")}`;return uiText("No hay bloqueos reportados entre las fuentes consultadas.");}
export const CONFIDENCE_ORDER=['decision','warning','false-positive','info'];
const CONFIDENCE_LABEL={get decision(){return uiText("Requiere decisión")},get warning(){return uiText("Advertencia")},get 'false-positive'(){return uiText("Falso positivo")},get info(){return uiText("Informativo")}};
const CONFIDENCE_GROUP={get decision(){return uiText("Requiere tu decisión")},get warning(){return uiText("Advertencia")},get 'false-positive'(){return uiText("Solo información · chequeo a corregir")},get info(){return uiText("Solo información")}};
const OWNER_LABEL={get session(){return uiText("Sesión / ejecución dueña")},get governor(){return uiText("Gobernador")},get product(){return uiText("Producto")},get unknown(){return uiText("Sin dueño")}};
export function confidenceSeverityLabel(severity){return CONFIDENCE_LABEL[severity]||CONFIDENCE_LABEL.info;}
export function confidenceGroupLabel(severity){return CONFIDENCE_GROUP[severity]||CONFIDENCE_GROUP.info;}
export function confidenceView(signal){
  const d=signal||{},severity=CONFIDENCE_ORDER.includes(d.severity)?d.severity:'info';
  const technical=d.technical_detail||[d.id,d.kind].filter(Boolean).join(' · ')||uiText("Sin detalle técnico");
  return {
    id:d.id||'',
    kind:d.kind||'',
    severity,
    label:confidenceSeverityLabel(severity),
    title:d.title||technical,
    summary:d.summary||d.detail||uiText("Sin resumen disponible."),
    impact:d.impact||'',
    action:d.action||'',
    owner:d.owner||'unknown',
    ownerLabel:OWNER_LABEL[d.owner]||OWNER_LABEL.unknown,
    technical,
  };
}
export function confidenceGroups(drift){
  const groups=new Map(CONFIDENCE_ORDER.map(s=>[s,[]]));
  for(const d of Array.isArray(drift)?drift:[]){const v=confidenceView(d);groups.get(v.severity).push(v);}
  return CONFIDENCE_ORDER.map(severity=>({severity,label:confidenceGroupLabel(severity),items:groups.get(severity)})).filter(g=>g.items.length);
}
export function searchScope(entity,projects,base='ARQUX'){const id=String(entity?.id||''),project=entity?.scope?.project||(id.startsWith('p:')?entity.raw.id:base);let path=null;try{path=projectPath(projects,project)+'/.arqux'}catch{}return {project,path};}
export function corpusHits(matches,path,limit=12){if(!path)return {hits:[],total:0,partial:false};const rel=(Array.isArray(matches)?matches:[]).map(f=>{const n=String(f).replace(/\\/g,'/'),marker='/'+path+'/';return n.startsWith(path+'/')?n.slice(path.length+1):n.includes(marker)?n.slice(n.indexOf(marker)+marker.length):null}).filter(r=>r!==null&&!r.split('/').includes('..'));return {hits:rel.slice(0,limit),total:rel.length,partial:rel.length>limit};}
export function searchIsCurrent(request,generation,dialog,query,current){return request===generation&&dialog==='search'&&query===current;}
export function evidenceRef(id,project){const ref=String(id||''),p=String(project||'');return /^E[_-]?\d+$/i.test(ref)&&p?{project:p,event:ref}:null;}
export const GLOSARIO={
  get HUMAN(){return uiText("Aprobación que solo puede dar una persona responsable; no se infiere de contadores.")},
  get BLP(){return uiText("Blueprint: plan de trabajo gobernado dentro de un ciclo.")},
  get AC(){return uiText("Criterio de aceptación verificable de un blueprint.")},
  get MCP(){return uiText("Canal gobernado por el que los agentes leen el estado del proyecto.")},
  get PULSE(){return uiText("Registro cronológico de evidencia del cerebro del proyecto.")},
  get LNG(){return uiText("Lección operativa aprendida; etapa intermedia del aprendizaje.")},
  get KNW(){return uiText("Conocimiento consolidado y elevado desde lecciones.")},
  get SKILL(){return uiText("Capacidad reutilizable publicada como skill.")},
  get timelog(){return uiText("Registro nativo de actividad por sesión; una ventana abierta no es tiempo productivo.")},
  get 'evidence.read'(){return uiText("Handler de solo lectura que devuelve un evento verificado del PULSE.")},
  get 'evidence.list'(){return uiText("Handler que lista los eventos de evidencia del proyecto.")},
  get 'blueprint.read'(){return uiText("Handler que lee un blueprint completo dentro de su ciclo.")},
  get 'blueprint.list'(){return uiText("Handler que lista los blueprints de un ciclo.")},
  get 'task.read'(){return uiText("Handler que lee una tarea gobernada.")},
  get 'task.list'(){return uiText("Handler que lista las tareas de un ciclo.")},
  get 'cycle.list'(){return uiText("Handler que lista los ciclos del proyecto.")},
  get 'indicators.project'(){return uiText("Handler que calcula los indicadores de un proyecto.")},
  get 'indicators.cycle'(){return uiText("Handler que calcula los indicadores de un ciclo.")},
  get 'indicators.blueprint'(){return uiText("Handler que calcula los indicadores de un blueprint.")},
  get 'indicators.task'(){return uiText("Handler que calcula los indicadores de una tarea.")},
  get 'session.status'(){return uiText("Handler que devuelve los metadatos de una sesión.")},
  get 'timelog.query'(){return uiText("Handler de solo lectura del timelog de una sesión.")},
  get 'cortex.corpus.query'(){return uiText("Búsqueda de documentos del corpus del proyecto.")},
  get 'cortex.corpus.list'(){return uiText("Listado de archivos del corpus del proyecto.")},
  get 'workspace.status'(){return uiText("Handler que resume el estado del workspace.")},
  get 'project.status'(){return uiText("Handler que resume el estado de un proyecto.")},
  get 'issue.list'(){return uiText("Handler que lista las incidencias del proyecto.")},
  get 'issue.read'(){return uiText("Handler que lee una incidencia.")},
  get 'identity.get'(){return uiText("Handler que devuelve el contrato de una identidad.")},
  get 'skill.list'(){return uiText("Handler que lista las skills disponibles.")},
  get 'loop.list'(){return uiText("Handler que lista los loops registrados.")},
  get 'governance.health'(){return uiText("Control de salud de la gobernanza.")}
};
export function glosario(term){return GLOSARIO[String(term||'')]||null;}
