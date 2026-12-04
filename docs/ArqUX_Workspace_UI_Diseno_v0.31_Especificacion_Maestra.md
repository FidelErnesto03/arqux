# ArqUX Workspace UI
## Especificación maestra de diseño funcional, motor visual, experiencia humana y arquitectura técnica

**Versión del documento:** 0.4 · Especificación maestra · Workbench First / Entity Navigation / Human-Centered Governance · Contrato de diseño vigente  
**Fecha:** 4 de diciembre de 2026 (enmienda de dirección; base original 27 de noviembre de 2026)  
**Base:** ArqUX 1.0.0, rama `master`; portal `arqux-landing/preliminar-b`  
**Naturaleza:** contrato de diseño propuesto; no certificación de implementación.

> **v0.4 (2026-12-04) — Directiva de navegación vigente.** Por decisión del Arquitecto (2026-11-28, ratificada en esta enmienda), la gramática de navegación vigente es el **workbench UX-v4/V6**: navegación por entidad, pestañas con pila propia, inventarios paginados con procedencia, búsqueda global y vistas Resumen/Relaciones/Fuente. El lienzo continuo, el zoom semántico Z0–Z3, el plegado inspirado en Freeplane y los gates AC-FP quedan **superseded** y se conservan en este documento como histórico trazable. Las materias de seguridad, permisos, integridad, honestidad de datos, accesibilidad, modelo semántico y métricas siguen vigentes. Esta versión no declara implementadas las capacidades propuestas ni aprueba una release. Trazabilidad: [V4-PORT](internal/arqux-workspace-ui/C1-A-visual-v031/V4-PORT.md) y [cierre V6](arqux-workspace-ui/V6-audit/CIERRE-V6.md).

> Tus agentes cambian. Tus proyectos evolucionan. Tu criterio permanece.
>
> Cada tarea deja algo más que un resultado.

## 0. Directiva vinculante de diseño

> **v0.4 (2026-12-04).** Directiva adaptada al workbench UX-v4/V6. Fuente: V4-PORT §1-3 y CIERRE-V6 §1.

**La aplicación se comprende, navega y opera fundamentalmente a través de un workbench por entidad.** La unidad de navegación es la entidad gobernada (workspace, proyecto, ciclo, blueprint, tarea, criterio, evidencia, sesión, lección), no un lienzo continuo. El workbench combina sidebar por grupos, pestañas con pila propia, breadcrumb canónico, inventarios paginados con procedencia, búsqueda global y vistas por entidad (Resumen / Relaciones / Fuente). `preliminar-b` define la identidad visual y el discurso; el protocolo ArqUX es la autoridad semántica y funcional. El motor visual es sustituible y no constituye una fuente de verdad.

La representación gráfica es una vista acotada y relacional, no el espacio de trabajo primario: responde una pregunta concreta, no reemplaza la lectura exacta ni inventa relaciones. Los capítulos 4.1–4.5, 5.12–5.13, 8.5–8.10, 9.8–9.9 y 13.3–13.5 establecen los requisitos vigentes tras la adaptación; el bloque 8.15–8.20 se conserva como histórico. Ante conflicto prevalecen seguridad, permisos e integridad del núcleo; luego honestidad de datos y accesibilidad; luego las directrices de navegación más específicas. No se permite inventar estados o relaciones para llenar una vista, ni presentar una capacidad ausente como operativa. Cualquier excepción debe justificarse con evidencia, ADR y aprobación explícita. El presente documento consolida y reemplaza v0.3; no es una orden de ejecución ni una aprobación automática.

### 0.1 Organización de los diez cuerpos normativos

| Cuerpo | Materia | Secciones de esta especificación |
|---|---|---|
| I | Filosofía, axiomas y promesa del producto | 0–3 |
| II | Cobertura integral del protocolo | 5–7 |
| III | Modelo semántico y navegación relacional | 4; 8.12; 8.17–8.18; 9.8 |
| IV | Arquitectura y selección del motor gráfico | 8.17–8.19; 9.8 |
| V | Sistema visual y composición | 8.1–8.10; 8.16 |
| VI | Histórico: manual Freeplane-inspired (superseded v0.4) | 8.15–8.16 |
| VII | Especificación por módulo y perspectiva | 5; 8.10 |
| VIII | Escenarios, fixtures y modelos de trabajo | 5.13; 8.11; 8.20 |
| IX | Arquitectura técnica, seguridad y rendimiento | 9–11; 14 |
| X | Implementación, pruebas y aceptación | 12–13; 15–16 |

Se conserva la numeración de capítulos de v0.2 para facilitar la trazabilidad y evitar perder requisitos anteriores. Las nuevas secciones están integradas en sus ámbitos, no son un apéndice opcional.

## 1. Resumen ejecutivo

ArqUX Workspace UI será la superficie visual humana del framework ArqUX. Su finalidad es permitir al Arquitecto comprender, dirigir, revisar y gobernar su espacio de trabajo y sus proyectos durante todo su ciclo de vida, utilizando las mismas capacidades, restricciones y fuentes de verdad que gobiernan a los agentes. No será un gestor de proyectos convencional ni un monitor de actividad: será la experiencia operativa de la promesa del portal.

El producto deberá conservar la arquitectura local y personal de ArqUX. Se propone un servidor HTTP embebido, bajo demanda, dentro del mismo proceso que ejecuta el servidor MCP stdio, con frontend distribuido en el paquete. No se requiere otro daemon, una base de datos paralela, un servidor web externo, un servicio cloud ni Node.js en ejecución. La interfaz será un adaptador de presentación y operación sobre un punto de despacho gobernado común, no un cliente privilegiado que acceda directamente a los archivos.

El alcance conceptual cubre los 18 dominios registrados y todos los ciclos de gobierno, trabajo y aprendizaje. La entrega será incremental, pero la navegación, los contratos y la seguridad deberán diseñarse desde el principio para el ciclo completo. Una capacidad no implementada, no instrumentada o no autorizada se mostrará como tal; nunca se inventará un estado, una métrica o una aprobación.

### 1.1 Resultados esperados
- Comprensión inmediata del estado del workspace y de las intervenciones pendientes.
- Navegación continua de proyecto a ciclo, blueprint, tarea, criterio de aceptación y evidencia; recorrido inverso hasta el origen de la decisión.
- Participación humana explícita en los puntos de aprobación, configuración, revisión y aprendizaje previstos por el protocolo.
- Continuidad verificable entre sesiones e identidades, independientemente del harness compatible.
- Auditoría e integridad comprensibles sin exigir al usuario leer artefactos técnicos en bruto.
- Distribución ligera, local, accesible y sin dependencia operativa de terceros.

### 1.2 Estado de esta especificación
Se distinguen tres categorías: **Nativo documentado (N)**: existe una capacidad en los documentos o código consultados, sin certificación de su comportamiento completo; **Proyección (P)**: representación o adaptación propuesta de una capacidad existente; **Extensión (E)**: requiere modificación o instrumentación del núcleo o del transporte. Ninguna clasificación sustituye la verificación contra el registro vivo, las pruebas y la revisión del Arquitecto.

## 2. Fundamento discursivo y principios de producto

La interfaz y el portal son expresiones de un mismo producto. El portal explica el valor; la UI permite experimentarlo. El lenguaje visual, los términos, las jerarquías y las responsabilidades deberán mantenerse coherentes con la referencia de `preliminar-b`, sin copiar mecánicamente la navegación editorial.

| Promesa | Manifestación funcional | Evidencia que debe poder consultarse |
|---|---|---|
| Tus agentes cambian | Continuidad de identidad, contexto y sesión | Identidad declarada, checkpoints, PULSE y vínculos de trabajo |
| Tus proyectos evolucionan | Ciclos, contratos, tareas y verificaciones | Estados nativos, historial, criterios y resultados |
| Tu criterio permanece | Políticas, axiomas, decisiones y aprobaciones | Fuente vigente, alcance, versión, autoría cuando esté verificada |
| Cada tarea deja algo más que un resultado | Evidencia, memoria y candidatos a aprendizaje | Artefacto, registro, procedencia y revisión |
| Primero local | UI servida localmente desde ArqUX | Proceso, raíz del workspace, conexión y versión |
| El sistema controla. El agente interpreta. Tú decides. | Separación de responsabilidades | Nivel CODE/PROMPT/HUMAN, rol efectivo y decisión registrada |

### 2.1 Reglas no negociables
- La fuente canónica permanece en el núcleo gobernado y sus artefactos CORTEX, manifests, blueprints, journal y evidencias. La UI no crea un sistema alterno de estados.
- Toda mutación atraviesa los mismos controles de esquema, identidad, permisos, política, integridad y estado que la operación nativa; un fallo debe cerrar el acceso, no degradarlo silenciosamente.
- El humano conserva la responsabilidad de las decisiones que le corresponden. No se presupone que ser propietario de la máquina equivale a tener autorización en el protocolo.
- Diferenciar reglas exigidas por código, instrucciones interpretadas por agentes y aprobaciones humanas. Una instrucción no equivale a una garantía de obediencia.
- La experiencia expresa capacidades comprobables; los estados desconocidos, los fallos de lectura y las métricas incompletas deben ser visibles.
- La interfaz no debe imponer un proveedor de IA, harness, sistema de autenticación externo ni modelo de datos paralelo.

### 2.2 Alcance y exclusiones
Incluye inicialización y diagnóstico, workspace, proyectos, ciclos, blueprints, tareas, decisiones, sesiones, identidades, políticas, skills, loops, evidencia, aprendizaje, integraciones y operaciones de integridad; incluye navegación, filtros, búsquedas y acciones gobernadas. Excluye por ahora alojamiento remoto, multiusuario, ejecución genérica de shell desde el navegador, editor libre de archivos de gobierno, chat propio con un modelo, ranking de agentes sin datos fiables y funciones cloud de Platform. Una futura ampliación exige ADR y aprobación explícita.

## 3. Modelo conceptual: un ciclo completo

Los tres ciclos siguientes son un modelo de experiencia, no una máquina de estados literal. Las transiciones reales serán descubiertas y validadas en el núcleo. La interfaz no debe asignar estados propios como si fueran nativos.

| Ciclo | Entrada | Desarrollo | Salida y retorno |
|---|---|---|---|
| Operativo | Objetivo y contexto | Definir → implementar → verificar | Resultado y evidencia; nueva iteración |
| Cognitivo | Contexto vigente y hallazgos | Recuperar → registrar → revisar | Incorporar conocimiento autorizado → reutilizar |
| Gobierno | Criterio humano, identidad y política | Acordar → asignar → supervisar | Revisar, aceptar o corregir; consolidar |

La composición visual principal representa el workspace como frontera, los proyectos como unidades persistentes y el aprendizaje como flujo transversal. El ciclo de trabajo de cada proyecto se encuentra bajo el criterio del Arquitecto; la evidencia y las lecciones retornan al contexto. Los agentes llegan y salen sin convertirse en propietarios del proyecto.

### 3.1 Recorrido integral de referencia
1. El Arquitecto abre el workspace, comprueba versión, integridad y conectividad; adopta o inicializa solo mediante consentimiento explícito.
2. Incorpora un proyecto y define o selecciona el ciclo; establece propósito, restricciones y condiciones de cierre.
3. El agente recupera su identidad y contexto; el Arquitecto revisa un blueprint sintetizado y sus criterios. Las transiciones de aprobación usan las operaciones reales disponibles; no se simula una aprobación en la UI.
4. El ejecutor reclama el trabajo y realiza tareas mediante su harness o las acciones nativas limitadas. La interfaz presenta su progreso registrado, no una ejecución imaginada.
5. El resultado, checkpoints, incidencias y evidencias se registran. La interfaz permite revisar el alcance y la procedencia de cada elemento.
6. Se verifican criterios de aceptación. Si existe bloqueo o fallo, se vuelve al punto autorizado de revisión, sin alterar directamente el estado.
7. Se completa el blueprint y se cierra el ciclo solo cuando el núcleo lo permite. El sello y los artefactos de cierre se presentan con su alcance real.
8. Se identifican candidatos de aprendizaje, se revisan según política y se elevan cuando corresponda; el siguiente trabajo puede recuperar el criterio incorporado.
9. Una nueva sesión o agente retoma el contexto persistente; comienza una nueva iteración sin depender exclusivamente de la conversación previa.

### 3.2 Las seis responsabilidades de una tarea delegada
| Dimensión | Pregunta del usuario | Proyección visual |
|---|---|---|
| Identidad | ¿Quién actúa? | Identidad, rol efectivo, contrato y nivel de autenticación |
| Contrato | ¿Qué puede hacer? | Alcance, precondiciones, restricciones y permisos |
| Contexto | ¿Qué información utiliza? | Referencias recuperadas y versión disponible; no inferir lectura efectiva |
| Decisión | ¿Qué se acordó? | Objetivo, decisiones y criterios de aceptación con procedencia |
| Ejecución | ¿Qué hizo? | Tareas, checkpoints, resultados y actividad registrada |
| Evidencia | ¿Qué puedo comprobar? | Artefactos, hashes, firmas si existen, resultados de verificación |

Estas responsabilidades son lentes de exploración, no seis tablas obligatorias ni una garantía exhaustiva de seguridad.

## 4. Arquitectura de información y navegación

Siete espacios de primer nivel, agrupados por intención humana y no por nombre de handler. Cada entidad debe tener URL local estable, breadcrumbs, enlaces entrantes y salientes, búsqueda contextual y navegación de retorno. La selección de proyecto y ciclo se conserva solo como preferencia de UI; no modifica el contexto de sesión del agente.

| Ruta propuesta | Espacio | Pregunta principal | Acciones dominantes |
|---|---|---|---|
| / | Inicio | ¿Qué ocurre y qué requiere mi criterio? | Explorar, priorizar, revisar |
| /projects | Proyectos | ¿Cómo evolucionan mis proyectos? | Incorporar, definir, navegar, verificar |
| /attention | Mi intervención | ¿Qué decisiones me corresponden? | Revisar, aprobar si procede, resolver, devolver |
| /agents | Agentes | ¿Quién actúa y con qué contexto? | Consultar identidades, sesiones y contratos |
| /knowledge | Conocimiento | ¿Qué aprendimos y qué puede reutilizarse? | Explorar, revisar, elevar según política |
| /trace | Trazabilidad | ¿Qué ocurrió y qué puedo comprobar? | Rastrear, verificar, exportar cuando exista capacidad |
| /governance | Gobierno | ¿Qué reglas y capacidades delimitan el trabajo? | Configurar, sincronizar, diagnosticar, revisar políticas |

Rutas secundarias propuestas: `/projects/:projectId/cycles/:cycleId`, `/blueprints/:id`, `/tasks/:id`, `/issues/:id`, `/evidence/:id`, `/agents/:id/sessions/:id`, `/knowledge/:id`, `/governance/skills`, `/governance/loops`, `/governance/integrations`, `/governance/health`. Los IDs deben incluir ámbito suficiente para evitar colisiones entre proyectos; no se exponen rutas de filesystem como identificadores navegables. Una búsqueda global indexada en memoria o bajo demanda podrá localizar únicamente información autorizada. Los enlaces profundos deben resolver en frío desde la fuente nativa y no depender de haber visitado una pantalla previa.

### 4.1 Navegación por entidad (obligatoria)

> **v0.4 (2026-12-04).** Adaptada al workbench UX-v4/V6. Fuente: V4-PORT §1.

La arquitectura de información se organiza en torno a **entidades gobernadas, vistas por entidad y recorridos**, no en torno a páginas administrativas ni a un lienzo continuo. Las rutas del §4 identifican recursos y permiten enlaces profundos; el shell común (sidebar, barra de pestañas, breadcrumb e inspector) permanece mientras cambia la entidad. Un proyecto seleccionado en Inicio debe ser exactamente el mismo proyecto al que se llega desde una lección, un evento o un criterio de aceptación: misma identidad canónica, revisión y ámbito. La interfaz no es un editor de archivos ni una base de datos visual.

La interfaz mantiene tres conceptos separados: **contexto** (workspace, proyecto, ciclo y filtros activos), **selección** (entidad inspeccionada en la pestaña activa) y **foco** (entidad raíz de la vista Relaciones). Seleccionar abre o actualiza el detalle sin cambiar el contexto; abrir en profundidad apila una nueva entrada en la pestaña; cambiar de vista no altera la entidad. Cada pestaña conserva su propia pila atrás/adelante.

| Gesto | Resultado contractual |
|---|---|
| Clic en fila o tarjeta de inventario | Selecciona la entidad y actualiza el inspector; sin petición mutante. |
| Enter o clic en el nombre | Abre el detalle de la entidad en la pestaña activa. |
| Ctrl+clic o control `+` | Abre la entidad en una pestaña nueva con pila propia. |
| Botones ← / → de la pestaña | Restauran la entrada anterior/siguiente de esa pestaña. |
| Clic en breadcrumb | Regresa a ese ámbito y restaura la vista previamente visitada cuando sea posible. |
| Clic en KPI | Abre el subconjunto exacto de registros con ámbito, periodo y filtros; nunca un listado genérico. |
| Clic en vínculo del inspector o de la vista Relaciones | Selecciona el destino; Enter abre su detalle. |
| Cambio de vista Resumen / Relaciones / Fuente | Reinterpreta la misma entidad sin alterar contexto, permisos ni fuente. |
| Clic en fondo de la vista Relaciones | Deselecciona la relación; no abandona el proyecto. |

**Vistas por entidad**: Resumen (hechos y estado), Relaciones (grafo acotado y relacional) y Fuente (registro autorizado). Los inventarios paginados (20 por página) con filtro, búsqueda local y columna de procedencia (`Muestra`/`Documento`) son la vista nativa de colecciones, no una alternativa. Los gráficos de negocio usan su propio contrato de datos y comparten selección, filtros y drill-down.

### 4.2 Orientación, URL e historial

> **v0.4 (2026-12-04).** Adaptada: estado de pestañas y vistas, sin cámara. Fuente: V4-PORT §1.

Cada vista tiene una ruta estable de ámbito y entidad, no una URL dependiente del índice de una fila. Un `ViewState` efímero guarda `workspaceId`, `activeTabId`, `tabs[]` (entidad, vista, pila y posición), `filters`, `page`, `theme` y `favorites`. El historial se mantiene por pestaña (objetivo: 50 entradas) y agrupa cambios de filtro o vista; seleccionar no crea una entrada por cada clic. La restauración debe validar permisos y existencia antes de mostrar datos. Si una entidad desaparece o se desvincula, el destino es el ancestro autorizado más cercano, con mensaje explícito y sin inventar una entrada histórica.

Una URL compartida localmente incluye únicamente identificadores opacos autorizados y parámetros de perspectiva no sensibles. Nunca incluye token, ruta de filesystem, cuerpo CORTEX, texto privado ni datos de confirmación. El servidor resuelve nuevamente la identidad y alcance. Recargar restaura estado de presentación solo si pertenece al workspace y sesión autorizados; las preferencias persistidas no contienen corpus ni información privada. Un marcador visual contiene referencia no sensible y tipo de perspectiva, no copia del contenido; puede guardarse durante la sesión. Marcadores persistentes fuera de la sesión requieren una decisión de privacidad documentada.

**Invariante**: el usuario puede navegar Workspace → Proyecto → Ciclo → Blueprint → Tarea → Evidencia, después ir a la decisión que la fundamenta, luego regresar por la pila de la pestaña a la misma vista. Una relación no registrada interrumpe explícitamente el recorrido; no se rellena un hueco con inferencias. Siempre hay salida directa a Inicio, búsqueda y breadcrumb; no hay callejones sin salida.

### 4.3 Foco y profundidad (zoom semántico histórico)

> **v0.4 (2026-12-04).** Histórico (superseded 2026-11-28): el zoom semántico Z0–Z3 no existe en el workbench. El equivalente vigente es la profundidad de dominio D0–D5 y la navegación por entidad. Se conserva el resto de la sección como antecedente de diseño. Fuente: V4-PORT §3.

El cambio de foco en la vista Relaciones es una acción explícita y no invoca una operación de gobierno. La profundidad de dominio (D0 workspace, D1 proyecto, D2 ciclo, D3 blueprint, D4 tarea/criterio, D5 evidencia o registro) sigue vigente como modelo semántico. El bloque siguiente describe el zoom del modelo anterior y no es una obligación de implementación.

| Nivel | Umbral inicial de escala respecto a encuadre base | Representación |
|---|---|---|
| Z0 · Panorama | menor a 0,65 | Agregados por ramas, estado y conteo conocido; sin miniaturas de texto ilegible. |
| Z1 · Exploración | 0,65 a 1,19 | Nodos resumidos, nombre, tipo, estado, conteos y controles de plegado. |
| Z2 · Trabajo | 1,20 a 1,79 | Nodos completos, criterios/responsables si existen, relaciones locales etiquetadas. |
| Z3 · Inspección | 1,80 o superior | Detalle contextual; metadatos y procedencia en inspector; no convertir el nodo en formulario enorme. |

Valores de referencia de diseño, no parámetros medidos. Histéresis de 0,08 unidades alrededor de umbrales para evitar parpadeo. Escala geométrica de 0,25 a 2,50; zoom al cursor, al foco mediante teclado, o al centro si no hay selección. El usuario puede elegir manualmente densidad de información y bloquear nivel; siempre puede aumentar tamaño de texto del navegador. En Z0, los agregados tienen conteos con alcance y disponibilidad, y un control claro para expandir o enfocar; no se atribuye al agregado un estado nativo que no tiene. Al encuadrar un grafo enorme no se obliga a mostrar todas sus entidades: se encuadra el subconjunto activo y se informa lo oculto por filtros, permisos o paginación sin filtrar información restringida.

La profundidad del dominio es independiente: D0 workspace, D1 proyecto, D2 ciclo, D3 blueprint, D4 tarea/criterio, D5 evidencia o registro. Cualquier D puede utilizar Z0–Z3. Una identidad, política o lección puede ser foco directo sin tener que pasar por la jerarquía de proyectos. La vista de contexto muestra el vínculo de retorno a la entidad de origen y, si existen, otros proyectos relacionados.

### 4.4 Mapa de navegación estructural

```mermaid
flowchart LR
  W[Workspace / Inicio] --> P[Proyecto focal]
  P --> C[Ciclo]
  C --> B[Blueprint]
  B --> T[Tarea]
  B --> A[Criterio]
  T --> E[Evidencia]
  A --> E
  W --> I[Identidades y sesiones]
  W --> G[Políticas y capacidades]
  W --> K[Conocimiento]
  W --> H[Mi intervención]
  E -. vínculo registrado .-> K
  K -. reutilización registrada .-> P
  H -. requiere revisión .-> B
  I -. asignación registrada .-> T
  G -. alcance registrado .-> B
```

Este modelo es una plantilla de navegación, no afirmación de que todas las instancias contienen esas aristas. Las líneas de puntos representan vínculos que deben confirmarse. Toda arista de navegación tiene sentido inverso consultivo cuando el permiso y la fuente lo permiten. La navegación puede recorrer una relación en sentido inverso sin cambiar su dirección semántica.

### 4.5 Jerarquía de ayudas y descubrimiento

