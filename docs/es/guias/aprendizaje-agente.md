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

# Aprendizaje agéntico en ArqUX 1.4.0

Una identidad puede conservar lo que aprende de una conversación, incluso si no hubo tarea, proyecto o error. Cada pauta vigente vive en el contrato de la identidad del workspace, en `.arqux/identities/<id>.cortex`, sección `$6 LEARNING`. Su entrada `SKL:behavior_<clave>` acompaña a la identidad entre proyectos. Las pautas orientan el criterio y admiten excepciones. Las facultades, los límites y las decisiones de impacto mantienen su gobierno habitual.

## Conversar, proponer y decidir

1. Al comenzar, retomar o cambiar de identidad, consultar `identity.get` con el identificador activo explícito. Revisar `guidance`, el contenido del contrato y las excepciones. Descartar las pautas del interlocutor anterior. Una lectura de otra identidad permite inspeccionar su contrato y no confiere su autoría.
2. Ante una experiencia significativa, explicar qué se observó, qué se infiere y qué se propone hacer distinto. Si varias identidades participaron, cada una formula su interpretación. Puede concluir que aún no hay nada que conservar.
3. Consultar el historial vigente antes de elegir una clave. Solicitar una vista previa del cambio. Revisarla con el usuario en su idioma. Si hay un malentendido, reformular. Evitar transcripciones, secretos, sesgos atribuidos al usuario y datos exclusivos de un proyecto.
4. Pedir revisión mediante MCP. La persona debe ver el texto exacto, el motivo, la identidad, las condiciones, las excepciones y el alcance. La vista previa, una felicitación, el silencio, el rol de gobernador y una petición general de aprender jamás constituyen conformidad.
5. Tras la aceptación, verificar el evento y releer `identity.get`. Comunicar qué cambió y qué permanece pendiente por identidad. Ante rechazo o cancelación, detenerse. Para corregir, presentar de nuevo la propuesta completa solo cuando corresponda.
6. En una experiencia posterior contrastar el resultado con la hipótesis. Si pierde utilidad, proponer acotarla, sustituirla o retirarla. Evitar una regla permanente por cada incidente.

## Un ejemplo reproducible

Ejemplo ficticio para Alfred en un workspace inicializado. Los nombres de herramientas MCP usan guion bajo. La notación de los handlers utiliza puntos. La prosa del contrato sigue la convención inglesa de IDENTITY-CORTEX. El agente explica la interpretación en el idioma de la persona antes de presentar el texto que se conservará.

```json
{
  "destination": "identity",
  "agent_id": "alfred",
  "action": "add",
  "name": "celebrations",
  "lesson": "Acknowledge the celebration before discussing pending work.",
  "cause": "A shared greeting was meaningful in its own right.",
  "when": "A personal greeting or a shared milestone",
  "exception": "Address an explicit urgent request first.",
  "review": false
}
```

Enviar a `identity_record`. El resultado muestra la propuesta con `written=false`. Para solicitar conformidad se reenvía el contenido con `review=true`. La segunda petición genera su propio evento y presenta su propio contenido íntegro al usuario. El código de la vista previa nunca es un permiso. El formulario se crea en el servidor. El cliente debe pedir una respuesta humana explícita, con la casilla inicialmente desmarcada. Solo guardar cuando el canal independiente devuelve aceptación afirmativa.

| Operación | Datos |
|---|---|
| Alta | Identidad activa, clave inédita, pauta, motivo y condiciones opcionales |
| Corrección | `action=replace`, misma clave, `revision` igual al evento vigente y nueva formulación completa, incluidas condiciones que se quieran conservar |
| Retiro | `action=retire`, clave, `revision`, `lesson` anterior exacto y `cause` con el motivo del retiro. Omitir `when` y `exception` |
| Lectura | `identity_get` con `agent_id` explícito devuelve pautas y eventos. El contrato completo incluye el motivo |
| Proyecto | Omitir `destination` mantiene la vía LNG anterior. Requiere `lesson`, `cause` y `prevention` |

