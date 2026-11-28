# ArqUX Workspace UI
## ADR-002 — Portal único por workspace en entornos multi-harness

**Versión:** 1.0 · Especificación arquitectónica propuesta para aprobación del Arquitecto  
**Fecha:** 27 de noviembre de 2026  
**Documento rector:** `ArqUX_Workspace_UI_Diseno_v0.3_Especificacion_Maestra.md`  
**Alcance:** ejecución local, personal y concurrente de ArqUX mediante MCP stdio.  
**Estado:** decisión de producto solicitada; mecanismo técnico propuesto, pendiente de pruebas y aprobación de implementación.

> **One Workspace · One Portal · Multiple Harnesses.**
>
> Los agentes y sus procesos cambian. El espacio de gobierno y su interfaz humana permanecen únicos.

---

## 1. Decisión vinculante de diseño

La aplicación ArqUX Workspace UI **DEBE existir como máximo una vez por workspace local**, independientemente del número de harnesses, agentes, identidades, sesiones o procesos MCP stdio conectados al mismo espacio de trabajo.

El servidor HTTP será un componente embebido bajo demanda en uno de los procesos MCP existentes. Ese proceso será su propietario temporal. Los demás procesos seguirán operando mediante stdio y reutilizarán la referencia a la instancia existente. No cargarán el servidor HTTP, las cachés de proyección del portal ni otro motor de presentación. El frontend se ejecutará en el navegador, no en cada harness.

No se introducirá un daemon, servicio HTTP separado, contenedor, proxy inverso, base de datos adicional ni servicio cloud para resolver este requisito. Tampoco se transformará el transporte MCP stdio en MCP remoto o HTTP. Un comando local transitorio de descubrimiento o apertura, si se implementa, no es un servidor residente.

**Unicidad significa cero listeners cuando el portal está desactivado y un máximo de uno cuando está activo.** No significa un único proceso MCP, una única sesión agéntica ni que el propietario HTTP sea la autoridad de gobierno del workspace.

Las expresiones DEBE, NO DEBE y PROHIBIDO son requisitos de aceptación. Las cifras marcadas como objetivos son presupuestos propuestos y deberán medirse. Los nombres de componentes, comandos y estructuras que siguen son contratos de diseño, no afirmaciones de que existen ya en ArqUX 1.0.0.

### 1.1 Prevalencia sobre la especificación maestra v0.3

Este ADR sustituye las alternativas incompatibles con la unicidad del portal, una vez aprobado. Los demás requisitos funcionales, Visual First, accesibilidad, seguridad, integridad y gobierno de v0.3 permanecen vigentes.

| Sección v0.3 | Disposición obligatoria |
|---|---|
| §1, §9.1 y §9.2 | HTTP embebido en **un propietario elegido** entre varios procesos MCP; actualizar la topología. |
| §5, UI-11 (incorporación, configuración y diagnóstico) | Distinguir disponibilidad del portal, estado de conexión y continuidad de otros procesos; el cierre del propietario no implica necesariamente cierre definitivo. |
| §9.3 | Añadir coordinación interproceso y descubrimiento a `ui/lifecycle`. |
| §9.4 | Sustituir el ciclo de vida y eliminar la alternativa de listeners independientes por proceso. La unicidad deja de ser opcional. |
| §9.5–9.9 | Mantener el despacho gobernado, contexto humano explícito y proyección semántica; incorporar generación del propietario, revisiones y coherencia multiproceso. |
| §11 y §12 | Añadir presupuestos, pruebas y gates multiproceso antes de habilitar mutaciones. |
| §13, AC-02 y AC-14 | Interpretar arranque y cierre conforme a elección, revocación y recuperación; sumar AC-SINGLE-01–22. |
| §14 | Reemplazar la estrategia de múltiples listeners por este ADR; conservar los demás riesgos. |

No se modifica físicamente el documento v0.3 en esta entrega: este ADR es un complemento autónomo de precedencia explícita. El equipo deberá incorporar sus referencias al blueprint de implementación y actualizar los documentos afectados al consolidar la siguiente revisión.

## 2. Problema que resuelve

En MCP stdio, cada harness suele iniciar y administrar su propio proceso servidor. Si todos ejecutaran `arqux serve --ui` y cada uno publicara su propia aplicación, aparecerían múltiples listeners, puertos, cachés, sesiones web y eventualmente pestañas redundantes para un mismo conjunto de proyectos.

Eso produce consumo innecesario de memoria, duplicación de trabajo, incoherencias de visualización y una confusión conceptual: el usuario debería gobernar su workspace, no elegir qué harness le presenta una copia del mismo portal.

La elección de propietario elimina la duplicación del servidor de presentación, pero **no resuelve por sí misma la concurrencia del núcleo**. Los distintos procesos MCP tienen RAM, contextos de ejecución y sesiones separados. La consistencia del estado gobernado debe resolverse en la capa que comparten, no en la UI.

## 3. Frontera de unicidad y premisas

La identidad de una instancia corresponde a una raíz canónica de workspace, al mismo usuario del sistema operativo y al mismo entorno de coordinación local (host, namespace de procesos/red y almacenamiento de locks compatible).

