/* Vendored minimal markdown->HTML renderer (safe subset) — no eval, no CDN,
 * no storage. Escapes HTML first and sanitizes link URLs (javascript:/data:)
 * per Heimdall H-03. Supports: headings, tables, lists, code blocks/inline,
 * bold/italic, blockquote, hr, links, and local PlantUML rendering.
 * PlantUML fences (```plantuml/```puml) render via /api/plantuml/svg/<b64url>. */
const esc = s => String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
const safeUrl = u => /^https?:\/\/[^\s<>]+$/i.test(u) && !/[\x00-\x1f\x7f]/.test(u) ? esc(u) : '#';
const inline = s => esc(s)
  .replace(/`([^`]+)`/g,'<code>$1</code>')
  .replace(/\*\*([^*]+)\*\*/g,'<strong>$1</strong>')
  .replace(/\*([^*\n]+)\*/g,'<em>$1</em>')
  .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g,(m,t,u)=>`<a href="${safeUrl(u)}" rel="noopener noreferrer" target="_blank">${t}</a>`);
const b64url = s => {
  const bytes = new TextEncoder().encode(String(s||''));
  let bin=''; for(const b of bytes) bin+=String.fromCharCode(b);
  return btoa(bin).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/g,'');
};
const isPlantumlLang = lang => /^(plantuml|puml|uml)$/i.test(String(lang||'').trim());
/* HTML comments are not content: hide them outside code fences, including
 * multi-line comments and the BLP section markers. Inside fences the text is
 * preserved verbatim (and escaped later), so a diagram can contain comments. */
const stripComments = src => {
  const out = []; let fence = false, comment = false;
  for (const line of String(src||'').split('\n')) {
    if (/^\s*```/.test(line)) { fence = !fence; out.push(line); continue; }
    if (fence) { out.push(line); continue; }
    let text = line;
    if (comment) {
      const end = text.indexOf('-->');
      if (end < 0) { out.push(''); continue; }
      text = text.slice(end + 3); comment = false;
    }
    while (true) {
      const start = text.indexOf('<!--');
      if (start < 0) break;
      const end = text.indexOf('-->', start + 4);
      if (end < 0) { text = text.slice(0, start); comment = true; break; }
      text = text.slice(0, start) + text.slice(end + 3);
    }
    out.push(text);
  }
  return out.join('\n');
};
const slug = (s, used) => {
  let base = String(s||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')
    .replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'').slice(0,64) || 'sec';
  let id = base, n = 2;
  while(used.has(id)) id = base + '-' + n++;
  used.add(id);
  return id;
};
export function md(src){
  const lines = stripComments(src).split('\n');
  let html='', i=0, inCode=false, fenceLang='', fenceBuf=[], list=null, table=null, pumlN=0;
  const used = new Set();
  const closeBlocks=()=>{ if(list){html+=`</${list}>`;list=null} if(table){html+='</table>';table=null} };
  const flushFence=()=>{
    const code = fenceBuf.join('\n');
    if(isPlantumlLang(fenceLang) || /@startuml/.test(code)){
      const enc = b64url(code);
      const id = `puml-${++pumlN}`;
      const capM = code.match(/^\s*'?\s*@name\s*:\s*(.+)$/m) || code.match(/^\s*title\s+(.+)$/m) || code.match(/^\s*caption\s+(.+)$/m);
      const caption = capM ? capM[1].trim() : '';
      html += `<figure class="md-puml" id="${id}" data-puml="${enc}" data-fmt="svg" data-puml-name="${esc(id)}">`
        + `<div class="md-puml-bar">`
        + `<span class="tiny muted">${caption?esc(caption):'PlantUML'}</span>`
        + `<div class="md-puml-actions">`
        + `<button type="button" class="button tinybtn" data-puml-act="retry" data-puml-target="${id}">Reintentar</button>`
        + `<button type="button" class="button tinybtn" data-puml-act="copy-src" data-puml-target="${id}">Copiar fuente</button>`
        + `<button type="button" class="button tinybtn" data-puml-act="copy-svg" data-puml-target="${id}" disabled>Copiar SVG</button>`
        + `<button type="button" class="button tinybtn" data-puml-act="download-svg" data-puml-target="${id}" disabled>Descargar SVG</button>`
        + `<button type="button" class="button tinybtn" data-puml-act="download-puml" data-puml-target="${id}">Descargar .puml</button>`
        + `<button type="button" class="button tinybtn" data-puml-act="fit" data-puml-target="${id}" disabled>Ajustar</button>`
        + `<button type="button" class="button tinybtn" data-puml-act="zoom" data-puml-target="${id}" disabled>Ampliar</button>`
        + `</div></div>`
        + `<div class="md-puml-render" data-state="pending"><span class="tiny muted">Renderizando PlantUML…</span></div>`
        + `<details class="md-puml-src"><summary class="tiny muted">Ver fuente PlantUML</summary><pre class="mdcode"><code>${esc(code)}\n</code></pre></details>`
        + `</figure>`;
    } else {
      const langAttr = fenceLang ? ` data-lang="${esc(fenceLang)}"` : '';
      html += `<pre class="mdcode"${langAttr}><code>${esc(code)}\n</code></pre>`;
    }
    inCode=false; fenceLang=''; fenceBuf=[];
  };
  for(i=0;i<lines.length;i++){
    const ln=lines[i];
    const fence = ln.match(/^\s*```([\w-]*)\s*$/);
    if(fence){
      if(!inCode){ closeBlocks(); inCode=true; fenceLang=fence[1]||''; fenceBuf=[]; }
      else { flushFence(); }
      continue;
    }
    if(inCode){ fenceBuf.push(ln); continue }
    if(/^\s*$/.test(ln)){ closeBlocks(); continue }
    const h=ln.match(/^(#{1,6})\s+(.*)/);
    if(h){
      closeBlocks();
      const level = h[1].length;
      const text = h[2].trim();
      const id = slug(text, used);
      html += `<h${level} id="${esc(id)}" data-md-level="${level}">${inline(text)}</h${level}>`;
      continue;
    }
    if(/^\s*---+\s*$/.test(ln)){ closeBlocks(); html+='<hr>'; continue }
    if(/^\s*>/.test(ln)){ closeBlocks(); html+=`<blockquote>${inline(ln.replace(/^\s*>\s?/,''))}</blockquote>`; continue }
    const tr=ln.match(/^\s*\|(.+)\|\s*$/);
    if(tr){
      const cells=tr[1].split('|').map(c=>c.trim());
      if(cells.every(c=>/^:?-+:?$/.test(c))) continue;
      if(!table){ closeBlocks(); table=true; html+='<table class="mdtable">' }
      const next=lines[i+1]?.trim();
      const head=next&&/^\|(?:\s*:?-+:?\s*\|)+$/.test(next);
      html+='<tr>'+cells.map(c=>head?`<th scope="col">${inline(c)}</th>`:`<td>${inline(c)}</td>`).join('')+'</tr>';
      continue;
    }
    const ul=ln.match(/^\s*[-*+]\s+(.*)/), ol=ln.match(/^\s*\d+\.\s+(.*)/);
    if(ul||ol){
      const tag=ul?'ul':'ol', body=(ul||ol)[1];
      if(list!==tag){closeBlocks();list=tag;html+=`<${tag}>`}
      html+=`<li>${inline(body)}</li>`;
      continue;
    }
    if(list){html+=`</${list}>`;list=null}
    if(table){html+='</table>';table=null}
    html+=`<p>${inline(ln)}</p>`;
  }
  if(inCode) flushFence(); closeBlocks();
  return `<div class="md">${html}</div>`;
}
