---
doc_type: canon
status: normative
version: 1.4.0
verified: 2026-12-30
standard: "COORDINATION-CORTEX 1.0"
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Canon · Normativo · ArqUX 1.4.0</sub></p>
<!-- /DOC-BRAND -->

# Canon — COORDINATION-CORTEX 1.0

**Estado:** canon normativo (ALFRED · CYCLE-24 · BLP-016 · 2026-12-23).
**Estándar:** `COORDINATION-CORTEX 1.0` — capa de coordinación agéntica distribuida
propiedad de ArqUX y agnóstica al harness.
**Alcance:** modelo y contratos de sesiones compartidas, instancias lógicas (`RUN`),
asignaciones, leases, salas/canales (`ROOM`), anclas durables y adaptadores.
**Autoridad:** este corpus ES es normativo; `docs/en/especificacion/coordinacion-canon.md`
es su espejo.

---

## 1. Definición y propósito

La coordinación en ArqUX existe desde la sesión simple y su timelog; las salas de
trabajo son una extensión aditiva y opcional.

COORDINATION-CORTEX define cómo ArqUX coordina identidades agénticas que trabajan juntas
sin depender de las capacidades de orquestación de un harness concreto. El harness o
canal es un **adaptador de ejecución y transporte**; ArqUX conserva la semántica, la
propiedad del trabajo, la visibilidad y la evidencia.

Principio operativo: **la opción más simple que logre el objetivo**. Se reutilizan
sesiones, timelog, handoff, brain y handlers existentes; se agrega una pieza nueva solo
cuando una invariante, un criterio de aceptación o un límite de seguridad la exijan.

---

## 2. Principios rectores

0. **Coordinación natural antes que sala:** la sesión simple con su timelog y su evidencia
   es la forma por defecto; una sala solo se abre cuando el objetivo exige presencia
   concurrente o relevo formal, y nunca sustituye la evidencia nativa.
1. **Agnosticismo de harness:** el núcleo semántico no nombra APIs de subagentes, chats
   nativos, formatos de sesión ni modelos de un harness.
2. **Separación de planos:** identidad (contrato), coordinación (ArqUX), adaptador/canal
   (ejecución y transporte), chat (retención/compresión de la sesión/canal).
3. **Sesión compartida aditiva:** las sesiones solo siguen siendo el caso por defecto;
   los campos nuevos tienen defaults y no rompen timelog ni handoff.
4. **Instancia explícita:** una `RUN` activa tiene identidad, sesión, sala, lease, adapter
   y heartbeat; sin lease no hay trabajo formal activo.
5. **Una sola sala (`ROOM`):** privado o grupal depende solo de la cantidad de
   participantes; no hay dos implementaciones ni un campo de visibilidad independiente.
6. **Colaboración acotada:** los compañeros pueden consultarse y proponerse trabajo en la
   sala; la delegación formal requiere aceptación y permisos; el Arquitecto decide.
7. **Evidencia durable:** decisiones, asignaciones, handoffs y evidencia se anclan en
   ArqUX; el chat no sustituye la gobernanza.

---

## 3. Modelo conceptual

**Base nativa** (existe desde la sesión simple y su timelog):

| Concepto | Responsabilidad | Persistencia / dueño | Invariante |
|---|---|---|---|
| Sesión solo + timelog | Sesión actual atada a una ejecución y un agente | SES/timelog existentes | Compatibilidad total; `kind` default solo |
| Identidad | Contrato conductual permanente (IDENTITY-CORTEX) | ArqUX / handlers | No se duplica; una RUN la referencia |
| Ancla durable | Referencia a decisión/handoff/evidencia/asignación | Brain/PULSE/BLP/coordinación | Una decisión no vive solo en el chat |

**Extensión adicional** (solo cuando el objetivo exige presencia concurrente o relevo formal):

