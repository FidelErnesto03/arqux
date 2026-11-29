# ArqUX Workbench — parche V5 sobre C1B

**Estado:** propuesta de implementación reproducible para revisión del Arquitecto. No es una aprobación, ni una intervención en el workspace. 2026-11-28.

## 1. Mandato al agente implementador

Portar la experiencia aprobada `ArqUX_UX_Prototype_v5.html` a C1B sin reemplazar el gobierno, la autoridad semántica ni el mecanismo de publicación. El parche añade una entrada real V5, adaptador de datos y pruebas. La interfaz de referencia conserva el protagonismo de las intenciones humanas: comprender, comparar, investigar, verificar y localizar lo que requiere criterio. Preservar su composición, identidad, jerarquía visual y ergonomía. No reinterpretar como dashboard administrativo. La referencia es vinculante para el trabajo de diseño, no para inventar datos ni para ampliar permisos.

El agente debe registrar el trabajo en el ciclo/blueprint vigente según el protocolo real de su workspace, obtener las aprobaciones que correspondan, revisar el diff, implementar de forma incremental y presentar evidencia a auditoría. No se autoriza por este documento la escritura de datos desde la UI. No marcar como verificados AC que no se hayan ejecutado. No fijar un número de ciclo o BLP para el trabajo del agente: debe resolverlo desde el contexto actual del núcleo.

## 2. Base y alcance exactos

Base: ZIP entregado `arqux-workspace-ui-C1B.zip`, directorio `C1-A-visual-v031/`. El ZIP contiene frontend, `SNAPSHOT/snapshot.json`, `dist/` y reportes, no el código Python del listener. El reporte `REPORTE-C1B.md` describe `/api/snapshot` y el envelope `{tool, ok, data}` con `data.live===true`. El código `src/app.mjs` confirma `GET /api/snapshot` con `X-Arqux-Token` y el bootstrap por query `token`. Se conserva este contrato; no se crean endpoints, servicios, dependencias de runtime ni procesos adicionales. El parche es de frontend; no modifica CORTEX, handlers, lock, dispatcher, permisos ni la CLI Python.

`src/v5/app.mjs` es el port de la V5 entregada: incluye las siete áreas, fuentes y confianza, comparación, detalle de proyecto/ciclo/BLP/tarea, identidades, sesiones, aprendizaje, trazabilidad, incidencias, navegación por pestañas, historial, búsqueda, favoritos, inspector, relaciones y modo concentración. `src/v5/model.mjs` valida el contrato antes de reemplazar la fuente activa. El modelo parte del snapshot generado por el build de C1B; no duplica el JSON del HTML ni fabrica filas. El módulo V5 no invoca `buildData` de V4 porque ese modelo contiene filas ilustrativas y otro esquema de IDs; queda aislado para poder comparar y revertir sin afectar el frontend legado.

## 3. Aplicación del parche

Desde el directorio de código **que contiene `package.json`, `src/`, `styles/` y `SNAPSHOT/`**, no desde la raíz del repositorio si es distinta:

```bash
# guardar estado de trabajo según el protocolo y revisar cambios locales
# ruta absoluta al archivo recibido, sin asumir la ubicación del repo
PATCH=/ruta/al/arqux-c1b-v5.patch
git apply --check "$PATCH"
git apply "$PATCH"
npm run test:v5
npm run build:v5
```

No forzar aplicación si falla `--check`. En caso de divergencia: identificar cambios, trasladar por hunk respetando lo más reciente y volver a probar. No sobrescribir archivos modificados localmente. No aplicar desde una raíz incorrecta. No editar `dist/` manualmente ni el archivo generado `src/snapshot.mjs`. `npm run build` sigue publicando el frontend anterior en `dist/index.html` y copia la vista V5 como `dist/workbench.html` para revisión offline. `npm run build:v5` publica V5 en `dist/index.html` y conserva `dist/legacy.html`. El mecanismo real C1B puede reescribir CSP solo en `/` o `index.html`: usar V5 como index al probar live; no dar por hecho que `/workbench.html` o `/legacy.html` tienen habilitado el transporte. No requiere cambiar el listener para servir otra instancia. Reversión de presentación: `npm run build` y volver a usar el mismo `dist/`. Reversión de código: `git apply -R --check "$PATCH"` y, solo tras validar que no destruirá cambios posteriores, `git apply -R "$PATCH"`; preferir revertir el commit controlado del agente.

## 4. Integración real (gate obligatorio en el entorno local)

