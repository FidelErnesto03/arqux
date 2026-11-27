<!-- HCORTEX v=1.0 t=canonical k=audit -->

# AUDIT REPORT — arqux-cortex-viewer (0.2.0 → 0.4.10)

**Fecha inicial:** 2026-11-15 · **Última actualización:** 2026-11-27 · **Ejecutor:** Alfred
**Cobertura:** 0.2.0 → 0.4.10 (CYCLE-16/17, incluye BLP-006)
**Contrato:** spec CORTEX del Arquitecto + pack 0.2.0 aprobado
**Ubicación:** `ARQUX/extensions/cortex-viewer/` (reubicado desde `CODEC-CORTEX/editors/vscode/` por decisión de marca — el artefacto ArqUX vive bajo el repo ArqUX)
**Toolchain:** codec-cortex 1.0.2-rc.1 (cortex Rust + codec-cortex Go en `~/.local/bin`)
**Host:** node v25.9.0 · npm 11.21.1 · vsce 4.1.1 · VS Code (`code` CLI)

## §1 Pipeline de auditoría

| step | command | exit | artifact_check |
|---|---|---|---|
| a02 | `npm run compile` | 0 | `out/` generado; tsc strict 0 errores |
| a03 | `npm test` | 0 | **24/24 PASS** (12 previos + 12 nuevos cortexModel/canonicalize) |
| a04 | `vsce package --out arqux-cortex-viewer-0.2.0.vsix` | 0 | VSIX 155 files / 443.4 KB, **0 warnings** |
| a05 | `code --install-extension …-0.2.0.vsix --force` | 0 | `arqux.arqux-cortex-viewer-0.2.0` en `~/.vscode/extensions` |
| a06 | `tar -czf …-0.2.0-bundle.tar.gz && sha256sum` | 0 | bundle + `.sha256` emitidos |

## §2 Verificaciones de seguridad

| id | enforce | resultado | evidencia |
|---|---|---|---|
| SEC-01 | CODE_HARD | PASS | `grep -rn 'exec(' src/` = 0 coincidencias literales (solo comentario); `spawn()` + `shell:false` + args array + stdin |
| SEC-02 | CSP_STRICT | PASS | `default-src 'none'`; `script-src 'nonce-<32B>'`; nonce único por shell |
| SEC-03 | CODE_HARD | PASS | `markdown-it` `html:false`; payload `<script>` escapado end-to-end |
| SEC-04 | CODE_HARD | PASS | `grep 'fetch/axios/http' src/` = 0 llamadas; zero telemetry |
| SEC-05 | CI_GATE | PASS | vsce exit 0, **0 warnings**; icono oficial 128×128 PNG |
| SEC-06 | SCHEMA_C14N | PASS | gate `from-hcortex`+`validate`+`loss-report` intacto |

## §3 Features 0.2.0 verificadas

| feature | resultado | evidencia |
|---|---|---|
| IntelliSense (sigilos + %enum + attr keys) | PASS | `CortexCompletionProvider` sobre `cortexModel` (parseDoc); triggers `%`,`{`,`:` |
| Hover (contrato + catálogo errores) | PASS | `CortexHoverProvider`; catálogo `errors-1.0.md` parseado a código→superficies |
| Outline / breadcrumbs | PASS | `CortexSymbolProvider`: `$0 KERNEL+glosario` (decls hijas) + `§N` secciones con capa |
| Format Document canónico | PASS | `canonicalize` por stdin; test idempotencia PASS; `formatOnSave` vía `onWillSaveTextDocument` |
| Quick Fixes | PASS | `I001`→declarar sigilo; `G005/G010`→insert `$0:format`; KERNEL→insert; `G020`→`desc:"TODO"` |
| Snippets | PASS | 7 snippets en `snippets/cortex.json` (escape `\$` para literales `$0`/`$N`) |
| Settings | PASS | `cortex.toolchainPath` (priority-0 override en bridge), `cortex.debounceMs`, `cortex.formatOnSave` |
| LSP ADR | PASS | `LSP-DESIGN.md`: transporte stdio, sync incremental, fases, `codec --server` futuro |

## §4 Bug detectado en test (resuelto)

`parseDoc` contaba usos post-sección como declaraciones (4≠2 sigilos).
Fix: solo líneas antes del primer `$N>0` son decls de glosario. Test añadido.