- Resolver la raíz real mediante el mecanismo canónico del núcleo, no mediante el directorio actual del harness ni la ruta de un proyecto hijo.
- Normalizar symlinks, rutas relativas y alias; verificar identidad del directorio en el sistema operativo cuando esté disponible. Usar un identificador estable del workspace si el protocolo lo proporciona y validarlo contra la raíz. Dos copias del mismo workspace en directorios distintos no deben colisionar por tener identificadores clonados.
- Mantener el identificador de coordinación opaco; no usar nombres de proyectos, PID, identidad agéntica, puerto o harness como clave de unicidad.
- Mismo workspace real: una instancia. Workspaces independientes: instancias independientes bajo demanda. No crear un portal global multi-workspace sin otro ADR.
- Si una ruta es remota, está en un contenedor con loopback aislado, usa un filesystem con locks no fiables o pertenece a otro usuario, no afirmar una unicidad que no puede comprobarse. El modo embebido no se habilitará en ese entorno si no se verifica coordinación y acceso local seguros. No publicar un listener alternativo de forma silenciosa.

La frontera propuesta es local y personal, consistente con v0.3; no implica coordinación distribuida ni ArqUX Platform.

## 4. Arquitectura de referencia

```mermaid
flowchart TB
    H1[Codex] -->|stdio| M1[MCP A]
    H2[OpenCode] -->|stdio| M2[MCP B]
    H3[Claude Code] -->|stdio| M3[MCP C]
    M1 --> C[Coordinación local por workspace]
    M2 --> C
    M3 --> C
    M1 --> D[Despacho gobernado y estado canónico]
    M2 --> D
    M3 --> D
    C -. propietario exclusivo .-> M1
    subgraph P[Proceso MCP A: propietario en este ejemplo]
      U[HTTP embebido y proyección UI]
    end
    U --> D
    B[Navegador: único portal lógico] <-->|HTTP loopback| U
    D --> S[CORTEX · Journal · Evidencias]
```

Diagrama lógico: el despacho gobernado es un contrato y una implementación compartida por los procesos, **no un cuarto proceso central**. Cada MCP conserva su acceso nativo. Solo el propietario instancia el adaptador HTTP, los servicios de proyección y las cachés de servidor de la UI. El propietario puede ser A, B o C en diferentes momentos.

```text
ANTES:  N MCP + N HTTP + N cachés de portal
AHORA:  N MCP + 0/1 HTTP + 0/1 cachés de portal
```

El navegador puede tener varias pestañas por decisión del usuario, pero ninguna apertura secundaria creará un servidor nuevo. No se promete que diferentes pestañas compartan toda la memoria del navegador: evitar su apertura automática es parte del comportamiento exigido.

### 4.1 Componentes

| Componente propuesto | Responsabilidad |
|---|---|
| `WorkspaceUIManager` | Fachada de activación, estado, participación, descubrimiento y cierre. |
| `WorkspaceKey` | Identidad canónica, validación de entorno y frontera de coordinación. |
| `LocalCoordinator` | Locks interproceso, registro atómico, demanda, participantes y generación. |
| `OwnerRuntime` | Listener, límites de recursos, sesiones web, proyecciones y cierre ordenado. Solo propietario. |
| `PortalDiscovery` | Descubrir y verificar endpoint; no iniciar HTTP cuando otro propietario es válido. |
| `CoreDispatcher` | Contrato compartido MCP/HTTP, validación, identidad, permisos, políticas y ejecución. |
| `WorkspaceRevisionProvider` | Lecturas consistentes, invalidación y revisiones entre procesos. No inventar eventos. |
| `PortalClient` | Recuperación del navegador, visualización de disponibilidad, refresco y preservación del contexto. |

Todos los nombres podrán adaptarse a las convenciones del repositorio, sin cambiar sus responsabilidades. No usar un singleton Python en memoria (`class`, módulo o variable global) como único mecanismo: eso solo garantiza unicidad dentro de un proceso.

## 5. Exclusión interproceso y registro efímero

### 5.1 Mecanismo obligatorio

La propiedad se garantizará mediante un **lock exclusivo del sistema operativo**, asociado al workspace y mantenido por el propietario durante toda la vida del listener. El lock debe liberarse automáticamente al terminar el proceso. La existencia de un archivo, un PID, un timestamp o una respuesta HTTP no demuestra propiedad por sí sola.

Candidato Linux/macOS: `fcntl.flock` sobre un archivo estable en un filesystem local compatible. Windows requiere un adaptador de locking equivalente y sus propias pruebas (por ejemplo, locking de rango con semántica de exclusión verificada). No declarar soporte multiplataforma hasta validar el adaptador correspondiente.

Se requieren dos ámbitos de exclusión separados:

- **Control lock:** sección breve para modificar demanda, registro de participantes y metadatos del propietario. Nunca se mantendrá mientras se espera una operación HTTP o una mutación del núcleo.
- **Owner lock:** exclusión de vida completa del listener. Se adquiere de manera no bloqueante durante elección; no se libera hasta que el listener esté cerrado y las operaciones en curso estén finalizadas o gestionadas con seguridad.

La implementación impedirá que dos threads del mismo proceso compitan por la propiedad. Los locks no se heredan por procesos hijos. No eliminar ni reemplazar archivos de lock durante el funcionamiento: cambiar su inode puede crear dos exclusiones independientes. No robar un lock válido aunque el propietario no responda. Si un proceso queda colgado reteniendo el lock, mostrar indisponibilidad y diagnóstico; la recuperación requerirá que el propietario se cierre o que el usuario lo termine por medios autorizados. No matar procesos automáticamente por PID.

