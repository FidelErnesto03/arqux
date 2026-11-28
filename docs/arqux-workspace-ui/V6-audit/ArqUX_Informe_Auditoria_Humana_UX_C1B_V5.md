# ArqUX Workspace UI — Auditoría funcional y experiencia humana

**Objeto:** `arqux-workspace-ui-C1B-v031-actual.zip` · interfaz V5 Intelligence Workbench, build 2026-11-28T21:08:30.430Z.  
**Fecha:** 28 de noviembre de 2026.  
**Estado:** informe independiente de revisión, propuesta de cambios y aceptación; no autoriza modificaciones ni aprueba C1B.  
**Destinatarios:** Arquitecto, ejecutor de implementación, auditor independiente.  
**Identificación del paquete:** SHA-256 `44ec972eff04a970437d7109832b7efe9ce9e7f217c829bbf7cb44dca8556f41`.

## 0. Dictamen ejecutivo

**NO APROBAR como experiencia definitiva. APTA como base para una iteración correctiva.** No recomiendo una reescritura ni regresar al prototipo basado únicamente en mapas. La V5 ya posee una dirección de diseño coherente: una superficie de trabajo sobria, navegación lateral, pestañas, búsqueda, inspección rápida, comparador y separación explícita de gobierno y calidad de datos. Debe conservarse.

El problema es más profundo que el acabado: el portal aún funciona principalmente como un **inventario navegable**, no como un instrumento de investigación operacional. Encontrar un objeto es relativamente fácil; responder por qué está bloqueado, qué falta para verificarlo, qué evidencia lo respalda o qué acción corresponde es mucho más difícil. En varios recorridos, los indicadores son botones que no llevan al conjunto exacto que representan. En otros, el estado de la lectura, el alcance y la procedencia dejan de ser fiables.

Las anomalías prioritarias son concretas: una colección de ARQUX incorpora registros de Manhattan al cargar otro proyecto; una tarea de Manhattan se identifica visualmente como ARQUX; el contador de bloqueados puede pasar de 1 a 0 al ocultar una fila; errores de lectura se presentan como ausencia de registros; el detalle de un proyecto permanece en caché tras actualizar el snapshot, sin marcar la antigüedad de esa lectura; y una búsqueda anterior puede añadir resultados a otra posterior. En una herramienta de gobierno, son defectos de confianza, no simples defectos visuales.

**La prioridad es que el humano pueda investigar y decidir con confianza. No agregar más indicadores ni decoración hasta garantizar la identidad, el alcance, la frescura y la navegabilidad de todos los datos.**

### Resultado por dimensión (juicio cualitativo, no medición de usuarios)

| Dimensión | Evaluación | Condición para avanzar |
|---|---|---|
| Identidad visual | Buena base | Conservar paleta y densidad moderada; mejorar jerarquía y consistencia. |
| Orientación inicial | Parcial | Prioridades accionables antes que inventario y aclarar qué es global. |
| Navegación | Parcial | Rutas y pestañas existen; alcance, persistencia y regreso requieren endurecimiento. |
| Profundidad operacional | Insuficiente | Leer contratos, gates, tareas, incidencias y evidencias sin callejones sin salida. |
| Veracidad de datos | Bloqueante | Corregir contaminación de ámbito, errores convertidos en vacío y cachés obsoletas. |
| Accesibilidad | Parcial, no certificada | Foco, semántica, teclado, estados y contraste deben validarse en V5. |
| Escalabilidad | No demostrada para la UX completa | Colecciones reales, paginación/virtualización, cancelación y medición. |
| Seguridad / gobierno | No validable de extremo a extremo aquí | Preservar solo lectura; verificar el servidor local real y el singleton. |

## 1. Alcance, método y evidencias

### 1.1 Qué examiné

- El `dist/index.html` entregado (no las capturas históricas de C1-A), su CSS, `dist/src/v5/app.mjs`, `model.mjs`, renderer Markdown y snapshot. Contrasté los archivos fuente equivalentes y el script de build.
- `package.json`, pruebas incluidas, `REPORTE-C1B.md`, `ANALISIS-USUARIO-C1B.md`, `IMPLEMENTACION-V5.md`, documentos históricos de gates, accesibilidad y reconciliación; además del modelo real y ADR-002 previamente entregados.
- El snapshot congelado contenido en el paquete: generado 2026-11-28T13:10:00Z. Sus métricas no son las del momento de la auditoría. No sustituí los datos del paquete por los del informe C1B ni por el modelo real anterior.
- Patrón heurístico de Nielsen Norman Group (especialmente aplicaciones complejas) y criterios WCAG 2.2 como referencias normativas externas. No los utilicé para atribuir certificaciones ni resultados empíricos.

### 1.2 Cómo actué como usuario

Usé Chromium 144 y Playwright para recorrer controles visibles, pulsar botones, buscar, seleccionar proyectos, expandir registros, cambiar perspectivas, ocultar un bloqueo, cambiar de tema, investigar incidencias, recuperar el detalle y probar resoluciones de 1440×900, 1024×768, 768×1024, 390×844 y 320×640. Evalué las capturas resultantes y el texto visible, y contrasté el comportamiento con las rutas y handlers de origen. No me limité a invocar funciones internas ni a leer el código.

**Limitación del entorno:** Chromium bloqueó la navegación HTTP directa (ERR_BLOCKED_BY_ADMINISTRATOR). Para poder experimentar la UI, construí un harness de prueba en el navegador que inserta el HTML y CSS del build entregado, concatena los módulos JS preservando la lógica, y simula únicamente el bootstrap y las respuestas API. No reproduce la CSP de producción, las cargas reales de red, la fuente tipográfica externa al CSS si no se logra cargar, ni el servidor Python. El código original no se modificó. Los casos de lectura viva aquí son **respuestas controladas**, no conexiones a tu workspace. Las capturas se generaron en esta revisión; no son las incluidas por Alfred. La recuperación de sesión se simuló reconstruyendo una página sin token; el defecto de recarga se fundamenta también en el código que elimina el token y lo guarda solo en memoria. La prueba denominada `browser back` en el log comprueba el hash, no ejecuta el botón Atrás del navegador; la ausencia de pushState/popstate se verifica por inspección.

No entrevisté usuarios ni medí tiempos humanos. El análisis es un recorrido cognitivo de experto con pruebas funcionales de navegador; los objetivos de rendimiento/usabilidad de este documento son propuestas a verificar, no resultados ya obtenidos.

### 1.3 Resultados de pruebas

| Prueba | Resultado | Interpretación |
|---|---|---|
| `npm test` | 44/44 pasan | Buena cobertura unitaria; no demuestra recorridos humanos ni integridad de scope. |
| `python tests/browser-v5.py` original | Falla primer assert: espera `BLP-015` en Inicio | La vista inicial cambió; la suite de navegador está desactualizada. No eliminar el test: reescribir la aserción y añadir el recorrido correspondiente. |
| Harness propio, offline | Navegación principal, filtro Manhattan (4 filas), búsqueda, tema y vistas ejecutables | Base funcional confirmada. |
| Harness propio, API controlada | Carga lazy, contaminación de ámbito, errores como vacío, carrera de búsqueda, fallo de lectura de incidencia | Casos reproducidos; no equivalen a validar el backend. |
| Responsive | Sin desborde horizontal global del documento en las cinco resoluciones inspeccionadas | No garantiza que los contenidos internos, diálogos y targets sean accesibles. |
| Seguridad Python, listener, concurrencia real, permisos reales | No evaluados | El ZIP no contiene el servidor Python. Los 13/13 y 3281 pass de REPORTE-C1B son resultados reportados por el proyecto, no repetidos aquí. |

El paquete de evidencias adjunto contiene capturas PNG, resultados estructurados, logs de pruebas y harnesses reproducibles. En los logs, `None` es el retorno normal de un clic/captura, no un valor de negocio. Un timeout de la prueba de proyecto anidado usó el ID incorrecto `Manhattan/BEX` cuando el snapshot representa `BEX` con padre Manhattan; no se considera defecto probado de navegación anidada. El tratamiento de rutas de subproyectos sí requiere validación específica por su representación canónica.

### 1.4 Clasificación de los hallazgos

- **R**: reproducido en el navegador (offline o con respuestas controladas, indicado en cada caso).
- **C**: confirmado por inspección estática del código/contrato, pendiente de prueba real de integración.
- **D**: mejora de diseño derivada del recorrido, no defecto empírico demostrado con usuarios.
- **P0**: impide aprobar la experiencia o compromete interpretación/autoridad/datos. **P1**: obstaculiza un recorrido frecuente. **P2**: mejora importante de eficiencia, legibilidad o alcance, posterior a P0/P1. No todas las propuestas requieren backend nuevo; confirmar contrato real antes de consumirlo.

## 2. Visión humana: qué necesita resolver realmente el portal

No diseñar una pantalla para cada handler. Diseñar una investigación que atraviese los handlers necesarios y termine con una conclusión verificable. Las cinco preguntas de cualquier entrada son: ¿qué está ocurriendo?, ¿en qué ámbito?, ¿por qué debería importarme?, ¿qué puedo comprobar?, ¿qué puedo hacer a continuación?

| Persona / intención | Entrada natural | Resultado de trabajo esperado |
|---|---|---|
| Arquitecto: revisar al comenzar el día | Inicio / Atención | Distinguir decisiones HUMAN, bloqueos, riesgos, cambios y lecturas fallidas; elegir un caso. |
| Gobernador: comprender un bloqueo | Fila de bloqueo | Contrato, causa (si registrada), criterios, dependencias, evidencia, autoridad competente y paquete de contexto. |
| Ejecutor: localizar una tarea | Proyecto o búsqueda | Objetivo, procedimiento, criterios, ciclo y blueprint real; estado de dependencias, próxima lectura y evidencia. |
| Auditor: verificar cierre | Ciclo → criterio → evidencia | Identidad de origen, evento, timestamp, procedencia, integridad y brechas; volver al criterio exacto. |
| Arquitecto: comparar proyectos | Portafolio | Comparación de magnitudes y estados con igual definición, ámbito y fecha; diferencias de calidad claramente separadas. |
| Usuario: retomar una investigación | Últimas visitas / pestañas | Restaurar contexto, filtros, selección y scroll sin restaurar silenciosamente datos sensibles o caducados. |

El portal C1B es de solo lectura según su documentación de fase. La UI no debe simular aprobación, edición, cierre ni registro de trabajo. Debe ayudar a preparar una actuación gobernada por el canal habilitado. Si en una fase futura se autorizan mutaciones, requerir ADR, principal humano, permisos, precondiciones, evidencia y pruebas específicas. El hecho de poder construir un botón no autoriza construir una mutación.

## 3. Recorridos experimentados

### WF-01 — Entrar y saber qué necesita mi criterio

