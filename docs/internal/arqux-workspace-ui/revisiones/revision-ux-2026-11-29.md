# Revisión de experiencia — ArqUX Workspace UI

Fecha: 2026-11-29. Alcance: recorrido experto de la instancia local V6, con datos vivos, Chromium mediante Playwright en 1440×900 y 390×844. Se abrieron Inicio, Mi intervención, ARQUX, Agentes, Conocimiento, Trazabilidad, Gobierno y Fuentes y confianza; se abrió la búsqueda con Ctrl+K. No es una prueba con participantes, lector de pantalla ni una auditoría exhaustiva de accesibilidad. Las cifras son una instantánea de la sesión.

## Diagnóstico

La aplicación tiene una identidad sobria, navegación reconocible, vistas por entidad y señales explícitas de lectura y cobertura. La mayor oportunidad es convertir la abundancia de indicadores y términos de gobernanza en respuestas a preguntas concretas: qué necesita atención, por qué, qué evidencia existe y adónde ir después.

## Hallazgos priorizados

1. **Recuperación de contexto (alta).** Al abrir se restauró como pestaña activa «Entidad no disponible», sin identificación de la entidad ni acción directa de recarga del ámbito; solo ofreció volver a Inicio. Preservar la referencia es útil, pero la recuperación debe mostrar nombre y ruta conocidos, causa diferenciada y acciones para reintentar o regresar al contenedor. Verificar restauración de proyectos anidados y sesiones sin credenciales.
2. **Atención antes que gráficas (alta).** Inicio presenta tres donas de proporción de señales y una explicación de que no equivalen a decisiones humanas; el usuario debe entrar a investigar para conocer casos. Proponer una lista breve de casos con entidad, causa disponible, ámbito y enlace, seguida por indicadores. No inferir decisiones cuando no hay evidencia.
3. **Alcance de búsqueda (alta).** Ctrl+K abre un diálogo y declara que busca entidades cargadas y documentos del proyecto actual, mientras el botón dice «Buscar todo». Alinear el nombre con el alcance real, mostrar ámbito y cobertura, distinguir búsqueda local de búsqueda global y ofrecer expansión explícita cuando exista soporte. Linear distingue búsqueda del workspace y filtro dentro de la vista: https://linear.app/docs/search
4. **Trazabilidad poco investigable (alta).** En la visita aparecen 200 registros parciales con filas «No suministrado» y «Detalle vía evidence.read». Agrupar las filas sin detalle y ofrecer lectura verificable por evento cuando exista, con estado de carga, error y procedencia. No afirmar que existe un detalle recuperable sin comprobarlo.
5. **Lenguaje y densidad (media).** «HUMAN», «governance», «partial», «brain PULSE» y nombres de handlers aparecen en vistas principales. Traducir estados y explicar conceptos en contexto; desplazar identificadores técnicos a Fuente o detalles. Los títulos largos de bloqueos ocupan mucho espacio: mostrar resumen legible, proyecto, ciclo y motivo conocido, con expansión.
6. **Móvil (media).** A 390 px no se observó desbordamiento horizontal de documento, pero las pestañas quedan parcialmente fuera de vista y las donas consumen una pantalla con etiquetas recortadas. Priorizar casos de atención, simplificar gráficos en pantallas pequeñas y dar acceso claro a pestañas ocultas. El toast sobre entidad indisponible cubrió parte del contenido.
7. **Conocimiento y actividad (media).** Conocimiento mostró 226 lecciones reportadas y un panel de 225; falta explicar si son lecturas de momentos o alcances diferentes. Agentes presenta rutas absolutas extensas de timelog y un conteo de agentes reportados; mostrar sesión, fecha, estado y autor conocidos, con ruta en detalle. Investigar la discrepancia antes de atribuirle causa.
8. **Acciones y orientación (media).** La app ofrece pestañas, atrás/adelante, favoritos y fuente. Consolidar nombres y pistas para que los controles con icono expliquen su acción; asegurar retorno al contexto y foco tras abrir o cerrar vistas. Atlassian describe componentes de navegación consistentes y soporte de accesibilidad: https://www.atlassian.com/blog/how-we-build/designing-atlassians-new-navigation

## Dirección propuesta

- Primera capa: decisiones confirmadas, bloqueos y calidad de datos separados, cada uno con siguiente paso y cobertura.
- Segunda capa: proyecto → ciclo → blueprint → tarea → evidencia, manteniendo ámbito y retorno en cada salto.
- Investigación: búsqueda con ámbito explícito, filtros visibles y vistas recuperables; Linear documenta filtros compartibles en URL: https://linear.app/docs/filters
- Accesibilidad: recorridos completos con teclado, lector de pantalla, zoom y usuarios reales antes de afirmar conformidad.
- Confianza: diferenciar datos actuales, parciales, desconocidos y errores en cada recurso, con detalle técnico bajo demanda.

## Límites y próximos pasos

Reproducir los hallazgos con datos controlados y en más de un proyecto; medir recorridos con personas, lector de pantalla y teclado; contrastar cada propuesta con la arquitectura y permisos existentes. Las capturas exploratorias de esta sesión están en /tmp/arqux-review-home.png, /tmp/arqux-review-project.png y /tmp/arqux-review-mobile.png y son temporales.