El primer arranque ofrece un breve recorrido contextual, omitible, de tres pasos: abrir una entidad desde el inventario, cambiar de vista y regresar a la pestaña anterior. No se interrumpe la actividad con tutoriales obligatorios ni se muestran indicaciones ficticias sobre proyectos reales. La ayuda `?` abre un panel de atajos, leyenda y glosario; las acciones desconocidas usan verbos humanos. La búsqueda global (Ctrl+K y botón siempre visible) muestra resultados por tipo y ámbito, permite seleccionar con teclado y abrir la entidad. No realiza indexación de material no autorizado. Los resultados incluyen texto coincidente y estado de disponibilidad; navegar a un resultado no altera el contexto agéntico.

## 5. Especificación de pantallas y comportamiento

### UI-01 · Inicio / cuadro de mando integral

> **v0.4 (2026-12-04).** Adaptada: Inicio sin mapa obligatorio. Fuente: V4-PORT §1.

**Propósito:** entender en segundos qué existe, cómo evoluciona y dónde intervenir. Cabecera con workspace activo, versión instalada, hora del último refresco y estado de conexión. Bloque de indicadores (proyectos, ciclos, blueprints, tareas, pendientes de intervención y aprendizaje). Resumen de proyectos con su ciclo y señal de atención, sin atribuir porcentajes ficticios. Tendencia temporal de eventos registrados y bandeja priorizada. Panel de conocimiento transversal con candidatos, lecciones vigentes y reutilización solo si existen referencias explícitas. Cada cifra enlaza al conjunto que la origina, con filtros y denominador.

**Interacción:** elegir periodo, proyecto o estado; abrir detalle preservando filtro; actualizar manualmente. Si no hay datos, presentar el primer paso real: inicializar, incorporar o conectar. Si la lectura es parcial, mostrar qué dominios fallaron. No bloquear la carga por consultas lentas; presentar secciones independientes.

**Aceptación:** cada contador reconcilia con su lista; no se mezclan alcance global y proyecto; ninguna cifra desconocida se sustituye por cero; cada alerta identifica origen y acción permitida.

### UI-02 · Proyectos / inventario y relaciones

> **v0.4 (2026-12-04).** Adaptada: inventario como vista inicial; Relaciones acotada. Fuente: V4-PORT §1 y §3.

Vista inicial: inventario paginado de proyectos con estado nativo, ciclo vigente, última actividad registrada, bloqueos y conteos verificables, más columna de procedencia. La vista Relaciones ofrece un grafo acotado de proyectos, ciclos y lecciones compartidas; solo se dibujan relaciones existentes. Filtros por estado, actividad y presencia de incidencias; búsqueda por nombre o identificador. Incorporar proyecto mediante formulario guiado con previsualización del alcance y confirmación. Vincular/desvincular según operaciones disponibles; no confundir desvincular con borrar datos.

**Detalle:** propósito, contexto y decisiones, ciclos, blueprints, tareas, issues, evidencia, actividad y lecciones del proyecto. Selector de ciclo histórico y actual; enlaces a artefactos renderizados. Enlaces profundos con IDs compuestos. **Aceptación:** cada proyecto pertenece al workspace seleccionado; ninguna ruta fuera del ámbito; una desvinculación no se presenta como eliminación física.

### UI-03 · Ciclo de proyecto
Mostrar manifest, objetivo, condiciones de cierre, blueprints asociados, tareas, criterios, incidencias, hitos y sello cuando exista. Vista de flujo Definir / Implementar / Verificar derivada de hechos, etiquetada como agrupación visual; los estados reales se muestran por separado. Crear ciclo, sintetizar manifest, consultar ciclo vigente, solicitar cierre o reapertura solo si están soportados y autorizados. Antes de cerrar, mostrar precondiciones, criterios pendientes, incidencias y efectos documentados. Tras el cierre, releer estado y sello desde el núcleo.

**Aceptación:** no permitir cierre por un botón que escriba el estado; si existen placeholders, criterios o gates no satisfechos, mostrar la razón devuelta por el handler. Reapertura requiere comprobar su semántica y autorización efectiva en la versión instalada.

### UI-04 · Blueprint / contrato de trabajo
La pantalla central de definición: objetivo, alcance, precondiciones, secciones del documento, responsabilidades, dependencias, riesgos, criterios de aceptación y tareas. Renderizado humano con acceso a la representación fuente autorizada. Mostrar madurez y próximo paso sugerido por `blueprint.synthesize`; no permitir editar saltándose el orden de síntesis. Usar el esquema/plantilla instalada, no congelar 18 secciones como constante perpetua.

**Acciones:** crear, sintetizar, actualizar sección permitida, presentar para revisión, reclamar, ejecutar cuando proceda, verificar criterio, completar, bloquear para Arquitecto, cancelar o redelegar. El nombre humano de cada acción debe corresponder a una transición realmente soportada. Las decisiones humanas pendientes pueden requerir una extensión si el núcleo no representa la aprobación como acto separado. No etiquetar `blueprint.complete` como aprobación humana independiente por defecto.

**Aceptación:** transición rechazada no modifica la vista como si hubiese sucedido; se conserva borrador local no autoritativo solo durante la edición; se protege contra cambios concurrentes; cada criterio enlaza a evidencia cuando existe.

### UI-05 · Tareas e incidencias
Tareas en flujo visual de estados nativos y mapa de dependencias explícitas, con lista accesible y detalle, con objetivo, procedimiento, criterios, estado, responsable cuando exista, vínculo a blueprint/ciclo y evidencia. Mostrar diferencias entre acción nativa limitada (p. ej. task.run) y trabajo realizado por un agente externo. La UI no añade ejecución arbitraria de comandos ni permite saltar sesión requerida. Incidencias con contexto, estado, impacto y vínculos explícitos; crear o actualizar mediante handler, no inferir relación si no está registrada.

**Aceptación:** tarea completada sin evidencia suficiente no se presenta como verificada; un bloqueo explica su causa registrada; los errores del núcleo muestran remedio y no exponen secretos.

### UI-06 · Mi intervención
Bandeja orientada a responsabilidad humana, no lista genérica de alertas. Entradas: bloqueos para Arquitecto, propuestas de elevación sujetas a confirmación, gates HUMAN y otras decisiones que el núcleo represente explícitamente. Cada entrada muestra motivo, entidad, estado, política/criterio, impacto, evidencia y opciones disponibles. Separar «requiere tu decisión» de «conviene revisar» (sugerencia) y «fallo técnico» (diagnóstico). No crear aprobaciones implícitas ni equiparar un conteo de issues con pendientes humanos.

**Flujo:** abrir, inspeccionar contexto, obtener previsualización o dry-run cuando exista, confirmar acción con efecto explícito y versión/hash aplicables, ejecutar, releer y mostrar registro resultante. Si el núcleo no tiene una operación de aprobación persistente, mostrar la situación como consultiva hasta incorporar capacidad gobernada. La bandeja es una proyección calculada, no una tabla de decisiones paralela.

### UI-07 · Agentes, identidades y sesiones
Catálogo de identidades con contrato, axiomas, límites, skills y rol efectivo cuando corresponda. Detalle de sesiones: contexto, checkpoints, PULSE, actividad y continuidad. Mostrar identidad declarada frente a autenticada y sesión registrada frente a conexión viva; no afirmar que una identidad equivale a un proceso activo. El cambio de identidad de un agente no debe cambiar automáticamente la identidad de la UI. Las operaciones de handoff, pause/resume y recuperación deben respetar la frontera de ejecución.

**Límite comprobado en el portal:** no hay atribución deliberada de sesiones a un harness concreto en los registros descritos. Mostrar compatibilidad e integraciones configuradas por separado de actividad observada. La atribución por herramienta es una extensión opcional, no un KPI actual.

### UI-08 · Conocimiento y aprendizaje
Navegación por ámbito workspace/proyecto/identidad, tipo de conocimiento y estado de revisión. Vista de relaciones que enlaza lección, origen, resultado y proyectos donde hay aplicación registrada. Separar hallazgo, candidato, lección, conocimiento contextual y habilidad procedural según las categorías reales que el núcleo exponga; no convertirlas en una escala inventada. Mostrar política, autoridad, fuente, fecha, versión y evidencia. Registrar, revisar y elevar solo mediante rutas autorizadas. En `identity.elevate` se debe conservar dry_run y confirm_hash cuando sean exigidos; otras rutas pueden seguir políticas distintas.

**Aceptación:** una lección registrada no aparece como regla vigente sin el acto correspondiente; la aplicación futura no se infiere de que una lección esté disponible. Si falta trazabilidad de reutilización, mostrar «no registrado».

### UI-09 · Trazabilidad, evidencia e integridad
Timeline filtrable por proyecto, ciclo, sesión, identidad, tipo y fecha, con orden estable; detalle de evento y vínculos a artefactos. Vista de evidencia con referencia, origen, hash, firma si existe, visibilidad y resultado de validación. Explorar journal y sellos donde haya operaciones accesibles; distinguir un hash válido de prueba de autoría, una firma válida de una identidad humana acreditada y un registro de una auditoría independiente. Exportación solo mediante capacidad aprobada con redacción por defecto y confirmación para datos privados; no ofrecer enlaces de descarga a rutas arbitrarias.

**Aceptación:** el usuario puede recorrer evidencia → tarea → blueprint → ciclo → proyecto cuando los enlaces existen; los vínculos ausentes se indican; una comprobación fallida tiene estado explícito y no se oculta por caché.

### UI-10 · Gobierno, políticas, skills y loops
Organizar en mapa radial de gobierno, con acceso a seis lienzos: políticas y axiomas, identidades y permisos, skills y procedimientos, loops VAMOS, integraciones, salud y configuración. Mostrar niveles CODE/PROMPT/HUMAN, alcance y vigencia, fuente y versión. Mostrar skills disponibles, instalación/conversión/evolución según handlers. Loops: definición, etapas, ejecución registrada y opciones de activar/avanzar/completar según semántica verificada. Integraciones: instrucciones generadas, destinos, sincronización y drift; distinguir operaciones de CLI no expuestas en el registro MCP. No ejecutar CLI mediante shell genérico; una capacidad CLI necesaria deberá tener un adaptador explícito aprobado.

**Aceptación:** no existe editor raw de `.arqux/`; no se exponen secretos; operaciones de alto impacto (restauración, purga, migración, modificación de políticas) requieren confirmación específica y revisión de permisos. Una capacidad no soportada se describe como no disponible.

### UI-11 · Incorporación, configuración y diagnóstico
Detección del workspace y versión; estado de inicialización, integridad, permisos de acceso, conexión MCP y UI, guía contextual. Inicialización explícita (sin auto-init); configuración de integraciones y diagnóstico de puerto. Si el servidor MCP no está disponible, no prometer mutaciones: mostrar desconexión y cómo volver a abrir la interfaz. Cuando se cierre el proceso, finalizar conexión y descartar credenciales efímeras. Posible modo solo lectura en otra instancia requiere una decisión arquitectónica separada, no es parte de la premisa de un único proceso.

### 5.12 Contratos de operación y exploración por módulo (normativo)

Las siguientes prescripciones completan §5 y §8.10. Cada módulo comparte shell, foco, inspector, historia y gramática. No crear navegaciones internas incompatibles. Los handlers se identifican por su nombre documentado; sus argumentos, permisos y transiciones deben verificarse en el registro vivo y el código antes de habilitar acciones. La etiqueta «candidato» indica una operación a validar, no una garantía de disponibilidad ni autorización. Si no existe operación nativa que satisfaga el acto humano, se registra una extensión bloqueante; no se improvisa una escritura directa. Los wireframes del §8.10 y estos modelos se utilizan juntos: la vista principal es la descrita aquí y los formularios/listas son alternativas de detalle.

| Módulo | Foco inicial y visual dominante | Acción inmediata de exploración | Inspector y siguiente perspectiva |
|---|---|---|---|
| UI-01 Inicio | Workspace; mapa de proyectos + KPI accionables | Seleccionar proyecto o pendiente real | Resumen de proyecto, ciclo actual; abrir Proyecto/Mi intervención |
| UI-02 Proyectos | Workspace o proyecto; árbol bilateral | Plegar/expandir ciclos, contexto y conocimiento | Objetivo, estado, alcance; abrir ciclo/identidad/lección |
| UI-03 Ciclos | Ciclo; flujo DIV con contratos y gates | Seleccionar blueprint o condición de cierre | Manifest, criterios, incidencias, sello; abrir contrato/evidencia |
| UI-04 Blueprint | Contrato; mapa de secciones + flujo dependencias | Explorar criterios, tareas y responsabilidades | Síntesis, restricciones, etapa y acción; abrir tarea/criterio |
| UI-05 Tareas / issues | Tarea o conjunto; flujo y ramificación de obstáculos | Seleccionar tarea, problema o evidencia | Procedimiento, estado, causa, resultado; abrir incidencia/traza |
| UI-06 Mi intervención | Workspace/proyecto; bandeja de decisiones y contexto gráfico | Seleccionar motivo de intervención | Autoridad, consecuencia, versión, pruebas; abrir preview gobernada |
| UI-07 Agentes | Identidad; mapa de responsabilidad + timeline sesiones | Seleccionar contrato/sesión/checkpoint | Axiomas, rol, evidencia de identidad, vínculo; abrir sesión/traza |
| UI-08 Conocimiento | Proyecto/workspace/lección; grafo de procedencia | Expandir fuentes, revisión, destinos registrados | Tipo, alcance, política, versión; abrir evidencia o elevación |
| UI-09 Trazabilidad | Entidad o evento; grafo dirigido + timeline | Seleccionar prueba o vínculo causal registrado | Fuente, integridad, firma, autoría; abrir decisión/artefacto |
| UI-10 Gobierno | Workspace; mapa de autoridad y capacidades | Seleccionar regla, skill, loop, integración | Enforce, alcance, permiso, vigencia; abrir acción específica |
| UI-11 Incorporación | Estado de instalación; flujo guiado de etapas; **estado de portal único (OFF/STARTING/READY/RECOVERING/UNAVAILABLE), propietario temporal, continuidad de otros MCP** | Diagnosticar y seleccionar paso siguiente | Requisito, resultado comprobado, permiso; continuar al workspace; **cierre de portal no implica cierre MCP** |

#### UI-01 — Inicio como observatorio navegable

El estado inicial no contiene proyectos ficticios. Si no hay workspace, sustituye el canvas por UI-11; si el workspace está vacío, raíz y rama «Incorporar proyecto» explican el siguiente paso, sin aparentar que la rama ya existe. Si hay proyectos, mostrar el foco Workspace con ramas de proyecto, y grupos de conocimiento/atención cuando existan. El área superior muestra 4–6 KPI priorizados con unidades y disponibilidad; si el conteo no puede obtenerse, rotular «No disponible». El gráfico de actividad de periodo seleccionado es secundario al mapa y no interrumpe la vista. Toda tarjeta o indicador seleccionable actualiza el conjunto filtrado y muestra breadcrumb del filtro, botón «Quitar filtro» y denominador. No construir una cuadrícula de tarjetas sin relaciones. Selección predeterminada: ninguna, salvo restauración autorizada de sesión.

Modelo: W-DEMO → P-ALFA (con incidencia) / P-BETA (sin actividad registrada), conocimiento con candidata L-001, atención solo si existe gate real. Seleccionar P-ALFA abre inspector: objetivo, ciclo vigente y causa de estado. Enter focaliza; botón de retorno conserva posición. Handlers de lectura candidatos: `workspace.status`, `project.status`, `cycle.list`, `blueprint.list`, `task.list`, `workspace.lessons`, `timelog.summary`. Métricas agregadas se validan con lecturas paginadas autorizadas, no parseo heurístico de textos narrativos. Prueba de aceptación: seleccionar cada KPI y comprobar cardinalidad, filtro, relación con mapa y caso sin datos; alternar periodo no cambia conteos atemporales sin etiqueta.

#### UI-02 — Proyectos y contexto persistente

En foco proyecto, rama de ciclos a un lado, contexto/decisiones, conocimiento y vínculos de actividad al otro. Mostrar ciclo activo si lo declara el núcleo; no elegir por fecha un ciclo «vigente» sin regla. Los proyectos y ciclos históricos quedan navegables según permiso; usar diferenciación visual de vigencia, no esconder pasado. El contexto se explora mediante referencias autorizadas; no abrir un editor del directorio `.arqux/`. Vincular proyecto requiere seleccionar ubicación mediante flujo controlado del servidor, resolver canonicalización y límites del workspace, confirmar alcance; no permitir path arbitrario por URL. `project.init`, `project.bind`, `project.unbind`, `project.status`, `project.lessons`, `context.detect`, `context.full` y `cycle.current` son candidatos a mapear. El acto de desvinculación debe presentar si conserva archivos y cuál será el efecto real. Caso negativo: proyecto inexistente o raíz fuera de ámbito, no crear nodo provisional como entidad canónica.

#### UI-03 — Ciclos de evolución

Vista de carriles Definir/Implementar/Verificar con nodos agrupados por hechos y leyenda que los distingue de estado nativo. Una vista de mapa mental permite recorrer el manifest y entidades asociadas. El cierre aparece como gate al final del flujo; únicamente se habilita si la operación real y autorización lo permiten, y aun así el núcleo decide. Mostrar cada precondición como «Comprobada», «Pendiente», «No disponible» o «Rechazada», con fuente. No calcular «70% de madurez» sin fórmula aprobada. `cycle.create`, `cycle.synthesize`, `cycle.current`, `cycle.list`, `cycle.close`, `cycle.reopen` se auditan individualmente; `cycle.reopen` requiere revisión especial por discrepancia posible entre clasificación documentada y mutación efectiva. Mostrar el sello generado por cierre, sin prometer firma de autor. Si falla el cierre, mantener estado y resaltar condición devuelta; regreso a la rama que permite resolverla.

#### UI-04 — Blueprint, contrato y decisión

El blueprint se explora como mapa focal con ramas: intención y alcance; condiciones y riesgos; responsabilidades; ejecución; criterios de aceptación; evidencia. Los grupos visuales se mapean a secciones reales de plantilla, conservan orden y permiten abrir la sección exacta en lectura HCORTEX o equivalente. Para una nueva definición, la UI debe crear el blueprint por la operación autorizada, ejecutar síntesis antes de actualizaciones de sección cuando lo exige el protocolo, y mostrar la orientación `next_section` del núcleo. El asistente de edición respeta la secuencia real. No permite saltar a otro estado con un selector. `blueprint.create`, `blueprint.synthesize`, `blueprint.update`, `blueprint.ready`, `blueprint.claim`, `blueprint.execute`, `blueprint.ac`, `blueprint.complete`, `blueprint.fail`, `blueprint.block_for_architect`, `blueprint.re_delegate`, `blueprint.cancel` se mapean con sus restricciones. No convertir `ready` o `complete` automáticamente en acto humano de aprobación. Si la semántica de aprobación es distinta o no persiste actor humano, implementar extensión solo tras ADR. La delegación no ejecuta por sí misma un harness: mostrar la solicitud/contrato y esperar el registro del agente; no inventar entrega.

#### UI-05 — Tareas e incidencias como trabajo gobernado

Una tarea focal muestra objetivo, pasos declarados, criterios, evidencias, incidencia y relación con blueprint si está registrada. La vista de flujo de conjunto agrupa estados nativos, sin drag-and-drop mutante. Mostrar precondiciones y tipo de ejecución: acción soportada por runtime vs. tarea de un agente externo. `task.create`, `task.claim`, `task.run`, `task.update`, `task.complete`, `task.fail`, `task.list`, `task.read`, `issue.create`, `issue.update`, `issue.read`, `issue.list`. `task.run` no es terminal remoto ni ejecución general: limitar al contrato y acciones declaradas de versión instalada; no introducir un textarea shell. En el caso de bloqueo, resaltar issue registrado, permitir su revisión y una transición real de recuperación cuando exista. Nunca crear una dependencia visual porque dos títulos son semejantes. Una tarea `done` y criterio no verificado se muestran simultáneamente sin contradicción: estado y suficiencia de prueba son atributos distintos.

#### UI-06 — Mi intervención como circuito de criterio humano

La bandeja tiene dos áreas: elementos realmente pendientes de intervención, y recomendaciones consultivas claramente separadas. Seleccionar una entrada abre subgrafo focal de contexto: entidad, causa, regla, evidencia y posibles consecuencias. La acción primaria usa verbo concreto, no «Resolver» genérico. No permitir aprobación masiva de propuestas heterogéneas; cada operación exige alcance, revisión y confirmación propios cuando proceda. Las opciones se obtienen de la política y el contrato real, no de inferencias del frontend. Si se cancela un diálogo no hay escritura. Si el resultado de commit es incierto, mostrar «Resultado pendiente de comprobar», bloquear repetición hasta relectura y no marcar el elemento resuelto. Al éxito, el nodo se actualiza desde snapshot confirmado y la bandeja mantiene acceso al historial autorizado. No se crea un estado UI de aprobación que sobreviva como verdad. Gate `HUMAN` sin operación persistente → consultivo, extensión requerida. Nunca utilizar la identidad activa de Alfred como sustituto del humano.

#### UI-07 — Identidades, sesiones y continuidad

Grafo centrado en identidad, con rol, contrato, axiomas, límites, habilidades y sesiones registradas. La timeline distingue inicio, checkpoint, handoff, cierre y otros eventos según tipo nativo, y la UI muestra antigüedad de última observación, no presencia en tiempo real sin instrumentación. `identity.get`, `identity.switch`, `identity.record`, `identity.elevate`, `session.bootstrap`, `session.status`, `session.context.get`, `session.context.set`, `session.resume`, `session.handoff`, `session.close`, `cortex.checkpoint`, `protocol.pause`, `protocol.resume`, `protocol.release`. Las operaciones sobre sesión de agente se exponen únicamente si existe autoridad explícita y aislamiento; no cambiar sesión o identidad del agente para navegar. Las mutaciones HMAC no se realizan con una clave reutilizada del agente; respetar verificación y atribución. Una sesión de ejecución distinta no implica persona o herramienta distinta. Cambiar de harness no se presenta como evento detectado si no hay evidencia del origen. La compatibilidad se consulta en Gobierno.

#### UI-08 — Aprendizaje y memoria gobernada

La perspectiva predeterminada es grafo de procedencia centrado en lección o conocimiento. Ramas separadas por proyecto, identidad y workspace; indicar si un registro se conoce, está revisado, fue elevado y está vigente según fuente. «Disponible», «Recuperado» y «Aplicado» son estados diferentes; mostrar los dos últimos solo si existen registros pertinentes. Un mapa de conocimiento no equivale a una clasificación automática por similitud. `workspace.lessons`, `project.lessons`, `cortex.corpus.list`, `cortex.corpus.query`, `cortex.entry.get/list`, `cortex.learn`, `cortex.learn.elevate`, `identity.elevate`, `skill.evolve` se verifican según semántica. Al seleccionar un candidato, abrir origen y política aplicable; dry-run y confirm_hash exactos para rutas que los exigen. Si el hash cambió, invalidar confirmación y volver a mostrar diferencias. Una lección no se convierte en regla al arrastrarla a la rama de políticas. No presentar el flujo de aprendizaje como escalera obligatoria si la política real no lo es.

