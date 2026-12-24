/* FreshnessIndicator — único punto de verdad de frescura del portal (§spec.8 D-3).
 *
 * Sustituye a las superficies dispersas que competían: el banner `source-warning`,
 * `freshness()`, `sourceMode()`, `scopeStatus()` por proyecto y los notices de
 * «lectura no disponible» sueltos. Un solo punto en la topbar comunica el estado
 * `vivo | obsoleto | error | leyendo` con `aria-live="polite"` y un detalle bajo
 * demanda en popover — el aviso de «última lectura válida» es un atributo del
 * indicador, nunca un bloque que desplace el contenido.
 *
 * Estado puro: este módulo no toca el DOM ni el estado global — recibe el
 * contexto y devuelve estado/etiqueta/detalle. app.mjs lo monta sobre
 * #sourceBadge + #freshPop.
 */

// Estado canónico de frescura. `queued`/`pending` cuentan como "leyendo" (hay una
// lectura en curso o por cargar); `offline`/sin token es una lectura congelada.
export function freshnessState(ctx){
  const {connection,pending=false,refreshQueued=false,example=false,hasToken=false,offline=false}=ctx;
  if(example)return 'demo';
  if(!hasToken||offline)return 'frozen';
  if(connection==='loading'||pending||refreshQueued)return 'reading';
  if(connection==='error')return 'error';
  if(connection==='live')return 'live';
  return 'stale';
}

// Metadatos por estado: clase del dot + clave de etiqueta. El consumidor pasa
// `tr(es,en)` para localizar; el indicador nunca comunica solo por color (WCAG).
export function freshnessMeta(state,tr){
  const map={
    live:   {cls:'ok',   label:()=>tr('Vivo','Live')},
    stale:  {cls:'warn', label:()=>tr('Anterior','Stale')},
    error:  {cls:'err',  label:()=>tr('Anterior','Stale')},
    reading:{cls:'read', label:()=>tr('Leyendo','Reading')},
    frozen: {cls:'warn', label:()=>tr('Congelado','Frozen')},
    demo:   {cls:'warn', label:()=>'DEMO'},
  };
  const m=map[state]||map.stale;
  return {cls:m.cls,label:typeof m.label==='function'?m.label():m.label};
}

// Detalle bajo demanda (popover): líneas de procedencia. `parts` ya vienen
// localizados/formateados por el consumidor; aquí solo se ensamblan.
export function freshnessDetail(parts){
  return parts.filter(Boolean);
}