La clave admite una letra minúscula inicial y hasta 47 caracteres adicionales entre letras minúsculas inglesas, dígitos y guiones bajos. Una sola línea por campo. Máximos de 320 caracteres para la pauta, 180 para el motivo y 160 para cada condición. No se aceptan llaves ni caracteres de control. No incluir información privada aunque supere los controles de formato. La propuesta completa debe caber en el contrato de 12 288 bytes y 200 líneas. No se elimina contenido para hacer espacio.

## Canal de conformidad y límites

- En el entorno del servidor MCP, `ARQUX_BEHAVIOR_REVIEW=mcp` es la opción predeterminada. Requiere un cliente de confianza con formularios MCP de elicitación que muestre íntegramente el mensaje y deje la decisión a la persona. Si el cliente delega la respuesta al modelo o acepta automáticamente, no utilizar ese canal.
- Para un servidor local con sesión gráfica y Python con Tk, configurar explícitamente `ARQUX_BEHAVIOR_REVIEW=desktop` al iniciar el servidor. El proceso de revisión usa el mismo Python instalado en modo aislado y se abre en el escritorio del servidor. No usar en servidores remotos sin acceso de la persona a esa pantalla. Si el canal elegido falla, se cancela la operación. No hay sustitución automática por otro canal.
- El límite es de 180 segundos por revisión. La CLI devuelve solo una propuesta agéntica. Ningún argumento de herramienta acepta el cambio por la persona. Cerrar la ventana, rechazar y agotar el tiempo preservan la identidad.
- El servicio de revisión está autorizado exclusivamente para la pauta propia. Los auditores nominales conservan sus restricciones de escritura, incluido el sello de Heimdall. El perfil genérico de rol no es un agente. Cuando `session.bootstrap` está restringido por registrar PULSE, usar `identity.get`.
- El proceso de revisión confía en el cliente o escritorio y en el sistema operativo local. El registro demuestra la respuesta recibida por el servidor. No acredita biométricamente al usuario ni protege contra un proceso con acceso irrestricto al mismo directorio. Conservar las protecciones y la autenticación del despliegue. La revisión de este flujo no reemplaza la de las rutas preexistentes de edición o elevación contractual.
- El cambio de identidad en espera, sin proyecto y sin contenido de relevo, dura en la ejecución MCP actual. Al reiniciar, seleccionar nuevamente la identidad. La pauta guardada sí sobrevive al reinicio. Las sesiones vinculadas a proyecto siguen usando el relevo existente.

## Diagnóstico y recuperación

| Resultado | Conducta |
|---|---|
| `REVIEW_DECLINED` | No insistir. No hay cambio |
| `HUMAN_REVIEW_UNAVAILABLE` | Revisar capacidades del cliente o escritorio. No registrar la pauta por otro mecanismo |
| `IDENTITY_MISMATCH` o `STALE_REVIEW` | Confirmar identidad y ejecución. Volver a leer antes de solicitar una nueva revisión |
| `ALREADY_CURRENT`, `NAME_CONFLICT` o `STALE_REVISION` | Consultar la entrada vigente. Una repetición idéntica no duplica el resultado |
| `CAPACITY_REACHED` | Proponer una consolidación o retiro con aprobación, sin aumentar el presupuesto |
| `IDENTITY_SHADOWED` | El proyecto tiene un contrato homónimo. Aclarar qué contrato se carga antes de continuar |
| `SIGNED_IDENTITY`, `INVALID_INTEGRITY` o `INVALID_IDENTITY` | Revisar firma, estructura, ID, estado y sello. No regenerar sellos para ocultar corrupción |
| `WRITE_VERIFY_FAILED` o `RECOVERY_REQUIRED` | Inspeccionar evidencia y copia anterior. En el segundo caso detener cambios hasta reconciliar el estado |