### 5.2 Ubicación y seguridad

Usar un directorio runtime privado del usuario, por ejemplo, `$XDG_RUNTIME_DIR/arqux/ui/<workspace-key>/` en Linux cuando sea válido. Si no existe, usar una alternativa local privada creada y verificada con permisos restrictivos. No utilizar directorios compartidos sin control de acceso. Rechazar symlinks inesperados, propietario incorrecto y permisos inseguros. Verificar permisos equivalentes en cada plataforma.

Ejemplo de estructura efímera (no normativa respecto al nombre exacto):

```text
<runtime>/arqux/ui/<workspace-key>/
  control.lock
  owner.lock
  portal.json
  participants/
    <process-instance-id>.lock
    <process-instance-id>.json
```

Cada participante tiene un identificador aleatorio único por arranque y una prueba de vida basada en lock mantenido mientras participa. El PID sirve únicamente de diagnóstico. Los registros huérfanos se depuran bajo control lock después de demostrar que el participante ya no sostiene su lock. Proteger también los archivos de lock de participantes; no reutilizar sus nombres. En todos los casos la pérdida del registro es un fallo de descubrimiento, no permiso para abrir otro servidor sin adquirir owner lock.

### 5.3 Modelo de estado efímero

Ejemplo ilustrativo de `portal.json`; no contiene información de gobierno ni credenciales de sesión:

```json
{
  "schema_version": 1,
  "workspace_key": "wk-demo-opaque",
  "activation_id": "act-demo-001",
  "requested": true,
  "state": "READY",
  "owner_instance_id": "proc-demo-a",
  "owner_pid": 4201,
  "generation": "gen-demo-002",
  "host": "127.0.0.1",
  "port": 48721,
  "api_version": "1",
  "app_version": "1.0.0-example",
  "updated_at": "2026-11-27T23:00:00Z"
}
```

Escrituras del registro mediante archivo temporal privado y reemplazo atómico bajo control lock; validar esquema, clave de workspace, generación y permisos antes de utilizarlo. Manejar fallos de lectura sin interpretar el registro como estado válido. El formato debe poder evolucionar de manera compatible o rechazar versiones desconocidas.

`activation_id` identifica una apertura lógica; `generation` identifica cada propietario de esa apertura y cambia tras recuperación. No confundir esos identificadores con una revisión CORTEX. El archivo no guarda tokens, secretos HMAC, claves de agentes, aprobaciones, sesiones web ni datos de proyectos. No registrar su contenido en stdout de MCP. La información runtime no es una segunda fuente de verdad y puede reconstruirse después de cerrar todos los procesos.

## 6. Elección, descubrimiento y URL única

### 6.1 Activación bajo demanda

Los procesos MCP compatibles se registran como participantes ligeros al arrancar, sin iniciar HTTP, cargar assets UI ni construir cachés. Debe existir una exclusión explícita para ejecución headless o entornos incompatibles (`--no-ui-participation`, nombre propuesto). Una vez habilitado el modo de participación, un supervisor ligero detectará demanda y pérdida de propietario; puede usar notificación local o polling de bajo coste.

El MCP normal no abrirá navegador ni listener por sí solo. Solo una petición explícita y autorizada del usuario establece `requested=true`. `arqux serve --ui` puede representar esa solicitud; una tool como `ui.open` solo podrá hacerlo bajo consentimiento y controles aprobados. Un `serve` compatible que ya estaba activo podrá asumir propiedad sin reiniciarse. Los procesos antiguos o excluidos no se considerarán candidatos.

### 6.2 Secuencia de elección

```text
al solicitar apertura:
  validar workspace y elegibilidad local
  bajo control lock:
    recuperar registro y depurar participantes muertos
    si no existe activación válida: crear una nueva demanda
    si owner lock está ocupado: no iniciar HTTP
    si owner lock puede adquirirse:
      registrar propietario y nueva generación como STARTING
  liberar control lock
  si soy propietario:
    inicializar runtime mínimo y enlazar socket loopback
    verificar demanda/generación antes de publicar READY
    publicar endpoint atómicamente bajo control lock
    mantener owner lock mientras exista listener
  si no soy propietario:
    esperar READY de manera acotada y verificar el endpoint
  devolver URL pública del portal y estado (sin secretos)
```

Una petición de cierre durante STARTING obliga a abortar y cerrar el listener antes de liberar el owner lock. Si otro proceso ocupa la propiedad, se espera con backoff y jitter; no se crea un puerto alternativo. Si falla el bind, liberar de forma segura y registrar el error, sin bucle infinito de elecciones. La gestión de excepciones debe cubrir cualquier punto entre adquisición del lock y publicación de READY.

### 6.3 Puerto y estabilidad de la dirección

