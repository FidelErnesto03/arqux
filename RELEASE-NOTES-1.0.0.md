---
doc_type: report
status: informative
version: 1.0.0.post1
verified: 2026-12-14
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="./docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<!-- /DOC-BRAND -->

# ArqUX 1.0.0

> **ES** · Primera versión estable. Framework de gobernanza local para un
> operador individual que coordina varios agentes: 141 handlers MCP en 21
> dominios, evidencia sellada con SHA-256, política de escritura en todas
> las rutas gobernadas y portal de consulta local.
>
> **EN** · First stable release. A local governance framework for a single
> operator coordinating several agents: 141 MCP handlers across 21 domains,
> SHA-256-sealed evidence, write policy on every governed path, and a
> local read-only portal.
>
> **Publicado en PyPI como `1.0.0.post1`** — los nombres de fichero
> `arqux-1.0.0-…` quedaron quemados por una subida anterior eliminada
> (PyPI no permite reusarlos). Mismo contenido de la release 1.0.0.
> **Published on PyPI as `1.0.0.post1`** — the `arqux-1.0.0-…` filenames
> were burned by a previously deleted upload (PyPI never allows reusing
> them). Same 1.0.0 release content.

## Instalación / Install

```bash
pip install arqux
# desde fuente / from source:
pip install git+https://github.com/FidelErnesto03/arqux.git@v1.0.0.post1
```

Requisitos / Requirements: **Python ≥ 3.10**. Linux verificado; macOS y
Windows soportados por diseño (la matriz de CI hoy es Ubuntu).

## Actualización desde 0.9.x / Upgrading from 0.9.x

```bash
pip install --upgrade arqux
arqux cortex-migrate --root <workspace-o-proyecto> --dry-run   # previsualiza
arqux cortex-migrate --root <workspace-o-proyecto>             # aplica
```

Los artefactos `.cortex` creados por 0.9.x se leen como `MIGRATION_REQUIRED`
con remediación explícita; `cortex-migrate` es idempotente (segunda pasada:
0 migrados). Guía completa / full guide:
[actualizar a 1.0](https://github.com/FidelErnesto03/arqux/blob/master/docs/es/guias/actualizar-a-1-0.md) ·
[upgrade to 1.0](https://github.com/FidelErnesto03/arqux/blob/master/docs/en/guias/actualizar-a-1-0.md).

## Lo más destacado / Highlights

- **Spec completa**: los 13 requisitos ejecutables de `nicho.md`
  implementados y verificados por milestone (M1 núcleo local, M2 ergonomía
  multi-harness, M3 plataforma/compliance).
- **Seguridad**: autenticación HMAC por agente, política de escritura en
  todas las rutas, integridad `$INTEGRITY` SHA-256 fail-closed.
- **Ciclo de vida gobernado**: cycles + blueprints con maduración por
  secciones, quality gates y evidencia auditada.
- **Paquete**: SPDX `Apache-2.0` (PEP 639), LICENSE + NOTICE en
  `dist-info/licenses/`, sdist con tests, artefactos con `SHA256SUMS.txt`.

## Límites conocidos / Known limits

- CI verificado en Ubuntu; binarios nativos de voz (`faster_whisper`) solo
  con el extra `arqux[voice]`.
- El portal es de **solo consulta** y loopback; no es un servicio multi-usuario.
- Herramientas `mcp` soportadas: `>=1.30.0,<2`.

## Verificables / Verifiable

- `SHA256SUMS.txt` adjunto a esta release firma wheel + sdist.
- Tras `pip install arqux==1.0.0`: `arqux --version` → `1.0.0`.
- Inventario del artefacto verificado por `tests/test_artifact_inventory.py`.

## Historial completo / Full history

[CHANGELOG.md](https://github.com/FidelErnesto03/arqux/blob/master/CHANGELOG.md)

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0 · Edición personal · <a href="https://arqux.ai/">arqux.ai</a> · <a href="https://github.com/FidelErnesto03/arqux/blob/master/docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
