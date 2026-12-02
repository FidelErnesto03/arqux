#!/usr/bin/env python3
"""Build the self-contained ArqUX product-audit HTML from the Markdown source.

Pipeline: pandoc (Markdown -> HTML fragment with TOC) -> inline PlantUML SVGs ->
wrap in the audit template. No external assets: the artifact is a single file.
"""
from __future__ import annotations

import html
import re
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent
MD = BASE / "AUDITORIA-PRODUCTO-ARQUX-2026-12-02.md"
BODY = BASE / "body.html"
OUT = BASE / "index.html"

subprocess.run(
    [
        "pandoc", str(MD), "-f", "markdown", "-t", "html5",
        "--standalone", "--toc", "--toc-depth=3", "--no-highlight",
        "-o", str(BODY),
    ],
    check=True,
)
doc = BODY.read_text(encoding="utf-8")
body_match = re.search(r"<body[^>]*>(.*)</body>", doc, re.S)
if not body_match:
    raise SystemExit("pandoc did not produce a <body>")
body = body_match.group(1)

# Extract the TOC and place it in the sidebar.
toc_match = re.search(r'<nav id="TOC".*?</nav>', body, re.S)
toc = toc_match.group(0) if toc_match else ""
if toc:
    body = body.replace(toc, "", 1)
    toc = toc.replace('<nav id="TOC"', '<nav id="TOC" aria-label="Tabla de contenido"', 1)

# Wrap wide tables so they scroll horizontally on narrow screens.
body = re.sub(r"(<table>.*?</table>)", r'<div class="table-wrap">\1</div>', body, flags=re.S)

# Inline every PlantUML SVG so the artifact has zero external resources.
def inline_figure(match: re.Match[str]) -> str:
    src, alt = match.group(1), match.group(2)
    svg_path = BASE / src
    svg = svg_path.read_text(encoding="utf-8")
    svg = re.sub(r"^\s*<\?xml[^>]*>\s*", "", svg)
    alt_text = html.unescape(alt)
    label = html.escape(alt_text, quote=True)
    svg = svg.replace("<svg ", f'<svg role="img" aria-label="{label}" ', 1)
    size = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    wide = bool(size and float(size.group(1)) > 1200)
    cls = "diagram wide" if wide else "diagram"
    attrs = ' tabindex="0"' if wide else ""
    hint = (
        '<p class="diagram-hint">Diagrama ancho · desplazá horizontalmente →</p>'
        if wide else ""
    )
    return (
        f'<figure class="{cls}"{attrs}>{svg}{hint}'
        f'<figcaption>{alt}</figcaption></figure>'
    )

body = re.sub(
    r'<figure>\s*<img src="(diagrams/[^"]+)"\s+alt="([^"]*)"\s*/?>\s*'
    r"<figcaption[^>]*>.*?</figcaption>\s*</figure>",
    inline_figure,
    body,
    flags=re.S,
)
# Safety net for an image not wrapped by pandoc's figure.
body = re.sub(
    r'<img src="(diagrams/[^"]+)"\s+alt="([^"]*)"[^>]*/?>',
    inline_figure,
    body,
    flags=re.S,
)

KPIS = """
<section class="kpis" aria-label="Cifras del corte">
  <div class="kpi"><b>24</b><span>proyectos gobernados</span></div>
  <div class="kpi"><b>688</b><span>blueprints</span></div>
  <div class="kpi"><b>4.506</b><span>eventos PULSE</span></div>
  <div class="kpi"><b>734</b><span>lecciones</span></div>
  <div class="kpi"><b>123</b><span>handlers</span></div>
  <div class="kpi"><b>3.404</b><span>pruebas verdes</span></div>
</section>
"""
body = body.replace("</blockquote>", "</blockquote>" + KPIS, 1)

TEMPLATE = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="description" content="Auditoría de producto de ArqUX: qué es, qué logra y por qué funciona. Documento confidencial.">
<title>ArqUX — Auditoría de producto y visión de experiencia dual</title>
<style>
:root{
  --ink:#12211B; --muted:#5B6B63; --paper:#F6F4EE; --card:#FFFDF8;
  --line:#D9D4C7; --green:#167A55; --green-soft:#E8F3ED;
  --amber:#B97A1E; --red:#A04A42; --blue:#3F6F9E;
  --max:1180px; --sans:"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
  --serif:"Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif;
  --mono:ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:4.2rem}