Cada revisión aceptada deja un recibo técnico en `.arqux/behavior-audit/<evento>.json`, sin cuerpo de la conversación. Guarda identificadores, operación, huellas de las versiones, canal y fecha. Los estados son `approved`, `applied` y `rolled_back`. Con proyecto se intenta emitir PULSE adicional. Comprobar `pulse` si se requiere esa evidencia. Cuando una interrupción deja solo `approved`, contrastar la huella del contrato con `before` y `after` antes de reintentar. Una discrepancia requiere revisión humana. Las copias de respaldo pueden contener pautas retiradas y deben respetar la política de retención del workspace. Si `cortex.restore_backup` restaura una identidad cuyo respaldo cambia pautas `SKL:behavior_`, exige rol governor, `approve_behavior=true`, `behavior_reason` y `authorization_ref`, y deja recibo en `.arqux/behavior-audit/`; no usarlo para aprender, solo para recuperar un contrato conocido.

## Actualizar desde 1.3.0

La instalación no sobrescribe identidades del usuario ni importa lecciones antiguas. Los contratos locales válidos admiten la vía nueva sin reemplazar su `learning_policy`. Revisar instrucciones locales personalizadas si todavía dicen que toda experiencia pertenece a un proyecto. Comparar la skill distribuida con la instalada y reconciliar los cambios por la vía gobernada de skills. Si existe una prohibición institucional explícita, resolverla antes de solicitar la pauta. No copiar las plantillas sobre identidades evolucionadas. Cuando se trate de una antigua LNG con atribución dudosa, revisar la evidencia y proponer individualmente el aprendizaje correcto sin borrar el original.

## Cómo aprender sin interrumpir la conversación

La reflexión comienza cuando hay algo que explicar. Una corrección, un acierto inesperado, una objeción que cambia el curso del trabajo o una excepción repetida son buenas oportunidades. En una tarea rutinaria puede bastar con seguir trabajando. En cada caso distinguir el hecho observado, la interpretación propia, otra explicación plausible y una acción que permita comprobar la diferencia. La identidad propone la síntesis. ArqUX aporta el contexto y tramita las decisiones.

**Ejemplo de diálogo**

> Alfred — Cuando me preguntaste por qué elegí esa solución, empecé a modificarla. Creo que interpreté tu pregunta como una orden. ¿Te serviría que primero explicara mi decisión?
>
> Usuario — Sí, y si sigues teniendo razones para defenderla, quiero escucharlas.
>
> Alfred — Voy a distinguir una pregunta de una orden. Cuando cuestiones una decisión, explicaré la evidencia, revisaré mi posición y mantendré el criterio si sigue siendo válido. Si pides un cambio explícito, lo trataré como tal.

En este intercambio el aporte del usuario cambia el criterio. La propuesta final incorpora la posibilidad de sostener un desacuerdo. Explicar en el idioma de la conversación cómo se reflejará en el contrato. Mostrar el texto final exacto solo al cerrar esa deliberación. Ante una objeción al formulario, la persona puede escribir una corrección y enviarla. En MCP completar el campo de corrección y enviar la respuesta del formulario. En el escritorio usar «Devolver para corregir». Una corrección presente incluso con la casilla marcada devuelve `REFORMULATE` y `written=false`. Cancelar el formulario descarta la respuesta. Volver al diálogo antes de formular una nueva revisión.

### Consultar, comparar y comunicar

Ejecutar `identity_get` en el workspace o el proyecto con el identificador activo. Si se desea revisar la evolución general, omitir las dos frases opcionales.

```json
{
  "agent_id": "alfred",
  "view": "reflection",
  "situation": "A design decision was questioned.",
  "interpretation": "Never change a decision when asked to explain it."
}
```

