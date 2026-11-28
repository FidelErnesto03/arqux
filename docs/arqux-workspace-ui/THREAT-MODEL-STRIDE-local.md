# Threat Model — ArqUX Workspace UI (STRIDE, Local/Personal)

- **Estado:** Propuesto (C0, BLP-002)
- **Revisión:** 2026-11-27 — Heimdall HMV-01..09 + 2ª revisión HR-01..05 + 3ª revisión HRV-01..04; ver `BLP-002-cobertura/REVISION-HEIMDALL-3.md`. Decisión C0: bridge HMAC Opción A (humano aprueba, agente firma).
- **Fecha:** 2026-11-27
- **SHA base:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Referencias normativas:** v0.31 §10, §9.4-§9.9, §11, §13 AC-13; ADR-002 (portal único, lifecycle, locks); ADR-001..005 BLP-002; BLP-001 DECISIONES C0; Heimdall H-01..H-10.

## Alcance
UI local/personal embebida en proceso MCP propietario (single-owner por workspace), navegador en loopback, dispatcher común MCP, workspace gobernado `.arqux/`. Fuera de alcance: SaaS, multiusuario, exposición remota, cloud.

## Activos
- Estado canónico gobernado (CORTEX, manifests, blueprints, journal, evidencia).
- Identidad humana (usuario SO) y sesiones web efímeras.
- Credenciales/secretos HMAC agénticos y bridge potencial.
- Locks/registro efímero portal único (control/owner lock, portal.json).
- Integridad de decisiones humanas (aprobaciones/denegaciones).

## Actores / superficies
- Arquitecto humano (usuario SO).
- Agentes MCP locales (multiagente).
- Navegador local / contenido renderizado.
- Proceso local malicioso mismo usuario (amenaza explícita).
- Archivos/artefactos no confiables (labels, markdown, svg, CORTEX content).

## STRIDE

