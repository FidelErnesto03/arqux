---
doc_type: report
status: informative
version: 1.2.0
verified: 2026-12-14
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="./docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Reporte · Informativo · ArqUX 1.2.0</sub></p>
<!-- /DOC-BRAND -->

# RELEASE-1.0.0-READINESS

> **Nota 2026-12-15:** este informe documenta la preparación de la release
> **1.0.0** (CYCLE-21/22). Los post-releases **1.0.0.post2** (paridad nativa Linux/macOS/Windows,
> integridad LF canónico y CI multiplataforma) y **1.0.0.post3** (vault de
> credenciales tipado v3 y lectura remota tipada) se documentan en
> [`RELEASE-NOTES-1.0.0.md`](./RELEASE-NOTES-1.0.0.md) y [`CHANGELOG.md`](./CHANGELOG.md).

Estado de preparación para declarar ArqUX **1.0.0**, consolidado en
CYCLE-21 (2026-12-13) y revisitado en CYCLE-22 (2026-12-14, auditoría
externa R1–R8 cerradas). Cada fila declara solo lo que un comando o un
archivo verifica — ninguna afirmación sin evidencia.

> **Alcance:** resultado de ejecución **privada** (workstation del
> Arquitecto). Estado del commit público: `2ef1dfc` en `master`
> (FidelErnesto03/arqux), más los cambios de CYCLE-22 en working tree.
> La evidencia reproducible por terceros vive en los artefactos de CI
> (`dep-scan-<sha>`) y en los comandos de cada fila.

## Gates de calidad

| Gate | Comando | Estado |
|---|---|---|
| Suite completa | `pytest -q` | ✅ 3405 passed + 2 skipped |
| Lint | `ruff check src tests` | ✅ All checks passed |
| Superficies de release | `pytest tests/test_release_surfaces.py` | ✅ verde |
| Consistencia de docs | `pytest tests/e2e/test_docs_consistency.py` | ✅ 7/7 |
| Integridad .cortex | `python -m arqux cortex-seal <root> --check` | ✅ ARQUX 216/216 · workspace 140/140 |
| Build del paquete | `python -m build` | ✅ `arqux-1.0.0.tar.gz` + `arqux-1.0.0-py3-none-any.whl` (240 files: NOTICE+LICENSE en `dist-info/licenses/`, 45 estáticos UI, sin archive/tests/pyc) |
| twine check | `twine check dist/*` | ✅ PASSED ×2 (re-verificado tras bump `mcp>=1.30.0`) |
| OSV scan | `api.osv.dev/v1/querybatch` | ✅ runtime tree **0 vulns** — 5 GHSAs de `mcp 1.28.1` remediadas con piso `mcp>=1.30.0,<2` (arreglan en 1.30.0); transitivos anyio/certifi/cryptography actualizados; 112 hallazgos restantes solo en dev-tooling no empaquetado (pip/virtualenv/filelock/PyJWT). Evidencia reproducible por terceros: job `dep-scan` de `ci.yml` sube resolución + entorno + `pip-audit` + `SHA256SUMS.txt` como artefacto por commit |
| PyPI dry-run | `twine check --strict` + venv scratch | ✅ PASSED ×2; wheel instala limpio en `/tmp/arqux-rc1-venv` → `arqux 1.0.0`; quickstart real (`init`, `status`) + `serve-ui` smoke 200 (index/app.mjs/css, CSP estricto). Metadatos auditados: 9/9 classifiers trove válidos, License-Expression SPDX, README renderiza GFM, **0 refs relativas** en la descripción (imágenes/enlaces → URLs absolutas GitHub), RECORD 301/301, `arqux@1.0.0` libre en PyPI. Upload real excluido — requiere credenciales y autorización (acuerdo 8) |
| Extensión VSCode | `vsce package` + `code --install-extension` | ✅ `arqux-cortex-viewer-1.0.0.vsix` (0 warnings, 16 archivos shippables); `--list-extensions --show-versions` → `@1.0.0`; compile 0 errores, mocha 78+1; audit devDeps documentado en CHANGELOG; marketplace pendiente autorización |
| GitHub Actions (tag `v*.*.*`) | inspección estática + ensayo local | ✅ `release.yml`: 5/5 actions existen, OIDC trusted publishing ya probado en v0.9.0 (run 2026-11-14 ✓), **preflight contra matriz CI del SHA** + gate tag↔versión + re-scan L-SEC-02 del sdist + SHA256SUMS + verify post-publish; gate chain reescrita a `cycle.update` por sección con IDs parseados (R6); `ci.yml` no dispara en tags (solo ramas) |
| Upgrade path 0.9.0→1.0.0 | `bash scripts/ci_upgrade_check.sh` | ✅ **UPGRADE-CHECK PASSED** — 3 workspaces sembrados con arqux 0.9.0 real, upgrade al wheel, todos los .cortex dan diagnóstico `MIGRATION_REQUIRED kind=format_old` + remediación (sin traza), `cortex-migrate` idempotente (2ª pasada: 0 migrados, hashes estables); job `upgrade-check` en `ci.yml` (`needs: test`) |
| Escaneo de secretos | `pytest tests/test_release_secrets.py` + `scripts/secret_scan.py` | ✅ motor compartido (`secret_scan.py`) usado por test y release.yml; sufijos JS/TS/HTML/CSS incluidos con filtro `_is_real_credential`; reporta campo+offset sin valor; sdist real re-escaneada limpia |
| Semántica de errores MCP | ensayo `request_handlers[CallToolRequest]` | ✅ errores de dominio → `CallToolResult(isError=true)` con texto compacto conservado; éxitos → `isError=false`; 15 server tests verdes |
| Inventario de artefactos | `pytest tests/test_artifact_inventory.py` | ✅ wheel: sin `tests/`, licenses LICENSE+NOTICE, RECORD sha256 íntegro, `arqux=arqux.cli:main`; sdist: `tests/` incluido a propósito, sin `.venv`/`.git`/`__pycache__`/`dist/` |
| Build al mínimo | `setuptools==77.0.3 --no-isolation` | ✅ construye sdist+wheel con `License-Expression: Apache-2.0` (PEP 639 falla bajo 77.0.3 → piso declarado) |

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
| Publicación PyPI/tag | pendiente autorización del Arquitecto | `git tag v1.0.0` + push dispara `release.yml` (gate tag↔versión, matriz, sdist-scan, SHA256SUMS, post-publish verify, OIDC probado en v0.9.0) |
| Hallazgos de portal (P1–P3) | fuera de alcance de este repo | `arqux-landing` no forma parte del workspace gobernado |

## Decisión

No declarado. El Arquitecto conserva la decisión final de release.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.2.0 · verificado 2026-12-14 · <a href="./docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