1. Ejecutar los tests anteriores y conservar resultados. Lanzar el `arqux serve-ui` existente con su comando aprobado, `--static` apuntando al `dist/` V5, loopback y owner lock. No levantar un servidor paralelo de producción. El comando documentado en `scripts/verify-c1b.mjs` usa el entorno virtual local; adaptar únicamente rutas conforme a la instalación real.
2. Abrir URL de bootstrap local con token válido, sin imprimir ni copiar el token en evidencias. V5 lo conserva en memoria y retira el parámetro de la URL antes de renderizar. No lo persiste en storage, cookies o enlaces. Tras recargar página (F5) se necesita bootstrap nuevamente para lectura viva; sin token se visualiza snapshot claramente rotulado. El control ↻ permite actualizar dentro de la sesión, mediante el mismo GET. No hay polling ni auto-refresco oculto. El modo offline de revisión requiere servir recursos estáticos localmente (módulos ES); el HTML de referencia autónomo es distinto de esta distribución modular.
3. Confirmar CSP efectiva tanto de cabecera HTTP como meta: `script-src 'self'`, sin `unsafe-eval`, sin scripts inline, `connect-src 'self'` en vivo y `none` en offline. La V5 usa estilos inline para dimensiones gráficas como C1B; no relajación de script. Sin CDN, telemetría, destinos remotos o fetch adicionales. Si el servidor no reescribe CSP como declara el reporte, bloquear promoción y corregir el contrato de publicación por la vía gobernada, no desactivar CSP.
4. Verificar envelope real y las colecciones. El adaptador exige timestamp válido, objetos principales, arrays, IDs únicos y ámbito ARQUX para `cycles/blps/tasks/events`, conforme al esquema del snapshot y al detalle ARQUX que describe C1B. Atributos de alcance explícitos distintos se rechazan, no se atribuyen a ARQUX. Si el backend real devuelve variantes (por ejemplo scope multi-proyecto, IDs con otros tipos o arrays omitidos), ajustar con evidencia de payload sanitizado y pruebas, **sin convertir ausencias en ceros ni crear filas**. No rechazar datos válidos por un supuesto del prototipo: formalizar versión/contrato del esquema. Si la colección pasa a multi-proyecto, ampliar IDs compuestos y navegación de cada proyecto antes de aceptarla; no mezclar scopes. No inferir correspondencias por nombre.
5. Probar éxito, 401, 403, caída, refresh válido y desaparición de una entidad. No hay merge con el snapshot: éxito sustituye el modelo completo; error conserva la última fuente válida con advertencia, nunca la anuncia como lectura actual. Los registros ausentes no son inexistencia comprobada. El backend sigue siendo autoridad de acceso, no esta validación superficial. La política de exposición del snapshot estático sanitizado es la misma de C1B; revisar separadamente qué información puede ser servida sin bootstrap en despliegue real.
6. Verificar que V5 representa al menos un ciclo vivo no incluido en el snapshot, que el cambio de cantidad de proyectos/BLPs se refleja en todas las vistas y que no aparece una prioridad horneada. Validar todos los espacios sobre el payload real, no únicamente inicio.
7. Ejecutar `npm run verify:c1b` desde su ubicación real y las pruebas Python originales. La verificación original requiere `arqux`, workspace y servidor real, ausentes del ZIP. Revalidar aislamiento, equivalencia HTTP/stdio, solo lectura, autenticación, allowlist, cierre, lock y singleton según ADR-002. El parche no implementa ni certifica elección de propietario entre MCP. No promover sin esos gates.

## 5. Reglas semánticas y visuales

| Aspecto | Directriz | Verificación |
|---|---|---|
| Fuente | Modo, timestamp, alcance y procedencia visibles; error explícito | Alternar congelado/vivo/error; inspeccionar fuente |
| Prioridad | Bloqueos operativos separados de deriva y salud | No convertir `issue` en decisión HUMAN; mostrar gates reportados |
| Proyectos | Registro, raíces y listados son conjuntos distintos; conservar padre cuando existe | Reconciliar sin escoger total arbitrario; navegar anidados |
| Ciclos | Secuencia ordinal, no cronología temporal inventada | Nuevo ciclo abierto visible; detectar cierre con tareas abiertas/bloqueadas |
| BLP | Estado, contrato y criterios solo donde el registro los sustenta | No asumir `BLP-004` en vivo; detalle por ID y ciclo |
| Tareas | ID compuesto por proyecto/ciclo/tarea | Colisiones de ID local no sobrescriben registros |
| Evidencia | Actor anonymous no atribuido; no inventar hash o fecha | Registro crudo accesible desde inspector/fuente |
| Sesión | Ventana elapsed no equivale a tiempo productivo | `total_seconds=null` no se convierte en 0 |
| Indicadores | Total reportado separado de suma, nulos visibles, barras por magnitud | `222` estados vs `215` total del snapshot (incluye cancelled) sigue discrepante |
| Comparación | Escala propia por métrica; sin ranking de productividad | Cambiar proyectos con métricas parciales |
| Ergonomía | Pestañas e historial por contexto, búsqueda y favoritos, foco y preview | Recorrer búsqueda→tarea→otra pestaña→regreso |
| Seguridad | Solo GET local autenticado; escape de textos, sin mutaciones | Revisar CSP y pruebas XSS de UI con payload sanitizado adverso |