| Concepto | Responsabilidad | Persistencia / dueño | Invariante |
|---|---|---|---|
| Sesión compartida | Contenedor de trabajo con participantes y actividad atribuida | Extensión aditiva de SES | Actividad append-only; actor por bloque |
| Instancia RUN | Ocupante lógico temporal de una identidad | Coordinación ArqUX | Activa solo con lease y heartbeat |
| Asignación | Trabajo formal con objetivo, dueño, estado y evidencia | Coordinación ArqUX | Un dueño activo; aceptación en delegación entre pares |
| Lease/heartbeat | Derecho temporal exclusivo sobre una asignación | Coordinación ArqUX | Vencido => stale/lost; sin doble lease |
| ROOM | Sala/canal con participantes; privacidad = membresía | Referencia ArqUX + canal/harness | Una entidad; privado/grupal por cardinalidad |
| Adaptador | Ejecutor/transporte intercambiable | Implementación local/externa | Declara capacidades de canal; no define semántica |

```puml
@startuml component
' @name: coordinacion_canon_context
' @description: Planos de COORDINATION-CORTEX en ArqUX
' @category: architecture
' @tags: coordination,agents,harness-agnostic
' @version: 1.0.0
!theme plain
title COORDINATION-CORTEX 1.0 - Planos
skinparam backgroundColor #FFFFFF

package "ArqUX coordination" {
  component "Identidades\\nIDENTITY-CORTEX" as Id
  component "Sesiones\\nsolo|shared" as Ses
  component "RUN\\nlease + heartbeat" as Run
  component "Asignaciones\\nowner + evidence" as Asn
  component "ROOM\\nparticipantes + modos" as Room
}
package "Adaptador / canal" {
  component "Subagente harness" as A1
  component "Handoff / canal actual" as A2
  component "CLI / MCP client" as A3
}
package "Harness / canal" {
  component "Chat\\ntransporte + retencion" as Chat
}
Ses --> Run : convoca
Id --> Run : ocupa
Run --> Asn : posee
Run --> Room : participa
Room --> Chat : mensajes con header
A1 --> Chat : publica
A2 --> Chat : publica
A3 --> Chat : publica
@enduml
```

---

## 4. Sesión compartida

Extensión aditiva de `SES`:

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| session_id | SESxxx | sí | Identidad de sesión existente |
| kind | solo\|shared | sí (default solo) | Tipo de sesión |
| state | open\|closed | sí | Estado existente |
| participants | lista | sí en shared | agent, role, status, joined_at, left_at?, execution_ref? |
| roles | orchestrator\|member\|auditor\|observer | sí | Rol por participante; un orchestrator principal |
| activity | bloques ACT | sí | Append-only; cada bloque incluye agent y run_id |
| assignments | referencias ASN | no | Asignaciones de la sesión |
| context_ref | referencia | no | Puntero de contexto/ejecución |

Compatibilidad: una sesión existente se lee como `kind=solo` con un único participante
agente; no se reescriben timelog, handoff ni consultas actuales.

---

## 5. Instancias lógicas (`RUN`) y leases

| Campo | Tipo | Descripción |
|---|---|---|
| run_id | RUNxxx | Identificador lógico de la instancia |
| identity_id | IDN | Identidad homologada |
| session_id | SESxxx | Sesión vinculada |
| room_id | ROOMxxx | Sala/canal de conversación |
| role | orchestrator\|member\|auditor\|observer | Rol operativo |
| assignment_id | ASNxxx? | Asignación activa |
| adapter | texto | Tipo de adaptador (harness-subagent, handoff, cli, mcp) |
| scope | texto | Ámbito autorizado |
| status | requested\|active\|paused\|closed\|stale\|lost | Estado |
| lease_until | timestamp UTC | Vigencia del lease |
| heartbeat_at | timestamp UTC | Último heartbeat |
| started_at / ended_at | timestamp UTC | Límites de vida |
| context_ref | texto | Contexto opaco de ejecución |
| capabilities | lista | Herramientas/handlers permitidos |

