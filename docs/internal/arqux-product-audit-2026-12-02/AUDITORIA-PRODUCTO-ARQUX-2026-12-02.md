# ArqUX — Auditoría de producto y visión de experiencia dual

**Documento descriptivo · Confidencial · 2026-12-02**

**Auditor:** Alfred, agente steward de ArqUX · **Para:** el Arquitecto · **Método:** auditoría de solo lectura sobre el código fuente, la suite de pruebas, la documentación, el portal vivo y la evidencia de los 24 proyectos gobernados.

> **Cómo leer este documento.** Cada afirmación relevante lleva una marca: **[Evidencia]** cuando se sostiene en código, pruebas, artefactos o lecturas del portal; **[Inferencia]** cuando es una conclusión razonada a partir de la evidencia; **[Oportunidad]** cuando es una línea de evolución posible, no una capacidad ya entregada. Las cifras corresponden al corte del 2026-12-02. El árbol de trabajo tenía cambios sin commitear: cuando se habla de pruebas se distingue entre el resultado del árbol actual y el de HEAD.

---

## Resumen ejecutivo

ArqUX es una **capa de gobernanza para el trabajo conjunto entre personas y agentes de IA**. No es un modelo, no es un framework de agentes y no es un dashboard: es la capa que convierte el trabajo en estado gobernado —ciclos, blueprints, tareas, criterios, memoria, evidencia, identidad y tiempo— para que el trabajo pueda planificarse, ejecutarse, auditarse y aprenderse. **[Evidencia]** La tesis está declarada en el README y se sostiene en la arquitectura: “El modelo razona; ArqUX gobierna”.

El problema que ataca es concreto: los agentes olvidan, improvisan y nadie puede probar qué sabían cuando actuaron. La memoria agéntica habitual es estadística: recall probabilístico, sin integridad y sin rastro. ArqUX mueve la gobernanza a la capa de almacenamiento y proceso —no al prompt— y hace que el estado viva en archivos `.cortex` validados, con evidencia consultable e identidades con límites. **[Evidencia]** README, `ARCHITECTURE.md`, `EVIDENCE.md`.

La experiencia tiene **dos caras** que comparten el mismo núcleo:

- **Cara humana:** un workbench local de solo lectura que permite ver el estado real, investigar por qué algo está bloqueado, leer contratos, comparar proyectos y decidir con procedencia y frescura explícitas. No muta: leer no cambia el gobierno. **[Evidencia]** `serve_ui.py`, workbench V6, auditorías UX.
- **Cara agéntica:** un protocolo de trabajo que arranca por tiers, descubre handlers, lee el brain antes de actuar, abre una sesión ligada a una execution, registra tiempo y evidencia, y cierra con un resumen portable. El agente no improvisa la memoria: la escribe y la lee por handlers. **[Evidencia]** `AGENTS.md`, `protocol.skill.md`, `session_identity.py`, `timelog_capture.py`.

La escala observada es real y verificable: **24 proyectos gobernados**, **72 ciclos**, **688 blueprints**, **502 tareas**, **4.506 eventos PULSE**, **734 lecciones** y **134 vínculos de agente** en los brains de los proyectos. **[Evidencia]** Agregación de `collect_project` sobre los 24 proyectos, 2026-12-02. La suite del producto reúne **3.404 pruebas verdes** en el árbol actual, con **41 fallos preexistentes** atribuibles a cambios no commiteados y **2 skips**; los mismos archivos pasan al ejecutarse sobre HEAD. **[Evidencia]** `pytest -q` y verificación en worktree HEAD.

Las virtudes que sostienen el producto son: memoria determinista, evidencia append-only, identidad y permisos por rol, ciclo de vida completo, timelog nativo, portal de paridad con el MCP, aprendizaje institucional y una disciplina explícita de “fallar cerrado” ante corrupción o ambigüedad. **[Evidencia]** `core/state`, `permissions.py`, `security.py`, `journal.py`, `evidence_export.py`, `indicators.py`.

Los límites también son parte de la verdad: la validación humana de accesibilidad sigue pendiente; hay deuda de consolidación en el árbol de trabajo; algunos ciclos y BLPs están bloqueados o inconsistentes; y el producto aún no ha sido validado con usuarios externos ni con métricas de negocio independientes. **[Evidencia]** Auditoría UX independiente 2026-11-30, BLP-001 AC-08/AC-11, 41 pruebas del WIP, 6 ciclos marcados inconsistentes.

La oportunidad es clara: ArqUX ya demostró que puede gobernar trabajo real en varios dominios y durante varios ciclos. Lo que falta para convertirlo en un producto comunicable y adoptable no es inventar más mecanismos, sino **consolidar la release, cerrar la validación humana y empaquetar la experiencia de adopción**. **[Oportunidad]**

---

## 1. El problema que ArqUX resuelve

### 1.1 La memoria del agente no es gobernable por sí sola

Los agentes de IA son buenos razonando sobre el contexto que tienen delante y malos conservando la verdad de lo que hicieron. La memoria basada en embeddings o en el historial de una conversación es útil para recuperar, pero no es un registro: no garantiza integridad, no distingue lo que se dijo de lo que se hizo y no deja una cadena de custodia. Cuando dos agentes colaboran, o cuando una persona retoma el trabajo semanas después, la pregunta “¿qué sabíamos y qué probamos?” queda sin una respuesta verificable. **[Evidencia]** README, “El problema”; `EVIDENCE.md`, “Qué NO es evidencia”.

### 1.2 La gobernanza en el prompt es frágil

Poner reglas en el prompt funciona hasta que el contexto cambia, el modelo se distrae o una instrucción compite con otra. ArqUX elige el otro camino: las reglas viven en contratos de identidad, en handlers con permisos, en compuertas de calidad y en archivos validados. El prompt sigue siendo importante para la conducta, pero la **autoridad** no depende de que el modelo recuerde obedecer. **[Evidencia]** `AGENTS.md`, `permissions.py`, `protocol.skill.md`, `blueprint` gates.

### 1.3 El trabajo multiagente necesita identidad y execution

Dos ejecuciones del mismo agente en el mismo proyecto no son la misma sesión. Si se confunden, una ejecución puede cerrar la sesión de otra, atribuir trabajo a la identidad equivocada o registrar tiempo en la sesión ajena. ArqUX separa **quién actúa** (identidad) de **qué ejecución posee la sesión** (execution key), y hace que la sesión pertenezca a la execution. **[Evidencia]** `execution.py`, `session_identity.py`, issue y fix de `identity.switch` 2026-12-01, `session.context.set`.

### 1.4 La evidencia debe ser una construcción, no una promesa

En ArqUX la evidencia no es un log de terminal ni una captura: es un evento persistido, con identidad, tiempo, artefacto y resultado. El brain es estado mutable; la evidencia es el rastro append-only. Esa distinción es la que permite auditar sin confundir “lo que el agente dijo” con “lo que el sistema registró”. **[Evidencia]** `EVIDENCE.md`, `timelog_capture.py`, `pulse.py`, `evidence_export.py`.

### 1.5 La experiencia humana no puede ser un tablero más

Una persona que gobierna agentes no necesita otra pantalla de métricas: necesita responder **qué está ocurriendo, en qué ámbito, por qué importa, qué puedo comprobar y qué puedo hacer después**. La auditoría UX independiente lo formuló con precisión: el portal debe ser un instrumento de investigación operacional, no un inventario navegable. **[Evidencia]** `ArqUX_Informe_Auditoria_Humana_UX_C1B_V5.md`, §2.

---

## 2. Qué es ArqUX (y qué no es)

### 2.1 Definición

**ArqUX es una capa de gobernanza que se coloca debajo del stack de agentes y convierte el trabajo en estado gobernado.** Coordina personas y agentes alrededor de políticas y conocimiento compartidos, con memoria determinista, evidencia verificable, identidades con límites y un ciclo de vida que va del proyecto al criterio de aceptación. **[Evidencia]** README; `ARCHITECTURE.md`.

Tres ideas sostienen el diseño: **[Evidencia]** README, “Tres ideas”:

1. **El archivo es el protocolo.** `AGENTS.md` y `.arqux/` son el contrato; no hay estado oculto en una sesión de chat.
2. **El trabajo se piensa antes de ejecutarse.** Ciclo → manifiesto → blueprint → tarea → criterio verificable.
3. **La lectura no muta.** CLI y MCP operan sobre el mismo registro con permisos; el portal agrega una frontera de solo lectura.

### 2.2 Qué es y qué no es