- Primera apertura: el propietario enlaza directamente `127.0.0.1:0` para que el sistema operativo asigne un puerto libre. No buscar puerto libre abriendo y cerrando un socket antes del bind definitivo (carrera TOCTOU).
- Todas las aperturas concurrentes y posteriores de la misma activación devuelven la misma URL base, por ejemplo `http://127.0.0.1:48721/`.
- En un traspaso, el nuevo propietario intentará recuperar exactamente el puerto registrado, después de adquirir owner lock. Configurar y probar las opciones de reutilización necesarias para el reinicio legítimo; no usar `SO_REUSEPORT` ni opciones que permitan dos listeners simultáneos.
- Si el puerto queda ocupado por un tercero o no puede reutilizarse, registrar `PORT_CONFLICT` y detener la recuperación automática de esa activación. Mostrar instrucción para reapertura explícita con nueva URL, revocando la activación anterior. No redirigir automáticamente a un servicio no identificado ni mantener dos endpoints válidos.
- Una activación nueva después de un cierre completo puede utilizar otro puerto. No se promete una URL constante para siempre sin un servicio estable separado.

La verificación del endpoint debe comprobar que corresponde al workspace y a la generación registrada. Una ruta de salud mínima y un desafío local autenticado, o un canal IPC privado equivalente, deberán probar que no se trata de otro servicio que ocupa el mismo puerto. El lock sigue siendo la autoridad exclusiva; un health check nunca permite ignorarlo. No confiar solamente en que una petición a `/health` devuelve 200 o un PID conocido. No exponer datos de proyectos en una ruta de salud sin autenticar.

### 6.4 Descubrimiento y apertura humana

Un agente que pregunta por el portal recibe su estado y URL base (sin credenciales); no obtiene automáticamente una sesión con autoridad del Arquitecto. La apertura del navegador debe corresponder a una acción explícita del humano. Los arranques secundarios no invocarán `webbrowser.open` ni crearán pestañas. El mecanismo de apertura puede intentar reutilizar la URL o ventana existente si la plataforma lo permite; no se garantiza control universal de pestañas.

La prueba de posesión de una sesión humana es independiente del descubrimiento del servicio. Su mecanismo definitivo está sujeto al gate de identidad humana de v0.3. Una opción para la POC es una acción local humana que intercambia un desafío de uso único y corta duración con el propietario mediante IPC privado o canal local autenticado. No pasar secretos por el catálogo MCP, argumentos visibles al modelo, query strings, logs ni registro compartido. La posesión del puerto o pertenecer al mismo usuario de SO no equivale a aprobación humana. El modelo local no protege frente a todo código malicioso que ya se ejecuta con los mismos privilegios del usuario; no afirmar esa garantía.

## 7. Ciclo de vida, traspaso y cierre

```mermaid
stateDiagram-v2
    [*] --> OFF
    OFF --> STARTING: apertura autorizada y lock adquirido
    STARTING --> READY: bind y publicación verificados
    STARTING --> UNAVAILABLE: fallo
    STARTING --> STOPPING: cierre solicitado
    READY --> STOPPING: cierre explícito o salida ordenada
    READY --> RECOVERING: pérdida del propietario
    STOPPING --> OFF: demanda revocada o sin participantes
    STOPPING --> RECOVERING: demanda vigente y otros participantes
    RECOVERING --> STARTING: nuevo propietario adquiere lock
    RECOVERING --> UNAVAILABLE: puerto o entorno incompatible
    RECOVERING --> OFF: ningún participante o demanda revocada
    UNAVAILABLE --> STARTING: recuperación autorizada
    UNAVAILABLE --> OFF: cierre
```

Estos estados pertenecen exclusivamente al lifecycle del portal, no al modelo de estados del protocolo ArqUX. `RECOVERING` puede ser inferido por los participantes a partir de la demanda vigente y la pérdida de propiedad; no presupone que un proceso que murió pueda registrar su propia muerte.

| Evento | Resultado obligatorio |
|---|---|
| Arranca A sin demanda | MCP activo; cero HTTP. |
| El humano solicita abrir desde A | A adquiere lock, publica el portal cuando está listo. |
| B y C arrancan simultáneamente | Ambos detectan A; ninguno inicia HTTP ni abre navegador. |
| B termina | A y C continúan; no cambia el portal. |
| A recibe EOF o SIGTERM | Deja de aceptar trabajo web, cierra listener, gestiona operaciones en curso, revoca sesiones y libera lock; si la demanda continúa, un candidato asume. |
| A muere abruptamente | El SO libera el lock. B o C compiten; exactamente uno adquiere propiedad y recupera puerto. |
| A permanece colgado con lock | No se admite segundo propietario; se comunica indisponibilidad. |
| El humano ordena cerrar el portal | Demanda revocada de forma coordinada; el propietario detiene HTTP y los secundarios no lo reinician. MCP sigue operativo. |
| Termina el último MCP participante | Cero listeners. Puede quedar metadata huérfana si la salida fue abrupta. |
| Arranca un MCP después de que todos terminaron | Depura participantes y activación anterior; por defecto queda OFF hasta una nueva apertura autorizada. |

### 7.1 Transferencia segura

Un traspaso nunca delega la identidad, el contexto ni la clave de ejecución del agente anterior. La autoridad de gobierno no cambia al elegir propietario. El nuevo propietario crea una generación nueva y no reutiliza automáticamente credenciales web ni memoria de peticiones del anterior. Revalida la identidad humana y sus permisos antes de volver a autorizar operaciones. Para la primera versión se exige revocación de sesiones al perder propietario y reautenticación humana; cualquier continuidad transparente de autenticación requiere otro diseño de seguridad y pruebas.

