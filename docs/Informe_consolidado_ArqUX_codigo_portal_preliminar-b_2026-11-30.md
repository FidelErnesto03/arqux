# Informe consolidado: ArqUX actual y su portal preliminar-b

**Corte de revisión:** 30 de noviembre de 2026, hora de Córdoba
**Framework:** `FidelErnesto03/arqux`, HEAD `32a8320072e32d3d563a1d1e9023f71a1807d55b`
**Portal:** `FidelErnesto03/arqux-landing`, rama `preliminar-b`, HEAD `c4482ef351031dbb9348a1924fcc7d0939547682`
**Propósito:** integrar tres análisis independientes, contrastar sus conclusiones con el fuente disponible y formular el valor real de ArqUX con límites publicables.

---

## 1. Dictamen ejecutivo

Las tres perspectivas coinciden en el hallazgo central: **el portal explica con claridad la categoría, el problema y el modelo de ArqUX, pero no deja ver suficientemente cómo se siente usarlo durante el trabajo cotidiano**. En particular, no convierte en una historia fácil de entender la combinación de estado gobernado persistente, arranque de sesión, trabajo por criterios, consulta del estado, diagnóstico de desvíos y revisión de resultados.

La tercera perspectiva, el informe PDF, aporta una dirección más accionable que las anteriores: además del Workbench local, pone sobre la mesa cuatro rutinas que el portal casi no comunica: `arqux wake`, la recuperación guiada ante errores, `drift-check` y el uso del propio framework para desarrollar ArqUX. Esa es la contribución nueva más valiosa.

La síntesis, sin embargo, debe conservar más cautela que algunas frases de los análisis:

> **ArqUX ayuda a que el trabajo no dependa únicamente de lo que recuerda una conversación. Conserva y expone referencias, estado y evidencia del proyecto para que la persona pueda inspeccionar lo ocurrido y decidir cómo continuar.**

El framework incluye mecanismos para que un agente compatible reciba referencias del proyecto, pero **no demuestra que cualquier agente retome automáticamente el trabajo, obedezca las instrucciones o conserve todo el criterio sin reafirmación humana**. La prueba pública de primera tarea ejecuta una ruta por CLI sin identidad de agente. Hasta publicar un traspaso reproducible entre agentes o sesiones, la continuidad entre ellos debe describirse como un mecanismo condicionado por la integración, no como un resultado ya probado.

La oportunidad del portal no es abandonar su honestidad ni reemplazar su definición actual por una etiqueta grandiosa. Es **mostrar una rutina comprobable, con datos reales y sus límites al lado**.

## 2. Referencias y alcance

| Objeto | Revisión |
|---|---|
| Código de ArqUX | HEAD `32a8320`, último commit observado el 30-11-2026 |
| Portal | `preliminar-b`, HEAD `c4482ef`, último commit observado el 30-11-2026 |
| Prueba de primera tarea | Fuente fijada a `3903339`, 37 commits anterior al HEAD actual |
| Inspección anterior de handlers | Portal cita `a0847d0`; el HEAD actual avanzó cuatro commits desde ahí |
| PyPI | El sitio público muestra 0.9.0 como último release, publicado el 14-11-2026; verificar nuevamente antes de publicar |
| Documentos de arquitectura adjuntos | Charter, especificación, modelo operativo y arquitectura v0.7.0, fechados 21-07-2026 y en estado `candidate-for-ratification`; el README adjunto describe v0.6.2 |

La comparación usa el repositorio, sus README y documentación, las páginas españolas del portal, el registro `claims.yaml`, el historial de commits y las tres evaluaciones compartidas en esta conversación. Las cifras de una ejecución, los mensajes de commit y las capacidades descritas en fuente se mantienen como categorías distintas.

**No se ejecutaron pruebas nuevas ni se reprodujo la demo.** Las referencias a mediciones del repositorio son mediciones o reportes del proyecto, salvo que se indique expresamente otra cosa. Tampoco se realizó una auditoría visual completa del portal ni pruebas con usuarios humanos.

## 3. Qué aporta cada análisis y qué queda consolidado

### 3.1 Primera perspectiva: brecha entre producto y portal