Ciclo de vida: `requested -> active -> paused -> active -> closed`; `active -> stale`
(heartbeat vencido) `-> lost` o recuperada. `closed` no vuelve a activo; se crea otra RUN.

Reglas:
- Una identidad tiene a lo sumo **una RUN activa por sala/sesión**; RUNs paralelas de la
  misma identidad requieren autorización explícita del Arquitecto y leases/asignaciones
  distintos.
- Liberar una RUN (“te libero”, “gracias, podés descansar” o equivalente) cierra la RUN,
  marca al participante `left` y libera lease; la identidad permanece.
- No se libera una RUN con asignación activa/lease abierto sin transferencia por handoff,
  cancelación o devolución a `open` con evidencia parcial registrada.
- Mapeo de participante: `active` mientras la RUN esté `active` o `paused`; `left` al
  cerrar; `stale/lost` conserva membresía hasta liberación explícita.

---

## 6. Asignaciones y delegación formal

| Campo | Tipo | Descripción |
|---|---|---|
| assignment_id | ASNxxx | Identificador |
| session_id | SESxxx | Sesión |
| title / objective | texto | Resultado esperado |
| scope | texto | Límites de actuación |
| owner_agent / owner_run | IDN / RUN | Dueño actual único |
| requested_by | actor | Quien propone/crea |
| status | requested\|open\|active\|blocked\|done\|cancelled | Estado |
| lease_until | timestamp UTC | Vigencia del lease activo |
| blueprint_ref / task_ref | referencia opcional | Vínculo con gobernanza formal |
| evidence_refs | lista | Evidencias/anclas durables |
| created_by / closed_by | actor | Trazabilidad |

Reglas:
- Consultar u opinar en la sala **no** crea asignación ni lease.
- Delegar trabajo formal crea una asignación en estado `requested`; el dueño propuesto
  acepta o rechaza; si acepta se activa lease/asignación; se notifica a Alfred/Arquitecto.
- Si la asignación requiere mutación, se aplican permisos de rol: Heimdall read-only no
  acepta trabajo mutante. El dueño de perfil auditor sí puede aceptar, rechazar y
  completar sus propias asignaciones `work_kind=read`; `assignment.create` rechaza
  trabajo `mutate` cuyo dueño es de perfil auditor.
- Una asignación activa tiene un solo `owner_run` con lease vigente. Lease vencido =>
  `stale/lost`; el gobernador/Arquitecto decide recuperar o reasignar.
- No hay autoasignación silenciosa ni cierre silencioso.

### 6.1 Secuencia operativa de maquinaria y precondiciones

Orden normativo: `assignment.create` (requested) → `assignment.accept` por el owner propuesto (open) → `run.create` (requested; si referencia `assignment_id`, exige asignación open sin `owner_run`, si no `ASN_NOT_OPEN` con `missing_step=assignment.accept` y `next_command`) → `run.activate` (active; lease/heartbeat; bindea el ASN open; un RUN sin `assignment_id` puede activarse sin ASN, comportamiento actual) → `run.heartbeat`. En gobernanza formal, `blueprint.claim` (ready→in_progress) precede a `blueprint.task` (exige in_progress; si no, `INVALID_STATE` con `missing_step=blueprint.claim` y `next_command`). No existe estado `claimed`. La doctrina operativa de la secuencia y de la sesión por proyecto/ejecución vive en la SKILL especializada `team` (`skill.get('team')`); el skill canónico `arqux` conserva el pointer `SKL:machinery_session_scope`.

```puml
@startuml sequence
' @name: coordinacion_canon_machinery_sequence
' @description: Orden operativo assignment accept run activate heartbeat y claim task
' @category: process
' @tags: coordination,machinery,blueprint,sequence
' @version: 1.0.0
actor "Agente" as A
participant "assignment" as ASN
participant "RUN" as RUN
participant "blueprint" as BP
A -> ASN: create (requested)
A -> ASN: accept por owner (open)
ASN -> A: open
A -> RUN: create con assignment_id open
RUN -> A: requested
A -> RUN: activate (lease + bind ASN)
RUN -> A: active
A -> RUN: heartbeat
A -> BP: claim (ready->in_progress)
BP -> A: in_progress
A -> BP: task (exige in_progress)
note right of ASN: ASN_NOT_OPEN -> missing_step=assignment.accept
note right of BP: INVALID_STATE -> missing_step=blueprint.claim; sin estado claimed
@enduml
```