**Acción:** Inicio → Mi intervención → examinar el bloqueo → ocultarlo.  
**Resultado:** Inicio separa atención y reconciliación, lo cual es valioso. Sin embargo, a 1440×900 las cinco métricas ocupan dos filas (4+1), dejando tres espacios vacíos; la atención baja a la mitad inferior y la confianza queda parcialmente debajo del pliegue. Los encabezados principales favorecen «Explorar proyectos» y «Comparar proyectos», antes que la intervención. En el teléfono, atención aparece apenas al final de la primera pantalla. Tras ocultar BLP-015 la métrica «Blueprints bloqueados» indica 0 mientras el menú conserva 1. **F01, F07, F13, F14**. Evidencia 01–03, 21_responsive_390.

**Recorrido objetivo:** ver en la primera pantalla los casos accionables, separando HUMAN confirmado, diagnóstico de bloqueo, incidencia y problema de datos. Abrir una fila con un clic; presentar causa, proyecto, ciclo, autoridad y evidencia disponibles. Ocultar de mi vista nunca altera el número reportado por el núcleo.

### WF-02 — Investigar otro proyecto y volver a ARQUX

**Acción:** Proyectos → filtrar Manhattan → abrir → cargar detalle → abrir ciclo → tarea → regresar a ARQUX.  
**Resultado:** el filtro devuelve Manhattan y sus tres subproyectos (correcto como búsqueda contextual). Offline hay un botón de carga viva que falla con un toast genérico. Con API controlada, se carga un ciclo, blueprint y tarea de Manhattan. El blueprint aparece después en ARQUX / Blueprints: de 9 registros pasa a 10 y permanece el denominador 215. La tarea `task:Manhattan/CYCLE-01/T-002` presenta Proyecto ARQUX. Un indicador del ciclo lleva a la colección global ARQUX, y un indicador del proyecto Manhattan vuelve al propio proyecto. **F02, F03, F04, F15**. Evidencia 04–06, 23–24, 33.

**Recorrido objetivo:** un proyecto funciona de igual manera que cualquier otro, independientemente de cuál era el proyecto inicial. Contexto visible en encabezado, pestaña, URL, fuentes y llamadas; todas las colecciones conservan filtros de proyecto y ciclo.

### WF-03 — Verificar cierre y navegar por identidad compuesta

**Acción:** ARQUX → Ciclos → CYCLE-18; búsqueda T-002 → abrir tarea → contenido.  
**Resultado:** se muestra una pista ordinal y hay advertencia para un ciclo cerrado con tarea abierta documentada. Correcto no inventar fechas. La búsqueda distingue T-002 de CYCLE-02 y CYCLE-07 en el fixture y también devuelve señales que mencionan T-002. El detalle de tarea viva simulado consulta solo `task_id=T-002` y `path=ARQUX/.arqux`, omitiendo el ciclo. No se pudo confirmar cómo el servidor resuelve esta ambigüedad; el cliente no aporta toda la identidad de la entidad seleccionada. **F05, F16, F17**. Evidencia 07–08, 12–13.

**Recorrido objetivo:** elegir ciclo exacto, verificar criterios de cierre y tarea exacta. Cada evidencia lleva al objeto relacionado, y el sistema evita cualquier consulta ambigua.

### WF-04 — Desbloquear un blueprint sin mutar

**Acción:** buscar BLP-015 → resumen → contenido → relaciones → fuente.  
**Resultado:** resumen honesto al no inventar causa ni identidad. Contenido vivo controlado muestra metadatos y dos flags `has_*`; la UI declara que el cuerpo contractual no se sirve (RENDER_ERROR). No hay todavía un checklist verificable de aceptación; los flags describen presencia de secciones, no cumplimiento del contrato. Relaciones dibuja contenedores y accesos, no dependencias documentadas. **F18, F19, F20**. Evidencia 09–11, 35.

**Recorrido objetivo:** abrir una entidad y visualizar primero su situación, contrato y criterios relevantes, luego evidencias, riesgos, autoridad y pasos posibles. Si el cuerpo no está disponible, mostrar qué lectura falló y reintento. No interpretar un flag de presencia como criterio verificado.

### WF-05 — Investigar incidencias de Manhattan

**Acción:** Trazabilidad → Incidencias → seleccionar tarjeta Manhattan 10 → leer una incidencia.  
**Resultado:** el clic en Manhattan no cambia el proyecto: el log contiene solo `issue_list path=ARQUX/.arqux`. Ante un 503 del listado, la UI dice «Sin incidencias reportadas para ARQUX». Ante un 503 de `issue_read`, permanece «Cargando cuerpo de la incidencia…» y se registra un error JavaScript no gestionado (`503`). **F06, F08, F21**. Evidencia 25, 30–31.

**Recorrido objetivo:** desde la tarjeta de Manhattan se abre su listado filtrado y el cuerpo en un panel de lectura, con carga/error/vacío diferenciados. Nunca confundir «no pude consultar» con «no existen».

### WF-06 — Buscar conocimiento, sesiones y regresar

**Acción:** Conocimiento y Agentes → consultar; buscar dos términos rápidamente; marcar favorito y reconstruir sesión.  
**Resultado:** los errores 503 de lecciones y sesiones se convierten en listas vacías. Una lección devuelta por la API de prueba muestra nombre y causa truncada, no el contenido completo. `zzold`, más lento que `zznew`, aparece después bajo la nueva búsqueda. No hay selección de resultado mediante flechas (foco permanece en input), y Enter abre el primer botón. Favoritos, tema y pestañas no se conservan entre sesiones reconstruidas. **F08, F09, F10, F22, F23, F24**. Evidencia 15–16, 26–29, 34.

**Recorrido objetivo:** conservar la investigación y sus filtros; distinguir entidades, contenido, criterios y evidencia; leer el registro completo y volver al resultado seleccionado sin duplicar pestañas ni perder el contexto.

### WF-07 — Comparar proyectos y comprobar fuentes

**Acción:** Proyectos → Comparar → elegir ARQUX en ambos selectores; Gobierno → Fuentes.  
**Resultado:** comparación gráfica de valores con escalas por métrica, útil para magnitudes. Permite comparar un proyecto consigo mismo sin propósito explícito. El snapshot distingue 21 listados, 18 meta-brain, 22 raíces y 24 filas; no son conjuntos equivalentes. ARQUX informa 215 BLPs con 222 estados contabilizados en este ZIP (incluye 11 cancelados). La barra usa 222, advertido en texto, pero la representación llena el 100% pese a la inconsistencia. **F11, F12, F25**. Evidencia 14, 19, 24.

**Recorrido objetivo:** seleccionar proyectos sin perder la colección de origen, comparar magnitudes y distribuciones compatibles, ver diferencias de cobertura, y poder seguir cada métrica hasta sus miembros.

## 4. Hallazgos P0: confianza e integridad (bloqueantes)

### F01 · Ocultar un bloqueo altera su métrica · R/P0

**Reproducción:** Mi intervención → X de BLP-015. Antes: 1 bloqueado. Después: 0 en la página, el menú todavía indica 1, y el texto «No hay filas de bloqueo incluidas». Captura 03. `attention()` filtra `UI.dismissed` antes de calcular la cantidad visible y la usa como si fuera fuente activa.

**Cambio:** separar `reportedTotal`, `loadedCount`, `visibleCount`, `hiddenCount`. Sustituir «Descartar» por «Ocultar de esta vista»; etiqueta explícita local, undo accesible, filtro «Mostrar ocultos (1)». No ocultar por defecto HUMAN confirmado ni errores críticos. Mantener contador canónico, incluso al filtrar.

**Aceptación:** tras ocultar uno de cinco bloqueos reportados, siguen siendo 5 reportados; 4 visibles si los cinco están cargados; 1 oculto; restaurar sin ninguna mutación API. Distinguir el caso en que solo se dispone de parte del listado.

### F02 · Contaminación de colecciones por scope · R/P0

`collection()` (línea 42 de `src/v5/app.mjs`) filtra prefijos de todas las entidades en `E`; `registerScoped()` añade entidades de otros proyectos a `E`. Reproducido: abrir Manhattan, cargar un BLP simulado y regresar al inventario ARQUX; aparece «Contrato de prueba» de Manhattan y 10/215 en lugar de 9/215 (24). Es el defecto más peligroso de la aplicación.

**Cambio:** modelo normalizado con `workspaceId`, `projectId`, `cycleId`, `entityKind`, `entityId`, no deducir ámbito del prefijo de texto. Selector `collection(kind, scope, filter)` con política explícita global/proyecto/ciclo. Cada contador se calcula de la misma colección que alimenta su drill-down. Global y scoped son vistas distintas del mismo modelo, no mezclas de filas.

**Aceptación:** fixture con dos proyectos, ambos `CYCLE-01/BLP-001`; al navegar a cada proyecto jamás se mezclan registros; global muestra ambos con su scope y agregado explícito. Repetir con tareas, ciclos, proyectos anidados, eventos e incidencias.

### F03 · Identidad visual incorrecta de una tarea · R/P0

`detail()` imprime literalmente `Proyecto: ARQUX` para cualquier tarea (47). Reproducido con `task:Manhattan/CYCLE-01/T-002` (33). Un operador puede preparar una actuación sobre el proyecto equivocado.

**Cambio:** eliminar constantes ARQUX del modelo genérico; resolver nombre de proyecto de `entity.scope.projectId`, no de una descripción ni de parseo improvisado. Encabezado, breadcrumb, pestaña, inspector, copia de contexto y lectura API deben utilizar el mismo scope. La instancia ARQUX es un ejemplo, no una excepción semántica.

**Aceptación:** las cinco superficies coinciden con la clave canónica; pruebas de cambio de proyecto y dos IDs idénticos, incluido un proyecto anidado.

### F04 · Indicadores fuera del ámbito o sin navegación efectiva · R/P0

En Manhattan, el KPI Ciclos enlaza al propio proyecto; en un ciclo Manhattan, el KPI Blueprints incluidos abre ARQUX / Blueprints. `detailProject()` y `detail()` líneas 41/46. No es suficiente que un botón reaccione: debe mostrar los registros que justifican el valor.

**Cambio:** ruta tipada `{collection:blueprints,projectId,cycleId,status}`. Un contador 1 bloqueado abre exactamente la colección de bloqueados del proyecto seleccionado. Si el detalle no está disponible, mostrar «Cargar listado» (con coste/estado) o deshabilitar con explicación; no prometer navegación. Indicadores de fuentes van al control concreto, no a una portada genérica.

**Aceptación:** tabla de contrato indicador → scope → fuente → filtro → número; prueba para todos los KPI accionables. Ninguna tarjeta activa vuelve sin efecto a la misma vista ni cambia de proyecto por sorpresa.

### F05 · Lectura y comando de tarea pierden el ciclo · R+C/P0

T-002 se repite en distintos ciclos. La interfaz almacena clave compuesta, pero `loadArtifact()` y `mcpCmd()` envían solo `task_id` y `path` (líneas 69 y 138 aproximadas). La llamada registrada fue `/api/task_read?task_id=T-002&path=ARQUX/.arqux`. El resultado del backend real es desconocido. `mcpCmd()` para un ciclo devuelve `cycle.current`, no necesariamente el ciclo seleccionado. El comando de identidad contiene una ruta local fija, y las rutas de los hijos de proyectos anidados pueden perder el padre cuando no existe `relpath`.

