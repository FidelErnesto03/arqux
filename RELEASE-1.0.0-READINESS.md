---
doc_type: report
status: informative
version: 1.0.0
verified: 2026-12-13
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="./docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<!-- /DOC-BRAND -->

# RELEASE-1.0.0-READINESS

Estado de preparación para declarar ArqUX **1.0.0**, consolidado en
CYCLE-21 (2026-12-13). Cada fila declara solo lo que un comando o un
archivo verifica — ninguna afirmación sin evidencia.

## Gates de calidad

| Gate | Comando | Estado |
|---|---|---|
| Suite completa | `pytest -q` | ✅ 3391 passed + 2 skipped |
| Lint | `ruff check src tests` | ✅ All checks passed |
| Superficies de release | `pytest tests/test_release_surfaces.py` | ✅ verde |
| Consistencia de docs | `pytest tests/e2e/test_docs_consistency.py` | ✅ 7/7 |
| Integridad .cortex | `python -m arqux cortex-seal <root> --check` | ✅ ARQUX 216/216 · workspace 140/140 |
| Build del paquete | `python -m build` | ✅ `arqux-1.0.0.tar.gz` + `arqux-1.0.0-py3-none-any.whl` (240 files: NOTICE+LICENSE en `dist-info/licenses/`, 45 estáticos UI, sin archive/tests/pyc) |
| twine check | `twine check dist/*` | ✅ PASSED ×2 (re-verificado tras bump `mcp>=1.30.0`) |
| OSV scan | `api.osv.dev/v1/querybatch` | ✅ runtime tree **0 vulns** — 5 GHSAs de `mcp 1.28.1` remediadas con piso `mcp>=1.30.0,<2` (arreglan en 1.30.0); transitivos anyio/certifi/cryptography actualizados; 112 hallazgos restantes solo en dev-tooling no empaquetado (pip/virtualenv/filelock/PyJWT) — informe `/tmp/osv-report.json` |
| PyPI dry-run | `twine check --strict` + venv scratch | ✅ PASSED ×2; wheel instala limpio en `/tmp/arqux-rc1-venv` → `arqux 1.0.0`; quickstart real (`init`, `status`) + `serve-ui` smoke 200 (index/app.mjs/css, CSP estricto). Metadatos auditados: 9/9 classifiers trove válidos, License-Expression SPDX, README renderiza GFM, **0 refs relativas** en la descripción (imágenes/enlaces → URLs absolutas GitHub), RECORD 301/301, `arqux@1.0.0` libre en PyPI. Upload real excluido — requiere credenciales y autorización (acuerdo 8) |
| Extensión VSCode | `vsce package` + `code --install-extension` | ✅ `arqux-cortex-viewer-1.0.0.vsix` (0 warnings, 16 archivos shippables); `--list-extensions --show-versions` → `@1.0.0`; compile 0 errores, mocha 78+1; audit devDeps documentado en CHANGELOG; marketplace pendiente autorización |
| GitHub Actions (tag `v*.*.*`) | inspección estática + ensayo local | ✅ `release.yml`: 5/5 actions existen, OIDC trusted publishing ya probado en v0.9.0 (run 2026-11-14 ✓), gate chain ensayada verbatim en wheel actual (init→evidence→`events=1`), **gate tag↔versión añadido** (faltaba — CYC-OBJ-1); `quickstart.yml`: source path verde vía `uv build` local; `ci.yml` no dispara en tags (solo ramas) |

## Controles de seguridad verificados

| Control | Implementación | Tests |
|---|---|---|
| Autenticación de agente HMAC | `server._wrap_handler`, `cli._call_handler`; rol inválido → AUDITOR | `tests/test_c21_auth.py` |
| Permisos mutantes fail-closed | `MUTATING_HANDLERS`, `identity.switch` bloquea GOVERNOR inferior | `tests/test_c21_permissions.py` |
| Frontera de estáticos del portal | `_resolve_static` solo UI empaquetada; cookie HttpOnly+SameSite=Strict | tests de portal |
| Sello de integridad `.cortex` | cabecera `$INTEGRITY` SHA-256 en todas las escrituras | `tests/test_c21_integrity.py` |
| Política de escritura | `evaluate_hooks` en todas las rutas (delta), secreto bloqueado | `tests/test_c21_write_policy.py` |
| Detección de escritura nativa | `integrity.cortex` baseline 591+32 ficheros, `ungoverned_writes` | `tests/test_c21_governance_parity.py` |

## Licencia y límite público

- `LICENSE`: Apache-2.0; `NOTICE`: declara 4 archivos MPL-2.0 en
  `src/arqux/cortex/` (`model.py`, `selectors.py`, `level_policy.py`,
  `read_renderer.py`). `pyproject.toml license-files = ["LICENSE","NOTICE"]`.
- `archive/` retirado del árbol del repo → `ARQUX-internal/
  archive-backup-2026-12-13/` (184 ficheros, reversible, MANIFEST.md).

## Riesgos residuales conocidos

| Riesgo | Estado | Acción |
|---|---|---|
| Daemon `arqux serve`/`comms-serve` arrancado antes del código de sello | abierto | reiniciar procesos y re-verificar `cortex-seal --check` tras cualquier escritura nueva |
| Publicación PyPI/tag | pendiente autorización del Arquitecto | ensayo (BLP-009) sin tag ni push |
| `archive/` trackeado en git | 108 deletions en working tree sin commit | commit solo con autorización |

## Decisión

No declarado. El Arquitecto conserva la decisión final de release.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0 (fuente) · UI v0.7 · PyPI 0.9.0 · Edición personal · <a href="https://arqux.ai/">arqux.ai</a> · <a href="./docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