| ArqUX **es** | ArqUX **no es** |
|---|---|
| La capa de gobernanza que hace gobernable tu stack | Una plataforma más que reemplaza tu stack |
| Memoria determinista en `.cortex` validados por CODEC-CORTEX | Un caché de prompts ni un personality pack |
| Ciclo completo: workspace → proyecto → ciclo → blueprint → tarea → AC | No reemplaza al modelo: conserva estado y evidencia |
| Evidencia sellada, consultable y exportable | Un servicio en la nube ni telemetría por defecto |
| Un portal local de solo lectura sobre el mismo registro de handlers que el MCP | Una skin de interfaz |

**[Evidencia]** README, “Qué es y qué no es”. La tabla es una síntesis fiel; las fronteras se verifican en `pyproject.toml`, `serve_ui.py` y `ARCHITECTURE.md`.

### 2.3 El producto en contexto

![Contexto de producto: personas, agentes, workspace, proyectos, portal y códec](diagrams/01-context.svg)

El workspace es un **contenedor** gobernado; los proyectos son las unidades de trabajo. El workspace aloja la gobernanza compartida —meta-brain, identidades, skills— y nunca se trata como un proyecto. Cada proyecto tiene su propio `brain.cortex`, sus ciclos, su timelog y sus issues. **[Evidencia]** README, “Workspace y proyecto: dos niveles, no uno”; `indicators.collect_workspace`.

---

## 3. Modelo de gobierno: los objetos que hacen gobernable el trabajo

### 3.1 Workspace y proyecto

El **workspace** es el límite de gobernanza: contiene el meta-brain, los contratos de identidad y las skills compartidas. Un **proyecto** es una raíz gobernada con `.arqux/brain.cortex`; puede estar anidado dentro de otro proyecto (por ejemplo, `Manhattan/BEX` o `EXPERTA/subproyectos/Prestadores_Conectados`), pero conserva su propio cerebro, su ciclo activo y su evidencia. **[Evidencia]** `core/state/_project.py`, `project.init`, snapshot de 24 proyectos.

Un detalle importante que el producto ya corrigió: un directorio con `.arqux/` pero sin `brain.cortex` no es un proyecto. Antes se lo trataba como tal y heredaba los datos del padre; ahora la gobernanza exige el brain propio. **[Evidencia]** issue `2026-12-02-collect-workspace-trata-arqux-sin-brain-cortex-c`, fix en `indicators.py`.

### 3.2 Ciclo, blueprint, tarea y criterio

El trabajo se organiza en una jerarquía explícita:

- **Ciclo:** una unidad de tiempo y objetivo con manifiesto, compuertas y estado de cierre.
- **Blueprint (BLP):** un contrato de 18 secciones que describe problema, objetivo, precondiciones, alcance, reglas, diseño, contratos, criterios de aceptación, validaciones, tareas, riesgos, regla de bloqueo, salida esperada y contrato de calidad.
- **Tarea:** una unidad ejecutable con objetivo, pasos, criterios, evidencia y estado.
- **Criterio de aceptación (AC):** la condición verificable que permite declarar que una tarea o un BLP está terminado.
- **Compuerta:** una condición de calidad que debe estar satisfecha antes de avanzar (por ejemplo, `has_clear_objective`, `has_acceptance_criteria`, `has_learning_recorded`).
- **Evidencia:** el registro de lo que ocurrió, no el plan de lo que se quiso hacer.

**[Evidencia]** `blueprint` handlers, `BLP_TEMPLATE.md`, `cycle.synthesize`, `indicators.blueprint`; el BLP-001 de CYCLE-19 muestra el contrato completo y sus compuertas 7/7.

### 3.3 El ciclo de vida, en una imagen

![Ciclo de vida del trabajo gobernado](diagrams/03-governance-lifecycle.svg)

El ciclo no es una metáfora: los handlers imponen transiciones. Un BLP no pasa a `ready` si sus compuertas no están satisfechas; una tarea no se completa sin su evidencia; un ciclo no se cierra sin manifiesto y sello. **[Evidencia]** `blueprint.ready`, `blueprint.claim`, `blueprint.complete`, `cycle.close`, `seal.cortex`.

### 3.4 Brain, CORTEX y HCORTEX

El **brain** es la memoria de trabajo del proyecto: foco, objetivos, conocimiento, riesgos, lecciones, sesiones, loops y contexto activo. Se escribe en **CORTEX**, un formato de sigilos y secciones validado por CODEC-CORTEX; se lee también en **HCORTEX**, una proyección humana del mismo contenido. La misma verdad, dos canales: máquina y persona. **[Evidencia]** `cortex.read`, `cortex.render`, `cortex.skill.md`, `EVIDENCE.md`.

El brain **no es evidencia**. Es estado mutable: puede cambiar, se corrige, se compacta. La evidencia vive en el timelog y en el PULSE append-only. Esta separación es una de las decisiones de producto más importantes porque evita que “lo que el agente recuerda” se confunda con “lo que el sistema puede probar”. **[Evidencia]** `EVIDENCE.md`, “Qué NO es evidencia”.

### 3.5 Sesión, execution y timelog

![Sesión, execution y timelog nativo](diagrams/04-session-timelog.svg)

Una sesión (`SESxxx`) pertenece a una execution. El contexto se abre con `session.context.set`; la execution es la clave que distingue dos ejecuciones del mismo agente. El timelog es nativo: un archivo por sesión, con intervalos UTC, sin temporizadores ni reloj del cliente. Si hay un bloque abierto, el total es `null`, no cero. **[Evidencia]** `session_identity.py`, `timelog_capture.py`, `timelog_query`, `EVIDENCE.md`.

### 3.6 Identidad, roles y handoffs

Hay tres roles: **GOVERNOR** (gobierno pleno), **EXECUTOR** (ejecuta salvo init/cancel) y **AUDITOR** (solo lectura). Los contratos de identidad viven en `.arqux/identities/*.cortex`; el handoff deja un `HND:<target>` en el brain para que el receptor encuentre el contexto. La identidad describe quién actúa; la execution describe qué ejecución posee la sesión. **[Evidencia]** `permissions.py`, `identity.switch`, `session.handoff`, `protocol.skill.md`.

![Identidad, roles y colaboración](diagrams/07-identity-roles.svg)

### 3.7 Skills, loops e issues

- **Skills:** procedimientos reutilizables que un agente puede cargar para una tarea (por ejemplo, protocolo, CORTEX, aprendizaje, diagramas). Tienen procedencia y pueden evolucionar.
- **Loops:** ciclos de trabajo autónomos declarados en el brain, con fases, recurrencia, checkpoint y watchdog. El dispatcher los surface en puntos de entrada gobernados.
- **Issues:** incidencias trazables con severidad, estado, contexto y lección; pueden corregirse, verificarse, cancelarse o marcarse como duplicadas.

**[Evidencia]** `skill.*`, `loop.*`, `issue.*`, `protocol.skill.md`, `arqux-issues.skill.md`.

---

## 4. Arquitectura y superficie del producto

### 4.1 Contenedores y fronteras

![Contenedores y fronteras de ArqUX](diagrams/02-containers.svg)

La arquitectura separa con claridad:

- **Interfaces:** CLI (click), MCP stdio y portal HTTP local.
- **Gobierno:** registro de handlers, permisos, policy engine e indicadores.
- **Estado y memoria:** CODEC-CORTEX, escritura transaccional, memoria institucional.
- **Confianza:** HMAC, journal, evidencia, sellos y firmas.
- **Filesystem:** `.arqux/` como fuente de verdad.

**[Evidencia]** `ARCHITECTURE.md`, `pyproject.toml`, `serve_ui.py`, `server.py`, `cli.py`.

### 4.2 El registro de handlers

El `REGISTRY` es la fuente canónica de capacidades: un nombre, un esquema JSON, una función y una descripción. En el corte actual hay **123 handlers en 19 módulos**, con tiers de descubrimiento:

| Tier | Handlers | Para qué sirve |
|---|---:|---|
| NANO | 14 | Descubrimiento mínimo y operaciones de arranque. |
| LITE | 39 | Trabajo gobernado cotidiano sin todo el arsenal. |
| FULL | 123 | Superficie completa: cortex, blueprint, session, loop, task, cycle, protocol, project, timelog, issue, identity, evidence, workspace, context, handler, sync, setup, skill, indicators. |

**[Evidencia]** `handler.list(tier=NANO|LITE|FULL)`, 2026-12-02. El README declara 121; el registro vivo manda y la documentación se está reconciliando. **[Evidencia]** drift de docs 123 vs 121 en la suite.

Familias representativas:

