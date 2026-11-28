/* V6 audit remediation: pure, read-only scope and resource primitives. */
export function projectPath(projects,id){
  const seen=new Set();
  function resolve(key){
    if(seen.has(key))throw Error('Ámbito cíclico');seen.add(key);
    const p=projects.find(x=>x.id===key);
    if(!p||p.present===false)throw Error('Proyecto no disponible');
    const path=p.relpath||(p.parent?`${resolve(p.parent)}/${p.id}`:p.id);
    if(typeof path!=='string'||path.startsWith('/')||path.split('/').some(x=>!x||x==='.'||x==='..')||/[\\\x00-\x1f]/.test(path))throw Error('Ruta de proyecto no válida');
    return path;
  }
  return resolve(id);
}
export function selectScoped(entities,kind,project,cycle=null){return [...entities].filter(e=>e.scope?.kind===kind&&e.scope.project===project&&(!cycle||e.scope.cycle===cycle));}
export function validateDrill(data,scope,project){
  if(!data||data.live!==true||data.scope!==scope)throw Error('Respuesta de otro ámbito o sin ámbito');
  if(data.project?.id!=null&&data.project.id!==project&&data.project.id!==scope)throw Error('Proyecto de respuesta no coincide');
  for(const [key,withCycle] of [['cycles',false],['blps',true],['tasks',true]]){
    if(!Array.isArray(data[key]))throw Error(`Colección ${key} ausente`);
    const seen=new Set();for(const r of data[key]){
      if(!r||typeof r.id!=='string'||!r.id||r.id.includes('/')||(withCycle&&(typeof r.cycle!=='string'||!r.cycle||r.cycle.includes('/'))))throw Error('Identidad incompleta');
      if(r.project!=null&&r.project!==project&&r.project!==scope)throw Error('Fila de otro proyecto');
      const k=withCycle?`${r.cycle}/${r.id}`:r.id;if(seen.has(k))throw Error('Identidad duplicada');seen.add(k);
    }
  }
  return data;
}
export function requireArray(data,key){if(!Array.isArray(data?.[key]))throw Error(`Respuesta inválida: falta ${key}`);return data[key];}
export function requireText(data,key){if(typeof data?.[key]!=='string')throw Error(`Respuesta inválida: falta ${key}`);return data[key];}
export function resourceStore(onChange,onError=()=>{}){
  let generation=0;const records=new Map();
  return {get(key,load){if(!records.has(key)){const g=generation,r={state:'loading',at:null};records.set(key,r);Promise.resolve().then(load).then(data=>{if(g!==generation||records.get(key)!==r)return;r.state='success';r.data=data;r.at=new Date().toISOString();onChange();},error=>{if(g!==generation||records.get(key)!==r)return;r.state='error';r.error=String(error?.message||error);onError(r.error);onChange();});}return records.get(key);},retry(key){records.delete(key);},clear(){generation++;records.clear();}};
}
export function attentionCounts(reported,rows,hidden){return {reported:reported??null,loaded:rows.length,visible:rows.filter(r=>!hidden.has(r.key)).length,hidden:rows.filter(r=>hidden.has(r.key)).length};}
export function coverageLabel(n,total){return `${n} registros incluidos / ${total==null?'total desconocido':total+' reportados'}`;}
