---
doc_type: report
status: informative
version: 1.1.0
verified: 2026-12-21
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="./docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Reporte · Informativo · ArqUX 1.1.0</sub></p>
<!-- /DOC-BRAND -->

# ArqUX 1.0.1

> **ES** · Release de endurecimiento gobernado, coherencia de estado y
> observabilidad. Cierra los seis BLP ejecutados en CYCLE-24 (identidad MCP,
> veredicto de auditoría, sesiones sin placeholders, coherencia WRK,
> fingerprint MCP y observabilidad) y homologa las superficies a `1.0.1`
> con UI `0.8.0`. **143 handlers MCP**.
>
> **EN** · Governed hardening, state coherence and observability release.
> Closes the six BLPs executed in CYCLE-24 (MCP identity, audit verdict,
> placeholder-free sessions, WRK coherence, MCP fingerprint and observability)
> and homologates all surfaces to `1.0.1` with UI `0.8.0`. **143 MCP handlers**.

## Novedades / What's new

- **Identidad contextual MCP** — resolución de actor desde el contexto de sesión
  cuando falta `ARQUX_AGENT_ID`, con verificación de identity artifact,
  `project_root` coincidente, `identity_source` declarado y rechazo de
  mutaciones anónimas.
- **Veredicto de auditoría independiente** — `audit_verdict.py` + CLI
  `python -m arqux.audit_verdict validate`: evidencia, traza, scorecard,
  sesiones e identidades reales, separación sujeto/auditor y rol auditor.
- **Sesiones sin placeholders** — `SES_PLACEHOLDER_UNRESOLVED` en el writer;
  literales escapados `&lt;...&gt;`; I002 preciso para placeholders
  estructurales y sin ruido en prosa libre.
- **Coherencia brain↔meta-brain** — reemplazo atómico del puntero de workspace,
  sin claves stale; `wake` separa puntero y estado de proyecto;
  `sync.reconcile` expone `wrk_coherence`.
- **Fingerprint de gobernanza por MCP** — `governance.integrity.check` con
  `include_hashes=true` y `paths`, sólo lectura, sin exponer contenido.
- **Observabilidad** — `workspace.lessons` completo y caché de contexto con
  invalidación por firma; presupuesto local de `context.detect` p95 warm ≤ 500 ms.
- **UI 0.8.0** — recarga de entidades de proyecto no-base sin falso aviso de
  eliminación, carga explícita, errores de `portal-state` tipados y mejor
  separación de decisiones/bloqueos/BLPs en progreso.

## Instalación / Install

Desde fuente fijada en esta release:

```bash
pip install git+https://github.com/FidelErnesto03/arqux.git@v1.0.1
arqux --version   # 1.0.1
```

El índice público puede ir rezagado respecto de esta release; consulta su
estado antes de recomendar un comando `pip install arqux==1.0.1`.

## Límites conocidos / Known limits

- La suite completa se ejecuta en Linux; Windows y macOS conservan smoke de CI
  y paridad de portabilidad.
- `arqux[voice]` sigue siendo un prototipo no soportado (Linux + PipeWire).
- El portal es local loopback; no es un servicio multi-usuario.

## Verificación / Verification

`pytest -q` → **3542 passed, 24 skipped** (Linux, 2026-12-21); `ruff` limpio;
`scripts/check_surfaces.py` → `handlers=143`; BLP-006..BLP-011 con tareas y CAs
certificados por Heimdall.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.1.0 · verificado 2026-12-21 · <a href="./docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