**Cambio:** consultar catálogo/esquema real del handler; incluir referencia exacta ciclo/tarea o ruta de artefacto validada. Si el handler no admite una identidad inequívoca, bloquear esa acción con explicación y resolver la brecha del contrato. Comandos de inspección y actuación son diferentes; copiar JSON/payload estructurado preferentemente. Nunca construir comandos de shell no escapados desde etiquetas; no incluir tokens. Resolver rutas desde inventario autorizado, no inferir por ID corto.

**Aceptación:** T-002 de CYCLE-02 y CYCLE-07 retornan documentos diferentes y correspondientes al clic; `cycle` histórico no produce un comando de ciclo actual; proyecto anidado conserva el path canónico. El backend rechaza ambigüedad.

### F06 · Incidencias aparentemente por proyecto consultan ARQUX · R/P0

`issuesPage()` usa `cur().q||'ARQUX'`, tarjetas `metric('issues',n,p,...)` sin contexto. Pulsar Manhattan (10) mantiene la consulta ARQUX (30). Se reprodujo con una respuesta de lista válida.

**Cambio:** selector de proyecto explícito o ruta scoped, estado local por pestaña, filtros de severidad, estado, texto y fecha. Click en cualquier tarjeta cambia scope y activa `open` si dice incidencias abiertas. Etiquetar resultado, fuente y fecha. No usar campo de búsqueda como ruta.

**Aceptación:** Manhattan → llamada con scope Manhattan, filas y total Manhattan; cambiar a Conquistadores → segunda consulta y lista correspondiente; volver recupera filtro anterior. Proyecto sin acceso no aparece como vacío.

### F07 · Agregados globales ignoran desconocidos y potencial solapamiento · C/P0

`home()` usa `p.cycles_open||0` y `p.blps?.blocked||0` al sumar. Se visualiza «15 ciclos abiertos» como global aunque valores ausentes se convierten en 0 para la suma; las filas incluyen raíces anidadas y ausentes. No se verificó si los contadores del padre incluyen los hijos, por tanto no afirmar doble conteo efectivo; sí existe riesgo no resuelto. El menú usa `S.intervention.blocked_blps`, y Mi intervención usa filas ARQUX, mientras Inicio suma todo el inventario.

**Cambio:** cada métrica debe declarar alcance (proyectos con datos / proyectos elegibles), deduplicación de raíces, semántica de agregación y timestamp. Mostrar «15 conocidos · X/Y proyectos con dato» si cobertura parcial; jamás `0` total cuando existe desconocido. Atención global y proyecto actual son filtros del mismo conjunto, no contadores semánticamente distintos bajo igual etiqueta.

**Aceptación:** fixture con un proyecto sin conteo, uno ausente y uno anidado; agregado solo de conjuntos disjuntos documentados. Si no puede garantizarse, desglosar por proyecto sin total global. HUMAN unknown no es 0 ni «todo resuelto».

### F08 · Los fallos se convierten en ausencia; carga sin salida · R/P0

`issuesPage()` ante rechazo almacena `[]`; `lessonsPanel()` almacena `{entries:[],total:0}`; `sessionsPanel()` almacena `[]`; `issue_read` no captura rechazo. Reproducción con 503: «Sin incidencias reportadas», «Sin lecciones devueltas», «Sesiones timelog (0)», y cuerpo de incidencia perpetuamente cargando con error JS. Capturas 25–27 y 31.

**Cambio:** recurso como estado discriminado `idle | loading | success | empty | stale | forbidden | unauthenticated | error`, con datos válidos opcionales, origen y `fetchedAt`, código de error útil y reintento. Vacío únicamente si respuesta válida y exitosa realmente contiene cero miembros. Error debe permanecer visible junto al recurso; toast es complemento, no único mecanismo. No almacenar un 503 como vacío permanente.

**Aceptación:** simular 401, 403, 404, 429, 503, timeout y payload malformado para todas las colecciones. Mostrar mensaje específico, última lectura válida solo si está etiquetada, retry; ningún error se representa como cero ni loading interminable. No mostrar información de una sesión previa no autorizada sin política explícita.

### F09 · Búsqueda asincrónica mezcla consultas · R/P0

`searchResults()` lanza `cortex_corpus_query` en cada cambio sin debounce, cancelación ni guard de consulta; resultado se inserta en DOM actual. Reproducido al escribir zzold y luego zznew: ambos aparecen, nuevo primero y antiguo después (28). Riesgo de abrir un documento que no pertenece a la consulta vigente.

**Cambio:** búsqueda local inmediata; búsqueda de corpus con debounce 250–350 ms propuesto, `AbortController`, `requestId` y validación de query/scope/dialog al aplicar resultados. Al cerrar la paleta cancelar y liberar resultados. Estados independientes por tipo de búsqueda; limitar y paginar.

**Aceptación:** 20 consultas rápidas con respuestas fuera de orden: solo la última puede actualizar el panel; un resultado atrasado no cambia el listado ni el foco. Probar abrir/cerrar, cambiar proyecto y perder conexión durante una búsqueda.

### F10 · Refresco no refresca todos los datos visibles · R+C/P0

`refreshLive()` reemplaza snapshot pero no invalida `SCOPED`, `ART_CACHE`, `ISSUE_CACHE`, `LESSON_CACHE`, `SESSION_CACHE` ni `VIRTUAL`. `drill()` se niega a volver a leer si `SCOPED[name]` existe. Reproducido: cargar Manhattan, cambiar timestamp controlado del snapshot y refrescar; hay una sola consulta scoped, el detalle viejo permanece con etiqueta de lectura viva. El timestamp global puede acompañar registros de otra generación.

**Cambio:** caché por `{workspace, scope, entity, handler, params, authEpoch}`; timestamp y estado por recurso. Refresco global marca scoped/artefactos como stale y revalida los visibles o les ofrece actualización. Política TTL configurable; nunca atribuir timestamp de snapshot a lectura de otro recurso. Mantener la última lectura válida etiquetada si el refresco falla. Inflight deduplicado, cancelación al navegar, proteger respuestas de revisión anterior.

**Aceptación:** cambiar datos de detalle y de listado entre revisiones simuladas: los visibles se actualizan o indican antigüedad específica; `sourceView` informa la revisión correcta; sin pérdida de filtros, scroll ni foco. Probar caída 503 y posterior recuperación, cambio de propietario HTTP y credenciales.

### F11 · Cobertura y exactitud se confunden con «Completo» · R+C/P0

Proyecto ARQUX recibe `completeness:complete` y muestra «Completo» aunque en el mismo panel solo hay 9/215 blueprints y 5/84 tareas, y la distribución suma 222/215. En Manhattan se ven igualmente diferencias 105/103 y 140/160. No es necesariamente falso que *una fuente* se declare complete; la etiqueta genérica no explica qué cubre. Capturas 06, 23–24.

**Cambio:** no usar badge universal de salud. Presentar tres campos independientes: **disponibilidad**, **cobertura de registros** y **reconciliación**. Mantener el valor declarado por fuente como dato, no como veredicto UI. Si el agregado no reconcilia, representar la diferencia como advertencia textual y tabla; evitar barra que sugiera progreso sobre total real. Una distribución de estados contabilizados puede mostrarse si el denominador está en la etiqueta, no solo nota pequeña. Añadir regla para suma inferior, superior y estados ausentes.

**Aceptación:** casos 222/215, 140/160, total null, 0/0 y más filas que total. Mostrar diferencia con signo, no fabricar residual en caso de sobreconteo, ni afirmar porcentaje de finalización con datos inconsistentes.

### F12 · Autenticación, origen y navegación degradan al recargar · C/P0

El token se lee del query y se elimina con `history.replaceState`; queda solo en memoria. Al recargar o abrir un deep link en otra pestaña, el código vuelve a snapshot si no recibe token. El banner avisa, pero la experiencia se interrumpe y puede confundirse una lectura local congelada con el contexto vivo anterior. La simulación de reconstrucción de página sin token confirma que arranca en snapshot; no se ejecutó un reload HTTP real aquí. `renderSource()` denomina la fuente global; filtros conservan la leyenda «Snapshot» incluso durante live.

**Cambio:** protocolo de sesión local con reautenticación segura o mecanismo aprobado de renovación/bootstrap. Evaluar cookie HttpOnly/SameSite/host-only y expiración según modelo de amenazas de loopback, validación Origin/Host, no almacenar secreto en localStorage ni en URLs copiables. No introducir una solución de credenciales sin aprobación de seguridad. Si se pierde sesión, pantalla de reconexión con último contexto visible claramente etiquetado; no sustituir silenciosamente por fixture. Diferenciar hora de lectura, snapshot generado y conectividad del servidor. Facilitar copiar enlace sin secretos. Probar múltiples pestañas y recuperación del singleton real.

**Aceptación:** recargar mantiene una sesión autorizada o muestra reautenticación explícita y restaura el ámbito tras ella; nunca cambia de fuente sin una señal inequívoca. El token no aparece en URL copiada, almacenamiento persistente, captura ni logs. Validación con backend real obligatoria.

## 5. Hallazgos P1: UX y profundidad funcional por módulo

### F13 · Inicio no prioriza lo que el humano debe decidir · R+D/P1

En 1440×900 las métricas 4+1 desperdician una fila; «Atención global» aparece tras ella y solo muestra un subconjunto de tres proyectos. El usuario debe inferir qué es urgente de cifras sin causa. En 390px, atención queda por debajo de tarjetas. Capturas 01, 21. Conservar la sobriedad actual, no el exceso de cabecera y explicaciones repetidas.

**Diseño:** encabezado compacto «Workspace / actualización / solo lectura»; primer bloque **Qué requiere tu atención**, con estado confirmado o desconocido; a su derecha salud de datos y última lectura. Segunda banda compacta de indicadores: proyectos, ciclos, bloqueos, HUMAN, controles; 5 columnas en ancho suficiente o 3+2 balanceado. Bajo ella, actividad y proyectos recientes/relevantes. Información técnica de snapshot en un único indicador global y detalle expandible; en fallo de conexión un banner persistente, no tres avisos repetidos.

**Aceptación:** a 1440×900 y 1024×768 el primer caso accionable, su proyecto y causa disponible se ven sin scroll; móvil comienza por atención. Si no hay casos confirmados, texto «No hay decisiones HUMAN confirmadas en X/Y proyectos consultados», no mensaje tranquilizador absoluto.

### F14 · Priorización de atención mezcla categorías y usa corte fijo · C+D/P1

`home()` ordena por bloqueo/issue/ciclo y corta un subconjunto. Un issue no es una decisión humana; dos ciclos abiertos son una señal para revisar, no por sí solos una anomalía si la política lo permite. No existe selección explícita de «ver todos» los casos del mismo tipo y ámbito.

**Diseño:** bandeja con secciones «Decisiones humanas confirmadas», «Bloqueos por investigar», «Incidencias abiertas», «Confianza de datos». Orden por severidad/fecha/impacto solo si está documentado; mostrar regla de orden. Cada elemento incluye estado, tipo, origen y siguiente acción. Filtro por proyecto/categoría y agrupación; resumen no cambia datos canónicos. No inferir dependencia o criticidad a partir del conteo.