El navegador puede mantener abierta la misma pestaña y recuperar la conexión cuando el mismo puerto esté disponible. Durante la interrupción no se admiten mutaciones. Debe conservar, mientras la pestaña permanezca viva, la entidad focal, las ramas abiertas, los filtros y el viewport; después de reautenticación debe verificar que siguen siendo autorizados y que existen. Si desaparece la entidad seleccionada, explicar la situación y enfocar su ancestro válido más próximo. No enviar datos de gobierno al navegador si la identidad ya no está autorizada. No guardar información sensible ni sesiones persistentes en almacenamiento local.

### 7.2 Cierre ordenado y operaciones inciertas

Primero dejar de admitir nuevas peticiones, después cerrar o drenar operaciones dentro de un plazo acotado, revocar sesiones y cerrar el socket. Liberar el owner lock al final. Si el proceso debe terminar forzosamente, los mecanismos transaccionales del núcleo determinan el resultado real; el nuevo propietario no asume que una operación sin respuesta fue abortada ni que fue completada.

Un timeout de una mutación produce estado de resultado desconocido. Consultar su estado canónico, evidencia y revisión antes de permitir otro intento humano. No reproducir automáticamente solicitudes POST de una generación anterior. Si no existe una reconciliación confiable para una operación, no exponerla como mutación web hasta implementarla.

### 7.3 Límite explícito de disponibilidad

Esta arquitectura garantiza exclusión, no disponibilidad permanente. No existe un proceso independiente que mantenga el portal cuando todos los MCP terminan. Durante la elección puede haber una interrupción breve; no prometer alta disponibilidad ni continuidad de socket, cookies o credenciales. Mantenerlo disponible sin MCP requeriría una decisión de producto diferente, excluida de este ADR.

## 8. Coherencia de datos entre procesos

El portal único no convierte el núcleo multiproceso en un singleton. Los procesos A, B y C pueden cambiar el mismo workspace de forma concurrente. El portal debe ver los cambios confirmados por cualquiera de ellos, aunque no hayan pasado por el propietario HTTP.

### 8.1 Autoridad y concurrencia del núcleo

Todas las operaciones MCP y HTTP atraviesan el dispatcher gobernado común. Deben conservar las validaciones de esquema, rol, identidad, vínculo de sesión, políticas, HMAC cuando corresponda, condiciones de transición e integridad CORTEX. No utilizar un handler directamente desde HTTP saltando el wrapper existente. No adoptar la identidad del agente activo para autorizar al humano ni modificar globalmente el entorno de un proceso para simular una sesión humana.

Los locks de elección **no sustituyen** los locks de escritura del núcleo. Se requiere auditoría de las operaciones sobre los mismos artefactos, de los bloqueos existentes, del orden de adquisición, de la granularidad de transacciones, del journal y de la detección de conflictos. Las escrituras atómicas individuales evitan lecturas parciales de un archivo, pero no impiden por sí solas las actualizaciones perdidas ni garantizan una transacción consistente sobre varios archivos.

Si las garantías multiproceso existentes no resultan suficientes, introducir coordinación de escritura en la capa nativa, común a todos los transportes, con pruebas de carreras, recuperación y control de versión. No solucionar una carrera de MCP mediante un mutex que solo utiliza la UI. Evitar ciclos de dependencia entre locks del lifecycle y locks de datos; nunca conservar el control lock durante despacho, bind prolongado o espera de una mutación.

Una mutación web requiere revalidar su revisión/estado y permisos actuales en la frontera de commit; una confirmación de pantalla no es autorización indefinida. Cuando no pueda garantizarse, bloquear esa operación y explicar la causa. Todas las ampliaciones del núcleo se someterán a ADR y blueprint aprobados.

### 8.2 Refresco e invalidación

1. El propietario lee datos mediante consultas autorizadas y produce snapshots con procedencia, revisión, alcance y fecha.
2. El navegador consulta `/api/v1/changes` mediante polling adaptativo. Presupuesto inicial: cada 3–5 segundos con pestaña visible, más lento o suspendido cuando no esté visible; refresco inmediato al recuperar foco.
3. El proveedor de revisiones comprueba cambios confirmados en todos los ámbitos relevantes del workspace. Puede usar revisiones nativas verificadas y detección de cambios en archivos como señal de invalidación. No dar por hecho que PULSE o journal cubren cada operación.
4. Una invalidación obliga a releer a través de la capa gobernada. No confiar en eventos de filesystem como prueba de que una transacción se completó. Si no existe una lectura agregada consistente, reintentar de forma limitada y declarar la parcialidad.
5. Se calculan diferencias de entidades y relaciones por identificadores estables. El motor gráfico actualiza solo los elementos afectados, sin re-layout global por un mero cambio de estado.

SSE puede sustituir polling del navegador si se demuestra que el propietario recibe cambios fiables desde otros procesos. No requiere que cada MCP abra otro listener. El sistema seguirá funcionando offline. La UI no mantendrá un journal paralelo de autoridad ni interpretará sus propias métricas como hechos canónicos.

Ejemplo: Jarvis completa T-002 desde MCP B; Heimdall consulta evidencia desde MCP C; A sirve el portal. A detecta la revisión del estado y relee los datos autorizados. La tarjeta de tarea cambia de estado, aparece la evidencia si su relación está registrada y se actualizan los contadores verificables. No se atribuye la operación a un harness concreto si el protocolo solo registra identidad o sesión.

