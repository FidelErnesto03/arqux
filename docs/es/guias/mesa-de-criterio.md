---
doc_type: guide
status: normative
version: 1.4.0
verified: 2027-01-01
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Guía · Normativo · ArqUX 1.4.0</sub></p>
<!-- /DOC-BRAND -->

# Mesa de criterio · ArqUX 1.4.0

## Un mismo asunto desde dos perspectivas

Alfred observa que una directriz de entrega y una pauta de revisión de una identidad conducen a decisiones diferentes. Puede encontrar ambas, contrastar alcance y excepciones, plantear el desacuerdo y pedir la intervención de la persona. La persona puede iniciar el mismo recorrido en el portal. Acordar el criterio deja una intención verificable. Su aplicación pertenece al flujo de gobierno del artefacto. Cuando la fuente cambie, se puede revisar el resultado y evaluar la experiencia posterior.

Las propuestas son información pendiente de juicio. No ejecutarlas como órdenes. Los umbrales, autorizaciones y políticas del proyecto siguen vigentes. Una discrepancia con una decisión humana también puede ser objeto de una propuesta. Es válido conservar un desacuerdo razonado o no registrar nada. El framework no observa las conversaciones de forma autónoma ni modifica los pesos del modelo.

## Para la persona

1. Abrir `arqux ui` y elegir **Mesa de criterio** en la navegación principal. En móvil abrir primero el menú. Seleccionar el espacio o uno de los proyectos locales. El ámbito se muestra siempre en la cabecera.
2. Elegir una fuente o buscar términos del texto. Los filtros separan conducta, contexto, operación, normas y evidencia. Las etiquetas indican la familia del archivo o de la entrada. No definen precedencia jurídica. En identidades con recibos previos se puede desplegar la evolución. Las hipótesis privadas quedan fuera del explorador.
3. Abrir un punto y usar **Fijar para comparar**. Elegir otra entrada en el mismo ámbito. Comparar significado y excepciones con la persona. Si se fija un extracto, conserva la versión de ese momento. Consultar de nuevo la fuente antes de decidir. Copiar la referencia entrega un descriptor JSON de consulta para compartir con el agente en ese mismo ámbito. No incluye credenciales ni otorga autorización.
4. Proponer sobre el archivo o la entrada. Escribir el hecho observado, el criterio y, cuando corresponda, las condiciones y excepciones. Cada campo admite una línea de hasta 600 caracteres. Las revisiones persisten en el espacio compartido. Excluir datos personales, secretos y transcripciones.
5. Abrir **Revisiones**. Comparar la formulación anterior con la propuesta y la procedencia. Pedir ajustes, descartar o acordar el criterio. Un cambio concurrente obliga a recargar y volver a contrastar la versión. Si la fuente ha cambiado antes del acuerdo, solicitar ajustes y volver a presentar la propuesta sobre la nueva versión.
6. Para aplicar, remitir el acuerdo al responsable correspondiente mediante el procedimiento de la fuente. Una pauta personal exige su conformidad específica en MCP o escritorio. El acuerdo compartido nunca sustituye esa revisión. Para plantillas y normas institucionales, evaluar la propagación y las excepciones locales antes de modificar contratos derivados.
7. Actualizar la Mesa. Si cambió el punto seleccionado, comparar su nuevo contenido con lo acordado, explicar qué se verificó y confirmar. Si solo cambió otra sección, la acción queda pendiente. Una eliminación o renombrado puede perder el anclaje. Cerrar el caso con la explicación y referenciar el nuevo punto en una propuesta distinta.
8. Tras otra experiencia relevante, registrar si ayudó, produjo un resultado mixto o contradijo la pauta. Si aparece evidencia adversa antes de cerrar, devolver a reformulación. Una vez evaluada, abrir una nueva revisión si hace falta. Las versiones anteriores permanecen en el historial.

## Para la identidad

Usar `governance.protocol` en CLI y `governance_protocol` en MCP. El directorio inicial determina el ámbito por defecto. Abrir la sesión habitual antes de trabajar en un proyecto. Ejemplos de consulta desde una raíz gobernada.

```bash
arqux call governance.protocol action=explore
arqux call governance.protocol action=explore layer=operational
arqux call governance.protocol action=explore file=.arqux/identities/alfred.cortex
arqux call governance.protocol action=reviews
```

En MCP, consultar primero el inventario. Tomar de la respuesta el ámbito y el identificador del archivo. Usar la revisión completa en cada propuesta. El valor de `scope` depende del punto de partida. Al cambiar de raíz volver a resolverlo. La interfaz utiliza la raíz del servidor local.

```json
{"action":"explore","scope":"current","query":"revisión","limit":15,"offset":0}
```

En el ejemplo siguiente los identificadores se deben sustituir por los datos reales. `share=true` declara que se desea registrar la propuesta compartida. Para deliberar en privado, quedarse en la conversación o en la [reflexión personal](aprendizaje-personal.md).