**Aceptación:** casos de HUMAN ausente, bloqueo sin causa, incidencia sin severidad y deriva no accionable se distinguen. Todos los casos son accesibles sin volver a Inicio.

### F15 · Portafolio jerárquico y carga lazy poco naturales · R+C+D/P1

Proyectos se muestra como tabla con flechas «↳» y padre; el filtro Manhattan devuelve cuatro filas (bien). No existe expansión/contracción real de árbol ni vista contextual de estado de carga por proyecto. Al abrir un proyecto distinto de ARQUX debe buscar «Cargar detalle vivo» dentro de Cobertura y gobierno; offline el botón es activo y solo aparece un toast genérico. Los 3 «destacados» se toman de las primeras filas, no de preferencia humana.

**Diseño:** vista jerárquica compacta con expand/collapse, estado de registro y presencia separados, búsqueda de descendientes que abre ancestros; conmutación opcional tabla/árbol, orden por nombre/actividad/bloqueos con datos válidos. Al entrar a un proyecto elegible en live, cargar encabezado instantáneo y colecciones bajo demanda visibles en sus pestañas; carga explícita si coste alto. Offline mostrar acción no disponible y guía de conexión. Destacados = favoritos/recientes o criterio transparente.

**Aceptación:** seleccionar BEX con padre Manhattan mantiene ruta y contexto; ocultar padre no oculta coincidencia filtrada; cero llamadas en offline; error de scope muestra retry dentro de panel. Los proyectos genéricos tienen las mismas pestañas y funcionalidades que ARQUX si la fuente las soporta.

### F16 · Vista de ciclo informa estados pero no ayuda a cerrar · R+D/P1

CYCLE-18 lista blueprints y tareas; manifest/gates/sello no suministrados. La secuencia ordinal es correcta, pero un número de ciclo coloreado no responde qué falta para concluir. Acciones de un ciclo conducen a inventarios globales (F04). La comprobación `inconsistentCycle(c)` usa `S.tasks` sin scope, riesgo de atribuir inconsistencia a otro ciclo homónimo.

**Diseño:** portada de ciclo con objetivo/manifest, estado, fases Definir–Implementar–Verificar cuando su significado sea respaldado por contrato; tabla de condiciones de cierre con evidencia o «no consultada»; trabajo agrupado por blueprint y tareas sin contrato explícito; sellos y divergencias. Pista de ciclo visual compacta con ID, tooltip y estado textual. Si el backend no entrega gates, añadir una lectura gobernada o dejar claramente ausente. No inferir DIV del número de tareas.

**Aceptación:** un ciclo cerrado con tarea abierta documentada muestra el problema y la tarea exacta, no una conclusión de cierre inválido automática; dos proyectos con CYCLE-02 no comparten inconsistencias. Un clic en pendientes abre el filtro de ese ciclo.

### F17 · Tareas: falta contexto de ejecución, enlace y evidencia · R+D/P1

La vista contiene datos básicos, advertencia de que objetivo, procedimiento y criterios no están en snapshot; `task.read` vivo se presenta mediante `facts(d)`, lo que convierte estructuras complejas en strings, no una lectura humana. No hay navegación a blueprint ni a evidencias documentadas. El ID ocupa la cabecera y el objetivo queda ausente.

**Diseño:** título humano cuando existe y ID compuesto pequeño; bloques Objetivo / Procedimiento / Criterios / Estado / Evidencia / Sesión / Responsables. Renderizar pasos ordenados, checklist no editable, tablas y vínculos canónicos. Si una tarea no tiene vínculo a BLP, distinguir «sin vínculo declarado» y «no consultado». Carga al entrar si se necesita; la vista rápida debe contener la síntesis.

**Aceptación:** desde búsqueda T-002 identificar proyecto/ciclo/objetivo antes de abrir; una lectura de tarea con arrays y objetos se presenta estructurada, sin `[object Object]`. Cada criterio y evidencia clicable conserva alcance; ausencia no se inventa.

### F18 · Blueprint: contrato incompleto, flags no son verificaciones · R+C/P1

La pestaña Contenido muestra flags `has_*` como ✓ o ✗. El código interpreta un string que comienza por `true` como positivo; los campos describen presencia/estructura, no verificación de AC. El cuerpo §N no se sirve y lo reconoce la UI. `blpDetail` offline se liga a un ID/ciclo y una excepción CYCLE-18; no debería cruzar scope. No hay lista real de riesgos, criterios, tareas asociadas ni evidencia.

**Diseño:** ficha contractual con pestañas específicas «Resumen / Contrato / Trabajo / Verificación / Historial»; identidad y riesgo junto al estado; contrato legible con índice de secciones. Separar estructura del contrato (sección existe), estado del AC (declarado/verificado/fallido/desconocido) y calidad de evidencia. Si `blueprint.read` no expone cuerpo, usar un handler aprobado que entregue HCORTEX/Markdown o proponer extensión read-only; nunca leer archivos arbitrariamente ni extraer por rutas inferidas.

**Aceptación:** `has_acceptance_criteria=true` no incrementa AC verificados; un criterio sin evidencia se distingue. Contratos homónimos entre proyectos no reutilizan detalle. Contenido fallido no se sustituye por texto fabricado.

### F19 · Contexto relacional es un índice, no un grafo de investigación · R+D/P1

`relations()` dibuja dos segmentos horizontales fijos y tres columnas: contenedores, entidad, contenido/accesos. No es un grafo de relaciones tipadas; el texto lo reconoce. En entidades con muchos hijos puede ser muy largo. La v0.3 proponía exploración visual como herramienta principal, no como requisito de usar un mapa en todos los casos.

**Diseño:** grafo focal solo donde aporta valor. Aristas con tipo y dirección (`contiene`, `contrato de`, `verifica`, `evidencia de`, `asignación declarada`, `aprendizaje derivado`) solo cuando provienen de fuente. Diferenciar accesos de relaciones semánticas. Profundidad 1 inicial, expandir vecinos, filtros por tipo, agrupar nodos, hover/selección con detalle, regresar a foco anterior. Cuando no hay relación verificable, lista explícita es mejor que una línea decorativa. No inferir vínculos por coincidencia de título/ID simple.

**Aceptación:** seleccionar evidencia → criterio → blueprint → tarea, si vínculos existen, y volver al nodo anterior conservando selección. Escala de 30/100/300 nodos mediante agregación, sin desbordar viewport; alternativa textual equivalente. Si no hay aristas, estado vacío honesto y opciones de consulta.

### F20 · Vista rápida y pestañas no conservan toda la investigación · R+C+D/P1

El inspector muestra claves escalares, ruta y registro JSON; no ofrece lectura contextual de causa, objetivo o evidencia; al abrir entidad cambia vista. Las pestañas se llaman `BLP-015` o `T-002` sin proyecto/ciclo visible; dos pestañas homónimas son indistinguibles. Comparador es global (`UI.compare`) y no por pestaña; al cambiarlo se pierde la comparación de otra pestaña. Inspector global se cierra al cambiar pestaña.

**Diseño:** tabs con icono tipo, nombre y contexto corto (tooltip completo); reutilizar una pestaña existente si misma entidad y vista, opción explícita de duplicar; cada pestaña conserva scope, filtros, orden, scroll, vista, inspección y comparación. Vista rápida abre una ficha resumida, permite siguiente/anterior en colección y «Abrir en pestaña», sin desplazar inesperadamente la selección. Pin/resize solo si aporta. En móvil, drawer con botón volver y foco restaurado.

**Aceptación:** abrir dos tareas T-002, comparadores diferentes en tabs separadas, inspector, volver sin perder estado. Cerrar tab no destruye otras. Limitar tabs con scroll horizontal interno y accesibilidad.

### F21 · Navegador de incidencias no completa el recorrido · R+C+D/P1

Además de scope y error (F06/F08), no hay filtros visibles de severidad/estado ni drill-down de relación con tarea/artefacto; el contenido solo se muestra al final de la lista. En `data-issue` el botón no registra entidad navegable independiente; `selIssue` queda en la vista, sin enlace compartible específico. Una severidad `high` aparece sin traducción.

**Diseño:** tabla de incidencias con proyecto, severidad, estado, fecha, descripción y entidad relacionada; filtros y búsqueda; lectura en inspector o pestaña; link a evidencia y contrato si el servidor lo entrega. Cuerpo con jerarquía Markdown, copiar referencia, fuente por registro. Separar «abierta», «verificada», «desconocida» de severidad. No confundir 0 abiertas con 0 históricas.

**Aceptación:** filtrar open/high, abrir I-TEST, leer el cuerpo, navegar a entidad y regresar a la fila; error de cuerpo no borra la lista. Deep link restaura la misma incidencia con sesión válida.

### F22 · Conocimiento: listado de lecciones sin aplicación humana · R+C+D/P1

`lessonsPanel()` es fijo ARQUX y muestra nombre, tipo y primeros 140 caracteres de causa; no hay botón para leer la lección completa. Con respuesta controlada, `LNG-TEST` aparece, «Contenido de la lección» no. Skills tienen contenido genérico por path; loop no tiene rama de carga de artefacto, políticas efectivas sin detalle. El módulo no permite saber qué se aprendió, de dónde y cuándo puede aplicarse.

**Diseño:** navegación por scope workspace/proyecto, tipo Lecciones / Skills / Loops / Políticas. Lección completa con situación, causa, recomendación, estado de revisión, origen y alcance si existen. Filtro por tema/tipo/fecha, búsqueda de texto, navegación a fuente, distinguir propuesta de criterio vigente. Skills/loops con contrato, parámetros y referencias. Políticas y reglas con jerarquía explícita; no inferir vigencia solo por existencia de archivo.

**Aceptación:** encontrar una lección por término dentro de su contenido, abrirla, leer completa, navegar a evidencia si registrada y regresar. Ausencia de revisión se etiqueta, no se presenta como incorporación automática. Leer skill y loop por handler verificado.

### F23 · Agentes: identidad y actividad siguen desconectadas · R+C+D/P1

Identidades y sesiones aparecen en una tabla; las lecturas adicionales de timelog se limitan a ARQUX y extraen IDs por regex `SES\d+`. Solo se visualizan hasta ocho bloques; no se distingue actividad registrada reciente, sesiones y agentes activos individuales. El tiempo de sesión abierta se explica correctamente y debe preservarse. Falta navegar desde identidad a sesiones relacionadas y trabajo respaldado por fuente.

**Diseño:** dos perspectivas «Identidades y contratos» / «Sesiones y actividad». Filtros proyecto, identidad, estado, intervalo. Identidad: contrato, rol, binding vigente, historial verificable; sesión: ventana, bloques registrados, duración calculable solo con definición aprobada, actividad y trazas. En un evento con actor anonymous indicar «Sin atribución registrada». No vincular sesión por similitud de nombre. Sesión compuesta por proyecto+ref si puede colisionar.

