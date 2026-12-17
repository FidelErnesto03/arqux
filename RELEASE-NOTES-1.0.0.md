---
doc_type: report
status: informative
version: 1.0.0.post3
verified: 2026-12-17
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="./docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<!-- /DOC-BRAND -->

# ArqUX 1.0.0.post3

> **ES** · Post-release de **lectura remota tipada y vault de credenciales v3**:
> incorpora la frontera pública `arqux.remote`/`arqux remote` (ADR-005 entrega 1)
> y la evolución completa del vault: credenciales tipadas v3, portal operable
> por tipo con onboarding, bindings de consumo agéntico y autorización
> endurecida. **143 handlers MCP** (2 nuevos: `secret.kinds`, `secret.use_plan`).
>
> **EN** · **Typed remote read and credential vault v3** patch release: adds the
> public `arqux.remote`/`arqux remote` boundary (ADR-005 delivery 1) and the full
> vault evolution — typed credentials v3, kind-aware portal with onboarding,
> agent bindings and hardened authorization. **143 MCP handlers** (2 new:
> `secret.kinds`, `secret.use_plan`).
>
> **Publicado en PyPI como `1.0.0.post3`** — si ya tenés la línea 1.0.0,
> `pip install -U arqux` te deja esta versión.
> **Published on PyPI as `1.0.0.post3`** — if you are on the 1.0.0 line,
> `pip install -U arqux` installs this release.

## Novedades / What's new

- **Vault tipado v3** — tipos `token`, `user_password`, `client_secret`,
  `private_key`, `certificate` y `connection_string`; registro extensible
  (`register_kind`), catálogo `secret.kinds` / `GET /api/secret_kinds`, índice
  `schema_version=3` con `env_map` (solo nombres, nunca valores), migración
  idempotente v1/v2→v3 con backup y sobre `VAULT_VERSION=1`/AAD intactos.
- **Consumo real y ergonómico** — `exec` inyecta todos los campos por
  `kind`/`env_map`, valida denylist (`ARQUX_*`, `DYLD_*`, `PATH`, `LD_PRELOAD`,
  `PYTHONPATH`, etc.) y colisiones, autoriza sobre el índice antes de descifrar;
  `--bind NAME[:FIELD=ENV,...]`, perfiles `--binding` en `bindings.cortex`,
  `--explain` y `secret.use_plan` muestran decisión/variables sin valores ni
  descifrado; `secret.exec_env` añade `ready_invocation`.
- **Portal operable por tipo** — `POST /api/vault_init` fail-closed (clave
  maestra fuera de HTTP; `VAULT_KEY_MISSING` sin regenerar), onboarding cuando
  no hay vault, formulario dinámico según `secret.kinds`, editor `env_map`,
  ficha con `kind`/campos/variables, alta/edición/rotación/baja y
  `POST /api/secret_bindings`; `secret.list` v3 con `actions` reales.
- **Autorización completa** — `expires_at` de reglas efectivo, evaluación de
  todas las reglas sin corte prematuro por binario, grants ligados a ejecución y
  `--explain`/`secret.policy` con `grant_id`.
- **Lectura remota tipada (ADR-005 entrega 1)** — paquete público
  `arqux.remote` (`target`, `port`, `catalog`, `views`, `cli`, `mcp`), grupo
  explícito `arqux remote read context|task` / `arqux remote serve`, servidor
  MCP dedicado `arqux-remote` con sólo `remote_context`/`remote_task`; sin
  escrituras remotas ni expansión local de argumentos.
- **Superficies homologadas** — versión `1.0.0.post3` en pyproject, `uv.lock`,
  `UI-VERSION.json`, front-matter de docs, badges y CHANGELOG;
  `HANDLERS.md`/`PERMISSIONS.md` regenerados para 143 handlers; documentación
  ES/EN de vault, THREAT_MODEL, tiers, handler-guides y `guides.cortex`.

## Instalación / Install

**Linux / macOS** (bash/zsh):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install arqux
arqux --version   # 1.0.0.post3
```

**Windows** (PowerShell):

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install arqux
arqux --version   # 1.0.0.post3
```

En `cmd.exe`: `.venv\Scripts\activate.bat`. Desde fuente / from source:

```bash
pip install git+https://github.com/FidelErnesto03/arqux.git@v1.0.0.post3
```

Requisitos / Requirements: **Python ≥ 3.10**. El extra `arqux[comms]` es
multiplataforma; `arqux[voice]` es un **prototipo no terminado** (Linux con
PipeWire), no una capacidad soportada.

## Actualización desde 0.9.x / Upgrading from 0.9.x

```bash
pip install --upgrade arqux
arqux cortex-migrate --root <workspace-o-proyecto> --dry-run   # previsualiza
arqux cortex-migrate --root <workspace-o-proyecto>             # aplica
```

Los artefactos `.cortex` creados por 0.9.x se leen como `MIGRATION_REQUIRED`
con remediación explícita; `cortex-migrate` es idempotente. Guía completa /
full guide:
[actualizar a 1.0](https://github.com/FidelErnesto03/arqux/blob/master/docs/es/guias/actualizar-a-1-0.md) ·
[upgrade to 1.0](https://github.com/FidelErnesto03/arqux/blob/master/docs/en/guias/actualizar-a-1-0.md).

## Límites conocidos / Known limits

- El núcleo corre en Linux, macOS y Windows; el extra de voz (`arqux[voice]`)
  es un **prototipo no terminado** (Linux + PipeWire), no una capacidad
  soportada.
- En Windows no existe el modelo de permisos POSIX: los archivos `0600` se
  garantizan vía ACL del perfil (ver THREAT_MODEL); el lock nativo es
  byte-range obligatorio sobre el sidecar `.lock`.
- El portal es local loopback y su superficie de escritura es humana same-site;
  no es un servicio multi-usuario.
- Herramientas `mcp` soportadas: `>=1.30.0,<2`.
- La lectura remota es de solo lectura (context/task); `invoke` permanece
  deshabilitado en esta entrega.

## Verificables / Verifiable

- `SHA256SUMS.txt` adjunto a esta release firma wheel + sdist.
- Tras `pip install arqux==1.0.0.post3`: `arqux --version` → `1.0.0.post3`.
- Suite: **3480 passed, 24 skipped**; `ruff check src tests` limpio;
  `python scripts/check_surfaces.py` OK (`handlers=143, version=1.0.0.post3`);
  `node --check src/arqux/ui/static/src/v5/app.mjs` OK.
- `arqux vault verify` sobre vault v3: `ok=true`, `entries`, índice
  `schema_version=3`; `secret.kinds`/`secret.use_plan` en el registro MCP.

## Historial completo / Full history

[CHANGELOG.md](https://github.com/FidelErnesto03/arqux/blob/master/CHANGELOG.md)

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0.post3 · UI v0.7 · verificado 2026-12-17 · <a href="https://arqux.ai/">arqux.ai</a> · <a href="https://github.com/FidelErnesto03/arqux/blob/master/docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