Detalle: el snapshot contiene 24 filas de proyecto, 18 ciclos, 9 filas BLP y 5 tareas. Los agregados pueden ser mayores y no equivalen al contenido individual. La suma BLP incluye cancelled (190+1+3+16+1+11 = 222 frente a 215), a diferencia de la primera descripción sin cancelados. No presentar un porcentaje de avance del proyecto a partir de esos estados. El comparador expresa magnitudes reportadas, no productividad.

## 6. Entregables y pruebas de aceptación de la promoción

- Código fuente modular, build reproducible y rollback; no desplegar automáticamente. Preservar v5 de referencia como artefacto de diseño, no como fuente runtime.
- Tests del adaptador: datos faltantes, colisiones, alcance, envelope, autenticación, sustitución total y CSP. `npm run test:v5`.
- Prueba de navegador reproducible `python tests/browser-v5.py` (Playwright/Chromium opcionales para desarrollo; no son dependencia runtime). Embebe los recursos únicamente para pruebas y simula el GET; no acredita CSP/HTTP real. `CHROMIUM_PATH` puede señalar el binario disponible.
- Suite heredada: en el ZIP original `npm test` falla en `tests/v4.test.mjs` por importación inexistente de `blockedBP`/`focusBP`. La ejecución de base arrojó 17 pass, 1 fail; con el parche 24 pass, 1 fail. El fallo se reproduce sin el parche y no se ocultó. Corregir la desalineación test/modelo de V4 en un cambio separado con evidencia; no eliminar el test ni convertirlo en un resultado exitoso artificialmente. `npm run check:offline` heredado también debe revisarse porque su patrón considera cualquier `fetch` (incluso el GET local ya presente en C1B) un fallo: separar auditoría de ausencia de tráfico externo y transporte same-origin autorizado, sin debilitar el control.
- Capturas 1440×900, 1280×800, 390×844 y claro/oscuro del build real; contrastar con referencia visual V5. Probar navegación solo teclado, foco, lectura asistida, zoom del navegador 200%, tablas sin overflow de página y contraste. Verificar las interacciones reales con usuario; no declarar conformidad WCAG por estos tests.
- Migración de rutas: V5 usa sus propios fragmentos `#p:ARQUX`, `#cycle:ARQUX/...`, etc. No se ha implementado compatibilidad integral con bookmarks de V4 `#/e/...`. Antes de la promoción, definir traducción canónica y probar enlaces previos o comunicar explícitamente cambio. Los datos de navegación/favoritos son volátiles; no se introduce almacenamiento persistente sin autorización.
- Concurrencia y tamaño: medir render/carga/refresh del payload vivo y casos extremos; V5 renderiza las filas disponibles, sin paginación/virtualización de todas las vistas. Implementar según medición, mantener integridad y no truncar silenciosamente. Validar modelo de detalle de otros proyectos según endpoints disponibles; V5 presenta métricas de todos los proyectos pero inventarios individuales ARQUX según esquema actual.
- Auditoría Heimdall: seguridad, semántica y evidencia. Revisión final del Arquitecto con demo funcional. Sin aprobación no retirar legacy ni declarar C1B/V5 completados.

## 7. Resultado de la ejecución de este parche

Realizado sobre copia exacta del ZIP: build V5 correcto; 7/7 tests nuevos; 15 rutas offline y 13 rutas sobre respuesta viva simulada; filtro, búsqueda, pestañas, favoritos y comparador probados en Chromium; 401 con advertencia explícita; sin errores JavaScript en esos recorridos. El entorno de prueba bloquea navegación HTTP loopback del navegador, de modo que se utilizó el harness con recursos embebidos y respuesta simulada. No se ejecutó el listener Python ni se verificó el contrato real HTTP/CSP, la equivalencia stdio, singleton, rendimiento o accesibilidad completa. Todas son condiciones de promoción, no certificaciones de este parche.