## 9. Experiencia visual de continuidad

La elección de propietario es un detalle técnico que no debe dominar la experiencia del usuario. En condiciones normales, el portal presenta exactamente un workspace y sus proyectos. No existe una selección de servidor por harness. La información operacional del propietario se reserva al diagnóstico avanzado.

| Condición | Presentación y comportamiento |
|---|---|
| READY, snapshot vigente | Indicador discreto «Workspace local · Conectado». |
| Actualización en curso | Preservar mapa, foco y selección; mostrar progreso únicamente si la demora es perceptible. |
| Conexión perdida | Mostrar «Reconectando con tu workspace» y hora de última lectura. Deshabilitar mutaciones inmediatamente; no presentar estado anterior como vigente. |
| Nuevo propietario | Recuperar la misma URL si procede; solicitar reautenticación; verificar revisión y permisos; restaurar contexto gráfico. |
| Puerto en conflicto | «Portal no disponible en esta dirección». Explicar cómo consultar la URL válida por canal local; nunca solicitar credenciales a otro servicio. |
| Cierre solicitado | «Portal cerrado. Tus agentes pueden seguir trabajando». No afirmar que agentes específicos siguen activos si no hay evidencia. |

Wireframe conceptual de interrupción:

```text
┌ ArqUX ────────────────── Workspace local · Reconectando ┐
│ Proyectos > ENVX > CYCLE-08 > BLP-024                    │
│                                                        │
│      mapa existente, posición y ramas conservadas       │
│             (última lectura: HH:MM:SS)                 │
│                                                        │
│ El portal se está restableciendo.                       │
│ Las acciones permanecen deshabilitadas.                 │
│ [Reintentar conexión]  [Diagnóstico]                    │
└────────────────────────────────────────────────────────┘
```

El reintento de conexión es consultivo, no ejecuta la última operación del usuario. Usar regiones accesibles para comunicar cambios de disponibilidad sin repetir anuncios continuamente. Conservar las directrices Visual First, Graph-Driven Navigation y Freeplane-inspired de v0.3.

## 10. Contratos operacionales propuestos

| Operación | Comportamiento |
|---|---|
| `arqux serve` | MCP normal; participante ligero elegible, sin listener ni navegador hasta que exista demanda autorizada. |
| `arqux serve --ui` | Solicita o reutiliza la instancia única, sin duplicarla. |
| `arqux serve --no-ui-participation` | No participa en elección ni carga la UI; el MCP sigue operativo. |
| `ui.status` | Estado, URL pública cuando sea válida, versión y diagnóstico permitido. No devuelve credenciales. |
| `ui.open` | Solicita instancia única solo con autorización prevista; devuelve URL pública, no abre pestañas automáticamente por cada llamada. |
| `ui.close` | Cierre global de la activación actual solo con autorización humana; no termina procesos MCP. |
| `arqux ui status/open/close` | Cliente CLI transitorio opcional para intervención humana y bootstrap local; no deja un daemon residente. |

Las tools MCP nuevas, si se aprueban, se incorporarán al registro y a la matriz de permisos; las operaciones de apertura y cierre requieren autorización explícita, no mera posesión de un rol agéntico. El endpoint de salud y el IPC se limitarán al ámbito local. No implementar un HTTP genérico que ejecute cualquier handler. No alterar la superficie existente sin pruebas de compatibilidad, ni enviar mensajes de diagnóstico a stdout fuera de las respuestas válidas del protocolo.

Códigos de error de lifecycle propuestos: `UI_OFF`, `UI_STARTING`, `UI_RECOVERING`, `UI_OWNER_UNRESPONSIVE`, `UI_PORT_CONFLICT`, `UI_COORDINATION_UNAVAILABLE`, `UI_WORKSPACE_MISMATCH`, `UI_VERSION_INCOMPATIBLE`, `UI_AUTH_REQUIRED`. No son códigos nativos ya verificados. El equipo deberá integrarlos con el contrato de errores vigente y distinguirlos de fallos de integridad o transición del núcleo.

## 11. Seguridad y presupuesto de recursos

- Bind exclusivo en loopback IPv4; no exposición LAN ni túnel automático. Validar Host, Origin, protección CSRF, cookies/sesiones, payloads, traversal, límites de peticiones y cabeceras según v0.3. El mero acceso por localhost no autentica al humano.
- Proteger registros, tokens y canales privados; no confiar en PID reutilizado ni metadata manipulada. Ante incompatibilidad de versión o entorno, fallar cerrado; no levantar un portal de emergencia redundante.
- Mantener las dependencias y recursos de UI cargados de forma perezosa únicamente por el propietario. Los participantes no propietarios pueden mantener un registro pequeño y un supervisor liviano. Desactivar completamente la participación en modo headless explícito.
- Limitar hilos, conexiones, colas, cachés y tiempo de ejecución. Probar que el portal no degrada el transporte stdio. Servir assets estáticos empaquetados sin dependencias de red.

### 11.1 Objetivos iniciales de rendimiento (por validar)

