# Changelog

## 1.0.0 — Primera versión estable (tren ArqUX V1.0.0)

Consolidación del tren 0.x como primera versión estable, alineada con la
salida de ArqUX 1.0.1 (CYCLE-21, BLP-010 — adenda del Arquitecto).

- **Cobertura**: preview HCORTEX en vivo, diagnósticos en tiempo real,
  hash C14N visible, edición bidireccional segura con gate
  `from-hcortex + validate + loss-report`, `cortex-ls` (servidor LSP
  stdio dedicado reutilizable desde Neovim/Zed/JetBrains), IntelliSense,
  hover, outline, format canónico, quick fixes, snippets, plan de
  remediación determinista.
- **Seguridad**: CSP estricta (nonce 32B), `markdown-it html:false`,
  sin `child_process.exec`/`shell:true`, zero telemetría, sin llamadas
  de red, `dependencies` runtime vacío.
- **Calidad**: tsc strict 0 errores, 78 tests mocha + 1 pending,
  `vsce package` 0 warnings.
- **Nota de audit**: las vulnerabilidades de `npm audit` se limitan a
  `devDependencies` (cadena de mocha/esbuild) — ninguna viaja en el
  `.vsix`, que solo empaqueta `out/` + assets.
- Sin cambios funcionales respecto a 0.4.10: el bump es de madurez de
  release, no de superficie.

## 0.4.10 — BLP-006: Guardar como icono + estado dirty

- Botón Guardar como icono SVG con tooltip; gris/deshabilitado cuando no hay
  cambios pendientes, activo tras edición aplicada, vuelve a gris tras guardar.
- Feedback de estado por tooltip/clase (`Guardando…/Guardado/Error`).

## 0.4.9 — BLP-006: botón Guardar en preview

- **Botón Guardar** en la toolbar del preview: persiste el `.cortex` en
  disco (`doc.save()`), con feedback `Guardando…/Guardado`.
- Aclara el flujo: editar en preview aplica al buffer; Guardar escribe a disco.

## 0.4.8 — BLP-006 Fase C: UX persistencia/diff

- **Persistencia visible**: `editResult` aclara que la edición se aplica al
  buffer `.cortex` y requiere `Ctrl+S` para persistir en disco.
- **Diff legible**: `#edit-result` usa `white-space: pre-wrap`.

## 0.4.7 — BLP-006 Fase C: undo + diff

- **Undo (T-6)**: pila de snapshots `hcortexSource` (cap 20) en preview;
  `Ctrl/Cmd+Z` revierte la última edición aplicada sin recargar.
- **Diff en editResult (T-7)**: `extension.ts` calcula diff de líneas
  antes/después y lo incluye en el `editResult` de éxito.
- **Tests**: baseline 78 passing, 1 pending (sin regresiones).

## 0.4.6 — BLP-006 Fase B: representación

- **Secciones vacías (T-3)**: capítulos sin contenido se renderizan
  colapsados con badge `vacía` (`.hc-empty`).
- **JSON anidado (T-4)**: valores objeto/array en tablas key/value se
  renderizan como estructura legible (`.hc-json-obj/.hc-json-list`), no
  como string crudo.
- **Layout ancho (T-5)**: tablas key/value con >5 campos usan layout
  vertical campo-por-fila (`.hc-kv-layout`) para evitar scroll horizontal.
- **Tests**: +3 casos (`phaseB.test.ts`); baseline 78 passing, 1 pending.

## 0.4.5 — BLP-006 Fase A: editor de entrada (WIP)

- **Editor de entrada completa (T-1)**: doble click en el encabezado de
  una card (`.hc-card-head`) abre un editor in-preview con campos
  `key/value` para attrs y `textarea` para cuerpo multi-línea. Guardar
  con `Ctrl/Cmd+Enter`, cancelar con `Esc`. El cambio pasa por el gate
  SEC-06 (`from-hcortex → validate → loss-report`) antes de tocar el
  buffer.
- **`data-entry`/`data-section`** en cards renderizadas para mapear la
  edición al bloque schema fuente.
- **`src/editCodec.ts`**: módulo puro (sin dependencia VS Code) con
  `sanitizeCellValue`, `emitTableEdit`, `emitSchemaEdit`; cubierto por
  tests mocha.
- **Tests**: +7 casos (`editCodec.test.ts`); baseline 75 passing, 1 pending.
- **Pendiente**: T-1.4 verificación manual del Arquitecto en VS Code.

## 0.4.4 — remediación determinista (BLP-007)

- **“Analizar y remediar (N)”** en el panel de error del preview y como
  CodeAction/`cortex.remediateFile`: abre un plan de hallazgos con código,
  línea, causa, riesgo y confianza — sin LLM.