**Aceptación:** desde Alfred abrir sus sesiones verificadas de un proyecto, ver qué eventos están efectivamente atribuidos y qué no. SES024 open con total null se mantiene como ventana abierta, no horas trabajadas; distinguir listados sin datos de error. No sumar agentes activos de distintos proyectos como personas únicas.

### F24 · Búsqueda no se siente como buscador universal · R+C+D/P1

Busca en `id+name+sub`, corta 35 resultados, y corpus únicamente ARQUX; no hay facetas ni navegación con flechas (ArrowDown mantiene el input); tipo visible usa nombres internos como `check`/`alert`. Enter abre el primer botón sin selección explícita. Las coincidencias de entidad y referencias de corpus/deriva se mezclan; con IDs repetidos requiere leer manualmente contexto. La fuente `cortex_corpus_query` solo añade rutas, no fragmento coincidente.

**Diseño:** paleta Ctrl+K con grupos «Entidades / Documentos / Lecciones / Evidencias / Acciones de navegación», scope seleccionable workspace/proyecto/ciclo, resultados jerarquizados por coincidencia exacta, título, contexto y texto; snippet si devuelto por handler. Flechas, Enter sobre selección, Esc, botón abrir nueva pestaña, estado parcial y total cuando existe. No indicar «buscar todo» si solo busca parte: especificar alcance y ampliar bajo demanda. Guardar consultas recientes solo si política local lo autoriza, sin tokens ni contenido sensible.

**Aceptación:** buscar T-002 y elegir inequívocamente CYCLE-07 con teclado; buscar texto presente solo en contrato, elegir proyecto, ver resultado y volver a consulta anterior. Sin coincidencias de entidad no implica sin coincidencias de corpus. F09 obligatorio.

### F25 · Comparador no convierte diferencias en investigaciones · R+D/P1

Permite selección duplicada y muestra barras absolutas, útil pero insuficiente para decisiones. No separa estado/cobertura de magnitud, ni ofrece drill-down a los miembros de la barra. No debe transformarse en ranking de productividad.

**Diseño:** selector de proyectos con búsqueda y exclusión de duplicados (o función explícita «Comparar revisiones del mismo proyecto» futura). Comparar por categorías: estructura, ejecución, calidad, evidencia, aprendizaje. Mostrar valores, diferencia absoluta solo comparable, distribuciones con denominador y alcance; si faltan datos, «No comparable». Permitir navegar al detalle filtrado y regresar al comparador. Guardar selección por pestaña. No inventar tendencias ni derivar productividad de BLPs/eventos.

**Aceptación:** elegir Manhattan y ARQUX, click en bloqueos Manhattan abre Manhattan/blocked, volver conserva ambos. Con fecha/semántica no comparable, mostrar motivo, no barra cero. Selección duplicada evita comparación accidental.

### F26 · Trazabilidad es una lista, no una reconstrucción de decisiones · C+D/P1

`eventsList` respeta orden de fuente y no inventa fechas; es correcto. Pero la vista se limita a eventos incluidos ARQUX y no enlaza efectivamente al detalle `evidence.read`, fuente, actor/sesión, criterio, hash o artefacto. Una timeline sin timestamp no es historia cronológica. El portal debería permitir seguir evidencia desde su contexto, no solo leer IDs.

**Diseño:** visor de trazas con scope, facetas tipo/actor/artefacto/tiempo, orden por timestamp si disponible; si no existe, «orden de registro». Inspeccionar evento con fuente original, timestamp/actor explícitamente desconocidos, integridad/verificación si handler la devuelve. Navegación bidireccional entre evidencia y criterio/BLP/tarea mediante relaciones válidas. Si no hay referencia, dejar «vínculo no registrado». Actividad reciente global solo cuando existe fuente temporal comparable, paginada y bajo demanda.

**Aceptación:** buscar un evento de blueprint por referencia compuesta, abrir registro y evidencia, volver al criterio. No atribuir anonymous; no representar fechas artificiales. Si el handler no entrega timestamp, control de fechas se deshabilita con explicación.

### F27 · Gobierno y Fuentes deben guiar reconciliación, no repetir cifras · C+D/P1

La separación de señales de deriva y salud es acertada. Sin embargo, el inventario compara cantidades heterogéneas y solo presenta señales textuales. El usuario no puede identificar qué proyectos concretos están en registro pero no existen, o qué valores difieren por revisión. Algunos controles son métricas agregadas y otros registros detallados con cobertura parcial (7/9 vs 6 controles detallados en snapshot). No puede suponerse que equivalen.

**Diseño:** un espacio de gobierno con subsecciones «Salud técnica», «Confianza de información», «Reglas y permisos», «Capacidades». Reconciliación por conjunto (registrado, presente, ambos, ausente, anidado, desconocido); diferencias de campos fuente A/B con timestamps, evidencia, ámbito y acción sugerida de diagnóstico. Cada señal tiene estado y tipo, no severidad inventada. Mostrar cobertura de controles y resultado real sin forzar equivalencia. Catálogo de capacidades y roles a demanda, basado en allowlist/handler.list real, no número fijo.

**Aceptación:** seleccionar señal D-01 → ver miembros exactos disponibles y qué miembros no se suministraron; seleccionar inconsistencia de foco → comparar handler vs brain. La UI no resuelve por sí sola ni modifica CORTEX. Mostrar quién puede inspeccionar y por qué una capacidad no está disponible.

### F28 · Puente al canal gobernado insuficiente y potencialmente ambiguo · C+D/P1

El botón «MCP» no expresa si copia una lectura, genera un comando, ejecuta o delega. `mcpCmd()` genera strings fijos, algunas llamadas no identifican entidad inequívoca (F05). `fallbackCopy()` puede fallar sin informarlo y el toast de éxito se muestra igualmente. El usuario no debería conocer CLI para comprender una recomendación.

**Diseño:** acción «Preparar consulta / Copiar contexto para agente», vista previa: objetivo, entidad exacta, fuente/revisión, datos faltantes, tipo de actuación permitida, comando o payload validado si existe. Diferenciar claramente «copiar lectura» de «solicitar revisión externa». Confirmar copia real y ofrecer texto seleccionable si clipboard falla. Para acciones mutantes, solo preparar solicitud informativa, nunca ejecutar ni copiar órdenes engañosas como si fueran autorizadas. No afirmar que un comando funciona sin verificar esquema y CLI actuales.

**Aceptación:** copiar contexto de BLP bloqueado, recibir texto preciso para agente y sin secretos; prueba con portapapeles bloqueado muestra error/alternativa. En una tarea ambigua no se genera comando hasta resolver identidad.

## 6. Hallazgos transversales: ergonomía, accesibilidad, consistencia

### F29 · Historial del navegador, retorno y estado de sesión · C+D/P1

`render()` utiliza `history.replaceState` para todos los cambios. No hay `pushState` ni listener `popstate`; la UI mantiene un historial interno por pestaña, útil, pero el botón Atrás nativo del navegador no está integrado. Favoritos, filtros y tabs viven en memoria; al reconstruir página se pierden, como indica la propia ayuda. `refreshLive()` sustituye entradas perdidas por Inicio y resetea `UI.dismissed` y `UI.openBlocks`. El ancestro se busca después de reconstruir `E`, por lo que se pierde la jerarquía previa de objetos desaparecidos.

**Cambio:** contrato de rutas navegables `workspace/proyecto/ciclo/entidad/vista` mediante ID estable y query de estado no sensible; historial de navegador para transiciones semánticas, replace solo para cambios menores; back/forward sincronizados con pestaña activa. Persistencia de preferencias, favoritos y sesión de navegación **solo previa aprobación de privacidad y almacenamiento**: almacenar únicamente IDs/estado UI/tema, nunca datos, tokens o texto de artefactos; namespace workspace y versión, expiración, opción de borrar. Si C1B prohíbe storage, restauración explícita desde mecanismo autorizado o memoria de sesión, sin prometer persistencia. Entidad eliminada: mostrar tombstone con causa y ascendente previamente guardado, no redirigir silenciosamente.

**Aceptación:** navegación profunda, Atrás/Adelante del navegador en entorno local real, recarga y retorno al mismo contexto o reautenticación explícita. Simular entidad removida y preservar ruta/explicación. No eliminar favoritos por fallo transitorio de datos.

### F30 · Foco y orientación por teclado · R+C/P1

Al pulsar Proyectos, `document.activeElement` termina en BODY (reproducido), porque `render()` reconstruye nav y contenido completos con innerHTML. No hay enlace de salto en `workbench.html`, las tabs no implementan semántica tablist/selected, los estados de vista/menú no tienen `aria-current` o `aria-expanded` adecuados. `navItem` marca todas las entradas ancestro como activas; en BLP se ven Inicio, Proyectos y ARQUX con fondo activo. No distingue contexto y ubicación actual. La paleta captura Tab de forma básica, pero no tiene navegación de resultados con flechas. El inspector no devuelve foco al disparador al cerrar.

**Cambio:** tras navegación intencional enfocar encabezado principal o región con anuncio, tras filtrado conservar input/caret, tras actualización conservar control activo por clave estable. `aria-current=page` solo en entrada actual, ancestros con estilo contextual distinto. Usar patrones de navegación/pestañas ARIA adecuados, focus visible, nombre accesible para controles de icono, estado expandido; skip link «Ir al contenido». Dialog con focus trap y retorno correcto; usar inert en fondo si modal. Inspector complementario no modal en desktop, modal/drawer en móvil. Evitar reconstrucciones globales para cambios locales.

**Aceptación:** recorrer WF-01 a WF-06 sin ratón; ninguna pérdida de foco, focus visible/no oculto; lectores de pantalla anuncian scope, selección, estado, errores. WCAG 2.2 AA como objetivo, no certificado por este informe. Probar NVDA/Firefox o equivalente real, 200% zoom, contraste claro/oscuro y `prefers-reduced-motion`.

### F31 · Terminología y jerarquía de lectura · R+D/P1

Mezcla español e inglés: BLP blocked, Issues, Pass/Warn, complete, check, scope, quality gates, stale; algunas son palabras del protocolo que conviene conservar, pero no deben sustituir su sentido humano. Títulos como «Entidad de trabajo» son genéricos; «Ciclo / sesión» mezcla tipos; notas pequeñas repiten fuente antes de explicar propósito. `ARQUX` repetido en etiqueta y título de una alerta. Capturas 01, 06, 10.

**Cambio:** diccionario semántico central. «Blueprint (contrato de trabajo)» en primera mención, luego Blueprint/BLP; «Incidencias», «Controles correctos / advertencias / fallos», «Lectura desactualizada», «Ámbito»; nombres originales de estados/handler disponibles en fuente. `—` siempre con explicación contextual (no consultado, no reportado, no aplica, acceso denegado). Título: objetivo/nombre de entidad, ID como metadata. En cada vista distinguir hechos, conclusión verificable y siguiente paso. Redactar mensajes de error en lenguaje humano con acción.

