# BLP-002 — Segunda Revisión de Seguridad Heimdall

- **Fecha:** 2026-11-27
- **Revisor:** Heimdall (security)
- **SHA base:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Refs normativas:** v0.31 + ADR-002 Portal Único Multi-Harness; BLP-002 §7/§12/§13/§15/§16.
- **Alcance:** paquete ajustado ADR-001..005, `THREAT-MODEL-STRIDE-local.md`, `POC-EVIDENCIA.md`, `REVISION-HEIMDALL.md`.

## Veredicto

**Aprobado con condiciones.** Los hallazgos HMV-03..09 quedaron cerrados en diseño. **HMV-01 y HMV-02 siguen parciales**: la dirección es correcta, pero faltan definiciones necesarias para que el mecanismo sea implementable y verificable. No corresponde cerrar BLP-002 como “aprobado sin condiciones” todavía.

## Estado de cierre HMV

| HMV | Estado segunda revisión | Evidencia / brecha |
|---|---|---|
| HMV-01 Autenticación local | **Parcial** | ADR-002-UI define peer credential, token 32B, TTL y binding; faltan bootstrap del token al navegador, proceso exacto al que se ata el PID y TTL de sesión (HR-01, HR-03) |
| HMV-02 Auditoría AC-12 | **Parcial** | Contrato y campos de decisión definidos; faltan campos de cadena, serialización canónica, destino concreto y modelo de integridad frente a mismo usuario (HR-02, HR-04) |
| HMV-03 Dispatcher/allowlist/DTO | **Cerrado** | ADR-005 §8-§9: deny-by-default, DTO tipado, schemas versionados |
| HMV-04 FS/IPC | **Cerrado** | ADR-001 §“Requisitos de endurecimiento FS/IPC”; nota menor: resolver runtime dir por plataforma |
| HMV-05 Serialización vs núcleo | **Cerrado** | ADR-004 §5: serialización UI no es frontera; autoridad = locks/transacciones del núcleo |
| HMV-06 Render de contenido | **Cerrado** | ADR-005 §11: texto por defecto, sanitización allowlist, sin HTML activo, SVG subset/raster |
| HMV-07 Path traversal/web headers | **Cerrado** | ADR-005 §10 + STRIDE filas I/T e I/E |
| HMV-08 POC C0 | **Cerrado como divulgación C0** | POC etiquetado parcial C0; no readiness; negativos completos en C1-B |
| HMV-09 Supply chain | **Cerrado** | ADR-003 §“Supply chain build-time” |

## Hallazgos de segunda revisión

| ID | Sev. | Hallazgo | Acción requerida | Gate |
|---|---|---|---|---|
| HR-01 | **Alta** | El handshake UDS/named pipe con peer credential no define cómo el navegador obtiene el token. El navegador no usa UDS directamente y el servidor HTTP no puede conocer su PID. Sin bootstrap definido, “binding a PID” no es implementable para la sesión web. | Definir emisor y entrega del token (helper local, native messaging, extensión, o nonce efímero al abrir el navegador) y a qué proceso se ata. Si se acepta sesión loopback sin helper, declarar que no hay autenticación fuerte y que el control es usuario SO + CSRF/origin + confirmación, con residual same-user explícito. | Antes de C1-B auth |
| HR-02 | **Alta** | El contrato AC-12 no incluye campos de cadena (`prev_hash`, `entry_hash`, `sequence`), versión de schema ni serialización canónica; sin ellos la “hash chain” no es verificable. El destino “journal/evidence” sigue sin concretarse y no se define gestión de clave HMAC. | Añadir `schema_version`, `sequence`, `prev_hash`, `entry_hash`, serialización canónica; elegir destino concreto o definir extensión gobernada; definir política de clave/anchor o declarar hash chain sin secreto. | Antes de C1-B/C3 |
| HR-03 | **Media** | El TTL ≤60 s aplica al token de intercambio, pero no se define TTL de sesión/cookie, idle timeout, lifetime absoluto ni renovación. | Definir valores y comportamiento de expiración/renovación; revocación en cierre/traspaso ya está cubierta. | Antes de C1-B auth |
| HR-04 | **Media** | Hash chain/HMAC almacenado localmente no protege contra un atacante del mismo usuario que reescriba el registro y recalcule la cadena; si la clave HMAC vive en el mismo runtime dir, también es accesible. | Declarar residual explícito y controles compensatorios (append-only FS, anchor externo, copia fuera del alcance del usuario, detección por comparación) o aceptar el residual. | Antes de C3 |
| HR-05 | **Baja** | Inconsistencia menor: THREAT-MODEL usa `target` y ADR-002-UI usa `target_type`/`target_id`; los criterios de verificación del threat model no listan HMV. | Unificar nombres y referencias. | C1-B |

## Condiciones para cerrar BLP-002

1. **HR-01 y HR-03** incorporados en ADR-002-UI (bootstrap, proceso ligado, TTL de sesión).
2. **HR-02 y HR-04** incorporados en ADR-002-UI y THREAT-MODEL (campos de cadena, serialización, destino, integridad/residual same-user).
3. **HR-05** corregido en THREAT-MODEL.
4. **Actualizar `REVISION-HEIMDALL.md`**: HMV-01 y HMV-02 deben figurar como **parciales/condicionales**, no como “cerrado en diseño”.
5. **Aceptación explícita del Arquitecto** de los riesgos residuales (same-user, HMAC bridge ausente, locks núcleo no auditados, POC C0 parcial).

## Recomendación

El paquete mejoró sustancialmente y **HMV-03..09 pueden darse por cerrados**. Para cerrar T-4.2/BLP-002 sin condiciones, completar la pasada documental HR-01..05. Si el Arquitecto prefiere aprobar C0 ahora, hacerlo como **aprobación C0 condicionada**, con HR-01..04 como gates bloqueantes de C1-B/C3 y sin marcar HMV-01/02 como cerrados.
