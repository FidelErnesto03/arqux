---
doc_type: report
status: informative
version: 1.0.0.post2
verified: 2026-12-15
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="./docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<!-- /DOC-BRAND -->

# ArqUX 1.0.0.post2

> **ES** · Post-release de **paridad multiplataforma**: el núcleo de ArqUX
> funciona igual en Linux, macOS y Windows — locking OS-native, integridad y
> firma con LF canónico, `arqux init` y gobernanza verificados por smoke en CI
> (Linux suite completa; Windows y macOS smoke). 141 handlers MCP sin cambios.
>
> **EN** · **Cross-platform parity** patch release: the ArqUX core behaves the
> same on Linux, macOS and Windows — OS-native locking, integrity and signature
> over canonical LF, `arqux init` and governance verified by CI smoke (full
> Linux suite; Windows and macOS smoke). 141 MCP handlers unchanged.
>
> **Publicado en PyPI como `1.0.0.post2`** — si ya tenés la línea 1.0.0,
> `pip install -U arqux` te deja esta versión.
> **Published on PyPI as `1.0.0.post2`** — if you are on the 1.0.0 line,
> `pip install -U arqux` installs this release.

## Novedades / What's new

- **Windows nativo**: `file_lock()` con backend real `msvcrt.locking`;
  `_lesson.py` sin `fcntl`; vault/security/doctor sin asunciones POSIX en
  Windows; `_pid_alive` con ctypes (ya no mata el proceso al sondear);
  spawn detached con `creationflags`; hints PowerShell en `quickstart` y
  `secret.exec_env`.
- **Integridad cross-OS**: escrituras de texto gobernado con LF canónico;
  `$INTEGRITY` y firmas Ed25519 verifican aunque el archivo circule con CRLF;
  `AGENTS.md` instalado queda byte-idéntico a la plantilla.
- **Portal**: `scope` del snapshot normalizado a `/` en todas las plataformas;
  bind loopback sin `getfqdn()` (DNS lento en macOS) y 413 con drenado acotado.
- **Documentación/CI**: plataforma soportada y residuales honestos de Windows
  en THREAT_MODEL ES/EN; guías ES/EN con instalación bash y PowerShell;
  `windows-smoke` + `macos-smoke` (Python 3.10–3.12) y verificación
  post-publicación desde PyPI en Ubuntu/Windows/macOS; estándar local de
  pruebas Windows con Bottles/Wine (`scripts/windows_wine_smoke.sh`).
- **Superficies homologadas**: versión `1.0.0.post2` en pyproject, `uv.lock`,
  `UI-VERSION.json`, front-matter de docs, badge de README y CHANGELOG.

## Instalación / Install

**Linux / macOS** (bash/zsh):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install arqux
arqux --version   # 1.0.0.post2
```

**Windows** (PowerShell):

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install arqux
arqux --version   # 1.0.0.post2
```

En `cmd.exe`: `.venv\Scripts\activate.bat`. Desde fuente / from source:

```bash
pip install git+https://github.com/FidelErnesto03/arqux.git@v1.0.0.post2
```

Requisitos / Requirements: **Python ≥ 3.10**. Linux: suite completa en CI;
Windows y macOS: smoke de CI (`import`, `arqux init`, tests de portabilidad).
El extra `arqux[comms]` es multiplataforma; `arqux[voice]` es un **prototipo
no terminado** (Linux con PipeWire), no una capacidad soportada.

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
  byte-range obligatorio sobre el sidecar `.lock` (no abrir `*.lock` desde
  herramientas externas).
- El portal es de **solo consulta** y loopback; no es un servicio multi-usuario.
- Herramientas `mcp` soportadas: `>=1.30.0,<2`.

## Verificables / Verifiable

- `SHA256SUMS.txt` adjunto a esta release firma wheel + sdist.
- Tras `pip install arqux==1.0.0.post2`: `arqux --version` → `1.0.0.post2`.
- `tests/test_windows_portability.py`, job CI `windows-smoke` y `macos-smoke`;
  estándar local Windows: `bash scripts/windows_wine_smoke.sh`.

## Historial completo / Full history

[CHANGELOG.md](https://github.com/FidelErnesto03/arqux/blob/master/CHANGELOG.md)

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0.post2 · UI v0.7 · verificado 2026-12-15 · <a href="https://arqux.ai/">arqux.ai</a> · <a href="https://github.com/FidelErnesto03/arqux/blob/master/docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
