# BLP-002 — Decisión C0: Bridge HMAC Opción A

- **Fecha:** 2026-11-27
- **Decisor:** Arquitecto
- **Ejecutor:** Alfred
- **SHA base:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Refs normativas:** v0.31 §10.1-§10.3, §9.4, §9.6; ADR-002 Portal Único Multi-Harness; ADR-002-UI; THREAT-MODEL-STRIDE-local; BLP-002 §7/§12/§13/§15/§16.
- **Origen:** pregunta del Arquitecto sobre HMAC; decisión “incluyamos opción A”.

## Decisión

Se adopta la **Opción A: humano aprueba, agente firma**.

La UI humana **no firma HMAC**, **no custodia claves de agente** y **no ejecuta directamente** handlers HMAC-required. La aprobación humana y la ejecución agéntica son actos separados y encadenables.

## Flujo

1. El Arquitecto revisa en la UI la capability HMAC-required, el target, la revisión esperada y el efecto.
2. La UI registra `human_decision.record` con `decision=approve`/`deny`, `decision_id`, actor SO, capability, `target_type`/`target_id`, `expected_revision`, timestamp y `source_refs`.
3. La UI entrega al agente/harness solo el `decision_id` y los parámetros aprobados; nunca claves ni firmas.
4. El agente valida que la decisión existe, está vigente, coincide con capability/target/revisión y no fue usada; construye el payload canónico y firma con su propia clave (`agent_id|handler|timestamp|payload_hash`).
5. El dispatcher MCP verifica HMAC y, para capabilities marcadas `requires_human_decision`, valida el `decision_id`; ejecuta y registra el resultado enlazado a la decisión.

## Reglas

- La UI no puede firmar como agente, no lee `.arqux/secrets/*` y no reutiliza firmas.
- Las capabilities marcadas `requires_human_decision` exigen `decision_id` válido además de HMAC; sin decisión o con mismatch de target/revisión, fallan cerrado.
- Una decisión es de un solo uso para la acción aprobada; cambios de target o revisión requieren nueva aprobación.
- La cadena de auditoría enlaza decisión humana + firma agéntica + resultado; una firma sin decisión es detectable.
- La UI no ejecuta el handler HMAC-required directamente; solo registra la decisión y muestra el resultado reportado por el agente.

## Por qué Opción A

- **Sin custodia de claves en la UI:** el navegador nunca tiene el secreto del agente; XSS o same-user no pueden extraerlo desde la UI.
- **Sin oráculo de firma:** el servidor HTTP no firma en nombre de nadie; la atribución sigue siendo del agente que posee la clave.
- **Separación de planos:** autenticación humana (usuario SO + sesión) ≠ autorización gobernada ≠ atribución HMAC agéntica ≠ evidencia.
- **Más simple que Opción B:** no requiere helper con clave, autenticación mutua helper↔servidor ni superficie adicional.
- **Alineada a v0.31/ADR-002:** la UI es superficie de supervisión/aprobación/verificación, no de ejecución agéntica.

## Alternativa diferida: Opción B

Helper local que custodia la clave del agente y firma tras verificar una decisión humana. Se difiere: mayor superficie, autenticación mutua obligatoria (HRV-01), custodia de claves y auditoría doble. No se adopta en C0.

## Gate HRV-04 (núcleo)

El runtime actual declara `HMAC_REQUIRED`, pero el dispatch (`server._wrap_handler`, `cli._call_handler`) solo ejecuta `ctx.check`; `PermissionContext.verified` nunca pasa a `True` y `verify_request` solo se usa en tests. **HMAC es hoy cosmético; el gate efectivo es el rol.**

Antes de exponer o aceptar handlers HMAC-required, C1-B/C3 debe:

1. Cablear `verify_request` en el dispatcher para `HMAC_REQUIRED`.
2. Poblar `verified=True` solo tras verificación válida.
3. Rechazar firma inválida, expirada o replay.
4. Probar el flujo completo con `ARQUX_STRICT_SECURITY=1`.
5. Implementar la validación de `decision_id` para capabilities `requires_human_decision`.

Mientras tanto, los tres handlers HMAC-required (`identity.record`, `evidence.record`, `blueprint.re_delegate`) permanecen **no expuestos** en la UI humana.

## Impacto en BLP-002

- **§7:** regla de identidad/HMAC actualizada con Opción A y HRV-04.
- **§12:** criterio de identidad humana anotado con Opción A; auditoría humana enlazada a `decision_id`.
- **§13:** validaciones de bridge Opción A y cableado HMAC en dispatcher.
- **§15:** riesgos R-13 (núcleo no verifica HMAC) y R-14 (firma sin decisión).
- **§16:** STOP si se intenta exponer HMAC-required sin cableado/verificación.
- **ADR-002-UI:** sección “Bridge HMAC — Opción A”.
- **THREAT-MODEL:** filas S/E y criterios de verificación.

## Riesgos residuales

- Same-user malware local puede intentar abusar de la sesión o del agente; no se elimina.
- Un agente comprometido con su clave puede firmar sin decisión; la auditoría lo detecta, la prevención depende del gate `decision_id` y de la política del handler.
- HRV-04: mientras el dispatcher no verifique HMAC, la atribución agéntica no es confiable.
- La decisión no habilita mutaciones ni handlers HMAC-required.

## Verificación

- La UI no firma, no lee secretos y no reutiliza firmas.
- Decisión sin firma no ejecuta; firma sin decisión es detectable.
- `decision_id` de un solo uso; mismatch de target/revisión rechazado.
- Dispatcher verifica HMAC y `decision_id`; firma inválida/expirada/replay rechazada.
- Cadena de auditoría enlaza decisión, firma y resultado.
