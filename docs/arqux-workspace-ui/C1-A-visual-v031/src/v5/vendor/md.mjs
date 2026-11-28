/* Vendored minimal markdown->HTML renderer (safe subset) — no eval, no CDN,
 * no storage. Escapes HTML first and sanitizes link URLs (javascript:/data:)
 * per Heimdall H-03. Supports: headings, tables, lists, code blocks/inline,
 * bold/italic, blockquote, hr, links. Anything else renders as escaped text. */
const esc = s => s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
const safeUrl = u => /^https?:\/\/[^\s<>]+$/i.test(u) && !/[\x00-\x1f\x7f]/.test(u) ? esc(u) : '#';
const inline = s => esc(s)
  .replace(/`([^`]+)`/g,'<code>$1</code>')
  .replace(/\*\*([^*]+)\*\*/g,'<strong>$1</strong>')
  .replace(/\*([^*\n]+)\*/g,'<em>$1</em>')
  .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g,(m,t,u)=>`<a href="${safeUrl(u)}" rel="noopener noreferrer" target="_blank">${t}</a>`);
export function md(src){
  const lines = String(src||'').split('\n'); let html='', i=0, inCode=false, list=null, table=null;
  const closeBlocks=()=>{ if(list){html+=`</${list}>`;list=null} if(table){html+='</table>';table=null} };
  for(i=0;i<lines.length;i++){
    const ln=lines[i];
    if(/^```/.test(ln)){ if(!inCode)closeBlocks();inCode=!inCode; html+=inCode?'<pre class="mdcode"><code>':'</code></pre>'; continue }
    if(inCode){ html+=esc(ln)+'\n'; continue }
    if(/^\s*$/.test(ln)){ closeBlocks(); continue }
    const h=ln.match(/^(#{1,6})\s+(.*)/); if(h){ closeBlocks(); html+=`<h${h[1].length}>${inline(h[2])}</h${h[1].length}>`; continue }
    if(/^\s*---+\s*$/.test(ln)){ closeBlocks(); html+='<hr>'; continue }
    if(/^\s*>/.test(ln)){ closeBlocks(); html+=`<blockquote>${inline(ln.replace(/^\s*>\s?/,''))}</blockquote>`; continue }
    const tr=ln.match(/^\s*\|(.+)\|\s*$/);
    if(tr){
      const cells=tr[1].split('|').map(c=>c.trim());
      if(cells.every(c=>/^:?-+:?$/.test(c))) continue;   // separator row
      if(!table){ closeBlocks(); table=true; html+='<table class="mdtable">' }
      const next=lines[i+1]?.trim();const head=next&&/^\|(?:\s*:?-+:?\s*\|)+$/.test(next);html+='<tr>'+cells.map(c=>head?`<th scope="col">${inline(c)}</th>`:`<td>${inline(c)}</td>`).join('')+'</tr>';  continue
    }
    const ul=ln.match(/^\s*[-*+]\s+(.*)/), ol=ln.match(/^\s*\d+\.\s+(.*)/);
    if(ul||ol){ const tag=ul?'ul':'ol', body=(ul||ol)[1]; if(list!==tag){closeBlocks();list=tag;html+=`<${tag}>`} html+=`<li>${inline(body)}</li>`; continue }
    if(list){html+=`</${list}>`;list=null}
    if(table){html+='</table>';table=null}
    html+=`<p>${inline(ln)}</p>`;
  }
  if(inCode)html+='</code></pre>';closeBlocks(); return `<div class="md">${html}</div>`;
}