| Familia | Qué habilita |
|---|---|
| `cortex.*` | Leer, escribir, validar, migrar, renderizar, buscar y hacer GC de `.cortex`. |
| `blueprint.*` | Crear, sintetizar, madurar, reclamar, ejecutar, verificar AC, completar, cancelar y re-delegar BLPs. |
| `cycle.*` | Abrir, cerrar, reabrir, listar y sintetizar manifiestos de ciclo. |
| `task.*` | Crear, reclamar, completar, fallar, actualizar y ejecutar tareas gobernadas. |
| `session.*` / `timelog.*` | Contexto, bootstrap, handoff, cierre, resume, estado y consulta temporal. |
| `identity.*` | Obtener, cambiar, registrar lecciones y elevar contratos. |
| `skill.*` / `loop.*` | Ciclo de vida de skills y loops autónomos. |
| `issue.*` / `evidence.*` | Incidencias y evidencia consultable. |
| `indicators.*` | La misma computación que usa el portal para workspace, proyecto, ciclo, BLP y tarea. |

### 4.3 Permisos, política y seguridad

Los handlers mutantes están separados de los de lectura; el rol AUDITOR no puede mutar. La autenticación HMAC liga identidad, handler, timestamp y payload; la integridad SHA-256 detecta tampering; el journal ordena deltas con bloqueo optimista; el export de evidencia tiene un gate de privacidad que bloquea campos `private` salvo decisión explícita. **[Evidencia]** `permissions.py`, `security.py`, `signing.py`, `journal.py`, `evidence_export.py`, `THREAT_MODEL.md`.

### 4.4 Estado transaccional y fail-closed

La escritura de `.cortex` no es “abrir y escribir”: es parseo estricto, mutación, verificación, escritura atómica y rollback si algo no cuadra. Si CODEC-CORTEX falta, la escritura aborta; no se degrada a un parser laxo. Esta frontera es la que evita la corrupción silenciosa y la que hace que el brain sea confiable como estado. **[Evidencia]** `core/state/_crud.py`, `cortex/atomic.py`, issue y fix de `silent_corruption`; `ARCHITECTURE.md` §2.6.

### 4.5 Memoria institucional y aprendizaje

![Memoria y aprendizaje institucional](diagrams/06-memory-learning.svg)

El motor de aprendizaje tiene tres elevaciones: **SES → LNG → KNW** (experiencia → lección → conocimiento) y una destilación procedural hacia **SKILL**. Las lecciones conductuales pueden elevarse a contratos de identidad; las contextuales viven en el brain del proyecto. La evidencia es la materia prima; el aprendizaje es la destilación. **[Evidencia]** `memory/`, `cortex.learn`, `cortex.learn.elevate`, `identity.elevate`, `learning.skill.md`.

### 4.6 Tamaño y madurez del código

| Dimensión | Valor |
|---|---:|
| Archivos Python en `src/arqux` | 211 |
| Líneas Python en `src/arqux` | 57.957 |
| Archivos de prueba | 232 |
| Líneas de prueba | 45.492 |
| Documentos Markdown | 154 |
| Skills empaquetadas | 8 |
| Contratos de identidad | 7 |
| Plantillas | 11 |
| Handlers | 123 |
| Pruebas verdes (árbol actual) | 3.404 |
| Pruebas fallidas (WIP no commiteado) | 41 |
| Skips | 2 |

**[Evidencia]** Conteos de filesystem y `pytest -q`, 2026-12-02. La cobertura declarada en el README es 74%; no se re-midió en esta auditoría. **[Evidencia]** README badge.

---

## 5. La cara humana: el workbench y la ergonomía de la confianza

### 5.1 Qué problema resuelve la cara humana

El portal no existe para “ver datos”: existe para que una persona pueda **investigar y decidir**. La auditoría UX independiente lo dijo mejor que cualquier folleto: la prioridad es que el humano pueda investigar con confianza; no agregar más indicadores ni decoración hasta garantizar identidad, alcance, frescura y navegabilidad. **[Evidencia]** `ArqUX_Informe_Auditoria_Humana_UX_C1B_V5.md`, dictamen ejecutivo.

### 5.2 Las cinco preguntas de toda entrada

La experiencia humana se organiza alrededor de cinco preguntas: **¿qué está ocurriendo?, ¿en qué ámbito?, ¿por qué debería importarme?, ¿qué puedo comprobar?, ¿qué puedo hacer a continuación?** Esa es la gramática del workbench: panorama, atención, proyecto, ciclo, BLP, tarea, evidencia, conocimiento, sesiones, incidencias, comparación y fuentes. **[Evidencia]** `ANALISIS-USUARIO-C1B.md`, §2; `IMPLEMENTACION-V5.md`.

![Flujo de datos del portal humano](diagrams/08-portal-dataflow.svg)

### 5.3 Qué puede hacer una persona

| Vista | Qué resuelve |
|---|---|
| **Inicio** | Estado ahora: salud, BLPs bloqueados, señales HUMAN, deriva, ciclos abiertos, eventos y frescura. |
| **Mi intervención** | Bloqueos reportados, causas disponibles, cobertura y acción siguiente; ocultar es local y no altera la métrica reportada. |
| **Proyectos** | Inventario y comparación; proyectos anidados con su padre; carga perezosa del detalle por ámbito. |
| **Ciclo** | Manifiesto, compuertas, BLPs y tareas; veredicto de cierre y sello. |
| **BLP** | Contrato completo, compuertas, tareas §14, AC §12, evidencia de cierre y eventos PULSE que lo mencionan. |
| **Tarea** | Orden de trabajo: objetivo, pasos, AC, evidencia, identidad y estado. |
| **Trazabilidad** | Eventos, actor, referencia, ciclo, sesión, payload legible y evidencia verificable. |
| **Conocimiento** | Lecciones LNG, conocimiento KNW, skills y loops con campos semánticos. |
| **Agentes** | Identidades y sesiones; actividad y tiempo registrado. |
| **Incidencias** | Listado y cuerpo por proyecto, con severidad y estado. |
| **Comparar** | Magnitudes reportadas, sin ranking de productividad ni normalización inventada. |
| **Ajustes** | Preferencias locales (tema, densidad), sin mutar gobernanza. |

**[Evidencia]** workbench V6 (`src/v5/app.mjs`, `blueprint-detail.mjs`, `brain-view.mjs`), `IMPLEMENTACION-V5.md` §8–§10, `ANALISIS-USUARIO-C1B.md`.

La navegación tiene **siete raíces estables** —Inicio, Mi intervención, Agentes, Conocimiento, Trazabilidad, Gobierno, Fuentes y confianza— más Proyectos destacados, Favoritos y Ajustes. `Proyectos` no es una página: es una vista dentro de Inicio, porque “Inicio es único”. `Comparar proyectos` e `Incidencias` son entidades que se alcanzan desde Inicio y Trazabilidad, no destinos del menú. Cada tipo de entidad tiene sus pestañas: proyecto, ciclo, BLP, tarea, identidad y skill usan **Resumen · Contenido · Relaciones**; un evento usa **Resumen · Relaciones**; un archivo de corpus solo **Contenido**. **[Evidencia]** `app.mjs` (navegación y `tabsFor`), `IMPLEMENTACION-V5.md` H-001.

### 5.4 Confianza en los datos: la virtud central

La experiencia humana de ArqUX se diferencia por cómo trata la incertidumbre:

- **Fuente, frescura y cobertura visibles.** El badge de frescura distingue “Vivo · hace N min”, “Conectando…”, “Lectura no disponible” y “Sin token · lectura congelada”. **[Evidencia]** `IMPLEMENTACION-V5.md`, H-003.
- **Error ≠ vacío.** Un 401/403/404 no se convierte en “sin registros”; la UI declara la ausencia solo cuando la fuente la confirma. **[Evidencia]** auditoría UX F06/F08; fixes V6.
- **Lectura no muta.** El portal solo hace GET autenticados sobre una allowlist de 37 handlers de lectura; las mutaciones viven en CLI/MCP. **[Evidencia]** `serve_ui.py`, READ_ALLOWLIST, ADR-002.
- **Entrada sin fricción.** `arqux ui`, `arqux://portal` y el enlace de escritorio abren el workbench; una cookie ambiental `SameSite=Strict` reautentica sin token visible, y el estado personal (pestañas, favoritos, comparación, preferencias) persiste por workspace en `.arqux/portal-state.json` a través de la única superficie de escritura del portal. **[Evidencia]** `serve_ui.py` (sesión ambiental y `/api/portal-state`), `portal_link.py`, `test_portal_state_round_trip`.
- **El portal está disponible cuando el agente corre.** Autostart, lock de propietario, gracia de 15 s y supervivencia a la salida del cliente. **[Evidencia]** `serve_ui.py`, `tests/test_serve_ui_clients.py`.
- **Identidad canónica.** La UI evita mezclar IDs homónimos y exige que la lectura devuelva la misma identidad que el listado; el reciente fix de `blueprint.read` y del pseudo-proyecto `.arqux` es evidencia de ese endurecimiento. **[Evidencia]** issues 2026-12-02, tests de regresión, verificación 227/227.