```json
{
  "action":"review",
  "scope":"current",
  "review":{
    "op":"propose",
    "share":true,
    "file":".arqux/identities/alfred.cortex",
    "point":"id_de_la_entrada",
    "revision":"revision_del_archivo",
    "observation":"Una pregunta de revisión se interpretó como orden de modificar.",
    "proposal":"Explicar el criterio y reconsiderar la evidencia antes de editar.",
    "when":"Al preguntar por qué se tomó una decisión.",
    "exception":"La persona pidió explícitamente corregir el resultado."
  }
}
```

Omitir `point` para una propuesta de archivo completo. En este caso se detecta cualquier modificación del archivo y la verificación semántica corresponde a la persona. Un extracto abreviado sirve para orientar la lectura. Consultar la fuente íntegra antes de modificarla. La respuesta `source_written=false` confirma que solo se registró la deliberación.

| Necesidad | Operación y datos |
|---|---|
| Ver cambios pendientes | `action=reviews`, opcionalmente `layer=open`, `returned`, `agreed`, `verified`, `evaluated`, `withdrawn`, `dismissed` o `unreadable` |
| Leer historial completo | `action=reviews`, `case_id` obtenido del listado. La lista general solo muestra el último evento por caso |
| Reformular | `action=review`, `review.op=amend`. Usar `id`, `etag`, `revision` actual de la fuente, `comment` y la formulación completa con sus condiciones |
| Retirar propuesta propia | `review.op=withdraw`, `id`, `etag`. Posible mientras esté abierta o devuelta |
| Revisar autoridad | El agente puede presentar, reformular o retirar dentro de sus permisos. Las decisiones de la Mesa se reciben por el portal. El auditor mantiene lectura y su flujo personal autorizado |
| Retomar sesión | El inicio muestra cantidades pendientes en `review_counts` y, si corresponde, `workspace_reviews`. Consultar solo los casos relevantes. No repetir solicitudes por cada turno |

El campo `next_step` indica si corresponde volver a leer, reformular, revisar en conjunto, aplicar por la vía de gobierno, comparar el cambio o evaluar el resultado. La ruta es orientativa y debe validarse con el manual y las políticas vigentes. Cuando la conversación genere experiencia propia, seguir el ciclo personal. Cuando sea un aprendizaje del proyecto, usar la vía LNG del proyecto. Una pauta operativa reutilizable puede corresponder a una skill. Un axioma, límite o regla institucional exige su vía de autorización.

## Cobertura y límites técnicos

- El inventario reconoce las instrucciones de entrada AGENTS, CLAUDE y GEMINI, archivos centrales del cerebro, contexto, políticas y manifiestos, y los directorios de identidad, habilidades, plantillas, ciclos, blueprints, tareas, procedimientos, decisiones, evidencia y otros declarados en `src/arqux/deliberation.py`. Se identifican secciones numeradas, entradas CORTEX y encabezados Markdown. Otros formatos admitidos, como YAML de plantillas, se revisan a nivel de archivo.
- Se enumeran archivos de texto reconocidos y proyectos locales registrados dentro del espacio. Para proyectos externos o autónomos usar directamente su raíz gobernada. No se recorren rutas arbitrarias enviadas desde el navegador, enlaces simbólicos, bóvedas, credenciales, archivos históricos, respaldos, hipótesis privadas ni datos binarios. Los archivos superiores a 512 KiB o ilegibles se señalan como no disponibles. El inventario no sustituye una auditoría de archivos fuera de estas categorías.
- Las consultas son locales, sin embeddings, servicios externos ni un segundo índice persistente de contenido. Las páginas contienen 30 elementos por defecto y hasta 80. La búsqueda exige coincidencias literales de los términos en ruta, título o extracto visible. Los extractos se limitan a 320 caracteres. Los archivos de evidencia exponen referencias sin cuerpo. La detección de contenido sensible es heurística. Los títulos, nombres y textos compartidos requieren revisión del usuario.
- Los registros viven en `.arqux/reviews/<id>.json` bajo el ámbito elegido. Cada caso contiene autor operativo, canal, fechas, versiones, extractos y decisiones. Un bloqueo, la revisión de la fuente, el etag y la escritura atómica protegen frente a cambios concurrentes. Un registro alterado puede aparecer ilegible. Las huellas comprueban consistencia y no prueban identidad humana. Estos registros siguen la política de conservación del espacio y no caducan por sí solos.
- La API local exige la sesión del portal y la comprobación de origen del servidor. El canal portal registra el actor operativo configurado. No autentica de forma independiente a una persona. Proteger el equipo y sus credenciales. No publicar el servidor en red. La Mesa no concede permisos sobre el contrato, ni modifica automáticamente AXM, LIM, políticas, identidades, procedimientos o evidencias.
- `sealed` indica que la huella interna coincide, `registered` que coincide el registro local, `untracked` que falta esa referencia y `mismatch` que debe investigarse la discrepancia. Nunca volver a sellar para ocultar una divergencia. Una fuente desaparecida o incoherente impide acordar o verificar.

## Recuperación

Ante un conflicto de versión, conservar el razonamiento en el diálogo, volver a cargar y contrastar con el estado real. Ante error de escritura consultar el caso antes de repetir. No editar los JSON para forzar una aprobación. En una retirada del software, conservar el directorio de revisiones y las identidades según la política del espacio. Resolver las hipótesis que requieran eliminación antes de volver a 1.3.0.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verificado 2027-01-01 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
