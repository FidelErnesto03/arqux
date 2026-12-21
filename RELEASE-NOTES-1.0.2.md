---
doc_type: report
status: informative
version: 1.0.2
verified: 2026-12-21
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="./docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Reporte · Informativo · ArqUX 1.0.2</sub></p>
<!-- /DOC-BRAND -->

# ArqUX 1.0.2

> **ES** · Release de **autorizaciones de credenciales**: grant abierto (`--binary '*'`) para credenciales token/API cuyo alcance lo fija el proveedor y gestión de autorizaciones (grants) desde la UI del portal. Cierra BLP-012 (CYCLE-24); 15 CA verificados; **144 handlers MCP**; suite **3552 passed / 24 skipped**.
>
> **EN** · **Credential authorization** release: open grant (`--binary '*'`) for token/API credentials whose scope is enforced by the provider, plus grant management from the portal UI. Closes BLP-012 (CYCLE-24); 15 ACs verified; **144 MCP handlers**; suite **3552 passed / 24 skipped**.

## Novedades / What's new

- **Grant abierto de vault** — `arqux vault grant add <CRED> --agent <AGENT> --purpose '<motivo>' --binary '*'`: autoriza `exec` de cualquier binario real no-shell sin exigir `binaries` en reglas POL (excepción ratificada por el Arquitecto, MANIFEST CYCLE-24 §4/§8 y `vault.md`). Shells, binding agente/proyecto/credencial/ejecución, TTL, revocación, `disabled`/vigencia y auditoría siguen invariantes. Un binario inexistente no resoluble se rechaza con `VAULT_BINARY_DENIED` (sin exigir existencia de rutas absolutas, compatible con Windows).
- **UI Autorizaciones** — nueva vista del portal para listar (`GET /api/secret_grant_list` → `secret.grant.list`, metadata-only con `has_execution`/`execution_masked`, e `include_revoked=true` para históricos), crear (`POST /api/secret_grant`, `binary` con `strip`, `confirm_open:true` obligatorio para `"*"`) y revocar (`POST /api/secret_grant_revoke`, `confirm:true`, confirmación en dos pasos) grants del proyecto. Tres modos de binario (específico / según política / uso abierto con advertencia y checkbox), TTL 60 por defecto, datalist de agentes, aviso preventivo de binario contra `secret.policy.list` y aviso `VAULT_METADATA_DENIED`.
- **Seguridad y auditoría** — POST same-site + token bajo `_secret_governed_write`; lectura del portal elevada a auditor en `_dispatch` (como `secret.list`); agentes MCP gateados por `read_metadata`; `vault_grant` registra `binary=*`; `vault_grant_revoked` audita actor `portal`; CLI advierte al crear grant abierto.
- **Superficies** — 144 handlers MCP (nuevo `secret.grant.list`); HANDLERS/PERMISSIONS/ARCHITECTURE/README/comms/tiers/guide map/guides.cortex/handoff-evaluation homologados a 1.0.2; `THREAT_MODEL` con riesgos residuales del grant abierto y de la superficie de autorizaciones.
- **Pruebas** — `tests/test_vault_open_grant.py` (6), pruebas de portal (`secret_grant`, revoke, `include_revoked`), test de superficie UI; cobertura de CA-01..CA-15.

## Verificación / Verification

- `pytest -q`: **3552 passed, 24 skipped**.
- `ruff check src tests`: All checks passed.
- `python scripts/check_surfaces.py`: handlers=144, version=1.0.2.
- PUML BLP-012 §5/§8/§9: 4/4 válidos (D1–D5).

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.2 · verificado 2026-12-21 · <a href="./docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