### 5.5 Ergonomía y accesibilidad

El workbench evolucionó de un inventario a un instrumento de investigación:

- Tipografía y jerarquía: body 18 px, small 16, tiny 14.5; jerarquía `proyecto → ciclo → blueprint → tarea → evidencia`. **[Evidencia]** `IMPLEMENTACION-V5.md`, BLP-004.
- Navegación con pestañas, historial, búsqueda con alcance, inspector, favoritos y modo concentración. **[Evidencia]** `app.mjs`.
- Teclado y foco: `Ctrl+K`, `Alt+←/→`, `role=tab`, `aria-selected`, `aria-live`, foco visible, skip-link, diálogos con Escape. **[Evidencia]** E2E `browser-v6-audit.py`, T3.2.
- Gráficos: adapter D3 modular con estados `ready/empty/partial/error`, tabla alternativa accesible, tooltip por foco y puntero, zoom con re-render. **[Evidencia]** `charts.mjs`, `IMPLEMENTACION-V5.md` §8.
- Responsive: 390×844 y 1440×900 sin desborde horizontal global; capturas en `EVIDENCIA-CYCLE19`. **[Evidencia]** auditoría UX y E2E.
- Brain View curada: secciones, sigilos, filtros, búsqueda, textos largos y TOC; HCORTEX y CORTEX crudo como modos opcionales. **[Evidencia]** `brain-view.mjs`, 449 entradas / 145 visibles en ~0.23 s.
- **Contraste y color:** 33 pares de tokens pasan ≥4.5:1 en claro y oscuro; el estado nunca depende solo del color (glifo + `aria-label`). **[Evidencia]** `A11Y-CONTRAST.md`.
- **Redacción de datos sensibles:** los payloads crudos se redactan por clave y por contenido (Bearer, `sk-`, `ghp_`, AKIA, JWT, `token=`) y quedan ocultos tras una divulgación explícita. **[Evidencia]** `redact.mjs`, `IMPLEMENTACION-V5.md` T-016.
- **Pruebas de la cara humana:** 111/111 pruebas JS, `browser-v6-audit.py` (mobile/zoom/teclado/carreras), `browser-nav.py` (7 destinos, 9 deep links, consola) y E2E de evidencia. **[Evidencia]** `IMPLEMENTACION-V5.md` §8–§10, `tests/browser-v6-audit.py`, `tests/browser-nav.py`.

### 5.6 La evolución de la experiencia, con evidencia

La cara humana no nació terminada. La auditoría independiente de noviembre de 2026 encontró **37 hallazgos** y **35 recomendaciones de accesibilidad**; el overlay V6 remedió los P0 (identidad, alcance, errores como vacío, caché obsoleta, búsqueda) y dejó una reserva explícita: la validación humana de accesibilidad (lector de pantalla, participantes) sigue pendiente. **[Evidencia]** `ArqUX_Informe_Auditoria_Humana_UX_C1B_V5.md`, `CIERRE-V6.md`, `IMPLEMENTACION-V5.md`.

También hay una mejora de performance que cambió la experiencia: el snapshot pasó de 42–50 s a **0,973 s en frío, 0,004 s en caché y 0,005 s con TTL vencido**, con caché de 10 s, single-flight y stale-while-revalidate. La latencia del corpus bajó de 173,9 s a 0,363 s al podar directorios de dependencias. **[Evidencia]** `IMPLEMENTACION-V5.md`, H-011/H-012.

### 5.7 Límites honestos de la cara humana

- **Validación humana pendiente:** no hay certificación de lector de pantalla ni prueba con participantes; AC-08 y AC-11 del BLP-001 siguen abiertos. **[Evidencia]** BLP-001, CIERRE-V6.
- **Profundidad parcial en algunos recorridos:** relaciones tipadas, manifiestos/gates en vivo y deep links de incidencia requieren fuente real o trabajo adicional. **[Evidencia]** CIERRE-V6, riesgos residuales.
- **Escala no demostrada:** stress de 5.000 filas, 10 pestañas y polling real sin medir. **[Evidencia]** CIERRE-V6, A32.
- **No es una consola de mutación:** crear, editar, cerrar o aprobar se hace por el canal gobernado (CLI/MCP), no desde el portal. **[Evidencia]** ADR-002, README.

**Fricciones abiertas de la cara humana** (declaradas, no ocultas):

| Fricción | Estado |
|---|---|
| Validación humana de accesibilidad (lector de pantalla, 200 % zoom, participantes) | **Abierta**; AC-08/AC-11 pendientes |
| La entrada de búsqueda aún dice “Buscar todo” mientras el diálogo declara “alcance actual” | **Abierta** (corrección de copy) |
| Una pestaña restaurada puede mostrar “Entidad no disponible” sin nombre/ruta ni reintento del ámbito | **Parcial** (tombstone conserva la referencia) |
| Trazabilidad es una lista de eventos, no una reconstrucción tipada con relaciones | **Abierta**; requiere fuente real |
| Discrepancias de conteo (215 BLPs vs 222 estados; 21/18/22/24 conjuntos de proyectos) | **Etiquetadas**, no reconciliadas |
| Pestañas móviles parcialmente fuera de pantalla y etiquetas de dona recortadas a 390 px | **Parcial** |
| Exportación y series temporales (“qué cambió desde mi última lectura”) | **Abierta por política** |
| Estrés de 5.000 filas / 10 pestañas / polling real | **No medido** |

---

## 6. La cara agéntica: cómo se siente trabajar desde dentro

### 6.1 Arranque: el agente sabe dónde está y qué puede hacer

![Arranque y ciclo de trabajo del agente](diagrams/05-agent-boot.svg)

El agente arranca con un kernel inmutable (`AGENTS.md`), detecta su tier de contexto, descubre handlers por tier, lee el brain **antes** de actuar y, si no hay contexto, se queda en STANDBY y pregunta. No auto-vincula proyecto ni auto-recupera contexto sin instrucción. **[Evidencia]** `AGENTS.md`, `protocol.skill.md`, `handler.list`, `session.bootstrap`.

### 6.2 Trabajo: reclamar, ejecutar, evidenciar, cerrar

El ciclo de trabajo es explícito: seleccionar ciclo/BLP/tarea, reclamar, ejecutar el procedimiento, registrar evidencia, verificar AC, completar y hacer checkpoint. El agente no “dice que hizo”: deja un evento y un intervalo. **[Evidencia]** `task.*`, `blueprint.*`, `evidence.record`, `cortex.checkpoint`, `timelog_capture.py`.

### 6.3 Memoria: no improvisar, escribir por handlers

El agente escribe la memoria por handlers (`cortex.entry.add`, `cortex.checkpoint`, `session.close`), no editando `.cortex` a mano. Esa restricción es una **comodidad**, no solo un control: el handler valida, normaliza, resuelve la sección y deja un artefacto que otros pueden leer. **[Evidencia]** `protocol.skill.md`, `cortex.skill.md`, lección de Conquistadores “la memoria va siempre por handlers”.

### 6.4 Identidad y colaboración

La colaboración se apoya en contratos: el governor decide, el executor ejecuta, el auditor verifica. El handoff deja contexto portable (`HND:<target>`); el cambio de identidad conserva la sesión y actualiza el agente, sin robar la sesión de otra execution. **[Evidencia]** `identity.switch`, `session.handoff`, fix 2026-12-01; `identity.py`.

### 6.5 Tiempo y trazabilidad

El timelog es nativo y no depende de que el agente recuerde arrancar un cronómetro: las acciones de gobierno (abrir/cerrar sesión, reclamar/completar tarea, cambio de identidad) producen sus propios límites. El servidor pone el reloj; el cliente no estima. Si hay un bloque abierto, el total es `null` y se declara la ventana. **[Evidencia]** `timelog_capture.py`, `timelog.query`, `protocol.skill.md` §8.

### 6.6 Guardrails que hacen cómodo el trabajo difícil

- **Permisos por rol** y handlers mutantes separados.
- **Pre-write gates** y validación de destino.
- **Protección contra corrupción silenciosa:** verificación post-escritura y rollback.
- **Backups y restauración** con binding de hash y rotación segura.
- **Higiene de sesión y timelog:** bloques huérfanos, cobertura, remediación autorizada.
- **Loops fail-silent:** el dispatcher de loops nunca rompe la respuesta del handler anfitrión.
- **Errores con remediación:** el error dice qué pasó y cómo re-attachar o corregir.

**[Evidencia]** `permissions.py`, `core/state/_crud.py`, `cortex.restore_backup`, `timelog_control.py`, `loops.py`, issues y fixes de 2026-11-20/22.

### 6.7 La comodidad del agente, en concreto