- **Catálogo determinista**: G006 (`$0:format` duplicado), G010 (dialecto
  ausente/BOM), G015 (símbolo duplicado; poda de declaraciones legacy),
  I001 (sigilo no declarado con declaración canónica conocida) e
  I002/I006 (dirección de idea duplicada → renombre `_001`).
- **Gate obligatorio**: `validate` exit 0 + `loss-report` reversible y sin
  pérdidas de contenido nuevas + diferencia de entradas exactamente la
  declarada por la transformación. El diff se muestra antes de aplicar y
  se crea `.bak`.
- **Sin transformación segura** el hallazgo queda como análisis
  (`applicable=false`) con “Ir a la línea y editar”; nunca se inventa un
  auto-fix. Los códigos desconocidos se explican y se editan a mano.
- **L405 editorial no bloquea**: `loss-report` marca el orden de attrs de
  sigilos abiertos incluso en documentos sanos; el gate solo rechaza
  pérdidas de contenido nuevas.

## 0.4.3 — edición de celdas legible

- **Cell editor es ahora `<textarea>` auto-expansible** (antes `<input>`
  de una línea): el ancho crece según la longitud del valor (~7px/char,
  cap 1400px) y el alto según las líneas — valores largos (summaries,
  content) se leen completos mientras se editan.
- **Wrap soft + monoespaciado**: el texto largo fluye en varias líneas
  dentro del cuadro en vez de truncarse.
- **Atajos**: `Enter` inserta salto de línea, `Ctrl/Cmd+Enter` confirma,
  `Escape` cancela restaurando el valor original, `blur` confirma.
- **Sanitización al confirmar**: `|` → `\|` y saltos de línea → `\n`
  literal — la fila markdown no puede corromperse por edición.

## 0.4.2 — diagramas en el preview

- **Diagram rendering**: `body:"..."` (y cualquier string attr) cuyo
  valor contiene ```` ```puml ````, `@startuml` o ```` ```mermaid ````
  se renderiza como **SVG inline** dentro de su schema card.
- Renderers **locales, sin red**: `plantuml -pipe -tsvg` y `mmdc`
  (mermaid-cli) — spawn `shell:false`, timeout 15s, salida sanitizada
  (sin `<script>`, sin handlers `on*`).
- **Caché por sha256(lang+source)**: un diagrama se renderiza una vez
  por contenido distinto, no por cada refresh.
- **Fallback limpio**: sin binario o render fallido → el bloque
  `fuente puml|mermaid` colapsable con el source decodificado (`\n`
  reales), nunca texto escapado crudo.
- La exportación `.html` incluye los SVG ya renderizados.

## 0.4.1 — workspace-level intelligence

Workspace pack (BLP-004, CYCLE-17): the unit of analysis moves from
document to corpus.

- **Workspace symbols** (`Ctrl+T`): sigil tokens (declaration + usage)
  and `§N` sections across every `.cortex` in the workspace — fed by a
  new in-memory `WorkspaceIndex` (`src/server/workspaceIndex.ts`).
- **`cortex.validateWorkspace`**: validates the whole corpus through the
  codec (open documents shadow disk state), aggregates results into the
  Problems panel and a `CORTEX Workspace` output report. Capped at 200
  docs / 30 s budget.
- **Document links**: `%ENUM` references inside strings link to their
  `$0:enum_*` declaration (intra-doc).
- **File watching**: `**/*.cortex` watcher (`synchronize.fileEvents`)
  invalidates and re-indexes files on disk changes; open documents
  always win.
- **Filesystem containment** (security audit H-02): the corpus scan
  never follows symlinks, verifies every path under a declared
  `workspaceFolders` root, and caps at 500 files / 1 MB per file.
  Index is memory-only — zero persistence.

## 0.4.0 — info comes to you

Language-surface pack (BLP-003, CYCLE-17): contract knowledge renders
ambiently — no invocation needed.

- **Inlay hints** (`cortex-ls`): `·type·weight` ghost label after every
  declared `SIGIL:inst` usage; `:type` after each contract field key
  inside `{…}`.
- **CodeLens**: over each glossary declaration `N uso(s)` → opens native
  Find References; over each `§N` `M sigilo(s)` count; over `$0` the
  `C14N` badge.
- **Signature help** inside `SIGIL:inst{…}` — contract field signature
  (`type, weight, focus, desc, fields` or declared `fields`), triggers
  on `{` `,` `:`.
- **Selection ranges** (smart expand): token → attr-block → line →
  containing `§N` → document.
- **Inline diagnostics** (Error Lens style, client-side): end-of-line
  severity-colored messages driven by `cortex-ls` publishDiagnostics.
  Toggle via `cortex.inlineDiagnostics` (default `true`) — also from the
  status menu.
