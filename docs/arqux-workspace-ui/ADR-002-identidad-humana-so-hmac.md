# ADR-002-UI — Identidad Humana SO + HMAC Bridge

- **Estado:** Propuesto (C0, BLP-002)
- **Revisión:** 2026-11-27 — Heimdall HMV-01..09 + 2ª revisión HR-01..05 + 3ª revisión HRV-01..04; ver `REVISION-HEIMDALL.md`, `REVISION-HEIMDALL-2.md` y `REVISION-HEIMDALL-3.md`. Decisión C0 del Arquitecto: bridge HMAC Opción A (humano aprueba, agente firma); ver `DECISION-HMAC-OPCION-A.md`.
- **Fecha:** 2026-11-27
- **SHA base:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Referencias normativas:** v0.31 §10.1-§10.3, §9.4, §9.6; ADR-002 portal único §6.4, §7.1; BLP-001 DECISIONES C0 #1,#2,#4; Heimdall H-01,H-02,H-05,H-10.

## Contexto
ArqUX requiere autoridad humana para mutaciones privilegiadas. El framework es personal/local; el Arquitecto resolvió: sin login local distinto al SO; UI firma con usuario SO. Existen handlers HMAC-required (`blueprint.re_delegate`, `evidence.record`, `identity.record`) y mutaciones gobernadas con permisos.

## Decisión
1. **Principal humano = usuario del SO.** No login local explícito. La sesión web se vincula a identidad local del OS mediante canal local autenticado.
2. **Separación de planos:**
   - **Autenticación sesión web local:** prueba de posesión local (canal IPC/handshake local autorizado, token efímero de un solo uso, cookie HttpOnly SameSite Strict). No token en URL/logs.
   - **Autorización gobernada:** dispatcher evalúa rol/capability/política/estado sobre principal humano explícito. Nunca heredar rol de agente activo.
   - **Atribución HMAC:** solo mediante bridge verificable. Se adopta la **Opción A** (humano aprueba, agente firma): la UI no firma HMAC ni custodia claves de agente. Mientras el bridge no esté implementado y el dispatcher no verifique HMAC (HRV-04), los handlers HMAC-required permanecen no expuestos en UI humana.
   - **Evidencia de aprobación humana:** registro canónico atribuible (quién, capability, target, revisión, decisión, timestamp, resultado, origen UI).
3. **Sesión web efímera:** alcance workspace, capacidades mínimas, revocación en cierre/traspaso/timeout. Reautenticación obligatoria tras cambio de propietario/generación.
4. **Mismo usuario no es seguridad completa:** declarar riesgo residual por malware/proceso local mismo usuario. Controles compensatorios: runtime dir privado, permisos estrictos, CSRF/origin/host, no secretos en URL/logs, límites de tasa, auditoría.
5. **No suplantación:** UI no puede firmar como otro agente ni usar secretos HMAC de agentes. Aprobación humana y ejecución agéntica son actos distintos.

### Mecanismo de autenticación local (HMV-01, HR-01, HR-03)

- **Canal de handshake:** Unix domain socket en runtime dir `0700` con verificación de peer (`SO_PEERCRED` en Linux, `LOCAL_PEERCRED` en macOS); en Windows, named pipe con ACL del usuario. El socket/pipe es el canal de handshake, no el puerto HTTP.
- **Emisor y bootstrap:** el proceso MCP propietario emite un token de bootstrap de 32 bytes (CSPRNG) a un **helper local** `arqux ui open`, que se conecta por el canal de handshake con peer credential. El helper abre el navegador en `http://127.0.0.1:<port>/#bootstrap=<token>`. El fragmento no se envía al servidor ni en `Referer`; la página lo lee, hace `POST /session/exchange` con `Origin`/`Host` validados y CSRF, recibe la cookie de sesión y limpia el fragmento con `history.replaceState`.
- **Binding:** el token de bootstrap se liga al peer credential del helper (UID/GID/PID), workspace, generación del portal y nonce de sesión. **El servidor no liga la sesión al PID del navegador** (no es observable por HTTP); la sesión web se liga al nonce de intercambio y a la cookie. El PID del helper solo autentica la emisión, no la sesión del navegador.
- **Token de sesión:** 32 bytes aleatorios (CSPRNG), un solo uso, TTL ≤ 60 s para el intercambio; tras canje, cookie `HttpOnly; SameSite=Strict` (y `Secure` cuando aplique), sin token en URL, logs, referrer ni storage accesible a JS.
- **Sesión web:** idle timeout 15 min, lifetime absoluto 4 h, sin renovación deslizante más allá del absoluto; revocación en cierre/traspaso/timeout; reautenticación tras cambio de propietario/generación.
- **Rotación/revocación:** nueva generación invalida tokens y cookies; cierre/timeout revoca; no reutilización tras traspaso.
- **Fallback:** si la plataforma no permite verificación de peer o el helper no está disponible, la UI queda `UNAVAILABLE` para capabilities autenticadas (fail-closed). No se acepta “solo loopback” como autenticación para mutaciones; un modo lectura sin helper se declara no autenticado y sin capacidades privilegiadas.
- **Límite explícito:** un proceso malicioso del mismo usuario que pueda leer/escribir el runtime dir, el command line del helper o suplantar el canal sigue siendo riesgo residual; el mecanismo reduce superficie, no promete aislamiento absoluto. El token de bootstrap puede ser observable por `ps`/`/proc` del mismo usuario durante su TTL; por eso es de un solo uso, TTL corto y el fragmento se limpia tras el canje.