Lo que hace que un agente trabaje cómodo en ArqUX no es una interfaz bonita: es la **previsibilidad**. El handler correcto está a un `handler.list`; el contexto se hidrata con un `session.context.set`; el brain dice qué se aprendió antes; el error trae la remediación; la evidencia se registra sola en las fronteras; el cierre deja un resumen para la próxima sesión. Esa combinación reduce la carga de “recordar cómo se hacía” y libera capacidad para el problema real. **[Evidencia]** `protocol.skill.md`, `guides.cortex`, `handler.how_to`, `session.close`, `cortex.checkpoint`.

### 6.8 Límites y fricciones de la cara agéntica

- **Salidas extensas:** algunos handlers devuelven payloads grandes (brains, BLPs, snapshots); el producto ya agregó paginación y límites, pero el agente debe elegir bien el alcance. **[Evidencia]** issues de brains grandes, `cortex.read` offset/limit.
- **Latencia y tamaño:** brains de cientos de entradas y snapshots de 24 proyectos exigen caché y lecturas perezosas; el portal ya lo resolvió, el agente debe usar `limit`/`offset`. **[Evidencia]** H-011/H-012, `cortex.read`.
- **Disciplina requerida:** la comodidad depende de que el agente respete el protocolo (brain-first, MCP-first, no editar governance a mano). La flexibilidad excesiva sería una trampa; el producto elige ser explícito. **[Inferencia]** basada en `AGENTS.md` y lecciones de proyectos.

---

## 7. Evidencia, auditoría y aprendizaje: por qué se puede confiar

### 7.1 La cadena de evidencia

![Cadena de evidencia y confianza](diagrams/11-evidence-chain.svg)

La evidencia se construye en capas: acción gobernada → evento PULSE → intervalo de timelog → resumen de sesión → sello de ciclo → bundle exportable → firma Ed25519 → journal autoritativo → auditoría. Cada capa tiene un responsable y una verificación. **[Evidencia]** `EVIDENCE.md`, `seal.cortex`, `evidence_export.py`, `signing.py`, `journal.py`.

### 7.2 Qué cuenta y qué no cuenta

| Cuenta como evidencia | No cuenta como evidencia |
|---|---|
| Timelog con intervalos UTC y revisión | El brain como estado mutable |
| Evento PULSE append-only | Un BLP como plan |
| Sello SHA-256 verificable | Una captura de pantalla aislada |
| Bundle con gate de privacidad | Un log de terminal sin persistencia |
| Firma Ed25519 verificada | Una afirmación verbal del agente |

**[Evidencia]** `EVIDENCE.md`, “Qué NO es evidencia”. Esta tabla es una de las piezas que más diferencia a ArqUX de un simple “agent log”.

### 7.3 Auditoría y verificación

El rol AUDITOR existe para verificar, no para producir. En el proyecto `heimdall-arqux-audit` hay **92 BLPs**, **207 lecciones** y **861 eventos**; sus lecciones incluyen casos donde una lista blanca sin confinamiento de rutas dejó pasar una escritura fuera de la raíz, o donde “registrado” no equivalía a “ejecutando”. Es evidencia de una cultura de auditoría adversarial, no de un marketing de calidad. **[Evidencia]** brain de `heimdall-arqux-audit`, lecciones `verificar_comportamiento_no_registro` y `dos_controles_de_seguridad_distintos`.

### 7.4 Aprendizaje entre proyectos

Las lecciones no se quedan en un proyecto: se elevan a conocimiento y pueden volverse skills o contratos. Los brains de los proyectos muestran temas recurrentes:

- **Seguridad:** allow-list ≠ confinamiento de destino; comparar rutas después de `resolve()`.
- **Verificación:** una precondición que dice “existe X” debe verificar el comportamiento, no el registro.
- **Memoria:** la gobernanza se escribe por handlers, nunca a mano.
- **Higiene de señal:** un verificador que grita siempre deja de verificar; los warnings deben ser accionables y deduplicados.
- **Identidad y execution:** la sesión pertenece a la execution, no al puntero global.
- **Identidad canónica:** el listado y la lectura deben devolver la misma identidad.

**[Evidencia]** lecciones de ARQUX, Manhattan, Conquistadores, ENVX_MCP y heimdall; issues y fixes 2026-11/12.

---

## 8. Adopción real: los 24 proyectos gobernados

### 8.1 La tabla completa

![Topología del workspace y sus 24 proyectos](diagrams/09-project-topology.svg)

Cifras del corte 2026-12-02, calculadas con `collect_project` (la misma computación que usa el portal). “BLPs” muestra total y, entre paréntesis, hechos/en curso/bloqueados. “Salud” es pass/warn/fail.

| Proyecto | Padre | Ciclos (tot/abiertos) | BLPs (total; d/p/b) | Tareas (tot/abiertas) | Issues abiertos | Lecciones | Eventos | Agentes | Salud |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| ARQUX | — | 19/1 | 225 (199/4/6) | 114/9 | 0 | 242 | 1.255 | 32 | 2P/1W |
| ARQUX-portability-lab | — | 1/1 | 0 | 5/0 | 0 | 1 | 21 | 4 | 3P |
| Banco Familiar | — | 1/1 | 3 (2/0/0) | 0/0 | 0 | 4 | 1 | 1 | 3P |
| CODEC-CORTEX | — | 4/1 | 27 (24/2/0) | 10/2 | 0 | 4 | 39 | 4 | 2P/1W |
| Conquistadores | — | 6/1 | 59 (55/0/0) | 25/0 | 7 | 59 | 181 | 3 | 3P |
| ENVX | — | 1/1 | 1 (0/1/0) | 0/0 | 0 | 0 | 16 | 0 | 3P |
| ENVX_EXEC | — | 0/0 | 0 | 0/0 | 0 | 0 | 7 | 1 | 3P |
| ENVX_INFRA | — | 1/1 | 7 (3/3/0) | 7/2 | 1 | 34 | 44 | 8 | 3P |
| ENVX_MCP | — | 7/2 | 93 (78/0/0) | 37/7 | 0 | 20 | 52 | 2 | 3P |
| ENVX_OPER | — | 1/1 | 6 (0/0/0) | 0/0 | 1 | 0 | 0 | 0 | 3P |
| EXPERTA | — | 4/1 | 30 (19/1/0) | 16/0 | 3 | 81 | 467 | 22 | 3P |
| Mesa_de_entrada_AI | EXPERTA | 0/0 | 0 | 0/0 | 0 | 0 | 0 | 0 | 3P |
| Prestadores_Conectados | EXPERTA | 1/1 | 1 (0/1/0) | 0/0 | 0 | 5 | 59 | 2 | 3P |
| Prevencion_IA | EXPERTA | 1/1 | 4 (2/1/0) | 0/0 | 0 | 0 | 96 | 1 | 3P |
| FIDEL | — | 1/1 | 3 (2/0/0) | 1/0 | 0 | 4 | 26 | 2 | 3P |
| LOCAL | — | 1/1 | 0 | 4/0 | 0 | 0 | 26 | 1 | 3P |
| Manhattan | — | 11/4 | 103 (96/1/1) | 160/15 | 10 | 69 | 706 | 23 | 2P/1W |
| BEX | Manhattan | 0/0 | 0 | 0/0 | 0 | 0 | 0 | 0 | 3P |
| DEX | Manhattan | 1/1 | 5 (0/0/0) | 0/0 | 0 | 0 | 0 | 0 | 3P |
| NEX | Manhattan | 0/0 | 0 | 0/0 | 0 | 0 | 0 | 0 | 3P |
| Proyecto_X | — | 2/1 | 12 (10/0/0) | 109/1 | 2 | 4 | 544 | 10 | 3P |
| WHISHPER | — | 1/1 | 0 | 6/0 | 1 | 0 | 11 | 0 | 3P |
| heimdall-arqux-audit | — | 5/1 | 92 (85/2/0) | 8/6 | 7 | 207 | 861 | 18 | 2P/1W |
| mi_club | — | 3/1 | 17 (13/0/0) | 0/0 | 3 | 0 | 94 | 0 | 3P |
| **Total** | **24 proyectos** | **72/24** | **688 (588/16/7)** | **502/42** | **35** | **734** | **4.506** | **134** | **0 fails** |

**[Evidencia]** Agregación de `collect_project` sobre los 24 proyectos, 2026-12-02; fuente en el anexo de evidencia.

> **Nota de conteo.** “Lecciones” es el conteo de `project.lessons` (la sección de lecciones del brain). Un brain puede contener entradas `LNG` adicionales en otras secciones; por eso el total de entradas LNG de un proyecto puede ser algo mayor que el número de lecciones contadas por el handler. La tabla usa el conteo del handler para que todas las filas sean comparables.