#### UI-09 — Trazabilidad, evidencia y auditoría

La vista inicia en la entidad de origen del enlace; si se abre desde rail, muestra timeline del ámbito autorizado. Al seleccionar un resultado, dibujar relaciones registradas hacia tarea, contrato, criterio, sesión y política. La arista de procedencia es inspeccionable; indicar si es directa, referenciada o no disponible. `evidence.list`, `evidence.read`, `evidence.record`, `cortex.verify`, `cortex.read`, `cortex.render`, `timelog.query`, `timelog.project`, `timelog.review`, `session.pulse.*` según permisos y efecto real. Operaciones CLI (evidence export, policy verify, review, journal) que no tengan handler equivalente requieren adaptador gobernado y pruebas; nunca invocar shell genérico por HTTP. Mostrar tres ejes separados: integridad frente a referencia, autenticación/atribución y cumplimiento de criterio. El usuario puede abrir detalle de artefacto como texto seguro o tipo permitido; no servir HTML activo aportado por el workspace. Sin registro de timelog, mostrar hueco de cobertura aunque la tarea esté completada.

#### UI-10 — Gobierno, políticas, skills, loops e integraciones

Mapa de autoridad desde workspace: políticas, identidades, habilidades, flujos/loops, configuración y proyecciones de harness. Seleccionar política muestra nivel CODE/PROMPT/HUMAN, alcance, versión y vínculo a reglas. El mapa distingue autoridad normativa de capacidad técnica; no asumir que las instrucciones se cargan o son obedecidas. Skill focal muestra procedencia, alcance, versión y usos registrados; `skill.get/list/import/install/edit/convert/evolve/record` requieren revisión de semántica y validación de contenido. Loop focal es diagrama cíclico con estado real, paso y eventos; `loop.*` debe auditarse individualmente, especialmente aquellas entradas documentadas como lectura pese a verbos de mutación. No autorizar por su clasificación textual. `handler.list/how_to` alimentan inventario y documentación, no una consola universal. `sync.run`, `sync.reconcile`, `setup.plantuml`, `protocol.*`, comandos de diagnóstico, proyecciones y drift se exponen solo por operación revisada. Si la función requiere Java, instalación opcional o proceso externo (p. ej. diagramas complementarios), no será requisito del modo normal del producto. No incorporar servicios de voz/comunicaciones como dependencia obligatoria. El mapa de Gobierno presenta disponibilidad, no obliga a configurar todo para usar UI.

#### UI-11 — Inicio, incorporación y diagnóstico

La primera experiencia es un camino de etapas: detectar entorno → comprobar versión y raíz → presentar alcance → inicializar/adoptar solo bajo consentimiento → primer resultado comprobable. Cada etapa representa un hecho de diagnóstico, no un paso que se marca al pulsar «Siguiente». `workspace.init`, `workspace.status`, `project.init`, `protocol.adopt`, `protocol.onboard`, `context.detect`, `handler.list`, más adaptadores de CLI revisados cuando se requieran. Verificar si el MCP puede abrir el navegador en la misma estación; cuando no, explicar que el loopback es local al proceso y no abrir túneles ni listeners públicos. La UI puede estar deshabilitada si el núcleo no tiene workspace válido; el diagnóstico inicial debe distinguir falta de datos, falta de autorización y error de instalación. No inicializar automáticamente al cargar. Ejemplo de estado: «No hay workspace inicializado. Revisar ubicación → Inicializar» con confirmación, resultado y lectura de status. No hacer que la UI sea requisito para arrancar MCP.

### 5.13 Escenarios end-to-end, modelos de trabajo y contraejemplos

Los escenarios siguientes son contratos de experiencia para prueba. Los datos son sintéticos de §8.20. Los handlers son candidatos documentados y el equipo fija las firmas reales durante C0. Las pruebas de UX se realizan primero con simulación claramente señalizada; las pruebas de aceptación de operaciones usan un workspace temporal real y autorización comprobada. En todos los casos cada mutación utiliza el flujo de §9.5, §10 y §9.8: vista previa cuando exista, confirmación explícita según política, revisión, resultado y relectura. El número de interacciones no prevalece sobre una confirmación necesaria.

| ID | Objetivo humano / estado inicial | Recorrido normativo de interacción | Evidencia de éxito y caso adverso |
|---|---|---|---|
| WF-01 | Incorporar proyecto, workspace vacío | Inicio → nodo «Incorporar» → inspeccionar raíz/alcance → confirmar `project.init` o bind verificado → nuevo nodo tras status → abrir mapa | Nodo corresponde al ID nativo; ruta fuera de ámbito rechazada, ningún proyecto ficticio |
| WF-02 | Definir y delegar objetivo, P-ALFA activo | Proyecto → ciclo → nuevo blueprint → síntesis guiada por secciones → revisar criterios/contrato → acción de presentación/delegación válida | Blueprint y criterios reales, registro de autoridad; intento de saltar síntesis rechazado |
| WF-03 | Supervisar trabajo sin intervenir | Inicio → actividad de P-ALFA → T-001 → sesión registrada → checkpoint → regresar | Identidad y datos coinciden; refresco no desplaza foco, no se muestra harness inferido |
| WF-04 | Resolver un bloqueo | Mi intervención → ISS-001 / T-002 → grafo de causa y contrato → seleccionar acción autorizada → confirmación → relectura | Cambio real y rastro; si no hay operación de reanudación, estado permanece y explica límite |
| WF-05 | Auditar resultado | Seleccionar EV-001 → relación registrada con T-001 / AC-01 → contrato → fuente de criterio → verificar integridad cuando proceda → volver | Cadena navegable, alcance y autoría separados; enlace faltante no se reconstruye |
| WF-06 | Incorporar aprendizaje | Conocimiento → L-001 candidata → origen EV-001 → política → preview → confirmar hash si aplica → releer → consultar vigencia | Elevación registrada solo si permitida; hash cambiado fuerza nueva revisión; no se infiere aplicación posterior |
| WF-07 | Continuar entre sesiones | Agentes → sesión registrada → checkpoint → abrir proyecto en mismo foco; agente retoma mediante integración propia | Se conserva contexto y pruebas; si no hay evento de nuevo harness no se inventa cambio de herramienta |
| WF-08 | Cerrar ciclo | Proyecto → ciclo → nodo de cierre → revisar criterios/incidencias/sello previsto → acción `cycle.close` → releer sello y estado → aprendizaje | Cierre permitido por núcleo; placeholder/AC fallido mantiene ciclo abierto y muestra razón |
| WF-09 | Modificar una regla | Gobierno → política → alcance, nivel y versión → revisar impacto explícito → operación aprobada, si existe → comprobar vigencia | No escribe CORTEX libremente; si falta edición gobernada, se muestra como capacidad pendiente |
| WF-10 | Usar un procedimiento recurrente | Gobierno → loop → diagrama circular y paso → iniciar/avanzar solo por operación verificada → revisar evento | Respeta permisos reales; control visual no activa loop por sí mismo |

Modelo de trabajo completo WF-02 + WF-05 + WF-06, con retornos contextuales:

```mermaid
sequenceDiagram
  actor H as Arquitecto
  participant UI as Workspace UI
  participant D as Despacho gobernado
  participant A as Agente por harness
  H->>UI: Focalizar P-ALFA y elegir objetivo
  UI->>D: Consultar ciclo y capacidades
  D-->>UI: Estado, versión y acciones autorizadas
  H->>UI: Preparar contrato y confirmar operación permitida
  UI->>D: Crear/sintetizar según contrato real
  D-->>UI: Blueprint y siguiente paso
  H->>UI: Revisar criterios y decidir cuando proceda
  UI->>D: Solicitud gobernada con revisión
  D-->>UI: Resultado confirmado o bloqueo
  A->>D: Reclamar/ejecutar según sesión y permisos
  A->>D: Registrar tarea, checkpoint y evidencia
  UI->>D: Refrescar snapshot
  D-->>UI: Cambios y fuentes
  H->>UI: Abrir evidencia y recorrer criterio
  H->>UI: Revisar candidata de aprendizaje
  UI->>D: Preview/elevación cuando ruta lo admite
  D-->>UI: Resultado registrado y versión
  UI-->>H: Mismo contexto visual con estado verificado
```

La secuencia ilustra la colaboración, no una nueva orquestación autónoma. La UI no arranca un agente ni garantiza que lea la orden. La interacción agéntica sigue ocurriendo por su harness/MCP. El usuario debe poder inspeccionar qué se sabe y qué no se sabe sobre el trabajo.

**Modelo de estado de una intervención (UI, no máquina del núcleo):** `sin selección → contexto cargado → preparada → preview recibido (si existe) → confirmación explícita → enviando → resultado confirmado / rechazo / resultado incierto`. Si cambia la revisión, volver a contexto/preview. Si se cancela antes de enviar, volver a contexto sin mutar. Si se pierde conexión durante envío, no repetir automáticamente; reconciliar. Una vez confirmada, no usar deshacer del mapa como rollback. Mostrar operación compensatoria solo si existe y está autorizada.

**Contraejemplos que obligan a rechazar entrega:** un Kanban donde arrastrar tarea a «Hecho» cambia su estado; un grafo de conocimiento con enlaces inventados por similitud; un donut que marca proyecto 83% sin denominador; un mapa que recentra en cada poll; un usuario que debe leer el nombre `blueprint.ac` para saber cómo verificar; una aprobación que cambia la identidad activa del agente; un dashboard que muestra «0 pendientes» cuando la consulta falla; una biblioteca que permite borrar un nodo canónico con Delete. Son defectos funcionales, no preferencias estéticas.

## 6. Matriz de cobertura del protocolo

Base documental: `HANDLERS.md` en master registra 116 handlers y 18 dominios; `ARCHITECTURE.md` contiene 115. El registro vivo es la autoridad. Esta matriz cubre los dominios y sus operaciones representativas, no constituye una auditoría individual de cada firma. Antes de implementar debe generarse un inventario de cada handler, esquema, permiso, flags, efectos, precondiciones, salidas y pantalla responsable.

| Dominio | Operaciones de referencia | Superficie | Clasificación / condición |
|---|---|---|---|
| workspace | init, status, lessons | Inicio, Gobierno | N/P; init explícito |
| project | init, bind, unbind, status, lessons | Proyectos | N/P; ámbito explícito |
| protocol | adopt, onboard, pause, release, resume | Incorporación, Agentes | N/P; semántica por verificar |
| cycle | create, synthesize, current, list, close, reopen | Ciclos | N/P; gates y reapertura |
| blueprint | create, synthesize, update, ready, claim, execute, ac, complete, fail, block_for_architect, cancel, re_delegate, list, read, task, frontmatter.update | Blueprints, Intervención | N/P; aprobación humana separada E si falta |
| task | create, claim, run, update, complete, fail, list, read | Tareas | N/P; ejecución limitada |
| issue | create, list, read, update | Proyectos, Intervención | N/P; no inferir urgencia |
| session | bootstrap, context.get/set, handoff, resume, close, status, pulse.compact/gc | Agentes, Trazabilidad | N/P; aislar ejecución humana E |
| identity | get, switch, record, elevate | Agentes, Conocimiento | N/P; autenticación y confirmaciones |
| context | detect, full | Proyectos, Agentes | N/P; alcance de lectura |
| cortex | read, render, ref, corpus.list/query, entry.*, checkpoint, learn, learn.elevate, verify, patch, write, migrate, gc, restore_backup, validación/render diagram | Conocimiento, Gobierno, Trazabilidad | N/P; no CRUD raw indiscriminado |
| evidence | list, read, record | Trazabilidad | N/P; atribución y visibilidad |
| loop | register, list, activate, advance, complete, deactivate, remove, suggest, wake | Gobierno | N/P; comprobar permisos efectivos |
| skill | list, get, import, install, edit, record, evolve, convert | Conocimiento, Gobierno | N/P; contenido no confiable |
| timelog | project, query, summary, review, purge | Trazabilidad, Inicio | N/P; purga restringida |
| sync | run, reconcile | Gobierno | N/P; distinguir sync de proyecciones CLI |
| handler | list, how_to | Gobierno | N/P; catálogo vivo |
| setup | plantuml | Gobierno | N/P; opcional, no requisito de UI |

### 6.1 Contrato de cobertura exigible al equipo
Generar un manifiesto verificable a partir de `REGISTRY`: nombre canónico, alias MCP, esquema, tipo de operación (lectura/mutación/condicional), rol y política, contexto de ejecución, entidad/ámbito, efecto, UI route, acción visible, razón de exclusión si aplica y pruebas. Clasificar cada entrada como cubierta, cubierta indirectamente, deliberadamente no expuesta o pendiente. Nunca publicar automáticamente un formulario invocable solo porque el handler existe. Los handlers nuevos o desconocidos deben quedar no expuestos hasta revisión. Los metadatos de permisos y las descripciones pueden discrepar: validar contra el comportamiento real, especialmente operaciones aparentemente mutantes marcadas como lectura en documentación.

## 7. Métricas y observabilidad verificable

Todos los KPIs deben tener fórmula, alcance, denominador, fuente, ventana temporal, tratamiento de datos faltantes y prueba de reconciliación. No se infiere porcentaje de evolución del proyecto a partir de la mera existencia de tareas. Se propone mostrar conteos y ratios parciales por ciclo; los estados de tareas/criterios se normalizan exclusivamente mediante adaptador versionado.

| Indicador | Definición propuesta | Fuente / límite |
|---|---|---|
| Proyectos registrados | Número de IDs únicos en workspace | workspace.status / registro de proyectos |
| Ciclos por estado | Conteo de ciclos por estado nativo | cycle.list; no inventar categoría activo |
| Blueprints por estado | Conteo por estado observado | blueprint.list; ámbito y filtro |
| Tareas completadas | Tareas con estado nativo equivalente a done / total del alcance | task.list; no equivale a resultado aceptado |
| Criterios verificados | Criterios con verificación válida / criterios registrados | blueprint.read; excluir sin estado del numerador |
| Bloqueos | Entidades con estado de bloqueo nativo | blueprint/task/issue; evitar doble conteo |
| Pendientes humanos | Solicitudes explícitas abiertas y únicas | Proyección de gates; E si no hay registro suficiente |
| Actividad registrada | Eventos únicos por intervalo | PULSE/timelog; cobertura incompleta visible |
| Última actividad | Máximo timestamp válido del alcance | PULSE/timelog; no equivale a agente conectado |
| Tiempo registrado | Suma de intervalos válidos, sin duplicar solapamientos | timelog; no equivale a tiempo humano ahorrado |
| Lecciones vigentes | Entradas clasificadas como vigentes por política/estado | workspace/project.lessons y cortex; no contar candidatos |
| Reutilización | Aplicaciones explícitamente enlazadas a una lección | E si no hay eventos de aplicación |
| Evidencia comprobada | Elementos con resultado de verificación vigente / verificables | evidence + cortex.verify; hash no es autoría |
| Divergencias | Diferencias detectadas por operación de drift | CLI o adaptador aprobado; no monitorizar sin ejecutar |
| Participación por identidad | Eventos atribuibles a una identidad registrada | Sesión/PULSE; distinguir autenticación |
| Tokens y costo evitado | No disponible sin mediciones y baseline comparables | E; no estimar como ahorro real |
| Participación por harness | No disponible en registros descritos | E; atribución explícita y opt-in |

### 7.1 Reglas de representación
Cero significa conjunto consultado y vacío; «No registrado» significa ausencia de dato; «No disponible» significa capacidad ausente; «Parcial» significa lectura incompleta; «Desactualizado» significa snapshot anterior a la ventana definida. Los gráficos deben mostrar periodo, zona horaria, filtros y fecha de actualización. Usar UTC para almacenamiento/intercambio cuando sea compatible con el núcleo y hora local para presentación. Los porcentajes sin denominador se omiten. Los agregados de proyectos no mezclan datos con estados incompatibles entre versiones. Las tendencias permiten abrir los eventos concretos. No usar un índice de salud opaco; alertas accionables y factores explícitos primero.

## 8. Diseño de experiencia y sistema visual

La UI debe transmitir la misma identidad de ArqUX que el portal: estructura, continuidad, serenidad y precisión. No debe adoptar la apariencia de un template administrativo, una consola de logs o una presentación de marketing. El mapa visual del workspace es la referencia conceptual; las tablas y listas son herramientas de precisión complementarias, no sustitutos de las relaciones.

### 8.1 Composición y jerarquía
- Escritorio: navegación lateral plegable de 220–256 px, barra contextual superior, área principal fluida, panel de detalle contextual opcional de 360–420 px. Evitar navegación lateral duplicada. En pantallas estrechas, convertir navegación en menú y detalles en rutas o paneles completos.
- Inicio: primera lectura con estado del workspace, pendientes humanos y evolución de proyectos. Segunda lectura con actividad, evidencia y aprendizaje. Tercera lectura mediante detalle progresivo. Una llamada principal por sección, no una cuadrícula de botones equivalentes.
- Proyecto: cabecera con objetivo y ciclo seleccionado; pestañas persistentes; flujo visual de evolución; detalle de entidad en panel o página. Mantener breadcrumb y filtros al volver.
- Vista Relaciones: SVG nativo para relaciones explícitas; nodos identificables, leyenda, encuadre y vínculo a la entidad; sin lienzo continuo. Los inventarios son la vista primaria de colecciones y los gráficos de negocio usan su propio contrato. No animar continuamente todos los nodos ni depender solo del color. Para muchos elementos, agrupar, filtrar y paginar bajo demanda.
- Gráficos: barras para comparación, líneas para tendencias, timelines para secuencias, distribuciones para estados. Evitar donuts decorativos y porcentajes de salud opacos. Mostrar cero, ausencia y error como estados diferentes.

### 8.2 Tokens de diseño y continuidad de marca
Los tokens reales de color y tipografía fueron consultados en `preliminar-b/assets/style.css` y se establecen en §8.6. Las asignaciones funcionales y medidas son decisiones de diseño propuestas. Congelar la revisión de los assets y comprobar licencias y contraste antes de distribuir. El verde identifica la marca y verificación positiva; el ámbar, atención y acción humana principal. Los estados requieren icono y texto, no solo color.

| Token | Requisito propuesto |
|---|---|
| Tipografía | Reutilizar familia del portal si es legible para uso sostenido; fallback local sin red |
| Espaciado | Escala 4, 8, 12, 16, 24, 32, 48 px; ritmo consistente |
| Bordes | Radios moderados de 8–12 px; contornos sutiles; sin sombras invasivas |
| Iconografía | SVG coherente, trazo uniforme, etiquetas en acciones no evidentes |
| Movimiento | Transiciones breves de 120–220 ms, prefer-reduced-motion; nada imprescindible animado |
| Densidad | Modo cómodo predeterminado; compacto para tablas extensas |
| Temas | Claro y oscuro, preferencias locales; validar contraste en ambos |
| Estados | Icono + texto + color; foco visible; mensajes de error específicos |

### 8.3 Lenguaje y microinteracciones
Usar nombres completos y lenguaje del portal: proyecto, ciclo, criterio, evidencia, contexto, decisión, lección, espacio de trabajo. Mostrar el término técnico original en detalle o glosario (Blueprint, CORTEX, PULSE, HCORTEX). «Revisar evidencia» no equivale a «Aprobar resultado»; «Cerrar ciclo» debe describir efectos. Acciones destructivas deben identificar entidad y consecuencia, no recurrir a un genérico «¿Estás seguro?». Una acción sin efecto real no tendrá botón operativo. El usuario debe ver qué hará una confirmación y qué no hará.

| Estado de UI | Comportamiento |
|---|---|
| Cargando | Esqueleto breve; mantener navegación; indicar consultas largas |
| Vacío | Explicar si no hay datos y ofrecer próximo paso autorizado |
| Parcial | Mostrar dominios disponibles y fallidos; permitir reintento localizado |
| Bloqueado | Identificar razón, política y acción posible; sin deshabilitado inexplicable |
| Error | Código seguro, descripción humana, correlación y remedio |
| Conflicto | Conservar edición no aplicada; mostrar diferencia y refrescar antes de confirmar |
| Desconectado | Mostrar snapshot como desactualizado; deshabilitar mutaciones |
| Éxito | Confirmar solo tras resultado nativo y relectura; enlace al registro |

### 8.4 Accesibilidad y ergonomía
Objetivo WCAG 2.2 AA como criterio de diseño propuesto, no certificación. Navegación completa con teclado, orden de foco coherente, foco al abrir/cerrar diálogos, escape para cancelar, etiquetas de controles, títulos semánticos, anuncios accesibles de cambios críticos y alternativas textuales para mapas y gráficos. No depender de hover, gestos, movimiento ni color. Mantener lectura a zoom 200%, reflow en 320 CSS px cuando sea razonable y scroll horizontal solo en tablas/diagramas necesarios. Objetivo de contraste 4,5:1 en texto normal y 3:1 en componentes relevantes. Formatos locales de fecha y número; preparar i18n ES/EN sin concatenar frases traducidas. No cargar tipografías o iconos desde CDN en ejecución.

### 8.5 Mandato de diseño: Workbench First / Entity Navigation (normativo)

> **v0.4 (2026-12-04).** Adaptado al workbench. Fuente: V4-PORT §1-3.

**VF-001 — El workbench por entidad es la interfaz primaria del producto; la representación gráfica es una vista acotada.** La navegación, comprensión y análisis se organizan alrededor de entidades, inventarios, vistas y relaciones explícitas. Un módulo que solo entregue un formulario CRUD sin contexto, procedencia ni navegación incumple esta especificación; una tabla o inventario bien diseñado no incumple nada por serlo. La accesibilidad y la honestidad de los datos tienen precedencia sobre la estética: no se obliga a usar grafos cuando la relación no existe o cuando un gráfico perjudica la lectura exacta.

**VF-002 — Una imagen debe responder una pregunta y permitir actuar.** Todo objeto visual representa una entidad, conjunto, estado, relación o métrica identificable. Un indicador conduce a sus registros; un nodo conduce a su entidad; una arista conduce a su relación y procedencia. Las ilustraciones decorativas del portal no sustituyen datos vivos. La pantalla debe responder qué ocurre, dónde, por qué (si está registrado), qué puedo hacer y cómo regresar.

**VF-003 — Una entidad, varias vistas.** La entidad gobernada es la raíz de exploración; cada entidad ofrece Resumen, Relaciones y Fuente. La vista Relaciones conserva la gramática visual y los identificadores, y es acotada por diseño. El usuario cambia de vista sin perder la entidad ni el contexto. La búsqueda, el teclado, la ruta directa y el inventario son superficies equivalentes.

**VF-004 — El humano no aprende el esquema interno para poder operar.** Usar preguntas, verbos, nombres de entidades y consecuencias. Exponer sigilos, nombres de handlers, hashes, payloads y detalles técnicos únicamente cuando sean pertinentes, en el inspector o modo técnico. No traducir los estados nativos de modo ambiguo: conservar el valor original en el inspector.

