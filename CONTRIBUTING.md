---
doc_type: guide
status: normative
version: 1.3.0
verified: 2026-11-15
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="./docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Guía · Normativo · ArqUX 1.3.0</sub></p>
<!-- /DOC-BRAND -->

# Contribuir a ArqUX

Gracias por tu interés. Esta guía te lleva de `git clone` a un PR verde: setup reproducible, tests, convenciones y qué esperar del review.

**Antes de empezar:** para cambios no triviales, abre primero un issue — un PR grande sin discusión previa probablemente se cierre.

## Setup de desarrollo

Requisitos: Python 3.10+ y pip (o [uv](https://docs.astral.sh/uv/) — ver abajo).

**Linux / macOS** (bash/zsh):

```bash
git clone https://github.com/FidelErnesto03/arqux.git
cd arqux
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
```

**Windows** (PowerShell):

```powershell
git clone https://github.com/FidelErnesto03/arqux.git
cd arqux
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
pre-commit install
```

En `cmd.exe` la activación es `.venv\Scripts\activate.bat`. El extra `dev`
instala: pytest, pytest-asyncio, pytest-cov, ruff, mypy y pre-commit.

**Alternativa con uv:** `uv sync --group dev` usa el grupo `dev` de `[dependency-groups]` (versiones más recientes, sin mypy).

**Nota:** el hook de pre-commit invoca `uv run ruff` — si no tienes uv en PATH, instálalo (`pip install uv`) o ejecuta `ruff check --fix src/ tests/` a mano antes de commitear.

### Verificación

```bash
pytest -q                    # suite completa
pytest tests/e2e -q          # solo end-to-end
ruff check src/ tests/       # linter (mirror de CI)
mypy src/arqux/              # tipos (extra pip dev)
python scripts/check_surfaces.py  # homologación: conteo de handlers, versión
```

## Flujo de contribución

1. **Fork** + rama desde `master`: `git checkout -b feat/mi-cambio` (o `fix/`, `docs/`).
2. Commits pequeños con mensajes claros en inglés — el repo usa estilo convencional (`feat:`, `fix:`, `docs:`).
3. `pytest -q`, `ruff check` y `check_surfaces` verdes en local antes de abrir el PR.
4. Abre el PR describiendo el **porqué** del cambio y cómo se verificó.
5. CI corre los jobs reusables de `test` Linux y smokes por SO (`smoke-linux`, `smoke-windows`, `smoke-macos`) en paralelo, más `lint` (`.github/workflows/ci.yml`). El patrón de release y publicación está documentado en [Patrón CI/CD en GitHub Actions](docs/es/guias/github-actions-release.md).

## Convenciones

- **Código:** inglés; `ruff` formatea y linta (`ruff check --fix` lo aplica el hook).
- **Documentación de usuario:** español nativo en `docs/es/` y archivos de raíz. Identificadores técnicos y código siempre en inglés.
- **Claims:** la documentación se verifica contra el código — no afirmes lo que no puedas ejecutar.
- **Proceso interno:** el equipo núcleo trabaja con ciclos y Blueprints gobernados (`.arqux/`). Como contribuidor externo **no necesitas** ese sistema: issues + PRs normales bastan.

## Tests

- Dónde van: `tests/test_<feature>.py` para unitarios; `tests/e2e/` para flujos completos; `tests/fixtures/` para datos de prueba; `tests/benchmarks/` para rendimiento.
- Markers registrados (`--strict-markers`): `slow` e `integration`. Marca tests lentos con `@pytest.mark.slow`.
- `asyncio_mode = "auto"`: los tests async no necesitan decorador.
- Un test nuevo debe fallar antes del fix y pasar después — es la doctrina del repo.

### Smoke nativo de Windows en host Linux (Bottles/Wine)

Con Bottles instalado (`com.usebottles.bottles`) se reproduce el smoke de Windows sin runner:

```bash
bash scripts/windows_wine_smoke.sh
```

El script es idempotente: crea o reutiliza el bottle `WArqUX` (runner `soda-11.0-10`), instala el Python embebible de Windows y el wheel del repo, y ejecuta flags reales (`_HAS_MSVCRT`/`_HAS_FCNTL`), `arqux init` → proyecto → ciclo → brain, lock cross-process real (`msvcrt.locking`) y la selección de tests del job `smoke-windows` de CI. Requiere `flatpak` y `uv`; el runner `windows-latest` de CI sigue siendo la evidencia autoritativa.

CI ejecuta el workflow reusable `smoke.yml` en tres jobs paralelos (`smoke-linux`, `smoke-windows`, `smoke-macos`) con la misma selección de tests de portabilidad y matriz Python 3.10–3.12, más la suite completa Linux en `test`. La publicación en PyPI sólo corre cuando todos esos gates están en verde: el job `publish` de `.github/workflows/release.yml` declara `needs` sobre `test`, los tres smokes y `build`. Para probar el pipeline completo en macOS local: `bash` con los mismos pasos de `smoke.yml`.

## Contribuir documentación

- Cada doc lleva front-matter YAML: `doc_type` (`tutorial|guide|reference|explanation|canon|report`), `status` (`normative|informative`), `version`, `verified` (fecha).
- `docs/es/` sigue la taxonomía: `tutorial/`, `guide/`, `reference/` (referencia), `explanation/`, `report/`, `canon/`. Regístralo en `docs/es/README.md`.
- Verifica: `pytest tests/test_frontmatter_consistency.py tests/e2e/test_docs_consistency.py -q`.
- Tablas derivadas del registro (como la de `PERMISSIONS.md`) se **regeneran con su script**, nunca se editan a mano.

## Qué no pedimos

- PRs masivos de formato/renombrado sin issue previo
- Features nuevas sin discusión previa
- Cambios que aflojen verificaciones fail-closed para "hacer pasar" CI
- Versiones o conteos inventados en la documentación

## Review

Un mantenedor revisa el PR; puede pedir cambios o dividir el trabajo. Los PRs se mergean con CI verde. Sin respuesta en un tiempo razonable, un bump amable está bien.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.3.0 · verificado 2026-11-15 · <a href="./docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