---

## 7. ROOM, participantes y conversación

**Contrato ROOM (campos canónicos y nombres unificados):**

| Campo | Tipo | Descripción |
|---|---|---|
| room_id | ROOMxxx | Identificador de la sala/canal |
| session_id | SESxxx | Sesión compartida vinculada |
| topic | texto | Tema de la conversación |
| participants | lista | agent, role, status (active\|left), joined_at, left_at? |
| roles | orchestrator\|member\|auditor\|observer | Roles |
| conversation_mode | collaborative\|mediated | Modo de iniciativa (default collaborative) |
| state | open\|closed | Estado de la sala |
| channel_ref | texto opaco | Referencia al canal/sesión del harness |
| anchors | lista de referencias | Anclas durables (ASN, evidencia, handoff, decisión) |
| addressing | mention_or_reply\|open | Regla de direccionamiento (default mention_or_reply) |
| max_consecutive | entero 1..10 | Máximo de mensajes consecutivos del mismo emisor (default 1) |
| max_hops | entero 1..10 | Máximo de profundidad de reply_to (default 2) |
| max_msgs_per_min | entero 1..120 | Límite de mensajes por minuto (default 12) |
| max_body_chars | entero 50..8000 | Máximo de caracteres del cuerpo normalizado (default 4000) |
| quiet_after_s | entero 1..3600 | Pista de silencio para el worker (default 90) |
| max_total | entero 1..1000 | Límite total de mensajes de la ROOM (default 200) |
| created_by / created_at / closed_at | actor / timestamps | Trazabilidad |

- **Transcript nativo de ROOM:** `coordination.cortex` guarda los mensajes en
  `$4 ROOM_MESSAGES` (glosario `MSG`), con `message_id`, `seq` monótono por ROOM,
  `ts`, `identity_id`, `session_id`, `run_id`, `scope`, `kind` (`message|note|handoff`),
  `body`, `mentions`, `reply_to` y `client_msg_id`. `header` y `reply_header` se derivan
  del mensaje y de la sesión. El orden canónico es `seq`, nunca `ts`.
- **Handlers de mensajes:** `room.message_send` y `room.message_list`. Las validaciones
  mutables (ROOM abierta, membresía/rol, lease/RUN, idempotencia por payload completo,
  reglas, menciones/reply y `seq`) ocurren bajo el mismo lock atómico del store; el lock
  nunca cubre la ejecución del harness. `auditor` y `observer` son read-only; escriben
  participantes activos `orchestrator|member` o `governor`. `room.message_send` no emite
  PULSE por mensaje.
- **Direccionamiento y límites:** `mention_or_reply` exige mención o `reply_to` salvo el
  primer mensaje o un `handoff`; se aplican `max_consecutive`, `max_hops`,
  `max_msgs_per_min`, `max_body_chars` y `max_total`. Las menciones se normalizan a
  identidades activas canónicas (casefold, sin duplicados); el cuerpo se normaliza a una
  línea y se escapa para CORTEX.
- **Mediación determinista:** el mediador efectivo es la identidad activa de
  `room.mediator`; si está vacío o es alias de autoridad (`governor`/`arquitecto`), la
  autoridad es `governor` resuelta por contexto verificado. En `mediated` solo publica el
  mediador efectivo o el gobernador; un `handoff` exige exactamente un destinatario activo
  y no lleva `reply_to`; el destinatario solo puede responder una vez con `reply_to` al
  `seq` del handoff mientras ese handoff sea el último mensaje.