La primera comparación identificó que el código había avanzado más allá de la prueba publicada por el portal: el Workbench local de solo lectura, vistas de proyectos y sesiones, indicadores, búsquedas y acceso a evidencia. Concluyó que el portal comunica una tarea aislada, pero no la experiencia de volver al estado real del proyecto y decidir qué hacer después.

**Se conserva:** el desfase entre la versión demostrada y el producto actual; la necesidad de mostrar el Workbench; la distinción entre capacidad disponible y continuidad entre agentes no probada.

### 3.2 Segunda perspectiva: valor vivido y cambio en la forma de trabajar

La segunda lectura puso el foco en el efecto cognitivo: pensar el trabajo como ciclos, tareas, criterios y evidencia puede cambiar la manera de operar, y dejar de depender de la memoria personal o del historial del chat.

**Se conserva como hipótesis de valor:** ArqUX puede reducir la carga de reexplicar y reconstruir el estado, y volver más natural una forma de trabajo gobernada.

**No se presenta como evidencia general:** las frases sobre “no recontar nada”, el proyecto que permanece sin pérdida entre agentes, el cambio de proveedor sin interrupción y “volver a un prompt suelto se siente irresponsable” son experiencias o interpretaciones del creador, no resultados de usuarios observados. Si se usan, deben atribuirse a Fidel como experiencia personal o validarse con usuarios.

### 3.3 Tercera perspectiva: experiencia operativa y ritual diario

El PDF concreta la propuesta en el arranque de sesión, el manejo de errores, la detección de drift, la consulta rápida del Workbench y el dogfooding. Además plantea que hay evidencia ya disponible para contar la historia sin inventar un caso ficticio.

**Se conserva:** estos mecanismos son buenos candidatos para una demostración de la utilidad diaria y varios están presentes en el fuente actual.

**Se matiza:** los valores de rendimiento y el dogfooding no deben transformarse en garantías universales. También detecté un dato editorial que requiere corrección: el PDF indica una base de 779 comprobaciones para el portal, pero el último commit de `preliminar-b` (`c4482ef`) informa 948 assertions y cero fallos para su suite. Para una comunicación actual debe preferirse el dato del commit vigente, describiéndolo como resultado reportado por esa suite y no como prueba ejecutada en esta revisión.

## 4. Capacidades del framework con valor cotidiano

### 4.1 Arrancar desde estado gobernado

El comando `arqux wake --identity <rol>` está implementado. Su módulo genera un payload CORTEX compacto que puede incluir identidad, proyecto, ciclo actual, estado de workspace, reglas y tarea en progreso. El docstring del módulo declara un presupuesto inferior a 1.500 tokens.

**Valor que puede comunicarse:** existe una operación explícita para preparar al agente con una vista compacta del contexto gobernado disponible. Esto evita que la única vía para iniciar sea reconstruirlo desde la conversación.

**Límite:** `wake` no recupera el pensamiento privado ni el contexto exacto de una conversación. Entrega una proyección del estado encontrado en los artefactos. El fuente consultado documenta el presupuesto de tokens; el valor de menos de 500 ms que cita el PDF no fue reproducido en esta revisión y debe conservar una fuente y condiciones de medición antes de publicarse.

### 4.2 Estructurar el trabajo antes de ejecutar

El flujo implementado conecta workspace, proyecto, ciclo, blueprint, tarea, criterios y evidencia. El blueprint y la tarea hacen explícitos el objetivo y las condiciones relevantes. El CLI y los handlers MCP ofrecen operaciones de lectura y escritura para este ciclo.

**Valor que puede comunicarse:** el usuario puede sacar los acuerdos del chat y colocarlos en artefactos que tienen una ubicación y un estado dentro del proyecto.

**Límite:** el framework facilita y gobierna operaciones realizadas a través de sus superficies. No impide que un agente o una persona actúe directamente sobre archivos u otras herramientas fuera de esas superficies.

### 4.3 Consultar el estado desde un Workbench local

El código actual tiene una interfaz de workspace de solo lectura servida localmente. Su allowlist contiene 37 entradas, entre ellas estado, indicadores, sesiones, timelog, CORTEX, tareas, evidencia, incidencias y loops. Comparte handlers de lectura con la superficie MCP; no es un servicio multiusuario alojado.