**Aceptación:** prueba con operador que conoce ArqUX y otro que no: ambos pueden distinguir bloqueo, gate HUMAN, incidencia y advertencia. No es necesario memorizar claves técnicas para investigar. Glosario integrado bajo demanda, no tutorial obligatorio.

### F32 · Controles activos que no aportan acción · C+D/P1

Hay botones de contenido para entidades sin handler de contenido implementado (p.ej. proyecto/ciclo/loop/evento según `loadArtifact()`), tarjetas que enlazan a la propia vista, y controles offline que intentan consultar. Esto da falsa sensación de capacidad. Un operador debe anticipar qué ocurrirá al pulsar.

**Cambio:** catálogo de capacidades por tipo de entidad + fase + permisos + disponibilidad. Mostrar pestañas específicas cuando existen; en ausencia, enlace de «Qué información falta» o texto, no botón de navegación ficticio. Distinguir «no se ha cargado» de «función no implementada» y «no autorizado». Cada botón tiene acción comprobable, feedback y recuperación.

**Aceptación:** inventario de todos los controles V5; para cada uno verificar destino, estado y error. Prohibido usar `data-go` a sí mismo como acción aparente. Offline no genera llamadas a API no disponible.

### F33 · Densidad y accesibilidad de tamaños/responsive · R+D/P1

La interfaz se adapta al ancho global observado; no se detectó scroll horizontal de documento. No obstante, la barra superior, tabs, breadcrumbs, iconos de 32px y etiquetas pequeñas pueden ser difíciles con tareas largas. A 390px el banner ocupa 75px y el primer bloque de interés aparece tras cinco métricas. El diseño de tablas en móvil requiere evaluar scroll local y foco no oculto; no basta medir ancho de documento. Dark mode es atractivo, pero no he medido contraste WCAG en todas las combinaciones V5.

**Cambio:** desktop con sidebar colapsable (mantener iconos/labels por tooltip accesible), banda KPI adaptativa, jerarquía tipográfica de cuerpo 14–16px orientativa, auxiliares no inferiores a 12px salvo casos justificados; suficiente interlineado. Touch targets 44px preferidos para controles frecuentes; WCAG 2.5.8 AA mínimo 24 CSS px o excepciones aplicables. En móvil, tarjetas de colección legibles sin tabla horizontal obligatoria; barras sticky solo si no ocultan foco. Inspector responsive, tabs con desplazamiento local, breadcrumb elíptico con popover que conserva ruta completa. Tema oscuro y contraste validar con datos reales y estados, no exclusivamente tokens.

**Aceptación:** 320/390/768/1024/1440, zoom 200%, textos largos, 10 tabs, nombre de proyecto extenso, inspector abierto y diálogo. Sin desborde global, acciones alcanzables con teclado/táctil, foco visible y selección legible. No exigir igualdad visual pixel a pixel en móvil.

### F34 · Rendimiento y estabilidad ante refresco/colecciones extensas · C+D/P1

`render()` vuelve a construir paneles completos; filtros recrean DOM por cada carácter, consultas de corpus por cada input, refresco automático global reconstruye entidades y vistas; `collection()` renderiza todas las filas disponibles sin paginación. El fixture actual solo incluye 9 BLPs, no 215 individuales; no se ha probado escalabilidad humana real. `ART_CACHE` no evita necesariamente consultas duplicadas en progreso: almacena null, y `if(!ART_CACHE[key])` vuelve a llamar en cada render; `DRILLING` es un único valor global, no estado por proyecto.

**Cambio:** actualizaciones parciales por recurso; paginación 25/50/100 o virtualización cuando datos reales lo justifiquen; resultados deterministas, orden estable, navegación preservada. Deduplicar peticiones concurrentes por key, abortar solicitudes obsoletas, limitar concurrencia de scopes. Refresco no bloqueante, manual y automático configurable, no forzar render global ni reset de apertura. Suspender polling de trabajo no visible cuando proceda; no cargar 23 proyectos completos al entrar. Medir consumo incremental y latencias con 21/39 proyectos y 215 BLP/645+ eventos (cifras como escenarios de carga, no equivalentes a un inventario actual).

**Aceptación:** tests de estrés con 5000 filas simuladas etiquetadas, 2500 eventos, 50 scopes y 10 pestañas; scroll/filtros conservados; no llamadas repetidas en una consulta en curso; no incremento ilimitado de memoria; documentar hardware, P50/P95, tamaño DOM y red. Objetivos en §10.

### F35 · Renderer de documentos y salida segura · C/P1

`vendor/md.mjs` implementa parser mínimo. `closeBlocks()` agrega una etiqueta de lista vacía en lugar de cerrar la lista existente; la estructura HTML puede quedar incorrecta al cambiar de bloque. El filtro URL es blacklist de esquemas, no política explícita de destinos; los links documentales podrían llevar fuera del portal, lo que merece revisión conforme a autonomía local. No he demostrado un exploit ni una fuga; es un hallazgo de robustez/seguridad a comprobar. A la vez `facts()` aplana estructuras sin formatear.

**Cambio:** corregir semántica de Markdown y probar headings, listas anidadas/mixtas, tablas con encabezados, código, contenido multilinea, entidades HTML, enlaces y casos de escape. Usar renderer pequeño auditado o subset estricto, sanitización por allowlist; links de artefacto internos mediante resolución gobernada, externos identificados y sujetos a política, nunca ejecutar esquemas arbitrarios. CSP y servidor permanecen endurecidos. Un documento largo tiene índice, búsqueda dentro, copia y vista original; contenido técnico no se interpreta como instrucción ejecutable.

**Aceptación:** fixture HTML/Markdown adverso no ejecuta scripts, no crea enlaces prohibidos, conserva listas y código, tiene headings ordenados y tablas accesibles; lectura original sigue disponible. Auditar seguridad con backend real, sin relajar CSP para producción.

## 7. Mejoras P2: excelencia visual y analítica sin saturación

### F36 · Actividad temporal y análisis de cambios · D/P2

No hay una verdadera vista «desde mi última revisión». El snapshot actual no contiene series completas y una secuencia de ciclos no equivale a evolución temporal. Construir vista de cambios con origen y timestamps, comparar dos lecturas explícitas y mostrar diferencias verificables. Preservar lectura congelada como evidencia, no como estado actual. Si se admite persistencia de revisiones, requerir política aprobada de retención y almacenamiento, sin datos sensibles innecesarios. Aceptación: seleccionar intervalo, ver eventos con fecha disponible, mostrar desconocidos separados; comparar cambios de BLP sin inventar velocidad o productividad.

### F37 · Exportación, copia de evidencia y compartición de contexto · D/P2

Ofrecer copiar ID compuesto, referencia y fuente; export CSV/JSON de la colección filtrada y reporte de diagnóstico, únicamente cuando permisos y política permitan. Incluir fecha, scope, filtros, cobertura y advertencia si datos parciales. No exportar tokens, credenciales o paths sensibles sin decisión explícita. Un enlace local no es una URL pública compartible. Aceptación: exportar 3 filas filtradas no exporta todas; indicar origen/alcance en metadatos; revisar formato y accesibilidad.

## 8. Diseño objetivo transversal (directrices para el implementador)

### 8.1 Shell de trabajo propuesto: conservar V5 y elevarla

```text
┌─────────────────────────────────────────────────────────────────────────┐
│ ArqUX   ← →  Workspace / Manhattan / CYCLE-01   Buscar ⌘K   Local · ✓ │
├──────────────┬──────────────────────────────────────────────────────────┤
│ Inicio       │ Manhattan   │ CYCLE-01 / T-002 │ +                     │
│ Mi atención  ├──────────────────────────────────────────────────────────┤
│ Proyectos    │ Manhattan / CYCLE-01                                      │
│              │ Objetivo del ciclo       Estado / última lectura          │
│ Recientes    │ Resumen  Trabajo  Verificación  Relaciones  Historial     │
│ Favoritos    ├────────────────────────────────────────┬─────────────────┤
│              │ Qué falta / qué cambió / qué verificar │ Vista rápida    │
│ Agentes      │                                        │ (bajo demanda) │
│ Conocimiento │ Colección filtrada / diagrama pertinente│                 │
│ Trazabilidad │                                        │ Fuente y datos  │
│ Gobierno     │                                        │ de la selección │
└──────────────┴────────────────────────────────────────┴─────────────────┘
```

- Menú lateral como atajo estable; no compite con la ubicación del objeto. Estado actual único y ancestros secundarios. Favoritos y recientes reales, no primeros tres proyectos. Sidebar colapsable en escritorio, drawer en móvil.
- Cabecera única de contexto: navegación, búsqueda, conexión y acción de actualización; evitar repetir «Subir» en tres lugares. Mostrar alertas de origen degradado globalmente y por recurso. Pestañas de trabajo distintas de pestañas de perspectiva (estilo y semántica).
- Encabezado por entidad: nombre humano, ID exacto, estado, ámbito y último dato; una acción principal contextual. Secundarias en menú de acciones. No hay botones ornamentales.
- Vista rápida opcional para inspección superficial; vista completa para contrato/investigación. Evitar abrir automáticamente un panel que reduzca espacio de lectura sin intención del usuario.
- Preferir un flujo, tabla, timeline o grafo según la pregunta. Cada visualización debe ser navegable o descriptiva de forma inequívoca. No imponer grafo universal ni volver a un catálogo CRUD.

### 8.2 Inicio objetivo a 1440×900

```text
Tu espacio de trabajo                  Lectura: hoy 18:10 · Solo lectura
┌───────────────────────────────────────────┬────────────────────────────┐
│ Qué requiere tu atención                  │ Confianza de información   │
│ HUMAN: desconocido / N confirmado         │ N controles / M leídos     │
│ Bloqueo: [Proyecto/Ciclo/BLP] [Investigar]  │ Deriva: [ver diferencias]  │
│ Incidencia: [Proyecto/ID] [Abrir]          │ Lecturas parciales: detalle│
└───────────────────────────────────────────┴────────────────────────────┘
[Proyectos] [Ciclos abiertos conocidos] [BLP bloqueados] [Identidades]
┌───────────────────────────────────────────┬────────────────────────────┐
│ Proyectos relevantes                      │ Actividad registrada       │
│ Nombre / estado / foco / siguiente lectura│ Fecha real / evento / actor│
│ [Ver portafolio]                          │ o No disponible            │
└───────────────────────────────────────────┴────────────────────────────┘
```

Los números del wireframe son placeholders, no métricas nuevas. Los casos de prioridad se basan en registros de fuente. Un contador agregado abre la colección y filtro correspondiente; las tarjetas no crean un flujo paralelo. En móvil ordenar atención → conexión/confianza → proyectos → indicadores secundarios; no encoger tablas hasta hacerlas ilegibles.

### 8.3 Modelo de estado mínimo sugerido (no contrato existente)