## §5 Hashes

| artefacto | sha256 |
|---|---|
| `arqux-cortex-viewer-0.3.0.vsix` (esbuild bundle, 16 files / 300.84 KB, 0 warnings) | `e1c786912465af12969021473f181684461dd2315e72118e7d52c1187d5f7010` |
| `arqux-cortex-viewer-0.3.0-bundle.tar.gz` | `e0aba028dcee40be7c1903efac385c5aeeedb6c92af17eeb041d60c4a3eb3c28` |
| `arqux-cortex-viewer-0.2.0.vsix` (post-traslado, repo→arqux, catálogo vendoreado) | `d49690101c90ceb6f0f9542613f7aa146035d63ef1cb9a09d1457ae675ed8f16` |
| `arqux-cortex-viewer-0.2.0-bundle.tar.gz` | `2fa4179d11fc3e6bf8fb4f3ffc92f70d9c23d42b9a7dbab36904eb600735ab73` |
| `arqux-cortex-viewer-0.2.0.vsix` (pre-traslado, CODEC-CORTEX) | `f1d4b60cbab51f76801d2ee783fcadaee747c21d92edf8220352cb6877ee869b` |

## §6 0.3.0 — cortex-ls + preview polish (CYCLE-17/BLP-002)

| item | resultado | evidencia |
|---|---|---|
| LSP server `out/server/server.js` (stdio JSON-RPC, LSP 3.17) | PASS | handshake stdio `initialize` → 11 capabilities; `didOpen` → `publishDiagnostics` con `I001` severity Error end-to-end |
| Handlers portados (completion/hover/symbols/codeAction/formatting/definition/references/rename/semanticTokens/folding) | PASS | `src/server/core.ts` puro; 9 tests nuevos directos sobre handlers |
| providers.ts eliminado | PASS | `LanguageClient` en extension.ts (stdio, initOptions toolchainPath+debounceMs); `grep providers` → 0 refs |
| Preview polish (details/toolbar/active) | PASS | `<details>` por §N + glosario, filtro `#hc-filter`, goto `#hc-goto`, `data-sigil` + msg `active` cursor-follow |
| Build bundling | PASS | esbuild 0.24.2: `extension.js` 1.0MB + `server.js` 460KB; vsix 543→16 files, 999→301 KB, **0 warnings** |
| Tests | PASS | 43/43 mocha (32 legado + 11 nuevos) |
| SEC greps | PASS | sin `child_process.exec`/`shell:true`/network en src/ |
| npm audit | NOTA | 3 vulns en **devDependencies solamente** (esbuild dev-server, serialize-javascript vía mocha) — nada viaja en el vsix |

## §7 0.4.0–0.4.4 — superficie LSP, workspace, diagramas, remediación

| versión | BLP/alcance | evidencia principal | tests | vsix sha256 |
|---|---|---|---:|---|
| 0.4.0 | BLP-003 info comes to you | inlay hints, codeLens, signature help, selection ranges, inline diagnostics, status menu | PASS (suite 0.4.x) | `1567817f1bf49a950456f757fb393d3fd3142080d229667e912334cd240bd4ca` |
| 0.4.1 | BLP-004 workspace intelligence | workspace symbols, validateWorkspace, document links, file watcher, path containment | PASS | `e3c8ab6f1a14991020f0d072cf28f1802074077e5768e3a1d509951efb38a576` |
| 0.4.2 | diagramas en preview | slots SVG plantuml/mermaid, fallback fuente, sanitización | PASS | `8f14b981b4012504cc00ef4c17b3fdc83c0af9f1ef681a7875910ae8cb98971c` |
| 0.4.3 | edición de celdas legible | overlay textarea fixed, follow scroll, sanitize pipes/newlines | PASS | `424aa6cc0ef62d3a4d05a7f8627f41b6a067e76acebe8f155ac90fcc1b48a993` |
| 0.4.4 | BLP-007 remediación determinista | plan/gate de remediación, code actions, codec real tests | 68 pass, 1 pending (baseline verificado 2026-11-27) | `be899decd477a342116d21b49c7cb76a133ba13e95e955b5f1584a758db777df` |

