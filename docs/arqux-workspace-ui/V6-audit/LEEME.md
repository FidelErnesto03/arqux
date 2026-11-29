# ArqUX — V6 · Remediación incremental de auditoría humana

**Estado:** candidato de integración, no release aprobado. **Base exacta:** `arqux-workspace-ui-C1B-v031-actual.zip`, SHA-256 `44ec972eff04a970437d7109832b7efe9ce9e7f217c829bbf7cb44dca8556f41`. **Fuente normativa:** `ArqUX_Informe_Auditoria_Humana_UX_C1B_V5.md` (F01–F37, A01–A35). El diff es una intervención real sobre esa base; no una reimplementación del prototipo ni un reemplazo del núcleo.

## 1. Decisión y límites de la entrega

Aplicar primero correcciones de integridad y confianza, conservar la identidad V5 y mejorar recorridos sin habilitar escrituras. El paquete implementa un lote frontend amplio y proporciona la matriz de cierre pendiente para **todos** los hallazgos. No afirma haber implementado los 37 hallazgos completos. El ZIP auditado contiene el frontend y snapshot, pero no el servidor Python que decide la autorización, el singleton ni el alcance efectivo de los handlers. No se deducen contratos inexistentes. La integración real, las decisiones abiertas y la validación humana siguen siendo bloqueantes del release.

No se añade dependencia de ejecución, servicio, CDN, almacenamiento persistente, token en enlace copiable ni handler mutante. No se modifica el snapshot de entrada ni el protocolo. No aplicar cambios en el servidor Python sin inspección de su versión real y aprobación cuando proceda. La interfaz no finge que `task.read` por ID corto es inequívoco: el contenido documental de tarea presenta una explicación y la referencia exacta, **hasta** que el agente valide el contrato por ciclo.

## 2. Aplicación y rollback

Dentro de la carpeta que contiene `workbench.html`, `src/v5`, `styles` y `package.json` (en el ZIP: `docs/internal/arqux-workspace-ui/C1-A-visual-v031/`), sobre una rama de integración limpia:

```bash
git status --short
git apply --check /ruta/arqux-c1b-v6-audit.patch
git apply /ruta/arqux-c1b-v6-audit.patch
npm test
npm run build:v5
python tests/browser-v5.py
python tests/browser-v6-audit.py
```

Node >=20, Python con Playwright y Chromium para pruebas de navegador (no dependencias nuevas de producción). `CHROMIUM` permite indicar el ejecutable en el nuevo harness; `CHROMIUM_PATH` en el histórico. Los harness concatenan módulos y usan `fetch` controlado porque este entorno impide navegación HTTP directa. No sustituyen una prueba sobre el origen HTTP real y CSP activa. Se mantiene el nombre del comando `build:v5` por compatibilidad con C1B; genera la interfaz remediada V6. No se toca `dist` mediante el parche: regenerar con build, no editar artefactos generados. El overlay contiene únicamente los nueve archivos cambiados o nuevos; es una alternativa de inspección, no aplicar encima del diff. No usar `--reject` o reemplazo masivo si el repositorio local evolucionó: comparar por función, reproducir, adaptar y auditar.

Rollback antes de cambios adicionales: `git apply -R --check /ruta/arqux-c1b-v6-audit.patch && git apply -R /ruta/arqux-c1b-v6-audit.patch` y `npm run build:v5`. Si se integró como commit, revertir ese commit con el mecanismo gobernado. `npm run build` sigue construyendo la interfaz legacy, no equivale a revertir V5/V6. Nunca borrar trabajo ajeno para revertir.

## 3. Cambios de código y semántica