- Esta consulta no archiva la situación ni la interpretación. Admite 360 y 320 caracteres respectivamente. La identidad puede mantener la hipótesis en la conversación actual sin registrar nada en ArqUX. La retención del chat depende de su cliente.
- `active_matches` muestra hasta cinco coincidencias y señala posibles excepciones y tensiones. `active_index` enumera las claves. `compare` muestra hasta seis pares que conviene revisar. El algoritmo compara palabras normalizadas y da más peso a las condiciones de aplicación. Las diferencias de negación son indicios. Una paráfrasis, una traducción o una ironía pueden escapar a esos criterios. Leer el contrato completo al valorar significado y contradicciones.
- Al iniciar en un proyecto se prioriza su foco. Al reanudar o cambiar de identidad se usa el resumen disponible. El resumen presenta hasta tres pautas y un índice de todas. Los empates mantienen el orden del archivo. En una conversación sin foco, aportar el tema al consultar la vista de reflexión.
- Para hablar de evolución, describir qué cambió, qué experiencia motivó el cambio y qué sigue sin comprobarse. `history` resume hasta doce operaciones aplicadas con eventos y fuentes. `history_total` indica la cantidad total. `outcomes` cuenta evaluaciones por revisión vigente. `reconsider` muestra cuáles recibieron algún resultado mixto o contrario. No atribuir intenciones, reconstruir conversaciones ausentes ni afirmar mejora por el número de aprobaciones.

### Conservar una incertidumbre solo cuando valga la pena

Si la próxima sesión necesita retomar una hipótesis, acordar primero con la persona el contenido mínimo y el plazo. Ejemplo de `identity_record` para conservar siete días una pregunta sobre la actuación propia.

```json
{
  "destination": "identity",
  "agent_id": "alfred",
  "action": "defer",
  "name": "explain_choices",
  "lesson": "I may treat questions about my decisions as edit requests.",
  "cause": "I revised a design before explaining the evidence.",
  "retain_days": 7,
  "review": true
}
```

El máximo es de ocho hipótesis pendientes por identidad. El plazo se elige entre 1 y 30 días. Las hipótesis aparecen exclusivamente en `pending_not_guidance` de la vista de reflexión del titular dentro de este flujo. No participan en las pautas activas ni en su orden. Al retomar la conversación consultarlas una vez y elegir solo las que tengan relación. Conservar una duda no autoriza su aplicación.

El texto provisional reside en un archivo local sin cifrar en `.arqux/behavior-pending/`, sujeto a permisos del sistema. `arqux backup` excluye esta carpeta y la verificación de doctor sugiere `.arqux/behavior-pending/` en `.gitignore`; mantener la misma exclusión en sincronizaciones externas para que la caducidad sea local. El plazo se calcula en UTC desde la preparación de la revisión. Vencido el plazo, deja de recuperarse. La eliminación física se realiza en la siguiente consulta de reflexión de esa identidad. No hay un servicio en segundo plano. El recibo técnico permanece. No introducir datos sensibles ni transcripciones. En una máquina compartida, revisar previamente el aislamiento del directorio.

Para descartarla, usar `action=discard`, su misma clave, `pending` con la referencia y el motivo en `cause`. Para transformarla en pauta, enviar una nueva propuesta con la misma clave, `pending` y el texto final. El formulario muestra la hipótesis que se eliminará. Cada resolución requiere conformidad. Si aparece `cleanup_required=true`, consultar de nuevo y revisar la eliminación del archivo. El recibo aplicado impide que vuelva a usarse. Una referencia vencida, resuelta o ajena no se acepta.

### Contrastar resultados

Ante una oportunidad posterior, comparar la acción realizada, lo que se esperaba y el resultado observado. El simple uso de una pauta no prueba su eficacia. Para conservar una evaluación usar la revisión vigente devuelta por el contrato. Reemplazar los identificadores de muestra de los ejemplos por los eventos actuales.

```json
{
  "destination": "identity",
  "agent_id": "alfred",
  "action": "assess",
  "name": "explain_choices",
  "revision": "evento_vigente",
  "outcome": "mixed",
  "cause": "Explaining helped, but I kept explaining after an explicit change request.",
  "review": true
}
```