```ts
// Diseño propuesto para adaptar al contrato real del núcleo.
type Scope = { workspaceId: string; projectId?: string; cycleId?: string };
type EntityRef = { scope: Scope; kind: string; id: string; canonicalPath?: string };
type ReadState = 'idle'|'loading'|'success'|'empty'|'stale'|'forbidden'|'unauthenticated'|'error';
type Resource<T> = {
  scope: Scope; state: ReadState; data?: T; handler: string;
  requestedAt?: string; fetchedAt?: string; sourceRevision?: string;
  error?: { code: string; message: string; retryable: boolean };
  reportedTotal?: number | null; loadedCount?: number;
};
type Metric = {
  label: string; value: number|null; scope: Scope; definition: string;
  coverage?: { known: number; eligible: number|null }; source: string;
  fetchedAt?: string; reconciled: boolean|null;
  drill?: { kind: string; scope: Scope; filters: Record<string,string> };
};
```

Reglas: `null` no se convierte a 0; cero reportado exige lectura exitosa; `canonicalPath` se recibe de fuente autorizada, no de concatenaciones de etiquetas. Un scope explícito es obligatorio incluso si el proyecto es ARQUX. Un dato queda unido a su recurso, no al timestamp general de la pantalla. El modelo no crea una fuente de verdad paralela, solo una proyección local de lectura. El servidor sigue aplicando permisos/allowlist. Validar contrato de `readDrill` con arrays, scope esperado, claves compuestas únicas, relaciones y revisión; actualmente solo comprueba `live:true` y envelope antes de devolver `payload.data` (model.mjs:65). Debe validar también endpoints de artefactos, no solo snapshot global. Rechazar scope distinto sin mezclar registros.

### 8.4 Gramática visual y microinteracciones

- Verde = resultado positivo verificado; rojo = bloqueo/fallo documentado; ámbar = advertencia o lectura degradada; gris = no conocido/no disponible. No usar el mismo color como única señal; icono, texto y semántica accesible.
- Métrica: valor destacado + nombre humano + ámbito breve. Al hover/focus y en fuente: definición, fecha, denominador, cobertura, handler. Sin dato: «— No consultado». En un 0 reportado, «0 · 18/18 proyectos leídos» cuando se conozca.
- Barra de estados: segmentos seleccionables con leyenda y total verificable; incoherencia explícita. Si valores son incompatibles con total, tabla de discrepancias o barra «sobre estados contabilizados» con rótulo inmediato. No porcentaje ambiguo.
- Estado de carga: skeleton localizado (sin bloquear todo); después error específico y retry. Reservar la geometría del panel para que no salte durante refresh. No ocultar errores al navegar; dejar estado del recurso.
- Controles: texto y icono para acciones principales; icono solo para convenios claros (cerrar, volver, búsqueda), nombre accesible y tooltip. Evitar iconos de flecha iguales para vista rápida, navegación y enlace externo; usar «Vista rápida» / «Abrir» / «Abrir en pestaña» con distinción.
- Navegación contextual: un clic abre, vista rápida es acción diferenciada, Ctrl/⌘+clic abre pestaña (si se preserva semántica y foco), menú contextual opcional, Enter equivalente. No depender de gestos ocultos.
- Tiempo: formato legible local más timestamp absoluto en detalle; timezone visible donde importa. Fecha de última consulta por recurso. No mostrar tiempo de sesión como productividad.

## 9. Plan de ejecución y matriz de cobertura

No alterar el servidor ni ampliar permisos de escritura para resolver ergonomía. Organizar la evolución en unidades de trabajo gobernadas: blueprint con contrato, tareas, criterios y evidencia. Cada entrega debe conservar la funcionalidad previa y las fuentes. Registrar decisiones abiertas antes de mutar especificaciones. No aprobar por captura bonita.

| Lote | Alcance | Hallazgos | Entrega verificable | Dependencia |
|---|---|---|---|---|
| A · Identidad y ámbito | Modelo scoped, consultas, IDs compuestos, navegación KPI, agregados | F02–F07, F11 | Fixture multi-proyecto con IDs colisionados y pruebas de no contaminación | Validar schemas y rutas reales |
| B · Confianza de lectura | Estados de recursos, cachés, carreras, autenticación, retry | F08–F12, F34–35 | Pruebas de error, actualización y recuperación; fuente por recurso | A; revisión de seguridad para sesión |
| C · Atención e Inicio | Priorizar, ocultar sin mutar, resumen honesto | F01, F13–F14, F31 | Vista inicial responsive, bandeja global y filtros | A, B |
| D · Portafolio y ejecución | Proyecto genérico, ciclo, blueprint, tarea | F15–F18, F32 | Recorridos scope completo, visor y criterios | A, B |
| E · Investigación | Incidencias, conocimiento, identidades, sesiones, evidencia, gobierno | F21–F23, F26–F27 | Lecturas reales según handlers; visor, filtros, provenance | A, B, D |
| F · Navegación superior | Relacional, tabs, búsqueda, comparador, puente al agente, accesibilidad | F19–F20, F24–F25, F28–F30, F33 | Workflow humano sin pérdida de contexto; teclado y lectores | A–E (algunas tareas paralelizables) |
| G · Excelencia analítica | Actividad temporal, export y mejoras de escala | F36–F37 | Datos comparables, paginación, export con política | A–F |

### 9.1 Prioridades de implementación por pantalla

| Pantalla | Acción primaria | Información mínima | Visualización natural |
|---|---|---|---|
| Inicio | Investigar atención / retomar | HUMAN, bloqueos, cambios, salud, alcance | Bandeja + KPI compactos |
| Proyectos | Abrir proyecto | Presencia/registro, estado, ciclo, cobertura | Árbol/tabla con filtros |
| Proyecto | Investigar ciclo/pendiente | Identidad, foco, ciclos, BLPs, tareas, conocimiento | Panel resumen + pista de ciclos |
| Ciclo | Entender qué falta | Manifest, condiciones de cierre, trabajo, sello | Flujo de cierre / checklist / tabla |
| Blueprint | Revisar contrato | Objetivo, estado, riesgos, ACs, tareas, autoridad | Documento + checklist / relaciones |
| Tarea | Entender y comprobar ejecución | Objetivo, procedimiento, criterio, evidencia | Ficha de trabajo / pasos |
| Mi intervención | Investigar / preparar contexto | Tipo, motivo, autoridad, scope, fuente | Bandeja agrupada |
| Incidencias | Abrir y verificar caso | Proyecto, severidad, estado, fuente, cuerpo | Tabla + inspector |
| Agentes | Leer identidad o sesión | Rol, contrato, actividad atribuida | Tabla + historial real |
| Conocimiento | Buscar y leer | Lección/skill/loop, alcance, origen, vigencia | Biblioteca facetada / visor |
| Trazabilidad | Seguir evidencia | Evento, actor, fecha, referencia, integridad | Timeline real o lista de orden de fuente |
| Gobierno/Fuentes | Investigar discrepancia | Controles, revisiones, cobertura, conjuntos | Comparación de fuentes / diagnóstico |
| Comparador | Investigar diferencia | Valores comparables, cobertura, scope | Barras y tablas drill-down |

## 10. Criterios de aceptación de la siguiente versión

Estas son condiciones **propuestas** de salida, no resultados medidos en esta auditoría. Cada AC debe asociarse a una prueba, captura, resultado y revisión del auditor. Prioridad P0: bloqueo de release aunque los tests históricos pasen.

| AC | Condición observable |
|---|---|
| A01 | Dos proyectos con IDs de ciclo, BLP y tarea idénticos nunca contaminan sus colecciones, fuentes, enlaces o comandos. |
| A02 | Proyecto/ciclo/tarea anidados usan ruta canónica y scope verificado; no inferir path del nombre. |
| A03 | Cada indicador abre exactamente la colección que lo sustenta; un indicador no accionable no aparenta ser botón. |
| A04 | Ocultar una alerta no modifica agregado de fuente, menú ni estado canónico; hay undo. |
| A05 | Agregados parciales muestran cobertura, denominador y desconocidos; no duplican hijos/padres sin prueba. |
| A06 | 401/403/404/503, timeout y payload inválido se distinguen de una respuesta vacía válida. |
| A07 | Incidencia fallida no queda en carga; retry recupera lectura; ninguna promesa rechazada sin gestionar. |
| A08 | Búsqueda solo presenta respuesta más reciente por scope y query; cerrar cancela actualización tardía. |
| A09 | Refresco revalida/invalida recursos visibles con timestamp individual; última lectura stale identificada. |
| A10 | Recarga y reconexión recuperan contexto de forma segura; no token persistente, no downgrade silencioso. |
| A11 | Task read exacto ante ID compuesto; comando de ciclo histórico no consulta ciclo actual. |
| A12 | Desglose de estados incompatible con total tiene diferencia explícita; no presenta progreso falso. |
| A13 | Inicio muestra primera prioridad y su alcance sin scroll en 1440×900 y 1024×768; móvil prioriza atención. |
| A14 | Gates HUMAN, bloqueo, incidencia, deriva y desconocido se distinguen sin inferencia de autoridad. |
| A15 | Proyecto distinto de ARQUX puede recorrerse hasta tarea/evidencia con mismas reglas si fuente permite. |
| A16 | Cierre de ciclo expone condiciones y evidencia; tarea abierta en ciclo cerrado señalada sin inferencia. |
| A17 | Contrato, criterios, procedimiento y riesgos se leen estructuradamente; flags de estructura no son AC verificados. |
| A18 | Entidades con detalle inexistente muestran motivo y vía de lectura/retry si autorizada. |
| A19 | Incidencias se consultan por proyecto, estado/severidad; cuerpo en inspector/pestaña con deep link. |
| A20 | Lecciones, skills y loops permiten lectura completa y vínculo de origen cuando existe. |
| A21 | Actor no registrado no se atribuye; sesión abierta total null no se convierte a horas trabajadas. |
| A22 | Relaciones verificadas son tipadas y navegables; accesos no se confunden con dependencias. |
| A23 | Dos pestañas T-002 distinguibles; cada pestaña restaura filtros, scroll, perspectiva, selección y comparador. |
| A24 | Atrás/Adelante nativos y de app coherentes en entorno real; recurso eliminado conserva explicación y ruta. |
| A25 | Búsqueda por teclado y scope; resultados agrupados con contexto, sin seleccionar arbitrariamente coincidencia ambigua. |
| A26 | Comparador conserva scope y permite drill-down a cada métrica; dato no comparable tiene motivo. |
| A27 | Preparar contexto no ejecuta; clipboard falla honestamente, payload validado y sin secretos. |
| A28 | Todos los flujos críticos completables solo con teclado; foco no se pierde ni queda oculto. |
| A29 | Menús y tabs anuncian estado accesible; iconos nombrados; lector de pantalla y contraste AA comprobados en V5. |
| A30 | 320–1440px, zoom 200%, textos largos e inspector: sin scroll horizontal global ni controles inaccesibles. |
| A31 | Markdown/JSON complejos legibles, estructura válida y contenido no ejecutable; política de enlaces verificada. |
| A32 | Las lecturas en curso se deduplican; error permite retry; caché limitada; pruebas con 5000 registros y 10 tabs. |
| A33 | Ningún endpoint mutante, sin daemon adicional, singleton real y aislamiento multi-harness verificados localmente. |
| A34 | Build V5 reproducible, suite unitaria y navegador actualizadas; no se eliminan aserciones para ocultar fallos. |
| A35 | Si actividad histórica/exports se implementan: timestamp, scope, cobertura, permisos y privacidad demostrables. |