- `src/v5/audit-state.mjs`: selectores por ámbito explícito (`kind`, `project`, `cycle`), validación de respuesta scoped, resolución de ruta relativa, detección de colisiones, recursos asincrónicos por clave y generación, conteos separados y etiquetas de cobertura. La ruta de proyecto emplea `relpath` si está presente; si falta, compone una **ruta candidata** con la jerarquía del inventario y exige que la respuesta confirme scope. No equivale a verificar autorización ni ruta canónica en el filesystem; A02 permanece abierto hasta confirmar con el servidor.
- `src/v5/app.mjs`: rutas de inventario proyecto/ciclo; títulos, ficha y tabla contextualizados; métricas de intervención independientes de filtros; restauración de ocultos; sin suma global no demostrada; prioridad inicial; inventarios paginados de 50; filtros, comparación por pestaña y enlaces al ámbito; incidencias por proyecto/estado/severidad; detalle de lecciones; errores recuperables de lectura; invalidación de recursos al refrescar y señal de antigüedad de scoped; búsqueda con debounce, cancelación y descarte de respuestas antiguas; referencias de lectura estructuradas sin ejecución; foco y navegación por teclado; lectura denegada no muestra datos de autorización anterior. La búsqueda de documentos usa el proyecto contextual (ARQUX cuando no hay contexto); no es un índice global de contenido. Skills, sesiones y lecciones siguen teniendo limitaciones de ámbito explícitas. Historial nativo parcial: comprobar coherencia completa con pestañas en el navegador real.
- `src/v5/model.mjs`: timeout de 15 s para lecturas GET, conserva autenticación por cabecera y `redirect:error`. No cambia la allowlist del servidor. Error de lectura no se interpreta como colección vacía. No se cambia la política de persistencia de credenciales.
- `src/v5/vendor/md.mjs`: cierres de listas/código, encabezados de tablas y restricción de esquemas de enlaces. Es un subconjunto, no un parser CommonMark completo; la política final de enlaces internos/externos sigue pendiente.
- `styles/workbench-v5.css`, `workbench.html`: prioridad visible, foco, controles de navegación, métricas estáticas no aparentan acción, reflow inicial, acceso al contenido. No se afirma conformidad WCAG por estos cambios.
- `tests/v6-audit.test.mjs`, `tests/browser-v6-audit.py`, `tests/browser-v5.py`: nuevas regresiones y actualización de expectativas obsoletas. El harness histórico aún utiliza botones sintéticos para algunos saltos; el nuevo harness realiza recorridos con controles visibles. Ninguno prueba HTTP/CSP efectivos del servidor.

### Contrato de lectura y tratamiento de la falta de información

El backend debe proporcionar una identidad inequívoca. Para `blueprint_read`, se envían `bp_id`, `cycle`, `path` y se exige coincidencia de ID y ciclo devueltos. Para tarea se bloquea llamada ambigua y se prepara referencia `{project, cycle, task_id}` para el agente. No implementar un parámetro `cycle` a ciegas: verificar schema y capacidad efectiva. Para ciclos históricos se copia intención de lectura exacta; **nunca** se presenta `cycle.current` como lectura de un ciclo histórico. El menú no presenta un cero por un error. En la autorización denegada se retira la superficie de datos, se invalida caché adicional y se solicita reintento/reapertura autorizada. No se implanta reautenticación persistente, por lo que el reload vivo sigue requiriendo intervención del servidor.

## 4. Matriz F01–F37 de trazabilidad y cierre

**I:** implementado en el frontend para el escenario descrito y comprobado en tests controlados cuando se indica; no significa AC aprobado. **P:** implementación parcial, queda trabajo explícito. **B:** pendiente de contrato/backend o decisión de Arquitecto; no simular. **D:** pendiente de diseño/implementación posterior. Las prioridades son las del informe original, no se rebajan. Todos los criterios se deben verificar con el servidor real y un humano.

