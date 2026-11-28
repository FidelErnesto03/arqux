# ADR-001 — UI Embebida Single-Owner por Workspace

- **Estado:** Propuesto (C0, BLP-002)
- **Revisión:** 2026-11-27 — Heimdall HMV-01..09; ver `BLP-002-cobertura/REVISION-HEIMDALL.md`.
- **Fecha:** 2026-11-27
- **SHA base:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Referencias normativas:** v0.31 §0.2, §1, §9.1-§9.7, §11, §12, §13 AC-02/AC-14/AC-SINGLE, §14; ADR-002 Portal Único Multi-Harness (v1.0); BLP-001 DECISIONES-C0 D1-D10.

## Contexto
ArqUX ejecuta MCP sobre stdio; múltiples harnesses pueden iniciar procesos MCP sobre el mismo workspace. v0.3 asumía HTTP embebido en proceso MCP, pero no resolvía unicidad entre procesos. ADR-002 establece la acotación vinculante: máximo un portal por workspace local.

## Decisión
1. **Single-owner:** un solo proceso MCP por workspace puede ser propietario del HTTP loopback en un momento dado. 0 listeners sin demanda; 1 con demanda.
2. **Embebido, no daemon:** el HTTP vive dentro del proceso MCP propietario. No se crea servicio separado, proxy, contenedor, DB adicional ni Node runtime.
3. **Coordinación local:** `control.lock` (corto, metadatos/demanda/participantes) y `owner.lock` (vida del listener) en runtime dir privado del usuario. Locks SO son autoridad; health check no lo es.
4. **Participantes ligeros:** MCP no propietarios registran participación; no cargan stack HTTP ni cachés de proyección UI; no abren navegador.
5. **Lifecycle:** OFF→STARTING→READY→RECOVERING/STOPPING/UNAVAILABLE conforme ADR-002 §7. Misma URL por activación cuando sea posible; en conflicto de puerto, error explícito, no puerto alternativo silencioso.
6. **Traspaso:** nueva generación, revocación sesiones web, reautenticación humana, mutaciones deshabilitadas durante recuperación; no reenvío automático de POST.
7. **Stdout MCP limpio:** ningún byte UI/log en stdout MCP. Diagnóstico por canal autorizado fuera de stdio MCP.

### Requisitos de endurecimiento FS/IPC (HMV-04)

- Runtime dir del usuario con permisos `0700`; archivos de coordinación `0600`; umask restrictiva al crear.
- Rechazar symlinks/hardlinks inesperados (`lstat`, `O_NOFOLLOW`); resolver y validar path canónico dentro del runtime dir esperado.
- `portal.json` se escribe atómicamente (temp file + `rename`), con validación de schema, owner UID/GID, workspace, generación y estado antes de confiar en él.
- Limpieza de locks/registros huérfanos solo tras verificar ausencia de propietario activo; nunca borrar un lock en uso.
- Fallar cerrado (`UNAVAILABLE`) ante permisos, owner, symlink, schema o path inválidos.

## Alternativas consideradas
- **Listener por proceso MCP:** rechazado por duplicación, inconsistencia y violación ADR-002.
- **Daemon local:** rechazado; agrega proceso residente y cambia modelo operativo.
- **MCP remoto/HTTP:** fuera de alcance; cambia transporte.
- **Puerto fijo como unicidad:** rechazado; no prueba propiedad ni workspace.

## Consecuencias
- Positivas: unicidad verificable, menor footprint, modelo mental simple, compatibilidad con multi-harness.
- Negativas/costos: complejidad de coordinación interproceso; recuperación no instantánea; necesidad de pruebas de carrera.

## Riesgos residuales
- Propietario colgado reteniendo lock: indisponibilidad hasta cierre/terminación autorizada.
- Rebind de puerto dependiente de plataforma.
- Locks/FS incompatibles en entornos remotos/contenedores: fail-closed.

## Verificación
- AC-02, AC-14, AC-SINGLE-01..14, AC-SINGLE-21.
- POC no mutante BLP-002 T-4.1.
- Pruebas negativas HMV-04: symlink en runtime dir, permisos laxos, path fuera de runtime dir, `portal.json` malformado/owner incorrecto, lock huérfano vs lock activo.

## Condiciones de reapertura
- Cambio en modelo de transporte MCP.
- Necesidad de disponibilidad sin MCP activo (requeriría nuevo ADR).