| Medida | Objetivo propuesto |
|---|---|
| Listeners HTTP para N participantes | 0 sin demanda; máximo 1 con demanda, incluso durante carreras. |
| Coste incremental de participante no propietario | ≤ 5 MiB de memoria privada incremental por proceso, p95 del fixture; sin caché UI. |
| Supervisor en reposo | Media ≤ 0,5 % de un núcleo por participante, con polling moderado y sin espera activa. |
| Detección y recuperación de propietario | p95 ≤ 10 s desde liberación del lock a READY, con otro participante elegible y puerto disponible; no incluye autorización humana. |
| Refresco de cambios | p95 ≤ 8 s desde commit visible hasta actualización del navegador en primer plano, con volumen de referencia. |
| Impacto sobre operaciones MCP | Degradación p95 ≤ 10 % en fixture de carga representativa frente a la ejecución equivalente sin UI. |

Estos valores no son resultados medidos. Antes de congelarlos, especificar equipo, SO, revisión del core, volumen de datos, calentamiento, frecuencia de consultas y metodología. Medir memoria privada (USS cuando esté disponible; indicar alternativa) y reportar RSS por separado para no contabilizar páginas compartidas de forma engañosa. Medir 1, 3 y 10 participantes con y sin UI; comprobar que la memoria de presentación no crece linealmente con el número de harnesses. La memoria nativa de cada MCP seguirá existiendo. No afirmar reducción concreta hasta disponer de resultados.

## 12. Plan de implementación y gates

| Etapa | Entregable | Condición para avanzar |
|---|---|---|
| S0 — Inventario | Revisar servidor, clave de ejecución, permisos, locks del núcleo, plataformas y rutas de workspace. | ADR aprobado; matriz de capacidades y riesgos. |
| S1 — Coordinador aislado | WorkspaceKey, locks, registros, elección, cierre y limpieza. | Pruebas multiproceso con sockets y procesos sintéticos, sin mutaciones de gobierno. |
| S2 — POC HTTP | Integración `serve`, listener exclusivo, assets, discovery, misma URL y failover. | Unicidad demostrada en carreras, EOF, SIGTERM y terminación abrupta. |
| S3 — Proyección de lectura | Dispatcher autorizado, snapshots, invalidación entre MCP y recuperación visual. | Comparación contra resultados nativos, sin identidad agéntica contaminada. |
| S4 — Autoridad humana | Identidad, sesión, confirmaciones, revocación y autorización diferenciada. | Revisión de amenazas y pruebas de identidad, seguridad y concurrencia aprobadas. |
| S5 — Operaciones gobernadas | Mutaciones seleccionadas, control de revisión, reconciliación de resultados inciertos. | Pruebas de conflicto, integridad, política y trazabilidad. |
| S6 — Integración visual | UI completa v0.3, métricas y diagnóstico. | AC-SINGLE y criterios Visual First aprobados con evidencia. |

Implementar las etapas como blueprints de ArqUX, con criterios de aceptación y evidencia por tarea. No utilizar el workspace productivo en pruebas de terminación o corrupción. No habilitar mutaciones web antes de S4 y S5. El Arquitecto autorizará la transición de POC a implementación de producto.

## 13. Criterios de aceptación vinculantes

Los siguientes criterios complementan la suite de v0.3. Cada prueba tendrá fixture, comandos reproducibles, revisión exacta, resultado esperado, resultado observado y evidencia; los fallos bloquean la entrega de la capacidad correspondiente.

| ID | Prueba | Resultado exigido |
|---|---|---|
| AC-SINGLE-01 | Iniciar tres MCP sin demanda | Ningún listener HTTP ni caché de portal. Stdio válido. |
| AC-SINGLE-02 | Solicitar apertura simultánea desde 2, 3 y 10 procesos | Solo un owner lock y un listener; todos descubren la misma URL. Repetir al menos 100 carreras en fixture. |
| AC-SINGLE-03 | Abrir mediante rutas relativas, symlinks y proyecto hijo | Resolver al mismo workspace y no duplicar portal. |
| AC-SINGLE-04 | Dos workspaces distintos, incluido uno copiado | Dos ámbitos independientes; ninguna fuga de datos o identidad. |
| AC-SINGLE-05 | Arrancar secundarios con portal READY | No cargar stack/cachés HTTP, no abrir navegador automáticamente. |
| AC-SINGLE-06 | Cerrar un MCP no propietario | Portal y demás MCP no se interrumpen. |
| AC-SINGLE-07 | Cerrar propietario por EOF/SIGTERM | Cierre ordenado; nuevo propietario único si hay demanda y candidato; mismo puerto si disponible. |
| AC-SINGLE-08 | Terminar propietario abruptamente | Lock liberado por SO; un solo sucesor; sin corrupción del registro ni solapamiento de listeners. |
| AC-SINGLE-09 | Congelar propietario reteniendo lock | No se roba lock ni crea segundo portal; diagnóstico claro. |
| AC-SINGLE-10 | Puerto ocupado por tercero tras fallo | No autenticar servicio ajeno; no crear puerto alternativo silencioso; conflicto explícito. |
| AC-SINGLE-11 | Eliminar o corromper metadata, PID reutilizado | No inferir propiedad por archivo/PID; exclusión mantenida; fallo seguro o recuperación verificada. |
| AC-SINGLE-12 | Cerrar portal desde usuario con otros MCP activos | Revocar demanda, cerrar listener, mantener stdio; no reinicio espontáneo. |
| AC-SINGLE-13 | Cerrar mientras STARTING | No publicar READY ni reiniciar contra demanda revocada. |
| AC-SINGLE-14 | Terminar todos; arrancar después | Cero servicios residentes; depurar registros; nueva apertura explícita. |
| AC-SINGLE-15 | Escritura confirmada desde MCP secundario | Snapshot y mapa reflejan estado autorizado dentro del presupuesto; posición visual preservada. |
| AC-SINGLE-16 | Mutaciones concurrentes incompatibles MCP/HTTP y MCP/MCP | No pérdida de actualización ni bypass; conflicto o serialización demostrada. |
| AC-SINGLE-17 | Cambiar rol/identidad activa del propietario | No altera autoridad humana ni sesión de otros agentes. |
| AC-SINGLE-18 | Fallo durante una mutación HTTP | No reenvío automático; resultado reconciliado o marcado desconocido. |
| AC-SINGLE-19 | Traspaso con navegador abierto | Reconexión segura en mismo puerto si disponible; reautenticación, revisión y restauración de contexto permitido. |
| AC-SINGLE-20 | Intentos de manipular registry, Host, Origin y sesiones | Rechazo, sin duplicación ni fuga de credenciales; rutas privadas protegidas. |
| AC-SINGLE-21 | Incompatibilidad de versión, locks o namespace | Fallar cerrado, informar limitación; no iniciar segundo listener. |
| AC-SINGLE-22 | Benchmark y regresión de core | Cumplir presupuestos aprobados; assets offline, sin servidor adicional, sin ruido stdout ni regresión MCP. |