| Hallazgo / prioridad | Estado | Qué incorpora el parche | Trabajo exigido al agente local para cerrar |
|---|---|---|---|
| F01 P0 | I | Reportado, cargado, visible y oculto independientes; undo | Verificar todos los scopes, política HUMAN, menú, fixture parcial y estados actualizados |
| F02 P0 | P | Colecciones BLP/tarea/ciclo aisladas por scope; validación de respuesta | Normalizar workspace/proyecto/ciclo/entidad para eventos, sesiones, incidencias, conocimiento y búsqueda global; no mezclar generaciones |
| F03 P0 | I | Proyecto real en tarea, tabla, título y pestaña | Verificar todas las superficies con anidados, preview, enlaces y copia |
| F04 P0 | P | KPI proyecto/ciclo e inventarios contextuales; algunas métricas estáticas; comparador drill-down | Inventariar **cada** KPI, asociar fuente y filtro exactos; desactivar enlaces genéricos restantes, especialmente salud y fuentes |
| F05 P0 | B/P | Bloqueo de lectura ambigua, referencia compuesta, sin `cycle.current` ni rutas fijas de identidad | Resolver handler de tarea por ciclo y validar retorno; verificar ruta canónica; habilitar lectura exacta y aportar tests reales |
| F06 P0 | I | Scope explícito de incidencias, tarjeta selecciona proyecto y abiertas | Contrastar allowlist, validación real del ámbito y estados |
| F07 P0 | P | Retira sumas globales no validadas; desglose por proyecto | Definición de universo y conjuntos disjuntos; cobertura global HUMAN y eventos, deduplicación; aprobación del Arquitecto |
| F08 P0 | P | Recursos con loading/success/error, retry, timeout, ausencia válida separada, auth fail-closed | Contrato de envelopes, todos los handlers y estados, TTL/caché, respuestas tardías y 429; diferenciar no encontrado/denegado según política real |
| F09 P0 | I | Debounce 300 ms, abort, generación/query/dialog, ámbito contextual | Prueba de 20 consultas en HTTP real; grupos, paginación y búsqueda de múltiples ámbitos autorizados |
| F10 P0 | P | Invalidación de recursos, scoped marcado stale, revalidación explícita y timestamp por recurso | Pruebas revalidación automática/manual, generación y foco con múltiples pestañas, política TTL, no conservar datos sin autorización |
| F11 P0 | P | Fuente declara cobertura, recuento/denominador visibles, distribución sobre contabilizados | Separar disponibilidad, reconciliación y cobertura por recurso; casos nulos/0/0/sobreconteo, no porcentajes de cierre engañosos |
| F12 P0 | B/P | Denegación retira datos; no secreto persistido, reapertura explícita | Protocolo seguro de bootstrap/reautenticación y recuperación de singleton. Validación por auditor de seguridad; no aprobar persistencia unilateralmente |
| F13 P1 | P | Banda de atención primero, criterio/bloqueo/confianza | Verificar primer fold en resoluciones requeridas; completar prioridad real con fuente y test humano |
| F14 P1 | P | Categorías explícitas; quita corte fijo en atención global | Política HUMAN/severidad/prioridad; no convertir suma de conteos en urgencia; cola y filtros con fuente |
| F15 P1 | P | Árbol por pertenencia, filtros registro, lazy scoped e inventarios | Expandir/colapsar ramas, favoritos/persistencia aprobada, búsqueda profunda, carga perezosa automática condicionada |
| F16 P1 | P | Condiciones y tareas conocidas de cierre, advertencia sin inferir limpio | Contrato de manifest, gates, sello, evidencia y criterio de cierre real |
| F17 P1 | B/P | Identidad, contexto y referencia compuesta; razón de ausencia documental | Lectura objetivo/procedimiento/AC/evidencia/sesión con contrato exacto, vínculos respaldados |
| F18 P1 | P | Respuesta estructurada BLP y flags separados de verificación | Cuerpo contractual, riesgos, procedimiento, criterios y evidencias reales; no inferir verificación |
| F19 P1 | D | Conserva contención y accesos previos | Grafo de relaciones tipadas por fuentes, expansión, retorno y límites; no inventar dependencias |
| F20 P1 | P | Comparador e inspector por vista/pestaña, títulos con scope | Completar estado de investigación, scroll, selección, secuencia siguiente/anterior, móvil, pruebas múltiples tabs |
| F21 P1 | P | Scope/estado/severidad, body y retry independientes | Incidencia como entidad con deep link, inspector/pestaña, relaciones verificadas, búsqueda |
| F22 P1 | P | Lecciones ARQUX expandibles con contenido devuelto y timestamp | Selección de scope, búsqueda de contenido, ficha semántica, skills/loops/políticas, revisión y origen real |
| F23 P1 | P | Lectura de sesiones y error recuperable, ventana≠tiempo | Perspectivas identidad/sesión, ámbito compuesto y relaciones verificadas por binding/evento; filtros |
| F24 P1 | P | Contexto explícito, flechas y Enter no elige automáticamente en ambigüedad, búsqueda documental contextual | Facetas, scopes seleccionables, grupos, ranking, snippets, paginación, acceso por teclado completo |
| F25 P1 | P | Selección no duplicada, por pestaña, enlaces filtrados a inventario | Drill-down para todas las métricas, semántica comparable y motivo no comparable |
| F26 P1 | P | Filtros en eventos ARQUX incluidos, orden de registro y actor no registrado | Evidencia.read/relaciones reales, fecha y hash cuando fuente los da, paginación y scope |
| F27 P1 | D/P | Se conserva información de discrepancias y filtros de registro, sin agregación inventada | Comparación campo/fuente/revisión y miembros de conjuntos; reglas/permisos/capacidades desde servidor real |
| F28 P1 | P | Referencia estructurada sin ejecutar, resultado de clipboard honesto | Vista previa, contrato validado, procedencia, exportación mínima y política de privacidad |
| F29 P1 | P | Estado en memoria, pushState/popstate básico, entidad no disponible no se sustituye por otra | Coherencia de historial nativo/app/tabs con URL real y deep links; persistencia solo aprobada |
| F30 P1 | P | Foco encabezado, filtro/caret, teclado, diálogo inert, aria-current, skip link | Recorrido completo teclado/lector pantalla, restaurar foco de controles re-renderizados, inspector móvil |
| F31 P1 | P | Etiquetas scope, cobertura y errores más claras | Diccionario completo y traducciones consistentes, acción recomendada basada en dato |
| F32 P1 | P | KPI sin navegación real en misma vista pasa a texto, task ambigua no llama | Catálogo por entidad/permiso/capacidad, revisar todas las acciones restantes |
| F33 P1 | P | Prioridad responsive, foco y objetivos táctiles básicos | WCAG contraste, 320–1440, zoom 200%, tarjetas móviles y pruebas manuales |
| F34 P1 | P | Dedupe de recursos, generaciones, timeout y paginación 50 | Caché limitada, cancelación general, render parcial, medición 5000 filas/10 tabs y polling |
| F35 P1 | P | Subset Markdown mejorado, enlaces limitados y escapado | Parser/seguridad completo, políticas, documentos largos, pruebas XSS y accesibilidad |
| F36 P2 | D | No se generan tendencias | Series históricas reales y comparables, aprobación de semántica temporal |
| F37 P2 | D/P | Copia de referencia de inspección sin ejecución | Exportación de evidencia, minimización, permisos, privacidad y aprobación de retención |