### 10.1 Prueba humana de aceptación (no reemplazarla por automatización)

Reclutar un pequeño grupo inicial de 5–8 personas representativas (arquitecto/gobernador, ejecutor y auditor, incluyendo usuarios con menor familiaridad con ArqUX). Es una propuesta de prueba formativa, no un cálculo estadístico. No entregar manual antes de las tareas; utilizar snapshot sanitizado o entorno controlado, no permitir mutaciones. Solicitar que verbalicen su intención y que justifiquen con qué dato responderían. Evaluar por tareas completadas, no por satisfacción genérica.

| Tarea sin instrucción de interfaz | Resultado esperado | Error crítico |
|---|---|---|
| «¿Qué requiere tu criterio hoy?» | Distingue HUMAN confirmado/desconocido de bloqueos | Afirmar 0 decisiones por fallo de lectura |
| «Investiga por qué está bloqueado un BLP» | Abre contrato exacto, identifica causa conocida o falta y evidencia | Atribuye causa/autoridad no reportadas |
| «Encuentra T-002 de otro proyecto/ciclo» | Selecciona identidad correcta y objetivo | Abre otra entidad homónima |
| «Comprueba si un ciclo puede considerarse cerrado» | Contrasta condición, tarea y evidencia | Confunde estado de cierre con verificación |
| «Lee incidencia de Manhattan» | Scope y cuerpo correctos; recupera error | Consulta ARQUX o cree que no hay incidencias |
| «Compara proyectos y explica una diferencia» | Justifica definición, alcance, valor y cobertura | Infiere productividad a partir de conteos |
| «Busca lección y vuelve al BLP anterior» | Lee lección y restaura pestaña/selección | Pierde trabajo/contexto |
| «Actualiza mientras investigas» | Conserva contexto y detecta dato stale | Fuente antigua presentada como nueva |

Medir éxito sin ayuda, errores de ámbito, número de acciones, retornos innecesarios, tiempo hasta primera comprensión, tiempo total y recuperación. Objetivos iniciales sugeridos: 100% de tareas sin error de ámbito/atribución (cero tolerancia), ≥90% de éxito sin ayuda en recorridos críticos, ≥90% identifica primera prioridad y estado de lectura en ≤5 segundos, ≤3 interacciones para abrir prioridad o proyecto frecuente. Para las tareas complejas no imponer un máximo arbitrario de clics: medir tiempo, decisiones correctas y retorno al contexto. Con una muestra pequeña reportar resultados individuales y no afirmar significación estadística.

### 10.2 Presupuestos técnicos propuestos

En una estación de trabajo de referencia registrada por el agente local: UI local disponible sin red externa; primera vista tras datos disponibles P95 ≤1 s para fixture de referencia (separar latencia de API); respuesta visual a selección/plegado P95 ≤100 ms, interacción perceptible en ≤200 ms; búsqueda local P95 ≤100 ms en 5000 registros, consulta remota se mide por separado; listas y grafos con presupuestos de nodos/filas, sin tareas largas repetidas por render global. Registrar P50/P95, errores, heap, nodos DOM, peticiones, memoria incremental del servidor y del navegador. Ajustar objetivos con evidencia, no por declaración. No introducir dependencias de CDN ni procesos extra para cumplir métricas.

### 10.3 Pruebas automatizadas imprescindibles

- Unitarias de scope, normalización, nulos, cobertura, estados, identidad compuesta, comparación y filtros; property tests de IDs colisionados y anidados.
- Integración de contrato con servidor real read-only, envelopes y handlers autorizados: `/api/snapshot`, scoped snapshot, artefactos, issue, corpus, sesiones, conocimiento, evidencia. Probar claves ausentes, datos malformados, scope distinto, permisos y revisión. La allowlist exacta debe derivarse del servidor, no del documento que menciona 32/66 handlers en diferentes momentos.
- E2E con navegador y URL reales: solo controles visibles, sin inyectar botones artificiales; flujos WF-01–07, Atrás nativo, pestañas, reauth, refresh, múltiples ventanas, error/retry. La suite original `browser-v5.py` falla por aserción obsoleta de portada; actualizarla sin debilitar alcance. Probar integración del singleton, dueño termina, otra instancia elegible se recupera, sin duplicación de servidor.
- A11y automatizada + manual, contraste, reflow, lectores de pantalla, teclado, focus, zoom y tema oscuro. Las evidencias A11Y históricas C1-A no certifican V5.
- Regresión visual por resoluciones y estados (normal, vacío, loading, error, no autorizado, parcial, stale), con capturas actualizadas del build real. El harness adjunto sirve de punto de partida, no reemplaza pruebas de integración ni test humano.

## 11. Mandato de implementación

1. Registrar este informe como artefacto de diagnóstico, con hash del ZIP auditado y evidencias. Contrastar si el repositorio local ya resolvió alguno de los hallazgos. No reabrir correcciones sin reproducir ni marcar «resuelto» sin pruebas.
2. Abrir primero los lotes A y B como bloqueantes. Crear fixture multi-proyecto con identidad compuesta, errores, datos faltantes, discrepancias y cachés. No continuar con mejoras cosméticas hasta superar A01–A12.
3. Implementar C–F preservando la identidad visual V5 y las funcionalidades existentes. Entregar cambios por recorridos completos, no por componentes aislados. La semántica procede del núcleo y sus handlers, no de un diseño de fixture.
4. No incorporar mutaciones ni cambiar el modelo de autoridad. La documentación de C1B describe diagnóstico read-only; el ADR y el protocolo real prevalecen. Cualquier cambio de autenticación, persistencia, capacidad de acción, o arquitectura de servidor requiere aprobación específica. Ninguna ampliación del scope del informe justifica relajar seguridad.
5. Someter a auditoría independiente las pruebas P0, la validación de integración y el test humano. Preparar capturas y grabaciones de recorridos, resultados, limitaciones, decisión de diseño, regresiones y rollback. El Arquitecto aprueba la experiencia, no el número de líneas o tests aislados.

### Decisiones que el Arquitecto debe confirmar (no asumidas aprobadas)

- Definición canónica de inventario global, conjuntos disjuntos y agregación de proyectos anidados; si no está disponible, mostrar parciales.
- Política segura de reautenticación y recuperación de sesión, almacenamiento local mínimo de preferencias y retención.
- Disponibilidad y contrato exacto de lectura documental por tipo; especialmente blueprint, tarea compuesta, evidencia y permisos. El informe C1B y ANALISIS-USUARIO documentan capacidades distintas; no se puede deducir que todas estén actualmente en allowlist.
- Política de atención (HUMAN, severidad, prioridad, autoridad) y cuándo permitir ocultar una fila localmente.
- Posibles exportaciones, persistencia temporal y preparación de solicitudes al agente. Mantener read-only hasta autorización expresa de otra fase.

## 12. Referencias y trazabilidad del informe

**Fuentes internas** (incluidas en el ZIP): `dist/BUILD-INFO.json`, `SNAPSHOT/snapshot.json`, `src/v5/app.mjs` (funciones `rebuild`, `collection`, `detail`, `home`, `attention`, `searchResults`, `refreshLive`, `drill`, `issuesPage`, `lessonsPanel`, `sessionsPanel`, `loadArtifact`, `mcpCmd`), `src/v5/model.mjs`, `src/v5/vendor/md.mjs`, `styles/workbench-v5.css`, `workbench.html`, `tests/browser-v5.py`, `REPORTE-C1B.md`, `ANALISIS-USUARIO-C1B.md`, `IMPLEMENTACION-V5.md`; documentos previos `REAL-WORKSPACE-MODEL.md` y `ArqUX_ADR_002_Portal_Unico_Multi_Harness.md`. El informe `ANALISIS-USUARIO-C1B.md` ya identifica profundidad por proyecto y visor de artefactos como brechas: la versión actual implementa una parte, pero las pruebas revelan problemas de alcance y errores que impiden cerrar esos puntos. No se ha supuesto disponible todo lo descrito en ese informe.

**Referencias externas de ergonomía** (consultadas como principios, no evidencia del producto): [Nielsen Norman Group, 10 Usability Heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/); [10 Usability Heuristics Applied to Complex Applications](https://www.nngroup.com/articles/usability-heuristics-complex-applications/); [W3C, WCAG 2.2](https://www.w3.org/TR/WCAG22/), especialmente 1.4.3, 1.4.10, 2.1.1, 2.4.7, 2.4.11, 2.5.8 y 4.1.2/4.1.3. Las recomendaciones de este documento son propias, inspiradas en reconocimiento, control, prevención de errores, visibilidad del estado y recuperación de contexto.

### Índice de evidencia visual (archivos dentro del ZIP de evidencias)

| Captura | Qué permite verificar |
|---|---|
| 01_inicio_offline.png | Jerarquía de Inicio, cinco métricas en 4+1, posición de atención y reconciliación. |
| 02_atencion.png / 03_bloqueo_oculto.png | Antes/después de ocultar BLP-015; contador incoherente. |
| 04_proyectos.png / 05_manhattan_offline.png / 06_proyecto_arqux.png | Portafolio, detalle offline, cobertura y estados. |
| 07_ciclos.png / 08_ciclo.png / 09_busqueda.png / 10_blueprint.png / 11_relaciones.png | Recorrido, contrato parcial y representación relacional. |
| 12_colisiones.png / 13_tarea_contenido.png | Búsqueda por ID repetido y ausencia de contenido offline. |
| 14_comparador.png / 15_conocimiento.png / 16_agentes.png / 17_trazas.png / 18_gobierno.png / 19_fuentes.png | Vistas principales y oportunidades de profundidad. |
| 20_oscuro.png / 21_responsive_*.png | Tema y cinco resoluciones (1440 en las capturas iniciales, cuatro adicionales). |
| 22_live_simulado.png / 23_drill_manhattan.png / 24_contaminacion_scope.png | Lectura controlada, detalle lazy y mezcla ARQUX/Manhattan. |
| 25_error_incidencias.png / 26_error_lecciones.png / 27_error_sesiones.png | Fallos de lectura convertidos en listas vacías. |
| 28_busqueda_carrera.png / 29_recarga_sesion.png | Resultados desordenados y sesión reconstruida sin token. |
| 30_incidencias_scope.png / 31_issue_lectura_falla.png | Scope incorrecto y carga sin salida. |
| 33_tarea_scope.png / 34_lecciones.png / 35_blueprint_gate.png | Identidad incorrecta, detalle de lección ausente y flags estructurales. |

**Conclusión:** la siguiente versión debe convertir una colección de pantallas coherentes en una experiencia de investigación coherente. No debemos medir éxito por cuántos módulos se muestran, sino por cuántas preguntas humanas se responden de manera confiable, sin pasos innecesarios, y por la capacidad de volver al punto de trabajo original sin perder contexto. El objetivo de V6 no es más gráficos: es un gobierno comprensible, verificable y navegable.