**VF-005 — Cada módulo es completo en su ciclo.** Debe permitir descubrir, comprender, explorar, decidir o ejecutar cuando corresponda, comprobar el efecto y regresar al contexto. Una capacidad ausente se explica; no se simula. La visión integral no equivale a ofrecer indiscriminadamente todos los handlers como botones.

**VF-006 — La navegación frecuente se resuelve en tres interacciones o menos desde su contexto.** El recorrido global completo puede requerir más niveles; se mide por tarea y no se elimina una confirmación necesaria para cumplir una cuota. Objetivo: 90% de participantes de prueba reconocen la entidad, estado y próximo paso en 5 segundos; 90% de tareas frecuentes se completan sin ayuda. No se declara cumplimiento hasta medirlo. El 70/20/10 (visual/texto estructurado/registros) es orientación para el área operativa, no un cálculo rígido de píxeles ni excusa para reducir legibilidad.

**VF-007 — Ningún gráfico inventa verdad.** Las relaciones explícitas del protocolo se distinguen de agrupaciones de presentación; los vínculos inferidos no se presentan como hechos. Ausencia, error, cero y obsolescencia son estados diferentes. No se calculan porcentajes DIV sin denominador observable y método aprobado. Ningún número ficticio se muestra fuera de fixtures claramente rotulados.

### 8.6 Sistema visual normativo y tokens de marca

Fuente consultada: `arqux-landing/preliminar-b/assets/style.css` y estilos inline de `es/index.html`. Se han extraído los valores literales siguientes; las asignaciones semánticas de aplicación, tamaños y densidades constituyen nuevas decisiones de diseño. Fijar revisión exacta antes de distribuir los assets. Reutilizar el logo oficial, sin reinterpretar su forma. Empaquetar localmente los recursos licenciados; no usar CDN.

| Token CSS del portal | Valor | Uso de UI obligatorio |
|---|---|---|
| ink-950 | #0A1420 | texto primario claro; fondo oscuro |
| ink-900 | #101F2C | superficie oscura |
| ink-800 | #192B38 | panel elevado oscuro |
| ink-700 | #22394A | borde y separadores oscuros |
| paper-100 | #FAF9F5 | fondo claro |
| paper-200 | #F3F1EA | fondo secundario claro |
| mist-300 / 500 | #DCE2E3 / #B6C0C5 | texto secundario oscuro y separadores claros según contraste |
| slate-600 / 700 / 800 | #596772 / #48545F / #39434E | texto secundario claro |
| green-600 | #167A55 | identidad institucional, verificación positiva |
| teal-400 / 500 / 600 | #61D9C6 / #2E9C8B / #1F7A6B | conexiones, foco contextual; ajustar según tema |
| amber-500 / 700 / 900 | #FFB547 / #D77A00 / #8A4B00 | atención humana, acción principal; texto oscuro sobre ámbar claro |
| red-600 | #A83C42 | error, fallo, bloqueo explícito |
| sans / mono | IBM Plex Sans / IBM Plex Mono | texto humano / IDs, hashes y artefactos técnicos |

El tema claro será el predeterminado cuando no exista preferencia del sistema; el oscuro respeta preferencia local. El mapa tiene superficie cálida clara u oscura neutra, no fondo cuadriculado dominante. Superficies claras de panel #FFFFFF como token añadido; no utilizar blanco puro como fondo global. Contraste se valida sobre pares reales; no usar verde o ámbar como texto pequeño si no cumple. El acento ámbar identifica acción humana primaria, no todas las selecciones; selección de entidad usa contorno teal de 2 px más indicador textual. Estado verificado usa check + verde; en curso usa icono de actividad + teal; pendiente usa reloj + gris; atención humana usa icono mano + ámbar; fallo usa alerta + rojo; desconocido usa interrogación y borde discontinuo. El significado se mantiene entre pantallas y temas.

**Escala de UI:** 14 px texto operativo, 16 px lectura principal, 12 px metadatos, 20 px encabezado de módulo, 28–32 px título de vista, 28–36 px KPI. No reducir etiquetas de mapas por debajo de 12 px a escala legible; al alejar se sustituyen por agregados. Fuente mono solo para información técnica. Interlineado 1.45–1.6. Peso 400/500/600/700. Espaciado 4/8/12/16/24/32/48; radio nodo 12, panel 14, control 10, etiqueta 999. Borde 1 px, sombra baja solo panel flotante. Iconos SVG de trazo 1.75–2 px, 20 px nominal, 24 px en nodos. Sin emojis como iconos del producto. Área interactiva objetivo 44×44 px. Animación de selección 150 ms, expansión 220 ms, reencuadre 250 ms máximo; sin pulsaciones continuas excepto señal transitoria de actividad con fecha real. `prefers-reduced-motion` elimina animación y desplazamiento interpolado.

### 8.7 Shell común: composición que no cambia al navegar

> **v0.4 (2026-12-04).** Adaptado: sidebar + pestañas + contenido + inspector. Fuente: V4-PORT §1-3.

A 1440×900, sidebar de 224 px plegable a 64, barra de pestañas sobre el contenido, área de trabajo flexible y un inspector de 360 px abierto bajo demanda. La barra contiene logo, workspace, breadcrumb, búsqueda global, estado de conexión y actualización; el sidebar tiene Inicio, Proyectos, Mi intervención, Agentes, Conocimiento, Trazabilidad y Gobierno, en ese orden. Mi intervención muestra contador solo si se ha obtenido correctamente. Cada módulo tiene título, pregunta breve, filtros relevantes y máximo una acción primaria. El contenido ocupa el área disponible, no queda relegado a una tarjeta de 200 px. No replicar la navegación del portal comercial. La navegación persistente es el sidebar; las entidades se abren en pestañas.

```text
┌ ArqUX ─ Workspace local ─ Proyecto / Ciclo / Entidad ─ Buscar… ─ Conectado ┐
│ Inicio         │ [Entidad 1 ×] [Entidad 2 ×] [+]                          │
│ Proyectos      │ ← →  Breadcrumb canónico     [Resumen|Relaciones|Fuente]  │
│ Mi intervención│                                                          │
│ Agentes        │            CONTENIDO / INVENTARIO        INSPECTOR       │
│ Conocimiento   │      filas con procedencia y estado      estado / origen  │
│ Trazabilidad   │      paginación, filtros, búsqueda        acciones válidas │
│ Gobierno       │                                                          │
└────────────────┴─────────────────────────────────────────────────────────┘
```

A 1024 px el sidebar se pliega; el inspector se superpone sin desplazar la entidad y se cierra con Escape. A 768 px, sidebar como menú, una columna, contenido a ancho completo y detalle como ruta completa. A 320 CSS px, acciones reordenadas, no scroll horizontal de página; la vista Relaciones puede desplazar su propio viewport y siempre dispone de inventario. No recortar información imprescindible. En pantallas grandes no estirar textos de detalle más de 75 caracteres por línea. Mantener pestaña, vista y filtros al retroceder. Cambiar de workspace descarta contexto visual incompatible tras confirmación si hay edición pendiente.

### 8.8 Gramática de diagramas y grafos

> **v0.4 (2026-12-04).** Aplicable a la vista Relaciones y a los gráficos de negocio; no describe un lienzo continuo. Fuente: V4-PORT §3.

| Entidad | Forma primaria | Contenido mínimo del nodo | Enlaces autorizados |
|---|---|---|---|
| Workspace | contenedor con esquinas redondeadas y logo | nombre, estado de lectura | contiene proyectos, identidades, conocimiento |
| Proyecto | tarjeta rectangular de 180–240×80–112 | nombre, ciclo, señal de intervención | ciclos, contexto, conocimiento registrado |
| Ciclo | anillo o carril DIV con título | objetivo breve, estado nativo | blueprints, manifest, sello |
| Blueprint | rectángulo con icono documento | ID, objetivo, estado | tareas, AC, evidencia, dependencias explícitas |
| Tarea | rectángulo compacto | ID, verbo/objetivo, estado | blueprint, criterio, incidencia, evidencia |
| Criterio | rombo solo en gates de flujo; tarjeta en grafo | condición, resultado | tarea/contrato y prueba asociada |
| Evidencia | tarjeta documento con icono huella | ID, tipo, estado de validación | entidad de origen, artefacto autorizado |
| Decisión | tarjeta con bifurcación en flujo | criterio acordado, alcance, vigencia | contrato, política, registro |
| Identidad | círculo con icono persona/agente y etiqueta | nombre, rol, autenticación | contrato, sesiones y asignaciones registradas |
| Sesión | segmento temporal con inicio y final si existe | ID, identidad, última actividad | eventos y contexto |
| Lección / conocimiento | tarjeta redondeada con icono semántico | título, ámbito, estado real | origen, revisión, aplicación registrada |
| Política | tarjeta escudo | regla, nivel, alcance | entidad afectada, gate, fuente |
| Incidencia | tarjeta alerta | título, gravedad si consta, estado | entidad explícitamente afectada |
| Skill / loop | tarjeta herramienta / ciclo | nombre, versión o etapa | identidad, procedimiento o eventos registrados |

Arista sólida: relación explícita verificable. Flecha: dirección semántica documentada (p. ej. evidencia de tarea); línea sin flecha: pertenencia o asociación simétrica. Discontinua: agrupación de presentación o vínculo hipotético, con etiqueta; nunca usarla para esconder una relación desconocida. Aristas de contexto no son aristas de ejecución. Etiquetas breves: «contiene», «verifica», «se origina en», «aplica», «bloquea» solo con evidencia. La leyenda se adapta a tipos visibles, no se oculta en tooltip. Trazado ortogonal con esquinas redondeadas o curvas suaves; evitar cruces, jamás atravesar nodos. No representar jerarquía como grafo force-directed aleatorio: layout estable por capas para contención y flujos; radial para exploración de conocimiento con foco; timeline para tiempo. Posiciones deterministas por ID y orden de origen; refrescar datos no debe reorganizar nodos existentes sin necesidad.

**Interacción común:** clic/tap selecciona y abre inspector; doble clic no es requisito, botón «Explorar» o Enter abre foco; clic sobre arista muestra tipo, origen y evidencia. Expandir vecinos un salto por acción, con contador de restantes. Zoom entre 0.35 y 2.0, botones ±, encuadrar, restablecer, teclado +/−; pan por fondo o espacio+arrastre y botones de desplazamiento accesibles. Rueda normal desplaza página/panel; zoom solo con modificador o modo explícito. Escape cierra inspector y devuelve foco. Foco por teclado se mueve en orden lógico y Tab no queda atrapado. No depender de arrastre. Al seleccionar un nodo se destacan sus vecinos y se atenúan los demás sin desaparecer. Mostrar minimapa cuando el lienzo exceda dos viewports, más indicador de escala; opcionalmente ocultarlo en vista estrecha. Al cambiar de foco se conserva una ruta de regreso y el snapshot de cámara anterior.

**Escala y densidad:** arranque con máximo 24 nodos visibles y 40 relaciones como presupuesto de diseño, ampliable de forma explícita hasta 80/160 por vista si se cumplen benchmarks. Si se supera, agrupar por tipo/ámbito/estado y mostrar cantidad real; no truncar silenciosamente. Los grupos llevan conteo y botón expandir. Los IDs de nodos son compuestos y estables. Una relación sin destino accesible se muestra como referencia no disponible sin revelar contenido privado. Para ciclos grandes usar carriles agrupados, dependencias por capas y lista paginada. Evitar descargar todos los artefactos para dibujar un mapa.

### 8.9 Biblioteca de patrones obligatorios

> **v0.4 (2026-12-04).** Los patrones de mapa continuo se reinterpretan para la vista Relaciones y los gráficos; el inventario es la vista primaria de colecciones. Fuente: V4-PORT §3.

| Patrón | Uso | Conducta exigida | Uso prohibido |
|---|---|---|---|
| P01 mapa de contención | workspace, proyectos | expandir/contraer, mantener raíz, foco | inferir dependencia entre proyectos por proximidad |
| P02 flujo por carriles | ciclos, tareas, loops | estado nativo por nodo, gates, retorno | hacer pasar todas las tareas por estados inexistentes |
| P03 mapa radial focal | blueprint, aprendizaje, identidad | ramas ordenadas, un salto inicial, inspector | grafo global de cientos de nodos sin agrupación |
| P04 trazabilidad dirigida | decisiones, evidencias | recorrido upstream/downstream, relación verificable | rellenar huecos con enlaces supuestos |
| P05 timeline | sesiones, actividad, journal | zoom temporal, orden estable, rango y zona | interpretar ausencia de evento como inactividad demostrada |
| P06 KPI accionable | inicio, módulos | valor, unidad, periodo, fuente, drill-down | contadores aislados sin denominador |
| P07 distribución | estados de tareas y criterios | barras apiladas con valores, filtros | donut sin etiquetas o salud sintética |
| P08 revisión guiada | intervención, cambios | motivo → contexto → preview → confirmar → resultado | confirmación genérica o éxito optimista |
| P09 comparación de versiones | contratos, políticas, drift | antes/después, diferencias, origen | reemplazar fuente por diff no verificable |
| P10 lectura de precisión | evidencia, tablas y CORTEX | fuente autorizada, búsqueda, copia segura | editor raw de gobierno, volcado de secretos |
| P11 onboarding por entidad | inicio sin workspace | etapas reales, estado y próximo paso | auto-init o wizard que oculte consecuencias |

### 8.10 Especificación visual por pantalla (histórico)

> **v0.4 (2026-12-04).** Histórico (superseded 2026-11-28): los modelos de pantalla basados en mapas fueron reemplazados por el workbench. Los modelos vigentes son V4-PORT §1 y la implementación V6; se conserva esta sección como antecedente de diseño. Fuente: V4-PORT §3 y CIERRE-V6 §1.

Los siguientes modelos describen la versión anterior y no constituyen obligación de implementación. Se conservan para trazabilidad de las decisiones de composición, estados y honestidad de datos que siguen aplicando.

#### UI-01 — Inicio: observatorio integral del workspace

Pregunta: «¿Cómo evoluciona mi espacio de trabajo y dónde hace falta mi criterio?». Orden vertical fijo: cabecera contextual, cinco KPIs (proyectos, ciclos abiertos, tareas por estado, intervención, aprendizaje vigente), mapa central del workspace, dos bandas inferiores (actividad temporal y flujo de aprendizaje). En primer viewport mostrar los KPIs, mapa y resumen de intervención. El lienzo principal dispone de proyectos con propósito corto, ciclo activo y estado real, aprendizaje común debajo y agentes/identidades registrados a un lado cuando sus vínculos consten. No representar harnesses como agentes ni conexiones vivas sin telemetría.

```text
[ 3 proyectos ] [ 2 ciclos abiertos ] [ 8/12 tareas done ] [ 2 decisiones ] [ 4 lecciones ]
                    WORKSPACE
               ┌────────┼────────┐         REQUIERE TU CRITERIO
             ArqUX      Demo     NEX        ◇ BLP-004 · bloqueo
              D/I/V     D/I/V    D/I/V      ◇ Lección · revisión
               └────────┼────────┘         [Ver intervención]
                    Conocimiento
   Actividad registrada ▂▃▁▅▃▆▅            Hallazgo → Revisión → Incorporación
```

Los KPIs abren un conjunto filtrado y reversible; los proyectos abren UI-02 detalle; el aviso de intervención abre el expediente UI-06; seleccionar barra temporal filtra eventos UI-09. La lectura del workspace se obtiene del núcleo y las métricas de agregación del capítulo 7. En carga parcial cada región mantiene su resultado independiente. Si cero proyectos, el canvas muestra workspace → Incorporar proyecto y la acción autorizada; si no inicializado, UI-11. AC-V01: desde Inicio, usuario identifica un proyecto bloqueado, abre causa y vuelve al mismo encuadre en ≤3 acciones, sin contar confirmaciones.

#### UI-02 — Proyectos: mapa mental del espacio y proyecto focal

Entrada: mapa de contención con workspace raíz y grupos de proyectos, no tabla de catálogo. Filtros: búsqueda, estado, presencia de incidencias, actividad registrada; opción «Lista» mantiene selección. Cada proyecto muestra nombre, ciclo actual, última actividad y señal explícita de atención. Selección abre resumen; explorar cambia foco a proyecto. Detalle presenta nodo central Proyecto con ramas: objetivo/contexto, ciclos, contratos, decisiones, incidencias, evidencia, aprendizaje; el ciclo actual destaca con carril DIV. No vincular proyectos por similitud de nombres.

```mermaid
flowchart LR
  W[Workspace] --> P[Proyecto Demo]
  P --> C[Ciclo actual]
  P --> H[Ciclos anteriores]
  P --> K[Contexto y decisiones]
  P --> I[Incidencias]
  P --> L[Lecciones registradas]
  C --> B[Blueprints]
  B --> T[Tareas]
```

Interacciones: mapa → proyecto → ciclo; filtro conserva cámara; seleccionar grupo muestra cantidad y contenido; incorporación con preview y permiso; desvincular exige explicar que no es borrado. Estado de lectura desconocido no equivale a proyecto inactivo. Fuentes: workspace.status, project.status, cycle.list, blueprint.list, issue.list, project.lessons, según firmas verificadas. AC-V02: navegar a ciclo histórico y regresar manteniendo proyecto y filtro; no dibujar relaciones ausentes.

#### UI-03 — Ciclos: evolución y condiciones de cierre

Entrada: carril Definir → Implementar → Verificar con tres zonas, no tres estados inventados. Encabezado muestra manifest, objetivo, estado nativo y selector de ciclo. En cada zona representar objetos pertinentes (definición del manifest/contratos; ejecución de tareas; AC/evidencias), conservando un único ID aunque se referencie en varias zonas. A la derecha, panel de condiciones de cierre: satisfechas, pendientes, desconocidas. Debajo, timeline de hitos y sello si existe. Dependencias se muestran solo cuando están registradas.

```text
CYCLE-01 · Objetivo: resultado verificable            Estado nativo: …
┌ DEFINIR ─────────┐  ┌ IMPLEMENTAR ─────┐  ┌ VERIFICAR ─────────┐
│ Manifest         │→ │ BLP-001          │→ │ AC-01 ✓ evidencia   │
│ BLP-001 contrato │  │ T-001 / T-002    │  │ AC-02 ? pendiente   │
└──────────────────┘  └──────────────────┘  └─────────┬──────────┘
                        incidencia registrada ←────────┘
Condiciones de cierre [2 satisfechas] [1 pendiente] [Ver origen]
```

Seleccionar un AC abre su fuente y resultado; seleccionar tarea abre UI-05; cerrar abre P08, muestra manifest, condiciones y efectos, invoca capacidad autorizada y relee sello. Si faltan condiciones no se permite cierre simulado; si el handler rechaza, se conserva estado. Reabrir solo si la versión lo soporta y autoriza. AC-V03: explicar por qué un ciclo no se puede cerrar directamente desde la condición fallida; regreso al punto de trabajo.

#### UI-04 — Blueprint: contrato navegable

Entrada: mapa focal radial del contrato con objetivo central, seis lentes (Identidad, Contrato, Contexto, Decisión, Ejecución, Evidencia) como filtros de lectura; ramas de secciones derivadas de la plantilla instalada. No asumir correspondencia uno-a-uno de lentes y secciones. El panel superior muestra madurez, estado nativo y próximo paso según el núcleo. En ejecución, un subgrafo de tareas y criterios se despliega bajo el contrato. Inspector permite leer sección HCORTEX o representación humana, con enlace a fuente. Edición guiada por `blueprint.synthesize` y sección autorizada, no un formulario gigante ni editor raw.

```mermaid
flowchart TD
 B[BLP-004: objetivo] --> S[Secciones del contrato]
 B --> R[Responsable y límites]
 B --> T[Plan de tareas]
 B --> A[Criterios de aceptación]
 A --> E[Evidencia registrada]
 T --> I[Incidencia explícita]
```

Acción primaria según estado y permisos: completar definición, presentar a revisión, reclamar, revisar criterio, resolver bloqueo o cerrar según contrato real. No traducir complete como aprobación humana independiente. Para borrador, mostrar próximo campo y avance de secciones únicamente si hay recuento verificable. Preview antes de acciones irreversibles, control de versión y lectura de resultado. AC-V04: usuario localiza un criterio desde mapa y evidencia asociada sin leer todas las secciones; una sección no permitida no se edita ni vía API.

#### UI-05 — Tareas e incidencias: trabajo y obstáculos

Entrada de tareas: carriles por estados nativos disponibles, agrupados por blueprint, más vista dependencias cuando existan. No implementar drag-and-drop que cambie estados como tablero Kanban genérico. La interacción primaria es seleccionar tarea → inspector → acción válida. Cada nodo muestra ID, verbo/objetivo, estado y señales de evidencia/incidencia. En detalle, secuencia procedimiento → resultados → criterios → evidencias; los pasos no registrados no se marcan como ejecutados. Diferenciar `task.run` limitado de trabajo externo del agente. Incidencias se muestran en un mapa focal de impacto explícito y un filtro de asuntos sin vínculo.

```text
[Pendientes]      [En ejecución]       [Completadas]       [Bloqueos]
 T-003             T-002                T-001 ✓             I-001 !
                    └─ criterio AC-02  └─ E-001             └─ T-002 (si consta)
```

Acciones: crear/actualizar, reclamar, ejecutar operación nativa permitida, completar/fallar, crear/actualizar incidencia. No usar arrastre para ejecutar ni ofrecer shell. AC-V05: estado completado sin prueba se ve distinto de verificado; seleccionar incidencia muestra afectación documentada y causa, no una supuesta dependencia.

#### UI-06 — Mi intervención: centro de criterio humano

Entrada: bandeja visual agrupada por motivo (decisión explícita, sugerencia, diagnóstico), con tarjetas accionables en lugar de tabla. Cada tarjeta tiene entidad, razón, antigüedad si registrada, efecto y política. Orden: bloqueos que requieren intervención explícita, luego otras solicitudes por fecha; no inventar urgencia ni prioridad. Seleccionar una tarjeta abre expediente: decisión central, rama izquierda antecedentes y fuente, derecha consecuencias y acciones autorizadas, abajo evidencia y preview. La decisión y su resultado se muestran como secuencia de eventos si el núcleo los registra.

```mermaid
flowchart LR
 C[Contexto y evidencia] --> D{Tu criterio requerido}
 P[Política / alcance] --> D
 D --> V[Previsualizar efecto]
 V --> A[Confirmación autorizada]
 A --> R[Resultado releído + registro]
```

Botón ámbar solo para acto permitido; mostrar denegación y su razón. Si no existe acto de aprobación persistente, no ofrecer aprobación: tarjeta informativa con indicación de capacidad faltante. Las sugerencias no se mezclan en KPI de decisiones. Hash de preview y revisión ligados a confirmación cuando proceda. AC-V06: resolver una revisión real siguiendo expediente; cambio concurrente invalida preview; ningún clic de mapa muta estado.

#### UI-07 — Agentes, identidades y sesiones