## 5. Matriz A01–A35: puertas de salida

**C** = comprobación controlada parcial o directa del comportamiento específico; **L** = falta prueba local real/contrato; **D** = trabajo de implementación/diseño adicional. Ninguna A se declara aprobada por esta entrega. El agente debe anexar prueba, revisión del auditor y resultado final de cada A.

| AC | Evidencia disponible / trabajo residual |
|---|---|
| A01 | C: `selectScoped`, recorrido ARQUX/Manhattan/BEX. L: todos tipos, colisiones simultáneas y comandos. |
| A02 | C: ruta candidata anidada y validación scope echo. L: inventario canónico y autorización efectiva. |
| A03 | C: inventario proyecto/ciclo. D: contrato completo de KPI por cada vista, filtro y fuente. |
| A04 | C: hide/restore conserva agregado; unitario parcial. L: política HUMAN y scopes globales. |
| A05 | C: no sumas no verificadas. D/L: semántica disjunta, cobertura y denominadores. |
| A06 | C: estados HTTP y payload malformado en unitarios; 503/401 en navegador. L: timeout real, 403/404/429 y todos handlers. |
| A07 | C: fallo de lista y cuerpo, lista recuperada con retry. L: cuerpo se recupera en servidor real. |
| A08 | C: mock con respuestas fuera de orden, generación. L: 20 consultas, scope/close y cancelación real. |
| A09 | C: refresh marca stale y relectura explícita cambia revisión. L: revalidación de todos recursos y foco. |
| A10 | C: denegación fail closed. B: sesión segura, recarga y singleton. |
| A11 | B: lectura task ambigua impedida, referencia exacta; falta contrato real. |
| A12 | C: suma y total explícitos. D: casos límite y validación visual. |
| A13 | D/L: banda de prioridad implementada, primera vista en resoluciones/humanos sin medir. |
| A14 | C parcial: categorías; falta política HUMAN y scope global. |
| A15 | C: proyecto anidado hasta tarea; B: lectura exacta y evidencia. |
| A16 | P: advertencia cierre/tareas conocidas. B: condiciones y evidencia reales. |
| A17 | P: flags distinguidos y respuesta estructurada. B: cuerpo contractual completo. |
| A18 | C: error/retry y explicación de tarea; revisar todos tipos y permisos. |
| A19 | P: scope/filtros/lista/cuerpo. D: deep link/inspector. |
| A20 | C: lección completa devuelta. B: scope, skills/loops, vínculo fuente. |
| A21 | C parcial: actor anonymous y sesión abierta preservados; L: atribución real. |
| A22 | D: relaciones tipadas verificadas; no hay dataset suficiente. |
| A23 | P: títulos scoped, comparador/preview por vista. L: todo estado por tab. |
| A24 | P: historial básico y tombstone; L: URL, deep links y sincronización nativa. |
| A25 | P: flechas y contexto; D: grupos y scope seleccionable. |
| A26 | P: comparación con drill-down para inventarios; D: totalidad de métricas. |
| A27 | P: copia honesta y referencia no ejecutable; L: esquema aprobado y privacidad. |
| A28 | P: foco/teclado inicial; L: todos recorridos solo teclado. |
| A29 | P: aria-current/inert/skip link; L: lector pantalla y contraste. |
| A30 | D/L: responsive real 320–1440, zoom 200%, inspector y largos. |
| A31 | C: lista/código/tablas y esquemas rechazados; D: subset, política links y XSS integral. |
| A32 | C: dedupe/invalidation y paginación; D/L: caché acotada y stress. |
| A33 | C: GET, sin nuevos endpoints mutantes; B: singleton/aislamiento y seguridad servidor real. |
| A34 | C: build y 54 unitarias, dos harness controlados. L: navegador sobre build HTTP/CSP reales. |
| A35 | D: no se habilitan exportación ni serie temporal sin validación. |