- **Status bar quickpick**: clicking the CORTEX badge opens
  `cortex.statusMenu` — diagnostics count, active runtime, full sha256
  hash, and a settings shortcut for `toolchainPath` (opens Settings UI;
  never writes settings silently).

## 0.3.0 — cortex-ls + preview polish

- **`cortex-ls`: dedicated LSP server** (ADR-0.3.0). All language
  intelligence moved out of the extension host into a stdio JSON-RPC
  server (`src/server/`): diagnostics, completion, hover, symbols,
  formatting, quick fixes, definition, references, rename, semantic
  tokens and folding. Reusable by any LSP client (Neovim, Zed,
  JetBrains) — VS Code connects via `vscode-languageclient`.
- **Collapsible chapters**: every `§N` section and the glossary render
  inside a `<details>` chapter — fold dense documents at will.
- **Preview toolbar**: `Filtrar…` input hides non-matching
  cards/chips/glossary rows live; `§ Ir a…` dropdown jumps to any
  section (auto-opens folded chapters).
- **Cursor-follow highlight**: the schema card of the sigil under the
  editor cursor lights up (weight-tinted border + outline), and its
  chapter auto-expands.
- `providers.ts` deleted — superseded by `src/server/core.ts`
  (transport-free handlers, unit-tested directly).

## 0.2.1 — Navigation & semantics pack

- **Go to Definition** (`F12`/`Ctrl+click`): sigil usage → glossary declaration.
- **Find All References** (`Shift+F12`): every `SIGIL:inst` occurrence
  (comment lines excluded).
- **Rename Symbol** (`F2`): renames the instance name across the
  declaration and all usages; validates `[A-Za-z_][\w-]*`.
- **Semantic tokens**: `$N:` heads → namespace, `$0:` decls → macro,
  `SIGIL:inst` → type (+`declaration` in glossary), `%ref` → enumMember
  (string-aware: no tokens inside quotes or comments).
- **Section folding**: each `$N` section folds until the next header.
- **CORTEX: Export Preview** (`$(export)` title action): writes the live
  HCORTEX render as `.md` (raw codec output) or `.html` (styled).
- Error catalog `errors-1.0.md` now bundled in `data/` — error-code
  hovers work in any workspace; workspace lookup remains as fallback.
- Repository moved to `arqux` (`extensions/cortex-viewer`); hover is
  now resilient: exact decl → contract, undeclared instance → base
  sigil contract, inline attrs, or "sin declaración" notice.

## 0.2.0 — Language intelligence pack

- **IntelliSense**: completions for declared sigil instances
  (`OBJ:item`), `%enum` values from `$0:enum_*` declarations, and
  contract attr keys from `fields:`.
- **Hover**: sigil instance → declared contract table + glossary line;
  CORTEX error codes → emitting surfaces from `docs/standard/errors-1.0.md`.
- **Outline / breadcrumbs**: document symbols for `$0 KERNEL + glosario`
  (sigil decls as children) and `§N` sections with capa.
- **Format Document** via codec `canonicalize` — the canonical byte form,
  idempotent; optional `cortex.formatOnSave`.
- **Quick fixes**: undeclared sigil → insert glossary declaration;
  missing `$0:format` / `$0:KERNEL` → insert; `G020` missing `desc` →
  append `desc:"TODO"`.
- **Snippets**: `cortex-doc`, `sigil`, `enum`, `sec`, `seccapa`, `obj`,
  `micro`.
- **Settings**: `cortex.toolchainPath` (explicit runtime override),
  `cortex.debounceMs`, `cortex.formatOnSave`.
- `LSP-DESIGN.md`: ADR for `cortex-ls`, the 0.3.0 language-server track
  (stdio JSON-RPC, incremental sync, reuse of cortexModel/CodecBridge,
  future `codec --server` mode).

## 0.1.1 — UX polish

- Editor title actions now render as native codicon icon-buttons with
  tooltips (`open-preview`, `split-horizontal`, `shield`, `edit`).
- Copy-hash control is an icon button (SVG, tooltip) instead of a text
  button; hover/active states follow VS Code toolbar styling.
- Status bar uses native `$(pass)`/`$(error)` codicons.

## 0.1.0 — Initial release

- Live HCORTEX 1.0 preview for `.cortex` documents.
- Real-time validation diagnostics mapped from codec-cortex error codes.
- C14N canonical hash badge with copy-to-clipboard.
- Declared loss-report indicator.
- Safe bidirectional editing of HCORTEX schema tables with the
  `from-hcortex` + `validate` + `loss-report` abort gate.
- Bidirectional scroll sync between editor sections and preview anchors.
- Runtime resolution chain: Rust `cortex` → Go `codec-cortex` →
  `python3 -m codec_cortex` → `codec-cortex-node`.
- Strict CSP webview (32-byte nonce per shell), `markdown-it` with
  `html:false`, zero telemetry.
