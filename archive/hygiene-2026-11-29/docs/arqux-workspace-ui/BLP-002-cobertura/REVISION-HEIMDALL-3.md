# BLP-002 — Tercera Revisión de Seguridad Heimdall (Cierre HR-01..05)

- **Fecha:** 2026-11-27
- **Revisor:** Heimdall (security)
- **SHA base:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Refs normativas:** v0.31 + ADR-002 Portal Único Multi-Harness; BLP-002 §7/§12/§13/§14/§15.
- **Alcance:** `ADR-002-UI`, `THREAT-MODEL-STRIDE-local.md`, `POC-EVIDENCIA.md`, `REVISION-HEIMDALL-2.md`, `AJUSTES-HR.md`, `DECISION-HMAC-OPCION-A.md`.

## Veredicto

**HR-01..05 cerrados en diseño.** El paquete C0 queda **apto para aprobación**, con observaciones menores no bloqueantes y condiciones de implementación para C1-B/C3. No autorizo mutaciones, handlers HMAC-required ni autenticación C1-B hasta que esas condiciones se implementen y verifiquen.

## Cierre HR

| HR | Estado | Evidencia |
|---|---|---|
| HR-01 Bootstrap/binding | **Cerrado con observación** | Helper `arqux ui open` + peer credential; token 32B por fragmento; `POST /session/exchange` con Origin/Host; binding al helper (UID/GID/PID), workspace, generación y nonce; no binding al PID del navegador; TTL ≤60s; residual `ps`/`/proc` declarado. Observaciones HRV-01/HRV-02 |
| HR-02 Cadena de auditoría | **Cerrado con condición de implementación** | `schema_version`, `sequence`, `prev_hash`, `entry_hash`, JSON canónico RFC 8785, destino `human_decision.record`; verificación reconstruible. Condición HRV-03 |
| HR-03 TTL de sesión | **Cerrado** | idle 15 min, absolute 4 h, sin renovación deslizante más allá del absoluto; revocación/reautenticación |
| HR-04 Reescritura same-user | **Cerrado con residual aceptado** | Residual explícito; append-only, permisos, anchor externo, copia de verificación; HMAC no se presenta como protección same-user |
| HR-05 Consistencia | **Cerrado** | `target_type`/`target_id` unificado; criterios de verificación con HMV/HR |

## Observaciones menores

| ID | Sev. | Observación | Acción sugerida |
|---|---|---|---|
| HRV-01 | Media/Baja | El servidor verifica el peer credential del helper, pero el helper no verifica explícitamente el peer credential/UID del servidor ni el path canónico del socket/pipe. Un proceso same-user podría intentar bindear un socket falso y recibir el token. | Añadir autenticación mutua: el helper valida UID del servidor y path canónico; fail-closed si no coincide. |
| HRV-02 | Baja | En `/session/exchange` (pre-auth) no hay sesión previa; el CSRF token no aporta la misma garantía que en mutaciones post-auth. El control real es el token de bootstrap + Origin/Host. Además, si la página falla antes de `history.replaceState`, el fragmento puede quedar en historial. | Aclarar que el exchange se protege con token de bootstrap + Origin/Host; CSRF aplica a mutaciones post-auth; documentar limpieza de historial y TTL corto como mitigación. |
| HRV-03 | Baja | Faltan detalles de implementación: `Max-Age`/`Path` de cookie, asignación atómica de `sequence`, cadencia/destino del anchor externo. | Definir en C1-B: cookie alineada al lifetime absoluto; secuencia serializada; anchor con cadencia y destino concretos. |
| HRV-04 | Media | El runtime declara `HMAC_REQUIRED`, pero el dispatch (`server._wrap_handler`, `cli._call_handler`) solo ejecuta `ctx.check`; `PermissionContext.verified` nunca pasa a `True` y `verify_request` solo se usa en tests. HMAC es cosmético; el gate efectivo es el rol. | Cablear `verify_request` en el dispatcher, poblar `verified` solo tras verificación válida y probar firma inválida/expirada/replay antes de exponer HMAC-required. Gate C1-B/C3. |

## Condiciones para cerrar BLP-002

1. **Aceptación explícita del Arquitecto** de los riesgos residuales: same-user malware local, bridge HMAC Opción A no implementado, núcleo no verifica HMAC en el dispatch (HRV-04), locks núcleo no auditados, POC C0 parcial, bootstrap token observable y reescritura de auditoría same-user.
2. **HRV-01..04** registrados como gates de implementación C1-B/C3 (no bloquean el cierre C0).
3. **AC-10** registrado y **T-4.2** completado por Alfred.
4. Ninguna mutación ni handler HMAC-required habilitado hasta implementación/verificación de los gates.
5. **Bridge HMAC Opción A** incorporado en ADR-002-UI/THREAT-MODEL (decisión del Arquitecto 2026-11-27).

## Recomendación

Aprobar el paquete C0 y cerrar BLP-002 con las condiciones anteriores. La aprobación C0 no habilita mutaciones: solo confirma que el diseño y el modelo de amenaza están listos para pasar a BLP-003 (C1-A) y planificar C1-B con los gates HRV-01..04.

## Addendum 2026-11-27 — HRV-04 y decisión Opción A

- **HRV-04 detectado en revisión de código:** `HMAC_REQUIRED` está declarado, pero el dispatcher no llama `require_verified`; `verified` nunca se pone en `True`; `verify_request` solo se usa en tests. El gate efectivo hoy es el rol.
- **Decisión del Arquitecto:** **Opción A** — humano aprueba, agente firma. La UI no firma HMAC ni custodia claves; registra `human_decision.record` y entrega `decision_id`; el agente valida, firma y ejecuta; el dispatcher verifica HMAC y `decision_id` para capabilities marcadas.
- **Registro:** `DECISION-HMAC-OPCION-A.md`; incorporado en ADR-002-UI §“Bridge HMAC — Opción A” y THREAT-MODEL.
- **Efecto:** el veredicto se mantiene **apto para aprobación C0**; HRV-04 se suma a los gates C1-B/C3. No habilita HMAC-required ni mutaciones.
- **Condición adicional:** antes de exponer `identity.record`, `evidence.record` o `blueprint.re_delegate`, cablear y probar la verificación HMAC en el dispatcher; la UI no firma ni custodia claves.