- **Privacidad por membresía:** no existe campo de visibilidad independiente ni dos
  implementaciones de chat. “Privado” o “grupal” se deriva de la cantidad de participantes
  y miembros. La validación ocurre en el handler, nunca en el cliente.
- **Acceso:** el Arquitecto siempre es miembro; Alfred (gobernador/mano derecha) lee todo
  con auditoría; Heimdall accede en solo lectura; un agente no miembro no accede; nunca se
  escriben secretos, tokens ni credenciales en la sala.
- **Modos de conversación:** `conversation_mode: collaborative | mediated`. En
  `collaborative` (default) los participantes pueden dirigirse entre sí, pedir opinión y
  proponer/delegar trabajo acotado sin pasar por Alfred; en `mediated` solo el Arquitecto
  o Alfred convocan turnos. El Arquitecto puede cambiar el modo; Alfred puede sugerir y
  moderar.
- **Iniciativa acotada:** sin bucles infinitos, monopolio de turno ni ruido descontrolado;
  Alfred o el Arquitecto pueden silenciar, moderar o liberar a un participante. La
  autonomía es conversacional, no de autoridad.
- **Encabezado contextual:** cada respuesta de agente en el canal incluye su encabezado
  (`⬡ agente | proyecto | scope`) y `run_id`; el Arquitecto no lleva encabezado.
- **Conversación vs trabajo formal:** consultar/opinar es conversación; delegar trabajo
  formal requiere asignación `requested`, aceptación y lease.
- **Liberación:** “te libero”, “gracias, podés descansar” o equivalente cierra la RUN,
  marca participante `left`, libera lease y conserva la identidad; exige resolver
  asignaciones/leases abiertos.

---

## 8. Canal, adaptador y capacidades

El adaptador entrega mensajes a la instancia y publica respuestas en el mismo canal; no se
exige chat grupal nativo del harness. El handoff actual es un adaptador válido.

| Operación / capacidad | Dirección | Propósito |
|---|---|---|
| convoke(run, identity, session, assignment, scope, mode, channel_ref?) | ArqUX -> adaptador | Entregar contrato/brief y contexto de sala |
| activate(run_id, context_ref) | adaptador -> ArqUX | Confirmar inicio y contexto |
| heartbeat(run_id, lease_until) | adaptador -> ArqUX | Renovar presencia y lease |
| deliver(run_id, message) | ArqUX/canal -> adaptador | Entregar mensaje dirigido a la instancia/miembro |
| publish(run_id, text, header, target?) | adaptador -> canal/ArqUX | Publicar respuesta en el mismo canal con header |
| report(run_id, result, evidence_anchors, handoff?) | adaptador -> ArqUX | Devolver resultado y anclas durables |
| close(run_id, status) | adaptador -> ArqUX | Cerrar/declarar fallo; liberar lease y marcar left |
| capability: channel_read_members | adaptador declara | Permite a Alfred leer toda la membresía/contenido |
| capability: channel_read_audit | adaptador declara | Permite a Heimdall auditar en solo lectura |
| capability: channel_retention | adaptador declara | Política de retención/compresión del harness/canal |

Si el adaptador no puede exponer lectura total/auditoría (por ejemplo un harness sin esa
capacidad), se declara un **modo restringido** y no se promete la garantía. El transcript
nativo de ROOM (`$4 ROOM_MESSAGES`) vive en ArqUX y es la fuente de verdad de la
conversación; `channel_ref` queda para adaptadores de transporte opcionales.

El worker harness-agnóstico (`arqux room-worker`, `src/arqux/room_worker.py`) permite que
cada identidad participe desde su propio proceso/harness usando MCP y el transcript de
ROOM, sin `identity.switch` ni broker. Requiere contexto de actor verificado coincidente
con `--identity`, un RUN preexistente `requested|active` creado por governor/Architect
(nunca crea RUNs), heartbeat/lease, cursor persistente
`.arqux/room-workers/<identity>.<room_id>.cursor`, ejecución del harness CLI por
`stdin` JSON / `stdout` texto sin shell (`shell=False`), timeout y publicación
determinista con `reply_to`/`run_id`.

