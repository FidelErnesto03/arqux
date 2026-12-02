# Auditoría de producto ArqUX — 2026-12-02

**Confidencial.** Documento de auditoría de producto y visión de experiencia dual de ArqUX 1.0.0.

## Contenido

- `AUDITORIA-PRODUCTO-ARQUX-2026-12-02.md` — fuente Markdown completa.
- `index.html` — artifact autocontenido (CSS, TOC y 12 SVG embebidos; sin recursos externos).
- `diagrams/*.puml` — fuentes PlantUML de los 12 diagramas.
- `diagrams/*.svg` — SVG renderizados.
- `build_html.py` — regenera `index.html` desde el Markdown.
- `body.html` / `standalone.html` — artefactos intermedios de pandoc.

## Regenerar

```bash
python build_html.py
```

Requiere `pandoc` y los SVG ya renderizados. Para re-renderizar los diagramas:

```bash
cd diagrams && java -jar ~/.arqux/bin/plantuml.jar -tsvg *.puml
```

## Método

Auditoría de solo lectura sobre código fuente, tests, documentación, portal vivo y los 24 proyectos gobernados. Corte: 2026-12-02. Las cifras y límites se declaran en el propio documento.