### Contrato de auditoría de decisiones humanas (AC-12, HMV-02, HR-02, HR-04)

Registro canónico propuesto (append-only, integridad verificable):

| Campo | Requisito |
|---|---|
| `schema_version` | Versión del schema de registro |
| `decision_id` | ID opaco único, generado por el servidor |
| `sequence` | Secuencia monótona por workspace |
| `timestamp` | UTC ISO-8601 con precisión suficiente |
| `workspace` / `scope` | Workspace y scope gobernado |
| `actor_os` | Usuario SO autenticado (UID/nombre) |
| `actor_session` | Referencia a sesión web efímera |
| `capability` | Capability UI aprobada |
| `target_type` / `target_id` | Entidad gobernada afectada |
| `expected_revision` | Revisión/hash usado como precondición |
| `decision` | `approve` / `deny` |
| `reason` | Motivo o justificación (opcional/obligatorio según capability) |
| `result` | Resultado observado |
| `portal_generation` | Generación del portal que atendió |
| `source_refs` | Evidencia/artefactos asociados |
| `prev_hash` | Hash del registro anterior (o `GENESIS`) |
| `entry_hash` | SHA-256 sobre `prev_hash` + payload canónico sin hashes |

- **Serialización canónica:** JSON canónico (RFC 8785) UTF-8; `payload` = registro sin `prev_hash` ni `entry_hash`.
- **Cadena:** `entry_hash = SHA-256(prev_hash || payload)`; `sequence` monótona; `GENESIS` para el primer registro.
- **Destino:** extensión gobernada `human_decision.record` que persiste en el journal/evidence canónico de ArqUX, append-only, archivo `0600` en datos gobernados. Si el handler/extensión no existe al iniciar C1-B, se implementa antes de cualquier mutación; hasta entonces, mutaciones y aprobaciones privilegiadas permanecen bloqueadas.
- **Verificación:** comando/consulta que reconstruye la cadena, valida `sequence`, `prev_hash`, `entry_hash` y anchor/firma si existe; toda aprobación/denegación debe ser reconstruible.
- **Integridad vs mismo usuario:** la hash chain detecta corrupción accidental y reescrituras que no recalculen la cadena; un atacante del mismo usuario con escritura y conocimiento del algoritmo puede recalcularla. Controles compensatorios: archivo append-only/permisos, anchor externo periódico (hash publicado fuera del alcance del usuario o en otro medio), copia de verificación. **Residual aceptado:** same-user puede reescribir la cadena si controla el almacenamiento; se mitiga con anchor/append-only, no se promete inmutabilidad absoluta. HMAC, si se usa, no protege contra mismo usuario si la clave es accesible; su valor es integridad accidental o frente a otro usuario.

### Bridge HMAC — Opción A: humano aprueba, agente firma (decisión C0)

**Decisión del Arquitecto (2026-11-27):** se adopta la Opción A. La UI humana nunca firma HMAC ni custodia claves de agente. La aprobación humana y la ejecución agéntica son actos separados y encadenables.

