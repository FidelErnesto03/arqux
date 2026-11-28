# BLP-002 — Disposición de Ajustes HR-01..05

- **Fecha:** 2026-11-27
- **Ejecutor:** Alfred
- **SHA base:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Origen:** `REVISION-HEIMDALL-2.md` (segunda revisión de seguridad)
- **Estado:** Ajustes aplicados y verificados por Heimdall (3ª revisión); pendiente aceptación del Arquitecto.

## Disposición

| ID | Hallazgo | Ajuste aplicado | Artefacto |
|---|---|---|---|
| HR-01 | Bootstrap del token al navegador y binding a PID no definidos | Helper local `arqux ui open` con peer credential; token de bootstrap 32B vía fragmento; `POST /session/exchange` con Origin/Host/CSRF; binding al helper (UID/GID/PID), workspace, generación y nonce; **no** se liga al PID del navegador; limpieza de fragmento; TTL ≤60s; residual `ps`/`/proc` declarado | ADR-002-UI §“Mecanismo de autenticación local” |
| HR-02 | AC-12 sin campos de cadena, serialización canónica ni destino concreto | Añadidos `schema_version`, `sequence`, `prev_hash`, `entry_hash`, `workspace/scope`; JSON canónico RFC 8785; `entry_hash = SHA-256(prev_hash + payload)`; destino `human_decision.record` en journal/evidence canónico; verificación reconstruible | ADR-002-UI §“Contrato de auditoría”; THREAT-MODEL §AC-12 |
| HR-03 | TTL de sesión/cookie no definido | idle timeout 15 min; lifetime absoluto 4 h; sin renovación deslizante más allá del absoluto; revocación y reautenticación | ADR-002-UI §“Mecanismo de autenticación local” |
| HR-04 | Hash chain/HMAC no protege contra reescritura por mismo usuario | Residual declarado; controles compensatorios: append-only, permisos, anchor externo periódico, copia de verificación; HMAC no se presenta como protección same-user | ADR-002-UI §“Contrato de auditoría”; THREAT-MODEL filas R |
| HR-05 | Inconsistencia `target` vs `target_type`/`target_id` y criterios de verificación sin HMV | Unificado `target_type`/`target_id`; criterios de verificación ampliados con HMV/HR | THREAT-MODEL |

## Actualizaciones en BLP-002

- **§12:** AC-03 anotado con bootstrap/binding/sesión; AC-12 anotado con cadena, JSON canónico y destino.
- **§13:** fila “Cierre HR-01..05 (2ª revisión)”.
- **§14:** nota de T-4.2 actualizada con 1ª y 2ª revisión.
- **POC-EVIDENCIA:** negativos añadidos para bootstrap, sesión y cadena de auditoría.

## Estado de cierre

- **HR-01..05:** ajustados documentalmente.
- **Pendiente:** verificación de Heimdall sobre el cierre de HR-01..05.
- **Pendiente:** aceptación explícita del Arquitecto y de los riesgos residuales.
- **Gates:** mutaciones, handlers HMAC-required y C1-B auth permanecen bloqueados hasta verificación/implementación.

## Decisión posterior (2026-11-27)

- **Bridge HMAC Opción A** adoptado por el Arquitecto: humano aprueba, agente firma. La UI no firma ni custodia claves; registra `decision_id`; el agente firma; el dispatcher verifica HMAC y `decision_id`. Ver `DECISION-HMAC-OPCION-A.md`.
- **HRV-04:** el runtime declara `HMAC_REQUIRED` pero el dispatch no verifica HMAC (`verified` nunca `True`; `verify_request` solo en tests). Gate C1-B/C3; handlers HMAC-required no expuestos.
- **Efecto:** el paquete C0 sigue apto para aprobación; no habilita mutaciones ni HMAC-required.