Para AC-SINGLE-02 y 08, instrumentar el intervalo completo desde arranque hasta cierre; no basta con observar un solo puerto al final. Usar un registro de prueba independiente y un observador de sockets/procesos, contrastando intervalos de propiedad con apertura y cierre de listeners. Probar errores inyectados entre lock, bind, publicación y liberación; comprobar también que los locks no permanecen retenidos por hijos.

## 14. Alternativas evaluadas y decisión

| Alternativa | Decisión |
|---|---|
| Un listener por MCP | Rechazada: contradice unicidad y ligereza. |
| Singleton en memoria Python | Rechazada como solución interproceso; puede complementar la protección dentro de un proceso. |
| Puerto fijo como único mecanismo | Rechazada: no identifica workspace ni propietario y no coordina cierre, demanda o recuperación. |
| Archivo PID y timeout sin lock del SO | Rechazada: registros obsoletos, PID reutilizado y riesgo de doble propietario. |
| Daemon local independiente | No adoptado: podría mantener disponibilidad sin MCP, pero añade proceso residente y modifica la restricción solicitada. |
| MCP central remoto/HTTP | Fuera de alcance: sustituye el transporte stdio o exige un servicio adicional. |
| HTTP embebido + lock interproceso + elección dinámica | Solución seleccionada como diseño, pendiente de POC y validación. |

## 15. Evidencias, referencias y decisiones abiertas

**Fuentes de diseño:** especificación maestra v0.3, especialmente §§9.1–9.9, 10, 11, 12–14; [ARCHITECTURE.md](https://github.com/FidelErnesto03/arqux/blob/master/ARCHITECTURE.md); [server.py](https://github.com/FidelErnesto03/arqux/blob/master/src/arqux/server.py); [permissions.py](https://github.com/FidelErnesto03/arqux/blob/master/src/arqux/permissions.py). La revisión previa del servidor constató registro canónico, wrapper de permisos, clave de ejecución por transporte y loop asyncio para stdio. Se debe congelar la revisión exacta del código al iniciar S0.

**Decisiones establecidas a partir de la petición:** una instancia HTTP por workspace local; no otro servidor residente; activación bajo demanda; elección y recuperación entre procesos compatibles; portal independiente de la identidad agéntica; sin fallback redundante.

**Decisiones de diseño adoptadas en este ADR para validación:** lock del SO como autoridad; control lock separado; runtime privado; identificación canónica; misma URL dentro de una activación siempre que sea posible; reautenticación al cambiar propietario; cierre global que revoca demanda; reset de demanda al terminar todos los participantes; supervisor ligero en MCP elegibles; objetivos de rendimiento propuestos.

**Bloqueantes todavía abiertos:** comprobar locking y transacciones reales del núcleo entre procesos; diseñar y validar principal humano y bootstrap seguro; evaluar compatibilidad de contexto/clave de ejecución y del servidor HTTP con threads y asyncio; verificar soporte de locks en las plataformas objetivo y rebind de puertos. No se ha ejecutado la POC ni se han medido memoria o tiempos de recuperación. No se ha auditado exhaustivamente la implementación del core ni se ha modificado ningún repositorio.

---

## 16. Declaración normativa final

**ArqUX Workspace UI representa al workspace, no al proceso que la sirve.** El propietario HTTP es temporal y sustituible; el workspace, el criterio del Arquitecto y el gobierno permanecen. Ningún cambio de harness, identidad o sesión debe generar una segunda publicación del mismo portal.

Una implementación que abra varios listeners HTTP para el mismo ámbito de unicidad queda rechazada, aunque funcione individualmente. Una implementación que mantenga un solo listener pero debilite la autoridad humana, la integridad de CORTEX, la consistencia multiproceso o la independencia del protocolo también queda rechazada.

**One Workspace · One Portal · Multiple Harnesses.**