| Cat. | Amenaza | Vector / escenario | Impacto | Control requerido | Prueba / gate | Residual |
|---|---|---|---|---|---|---|
| S | Suplantación de principal humano | Proceso local usa loopback/puerto; sesión robada; token en URL | Mutación no autorizada | Usuario SO como principal; canal local autenticado; token efímero un solo uso; cookie HttpOnly SameSite Strict; revocación en cierre/traspaso; no tokens en URL/logs | AC-03, AC-11, AC-13 | Medio: mismo usuario malicioso |
| S | Robo de token de bootstrap | Token en fragmento/historial/`ps`; reutilización | Suplantación de sesión | Helper con peer credential; token 32B un solo uso TTL ≤60s; fragmento no enviado al servidor; limpiar historial; no logs; residual same-user | AC-03, AC-11, HR-01 | Medio |
| S | Sesión web prolongada | Cookie robada/reutilizada | Suplantación | idle 15m, lifetime absoluto 4h, revocación, reautenticación | AC-03, HR-03 | Bajo |
| S | Suplantación de agente/HMAC | UI firma como agente, reutiliza secretos HMAC o agente firma sin aprobación | Atribución falsa / acción no autorizada | Opción A: humano aprueba, agente firma; UI no firma ni custodia claves; `decision_id` para capabilities marcadas; HMAC verificado en dispatcher (HRV-04); HMAC-required no expuestos sin bridge | AC-03, AC-12, HRV-04 | Alto hasta implementación |
| E | Agente firma acción HMAC-required sin decisión humana | Agente comprometido o bug omite `decision_id` | Acción privilegiada no autorizada | Capabilities `requires_human_decision` exigen `decision_id` válido; handler valida decisión + HMAC; auditoría enlaza decisión/firma/resultado; firma huérfana detectable | AC-03, AC-12, HRV-04 | Medio hasta implementación |
| T | Tampering de estado canónico | Bypass dispatcher, spec.fn directo, endpoint genérico, mutación sin revisión | Corrupción gobernanza | Dispatcher común único; allowlist; ctx navegador no confiable; expected_revision/hash; 409; transacciones/locks núcleo auditados | AC-05, AC-06, AC-08 | Alto si core locks insuficientes |
| T | Tampering de portal/lifecycle | Robo de lock, symlink runtime dir, portal.json manipulado, puerto alternativo silencioso | Segundo portal / secuestro | Owner/control lock SO; runtime dir privado permisos estrictos; rechazar symlinks; validar schema/generación; no fallback silencioso; fail-closed | AC-02, AC-SINGLE | Medio por plataforma/FS |
| R | Repudio de decisión humana | Aprobación/denegación sin registro canónico | Sin evidencia forense | Registro canónico atribuible: quién, capability, target_type/target_id, revisión, decisión, timestamp, resultado, origen, sequence, prev_hash/entry_hash; append-only; anchor | AC-12, HMV-02, HR-02 | Medio hasta implementación |
| R | Repudio de mutación por resultado desconocido | Timeout tras commit incierto; reintento crea duplicado | Estado inconsistente/auditoría rota | No-retry automático; reconciliación canónica; idempotency key donde exista; estado "unknown" visible | AC-05, AC-SINGLE-18 | Medio |
| I | Disclosure por DTO laxo | DTO expone paths, secretos, campos no autorizados, existencia de entidades | Fuga información | DTO mínimo; redacción por defecto; IDs opacos; authz por campo/entidad/arista; sin secretos/tokens/HMAC | AC-06, AC-13 | Medio |
| I | Disclosure por logs/URL/referrer | Token/secreto en URL, logs, referrer, mensajes error | Robo credencial/info | No secretos en URL/logs; Referrer-Policy no-referrer; errores sanitizados; Cache-Control no-store | AC-11, AC-13 | Bajo si controles aplicados |
| D | DoS local / agotamiento | Payloads grandes, conexiones excesivas, layout masivo, polling agresivo | UI inutilizable / degradación MCP | Límites body/conexiones/colas/timeouts; polling adaptativo; degradación controlada; supervisor liviano | RNF, AC-SINGLE-22 | Medio |
| D | Lock hold / indisponibilidad | Propietario colgado retiene owner lock | Portal no disponible | No robar lock; diagnóstico claro; recovery solo tras liberación; mutaciones deshabilitadas | AC-SINGLE-09, AC-14 | Medio (aceptado por ADR-002) |
| E | Elevación por browser-origin | CSRF, DNS rebinding, host/origin inválido | Acción mutante no autorizada | Host/Origin estrictos; CSRF token en mutaciones; POST+content-type estricto; sin CORS permisivo | AC-13, AC-11 | Bajo si implementado |
| E | Elevación por contenido no confiable | XSS desde labels/markdown/SVG/CORTEX, `javascript:` URLs | Ejecución en navegador, robo sesión | Escape texto, sanitización allowlist, CSP estricta sin unsafe-eval, SVG controlado, no HTML activo de artefactos, validar enlaces | AC-13, H-09 | Medio |
| I/T | Path traversal / file serving | `../`, symlink, asset fuera del bundle, ruta no allowlisted | Lectura de archivos fuera del bundle | Assets solo desde bundle allowlisted; path canónico; rechazo de symlinks; 404 sin detalles; pruebas negativas | AC-11, HMV-07 | Bajo si se implementa |
| I/E | Web headers/cache/framing | Clickjacking, cache de respuestas sensibles, MIME sniffing, referrer leak | Exposición/abuso de sesión | CSP `frame-ancestors 'none'`, `nosniff`, `no-store`, `Referrer-Policy: no-referrer`, CSRF en mutaciones | AC-11, AC-13, HMV-07 | Bajo si se implementa |
| R | Tampering del registro de auditoría | Borrado/modificación de decisiones humanas | Repudio, evidencia no confiable | Append-only, hash chain (sequence/prev_hash/entry_hash), JSON canónico, verificación de cadena, anchor externo, retención, control de acceso | AC-12, HMV-02, HR-02 | Medio hasta implementación |
| R | Reescritura de auditoría por mismo usuario | Atacante same-user reescribe log y recalcula cadena | Repudio | Append-only, anchor externo, permisos, detección; residual aceptado | AC-12, HR-04 | Medio/alto aceptado |