`helped`, `mixed` y `contradicted` indican un resultado favorable, mixto o contrario. Se muestra el motivo a la persona y se guarda únicamente la categoría vinculada a la revisión con metadatos. Cada confirmación representa una observación, por lo que se debe evitar reenviar una ya confirmada. Un resultado contrario invita a revisar la pauta sin desactivarla. Si la interpretación cambió, proponer una corrección de la pauta y sus excepciones. La revisión nueva empieza sin evaluaciones atribuidas. La historia previa continúa en los recibos.

### Consolidar con espacio limitado

`bytes_free` y `lines_free` muestran el espacio restante. `capacity_warning` se activa por debajo de 800 bytes o tres líneas libres. Dos experiencias pueden respaldar un solo criterio. Conservar excepciones relevantes y ensayar la propuesta mentalmente sobre cada situación original antes de presentarla. Si las situaciones son incompatibles, mantenerlas separadas.

```json
{
  "destination": "identity",
  "agent_id": "alfred",
  "action": "consolidate",
  "name": "explain_choices",
  "sources": {
    "explain_choices": "evento_de_explain_choices",
    "listen_first": "evento_de_listen_first"
  },
  "lesson": "Listen first. Explain the evidence, reconsider it, and defend a choice if it still holds.",
  "cause": "Both experiences concerned how I respond to a challenge.",
  "when": "A decision is questioned.",
  "exception": "Act on explicit change requests within delegated authority.",
  "review": true
}
```

La revisión muestra las dos a seis pautas originales y la nueva. Puede reutilizarse una clave incluida o elegirse otra libre. El servicio comprueba todas las revisiones y calcula el espacio del resultado final antes de escribir. Si una fuente cambió, volver a leer. Las pautas originales dejan de estar vigentes únicamente tras la aprobación y verificación del conjunto.

### Una sola decisión para cambios relacionados

Se pueden adjuntar hasta tres operaciones adicionales mediante `changes` a un alta, sustitución, retiro, evaluación o consolidación. Cada elemento aporta sus propios datos y omite destino, actor, identidad, ruta y revisión humana. Todas las operaciones pertenecen a una identidad y deben usar claves disjuntas. Las hipótesis y su resolución se revisan individualmente. Si el formulario resulta demasiado largo se devuelve `REVIEW_TOO_LONG`. Se puede corregir, separar o descartar la propuesta. No hay aceptación parcial silenciosa.

```json
{
  "destination": "identity",
  "agent_id": "alfred",
  "action": "add",
  "name": "questions",
  "lesson": "Explain my choice when asked why.",
  "cause": "A question was mistaken for an edit request.",
  "changes": [
    {
      "action": "add",
      "name": "disagreement",
      "lesson": "State the remaining disagreement and supporting evidence.",
      "cause": "The user wants to hear a defensible alternative."
    }
  ],
  "review": true
}
```

Comprobar `written`, `verified`, `identity_changed` y `cleanup_required`. Una evaluación o una hipótesis aprobada puede devolver `written=true` e `identity_changed=false`. Informar con precisión qué quedó vigente y qué sigue abierto. El mecanismo no modifica los pesos del modelo ni observa conversaciones por su cuenta. La iniciativa y la interpretación corresponden a la identidad activa que utiliza el protocolo.

## El perfil del usuario

Las mismas pautas pueden describir a la persona con la que se trabaja, no solo al agente. El artefacto `.arqux/users/<usuario>.cortex` (`usage:"user-profile"`) conserva las preferencias y protocolos del usuario del sistema operativo con idéntica revisión humana, sellado y namespaces separados (`user-pending/`, `user-audit/`); `arqux quickstart` puede sembrarlo con un mínimo de preguntas al inicializar el workspace. El detalle está en la [guía del perfil de usuario](perfil-usuario.md).

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verificado 2027-01-01 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
