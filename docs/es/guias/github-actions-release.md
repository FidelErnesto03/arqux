---
doc_type: guide
status: normative
version: 1.3.0
verified: 2026-12-30
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Guía · Normativo · ArqUX 1.3.0</sub></p>
<!-- /DOC-BRAND -->

# Patrón CI/CD en GitHub Actions: smokes por SO y publicación con fan-in

Guía normativa del patrón de CI, smokes por sistema operativo y publicación en PyPI de ArqUX. El contrato se fija en YAML y en `tests/test_ci_workflow_pattern.py`.

## Garantía del patrón

1. Los smokes por sistema operativo son **jobs separados y paralelos**: Linux, Windows y macOS corren en el mismo run, cada uno con su matriz Python 3.10–3.12 y `fail-fast: false`.
2. La **suite completa Linux** también es un reusable workflow y corre en paralelo con los smokes.
3. El **build** del artefacto corre en paralelo con las validaciones y sube un artefacto inmutable (`release-dist`) con `dist/` y `release-assets/SHA256SUMS.txt`.
4. La **publicación en PyPI** es un único job `publish` con `needs: [test, smoke-linux, smoke-windows, smoke-macos, build]`. GitHub no lo inicia si cualquiera de esos jobs falla, se cancela o se salta. `publish` es el único job con `id-token: write` y `attestations: write`.
5. Después de publicar, `verify-published` (matriz Ubuntu/Windows/macOS) comprueba que `arqux==VERSION` se instala desde PyPI e inicializa un workspace; `github-release` crea el release de GitHub con los mismos assets y contenido write.
6. `quickstart.yml` valida el camino de usuario del paquete publicado, pero **no es gate de publicación**.

## Mapa de workflows

| Archivo | Tipo | Disparador | Rol |
|---|---|---|---|
| `.github/workflows/smoke.yml` | reusable (`workflow_call`) | invocado por `ci.yml` y `release.yml` | smoke de un SO: checkout, uv, Python matrix, dependencias, import smoke POSIX/Windows, `arqux init` + hash AGENTS.md + `DOM:arqux`, `check_surfaces.py`, suite de portabilidad (11 archivos) |
| `.github/workflows/test.yml` | reusable (`workflow_call`) | invocado por `ci.yml` y `release.yml` | suite completa Linux (matriz Python 3.10–3.12), ruff, mypy warn-only, fetch de columnas conformance, pytest con coverage y los cinco gates de gobernanza con `if: always()` |
| `.github/workflows/ci.yml` | orquestador de PR/rama | `push`/`pull_request` a `master`/`main`, `workflow_dispatch` | fan-out paralelo: `test`, `smoke-linux`, `smoke-windows`, `smoke-macos`; `upgrade-check` y `dep-scan` con `needs: test`; `lint` |
| `.github/workflows/release.yml` | orquestador de tag | `push` de tags `v*.*.*` | fan-out paralelo: `test`, `smoke-linux`, `smoke-windows`, `smoke-macos`, `build`; fan-in: `publish` necesita los cinco; luego `github-release` y `verify-published` con `needs: publish` |
| `.github/workflows/quickstart.yml` | validación de usuario | push/PR/tag/manual | instala el paquete publicado desde PyPI y valida `arqux init`; **no bloquea el release** |

`macos.yml` fue retirado: su smoke está en `smoke.yml` y entra al gate como cualquier otro SO.

## Flujo

```text
push / PR ──▶ ci.yml ──┬─▶ test.yml (Linux full, matrix 3.10–3.12)
                       ├─▶ smoke.yml (Linux  · matrix)
                       ├─▶ smoke.yml (Windows · matrix)
                       ├─▶ smoke.yml (macOS-15-intel · matrix)
                       └─▶ upgrade-check · dep-scan (needs: test) · lint

tag v*.*.* ─▶ release.yml ─┬─▶ test.yml      ┐
                           ├─▶ smoke.yml × 3 ├─▶ publish (needs: todos)
                           └─▶ build           ┘      │
                                                      ├─▶ verify-published (PyPI, 3 SO)
                                                      └─▶ github-release (assets + notas)
```

## Por qué reusable workflows

- **Fuente única de verdad:** las instrucciones de cada SO viven una sola vez en `smoke.yml`; `ci.yml` y `release.yml` las invocan con `with: os:` en lugar de duplicarlas.
- **Paralelismo nativo:** los jobs de un workflow no tienen dependencias entre sí salvo `needs`; los tres smokes, `test` y `build` arrancan en el mismo instante.
- **Fan-in nativo y auditable:** `publish.needs` es el contrato de publicación. No hay polling por API ni esperas a runs de otro workflow (el antiguo `preflight` consultaba `ci.yml` por `gh api`, podía agotar 15 minutos y no cubría macOS).
- **Alternativa descartada (workflows separados por archivo con polling):** cada OS en un workflow independiente obliga a consultar conclusions por API sobre el SHA, sufre carreras si el tag aún no disparó el run y repite lógica. GitHub recomienda reusable workflows para esta composición.

## Contrato de fan-in

- `publish.needs: [test, smoke-linux, smoke-windows, smoke-macos, build]`.
- No se usa `if: always()` ni `continue-on-error` en la cadena: un fallo, cancelación o skip de cualquier dependencia deja `publish` en `skipped`.
- `verify-published` y `github-release` tienen `needs: publish`: tampoco corren si no hubo publicación.
- El tag es la fuente del SHA: todos los jobs corren **frescos** sobre el commit taggeado, no sobre un run de rama antiguo.

## Permisos mínimos