## Amenazas específicas añadidas (Heimdall)

### T-3.4 — Mismo usuario / malware local
- **Escenario:** proceso malicioso ejecutando como mismo usuario SO intenta conectar a loopback, leer runtime dir, abusar de IPC, o suplantar UI.
- **Límite:** loopback **no** es frontera suficiente ante mismo usuario. No prometer aislamiento absoluto.
- **Controles:** runtime dir privado (0700), archivos 0600, sockets/IPC con permisos y verificación de peer donde plataforma lo soporte, tokens efímeros un solo uso, sesiones cortas, revocación, auditoría, no secretos persistentes en browser storage.
- **Riesgo residual:** **Aceptado como residual local** en framework personal; mitigar por hardening OS, least privilege, y no exponer mutaciones sin confirmación/auditoría. Escalar si se requiere modelo multiusuario/remoto.

### Abuso de loops/forms UI
- Formularios estructurados allowlisted; sin raw CORTEX; validación esquema; preview; confirmación humana; límites de frecuencia/impacto; auditoría.

### Supply chain UI
- Assets empaquetados; sin CDN runtime; SBOM/lockfile; CSP estricta; revisión licencias; pin de versiones; SBOM en build/CI; escaneo CVE; política de actualización.

### Contrato de auditoría de decisiones humanas (AC-12, HMV-02, HR-02, HR-04)
- Registro append-only con campos canónicos (ver ADR-002-UI §“Contrato de auditoría”): `schema_version`, `decision_id`, `sequence`, timestamp, workspace/scope, actor_os, actor_session, capability, target_type/target_id, expected_revision, decision, reason, result, portal_generation, source_refs, `prev_hash`, `entry_hash`.
- Serialización canónica JSON (RFC 8785); `entry_hash = SHA-256(prev_hash || payload)`; `payload` = registro sin `prev_hash`/`entry_hash`; `sequence` monótona; `GENESIS` inicial.
- Integridad: hash chain + anchor externo periódico; HMAC opcional no protege contra mismo usuario si la clave es accesible. Residual same-user rewrite declarado; append-only/permisos/anchor como compensación.
- Destino: extensión gobernada `human_decision.record` en journal/evidence canónico; si no existe al iniciar C1-B, se implementa antes de cualquier mutación; hasta entonces, mutaciones/aprobaciones privilegiadas bloqueadas.

### Bridge HMAC — Opción A (decisión C0)
- La UI humana no firma HMAC ni custodia claves; registra `human_decision.record` y entrega `decision_id`.
- El agente valida la decisión, firma con su clave y ejecuta; el dispatcher verifica HMAC y `decision_id` para capabilities marcadas.
- Una firma sin decisión es detectable; una decisión sin firma no ejecuta.
- Gate HRV-04: cablear `verify_request`/`verified` en el dispatch antes de exponer HMAC-required.

## Criterios de verificación
- AC-03, AC-05, AC-06, AC-07, AC-08, AC-11, AC-12, AC-13, AC-14, AC-SINGLE.
- HMV-01/HR-01/HR-03: bootstrap, peer credential, token TTL, sesión idle/absolute, revocación.
- HMV-02/HR-02/HR-04: cadena, JSON canónico, sequence/prev_hash/entry_hash, destino, anchor, residual same-user.
- Bridge Opción A: UI no firma; `decision_id` de un solo uso; firma sin decisión detectable; mismatch target/revisión rechazado.
- HRV-04: dispatcher verifica HMAC (`verify_request`) y `verified=True` solo tras firma válida; replay/expirada rechazada.
- Pruebas negativas POC T-4.1 y suite de seguridad C4.

## Riesgo residual aceptado (requiere Arquitecto)
1. Same-user local process: residual medio/alto según hardening del SO.
2. HMAC bridge Opción A definido pero no implementado; núcleo no verifica HMAC en dispatch (HRV-04): handlers HMAC-required no expuestos hasta implementación/verificación.
3. Locks núcleo multiproceso no auditados: mutaciones bloqueadas hasta evidencia.