---

## 9. Seguridad, privacidad y retención

- Toda lectura/escritura de estado de gobernanza pasa por handlers MCP; sin edición
  directa de archivos.
- Identidad autenticada; el actor se resuelve en contexto de sesión.
- El transcript nativo de ROOM vive en `coordination.cortex` del proyecto; el transporte,
  retención y compresión de canales externos viven en el harness/canal cuando se usan.
- Los workers requieren contexto verificado y RUN preexistente; no pueden crearse roles ni
  RUNs por flag; el comando de harness se ejecuta sin shell y con timeout.
- Decisiones, asignaciones, handoffs y evidencia se registran en ArqUX; **ninguna
  decisión o compromiso puede existir solo en el chat**.
- No se guardan secretos/tokens/credenciales en mensajes, anclas ni planes de
  coordinación.
- Alfred lee todo con auditoría; Heimdall solo lectura; la visibilidad por membresía se
  aplica en handlers.
- Las acciones externas, commits, publicaciones o cambios de gobernanza requieren
  autorización explícita del Arquitecto.

---

## 10. Roles y delegación

| Rol | Identidad patrón | Responsabilidad | Límite |
|---|---|---|---|
| Orquestador/gobernador | Alfred | Modera, integra, convoca, asigna, cuida sesión/evidencia | No decide por el Arquitecto; excepción declarada fuera de rol |
| Ejecutor técnico | Jarvis | Código, pruebas, depuración, integración | Sin creación de gobernanza |
| Documentación | Seshat | Documentación, diagramas, presentaciones | Sin mutar gobernanza; puede consultar compañeros en collaborative |
| Investigación | Hypatia | Investigar, verificar fuentes, sintetizar, recomendar | Independiente; reporta incertidumbre; sin mutar gobernanza |
| Auditoría | Heimdall | Revisión independiente, seguridad, CAs | Solo lectura; no ejecuta; no acepta trabajo mutante |
| Roles genéricos | auditor/executor/governor | Capacidades por rol | Según permisos vigentes |

Un dueño explícito por tarea; los compañeros pueden consultarse y proponerse trabajo
acotado en la sala; el trabajo formal requiere solicitud aceptada y queda en ArqUX; el
Arquitecto conserva la decisión final.

---

## 11. Compatibilidad, versionado y hoja de ruta

- `COORDINATION-CORTEX 1.0` es un estándar documental; no modifica SES, timelog, brain ni
  handlers en BLP-016.
- Las extensiones son aditivas y con defaults; las sesiones `solo` actuales quedan
  intactas.
- Implementación por incrementos: **BLP-017** sesiones compartidas y asignaciones;
  **BLP-018** instancias RUN y leases; **BLP-019** adaptadores agnósticos y piloto;
  **BLP-020** UI, observabilidad y endurecimiento; **BLP-021** transcript nativo de ROOM,
  reglas deterministas y worker harness-agnóstico.
- Cualquier desviación del contrato requiere actualización explícita del canon antes de
  tocar código.
- Referencias reales: `src/arqux/session_identity.py`,
  `src/arqux/handlers/session_handoff.py`, `src/arqux/coordination_store.py`,
  `src/arqux/handlers/coordination.py`, `src/arqux/room_worker.py`,
  `src/arqux/timelog_store.py`, `IDENTITY-CORTEX 1.0` y `SKILL-CORTEX 1.1`.

---

## 12. Validación

- `docs/es/especificacion/README.md` y el espejo EN enlazan este canon.
- Contrato de docs y consistencia de docs en verde.
- Diagramas PUML pasan D1–D5.
- `scripts/check_surfaces.py` sin deriva.
- Revisión independiente de Heimdall y CP-01 del Arquitecto antes de `ready`/implementación.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verificado 2026-12-30 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