**Flujo:**
1. El Arquitecto revisa en la UI la capability HMAC-required, el target, la revisión esperada y el efecto.
2. La UI registra `human_decision.record` con `decision=approve`/`deny`, `decision_id`, actor SO, capability, `target_type`/`target_id`, `expected_revision`, timestamp y `source_refs`.
3. La UI entrega al agente/harness solo el `decision_id` y los parámetros aprobados; nunca claves ni firmas.
4. El agente valida que la decisión existe, está vigente, coincide con capability/target/revisión y no fue usada; construye el payload canónico y firma con su propia clave (`agent_id|handler|timestamp|payload_hash`).
5. El dispatcher MCP verifica HMAC y, para capabilities marcadas `requires_human_decision`, valida el `decision_id`; ejecuta y registra el resultado enlazado a la decisión.

**Reglas:**
- La UI no puede firmar como agente, no lee `.arqux/secrets/*` y no reutiliza firmas.
- Las capabilities marcadas `requires_human_decision` exigen `decision_id` válido además de HMAC; sin decisión o con mismatch de target/revisión, fallan cerrado.
- Una decisión es de un solo uso para la acción aprobada; cambios de target o revisión requieren nueva aprobación.
- La cadena de auditoría enlaza decisión humana + firma agéntica + resultado; una firma sin decisión es detectable.
- La UI no ejecuta el handler HMAC-required directamente; solo registra la decisión y muestra el resultado reportado por el agente.

**Gate HRV-04 (núcleo):** el runtime actual declara `HMAC_REQUIRED`, pero el dispatch (`server._wrap_handler`, `cli._call_handler`) solo ejecuta `ctx.check`; `PermissionContext.verified` nunca pasa a `True` y `verify_request` solo se usa en tests. Antes de exponer o aceptar handlers HMAC-required, C1-B/C3 debe cablear la verificación HMAC en el dispatcher, poblar `verified` solo tras verificación válida y probar firma inválida/expirada/replay. Mientras tanto, esos handlers permanecen no expuestos.

## Alternativas consideradas
- **Login local propio:** rechazado por resolución Arquitecto (framework personal).
- **Heredar rol de agente MCP:** rechazado; contaminación de autoridad.
- **Helper local con clave de agente (Opción B):** diferido; requiere autenticación mutua helper↔servidor, custodia de claves y superficie adicional. No se adopta en C0.
- **Exponer HMAC-required sin bridge:** rechazado; atribución falsa.

## Consecuencias
- Positivas: UX personal simple, alineada a SO; separación clara de responsabilidades; bridge HMAC definido sin custodia de claves en la UI.
- Negativas: implementación del bridge y cableado HMAC en dispatcher pendientes (C1-B/C3); riesgo residual same-user local.

## Riesgos residuales
- Bridge HMAC usuario SO puede requerir cambio de seguridad mayor (R-1 BLP-002); Opción A reduce el alcance, no elimina el residual.
- Proceso malicioso mismo usuario puede intentar confused deputy (R-7).
- Núcleo no verifica HMAC en el dispatch (HRV-04): gate C1-B/C3.
- Agente firma sin decisión humana: detectable por auditoría; mitigación con `decision_id` en capabilities marcadas.

## Verificación
- AC-03, AC-12, AC-05/06 v0.31.
- Pruebas negativas: rechazo origin/host inválido, revocación en traspaso, no exposición HMAC-required sin bridge.
- HMV-01/HR-01: peer credential ausente/incorrecta; helper ausente; token de bootstrap reutilizado/expirado; token en URL/Referer/logs/`ps`; binding a usuario/helper/generación incorrecto; fragmento no limpiado; fallback sin verificación de peer.
- HR-03: idle timeout, lifetime absoluto, revocación y reautenticación tras traspaso.
- HMV-02/HR-02: cadena reconstruible; `sequence`, `prev_hash`, `entry_hash`, JSON canónico y `schema_version` presentes; destino `human_decision.record` definido; alteración/borrado detectado por la cadena.
- HR-04: reescritura de cadena por mismo usuario detectada o limitada por anchor/append-only; residual declarado.
- Bridge Opción A: la UI no firma; decisión sin firma no ejecuta; firma sin decisión detectable; `decision_id` de un solo uso; mismatch target/revisión rechazado.
- HRV-04: el dispatcher invoca `verify_request` para `HMAC_REQUIRED`; `verified=True` solo tras verificación válida; firma inválida/expirada/replay rechazada.

## Condiciones de reapertura
- Cambio en modelo de identidad ArqUX.
- Evidencia de bypass del bridge o de atribución falsa.