Entrada: mapa radial de identidades del workspace agrupadas por roles efectivos cuando se conocen; nodos con nombre, contrato y tipo de autenticación. A la derecha timeline de sesiones registradas, con filtros por identidad y proyecto. Identidades disponibles, sesiones registradas y conexiones activas son magnitudes distintas. Seleccionar identidad abre contrato, axiomas, límites, skills y sesiones asociadas; elegir sesión enfoca checkpoints, PULSE, contexto y handoff registrado. Las relaciones hacia proyectos solo aparecen con vínculo explícito.

```text
Identidades → Alfred (rol declarado) ─ Sesión SES001 ─ Proyecto Demo
           → Heimdall (rol declarado) ─ Sesión SES002 ─ Proyecto Demo
           → Jarvis  (sin sesión registrada)
Timeline:  SES001 ─ checkpoint ─ handoff       SES002 ─ evento
```

No mostrar avatares humanos inventados ni logos de harness como si identificaran sesiones. Integración por harness se consulta UI-10. Switch/handoff es operación del contexto agéntico autorizado, no selector de autoridad humana. AC-V07: al cambiar identidad del agente, la UI conserva principal humano; mapa no atribuye a harness un evento sin dato.

#### UI-08 — Conocimiento: memoria y aprendizaje transversal

Entrada: mapa radial centrado en workspace o proyecto, agrupado por ámbitos y tipos nativos. Filtros por fuente, tipo, revisión, vigencia y periodo. Banda superior de embudo de aprendizaje: hallazgo → revisión → incorporación → reutilización registrada; cada etapa muestra magnitud solo si el núcleo permite calcularla. Mapa focal de lección muestra origen, criterio, evidencia, revisión, ámbitos y aplicaciones registradas. Las aristas de reutilización no se deducen por similitud semántica. Si existe búsqueda de corpus, resultados se presentan como candidatos de consulta, no vínculos confirmados.

```mermaid
flowchart LR
 T[Tarea de origen] --> H[Hallazgo registrado]
 H --> R[Revisión según política]
 R --> L[Lección incorporada]
 L --> K[Contexto disponible]
 K -. disponibilidad no equivale a uso .-> P[Proyecto siguiente]
```

Al elevar, mostrar propuesta, alcance, diferencia, política y dry-run/confirm_hash cuando corresponda. No convertir lección en regla ni afirmar uso futuro. Vista de precisión HCORTEX/CORTEX autorizada en inspector. AC-V08: recorrer desde lección a tarea origen y desde aplicación registrada a lección; si no se registra aplicación, mostrar «No registrado» sin inventar arista.

#### UI-09 — Trazabilidad: del resultado al criterio

Entrada: timeline con filtros por ámbito, evento, identidad y periodo, más grafo dirigido de procedencia de la entidad focal. El timeline y el grafo se sincronizan por selección. Inspector muestra evento, timestamp, fuente, evidencia, integridad, firma cuando exista y límites de interpretación. Un detalle de sello muestra árbol de artefactos y resultados de verificación; no se confunde sello con auditoría independiente.

```mermaid
flowchart RL
 E[Evidencia E-001] --> T[Tarea T-001]
 T --> B[Blueprint BLP-001]
 B --> C[Ciclo CYCLE-01]
 C --> P[Proyecto Demo]
 B --> D[Decisión registrada]
```

Acciones: verificar, filtrar, consultar, exportar si disponible con redacción por defecto. Si falta relación, detener recorrido y explicar qué referencia no consta; no completar cadena de forma artificial. Verificación de hash, firma y autoría son campos separados. AC-V09: recuperar criterio desde evidencia mediante relaciones reales, identificar un hash inválido y confirmar que no queda verde en snapshot posterior.

#### UI-10 — Gobierno: mapa de autoridad y capacidades

Entrada: mapa radial de gobierno con centro «Criterio del workspace» y seis ramas: políticas/axiomas, identidades/permisos, skills, loops VAMOS, integraciones, salud/configuración. Cada rama abre su propio lienzo, no una pestaña de tabla. En políticas: mapa de alcance workspace/proyecto/identidad, fichas con CODE/PROMPT/HUMAN y vigencia real; mostrar conflictos solo si detectados. En identidades: matriz de acceso complementaria de precisión, mapa rol → capacidades → restricciones; no inferir permisos por color. En skills: catálogo visual por función y relación a procedimientos, detalle de versión, instalación/evolución autorizada. En loops: diagrama circular con etapas reales y estado de avance, controles acordes a semántica auditada; no usar un ciclo ficticio para todos los loops. En integraciones: mapa fuente de instrucciones → cuatro destinos nativos documentados y estado de sincronía/drift si comprobado; no confundir compatibilidad reportada con conexión efectiva. En salud: diagrama de componentes MCP, HTTP, codec y almacenamiento con estado de diagnóstico y momento de prueba.

```text
                         [Políticas y axiomas]
                 [Permisos]         [Skills]
                         CRITERIO
                 [Integraciones]    [Loops]
                         [Salud y configuración]
```

Acciones de impacto (purga, migración, restauración, cambio de política) requieren expediente P08 con alcance y efecto, solo si existe capacidad aprobada. Diagnósticos no mutan; reparar requiere decisión separada. AC-V10: distinguir regla de instrucción y gate humano; abrir destino de proyección y revisar drift; no ejecutar shell genérico ni mostrar secretos. Auditar permisos reales de loops y operaciones condicionales antes de exponerlas.

#### UI-11 — Incorporación y diagnóstico: del primer arranque al primer resultado

Entrada: mapa de pasos verificables: detectar raíz → comprobar versión → inicializar/adoptar con autorización → incorporar proyecto → verificar conexión → abrir primer ciclo. Cada paso tiene estado obtenido, explicación y acción autorizada. En un workspace existente saltar pasos satisfechos, sin repetir inicialización. Mostrar por separado UI HTTP accesible y MCP conectado; navegador abierto no demuestra conexión de un agente. Diagnóstico presenta causa concreta, comandos documentados copiables cuando no exista operación UI y resultado de comprobación. Nunca pedir token de proveedor ni escanear rutas fuera de raíz autorizada.

```mermaid
flowchart LR
 A[Detectar workspace] --> B[Comprobar versión]
 B --> C{Inicializado}
 C -->|No| D[Consentimiento explícito]
 D --> E[Inicializar]
 C -->|Sí| F[Seleccionar proyecto]
 E --> F
 F --> G[Verificar conexión]
 G --> H[Primer ciclo]
```

AC-V11: usuario nuevo distingue versión instalada y estado MCP, incorpora proyecto con autorización y llega al mapa; al cerrar proceso se explica desconexión sin prometer servicio persistente.

### 8.11 Modelo de trabajo integral reproducible (fixture, no datos reales)

El equipo construirá un workspace temporal llamado `Demo UX` con dos proyectos, A y B, un ciclo actual y uno histórico, dos blueprints (uno bloqueado para Arquitecto, otro en curso), tareas con estados válidos, criterios con y sin evidencia, una sesión con checkpoint, una lección candidata y una lección incorporada. El fixture incluirá un registro de vínculo de reutilización solo si la versión lo soporta, un fallo de integridad controlado en una copia y una operación sin permiso. Crear artefactos mediante el protocolo o fixtures de pruebas soportados, nunca editar el workspace productivo. Las cifras se calcularán del fixture, no se codificarán en HTML.

| Paso de trabajo | Acción visual | Resultado observable / prueba |
|---|---|---|
| 1 | Inicio → seleccionar proyecto A | mapa focal, raíz y selección conservadas |
| 2 | abrir ciclo → contrato | objetivo, manifest, estado nativo y secciones disponibles |
| 3 | elegir criterio de aceptación | inspector muestra condición y origen; prueba o ausencia explícita |
| 4 | volver a contrato → revisar bloqueo | expediente de intervención con motivo y política |
| 5 | previsualizar acción permitida | efecto y revisión actual, sin mutar |
| 6 | confirmar como principal humano autorizado | respuesta nativa, relectura, evento atribuible si soportado; si no hay acto nativo, bloqueo de implementación |
| 7 | observar ejecución externa o tarea nativa permitida | actualización de estado registrada, sin simular agente |
| 8 | abrir evidencia → verificar | resultado real, distinguir hash y autoría |
| 9 | revisar condiciones de cierre | cierre solo si el núcleo lo admite; sello accesible |
| 10 | revisar candidato de aprendizaje | propuesta, fuente, política, preview y confirmación aplicable |
| 11 | abrir proyecto B desde conocimiento | mostrar disponibilidad o vínculo de uso real, no confundirlos |
| 12 | nueva sesión, mismo workspace | continuidad registrada; regresar a origen de criterio |

Escenario alternativo A: dos procesos operan sobre el mismo contrato; la revisión humana se vuelve obsoleta antes de confirmar. Debe aparecer diferencia, no éxito. Escenario B: el agente cambia a auditor mientras el humano explora. La identidad humana y sus capacidades no cambian. Escenario C: se corta stdio durante lectura; la vista señala desconexión y deshabilita mutaciones. Escenario D: un proyecto tiene 5000 tareas; el grafo agrupa por ámbito y estado, búsqueda enfoca la tarea exacta sin cargar todas las evidencias. Escenario E: no existen relaciones de evidencia; el usuario ve una referencia faltante, no un camino fabricado.

### 8.12 Contrato de datos para una experiencia visual estable

El backend ofrece proyecciones estructuradas de lectura generadas del núcleo; no usar prosa CortexOUT como autoridad de permisos. Estos DTO son propuestas para implementar y validar, no formatos nativos existentes. Ejemplo sintético:

```json
{
  "scope": {"workspace_id":"demo", "project_id":"A"},
  "revision":"fixture-r7", "as_of":"2026-11-27T18:00:00Z",
  "completeness":"partial",
  "nodes":[
    {"id":"demo:A:cycle:CYCLE-01", "kind":"cycle", "label":"Ciclo 01", "native_state":"active", "source_ref":"fixture:cycle-01"},
    {"id":"demo:A:blueprint:BLP-001", "kind":"blueprint", "label":"Contrato de prueba", "native_state":"draft", "source_ref":"fixture:blp-001"}
  ],
  "edges":[
    {"id":"fixture-rel-1", "from":"demo:A:cycle:CYCLE-01", "to":"demo:A:blueprint:BLP-001", "kind":"contains", "provenance":"fixture:relation-1", "explicit":true}
  ],
  "missing":[{"domain":"evidence", "reason":"fixture unavailable"}],
  "next_cursor":null
}
```

Estado `active` y demás valores del ejemplo son ilustrativos, no un catálogo de enums: derivarlos de versión instalada. Cada métrica incluye id, valor nullable, unidad, numerador/denominador cuando aplique, periodo, filtros, completitud, timestamp, definición y ruta de drill-down. Las acciones incluyen identificador de capacidad, estado de disponibilidad, razón y requisitos de preview; el backend revalida todo al ejecutarlas. Los DTO no exponen rutas de archivos arbitrarias ni credenciales. Grafo e inspector deben consumir la misma revisión o informar divergencia. El cliente mantiene selección, cámara y filtros en memoria o preferencias no autoritativas; ni posición ni selección cambian el protocolo.

### 8.13 Prototipado, implementación y control de calidad visual

Entregables obligatorios antes de congelar UI: inventario de marca y licencia, shell responsive, prototipo navegable de las 11 pantallas y seis subespacios de gobierno, biblioteca de componentes, matriz de vínculos y acciones, fixtures de estados completos y parciales, pruebas de usabilidad y capturas de cada vista. No aprobar un collage estático como sustituto de prototipo. Implementar mapas con SVG nativo y HTML semántico, layout determinista en JS local, gráficos SVG con fallback de datos accesible. Evitar frameworks y dependencias adicionales salvo ADR justificado; recursos de frontend distribuidos localmente, no Node.js en ejecución. No usar HTML generado por un agente sin sanitización. Mantener componentes pequeños: Shell, ContextBar, GraphViewport, GraphNode, GraphEdge, Inspector, Breadcrumb, Metric, Timeline, StateIndicator, FilterBar, ReviewDialog, SourcePanel y AccessibleList. Cada componente tiene contrato de entradas, estados, eventos, teclado y pruebas visuales.

Orden de implementación por módulo: (1) congelar fuentes y esquema; (2) inventariar handlers y transiciones; (3) establecer fixture; (4) diseñar mapa, inspector y alternativas; (5) implementar lectura; (6) probar navegación, fallos y accesibilidad; (7) habilitar acciones únicamente tras resolver identidad, permiso, concurrencia y auditoría; (8) registrar evidencia, revisión y aceptación del Arquitecto. No sustituir los patrones definidos por preferencias del desarrollador. Toda desviación requiere ADR con problema, alternativa, impacto, pruebas y aprobación explícita.

### 8.14 Gates de aceptación visual y UX (acumulativos, bloqueantes)

| ID | Prueba de entrega | Umbral / condición |
|---|---|---|
| VF-AC-01 | Inspección de UI-01 a UI-11 | mapa, flujo, timeline o representación primaria prescrita; no CRUD como entrada |
| VF-AC-02 | Prueba de navegación frecuente | ≥90% éxito sin ayuda; ≤3 interacciones desde contexto en tareas definidas |
| VF-AC-03 | Prueba de primera lectura | ≥90% reconoce entidad, estado y próximo paso en 5 s en vistas críticas |
| VF-AC-04 | Regreso y orientación | ruta, filtro, selección y cámara restaurados en todos los recorridos de prueba |
| VF-AC-05 | Semántica del grafo | 100% de nodos/aristas del fixture reconciliados con datos autorizados; agrupación distinguible |
| VF-AC-06 | Interacción sin ratón | selección, expansión, zoom, inspector, navegación y confirmación accesibles por teclado |
| VF-AC-07 | Alternativa de precisión | cada mapa tiene lista o texto equivalente y cada KPI su fuente y drill-down |
| VF-AC-08 | Estados incompletos | cero, desconocido, parcial, error y desactualizado diferenciados en cada patrón |
| VF-AC-09 | Marca y diseño | tokens del portal, dos temas, contraste medido, iconos coherentes y sin dependencia de red |
| VF-AC-10 | Responsive | 1440×900, 1024×768, 768×1024 y 320 CSS px; sin pérdida de contenido esencial |
| VF-AC-11 | Escala | fixture grande agrupado, sin superposición de etiquetas en vista inicial ni bloqueo del MCP |
| VF-AC-12 | Movimiento | modo reducido, ninguna animación indispensable; cámara estable al refrescar |
| VF-AC-13 | Intervención segura | selección y zoom no mutan; preview, confirmación y relectura para acciones de impacto |
| VF-AC-14 | Ciclo integral | recorrido del §8.11 con evidencias de extremo a extremo; ninguna capacidad simulada presentada como nativa |
| VF-AC-15 | Auditoría de diseño | revisión independiente por módulo y aprobación del Arquitecto; desviaciones con ADR aprobado |

Protocolo de usabilidad: mínimo 5 participantes representativos para prueba formativa y 10 para aceptación inicial, sin explicación previa de rutas. Tareas: localizar proyecto bloqueado; hallar criterio no satisfecho; recuperar origen de evidencia; revisar candidato; distinguir identidad de harness; regresar a vista original; identificar estado desconocido. Registrar éxito, clics/teclas, tiempo hasta comprensión, errores, abandono y comentarios. Medir desde vista lista y estado estable; no excluir errores de participantes. Publicar tamaño de muestra, resultados por tarea y limitaciones; repetir tras corrección. No prometer intuitividad universal a partir de muestras pequeñas. El cumplimiento de los AC-V01 a AC-V11 y VF-AC-01 a VF-AC-15 se suma a los AC-01 a AC-20 del capítulo 13, no los sustituye.


### 8.15 Modelo normativo de interacción inspirado en Freeplane

> **Histórico (superseded 2026-11-28).** Manual de interacción Freeplane del modelo canvas; no aplica al workbench. Se conserva como antecedente de diseño. Fuente: V4-PORT §3.

**FP-01 — Freeplane como referencia ergonómica, no dependencia de implementación.** Se adoptan el plegado por ramas, foco, distribución automática, desplazamiento, enlaces entre entidades, marcadores y navegación por teclado. El motor no es un editor mental libre: ArqUX aporta semántica, estados, contratos, permisos y evidencia. No se incorpora Java/Swing ni se copia código o assets de Freeplane. La elección de biblioteca web depende de las pruebas de §8.19, no de su semejanza superficial.

**FP-02 — Mapa mental principal con ramas orgánicas.** En modo workspace o proyecto, se dispone el foco en el centro del área útil (sin inspector abierto), ramas a derecha e izquierda de manera equilibrada, conectores Bézier suaves, tarjetas redondeadas con título breve y un control de plegado externo al cuerpo. Los subárboles se leen de dentro hacia fuera, texto horizontal, sin rotar etiquetas. Si la perspectiva necesita lectura unidireccional (contrato, dependencia o móvil), se ordena de izquierda a derecha o de arriba abajo según contexto. No se adopta el aspecto de un organigrama de cajas uniformes saturadas. La forma semántica y el estado siguen §8.8; las líneas no adquieren color de estado salvo que la relación misma tenga estado registrado.

**FP-03 — Plegado local, incremental y reversible.** Al entrar por primera vez se muestran hasta dos niveles estructurales (foco y primer nivel, más grupos resumidos cuando sea necesario). El usuario puede expandir una rama, un nivel de todas las ramas visibles, o plegar hasta el foco. Si una rama no se cargó, no se muestra `0`: su control indica que puede consultarse. Al plegar un nodo que contiene la selección, se selecciona el ancestro visible, conservando referencia anterior para reabrir; el inspector no queda mostrando silenciosamente un elemento oculto. Si la rama contiene atención humana registrada y autorizada, su resumen muestra la cantidad agregada y conserva acceso directo a la lista. Una rama con 10 elementos y 3 cargados indica `3 de 10` cuando se conoce el total; no presenta una muestra como corpus completo.

**FP-04 — Estabilidad espacial.** Actualizar estado, timestamp, contador o evidencia no reorganiza el mapa completo. Se calcula layout solo cuando cambia la topología visible, dimensiones reales de etiquetas, modo de layout o la expansión. El nodo focal y los ancestros seleccionados se mantienen anclados durante la modificación local; se intenta mover únicamente el subárbol afectado y los vecinos estrictamente necesarios para evitar colisión. Si la redistribución exige desplazar otras ramas, se compensa la cámara para mantener la selección dentro del viewport y se informa de forma no intrusiva. Nunca autoencuadrar ni recentrar por eventos de fondo. El botón «Encuadrar» es explícito.

**FP-05 — Interacción directa, sin operaciones implícitas.** El arrastre del fondo desplaza la cámara. El arrastre de un nodo no modifica relaciones del dominio; por defecto está desactivado salvo modo de presentación explícito. En ese modo solo altera coordenadas efímeras y puede restablecerse con «Restaurar distribución». Cambiar de padre, crear aristas de dependencia o editar estados requiere una acción explícita del inspector y una transición gobernada. Prohibidos el drag-to-complete, delete directo, edición de textos canónicos inline sin validación y acciones de mutación por doble clic.

**FP-06 — Lectura contextual.** El nodo muestra la información mínima para elegir; el inspector muestra la información suficiente para decidir. Una etiqueta de relación se activa al seleccionar su nodo o arista; el resto se atenúa, no desaparece si afecta orientación. Tooltip accesible por foco/hover, sin datos imprescindibles exclusivos del tooltip. El mapa mantiene una leyenda compacta de formas, estados, aristas y datos parciales. Las etiquetas largas se limitan a dos líneas en vista resumida, título completo accesible en inspector y búsqueda; no encoger fuente hasta volverla ilegible.

**FP-07 — Teclado de primera clase.** Toda operación visual tiene alternativa desde teclado y una lista/esquema semántico sincronizado. No capturar atajos cuando el foco está en un input, diálogo, textarea, editor o control nativo. No interceptar combinaciones reservadas por navegador/SO. Los atajos son de navegación, no aprobación. Convenciones de la tabla siguiente son normativas para el lienzo; el equipo debe probar distribución de teclado española/inglesa y documentar cualquier conflicto.

| Tecla / acción | En lienzo mental | En grafo/flujo |
|---|---|---|
| Tab / Shift+Tab | Entrar y salir del grupo, luego toolbar e inspector; foco itinerante dentro del mapa | Igual; no tabular miles de nodos individualmente |
| Flechas ↑/↓ | Hermano anterior/siguiente según orden visual | Vecino visible más próximo en la dirección; desempate por ID |
| Flechas ←/→ | Padre o primer hijo según lado de rama; en mapa de una dirección, izquierda=padre | Predecesor/sucesor espacial, sin alterar relación |
| Espacio | Plegar/desplegar la rama seleccionada; si no tiene hijos, no cambia estado | Expandir vecindad si la perspectiva lo admite |
| Enter | Focalizar entidad seleccionada | Focalizar destino o abrir inspector de relación |
| Esc | Cierra menú/diálogo/inspector en ese orden; después sale de selección | Igual; nunca cierra o cancela trabajo del núcleo |
| Home | Seleccionar y encuadrar foco | Igual |
| + / − | Zoom al foco visual | Igual |
| 0 | Encuadrar subconjunto actual | Igual |
| / | Buscar | Igual |
| ? | Ayuda y leyenda | Igual |

Los controles visibles «Abrir», «Expandir», «Plegar», «Centrar» y «Volver» deben estar disponibles sin conocer el atajo. En touch, tap selecciona, control explícito abre, pinch acerca y arrastre de fondo desplaza. No depender de hover o doble tap; los gestos no secuestran scroll de página fuera del lienzo. La accesibilidad usa un árbol con semántica de jerarquía para mapas mentales, listas de relaciones agrupadas para grafos, y tablas o listas para series; no aplicar `role=tree` a un grafo con ciclos. El foco visible y el orden de lectura se preservan al renderizar actualizaciones.

### 8.16 Gramática espacial, patrones de composición y medidas

> **Histórico (superseded 2026-11-28).** Medidas y composición del canvas continuo; no aplican al workbench. Se conservan como antecedente. Fuente: V4-PORT §3.

Los tokens de §8.6 se conservan. En el área principal el canvas debe dominar el plano inicial: objetivo de al menos 60% del área operativa disponible en escritorio para las vistas de mapa, flujo o grafo, salvo cuando un formulario de decisión requiere lectura completa. No se mide contando píxeles de adornos. El área lateral de inspección es de 360 px, ampliable a 480 px por acción del usuario cuando el artefacto lo requiera; al cerrar recupera el ancho sin variar el foco. El rail, breadcrumb y barra de herramientas no cambian de ubicación por módulo. Una barra de herramientas de 40–48 px contiene modo de vista, búsqueda contextual, filtros, plegado, encuadrar, zoom y leyenda; controles secundarios aparecen bajo «Más». El estado de conexión y revisión siempre es visible.