**Commits referencia:** `9fa9bed` (0.4.0+0.4.1), `38a52d1` (0.3.0), `55a3668` (P1/P2/P3 core, contemporáneo en repo). Evidencia detallada 0.4.0-0.4.3 proviene de CHANGELOG + VSIX presentes en `extensions/cortex-viewer/`.

## §8 0.4.5–0.4.10 — BLP-006 Cortex-viewer UX pack (CYCLE-17)

**Blueprint:** `ARQUX/.arqux/cycles/CYCLE-17/BLP-006__cortex-viewer-ux-pack.md` (`in_progress` durante ejecución, tareas Fase A-C completadas por confirmación del Arquitecto 2026-11-27; T-8.1 en cierre).  
**Alcance:** `extensions/cortex-viewer/` solamente. Sin deps runtime nuevas. SEC-06 intacto.  
**Estado git:** cambios en working tree (sin commit al momento de la evidencia).

| versión | fase | cambios | tests | vsix sha256 |
|---|---|---|---:|---|
| 0.4.5 | A | Editor de entrada completa (attrs+cuerpo), `data-entry/data-section`, `src/editCodec.ts`, tests editCodec | 75 pass, 1 pending | `6f23cfbfcb584be628883bc3983be04fd807e3c5941d1cf88f49035c6b68eb3e` |
| 0.4.6 | B | Secciones vacías `hc-empty`, JSON anidado, layout KV >5 campos | 78 pass, 1 pending | `0832541731547ab95ab27bec60fdbccc718731d9919e0aee569e8beaa5e3ad44` |
| 0.4.7 | C | Undo Ctrl/Cmd+Z (cap 20), diff resumido en `editResult` | 78 pass, 1 pending | `b998a88d861d7b1842a7b68cebe23df8269308665dc23e6e462633024e3c71e4` |
| 0.4.8 | C UX | `white-space: pre-wrap` en `edit-result`, mensaje de persistencia explícito | 78 pass, 1 pending | `e62522a18ba0b5960a7ad165be6904efc2e5dfd249d789a264ace8c4030b7784` |
| 0.4.9 | UX | Botón Guardar en preview (`doc.save()` vía webview→extensión) | 78 pass, 1 pending | `511d0d025a6e1d7b96f774c929d51295a56743dcbd72fe9d58f877c952af98a2` |
| 0.4.10 | UX | Guardar como icono SVG + tooltip; disabled gris sin cambios; feedback estado | 78 pass, 1 pending | `218d78962cbc26fa456e2b131a30d2d4be352e9bcf88c77c16a57fafaec948f7` |

### AC / Tareas BLP-006

| ID | Estado | Evidencia |
|---|---|---|
| AC-01/T-1.1-T-1.4 | PASS | `webviewKit.ts` data-entry/data-section; `preview.js` entry editor; `editCodec.ts` emitSchemaEdit; verificación manual VS Code confirmada por Arquitecto |
| AC-02/T-2.1-T-2.2 | PASS | `src/editCodec.ts` + `src/test/suite/editCodec.test.ts` (7 tests) |
| AC-03/T-3.1-T-3.2 | PASS | `hc-empty` + badge `vacía`; `phaseB.test.ts` |
| AC-04/T-4.1-T-4.2 | PASS | `renderJsonValue` en webviewKit; `phaseB.test.ts` |
| AC-05/T-5.1-T-5.2 | PASS | `hc-kv-layout` >5 campos; `phaseB.test.ts` |
| AC-06/T-6.1 | PASS (manual) | Undo stack cap 20, Ctrl/Cmd+Z; confirmado por Arquitecto |
| AC-07/T-7.1 | PASS (manual) | diff resumido en editResult; confirmado por Arquitecto |
| AC-08/T-8.1 | PASS | esta sección §7-§8 |
| AC-09 | PASS | sin deps runtime nuevas; CSP intacta; `npm test` verde |

### Verificaciones de seguridad (delta 0.4.5-0.4.10)

| id | resultado | evidencia |
|---|---|---|
| SEC-02 CSP | PASS | sin inline styles nuevos; CSS en `preview.css`; icono SVG inline en HTML shell (markup, no script) |
| SEC-03 | PASS | render sigue por markdown-it `html:false` y escapeHtml |
| SEC-06 | PASS | entry edit y undo reutilizan `applyHcortexEdit` → `from-hcortex`+`validate`+`loss-report` |
| Runtime deps | PASS | `package.json` dependencies vacío |