## 6. Plan operativo para completar el release

1. **A+B, bloqueante:** verificar versión del servidor Python, schema de `task.read`, ruta canónica, autorización de proyecto, ausencia de credenciales persistentes, origen/host/CSP, semántica de scope del snapshot y de cada handler. Crear fixture real con colisiones, anidados, distintas revisiones y denegaciones. Implementar endpoints/contratos adicionales exclusivamente con autorización; preferir un schema existente a inventar. Probar las A01–A12, incluyendo propiedad singleton y cambios de dueño. No aprobar por que los mocks pasen.
2. **C+D:** recorrer inicio → prioridad → proyecto → ciclo → blueprint → tarea. El indicador debe responder qué incluye y abrir exactamente sus miembros o mostrar falta de datos. Completar manifest, AC, contrato, evidencia y gates con fuentes. No inferir autoridad de bloqueo ni una conclusión de cierre. Probar cambios de scope con tres proyectos y dos ciclos con IDs homónimos.
3. **E:** habilitar investigación con entidades independientes de incidencia, lección, sesión y evidencia, siempre con scope. Mantener lectura de fuente/revisión al regresar, diferenciar datos desconocidos y no consultados. Documentar relaciones verificadas en el contrato, no crear aristas por coincidencias. Gobierno: identificar diferencias por miembro y campo con timestamps y autoridad, no reconciliar escribiendo.
4. **F:** realizar prueba humana sin manual según §10.1 del informe: objetivos, errores críticos, tiempo y acciones, retorno, teclado y comprensión. Ajustar primero los puntos de fricción observados. Realizar WCAG, pruebas de navegador HTTP/CSP y responsive; medir 5000 registros y 10 tabs. La prueba histórica inyecta botones; añadir prueba real exclusivamente por controles visibles. No sustituir el objetivo humano por un screenshot o un conteo de tests.
5. **G:** solo con fuentes históricas y permiso de exportación confirmado. Presentar antes el significado de series, timestamps, cobertura y privacidad. Mantener lectura segura; export no implica autorización de mutar.