| Job | Permisos | Por qué |
|---|---|---|
| Nivel de workflow | `contents: read` | checkout y lectura del repo |
| `build` | `contents: read` | construir y verificar el wheel; **sin** `id-token` |
| `publish` | `id-token: write`, `attestations: write`, `contents: read` | PyPI Trusted Publishing OIDC + attestations Sigstore |
| `github-release` | `contents: write` | crear el release de GitHub con los assets |
| `verify-published` | hereda `contents: read` | solo instalar y validar |

El patrón **no guarda secretos de PyPI**: la publicación usa OIDC Trusted Publishing y el repositorio **ya tiene configurado** el publisher en PyPI para el workflow `release.yml`. **Invariante de compatibilidad:** el Trusted Publisher está atado al nombre de archivo del workflow (`release.yml`) y, si existe, al environment; por eso el patrón conserva el archivo `.github/workflows/release.yml`, el disparador por tag `v*.*.*` y ningún `environment` nuevo (el workflow previo tampoco lo usaba). Renombrar el workflow o agregar un environment `pypi` exige actualizar primero la configuración del publisher en PyPI/GitHub.

## Integridad build → publish

1. `build` verifica que `GITHUB_REF_NAME#v == pyproject.toml [project].version`.
2. Construye `sdist` + `wheel`, corre `twine check`, re-escanea el `sdist` con `scripts/secret_scan.py`, escribe `release-assets/SHA256SUMS.txt` y valida el wheel en un venv limpio (incluye aserciones `UI_VERSION == meta['ui_version']` y `arqux.__version__ == meta['framework_version']`).
3. Sube `release-dist` con `dist/` y `release-assets/`.
4. `publish` descarga exactamente ese artefacto, verifica `sha256sum -c ../release-assets/SHA256SUMS.txt` y publica con `pypa/gh-action-pypi-publish@v1.14.3` (tag fijado de la action), que genera attestations Sigstore.
5. Después de publicar, el propio job comprueba que `arqux==VERSION` se instala desde PyPI; `verify-published` repite la verificación en Ubuntu, Windows y macOS.

## Paralelismo, runners y concurrencia

- `smoke.yml` y `test.yml` usan `strategy.fail-fast: false`: una combinación de Python que falla no cancela las demás.
- macOS usa `macos-15-intel` (pool Intel) para evitar la cola larga de runners arm64. Como macOS **sí** es gate, una espera o cancelación de runner bloquea el release: es el costo deliberado de "todos en verde"; si se requiere, documentar un pool self-hosted o cambiar el label en un solo lugar (`ci.yml`/`release.yml`).
- `release.yml` usa `concurrency: group: release-${{ github.ref }}, cancel-in-progress: false` para nunca matar una publicación a medias. Un run de tag en curso no se reemplaza ni cancela.
- `ci.yml`/`release.yml` no usan `pull_request_target`; no ejecutan código de forks con permisos elevados.

## Configuración recomendada en GitHub (manual)

- **Branch protection** de `master`: requerir los status checks de `CI` (los nombres exactos se ven en la UI tras el primer run; el contrato espera `test`, `smoke-linux`, `smoke-windows`, `smoke-macos`, `lint`) y exigir PR.
- **Tag protection** para `v*.*.*` (o reglas de entorno de despliegue) para que solo mantenedores publiquen.
- **PyPI Trusted Publishing (ya configurado)**: mantener el workflow `release.yml` y el disparador por tag; si en el futuro se asocia un environment `pypi` con reviewers, reflejarlo también en el job `publish` y actualizar el publisher en PyPI.
- **Actions permissions**: el workflow usa permisos explícitos de job; no dar write-all por defecto.

## Cómo extender el patrón

- **Nuevo SO:** agregar un job `uses: ./.github/workflows/smoke.yml` con `with: os: <runner>` en `ci.yml` y en `release.yml`, y añadir el job id a `publish.needs` en `release.yml`.
- **Nuevo gate:** definir el job reusable (o job con `needs` propios) y añadirlo a `publish.needs` en `release.yml`; si también aplica a PRs, invocarlo en `ci.yml`. Actualizar `tests/test_ci_workflow_pattern.py`.

## Diagnóstico

| Síntoma | Causa | Acción |
|---|---|---|
| `publish` aparece `skipped` | algún `needs` falló, se canceló o se skipeó | revisar el job rojo; arreglar y re-taggear |
| `smoke-macos` queda en cola | capacidad del pool macOS | esperar o cambiar label/self-hosted; no eliminar del gate sin decisión |
| Error OIDC en `publish` | Trusted Publisher de PyPI no coincide con workflow/environment (`release.yml`, sin environment) | revisar que no se haya renombrado el workflow ni agregado environment sin actualizar PyPI/GitHub settings |
| Falla `sha256sum -c` en `publish` | artefacto descargado no coincide con build | no forzar; revisar upload/download artifact |
| Tag no coincide con versión | `pyproject.toml` ≠ tag | corregir versión antes de publicar |
| `quickstart` rojo en tag | valida el paquete publicado, no bloquea release | tratarlo como verificación post-publicación |

## Ver también

- [Contribuir a ArqUX](../../../CONTRIBUTING.md) — setup, tests y flujo de PR
- [Desplegar ArqUX](despliegue.md) — modos de despliegue y operación
- [`.github/workflows/smoke.yml`](../../../.github/workflows/smoke.yml) · [`.github/workflows/test.yml`](../../../.github/workflows/test.yml) · [`.github/workflows/ci.yml`](../../../.github/workflows/ci.yml) · [`.github/workflows/release.yml`](../../../.github/workflows/release.yml)

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.3.0 · verificado 2026-12-30 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