El listener puede sobrevivir al proceso cliente que lo inició mientras haya otros clientes vivos en el workspace. Cuando no queda ningún cliente vivo, el modo supervisado se detiene tras 15 segundos; por eso “permanece abierto aunque se cierren todos los chats” sería incorrecto.

El commit más reciente reporta una latencia de 0,97 s en frío y 0,004 s desde caché, asociada a una caché de snapshot con TTL y revalidación. Son valores reportados para esa implementación y condición, no un SLO ni una promesa para cualquier workspace.

**Valor que puede comunicarse:** consultar visualmente el estado local del proyecto y sus señales sin tener que pedirle al modelo un resumen. La página debería mostrar una captura real o un recorrido breve, rotulado con versión y tipo de dato.

### 4.4 Detectar diferencias en proyecciones de instrucciones

ArqUX genera cuatro convenciones nativas desde un kernel de gobierno: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` y `.opencode/instructions.md`. `drift-check` compara cada archivo con lo que el código volvería a generar e informa si falta o diverge.

**Valor que puede comunicarse:** las instrucciones proyectadas tienen una fuente común y es posible detectar modificaciones divergentes.

**Límite:** esto no demuestra obediencia del modelo ni integración nativa idéntica con nueve herramientas. El portal clasifica esas nueve adhesiones como reportadas por el proyecto; cuatro formatos están implementados como destinos nativos.

### 4.5 Recibir errores con contexto de recuperación

El código define perfiles de respuesta CORTEX-OUT, incluido `OUT-ERROR`, y la documentación de errores contiene códigos, significado, causas típicas, recuperación sugerida y referencias a pruebas para distintos fallos.

**Valor que puede comunicarse:** algunos errores del producto están organizados para orientar una recuperación, en vez de depender siempre de interpretar una excepción sin contexto.

**Límite:** no conviene afirmar “todo error posible tiene una recuperación documentada” sin demostrar la cobertura del catálogo completo. Es más preciso hablar de un catálogo de fallos conocidos con rutas de recuperación documentadas.

### 4.6 Aplicar permisos por rol, con precisión

El código diferencia GOVERNOR, EXECUTOR y AUDITOR. El modelo describe al auditor como no mutante y separa operaciones mutantes o condicionales. La documentación también indica que existe un modo heredado de comprobación laxa y que los modos estrictos se activan mediante variables de entorno.

**Valor que puede comunicarse:** ArqUX cuenta con controles de autorización en sus handlers, y la interfaz local solo expone lecturas.

**Límite:** “el governor aprueba cada mutación” no describe exactamente el comportamiento del código. Tampoco debe decirse que cada acceso a estado pasa forzosamente por handlers: los archivos siguen siendo accesibles como archivos y el control de ArqUX no gobierna herramientas externas.

### 4.7 Clasificar operaciones por niveles de contexto

La matriz de handlers incluye niveles NANO, LITE y FULL. Esto ofrece una clasificación explícita de la superficie por perfil de contexto.

**Valor que puede comunicarse:** no todas las operaciones requieren presentar el mismo volumen de información.

**Límite:** el registro de tiers no demuestra, por sí solo, que ArqUX mida automáticamente la ventana de cada modelo y se adapte dinámicamente. “Adaptación al tamaño de ventana” necesita demostración de mecanismo antes de anunciarse.

### 4.8 Registrar actividad, evidencia y aprendizaje

El framework incluye timelog por sesión, PULSE, exportación de evidencia, sellos SHA-256, firma Ed25519 para documentos que se firman y el pipeline de aprendizaje SES → LNG → KNW.

**Valor que puede comunicarse:** los resultados pueden vincularse con registros inspeccionables; las lecciones pueden revisarse y consolidarse para orientar trabajo futuro.

**Límites:** un hash detecta cambios respecto de un valor confiable, pero no identifica por sí solo al autor. La firma Ed25519 protege los documentos firmados, no cada acción por defecto. Evidencia registrada no demuestra que la decisión original fuera correcta ni que el modelo obedeciera.

### 4.9 Dogfooding y calidad de ingeniería

El repositorio y sus commits muestran el desarrollo de ArqUX organizado con identificadores BLP y pruebas del propio proyecto. El último commit cita 104 sesiones conservadas al optimizar el recorrido del corpus; esto respalda la existencia de uso y medición internos.

El README del código publica 121 handlers, 7 identidades y 3.372 pruebas Python más 63 JavaScript; el badge de cobertura indica 74 %, mientras CI declara un umbral mínimo de 65 %. No se ejecutó esa suite en esta revisión. El informe PDF agrega recuentos de líneas y más de 100 sesiones; esos detalles pueden apoyar una ficha de ingeniería, pero tienen menos fuerza para explicar el beneficio a una persona que recién llega.

**Valor que puede comunicarse:** ArqUX se usa para desarrollar y revisar el propio ArqUX; el proyecto deja rastros de ese proceso. Esta es una evidencia de dogfooding reportada por el proyecto, no una evaluación independiente de su calidad.

## 5. El diferenciador consolidado

### Formulación principal

> **ArqUX conserva el estado gobernado de un proyecto fuera de la conversación y lo vuelve consultable para que puedas revisar qué se acordó, qué ocurrió y cómo continuar.**

### Formulación más experiencial

> **Vuelve al proyecto desde su estado, no solo desde el historial del chat: consulta el trabajo vigente, revisa sus evidencias y decide el siguiente paso.**

### Formulación para perfil técnico

> **Una fuente local de gobierno para proyectos con agentes: prepara contexto por identidad, organiza trabajo con criterios explícitos, detecta desvíos en instrucciones proyectadas y deja registros que puedes inspeccionar.**

La primera formula la categoría y el beneficio. La segunda hace visible el retorno al trabajo. La tercera detalla mecanismos. La frase anterior de “sistema operativo cognitivo” no se recomienda como posicionamiento principal: es una metáfora sugerente, pero puede implicar control integral del entorno y exclusividad frente al mercado que no se han demostrado.

## 6. Qué debe cambiar en la comunicación del portal

El portal ya tiene una estructura pública de tres páginas por idioma: Inicio, Referencia y Empezar. Mantendría esa arquitectura, coherente con la dirección del proyecto, y usaría cada página para responder una intención distinta.

### Inicio — hacer visible el valor en una mirada

Conservar el hero aprobado y agregar una muestra concreta debajo o dentro de su arco visual:

**criterio acordado → trabajo registrado → estado consultable → revisión humana → siguiente decisión.**

Debe decir quién realiza cada acción. No presentar como recorrido probado la sustitución de agente mientras esa prueba no exista. El Workbench debe aparecer como interfaz local real, no como un panel simulado.

### Referencia — explicar el mecanismo y su frontera

Agregar un módulo demostrativo pequeño que permita entender:

- qué produce `wake` y qué datos incluye;
- qué ve la persona en la interfaz local;
- qué hace `drift-check` ante una proyección editada;
- cómo se registra una ejecución y cómo se revisa su evidencia;
- qué depende del código, de la configuración del cliente, del agente y de la decisión humana.

El catálogo de errores puede aparecer como ejemplo de una recuperación concreta, no como una lista extensa de excepciones.

### Empezar — probar lo que hoy puede comprobarse

Mantener la primera tarea CLI, distinguiéndola claramente de una ejecución con agente. Añadir después, cuando esté reproducida, una secuencia de dos sesiones/agentes identificados y fijada a commit. La prueba debe registrar qué referencias se recuperan, qué criterios se mantienen, qué tuvo que reafirmar una persona y qué no se transfirió.

Hasta contar con ella, el portal puede mostrar el procedimiento como mecanismo condicional o escenario de prueba pendiente, no como “cambia de agente y sigue sin reexplicar”.

## 7. Prioridades consolidadas

| Prioridad | Acción | Razón |
|---|---|---|
| **P0** | Actualizar `claims.yaml` y todos los pines con `32a8320`, `c4482ef`, `3903339` y `a0847d0` en sus respectivos roles | Evita mezclar código actual, prueba de v1.0.0 y claims de inspección anterior |
| **P0** | Corregir métricas editoriales: el PDF dice 779 assertions; el commit actual del portal reporta 948 | Mantiene una cifra vigente y atribuida |
| **P0** | Resolver o fechar la diferencia entre la fuente 1.0.0 y el paquete PyPI 0.9.0 | La instalación desde fuente es verificable, pero tiene fricción real de adopción |
| **P0** | Diseñar y ejecutar una prueba de continuidad entre dos sesiones y agentes/harnesses concretos | Es la condición para convertir el beneficio central en prueba pública |
| **P1** | Incorporar “una jornada con ArqUX” como recorrido ilustrativo basado en comandos reales y evidencia de cada paso | Hace visible la experiencia cotidiana sin fabricar testimonios |
| **P1** | Mostrar una captura o demo auténtica del Workbench, con versión, fecha y naturaleza de los datos | El producto actual casi no aparece en la historia del portal |
| **P1** | Contar `wake`, `drift-check` y errores accionables como mecanismos con alcance y fuentes | Comunica ergonomía y mantenimiento, más allá del modelo conceptual |
| **P1** | Publicar dogfooding con evidencia que pueda inspeccionarse o con etiqueta “reportado por el proyecto” | El uso propio es relevante, pero no debe hacerse pasar por estudio independiente |
| **P2** | Llevar cifras de suite, cobertura, handlers y líneas a una ficha de ingeniería secundaria | Sirven a evaluadores técnicos; no deben desplazar el beneficio humano del inicio |

No recomendaría publicar PyPI automáticamente como parte del trabajo editorial: la publicación de un paquete es una acción de release que requiere sus propios controles. El portal sí debe dejar claro el estado actual y revisar la instrucción de instalación antes de cualquier publicación.

## 8. Registro de afirmaciones: qué se puede decir ahora

| Afirmación | Estado para comunicación |
|---|---|
| El trabajo y las referencias del proyecto se guardan como artefactos locales y gobernados | **Respaldada por el modelo y el código** |
| Existe `arqux wake` para producir un payload compacto con datos de gobierno | **Respaldada en fuente**; el límite temporal requiere evidencia de medición |
| El payload siempre es menor de 1.500 tokens de modelo | **Pendiente de método público de conteo**; el docstring da esa cifra, pero debe aclararse el tokenizer/condiciones |
| `drift-check` detecta divergencia de las cuatro proyecciones nativas | **Respaldada en fuente** |
| Hay un catálogo de errores con recuperaciones | **Respaldada por documentación**; no afirmar cobertura total de todo error posible |
| El Workbench es local, de solo lectura y usa una allowlist de lecturas | **Respaldada en fuente/documentación** |
| El Workbench responde siempre en 0,004 segundos | **No respaldada como garantía**; es un valor de caché reportado en una condición |
| Un agente distinto retoma el proyecto sin pérdida ni reafirmación | **Pendiente de prueba pública** |
| Nueve entornos son integraciones nativas | **Incorrecta**; hay cuatro proyecciones nativas y nueve adhesiones reportadas |
| Cada acción queda firmada por el agente que la realizó | **Incorrecta**; hash y firma tienen alcances diferentes |
| ArqUX evita toda acción fuera de sus límites | **Incorrecta**; los controles aplican a superficies gobernadas por el framework |
| ArqUX es “el primer” o “el único” sistema de su clase | **No respaldada** sin investigación comparativa de mercado |

## 9. Elementos que deben seguir visibles como límites

- ArqUX 1.0.0 está en la fuente; PyPI publica 0.9.0 al corte consultado.
- La demo de instalación está fijada a un commit anterior al HEAD y debe seguir atribuida a ese pin.
- La primera tarea se ejecutó por CLI, sin identidad de agente.
- No se ha publicado una prueba reproducible de traspaso entre dos agentes.
- Cuatro formatos nativos no equivalen a integración automática con cualquier harness.
- La configuración de MCP pertenece al cliente; el agente debe cargar o solicitar las referencias.
- La obediencia del modelo no está garantizada.
- El Workbench es local y de solo lectura, no una plataforma alojada multiusuario.
- Los hash de integridad no prueban autoría; la firma aplica a documentos firmados.
- El framework ofrece límites y permisos implementados en sus handlers; no controla herramientas externas ni todo acceso directo a archivos.

## 10. Conclusión final

El aporte más fuerte de las tres lecturas no es añadir más nombres de subsistemas a la página. Es reconocer que el valor está en **la rutina que ArqUX hace posible**: empezar desde un estado de proyecto consultable, trabajar con criterios explícitos, advertir desvíos, revisar resultados y decidir qué aprendizaje conviene conservar.

La primera perspectiva hizo visible el Workbench y el desfase de versión; la segunda señaló el cambio cognitivo que puede experimentar quien usa el sistema a diario; la tercera convirtió esa intuición en mecanismos concretos de sesión, diagnóstico y observabilidad. Juntas muestran que el portal no debería limitarse a describir una arquitectura. Debe **enseñar una jornada de trabajo verificable**.

La frase más defendible para orientar ese relato es:

> **ArqUX hace que el proyecto no dependa únicamente del recuerdo de una conversación: conserva criterios y estado consultables, y deja evidencia que la persona puede revisar antes de decidir cómo continuar.**

Ese mensaje aprovecha lo que el código realmente ofrece, reconoce la experiencia cotidiana del creador y deja espacio para demostrar más adelante —sin anticiparse a la evidencia— cuánto de esa continuidad funciona entre agentes distintos.

---

## Fuentes primarias

- Framework HEAD: [README](https://github.com/FidelErnesto03/arqux/blob/32a8320072e32d3d563a1d1e9023f71a1807d55b/README.md), [commit más reciente](https://github.com/FidelErnesto03/arqux/commit/32a8320072e32d3d563a1d1e9023f71a1807d55b), [`wake.py`](https://github.com/FidelErnesto03/arqux/blob/32a8320072e32d3d563a1d1e9023f71a1807d55b/src/arqux/wake.py), [`serve_ui.py`](https://github.com/FidelErnesto03/arqux/blob/32a8320072e32d3d563a1d1e9023f71a1807d55b/src/arqux/serve_ui.py), [`harness.py`](https://github.com/FidelErnesto03/arqux/blob/32a8320072e32d3d563a1d1e9023f71a1807d55b/src/arqux/adapters/harness.py), [catálogo de errores](https://github.com/FidelErnesto03/arqux/blob/32a8320072e32d3d563a1d1e9023f71a1807d55b/docs/es/referencia/errores.md), [matriz de tiers](https://github.com/FidelErnesto03/arqux/blob/32a8320072e32d3d563a1d1e9023f71a1807d55b/docs/es/referencia/tiers.md), [modelo de evidencia](https://github.com/FidelErnesto03/arqux/blob/32a8320072e32d3d563a1d1e9023f71a1807d55b/EVIDENCE.md).
- Portal HEAD: [Inicio ES](https://github.com/FidelErnesto03/arqux-landing/blob/c4482ef351031dbb9348a1924fcc7d0939547682/es/index.html), [Referencia ES](https://github.com/FidelErnesto03/arqux-landing/blob/c4482ef351031dbb9348a1924fcc7d0939547682/es/referencia/index.html), [Primeros pasos ES](https://github.com/FidelErnesto03/arqux-landing/blob/c4482ef351031dbb9348a1924fcc7d0939547682/es/empezar/index.html), [claims.yaml](https://github.com/FidelErnesto03/arqux-landing/blob/c4482ef351031dbb9348a1924fcc7d0939547682/claims.yaml), [commit más reciente](https://github.com/FidelErnesto03/arqux-landing/commit/c4482ef351031dbb9348a1924fcc7d0939547682).
- Paquete: [PyPI, arqux](https://pypi.org/project/arqux/), último release observado 0.9.0 del 14-11-2026.
- Documentos adjuntos de versión histórica: charter, especificación, modelo operativo, arquitectura de referencia y visión empresarial v0.7.0 candidata; README v0.6.2.

## Límites de este informe

Se revisó el contenido completo del PDF recibido y se contrastaron sus nuevas afirmaciones con archivos, documentación y commits accesibles del framework y el portal. No se ejecutaron pruebas ni benchmarks, no se reprodujo la demo de continuidad y no se inspeccionó visualmente el portal en navegador. Por ello, los números de rendimiento del commit y las cifras de suite se reportan con su atribución, no como resultados independientes de esta revisión.