### Casos de prueba obligatorios para el servidor real

- Solicitar dos `T-002` de ciclos distintos de ARQUX y otra de un proyecto anidado; rechazar identidad ambigua, demostrar ID compuesto en respuesta, origen y contenido correspondiente. Para el mismo BLP en proyectos distintos, probar respuesta maliciosa o incorrecta de scope y que el cliente no la incorpora.
- Hacer fallar cada endpoint con 401/403/404/429/503, desconexión, timeout, envelope inválido y lista vacía válida. Confirmar que no se informa falsamente 0, que existe reintento, que denegación purga acceso previo y no quedan promesas no gestionadas.
- Iniciar petición scoped y de documento antes de refrescar, completar después de la nueva revisión; ningún dato antiguo puede sobrescribir nuevo. Verificar timestamp por fuente, recursos stale, recarga, múltiples ventanas, cambio de propietario del portal y ausencia de servidores duplicados.
- Navegar como operador sin DevTools; desde un KPI abrir el subconjunto correspondiente y regresar con filtros/scroll. Buscar y seleccionar homónimo por teclado, abrir nueva pestaña, revisar fuente, volver. No perder foco ni permitir que la consulta antigua reescriba resultados.
- Confirmar build local con CSP real y `X-Arqux-Token`; no permitir HTTP externo, no copiar token, no cambiar el núcleo ni añadir procesos; el renderer debe escapar documentos adversariales y no tratarlos como instrucciones.

## 7. Evidencias de esta entrega

`validacion/unitarias.log`: 54/54 satisfactorias (44 existentes + 10 nuevas). `validacion/navegador-v6.log`: 10 recorridos de regresión + comprobación sin errores JS; `validacion/navegador-historico.log`: rutas offline y live simulado, filtros, búsqueda, pestañas, favoritos, comparador y denegación. `validacion/aplicacion.log`: comprobación del diff sobre extracción nueva de la base, build y reversibilidad. Las ejecuciones corresponden al código entregado; no son certificación del backend ni de accesibilidad/humanos. `validacion/SHA256SUMS` permite reproducir integridad de fuentes del overlay. No eliminar ni debilitar las pruebas históricas: se actualizaron las expectativas para verificar el comportamiento de rechazo explícito y la ubicación actual de la entidad, conservando sus recorridos. Las nuevas pruebas de UI no requieren el servidor real.

## 8. Mandato para el agente

Registrar el informe y este parche como artefactos del ciclo correspondiente. Verificar diferencias contra la base, aplicar en rama aislada, crear tareas ligadas a F/A, no declarar ningún hallazgo cerrado únicamente por existencia de código. Mantener los P0 abiertos hasta superar aceptación real. No cambiar arquitectura, gobierno ni permisos sin aprobación. Presentar diff integrado, resultados reproducibles, capturas y evidencia de navegación, riesgos residuales y reversión. Someter a auditor independiente. El Arquitecto decide el cierre de V6.