| Elemento | Medida nominal a escala 1 | Regla |
|---|---|---|
| Nodo focal | 232×104 px | Nombre completo en inspector; título de dos líneas, estado, ámbito |
| Rama de primer nivel | 176–224×64–88 px | Icono, nombre, conteo autorizado y control de plegado |
| Nodo de trabajo | 144–224×56–88 px | Tipo, verbo/nombre, estado, ID secundario cuando proceda |
| Agregado Z0 | 88–144×44–56 px | Tipo, cantidad y estado de disponibilidad; nunca un KPI falso |
| Separación entre tarjetas hermanas | 16 px mínimo | Medir bbox real y reservar 12 px para foco y plegado |
| Distancia entre niveles | 56 px mínimo | Aumentar cuando arista requiere etiqueta; no cruzar cajas |
| Conectores de árbol | 1,5–2 px | Curvatura continua, tono teal/desaturado; jerarquía por dirección |
| Relaciones transversales | 1,5 px | Línea diferenciada y etiqueta semántica al seleccionar; no confundir con jerarquía |
| Área de control | 44×44 px objetivo | Puede ser transparente y mayor que el signo visible; sin superposición de hitboxes |
| Indicador de foco | 2 px + icono/texto | No depender de color; conservar en ambos temas |

**Composición de referencia a 1440×900**: cabecera 64, rail 224, banda de título y KPI 120–160 en Inicio, canvas restante, inspector 360 bajo demanda. Cuando se abre inspector, el canvas conserva el nodo seleccionado mediante compensación de cámara; no dispara layout total. A 1024×768, rail 64, inspector superpuesto; a 768 y menos, inspector como panel a ancho completo o ruta, mapa mantiene pan/zoom, sin scroll horizontal de página. A escala de navegador 200%, priorizar lectura equivalente y controles accesibles; no cancelar zoom del navegador.

**Jerarquía de capas** (de fondo a frente): superficie; contenedores de ámbito; aristas no seleccionadas; nodos; aristas resaltadas sin tapar texto; halo/foco; controles de plegado; etiquetas de relación seleccionadas; toolbar e inspector; diálogo modal. No usar ruido visual, fondos animados, partículas, neón, gradientes dominantes o movimiento permanente. El portal comercial puede tener animaciones narrativas; la UI operativa debe ser serena y responder a hechos.

### 8.17 ArqUX Visual Engine: contrato modular

> **Histórico (superseded 2026-11-28).** Contrato del motor canvas; el workbench usa la vista Relaciones y el contrato de gráficos de negocio (ADR-006). Se conserva como antecedente. Fuente: V4-PORT §3.

No confundir el motor gráfico con el motor de gobierno. `Visual Engine` es una abstracción frontend; `Semantic Graph` es una proyección autorizada de datos del núcleo. La implementación de layout es sustituible. El motor debe funcionar con el mismo modelo para mapa mental, grafo, flujo y timeline; los gráficos estadísticos usan DTO de métricas y comparten selección, filtros, eventos y drill-down. No forzar un timeline a ser grafo solo para reutilizar el renderer.

```mermaid
flowchart TB
  Core[Core y dispatcher autorizado] --> Projector[Proyecciones semánticas y métricas]
  Projector --> Contract[DTO versionado / snapshot]
  Contract --> Store[Store efímero de vista]
  Store --> Semantic[Semantic Graph]
  Store --> Metrics[Metrics View]
  Semantic --> Layout[Layout Engine]
  Layout --> Adapter[Renderer Adapter]
  Adapter --> Canvas[Canvas SVG/DOM o renderer validado]
  Metrics --> Charts[Indicadores y series]
  Canvas --> Interaction[Interaction Controller]
  Charts --> Interaction
  Interaction --> State[ViewState / History / Inspector]
  State --> Store
  State --> Action[Action controller / preview / confirm]
  Action --> Core
  Bridge[Event Bridge / invalidación] --> Projector
```

| Componente | Entrada / salida | Prohibiciones |
|---|---|---|
| Projection gateway | Respuestas autorizadas → entidades, relaciones y métricas con revisión | No lee archivos gobernados saltándose controles; no inventa datos |
| Semantic Graph | DTO → índices de nodos/aristas y subgrafos | No guarda autoridad ni interpreta textos para conceder permisos |
| Layout Engine | Subgrafo, tamaños, anclas y modo → coordenadas | No cambia relaciones ni estados |
| Renderer Adapter | Coordenadas + gramática → SVG/DOM/canvas validado | No llama handlers directamente ni recibe tokens de agente |
| Interaction Controller | Eventos de usuario → selección, foco, expandir, navegación | No ejecuta mutaciones; no confunde gestos con decisiones |
| Inspector | Selección autorizada → detalle y capacidades permitidas | No crea acciones por nombres del registro sin mapeo y autorización |
| History / ViewState | Transiciones visuales → restauración de cámara y contexto | No es journal de gobierno; no revierte acciones reales |
| Metrics View | DTO de métricas → visualización y consulta exacta | No recalcula verdad operativa fuera de definiciones aprobadas |
| Action Controller | Intención explícita → preview, confirmación, commit, relectura | Sin cambios optimistas de estado; sin ejecución arbitraria |
| Event Bridge | Revisión/cursor/invalidation → reconsulta incremental | No presenta watcher como evidencia ni promete eventos no instrumentados |

Interfaz propuesta en TypeScript de documentación; puede implementarse con JS modular y JSDoc, sin Node en runtime. Los nombres son internos propuestos y deberán preservarse semánticamente aunque cambien los nombres de archivo.

```ts
interface RendererAdapter {
  mount(host: HTMLElement, theme: Theme): void;
  render(graph: VisibleGraph, layout: LayoutResult, view: ViewState): void;
  patch(delta: GraphDelta, layout?: LayoutResult): void;
  getViewport(): Viewport;
  setViewport(view: Viewport, animate: boolean): void;
  focus(id: EntityId): void;
  onIntent(listener: (intent: VisualIntent) => void): () => void;
  destroy(): void;
}
interface LayoutEngine {
  compute(input: LayoutInput, previous?: LayoutResult): Promise<LayoutResult>;
}
type VisualIntent =
  | {kind:'select'|'focus'|'expand'|'collapse'; id: EntityId}
  | {kind:'select-edge'; id: RelationId}
  | {kind:'viewport'; viewport: Viewport}
  | {kind:'open-action'; actionId: string; entityId: EntityId};
```

`open-action` solo abre una vista de acción; no confirma ni ejecuta. El store rechaza deltas de otro workspace/revisión incompatible. El backend autentica y autoriza de nuevo cada consulta y comando. No se incluye en el DTO una URL privada ni el secreto del principal.

### 8.18 Algoritmos de distribución y semántica de relaciones

> **Histórico (superseded 2026-11-28).** Algoritmos de layout del canvas continuo; no son requisito del workbench. Fuente: V4-PORT §3.

**Layout mental:** construir un árbol de presentación desde relaciones autorizadas de pertenencia; los vínculos transversales quedan aparte. Un nodo con múltiples padres canónicos tiene una instancia focal y referencias visuales adicionales (alias identificados por `occurrenceId`, mismo `entityId`). No duplicar conteos por alias. Si hay ciclos en la relación, el recorrido detecta visitados, genera referencia al nodo ya visible y no recurre infinitamente. El orden de hermanos es el orden explícito del dominio cuando exista; en caso contrario, tipo, nombre normalizado e ID como desempate estable. La asignación de lados se conserva para la misma revisión de topología; nuevos hermanos se insertan en su lado natural o en el lado con menor altura acumulada, con desempate estable. No alternar lados en cada refresco.

Pseudocódigo de referencia, no implementación validada:

```text
visible = expand_authorized_children(focus, expanded_ids, filters, budget)
measure actual node boxes at active semantic level
for each branch in stable order:
    branch.height = max(node.height, sum(child.height + sibling_gap))
assign sides once; reuse assignments for branches with previous occurrence
place focus at origin or previous anchor
allocate non-overlapping vertical intervals per side and depth
place children in parent-centered interval; route Bezier tree edges
if previous layout exists:
    keep focal/selected anchor; shift only affected intervals and neighbors
route cross-links after tree; hide nonessential labels until selection
assert no visible node overlap; validate endpoints and deterministic ordering
return coordinates, bounding box, overflow groups, collision diagnostics
```

**Flujo dirigido:** usar capas ordenadas por dependencias registradas y dirección temporal cuando existe; los carriles DIV son agrupaciones visuales, no transición real. En ciclos de dependencia no hacer topological sort silenciosamente: mostrar el componente cíclico agrupado con alerta y explicación; solo etiquetar ciclo inválido si el núcleo lo declara. Los gates se representan como rombos únicamente cuando hay condición registrada; un estado bloqueado no es una arista de dependencia inventada.

**Grafo de conocimiento y trazabilidad:** raíz focal, vecinos a profundidad 1 inicialmente, expansión por tipo y dirección, presupuesto visible. Layout por capas para cadena causal o procedencia; radial por distancia de vecindad para exploración cuando no existe un orden temporal. Fuerza física opcional solo en modo descubrimiento iniciado por usuario, con semilla reproducible, límite de iteraciones y congelación al estabilizar. Nunca dejar un grafo vibrando mientras se lee. Los nodos visibles no pueden cruzarse ni solaparse; si el grafo no admite layout estable por densidad, se reduce vecindad, se agrupa o se ofrece esquema textual.

**Timeline:** ordenar por timestamp con zona conocida y desempate por secuencia/journal/ID cuando exista. Si el registro no proporciona un orden total fiable, indicarlo. Un periodo vacío con datos completos se distingue de un hueco de cobertura. No inferir duración real de trabajo a partir de tiempo entre dos eventos. Las bandas de actividad, timeline y métricas no tienen animación permanente.

**Presupuesto y escalabilidad:** por defecto hasta 60 nodos visibles en mapa mental y 80 en grafo transversal; permitir ampliar hasta 200 tras aviso de densidad y medición. Agrupar por tipo/ámbito y cargar bajo demanda; cada agregado muestra total conocido y cantidad visible. Si permisos impiden ver elementos, no revelar conteos restringidos. Cuando el cursor paginado tiene más datos, botón «Cargar más» y resultado accesible. La respuesta de vecindad debe tener límites de profundidad y cantidad en servidor. No descargar todo CORTEX ni generar un grafo global indiscriminado.

**Cambios y revisión:** cambios de atributo se aplican como patch con mismo `entityId`. Cambios de topología requieren versión de grafo. Si llega un delta mientras el usuario navega, se combina con el snapshot vigente solo si coincide la revisión base; de lo contrario se solicita snapshot y se reconcilia el foco. Si existe formulario pendiente, mostrar aviso de versión nueva y no sobrescribir la edición. Si cambia permiso, retirar contenido y acciones inmediatamente al recibir revalidación, cancelar previews incompatibles y volver a foco autorizado. Las acciones de refresco no deben congelar el MCP.

### 8.19 Evaluación y selección de motores gráficos (gate previo a implementación)

> **Histórico (superseded 2026-11-28).** Gate de selección de motor para el canvas; el bake-off vigente es ADR-003/ADR-006. Se conserva como antecedente. Fuente: V4-PORT §3.

La selección se realiza en C0/C1 y queda registrada en ADR-003. **Hipótesis inicial preferida:** motor mental Mind Elixir si satisface plegado, layout incremental, control de mutaciones, estética y accesibilidad; alternativa de layout propio acotado + SVG/DOM nativo si no permite control fino. Para grafos transversales se evalúa Cytoscape.js como renderer candidato (con layout compatible y esquema textual sincronizado); no se exige un único renderer para todas las perspectivas, sí un único contrato y lenguaje visual. ELK/elkjs puede ser candidato para distribución por capas; no es por sí solo un motor de interacción. No se incorporará React, Vue u otro framework únicamente por elegir una biblioteca; se justificará cada dependencia. Java/OSGi/Swing de Freeplane queda excluido del runtime normal por el requisito de arquitectura ligera. No se incorpora código GPL ni otros activos incompatibles sin evaluación de licencias y decisión explícita.

| Candidato | Prueba concreta | Riesgo a despejar |
|---|---|---|
| Mind Elixir | Ramas bilaterales, plegado, teclado, nodo custom, cross-links, bloqueo de edición y actualización incremental | Su modelo nativo de edición podría intentar ser autoridad de dominio; aislarlo |
| SVG/DOM + layout de árbol | Medidas reales, curvas, anclas, hitboxes, teclas, 200 nodos, render en ambos temas | Coste de construir y mantener layout e interacciones sin perder ergonomía |
| Cytoscape.js | Grafo dirigido con vecinos, ciclos, alias, filtros y foco; contraste y teclado equivalente | Renderer y accesibilidad; estilo/estabilidad de layout, coste de complemento |
| ELK (opcional) | DAG y componentes cíclicos, cruces, orden estable, tiempos y bundle | Coste de algoritmo, runtime, licencia y peso; no reemplaza renderer |