### 8.2 Qué muestran los patrones

**ARQUX es el laboratorio y el plano de control.** 225 BLPs, 19 ciclos, 242 lecciones, 1.255 eventos y 32 vínculos de agente. Es el proyecto que dogfoodea el producto: sus issues, fixes y lecciones son la evidencia de que el framework se usa para construirse a sí mismo. **[Evidencia]** brain de ARQUX, issues 2026-11/12, este documento.

**Manhattan demuestra escala operativa.** 103 BLPs, 11 ciclos, 160 tareas, 706 eventos y 23 vínculos de agente; también 10 issues abiertos. Es el caso más claro de que el modelo soporta múltiples ciclos y varios agentes sobre un dominio complejo. **[Evidencia]** brain de Manhattan, métricas y lección `blp002_session_model`.

**heimdall-arqux-audit demuestra la cultura de verificación.** 92 BLPs, 207 lecciones y 861 eventos; un proyecto dedicado a auditar, con lecciones de seguridad y verificación que después mejoran al producto. **[Evidencia]** brain de heimdall, lecciones citadas.

**ENVX_MCP y Conquistadores demuestran que el gobierno no es solo para el framework.** ENVX_MCP acumula 93 BLPs y 7 ciclos en un dominio de integración; Conquistadores, 59 BLPs y 59 lecciones en un dominio de negocio. Las lecciones de Conquistadores muestran la disciplina de escribir memoria por handlers y verificar fórmulas empíricamente. **[Evidencia]** brains y métricas de ambos proyectos.

**EXPERTA demuestra la jerarquía workspace → proyecto → subproyecto.** 30 BLPs, 81 lecciones, 467 eventos y tres subproyectos (`Prestadores_Conectados`, `Prevencion_IA`, `Mesa_de_entrada_AI`). La corrección del pseudo-proyecto `.arqux` sin brain es la evidencia de que el límite se está endureciendo. **[Evidencia]** métricas, issue y fix 2026-12-02.

**CODEC-CORTEX demuestra la frontera entre framework y motor de memoria.** 27 BLPs y 4 ciclos; el códec es una dependencia con su propio ciclo de vida, no una parte difusa del framework. **[Evidencia]** `pyproject.toml`, `ARCHITECTURE.md` §2.6, métricas.

**Los proyectos pequeños demuestran que se puede empezar antes de tener escala.** Banco Familiar, FIDEL, mi_club, Proyecto_X, WHISHPER, ENVX_OPER, ENVX_EXEC, LOCAL, portability-lab y los subproyectos vacíos (BEX, NEX, Mesa) existen con poca o ninguna actividad. Es una señal positiva de adopción gradual y una señal de atención: un proyecto sin trabajo no debe confundirse con un proyecto saludable. **[Inferencia]** a partir de la tabla.

### 8.3 Tres casos para contar

**Caso ARQUX: el producto se gobierna a sí mismo.** El proyecto tiene 19 ciclos, 225 BLPs y 242 lecciones; su ciclo 19 tiene 4 BLPs done, uno en curso y uno bloqueado por revisión humana. La suite del producto, el portal y la propia gobernanza son el campo de prueba. Cuando el portal falló al leer un BLP, el issue se registró, se corrigió y se verificó contra los 227 BLPs reales. Esa capacidad de autoobservación es una de las pruebas más fuertes de que el modelo funciona. **[Evidencia]** métricas, issues 2026-12-02.

**Caso Manhattan: escala y colaboración.** 103 BLPs, 11 ciclos, 160 tareas, 706 eventos y 23 vínculos de agente; 10 issues abiertos y un ciclo con 4 abiertos. La lección `blp002_session_model` documenta la separación entre identidad ejercida y nominada, y la necesidad de que la sesión tenga una execution. Es el caso que muestra que ArqUX no es solo un tablero: es un sistema de coordinación. **[Evidencia]** métricas y lección de Manhattan.

**Caso heimdall: la auditoría como producto interno.** 92 BLPs, 207 lecciones y 861 eventos; un proyecto cuyo trabajo es verificar. Sus lecciones sobre allow-list, confinamiento de rutas y “registrado no es ejecutando” son exactamente el tipo de conocimiento que un producto de gobernanza debe producir. **[Evidencia]** brain de heimdall.

### 8.4 Lo que la tabla no dice

Los números son lecturas de gobernanza, no un estado financiero ni una medida de productividad. Un BLP “done” no prueba valor de negocio; prueba que el contrato y sus criterios se cerraron según el registro. Los issues abiertos son señales de trabajo pendiente, no de fracaso. La salud “pass/warn/fail” es un chequeo de gobernanza, no una certificación externa. **[Inferencia]** explícita para evitar sobreinterpretación.

---

## 9. Capacidades, beneficios y alcance

### 9.1 Mapa de capacidades

![Experiencia dual sobre un mismo núcleo](diagrams/10-dual-experience.svg)

![Mapa de capacidades de ArqUX](diagrams/12-capability-map.svg)

### 9.2 Capacidades y qué habilitan

| Capacidad | Qué habilita | Evidencia |
|---|---|---|
| Trabajo gobernado | Planificar antes de ejecutar; cada tarea con AC y evidencia. | `cycle.*`, `blueprint.*`, `task.*` |
| Memoria determinista | Estado legible por máquina y por humano; sin recall probabilístico. | `cortex.*`, CODEC-CORTEX |
| Evidencia y auditoría | Probar qué pasó; auditar sin confiar en la narrativa del agente. | `PULSE`, `timelog`, `seal`, `evidence.export` |
| Identidad y permisos | Least privilege; separación governor/executor/auditor. | `permissions.py`, `identity.*` |
| Tiempo nativo | Registrar actividad sin cronómetros ni reloj del cliente. | `timelog_capture.py`, `timelog.*` |
| Aprendizaje | Convertir experiencia en lección, conocimiento y skill. | `cortex.learn`, `memory/` |
| Autonomía controlada | Loops con fases, watchdog, stall detection y reanudación. | `loop.*`, `loops.py` |
| Multi-harness | `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.opencode/` con drift check. | CLI `sync-harnesses` |
| Portal de paridad | La persona ve el mismo estado que el agente. | `indicators.*`, `serve_ui.py` |
| Extensibilidad | Comms, voice, PlantUML y handlers propios sin tocar el core. | `extensions/`, `ARCHITECTURE.md` §2.9 |

### 9.3 Beneficios por actor

**Para la persona que gobierna:**

- **Confianza:** sabe de dónde viene cada dato, cuándo se leyó y qué cobertura tiene.
- **Contexto recuperable:** pestañas, historial, favoritos y fichas que conservan la investigación.
- **Observación sin riesgo:** el portal no muta; investigar no cambia el gobierno.
- **Capacidad de intervenir:** detecta bloqueos, HUMAN gates, deriva y salud; decide y actúa por el canal gobernado.
- **Legibilidad:** glosario, jerarquía, tipografía y Brain View curada.
- **Contadores confiables:** ocultar una fila no cambia el número reportado; la vista y la decisión son cosas distintas. **[Evidencia]** `attentionCounts`, tests de dismiss.
- **Aislamiento de homónimos:** el mismo `BLP-001` o `T-001` en proyectos distintos no se mezcla; el ámbito viaja en cada lectura. **[Evidencia]** `validateDrill`, test de dos proyectos con IDs homónimos.
- **Lecturas fallidas visibles:** un 503 o un 401 no se disfraza de “sin incidencias”; hay error, código y reintento. **[Evidencia]** `readError`, `browser-v6-audit.py`.
- **Contexto que sobrevive:** recargar o abrir una pestaña nueva conserva la investigación sin exigir un token visible. **[Evidencia]** cookie ambiental, `portal-state.json`.
- **Lectura documental:** BLP con Markdown, TOC, zoom, §12/§14 clicables y evidencia de cierre; no es una tabla de metadatos. **[Evidencia]** `blueprint-detail.mjs`.

**Para el agente:**

- **Previsibilidad:** un registro de handlers con esquemas y descripciones.
- **Memoria externa confiable:** no depende de recordar el historial de la conversación.
- **Errores accionables:** remediación explícita, no callejones sin salida.
- **Autonomía segura:** roles, gates, pre-write checks, rollback y evidencia.
- **Reutilización:** skills, loops, plantillas y lecciones de otros proyectos.
- **Continuidad:** sesión, checkpoint, handoff y resumen portable.

**Para la organización:**

- **Auditabilidad:** una cadena de evidencia verificable.
- **Onboarding:** el estado y las reglas están en el workspace, no en la cabeza de una persona.
- **Aprendizaje acumulativo:** 734 lecciones en 24 proyectos.
- **Coordinación multiagente:** identidad, execution y sesiones aisladas.
- **Portabilidad:** archivos y protocolos abiertos, sin telemetría por defecto.
- **Gobernanza proporcional:** tiers NANO/LITE/FULL para no cargar contexto innecesario.

