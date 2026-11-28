# BLP-002 — POC No Mutante (Evidencia)

- **Fecha:** 2026-11-27
- **SHA ARQUX:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Refs normativas:** v0.31 §9.1, §9.4, §12.1; ADR-002; BLP-002 AC-08, AC-11.
- **Tipo:** POC viabilidad C0, no mutante, fixture temporal aislado. **No autoriza exposición de mutaciones.**
- **Estado AC-08/AC-11:** **parcial C0**. Esta evidencia demuestra viabilidad mínima, no readiness de seguridad. La suite negativa completa y AC-SINGLE-01..22 corresponden a C1-B.

## Pruebas ejecutadas

### 1) Unicidad lock owner (fixture /tmp)
- Script: `poc_single_owner.py` en tmpdir aislado.
- Resultado: `{"got_a": true, "got_b": false, "portal": {"state":"READY","owner":"A","port":0}}`
- Observación: segundo proceso no adquiere owner lock mientras primero lo mantiene. Evidencia de viabilidad del patrón ADR-002 (no reemplaza AC-SINGLE completo).

### 2) Stdout MCP limpio (control)
- Comando: `python3 -c "import json,sys; sys.stdout.write(json.dumps({'ok':True})+'\n')"` piped.
- Resultado: `CLEAN b'{"ok": true}\n'`
- Observación: control básico; POC real de server debe verificar que lifecycle UI no escribe en stdout stdio.

### 3) Aislamiento contexto (inspección estática)
- `src/arqux/server.py`: `_wrap_handler`, `PermissionContext.from_env()`, `apply_active_identity_role` presentes.
- Observación: existe wrapper de permisos; se requiere prueba dinámica de que HTTP UI no altera contexto agente y no inyecta ctx desde navegador (AC-06/AC-11).

## Pruebas negativas pendientes (para C1-B / suite completa)
- Host/Origin inválidos rechazados.
- Endpoint fuera de allowlist rechazado.
- Intento inyección `ctx` desde navegador rechazado.
- Symlink/permisos inseguros en runtime dir rechazados.
- Conflicto puerto / health spoof no roba ownership.
- Segundo listener en carrera (100 iteraciones AC-SINGLE-02).
- Traspaso por EOF/SIGTERM/kill -9.
- Stdout MCP limpio bajo arranque con `--ui`.
- Peer credential ausente/incorrecta; token reutilizado/expirado; binding a PID/usuario/generación incorrecto.
- Bootstrap token en URL/fragment/Referer/`ps`; helper ausente; TTL y un solo uso.
- Sesión idle timeout y lifetime absoluto; revocación y reautenticación.
- Path traversal/file serving fuera del bundle; headers/cache/framing incorrectos.
- Render de HTML/JS/SVG activo bloqueado; enlaces `javascript:`/`data:` no aprobados rechazados.
- Registro de auditoría alterado/borrado detectado por la cadena de integridad.
- Cadena de auditoría: `sequence`, `prev_hash`, `entry_hash`, JSON canónico, `schema_version`, destino `human_decision.record`, anchor externo; reescritura same-user limitada/detectada.
- Bridge Opción A: la UI no firma; decisión sin firma no ejecuta; firma sin decisión detectable; `decision_id` de un solo uso; mismatch target/revisión rechazado.
- HRV-04: dispatcher verifica HMAC (`verify_request`), `verified=True` solo tras firma válida; firma inválida/expirada/replay rechazada.

## Conclusión C0
Viabilidad básica confirmada para patrón single-owner lock y limpieza stdout. **No suficiente para mutaciones.** Requiere implementación C1-B con AC-SINGLE-01..22, pruebas negativas AC-11 y auditoría de locks núcleo antes de C3.