body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--serif);font-size:17px;line-height:1.67}
.skip{position:absolute;left:-999px;top:0;background:var(--green);color:#fff;padding:.6rem 1rem;z-index:100}
.skip:focus{left:1rem;top:1rem}
.topbar{position:sticky;top:0;z-index:20;background:#12211B;color:#EAF5EF}
.topbar-inner{max-width:var(--max);margin:0 auto;padding:.62rem 1.5rem;display:flex;justify-content:space-between;gap:1rem;align-items:center;font-family:var(--sans);font-size:.78rem;letter-spacing:.02em}
.brand{color:#8FE3C0;font-weight:700}
.brand span{color:#EAF5EF;font-weight:400}
.badge{border:1px solid #3D5A4E;color:#B9D8C8;padding:.18rem .55rem;border-radius:999px;font-size:.68rem;text-transform:uppercase;letter-spacing:.08em;white-space:nowrap}
.layout{display:grid;grid-template-columns:280px minmax(0,1fr);gap:2.5rem;max-width:var(--max);margin:0 auto;padding:2rem 1.5rem 4rem}
.sidebar{position:sticky;top:1.1rem;align-self:start;max-height:calc(100vh - 2.2rem);overflow:auto;padding-right:.4rem}
.side-note{font-family:var(--sans);font-size:.72rem;line-height:1.5;color:var(--muted);background:var(--card);border:1px solid var(--line);border-radius:10px;padding:.8rem .85rem;margin-bottom:1rem}
.side-note b{display:block;color:var(--green);font-size:.78rem;letter-spacing:.04em;text-transform:uppercase}
#TOC{font-family:var(--sans);font-size:.8rem;line-height:1.35}
#TOC>ul{list-style:none;padding:0;margin:0}
#TOC ul{list-style:none;padding-left:.85rem;margin:.15rem 0 .35rem;border-left:1px solid var(--line)}
#TOC li{margin:.05rem 0}
#TOC a{color:var(--muted);text-decoration:none;display:block;padding:.16rem 0;border-radius:4px}
#TOC a:hover,#TOC a:focus-visible{color:var(--green);background:var(--green-soft)}
.toc-mobile{display:none}
.content{min-width:0;max-width:880px}
h1,h2,h3,h4{font-family:var(--sans);line-height:1.18;letter-spacing:-.015em}
h1{font-size:clamp(2rem,4.2vw,3.25rem);color:var(--green);margin:.2rem 0 1rem}
h1::before{content:"⬡ ";color:var(--green)}
h2{font-size:clamp(1.35rem,2.4vw,1.85rem);margin:3.2rem 0 .9rem;padding-top:1.2rem;border-top:2px solid var(--line)}
h3{font-size:1.2rem;margin:2rem 0 .6rem;color:var(--green)}
h4{font-size:1rem;margin:1.4rem 0 .4rem}
p{margin:.75rem 0}
ul,ol{margin:.7rem 0 .9rem;padding-left:1.35rem}
li{margin:.28rem 0}
a{color:var(--green);text-decoration-thickness:1px;text-underline-offset:2px}
a:hover{color:#0E5C40}
strong{color:var(--ink)}
hr{border:0;border-top:1px solid var(--line);margin:2.2rem 0}
blockquote{margin:1.3rem 0;padding:1rem 1.15rem;background:var(--green-soft);border-left:4px solid var(--green);border-radius:0 10px 10px 0;font-size:.96rem}
blockquote p{margin:.35rem 0}
code{font-family:var(--mono);background:#EFECE3;padding:.12rem .34rem;border-radius:4px;font-size:.86em}
pre{background:#12211B;color:#EAF5EF;padding:1rem 1.1rem;border-radius:11px;overflow:auto;font-size:.82rem;line-height:1.55;border:1px solid #24382F}
pre code{background:none;color:inherit;padding:0;font-size:1em}
.table-wrap{overflow-x:auto;margin:1.2rem 0;border:1px solid var(--line);border-radius:11px;background:var(--card)}
table{border-collapse:collapse;width:100%;min-width:560px;font-family:var(--sans);font-size:.84rem;line-height:1.45}
th,td{padding:.52rem .68rem;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:#EFECE3;font-size:.72rem;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);white-space:nowrap}
tbody tr:nth-child(even){background:#FBFAF5}
tr:last-child td{border-bottom:none}
figure.diagram{margin:1.6rem 0;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:1rem;box-shadow:0 1px 2px rgba(0,0,0,.04)}
figure.diagram svg{width:100%;height:auto;display:block}
figure.diagram.wide{overflow-x:auto}
figure.diagram.wide svg{width:auto;max-width:none;min-width:100%;height:auto}
figure.diagram.wide:focus-visible{outline:2px solid var(--green);outline-offset:2px}
.diagram-hint{margin:.15rem 0 .55rem;font-family:var(--sans);font-size:.7rem;color:var(--muted);text-align:right}
figcaption{margin-top:.65rem;font-family:var(--sans);font-size:.76rem;color:var(--muted);text-align:center}
.kpis{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:.65rem;margin:1.4rem 0 2.2rem}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:11px;padding:.75rem .55rem;text-align:center}
.kpi b{display:block;font-family:var(--sans);font-size:1.3rem;color:var(--green);line-height:1.1}
.kpi span{display:block;margin-top:.22rem;font-family:var(--sans);font-size:.64rem;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;line-height:1.25}
footer{border-top:1px solid var(--line);margin-top:3rem;padding-top:1.2rem;font-family:var(--sans);font-size:.76rem;color:var(--muted);display:flex;justify-content:space-between;gap:1rem;flex-wrap:wrap}
.toplink{font-family:var(--sans);font-size:.76rem;color:var(--green)}
@media(max-width:980px){
  .layout{grid-template-columns:1fr;gap:1.2rem;padding:1rem 1rem 3rem}
  .sidebar{display:none}
  .toc-mobile{display:block;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:.75rem .9rem;margin:0 0 1.2rem;font-family:var(--sans);font-size:.85rem}
  .toc-mobile summary{cursor:pointer;font-weight:600;color:var(--green)}
  .toc-mobile #TOC-mobile{margin:.6rem 0 0;font-size:.8rem;line-height:1.35}
  .toc-mobile #TOC-mobile ul{list-style:none;padding-left:.85rem;margin:.15rem 0 .35rem;border-left:1px solid var(--line)}
  .toc-mobile #TOC-mobile>ul{padding-left:0;border-left:0}
  .toc-mobile #TOC-mobile a{color:var(--muted);text-decoration:none;display:block;padding:.14rem 0}
  .content{max-width:none}
  .kpis{grid-template-columns:repeat(3,minmax(0,1fr))}
}
@media(max-width:560px){
  body{font-size:16px}
  .brand span{display:none}
  .topbar-inner{padding:.55rem .9rem;font-size:.7rem}
  .kpis{grid-template-columns:repeat(2,minmax(0,1fr))}
  h1{font-size:2rem}
}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
@media print{
  .topbar,.sidebar,.toplink{display:none}
  .layout{display:block;max-width:none;padding:0}
  body{background:#fff;font-size:11pt}
  h2{page-break-after:avoid}
  figure.diagram,.table-wrap{break-inside:avoid;box-shadow:none}
  a{color:#000;text-decoration:none}
}
</style>
</head>
<body>
<a class="skip" href="#contenido">Saltar al contenido</a>
<header class="topbar">
  <div class="topbar-inner">
    <div class="brand">⬡ ArqUX <span>· Auditoría de producto</span></div>
    <div class="badge">Confidencial · 2026-12-02</div>
  </div>
</header>
<div class="layout">
  <aside class="sidebar">
    <div class="side-note"><b>Auditoría de producto</b>Corte 2026-12-02 · Solo lectura<br>Fuente, tests, portal y 24 proyectos gobernados.</div>
    __TOC__
  </aside>
  <main class="content" id="contenido">
    <details class="toc-mobile">
      <summary>Contenido del documento</summary>
      __TOC_MOBILE__
    </details>
    __BODY__
    <footer>
      <span>ArqUX 1.0.0 · Confidencial · 2026-12-02</span>
      <a class="toplink" href="#contenido">Volver arriba ↑</a>
    </footer>
  </main>
</div>
</body>
</html>
"""

toc_mobile = toc.replace('id="TOC"', 'id="TOC-mobile"', 1) if toc else ""
OUT.write_text(
    TEMPLATE.replace("__TOC_MOBILE__", toc_mobile)
    .replace("__TOC__", toc)
    .replace("__BODY__", body),
    encoding="utf-8",
)
print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