### 9.4 Alcance actual

ArqUX puede, hoy, con evidencia:

- Inicializar un workspace y proyectos gobernados.
- Abrir ciclos, crear y madurar BLPs, reclamar y completar tareas, verificar AC y sellar ciclos.
- Leer y escribir memoria CORTEX validada, con HCORTEX para lectura humana.
- Registrar sesiones, executions, timelogs y evidencia PULSE.
- Cambiar identidades y hacer handoffs sin perder la sesión.
- Ejecutar loops autónomos con watchdog y reanudación.
- Administrar skills, issues y lecciones.
- Servir un portal local de solo lectura con paridad de indicadores.
- Integrarse por CLI, MCP o portal; exportar evidencia y firmar políticas.

**[Evidencia]** registro de handlers, tests, portal, docs.

### 9.5 Fuera de alcance (hoy)

- No es un proveedor de modelos ni un runtime de agentes.
- No es una nube multi-tenant ni un SaaS; el estado es local por defecto.
- No es una consola de mutación para el humano: el portal lee; el gobierno se ejerce por CLI/MCP.
- No reemplaza un project tracker, un repositorio o un CI; se integra con ellos.
- No certifica por sí solo accesibilidad, seguridad externa o ROI.

**[Evidencia]** README, ADR-002, `ARCHITECTURE.md`, `THREAT_MODEL.md`.

### 9.6 Diferenciación honesta

| Enfoque común | Qué optimiza | Qué deja afuera | Respuesta de ArqUX |
|---|---|---|---|
| Memoria por embeddings | Recall semántico | Integridad, procedencia, prueba | Memoria determinista en `.cortex` + evidencia append-only |
| Framework de agentes | Orquestación de llamadas | Gobernanza de trabajo y auditoría | Capa debajo del stack, no un reemplazo |
| Project tracker | Estado de tareas | Contexto del agente, evidencia técnica | Ciclo/BLP/tarea/AC con evidencia y roles |
| Observabilidad clásica | Métricas y logs | Intención, contrato, aprendizaje | PULSE + timelog + lecciones + verificación |
| Prompt engineering | Conducta del modelo | Persistencia y autoridad | Contratos, handlers, permisos y gates |

**[Inferencia]** La tabla compara enfoques, no productos concretos; no se afirma superioridad universal.

---

## 10. Límites, riesgos y deuda

### 10.1 Deuda de release

El árbol de trabajo tenía **41 archivos modificados sin commit** y la suite mostraba **41 fallos preexistentes** atribuibles a cambios no commiteados en blueprint/docs; los mismos archivos pasan sobre HEAD. También hay drift entre el registro vivo (123 handlers) y la documentación publicada (121), y un lint preexistente en código WIP. **No es una regresión del producto, es deuda de consolidación.** **[Evidencia]** `git status`, `pytest -q`, verificación en worktree HEAD, `test_registry.py`, `test_guide_coverage.py`.

### 10.2 Validación humana y accesibilidad

La auditoría UX independiente no certificó accesibilidad: faltan lector de pantalla, participantes y pruebas de estrés. AC-08 y AC-11 del BLP-001 siguen abiertos. El producto es honesto al declararlo; la deuda es real. **[Evidencia]** `ArqUX_Informe_Auditoria_Humana_UX_C1B_V5.md`, `CIERRE-V6.md`, BLP-001.

### 10.3 Integridad de datos en los proyectos

- **6 ciclos marcados inconsistentes** en ARQUX (02, 03, 08, 15, 16, 17). **[Evidencia]** `indicators.project`.
- **7 BLPs bloqueados** (6 en ARQUX, 1 en Manhattan); 5 de ellos en CYCLE-15, un ciclo histórico. **[Evidencia]** `blueprint.list`.
- **35 issues abiertos** en el conjunto de proyectos, concentrados en Manhattan (10), Conquistadores (7) y heimdall (7); ARQUX tiene 0. **[Evidencia]** métricas por proyecto.
- **Duplicados de datos** en CYCLE-17/BLP-003 y BLP-004, que declaran `cycle: CYCLE-18`; el listado devuelve dos entradas para la misma combinación. No se corrigió en esta auditoría. **[Evidencia]** escaneo de frontmatter.
- **Locks residuales** de sesiones históricas; 13 locks terminales se limpiaron en la sesión de soporte, el resto queda skipped por diseño (activo/infra). **[Evidencia]** `workspace.hygiene`.

### 10.4 Riesgos operativos

- **Dependencia de disciplina:** el valor de la evidencia depende de que los agentes usen los handlers y no editen governance a mano. El framework lo impone en lo posible, pero la cultura importa. **[Inferencia]**
- **Complejidad de adopción:** instalar, entender roles, elegir tier y mantener el hábito de evidencia requiere acompañamiento. **[Inferencia]**
- **Performance y escala:** el portal resolvió latencia con caché; aún no se midió estrés de 5.000 filas/10 pestañas. **[Evidencia]** CIERRE-V6, A32.
- **Documentación:** el drift 123 vs 121 muestra que la superficie crece más rápido que la documentación; hay que regenerarla y testearla. **[Evidencia]** suite.
- **Local-first:** sin nube, la colaboración entre equipos distribuidos depende de compartir workspace/journal o de una futura federación. **[Inferencia]**

### 10.5 Lo que este documento no prueba

No prueba ROI, adopción de mercado, satisfacción de usuarios ni superioridad frente a competidores. No reemplaza una auditoría de seguridad externa ni una certificación de accesibilidad. Las métricas son lecturas de gobernanza, no resultados de negocio. **[Inferencia]** declarada.

---

## 11. Oportunidades y hoja de ruta

### 11.1 Consolidar la release (P0)

- Cerrar el WIP: regenerar docs/registry, corregir las expectativas de los tests de gates, dejar la suite verde y commitear con autorización. **[Oportunidad]**
- Separar claramente “producto” de “laboratorio”: el árbol actual mezcla mejoras del portal y del core; una release ordenada facilita comunicación y adopción. **[Oportunidad]**
- Publicar un estado de release honesto: 123 handlers, 3.404 verdes, 41 fallos WIP, cobertura 74%, validación humana pendiente. **[Oportunidad]**

### 11.2 Cerrar la validación humana (P0/P1)

- Completar AC-08/AC-11 del BLP-001: lector de pantalla, teclado completo y participantes. **[Oportunidad]**
- Medir estrés de 5.000 filas, 10 pestañas y polling real; convertir los resultados en criterios de aceptación. **[Oportunidad]**
- Convertir la auditoría UX en un ciclo recurrente, no en un evento único. **[Oportunidad]**

### 11.3 Productizar la adopción (P1)

- **Kit de adopción:** workspace de referencia, proyecto de ejemplo, primer ciclo, primer BLP, primer issue, primer loop. **[Oportunidad]**
- **Guía de roles:** qué hace un governor, un executor y un auditor en el día a día; cuándo interviene el humano. **[Oportunidad]**
- **Métricas de valor:** tiempo de ciclo, cobertura de evidencia, AC verificados, lecciones reutilizadas, bloqueos que envejecen. **[Oportunidad]**
- **Onboarding de otra célula:** un plan de 7/30 días con anti-patrones y criterios de éxito. **[Oportunidad]**

### 11.4 Profundizar la experiencia (P1/P2)

- Relaciones tipadas, manifiestos/gates en vivo y deep links de incidencia en el portal. **[Oportunidad]**
- Renombrar la entrada de búsqueda para que diga el alcance real (“Buscar en este proyecto”); el diálogo ya lo declara, la etiqueta todavía no. **[Oportunidad]**
- Tombstone con identidad: conservar nombre, proyecto y ruta de una pestaña restaurada, con “Reintentar” e “Ir al contenedor”. **[Oportunidad]**
- Promover la lista de atención por encima de la banda de donas en 1440×900. **[Oportunidad]**
- Reconciliar los contadores en la fuente (215 vs 222; 21/18/22/24) en lugar de solo etiquetarlos. **[Oportunidad]**
- Overflow explícito de pestañas en móvil (“más”) y gráficos simplificados a 390 px. **[Oportunidad]**
- “Desde mi última lectura”: un diff de estado usando el puntero de `portal-state`, con la aprobación que ya requiere A35. **[Oportunidad]**
- Extender `a11y.test.mjs` a la shell V5/V6, no solo al HTML legado. **[Oportunidad]**
- Persistencia aprobada de investigación (pestañas, filtros, favoritos) sin sacrificar privacidad. **[Oportunidad]**
- Exportación de vistas y series temporales con aprobación explícita. **[Oportunidad]**
- Panel de “salud del gobierno” con tendencias y aging de bloqueos. **[Oportunidad]**

