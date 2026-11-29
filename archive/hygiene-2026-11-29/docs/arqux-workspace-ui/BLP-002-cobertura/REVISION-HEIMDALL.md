# BLP-002 — Revisión de Seguridad Heimdall y Disposición

- **Fecha:** 2026-11-27
- **Revisor:** Heimdall (security)
- **SHA base:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Refs normativas:** v0.31 + ADR-002 Portal Único Multi-Harness; BLP-002 §7/§12/§13/§15/§16.
- **Alcance:** ADR-001..005, THREAT-MODEL-STRIDE-local, POC-EVIDENCIA.

## Veredicto original

**Cambios requeridos antes de aprobar el cierre de BLP-002.** El paquete cubre la mayor parte de H-01..H-10, pero deja ambigüedades de seguridad que deben quedar normadas o explícitamente bloqueadas como pendientes.

> **Actualización 2026-11-27:** HMV-01 y HMV-02 fueron reclasificados a **parciales/condicionales** tras la segunda revisión (ver `REVISION-HEIMDALL-2.md`). HMV-03..09 quedaron cerrados.

## Hallazgos y disposición

| ID | Sev. | Hallazgo | Disposición | Artefacto ajustado |
|---|---|---|---|---|
| HMV-01 | Alta | “Canal local autenticado” y token efímero subespecificados | **Parcial/condicional:** mecanismo preferente (UDS/named pipe con peer credential), token CSPRNG 32B, TTL ≤60s, binding a helper/workspace/generación/sesión, fallback fail-closed, límite same-user explícito. Segunda revisión HR-01/HR-03 pendientes (bootstrap al navegador, PID de navegador no observable, TTL de sesión) | ADR-002-UI §“Mecanismo de autenticación local” |
| HMV-02 | Alta | AC-12 sin contrato ni extensión definida | **Parcial/condicional:** contrato canónico con campos de decisión, persistencia append-only, hash chain, verificación y regla de bloqueo si no existe al iniciar C1-B. Segunda revisión HR-02/HR-04 pendientes (campos de cadena, serialización canónica, destino concreto, integridad same-user) | ADR-002-UI §“Contrato de auditoría”; STRIDE §AC-12 |
| HMV-03 | Alta | Allowlist sin deny-by-default; DTO desde CortexOUT ambiguo | **Cerrado en diseño:** deny-by-default por ruta/método/content-type/tamaño/campo; DTO desde datos tipados, nunca parseo de texto para authz; schemas versionados | ADR-005 §8-§9 |
| HMV-04 | Alta | FS/IPC de runtime dir/locks/portal.json sin requisitos normativos | **Cerrado en diseño:** `0700/0600`, rechazo symlink/hardlink, path canónico, escritura atómica, validación owner/generación, limpieza segura, fail-closed | ADR-001 §“Requisitos de endurecimiento FS/IPC” |
| HMV-05 | Media/Alta | Serialización UI podía leerse como mitigación suficiente | **Cerrado:** serialización UI es optimización local; autoridad = locks/transacciones/precondiciones del núcleo; mutaciones bloqueadas sin auditoría del núcleo | ADR-004 §5 |
| HMV-06 | Media | Render de contenido no confiable sin política concreta | **Cerrado en diseño:** texto por defecto, sanitización allowlist, sin HTML activo, bloqueo `javascript:`/`data:` no aprobados, SVG subset/raster, CSP sin `unsafe-eval` | ADR-005 §11; STRIDE fila E |
| HMV-07 | Media | Path traversal/file serving y headers web/cache/framing ausentes | **Cerrado en diseño:** assets allowlisted, path canónico, `nosniff`, `no-store`, CSP `frame-ancestors 'none'`, `Referrer-Policy`, CSRF | ADR-005 §10; STRIDE filas I/T y I/E |
| HMV-08 | Media | POC no cubre AC-11/AC-SINGLE; riesgo de leerse como readiness | **Aclarado:** POC etiquetado “parcial C0”; no autoriza mutaciones; suite negativa completa en C1-B | POC-EVIDENCIA encabezado |
| HMV-09 | Baja/Media | Supply chain build-time sin política de parcheo/CVE | **Cerrado en diseño:** pin/lockfile, SBOM en CI, escaneo CVE, política de actualización, prohibición de scripts remotos post-build | ADR-003 §“Supply chain build-time” |

## Estado de ACs tras ajuste

| AC | Estado | Nota |
|---|---|---|
| AC-01..AC-07, AC-09 | Cumplido (diseño C0) | Sin cambios de fondo; referencias normativas mantenidas. |
| AC-08 POC no mutante | **Parcial C0** | Viabilidad mínima; no readiness; no autoriza mutaciones. |
| AC-10 Aprobación Arquitecto | **Pendiente** | Requiere aceptación explícita del paquete ajustado y de riesgos residuales. |
| AC-11 Pruebas negativas | **Parcial C0** | Definidas y planificadas; ejecución completa en C1-B. |
| AC-12 Auditoría humana | **Contrato definido; implementación pendiente** | Extensión gobernada antes de mutaciones; hasta entonces, bloqueo. |

## Riesgos residuales que requieren aceptación del Arquitecto

1. **Same-user malware local:** el canal local autenticado reduce superficie, no aísla de un proceso malicioso del mismo usuario.
2. **HMAC bridge ausente:** handlers HMAC-required no expuestos hasta bridge verificable.
3. **Locks núcleo multiproceso no auditados:** mutaciones bloqueadas hasta evidencia.
4. **POC C0 limitado:** AC-SINGLE/negativos completos en C1-B.

## Gates que permanecen duros

- Ninguna capability mutante sin AC-12 implementado y auditoría de locks núcleo.
- Ningún handler HMAC-required sin bridge verificable.
- Ningún endpoint fuera de allowlist, sin deny-by-default, ni `spec.fn` directo desde HTTP.
- Ningún raw CORTEX en UI ni render de contenido activo.