Referencias verificadas de capacidades publicadas: [Freeplane primeros pasos](https://docs.freeplane.org/user-documentation/first-steps.html), [atajos](https://docs.freeplane.org/user-documentation/hot-keys-and-beyond.html), [marcadores](https://docs.freeplane.org/user-documentation/bookmarks.html), [Mind Elixir](https://docs.mind-elixir.com/), [atajos Mind Elixir](https://docs.mind-elixir.com/docs/guides/shortcuts), [Cytoscape.js](https://js.cytoscape.org/), [estrategias de layout](https://blog.js.cytoscape.org/2020/05/11/layouts/). No se ha ejecutado ninguna biblioteca en este análisis. Pin de versión, licencia exacta, SBOM y prueba reproducible son obligatorios antes de incorporarla. Verificación de licencia por paquete y dependencias transitivas; no inferir licencia por nombre o repositorio.

**Protocolo de bake-off:** implementar el mismo adaptador mínimo, los mismos tokens y el fixture de §8.11 / §8.20 con tres tamaños (20, 60, 200 nodos visibles), ramas largas, etiquetas extensas en español, relación transversal, ciclo y refresco de estado. Usar máquina de referencia y navegador fijados, 5 calentamientos y 30 repeticiones por escenario de rendimiento, conservar p50/p95, capturas claro/oscuro, trazas y prueba de teclado. Medir tamaño gzip y sin comprimir, número de dependencias, carga inicial, tiempo hasta primera vista útil, memoria JS/DOM, tiempo de plegado, estabilidad de ancla, solapamientos, cruces y funcionamiento offline. Medir compatibilidad con zoom, reduced motion y esquema accesible; prueba de no mutación durante drag/expand.

| Criterio | Peso | Medición |
|---|---:|---|
| Ergonomía de plegado, selección, foco, teclado y retorno | 25 | 8 recorridos reproducibles sin ayuda; problemas registrados |
| Estabilidad espacial y ausencia de solapamientos | 20 | Invariantes del layout y desplazamiento de ancla medido |
| Control visual y fidelidad a tokens | 15 | Capturas y revisión lado a lado con modelo de pantalla |
| Rendimiento y ligereza | 15 | p95, bundle, memoria y carga simultánea MCP |
| Accesibilidad e integración semántica | 15 | Teclado, lector de pantalla, zoom 200%, representación alternativa |
| Mantenibilidad y licencia | 10 | Pin, SBOM, aislamiento y dependencias transitivas |

Cada criterio puntúa 0–5 con evidencia y razón; resultado = suma(peso × puntuación/5), máximo 100. Gate excluyente antes de ponderar: licencia incompatible o no resuelta, CDN/servidor externo obligatorio, modificación canónica por gesto visual, imposibilidad de bloquear edición nativa, imposibilidad de ofrecer alternativa accesible, solapamiento no corregible en corpus objetivo, o degradación del MCP. Una biblioteca con puntuación alta pero gate incumplido no es elegible. Umbral propuesto 80/100 y ningún criterio menor de 3; si nadie cumple, reducir dependencia y diseñar adaptador propio; no rebajar requisito sin aprobación.

### 8.20 Fixture normativo de interacción y modelo gráfico

> **Histórico (superseded 2026-11-28).** Fixture del canvas continuo; el fixture vigente es el snapshot/workbench V6. Fuente: V4-PORT §3.

Usar un único fixture sintético de laboratorio, etiquetado en todas las pantallas, con versión `fixture-visual-03`. Complementa (no sustituye) el fixture de §8.11. Workspace `W-DEMO`, dos proyectos `P-ALFA` (ciclo `CYCLE-01`) y `P-BETA` (ciclo `CYCLE-02`), blueprint `BLP-001` de ALFA, tareas `T-001` y `T-002`, criterio `AC-01`, evidencia `EV-001`, issue `ISS-001`, sesión `SES-001`, identidad `executor-demo`, lección candidata `L-001` y política `POL-001`. El conjunto debe incluir un proyecto sin actividad, otro con bloqueo, un criterio sin evidencia y un dato no disponible. Estos identificadores son ejemplos de UI; no garantizan sintaxis aceptada por handlers. El equipo debe adaptar fixture de integración al registro instalado.

```text
                        ┌─ CYCLE-01 ─ BLP-001 ─ T-001 ─ EV-001
        P-ALFA ─────────┤                 ├─ AC-01 ───┘
          │             └─ contexto      └─ T-002 ─ ISS-001
          │                                   
 W-DEMO ──┼─ P-BETA ─ CYCLE-02 (sin actividad registrada)
          │
          ├─ Identidades ─ executor-demo ─ SES-001
          └─ Conocimiento ─ L-001 (candidata)

 POL-001 → BLP-001  (aplica si relación de fixture explícita)
 L-001 ← EV-001     (procedencia de fixture, no aplicación futura)
```

**Modelo de recorridos verificables:** seleccionar P-ALFA, expandir ciclo y blueprint, seleccionar T-002, inspeccionar ISS-001, abrir incidencia y volver. Luego seleccionar EV-001, cambiar a Trazabilidad, ir a AC-01 y regresar al mapa con las ramas abiertas. Cambiar de tema y conservar foco. Enviar actualización sintética de estado de T-001; mantener viewport. Expandir 60 y 200 nodos en el dataset extendido; confirmar presupuesto, agrupamiento y legibilidad. Plegar una rama que contiene el criterio seleccionado; foco visible debe pasar al ancestro. Desactivar permiso de lectura de EV-001 en fixture; retirar el nodo, el detalle y cualquier enlace no autorizado. Ninguna de estas pruebas autoriza tocar un workspace real.

## 9. Arquitectura técnica

### 9.1 Restricción de partida y decisión propuesta (ADR-001)
Un proceso de ArqUX MCP stdio podrá alojar un listener HTTP loopback bajo demanda. El servidor HTTP es un componente embebido, no una segunda aplicación desplegada de manera independiente. `ThreadingHTTPServer` de la biblioteca estándar es candidato para una prueba de concepto, no una aprobación automática de seguridad o rendimiento; comparar con una implementación async que aproveche dependencias ya instaladas si simplifica aislamiento y cierre. No añadir dependencias al core sin ADR. Mantener `arqux serve` sin cambios de comportamiento cuando UI esté desactivada.

El código consultado de `src/arqux/server.py` muestra `build_server`, `_wrap_handler`, validación de esquemas, normalización de alias, `PermissionContext.from_env()`, `apply_active_identity_role`, una clave de ejecución autoritativa por transporte y `asyncio.run` para stdio. No existe evidencia en esta revisión de una interfaz HTTP embebida lista. La adaptación deberá conservar el contrato MCP y evitar invocar directamente `spec.fn` desde HTTP omitiendo controles.

### 9.2 Topología lógica
```
Harness IA ── stdio ── Adaptador MCP ──────┐
                                         │
Navegador ─ HTTP loopback ─ Adaptador UI ──┤
                                         ▼
                    Despacho gobernado común
                esquema • identidad • permisos
                 políticas • contexto • errores
                                         │
                     REGISTRY y handlers nativos
                                         │
              Estado / codec / journal / evidencia
                                         │
                      Workspace local .arqux/
```

La frontera común puede ser una extracción del despacho existente, no una réplica. Su contrato interno propuesto recibe operación canónica, argumentos validados y un contexto de ejecución explícito y confiable, devuelve resultado estructurado con referencia a CortexOUT y aplica controles equivalentes por ambos transportes. La capa HTTP no acepta del navegador un `ctx` arbitrario. La llamada de consulta del navegador no alterará el contexto activo del harness.

### 9.3 Módulos propuestos
| Módulo | Responsabilidad |
|---|---|
| ui/lifecycle | Activación, descubrimiento de URL, puerto, sesión, cierre |
| ui/http | Rutas, cabeceras, límites, autenticación, entrega de estáticos |
| ui/application | Casos de uso, DTO, agregaciones, paginación y filtros |
| ui/access | Contexto humano, autorización, confirmación, redacción |
| ui/events | Refresco, revisión de snapshots y notificación opcional |
| ui/static | HTML, CSS, JS, SVG y assets versionados en el paquete |
| core/dispatch (propuesto) | Pipeline compartido de operaciones y resolución de contexto |
| tests/ui | Pruebas de contrato, seguridad, regresión y UX |

Los nombres son orientativos; ajustar a convenciones reales del repositorio. No mover reglas de negocio a `ui/application`. El adaptador traduce resultados, no decide transiciones. El uso de `CortexOUT.to_text()` y variantes textuales en el MCP actual exige un contrato explícito de proyección; evitar regex sobre prosa como base de estados críticos. Preferir DTO estructurados derivados de fuentes de dominio autorizadas o del objeto de resultado antes de serializar, con pruebas de equivalencia respecto a MCP.

### 9.4 Ciclo de vida de la UI
1. `arqux serve` arranca normalmente y mantiene stdio limpio. La UI está desactivada por defecto.
2. Mediante opción explícita propuesta `arqux serve --ui` o tool gobernada `ui.open` (nombres a validar), inicializa HTTP solo si se autoriza. Evitar lanzar navegador automáticamente en ambientes remotos o headless.
3. Enlazar a `127.0.0.1` (puerto dinámico asignado por el SO). No abrir 0.0.0.0; IPv6 solo si se implementa y prueba una configuración loopback explícita.
4. Crear sesión efímera segura, entregar URL de acceso mediante canal autorizado; si se usa apertura del navegador, realizarla localmente y por consentimiento. Nunca imprimir URL con secreto en stdout MCP, ni en logs persistentes.
5. El navegador carga assets locales y solicita una vista inicial. La API consulta el dispatcher con identidad y ámbito validados. El navegador puede cerrarse sin detener MCP.
6. `ui.close` o cierre del proceso revoca sesiones, detiene HTTP y libera recursos; no cambia automáticamente estado de trabajo ni cierra sesiones agénticas. Ante SIGTERM/EOF, finalizar en tiempo acotado y preservar transacciones existentes.

El harness puede controlar el ciclo de vida del proceso. Si es remoto, sandboxed o contenedorizado, su loopback no es necesariamente el del navegador humano; detectar y explicar la limitación sin abrir puertos públicos, túneles o servicios adicionales por defecto. Si varios harnesses crean múltiples MCP para el mismo workspace, cada proceso puede tener puerto distinto. No se promete instancia única global: usar bloqueo/identificación de UI por workspace o aceptar listeners independientes con concurrencia gobernada, tras ADR y pruebas multiproceso.

### 9.5 Contrato de API local propuesto
No es API pública estable ni exposición MCP por HTTP. Versionar `/api/v1`; rutas GET consultivas y POST de comandos autorizados. Rutas de entidades restringidas por ámbito y capacidades. Evitar un endpoint genérico que ejecute cualquier handler desde parámetros del usuario.

**ADR-002:** agregar contratos operacionales `ui.status`, `ui.open`, `ui.close` (si se aprueban como tools MCP) y/o endpoints/CLI transitorio equivalentes; todos con autorización explícita. Health/discovery local mínimo sin exponer datos de gobierno. Incluir `generation`, `activation_id`, `owner_instance_id` (opaco) solo en diagnóstico autorizado. No exponer secretos ni credenciales web.

| Método y ruta | Resultado / propósito |
|---|---|
| GET /api/v1/bootstrap | Versión, workspace, capacidades UI, identidad humana efectiva, límites |
| GET /api/v1/overview | Indicadores con procedencia, estado y revisión del snapshot |
| GET /api/v1/projects | Catálogo paginado y filtrado |
| GET /api/v1/projects/{id}/cycles | Ciclos y estados nativos |
| GET /api/v1/entities/{type}/{id} | Detalle autorizado con vínculos y revisión |
| GET /api/v1/attention | Pendientes explícitos y recomendaciones diferenciadas |
| GET /api/v1/trace | Eventos paginados con cursor estable |
| GET /api/v1/knowledge | Entradas autorizadas por ámbito y tipo |
| GET /api/v1/capabilities | Acciones UI admitidas, disponibilidad y motivo de bloqueo |
| POST /api/v1/actions/{actionId}/preview | Previsualización autorizada; no inventar dry-run donde no existe |
| POST /api/v1/actions/{actionId}/commit | Acción explícita y gobernada con revisión/confirmación |
| GET /api/v1/changes | Refresco por cursor o revisión; SSE opcional |
| POST /api/v1/session/logout | Revocación local de sesión web |

Envelope propuesto: `api_version`, `request_id`, `workspace_id`, `revision`, `as_of`, `status`, `data`, `warnings`, `errors`, `source_refs`. Cada métrica incluye `value`, `unit`, `denominator` cuando aplica, `availability`, `scope`, `source`, `as_of`. Un comando incluye `action_id`, ID de entidad, parámetros permitidos, `expected_revision` cuando existe, nonce de confirmación e idempotency key si procede. Nunca incluir token de agente, ruta arbitraria ni autoridad seleccionable por el cliente. El resultado refleja `OUT-WORK`, `OUT-MIN` o `OUT-ERROR` sin confundir texto de éxito con commit confirmado.

### 9.6 Errores y concurrencia
Mapear errores de autenticación, autorización, esquema, entidad inexistente, conflicto, bloqueo de política, fallo de integridad y error interno a códigos HTTP coherentes y un código nativo seguro. Ejemplos: 401 sin sesión; 403 permiso; 400 esquema; 404 entidad; 409 conflicto de versión o transición; 422 precondición semántica; 503 disponibilidad temporal. Mantener el código nativo, no exponer stack traces, rutas privadas o contenido secreto. El contrato exacto deberá adaptarse a cada handler.

El listener HTTP concurrente no garantiza seguridad del núcleo. En la POC usar una cola de despacho acotada que serialice operaciones mutantes y preserve contexto por solicitud; decidir mediante pruebas si pueden paralelizarse lecturas consistentes. No compartir variables de entorno mutables para seleccionar identidad, ni alternar una clave de ejecución global entre solicitudes. Si el núcleo usa contexto global por proceso, introducir aislamiento explícito antes de habilitar mutaciones web. Verificar locking y escrituras atómicas frente a otros procesos, no solo entre threads del mismo proceso. Emplear control optimista y revisión/hash cuando estén disponibles; si una operación no tiene precondición confiable, bloquearla hasta resolver la carrera. No reintentar mutaciones automáticamente ante timeout desconocido; consultar estado antes de repetir.

**ADR-002:** los locks de lifecycle (control/owner) no sustituyen locks de escritura del núcleo. La coherencia multiproceso entre MCP A/B/C y HTTP debe resolverse en la capa compartida (dispatcher/estado/journal). No resolver carreras MCP con un mutex solo-UI. Ninguna mutación web se reenvía automáticamente tras cambio de propietario/generación; resultado desconocido requiere reconciliación canónica.

### 9.7 Actualización y persistencia
Primera opción: refresco HTTP bajo demanda y polling adaptativo (p. ej. 3–5 s con ventana visible, más lento en segundo plano), con revisión y deduplicación. SSE se considerará si existe un flujo fiable de eventos y mejora la experiencia; WebSocket no es requisito. No suponer que cada escritura emite un evento utilizable ni que el journal captura toda mutación. Un watcher del filesystem, si se adopta, solo invalida caché y no se considera fuente de verdad. Cachés y proyecciones serán efímeras y regenerables, nunca autoridad. Preferencias UI pueden residir en almacenamiento local no sensible; no almacenar secretos, datos CORTEX privados ni decisiones pendientes como autoridad en el navegador. Snapshot consistente o indicador de parcialidad cuando cambien datos durante la agregación.

### 9.8 Contrato de proyección semántica y actualización visual

> **v0.4 (2026-12-04).** Conservada sin reescritura: aplica a la proyección semántica y a la actualización de vistas del workbench.

No exponer `REGISTRY` como API web genérica. La proyección se construye mediante una lista permitida de consultas y acciones de UI, usando dispatcher compartido con validación y permisos equivalentes a MCP. El registro vivo permite descubrir presencia, esquema y versión, no generar automáticamente botones mutantes. El adaptador debe mapear cada capability de UI a operación aprobada, comprobar semántica y fallar cerrado ante cambios incompatibles. Las salidas textuales CortexOUT se conservan para detalle técnico, pero la UI recibe estructura tipada y procedencia. Cuando un handler no proporciona estructura suficiente, añadir respuesta estructurada común o proyección de dominio revisada; no extraer permisos de mensajes en prosa.

Ejemplo de respuesta ilustrativa, no contrato de handler existente:

```json
{
  "api_version": "1",
  "workspace_id": "W-DEMO",
  "snapshot_revision": "demo-r7",
  "as_of": "2026-11-27T21:00:00Z",
  "availability": "complete",
  "focus_id": "P-ALFA",
  "nodes": [
    {"entity_id":"P-ALFA","type":"project","label":"Alfa","state_native":null,
     "availability":"complete","revision":"demo-p3","source_refs":["fixture:project:alfa"]},
    {"entity_id":"P-ALFA/CYCLE-01/BLP-001","type":"blueprint","label":"Validar contrato",
     "state_native":"in_progress","availability":"complete","revision":"demo-b5",
     "source_refs":["fixture:blueprint:001"]}
  ],
  "edges": [
    {"id":"edge-demo-1","from":"P-ALFA","to":"P-ALFA/CYCLE-01/BLP-001",
     "kind":"presentation_descendant","semantic_status":"presentation",
     "source_refs":["fixture:hierarchy:1"]}
  ],
  "page":{"next_cursor":null,"visible_count":2,"total_authorized":2},
  "warnings":[]
}
```

`presentation_descendant` no afirma que el proyecto contiene directamente un blueprint: agrupa una descendencia que pasa por ciclo. Una arista autoritativa debe conservar tipo, dirección y referencia específica que la pruebe. Tipos de relación propuestos para el diccionario: `contains`, `references`, `assigned_to`, `depends_on`, `verifies`, `recorded_in`, `derived_from`, `applies_to`, `reused_in`, `governed_by`. Cada tipo se incorpora únicamente tras identificar fuente y regla de extracción. `presentation` identifica agrupación, no relación nueva; las relaciones desconocidas no se construyen por cercanía. Un nodo canónico usa ID compuesto estable, una ocurrencia gráfica usa identificador separado; `source_refs` son referencias opacas accesibles por API autorizada, no paths expuestos al cliente. Diferenciar `complete`, `partial`, `unknown`, `stale`, `error`; la autorización se evalúa antes de revelar existencia, conteos, campos o aristas. Los campos ilustrativos `state_native` deben corresponder a enums del núcleo instalado, no del ejemplo.

Extensiones de lectura propuestas a §9.5: `GET /api/v1/graph?focus=...&lens=...&depth=...&cursor=...` (vecindad autorizada acotada), `GET /api/v1/relations/{id}` (procedencia), `GET /api/v1/search?query=...&scope=...` (consulta autorizada); todas con límites, paginación, revisión y manejo de errores. No se permite un traversal arbitrario del filesystem. Para un evento de cambio, `changes` devuelve nueva revisión y ámbitos invalidados, sin datos privados por canal de difusión. Si hay brecha de cursor, reconstruir snapshot; si el snapshot es parcial, señalar afectación por dominio. No emitir eventos de «agente conectado» sin instrumentación. **ADR-002:** `changes`/invalidación debe reflejar commits confirmados desde cualquier MCP participante, no solo del propietario HTTP; detectar brecha de cursor y reconstruir snapshot.

La arquitectura de un solo proceso no se modifica por el motor visual: el render y layout se ejecutan en el navegador; el HTTP embebido sirve recursos empaquetados y API. Un Web Worker, si se usa para layout, pertenece al navegador, no es daemon ni servidor adicional. `ThreadingHTTPServer` es candidato POC local, no garantía de seguridad o capacidad productiva; limitar threads, conexiones, tamaño de solicitudes y timeouts; el dispatcher serializa las operaciones donde corresponda y conserva contexto explícito. El HTTP no puede bloquear ni consumir `stdout` de MCP. Revisar que cada ruta y asset no expone directorios del workspace. La selección de motor HTTP y gráfico se valida separadamente.

### 9.9 Seguridad de interacción visual y modelos de edición

> **v0.4 (2026-12-04).** Conservada sin reescritura: aplica a la seguridad de interacción del workbench.

Todos los labels, sigilos, notas, nombres de archivo y resultados del núcleo son datos no confiables para el navegador. Renderizar como texto o mediante sanitizador con lista permitida, nunca insertar HTML de artefactos sin aislamiento. SVG del renderer debe construirse con nodos/atributos controlados; no importar SVG de usuario como DOM activo. Los enlaces externos se abren solo por decisión explícita; validar protocolo, destino y permiso. No permitir `javascript:`, referencias de archivos locales arbitrarios ni URL de recursos privados en labels. CSP y políticas de navegación de §10 aplican al motor, plugins, exportaciones y tooltips. No usar dependencias que requieran `unsafe-eval` o scripts remotos sin evaluación explícita. Si una biblioteca renderiza contenido editable, desactivar comandos de edición y verificar que ningún gesto dispara mutación canónica. Los datos exportados incluyen alcance, fuente y revisión; un export gráfico no es un certificado de integridad ni reemplaza un bundle de evidencia.

## 10. Modelo de seguridad y autoridad

### 10.1 Identidad humana (ADR-002, bloqueante)
El servidor actual resuelve permisos desde ambiente y rol de identidad activa. La interfaz humana no puede heredar sin más el rol del agente que abrió el MCP. El Arquitecto es una responsabilidad humana, no necesariamente una identidad nativa autenticada por el código revisado. Diseñar un principal humano explícito con sesión web independiente, ámbito de workspace y capacidades mínimas; representar el autor humano y, si un agente ejecuta por delegación, ambos actores con sus papeles. Definir quién puede vincular la sesión al Arquitecto y cómo se revoca. No inventar un cuarto rol nativo sin revisión del protocolo. Hasta resolver autenticación y autoridad, limitar UI a consultas autorizadas y nunca habilitar acciones privilegiadas.

La prueba de posesión de una sesión local no acredita por sí misma identidad humana ante terceros. Mantener separados: autenticación de sesión web, autorización de rol/política, identidad de agente, clave de ejecución, HMAC de operaciones sensibles y firma documental. Las acciones web no pueden firmar como otro agente ni usar secretos HMAC del agente para aparentar una aprobación humana.

### 10.2 Amenazas y controles mínimos
| Amenaza | Control exigible |
|---|---|
| Sitio externo contra localhost (CSRF, DNS rebinding) | Host y Origin estrictos, sin CORS permisivo, token CSRF en mutaciones, POST y tipo de contenido estricto; rechazar origen no esperado |
| Robo de enlace o token | Secreto inicial de un solo uso, aleatorio criptográficamente, caducidad breve; canjear por cookie HttpOnly/SameSite=Strict con política compatible con loopback; eliminar secreto de URL/historial y logs; revocación al cerrar |
| XSS desde datos de agentes | Texto escapado, render seguro de Markdown/SVG, CSP restrictiva, sin eval ni HTML arbitrario; sanitizar o servir artefactos activos como descarga inerte |
| Elevación de privilegio | Contexto humano aislado, allowlist de acciones, autorización y política por solicitud; pruebas de cambio de rol agéntico |
| Path traversal / symlinks | IDs opacos, resolver raíces permitidas, verificar ruta real y race de symlinks; no servir directorio del workspace ni archivos secretos |
| Exposición de datos | Redacción y filtros de visibilidad, Cache-Control no-store para datos sensibles, sin telemetría externa, cabeceras de seguridad |
| Repetición / doble clic | Nonce ligado a acción, entidad, hash/revisión y sesión; caducidad e idempotencia cuando se implemente |
| Carrera de escritura | Despacho gobernado, control de versión, relectura y verificación, pruebas multiproceso |
| Agotamiento de recursos | Límites de body, conexiones, tiempo, paginación y cola; cancelación segura de lecturas |
| Proceso local hostil | Declarar modelo de amenaza: loopback no es frontera suficiente frente a software del mismo usuario; no prometer aislamiento absoluto |

Usar `Content-Security-Policy` sin dependencias externas, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, política anti-frame y manejo seguro de cookies. El diseño exacto del bootstrap de sesión debe revisarse contra navegadores soportados y HTTP loopback; no asumir que la marca Secure funciona de igual manera en todos. Probar acceso no autorizado desde otra pestaña/origen y ausencia de secretos en referrers. Si no puede garantizarse una operación segura, no exponerla.

### 10.3 Aprobación y auditoría
La interfaz no define por sí misma qué debe aprobarse: consulta las políticas HUMAN y los estados del protocolo. La confirmación humana muestra objeto, efecto, versión, actor, precondiciones y evidencia. Una previsualización no equivale a autorización; la ejecución revalida todo. Registrar éxito y, cuando el modelo lo soporte, denegaciones significativas sin contenido sensible. Toda aprobación persistente requiere un registro canónico atribuible; si no existe, desarrollar una extensión gobernada. Los logs HTTP operacionales no sustituyen evidencia nativa ni journal. El historial muestra origen y nivel de confianza, no certidumbre inferida.

## 11. Requisitos no funcionales

Metas iniciales propuestas, sujetas a benchmark reproducible en máquina de referencia (Linux, Python soportado, hardware documentado). No son resultados medidos.

**ADR-002 (presupuestos adicionales propuestos):** 0 listeners sin demanda / 1 con demanda para N participantes; ≤5 MiB memoria privada incremental por participante no propietario (p95, fixture); supervisor ≤0.5% de un núcleo en reposo; detección/recuperación p95 ≤10s tras liberación lock (sin reautenticación humana); refresco p95 ≤8s desde commit visible; degradación MCP p95 ≤10% vs sin UI. Ver ADR-002 §11.1.

| ID | Requisito y objetivo |
|---|---|
| RNF-01 | Sin cambios de comportamiento en MCP stdio con UI desactivada; cero bytes de logs UI en stdout |
| RNF-02 | Sin proceso servidor adicional en el modo normal, ni base de datos adicional, ni recursos de red externos |
| RNF-03 | Primera vista útil en ≤ 2 s p95 en corpus pequeño (10 proyectos, 1000 tareas, 5000 eventos), tras arranque local |
| RNF-04 | Consultas filtradas simples ≤ 500 ms p95 en corpus pequeño; agregaciones pesadas con carga parcial visible |
| RNF-05 | Corpus grande de referencia: 100 proyectos, 10 000 tareas, 100 000 eventos; paginación, virtualización y límites sin congelar navegador ni MCP; medir p95 |
| RNF-06 | Incremento de memoria del proceso con UI inactiva mínimo; objetivo inicial ≤ 5 MiB; activa sin carga ≤ 30 MiB, revisar tras medir |
| RNF-07 | Cero mutaciones perdidas, silenciosas o fuera del ámbito en pruebas de concurrencia y fallo |
| RNF-08 | Cierre del listener en ≤ 5 s salvo operación gobernada no cancelable; sin sockets huérfanos |
| RNF-09 | Accesibilidad WCAG 2.2 AA como objetivo; pruebas de teclado, zoom, contraste y lector de pantalla |
| RNF-10 | Funcionar offline después de instalar; sin CDN, analítica externa ni credenciales de proveedor |
| RNF-11 | Compatibilidad con versiones de Python declaradas por el core; Chrome/Chromium, Firefox y Safari actuales según matriz probada |
| RNF-12 | Paquete instalable con assets incluidos, versión visible, diagnóstico y rollback por reinstalación de versión anterior |

## 12. Plan de implementación gobernado por ArqUX

La aplicación debe construirse utilizando el propio protocolo, con ciclos y blueprints, criterios de aceptación, evidencias y revisión. Las fases indican orden de dependencias, no estimaciones de calendario. Cada fase debe generar un manifest de alcance y dejar resultados verificables. No implementar todo a partir de esta propuesta sin aprobación del Arquitecto.

| Fase / blueprint propuesto | Entregable | Gate de salida |
|---|---|---|
| C0 / BLP-01 | Inventario vivo de handlers, flujos, estados, roles y datos; pin de fuentes; mapa de cobertura | 100% de handlers clasificados; discrepancias documentadas |
| C0 / BLP-02 | ADR de UI embebida, despacho común, identidad humana, concurrencia y threat model; **incorporar ADR-002 portal único multi-harness** | Aprobación explícita; POC no mutante; unicidad 0/1 listener demostrable |
| C1 / BLP-03 | Prototipo navegable de todas las rutas con datos sintéticos, tokens del portal | Validación UX del Arquitecto; estados vacíos/error/conflicto representados |
| C1 / BLP-04 | Lifecycle HTTP, assets locales, sesión web y bootstrap autorizado; **coordinación interproceso, owner lock, discovery, traspaso/recovery (ADR-002)** | Tests de red, stdio, cierre, aislamiento, packaging, carreras multiproceso, AC-SINGLE-01..14 |
| C2 / BLP-05 | Lectura integral de workspace, proyectos, ciclos, blueprints, tareas | Concordancia con fuente nativa; filtros, links y estados |
| C2 / BLP-06 | Identidades, sesiones, trazabilidad, evidencia, conocimiento y métricas | KPIs reconciliados y procedencia visible; datos ausentes honestos |
| C3 / BLP-07 | Bandeja de intervención, identidad humana y acciones gobernadas | Autoridad y aprobación persistente probadas; no bypass |
| C3 / BLP-08 | Operación integral de ciclos, contratos, aprendizaje, gobierno, skills y loops | Cobertura de operaciones aprobadas y transiciones; exclusiones explícitas |
| C4 / BLP-09 | Endurecimiento, accesibilidad, desempeño, documentación y publicación | Auditoría independiente, prueba end-to-end y aceptación final |

No confundir una fase de lectura con la visión final: la lectura es un incremento técnico seguro, no el producto completo. El prototipo debe mostrar el ciclo integral desde el comienzo; las acciones no disponibles se identifican en el prototipo como simuladas. Los nombres de ciclo/blueprint son orientativos; deberán materializarse a través del protocolo instalado.

### 12.1 Prueba de concepto mínima (decisión de viabilidad)
Levantar `arqux serve` con opción experimental de UI; entregar HTML local; consultar `workspace.status` mediante despacho equivalente; demostrar que la llamada UI y MCP retornan el mismo estado; demostrar que el contexto activo del agente no cambia; repetir con dos llamadas concurrentes y EOF de stdio; comprobar que no existe otro proceso servidor ni tráfico externo. No incorporar acciones mutantes en la POC. Entregar comandos reproducibles, logs redaccionados, resultados, hashes y mediciones. Si falla el aislamiento o el ciclo de vida, detener la expansión y revisar ADR.

### 12.2 Secuencia de construcción y entregables de diseño

Se conserva el plan C0–C4. Se endurecen los gates y se añaden entregables de motor visual antes de implementar CRUD o pantallas particulares. Los IDs siguientes son propuestas para que el equipo los incorpore al protocolo real, no blueprints ya creados.

| Fase | Entregables adicionales | Prohibición de avance |
|---|---|---|
| C0 | Inventario de operaciones, relaciones, estados y autoridad; matriz `handler → capability → módulo → evidencia → permiso → prueba`; fijación de SHA del core y portal; ADR-003 candidatos gráficos | No implementar mutaciones ni definir estados sintéticos como nativos |
| C1-A | Prototipo offline del workbench: sidebar, pestañas, inventarios, vistas Resumen/Relaciones/Fuente, búsqueda Ctrl+K, inspector, teclado y accesibilidad; fixture sintético | No integrar datos reales hasta validar gramática y navegación; no elegir biblioteca por capturas |
| C1-B | HTTP embebido POC, aislamiento, dispatcher lectura, bootstrap y packaging; pruebas de equivalencia MCP | No abrir acciones mutantes; no usar dependencia de servidor externo |
| C2 | Proyecciones de lectura, indicadores y fuentes; grafo y timeline reales; reconciliación incremental; permisos y parcialidad | No inventar enlaces/métricas; no afirmar cobertura por pantalla solamente |
| C3 | Identidad humana y aprobación persistente, acciones por capability, prueba E2E de intervención, aprendizaje, cierre; regresiones | No habilitar acciones sin autorización e integridad probadas |
| C4 | Pruebas UX, accesibilidad, rendimiento, auditoría independiente, documentación y paquete | No liberar con gate crítico fallido o evidencia ausente |

El prototipo de C1-A debe funcionar con fixture offline y mostrar la totalidad del recorrido WF-01–WF-10 aunque las acciones estén simuladas. Toda simulación lleva indicador persistente y nunca llama a handlers reales. Producir capturas 1440×900, 1024×768 y 390×844 de cada módulo, claro/oscuro, normal, vacío, carga, parcial, error y sin permiso; los escenarios deben permitir navegar, no ser imágenes estáticas. Los modelos textuales/Mermaid del presente documento son referencia normativa de estructura y no un prototipo ejecutado.

Artefactos de entrega requeridos: catálogo de componentes con estados, tokens en CSS versionado, fixture con relaciones y fuentes, especificación del contrato DTO, matriz de rutas/acciones, glosario de estados, prueba de motor, ADR y registro de decisión, prototipo navegable, evidencia de benchmark, pruebas de seguridad y accesibilidad, y manual de uso humano. Entregar una matriz de conformidad con cada ID de criterio de aceptación y referencia a prueba reproducible. Toda desviación de UX debe registrarse como ADR con alternativa, impacto, evidencia y aprobación del Arquitecto; la preferencia del agente implementador no es justificación.

### 12.3 Referentes externos y límites de apropiación

La referencia prioritaria de exploración es el workbench UX-v4/V6 (V4-PORT); Freeplane queda como antecedente histórico del modelo canvas. Los restantes referentes son patrones de diseño a evaluar, no dependencias ni afirmaciones de equivalencia certificada: Obsidian para navegación por relaciones, Linear para economía operativa, Grafana para procedencia y drill-down estadístico, n8n para diagramas de flujo. No copiar branding, layouts exactos ni código. No transformar ArqUX en un gestor de issues, editor colaborativo cloud o motor de workflows ajeno. Para cada patrón adoptado, el equipo documenta el requisito propio que resuelve y una prueba en el fixture. Referencias oficiales de consulta: https://help.obsidian.md/ ; https://help.figma.com/ ; https://linear.app/docs ; https://grafana.com/docs/grafana/latest/ ; https://docs.n8n.io/ . No se ha hecho auditoría comparativa de UX de estos productos; la equivalencia ergonómica se comprobará contra tareas, no reputación.

## 13. Verificación y criterios de aceptación globales

**Gate adicional obligatorio:** aplicar íntegramente §8.14, AC-V01–AC-V11 y §13.3–13.5 (gates AC-WB). La aceptación técnica sin aceptación de experiencia no autoriza la entrega.

| ID | Escenario | Criterio de aceptación |
|---|---|---|
| AC-01 | Arranque MCP normal | Suite MCP existente pasa sin UI, sin ruido en stdout |
| AC-02 | Activación local / unicidad | UI arranca bajo demanda en loopback y sirve assets offline; **máximo un listener por workspace (ADR-002)**; secundarios reutilizan URL sin cargar stack HTTP |
| AC-03 | Lectura de estado | Vista y handler nativo coinciden para fixture de cada dominio |
| AC-04 | Navegación completa | Proyecto → ciclo → blueprint → tarea → evidencia y retorno cuando hay enlaces |
| AC-05 | Decisión humana | Principal humano autorizado confirma operación, se registra origen y se relee resultado |
| AC-06 | Cambio de identidad agente | No altera autoridad ni sesión web; pruebas con auditor/ejecutor |
| AC-07 | Operación prohibida | HTTP y MCP rechazan según contrato; no cambia estado |
| AC-08 | Conflicto | Dos solicitudes sobre revisión incompatible no producen sobrescritura silenciosa |
| AC-09 | Política HUMAN | No se auto-aplica; el resultado se registra solo tras aprobación válida |
| AC-10 | Aprendizaje | Diferencia candidato, lección y criterio; aplicación no inferida |
| AC-11 | Evidencia | Hash válido no se etiqueta como autoría; firma y alcance se muestran por separado |
| AC-12 | Métricas | Conteos reconcilian; desconocidos no aparecen como ceros ni porcentajes falsos |
| AC-13 | Seguridad web | Rechaza origen, host, sesión, CSRF, traversal y payload no permitido; no ejecuta contenido activo |
| AC-14 | Cierre / continuidad | Revoca sesión/demanda, libera puerto, no corrompe estado; **no cierra trabajo agéntico por error**; otros MCP pueden continuar; sin reinicio espontáneo |
| AC-15 | Fallo de integridad | UI informa fallo y no presenta como válida información afectada |
| AC-16 | Integración | No atribuye sesiones a harness sin evidencia; versión y compatibilidad visibles |
| AC-17 | Accesibilidad | Recorridos críticos con teclado y lector de pantalla; contraste y zoom verificados |
| AC-18 | Cobertura | Cada handler del registro vivo tiene disposición explícita, pruebas o exclusión justificada |
| AC-19 | Distribución | Instalación limpia desde paquete con assets, prueba offline y desinstalación sin servicio residual |
| AC-20 | Ciclo integral | Un recorrido reproducible de definición, implementación, verificación, cierre, aprendizaje y continuidad con intervención humana autorizada |
| AC-SINGLE | Portal único multi-harness | Cumplir ADR-002 AC-SINGLE-01..22 como gate vinculante de unicidad, recovery, coherencia y seguridad |

### 13.1 Estrategia de pruebas
Unitarias: DTO, fórmulas, filtros, redacción, normalización y reglas de representación. Contrato: equivalencia de rutas MCP y UI, esquemas y errores. Integración: fixtures temporales reales de workspace, codec, permisos, journal, estados y eventos; comprobar operaciones permitidas y denegadas. Concurrencia: threads, procesos de distintos harnesses, cambios de identidad, interrupciones durante escritura, reintentos y cierre. Seguridad: XSS, CSRF, host, traversal, symlink, replay, secretos, abuso de recursos. E2E: recorrido AC-20 sobre entorno local aislado, sin utilizar el workspace productivo. Regresión: suite vigente del core y nueva suite UI en CI. UX: revisión de tareas reales con usuarios, tiempo de comprensión y tasa de éxito, no solo capturas. Evidencia: guardar resultados reproducibles y referencias exactas de versión.

### 13.2 Criterio de terminado
Un incremento se considera terminado cuando su blueprint está verificado con evidencia, los errores están cubiertos, la documentación corresponde a la versión, no hay bypass ni datos simulados presentados como reales, los límites se exponen en la UI y el Arquitecto acepta el resultado según los mecanismos aplicables. Para la entrega integral, ningún dominio queda sin disposición, los recorridos de gobierno están cubiertos y los riesgos bloqueantes están cerrados o explícitamente aceptados. La existencia de una pantalla no equivale a capacidad implementada.

### 13.3 Gates de aceptación del workbench (bloqueantes)

> **v0.4 (2026-12-04).** Reemplaza el gate AC-FP01–20 del canvas. Fuente: V4-PORT §1-5, CIERRE-V6 §2-4 y GATE-AUDIT.

Estos criterios son acumulativos respecto a §8.14 y §13. Las metas numéricas son objetivos de validación, no resultados obtenidos. Un fallo de cualquier gate bloquea la entrega correspondiente salvo excepción aprobada por el Arquitecto. No compensar un fallo de autoridad, accesibilidad o trazabilidad con una puntuación estética alta.

| ID | Prueba | Aceptación observable |
|---|---|---|
| AC-WB01 | Navegación por entidad | Workspace → proyecto → ciclo → blueprint → tarea → evidencia y retorno por breadcrumb/pestaña cuando hay enlaces |
| AC-WB02 | Pestañas | Ctrl+clic o `+` abre pestaña con pila propia; cerrar restaura el contexto anterior; no se pierde la entidad activa |
| AC-WB03 | Vistas por entidad | Resumen / Relaciones / Fuente reinterpretan la misma entidad sin alterar contexto, permisos ni fuente |
| AC-WB04 | Inventarios | Paginación (20/pág), filtro, búsqueda local y columna de procedencia (`Muestra`/`Documento`); ninguna fila inventada |
| AC-WB05 | Búsqueda global | Ctrl+K abre resultados por tipo/ámbito, navegable por teclado, con recientes y sin indexar material no autorizado |
| AC-WB06 | Vista Relaciones | Grafo acotado (8 contenedores + 12 vínculos), conteo del resto, sin solapamientos visibles; raíz visible y centrada a 1366×768, 1920×1080 y 390×844 |
| AC-WB07 | Separación | Selección, pestañas, vistas y navegación no ejecutan mutaciones de dominio |
| AC-WB08 | Teclado | Recorridos críticos completos sin ratón; foco visible; sin conflicto con inputs ni atajos del navegador |
| AC-WB09 | Accesibilidad | WCAG 2.2 AA objetivo: contraste 4,5:1, zoom 200%, lector de pantalla y ningún dato exclusivo de color/hover |
| AC-WB10 | Responsive | 1440/1024/768/390/320 CSS px sin scroll horizontal de página; inspector y navegación utilizables |
| AC-WB11 | Honestidad de datos | Cero, ausencia, error, parcial y desactualizado se distinguen; procedencia visible; desconocidos no se muestran como cero |
| AC-WB12 | Rendimiento | Navegación y cambio de vista sin bloqueo del MCP; p95 objetivo documentado y medido en el fixture |
| AC-WB13 | Seguridad gráfica | CSP local, labels y SVG escapados, sin ejecución de contenido adversario; sin secretos en URLs o estado |
| AC-WB14 | Estado personal | Pestañas, favoritos y tema persisten a nivel workspace sin mutar gobernanza; aprobación explícita para cualquier persistencia nueva |
| AC-WB15 | Integración viva | La UI lee del servidor real, sin mock; 401/403/404 y errores de handler se muestran honestos |

> **Histórico (superseded 2026-11-28):** el gate AC-FP01–20 del canvas se conserva en el archivo de auditoría V6 y en V4-PORT §3; no es aplicable al workbench.

### 13.4 Protocolo de verificación de UX y evidencia de calidad

La evaluación visual no se aprueba por una captura atractiva. Realizar prueba moderada con al menos 5 personas para detección formativa y una prueba de aceptación con 10 participantes representativos como mínimo (objetivo inicial, no estimación estadística universal); incluir perfiles que no conozcan el protocolo, usuarios de inventarios y grafos y al menos un recorrido completo de teclado/tecnología asistiva. Informar cantidad, perfil, entorno, versión, tareas y limitaciones. Con 10 participantes, 90% equivale a 9 de 10; presentar denominadores y resultados por tarea, no promediar para ocultar fallos. Si no se dispone de participantes, declarar pendiente la aceptación UX, no sustituirla por autoevaluación del agente.

**Tareas de comprensión en 5 segundos:** identificar workspace y proyecto focal; distinguir tarea completada de verificada; reconocer bloqueo y próxima acción; distinguir candidata de lección vigente; identificar fuente de un contador. Registrar respuesta correcta sin instrucción previa, tiempo y errores. **Tareas frecuentes en tres interacciones o menos desde su contexto:** abrir detalle de proyecto desde el inventario; abrir el ciclo desde la ficha del proyecto; abrir evidencia desde un criterio con enlace; localizar el motivo de intervención desde su contador; volver a la pestaña y vista anteriores. Definir interacción como activación deliberada de control o navegación; pan/zoom exploratorio se contabiliza aparte, lectura no cuenta como clic. Confirmaciones de seguridad se miden aparte y no se eliminan. Objetivo: 90% de éxito sin ayuda y sin errores críticos por tarea. Las acciones de gobierno requieren 100% de respeto a permisos/confirmaciones en pruebas automatizadas; ningún fallo crítico es admisible.

Medir fluidez en el mismo fixture, versión y equipo. Separar tiempo de respuesta de API, proyección, layout, render y animación. Documentar p50/p95, memoria, peso de assets y CPU; verificar que una consulta pesada de UI no degrada MCP más allá de presupuesto aprobado. Para estabilidad usar pestaña, vista y selección antes/después; si cambia el ancho por el inspector, medir la posición de la entidad respecto del área útil y no confundir reflujo con re-layout. Asegurar que el rendimiento medido no se obtiene suprimiendo etiquetas necesarias o reduciendo accesibilidad. La prueba de screenshot se complementa con inspección humana, pruebas de contraste y navegación efectiva. No comparar contra el prototipo v4 con criterios no equivalentes: ejecutar tareas de navegación, búsqueda, cambio de vista y retorno sobre el mismo fixture; documentar fricciones y diferencias, no afirmar superioridad hasta medir.

### 13.5 Criterio de aceptación integral por dimensión

| Dimensión | Evidencia mínima | Gate |
|---|---|---|
| Fidelidad al protocolo | Inventario vivo, permisos, estados, pruebas de equivalencia MCP/UI y trazabilidad | Sin bypass ni estados inventados |
| Ergonomía cognitiva | Pruebas de comprensión y éxito por tarea | Objetivos de §13.4 alcanzados o excepción explícita |
| Excelencia visual | Capturas y revisión del Arquitecto contra tokens y modelos de composición | Consistencia y cero defectos críticos de legibilidad |
| Fluidez interactiva | Benchmark, estabilidad de layout, navegación de ida/vuelta, accesibilidad | AC-FP01–20 y §8.14 |
| Eficiencia técnica | Offline, paquete, memoria, tiempos, seguridad y no regresión MCP | RNF y POC validados |

No declarar lista una capacidad únicamente porque existe un componente visual o un handler. Debe demostrar el recorrido del usuario, su resultado, la fuente y las condiciones negativas. Los gates de seguridad y autoridad tienen precedencia sobre cualquier presión por completar el prototipo.

## 14. Riesgos, decisiones y dependencias

| Riesgo / decisión pendiente | Impacto | Tratamiento |
|---|---|---|
| Principal humano no definido | Crítico | ADR-002 y pruebas antes de mutaciones |
| Contexto de ejecución ligado al proceso | Crítico | Aislamiento por solicitud o rediseño del dispatcher; nunca mutar entorno global |
| Permisos documentados inconsistentes | Alto | Auditar registro y comportamiento real, incluidas rutas condicionales y loops |
| Salidas CortexOUT textuales | Alto | Proyección estructurada y pruebas; no interpretar prosa para autorizaciones |
| Multiproceso por harness / portal único | Crítico | ADR-002: owner lock SO, control lock, registry efímero, misma URL por activación, transferencia con reautenticación, no robar lock, no puerto alternativo silencioso; locks de lifecycle no sustituyen locks de núcleo |
| Falta de eventos de aprobación/reutilización | Alto | Proyecciones honestas o extensión nativa; no inventar KPIs |
| Dependencia de vida del harness propietario | Medio | ADR-002: traspaso a otro MCP elegible si demanda vigente; si no hay candidatos, indisponibilidad explícita; no prometer disponibilidad permanente ni continuidad de credenciales/sockets sin reautenticación |
| Tamaño del corpus | Medio | Paginación, consultas bajo demanda, mediciones con corpus sintético |
| Identidad visual parcialmente validada | Medio | Tokens CSS consultados; congelar assets, revisar render y contraste antes de congelar diseño |
| Divergencia entre portal y framework | Medio | Pin de versiones y matriz de claims; actualizar pruebas antes de cambiar discurso |

Decisiones que requieren aprobación: nombre final; estructura de navegación; forma de activación (`--ui`, tool o ambas); principal humano y autorización; estrategia de concurrencia multiproceso; inclusión o no de instrumentación de harness/tokens; nivel de operaciones de gobierno expuestas en primera entrega; definición de métricas; selección de implementación HTTP; extracción de tokens de marca. No se presupone aprobación por estar incluidas en el documento.

## 15. Referencias y límites de la revisión

**ADR incorporado en v0.31:** `docs/ArqUX_ADR_002_Portal_Unico_Multi_Harness.md` (v1.0, 27-11-2026) — Portal único por workspace en entornos multi-harness; precedencia vinculante sobre unicidad/lifecycle/recovery de v0.3.

Fuentes consultadas mediante acceso al repositorio, el 27-11-2026. `master` es una referencia móvil; para el contrato de implementación fijar commit SHA exacto y repetir inventario. La referencia del portal fija el commit 390333913e0f071a89241187f36cc90289e7e043 para sus pruebas documentadas; no equivale al HEAD de master. Se conserva esta diferencia deliberadamente.

- Portal, rama preliminar-b: https://github.com/FidelErnesto03/arqux-landing/tree/preliminar-b
- Inicio: https://github.com/FidelErnesto03/arqux-landing/blob/preliminar-b/es/index.html
- CSS de marca: https://github.com/FidelErnesto03/arqux-landing/blob/preliminar-b/assets/style.css
- Referencia: https://github.com/FidelErnesto03/arqux-landing/blob/preliminar-b/es/referencia/index.html
- Confianza: https://github.com/FidelErnesto03/arqux-landing/blob/preliminar-b/es/confianza/index.html
- Primeros pasos: https://github.com/FidelErnesto03/arqux-landing/blob/preliminar-b/es/empezar/index.html
- Framework: https://github.com/FidelErnesto03/arqux/blob/master/README.md
- Arquitectura: https://github.com/FidelErnesto03/arqux/blob/master/ARCHITECTURE.md
- Contrato de entrada: https://github.com/FidelErnesto03/arqux/blob/master/AGENTS.md
- Registro: https://github.com/FidelErnesto03/arqux/blob/master/HANDLERS.md
- Permisos: https://github.com/FidelErnesto03/arqux/blob/master/PERMISSIONS.md
- Código del servidor: https://github.com/FidelErnesto03/arqux/blob/master/src/arqux/server.py (blob e3d005b52e88e23d9c0333234bdc1d3fc8402056)
- Registro de código: https://github.com/FidelErnesto03/arqux/blob/master/src/arqux/handlers/__init__.py (blob a41deb93631fee32ae7501a9828b4cfcecee81e6)
- Permisos de código: https://github.com/FidelErnesto03/arqux/blob/master/src/arqux/permissions.py (blob a83f9ec9f3f64e0b7be3d81c2ddb4a8d01d9d5fa)

**Límites:** se revisó el contenido fuente de las páginas principales, la documentación de arquitectura y handlers, y código seleccionado; no se ejecutó el framework, no se renderizó el portal en un navegador, no se auditó cada handler ni se certificaron políticas o máquinas de estados. El diseño es completo como propuesta de producto y contrato de ingeniería; la matriz de firmas y transiciones de cada operación es una tarea bloqueante de C0, no un resultado ya obtenido. Los presupuestos de rendimiento, rutas HTTP, nombres y asignaciones semánticas de tokens visuales son propuestas; los valores de color y familias de §8.6 se extrajeron del CSS de preliminar-b. Los wireframes y modelos Mermaid no son un prototipo ejecutado ni una auditoría de usabilidad. El documento no otorga permisos de ejecución ni autorización para modificar el repositorio.

### 15.1 Referencias adicionales de esta revisión

Fuentes de interacción históricas consultadas el 27-11-2026: documentación oficial de Freeplane (primeros pasos, atajos y marcadores), Mind Elixir (guía de atajos y capacidades) y Cytoscape.js (documentación y estrategias de layout), enlazadas en §8.19. No se ejecutaron benchmarks de estos motores ni se comprobó equivalencia ergonómica; quedan como antecedentes y no como fuente normativa tras la directiva v0.4. La referencia de interacción vigente es el workbench UX-v4/V6 (V4-PORT). Los umbrales de zoom, presupuestos de nodos y medidas del canvas son históricos y no requisitos. Los referentes adicionales de §12.3 son patrones a investigar y no productos auditados. No se ha reconsultado el HEAD del framework para esta revisión: se conserva la base de v0.2, y C0 debe fijar y verificar las revisiones exactas antes de ejecutar. No se han creado blueprints ni modificado repositorios en el documento original.

## 16. Declaración de cierre

ArqUX Workspace UI debe hacer visible lo que el framework conserva, comprensible lo que gobierna y accesible aquello sobre lo que el humano puede decidir. Cada vista deberá responder a una necesidad real del Arquitecto; cada acción deberá expresar una capacidad gobernada; cada cifra deberá poder rastrearse a su fuente. La interfaz no reemplaza a los agentes ni a su entorno: cierra el ciclo de colaboración al proporcionar al humano una experiencia integral, continua y verificable sobre el mismo núcleo.

**Una sola fuente de verdad. Un ciclo completo. El criterio permanece.**

## 17. Anexo — Brechas vigentes del workbench (v0.4)

> **v0.4 (2026-12-04).** Inventario único de brechas declaradas, consolidado desde `CIERRE-V6.md` §2-4 y el informe de auditoría C1B V5. Ninguna brecha se declara cerrada aquí: el cierre exige evidencia de implementación y, cuando corresponda, decisión del Arquitecto. Fuente: CIERRE-V6 §2-4.

> **Avance BLP-009 (2026-12-04):** G-10, G-11 y G-12 con decisiones registradas; G-01/G-02/G-03/G-04/G-07/G-13/G-14 con implementación y evidencia; G-05/G-06 con kit humano y cierre pendiente; G-08 diferida.

**Estados admitidos:** `abierto` (sin trabajo iniciado), `parcial` (hay avance verificado, falta cierre), `diferido` (requiere decisión o aprobación previa), `pendiente-decisión` (depende del Arquitecto), `deprecado-por-diseño` (el criterio anterior no aplica y se documenta).

| ID | Brecha | Severidad | Estado | Fuente | Decisión pendiente |
|---|---|---|---|---|---|
| G-01 | Deep link directo a una incidencia desde cualquier vista | media | parcial | CIERRE-V6 §2 (F13–F28) | Backend `scope` en issue.read/list y parser `deep-link.mjs` (BLP-009); verificación en navegador pendiente |
| G-02 | Relaciones tipadas en la vista Relaciones | media | parcial | CIERRE-V6 §2/§4 (A16/A22) | `/api/relations` + panel “Relaciones verificadas” en UI (BLP-009); aristas de ciclo/tarea/blueprint |
| G-03 | Manifest y gates reales en la UI (no desde snapshot) | alta | parcial | CIERRE-V6 §2/§4 (A16/A22) | Parser único `cycle_gates.py` consumido por manifest e indicators (BLP-009); §9 fuente preferida |
| G-04 | Recorrido completo solo con teclado | media | parcial | CIERRE-V6 §2 (F29–F34) | Recorrido crítico PASS en harness (BLP-009); lector de pantalla queda en G-05 |
| G-05 | Lector de pantalla en recorridos críticos | media | pendiente-decisión | CIERRE-V6 §4 (A13/A30) | Kit `HUMAN-VALIDATION-KIT.md` listo; sesión humana pendiente |
| G-06 | Primera vista humana en resoluciones reales | media | pendiente-decisión | CIERRE-V6 §4 (A13/A30) | Kit `HUMAN-VALIDATION-KIT.md` listo; sesión humana pendiente |
| G-07 | Stress 5000 filas / 10 pestañas / polling real | baja | parcial | CIERRE-V6 §4 (A32) | 5000 filas y 10 pestañas medidas (walk 865 ms, heap 9.5 MB); polling real pendiente |
| G-08 | Exportación y series temporales desde la UI | baja | diferido | CIERRE-V6 §2 (F35–F37/A35) | Diferido por decisión del Arquitecto 2026-12-04 (BLP-009) |
| G-09 | `check:offline` heredado del prototipo V4 | baja | deprecado-por-diseño | CIERRE-V6 §4 | C1-B requiere lectura viva; no se debilita |
| G-10 | Persistencia de estado personal (pestañas, favoritos, tema) | media | parcial | CIERRE-V6 §2/§4 (A10/A24) | Aprobada 2026-12-04; schema_version=1, claves cerradas, 0600, same-site (BLP-009) |
| G-11 | `task.read` con path de proyecto resuelve el ciclo más reciente | baja | parcial | CIERRE-V6 §3 | Decisión 2026-12-04: current-cycle wins; orden numérico corregido y probado |
| G-12 | Traversal intra-workspace que normaliza y lee | baja | parcial | CIERRE-V6 §3 | Opción 2 reforzada: whitelist, sin `?token=`, same-site y subárboles sensibles denegados |
| G-13 | Ítems A en estado L/D (contrato real completo / decisión) | media | parcial | CIERRE-V6 §2 | Matriz P0 y evidencias BLP-009; cierre A L/D sigue requiriendo auditor |
| G-14 | Filtros foco/caret y comparador con drill-down | baja | parcial | CIERRE-V6 §2 (F13–F28) | Caret y filtro verificados (F30 PASS); comparador con drill-down existente |

> **Regla de cierre:** una brecha pasa a `cerrado` únicamente cuando existe evidencia reproducible de implementación o de aceptación humana explícita, registrada en su BLP o tarea. Este anexo no sustituye esa evidencia.