### 11.5 Ampliar la plataforma (P2)

- Conectores Comms/voice como extensiones separadas, sin tocar el core. **[Oportunidad]**
- Federación multi-workspace con journal y política firmada. **[Oportunidad]**
- Policy-as-code más rica y plantillas de gobernanza por dominio. **[Oportunidad]**
- Benchmarks públicos de evidencia y calidad de agente. **[Oportunidad]**

### 11.6 Investigación de producto

- Medir la **experiencia agéntica**: tiempo hasta el primer handler, errores de remediación, tasa de re-trabajo, calidad de handoff. **[Oportunidad]**
- Medir la **experiencia humana**: tiempo hasta la conclusión, confianza en la fuente, recuperación de contexto. **[Oportunidad]**
- Estudiar la elevación de lecciones: ¿qué porcentaje de LNG se convierte en KNW/SKILL y mejora el trabajo? **[Oportunidad]**

---

## 12. Guía de adopción para otra célula

### 12.1 Prerrequisitos

- Python 3.10+ y el paquete ArqUX (repositorio o release).
- CODEC-CORTEX como dependencia de estado.
- Un workspace con `.arqux/` y al menos un proyecto con `brain.cortex`.
- Un harness que hable MCP (o CLI) y un rol definido.
- Un lugar para el portal local (`arqux ui`) y su token de workspace.

**[Evidencia]** `pyproject.toml`, README quick start, `serve_ui.py`.

### 12.2 Primeros 7 días

1. Inicializar el workspace y un proyecto; leer el dashboard.
2. Definir los tres roles y los contratos de identidad.
3. Abrir un ciclo y sintetizar su manifiesto.
4. Crear un BLP y completar sus 18 secciones.
5. Reclamar una tarea, ejecutarla y registrar evidencia.
6. Abrir el portal y verificar que la persona ve el mismo estado.
7. Cerrar la sesión con resumen y una lección.

### 12.3 Primeros 30 días

- Definir plantillas de BLP y criterios de calidad por dominio.
- Establecer la cadencia de auditoría (por BLP y por ciclo).
- Medir bloqueos, aging, AC verificados y lecciones reutilizadas.
- Revisar la salud del workspace y limpiar residuos con los handlers de higiene.
- Convertir las lecciones recurrentes en skills o contratos.

### 12.4 Anti-patrones

- **Memoria en el prompt:** no reemplaza el brain; se pierde y no se audita.
- **Editar `.cortex` a mano:** rompe la validación y la evidencia.
- **Confundir “registrado” con “ejecutando”:** verificar el comportamiento, no la existencia.
- **Allow-list sin confinamiento de rutas:** dos controles distintos, ambos necesarios.
- **Compartir sesión entre executions:** la sesión pertenece a una execution.
- **Declarar un BLP completo sin AC verificados:** es plan, no evidencia.
- **Ocultar un bloqueo y creer que desapareció:** ocultar es local; la métrica reportada no cambia.

### 12.5 Criterios de éxito

- Un ciclo puede explicarse de principio a fin con evidencia.
- Una persona que no participó puede reconstruir qué pasó y por qué.
- Un agente nuevo puede trabajar sin preguntar dos veces lo mismo.
- Las lecciones se reutilizan en otro proyecto.
- Los bloqueos tienen dueño, causa y siguiente acción.
- El portal y el MCP muestran el mismo estado.

---

## 13. Glosario

| Término | Significado |
|---|---|
| **Workspace** | Contenedor gobernado; aloja meta-brain, identidades y skills. No es un proyecto. |
| **Proyecto** | Raíz gobernada con `.arqux/brain.cortex`, ciclos, timelog e issues. |
| **Ciclo** | Unidad de tiempo y objetivo con manifiesto y compuertas. |
| **BLP** | Blueprint; contrato de 18 secciones con AC y tareas. |
| **Tarea** | Unidad ejecutable con objetivo, pasos, AC y evidencia. |
| **AC** | Criterio de aceptación verificable. |
| **Compuerta** | Condición de calidad que debe cumplirse para avanzar. |
| **Brain** | Memoria de trabajo del proyecto en CORTEX. |
| **CORTEX / HCORTEX** | Formato máquina / proyección humana del mismo contenido. |
| **Execution** | Clave que identifica una ejecución y posee su sesión. |
| **Sesión (SES)** | Identidad de trabajo con inicio, intervalos y cierre. |
| **Timelog** | Registro nativo de actividad por sesión. |
| **PULSE** | Registro append-only de eventos. |
| **Evidencia** | Rastro persistido y verificable de una acción. |
| **Identidad** | Contrato de rol con axiomas y límites. |
| **Handoff** | Transferencia portable de contexto a otro agente. |
| **Skill** | Procedimiento reutilizable con procedencia. |
| **Loop** | Ciclo autónomo declarado con fases y recurrencia. |
| **Issue** | Incidencia trazable con severidad y estado. |
| **Sello** | Hash SHA-256 de un ciclo cerrado. |
| **Bundle** | Export consolidado de evidencia con gate de privacidad. |
| **Journal** | Registro autoritativo de deltas con optimistic locking. |
| **Tier** | Nivel de contexto/capacidades: NANO, LITE, FULL. |

---

## 14. Anexos

### A. Fuentes de evidencia

- Código: `src/arqux/**` (211 archivos, 57.957 líneas).
- Pruebas: `tests/**` (232 archivos, 45.492 líneas); `pytest -q` = 3.404 passed, 41 failed (WIP), 2 skipped.
- Documentación: README, `ARCHITECTURE.md`, `HANDLERS.md`, `PERMISSIONS.md`, `EVIDENCE.md`, `THREAT_MODEL.md`, `CHANGELOG.md`, `docs/internal/**`.
- Portal: `serve_ui.py`, `docs/internal/arqux-workspace-ui/C1-A-visual-v031/**`, `V6-audit/**`.
- Proyectos: agregación de `collect_project` sobre los 24 proyectos, 2026-12-02; brains y lecciones vía handlers.
- Diagramas: `diagrams/*.puml` y `diagrams/*.svg` (12 diagramas).

### B. Comandos reproducibles

```bash
# Suite
.venv/bin/python -m pytest -q

# Conteo de handlers
# handler.list(tier=NANO|LITE|FULL)

# Snapshot/indicadores
# indicators.workspace / indicators.project / indicators.cycle

# Verificación de un brain
# cortex.verify(path="<proyecto>/.arqux/brain.cortex")

# Portal
.venv/bin/python -m arqux serve-ui --path /home/vatrox/workspace --port 43100 --watch-clients \
  --static docs/internal/arqux-workspace-ui/C1-A-visual-v031/dist

# Cara humana (desde docs/internal/arqux-workspace-ui/C1-A-visual-v031)
node --test tests/*.test.mjs
npm run a11y:contrast
python tests/browser-v6-audit.py
python tests/browser-nav.py
uv run pytest tests/test_c1b_serve_ui.py tests/test_serve_ui_clients.py -q
```

### C. Índice de diagramas

| Archivo | Contenido |
|---|---|
| `01-context.svg` | Contexto de producto: personas, agentes, workspace, proyectos, portal y códec. |
| `02-containers.svg` | Contenedores y fronteras: interfaces, gobierno, estado, confianza y filesystem. |
| `03-governance-lifecycle.svg` | Ciclo de vida del trabajo gobernado. |
| `04-session-timelog.svg` | Sesión, execution y timelog nativo. |
| `05-agent-boot.svg` | Arranque y ciclo de trabajo del agente. |
| `06-memory-learning.svg` | Memoria y aprendizaje institucional. |
| `07-identity-roles.svg` | Identidad, roles y colaboración. |
| `08-portal-dataflow.svg` | Flujo de datos del portal humano. |
| `09-project-topology.svg` | Topología del workspace y sus 24 proyectos. |
| `10-dual-experience.svg` | Experiencia dual sobre un mismo núcleo. |
| `11-evidence-chain.svg` | Cadena de evidencia y confianza. |
| `12-capability-map.svg` | Mapa de capacidades. |

### D. Nota de método y límites

Esta auditoría fue **de solo lectura**. No se modificó código ni governance para producir el documento. Las cifras se tomaron del corte 2026-12-02; el árbol de trabajo tenía cambios sin commitear y la suite refleja ese estado. No hubo entrevistas a usuarios, medición de ROI ni benchmark externo. Las afirmaciones sobre valor y oportunidad están marcadas como **[Inferencia]** o **[Oportunidad]**. La aprobación de release y la validación humana corresponden al Arquitecto.

---

**Fin del documento.** · ArqUX 1.0.0 · Confidencial · 2026-12-02
