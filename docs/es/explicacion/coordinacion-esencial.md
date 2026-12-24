---
doc_type: explanation
status: informative
version: 1.0.2
verified: 2026-12-24
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Explicación · Informativo · ArqUX 1.0.2</sub></p>
<!-- /DOC-BRAND -->

# Coordinación esencial: sesión simple, timelog y evidencia

ArqUX coordina el trabajo de una persona con agentes **desde el primer día**, sin
necesidad de abrir salas, contratar un servicio ni configurar orquestación adicional.
La unidad nativa es la sesión `SES`: reúne identidad, actividad, decisiones y
evidencia verificable en archivos locales gobernados. Las salas de trabajo
(`ROOM`, `RUN`, asignaciones y workers) son una **extensión adicional y opcional**
que se apoya sobre esa misma base, no un requisito para coordinar.

## Qué hace ArqUX en cada sesión, desde el primer día

| Elemento | Handler o comando real | Qué garantiza |
|---|---|---|
| Sesión `SES` | `session.status`, `session.resume`, `session.close` | Una referencia de sesión activa por ejecución, con estado verificable, reanudación y cierre gobernado; el cierre no borra el historial. |
| Timelog nativo | `SESxxx_*.cortex` con bloques `TLG/ACT/RCV/PRJ`; `timelog.query` | Un único archivo CANVAS por sesión, escrito por handlers: identidad `TLG`, intervalos `ACT`, recibos `RCV` y proyecciones `PRJ`. Consulta de actividad y tiempos sin cronómetro externo ni base de datos. |
| Identidad del agente | `identity.get` | El contrato conductual y el rol se resuelven desde la sesión activa; la identidad del transporte es solo respaldo declarado. Nunca se suplanta a otra persona ni se toma autoridad por flag. |
| Ciclo, blueprint y tarea | `cycle.read`, `blueprint.read`, `task.read` | El trabajo se enmarca en un objetivo de ciclo, un blueprint con criterios verificables y tareas con evidencia concreta antes de cerrarse. |
| Memoria de trabajo | `cortex.checkpoint` / `WRK:current` | Persiste el estado de trabajo en `brain.cortex` al final de cada turno para reanudar exactamente donde se dejó, entre sesiones y entre agentes. |
| Evidencia verificable | `evidence.list`, `evidence.read` por MCP; `arqux evidence export` por CLI; `seal_sha256` | Consulta y lectura de eventos de evidencia mediante handlers MCP; para un paquete exportable se usa `arqux evidence export --out bundle.cortex` por línea de comandos, **no un handler MCP**. El comando exige `--out`; si existen campos `visibility:private`, exige además `--redact-private` o `--allow-raw` (mutuamente exclusivos) y bloquea la exportación sin uno de ellos. El sello `seal_sha256` permite comprobar la integridad del paquete sellado. |
| Retención | `session.retention` (modalidad `preview` por defecto) | Selecciona solo sesiones `closed` y muestra qué se archivaría antes de aplicar; el timelog permanece intacto y resoluble, sin poda automática. |

La exportación de evidencia es una acción de CLI con compuerta de privacidad: no
se ofrece como acción libre de condición ni como parte de una vista de solo lectura.

## Cómo comprobarlo en cinco minutos

1. **Reanuda o inicia tu sesión**: `session.status` muestra la referencia activa,
   el agente y el archivo de timelog; si no hay sesión abierta, `session.resume`
   reanuda la sesión vigente bajo la identidad correspondiente.
2. **Lee la actividad registrada**: `timelog.query` devuelve los bloques `TLG`,
   `ACT`, `RCV` y `PRJ` de esa sesión, con inicio, fin y estado.
3. **Consulta la evidencia**: `evidence.list` enumera eventos verificables y
   `evidence.read` abre uno por su identificador.
4. **Si necesitas un paquete exportable**, ejecuta en terminal
   `arqux evidence export --out bundle.cortex`. Si el paquete contiene campos
   `visibility:private`, elige `--redact-private` (omitirlos) o `--allow-raw`
   (incluirlos literalmente para auditoría); ambas opciones son excluyentes y
   sin ninguna de las dos el comando se bloquea.
5. **Cierra la sesión** con `session.close` cuando termines el trabajo; para
   revisar archivado de sesiones antiguas usa `session.retention` en `preview`.

Después del cierre quedan intactos el timelog `SESxxx_*.cortex`, los eventos de
evidencia, el `brain.cortex` con `WRK:current` y las anclas de gobernanza. Cerrar
una sesión no borra ni reescribe la actividad: solo marca el fin de la sesión.

## Cuándo añadir una sala de trabajo

**Regla de oro: si la sesión simple resuelve el objetivo, no se abre sala.**

| Objetivo | Forma recomendada | Evidencia que controla | Cuándo escalar a sala |
|---|---|---|---|
| Dirigir un agente en un proyecto, retomar al día siguiente | **Sesión simple** | `SES`, timelog `TLG/ACT/RCV/PRJ`, `WRK:current`, `session.close` | No escalar |
| Verificar qué hizo el agente y conservar la decisión | **Sesión simple** | `evidence.list`/`evidence.read`, `arqux evidence export --out` (CLI, con compuerta de privacidad), `seal_sha256`, `cortex.checkpoint` | No escalar |
| Archivar o retirar sesiones antiguas sin perder timelog | **Sesión simple** | `session.retention` (`preview` → `apply`) | No escalar |
| Varias personas o agentes conversando con actor visible | **Sala (adicional)** | `ROOM`, `room.message_send`/`room.message_list`, `seq`, encabezado ⬡ | Solo si hace falta presencia concurrente |
| Relevo formal con dueño, lease y worker externo | **Sala (adicional)** | `RUN`, `assignment.*`, `arqux room-worker` con RUN preexistente | Solo con autorización y RUN previo |

Una `ROOM` añade conversación con participantes y orden `seq`; no sustituye al
timelog ni a la evidencia nativa. `arqux room-worker` exige un RUN preexistente
creado por la autoridad gobernante y contexto de actor verificado.

## Qué NO cambia al abrir una sala

- La **identidad** sigue siendo la misma: se resuelve en ArqUX, nunca desde un
  mensaje ni desde una bandera del cliente.
- Las **anclas durables** siguen siendo las mismas: decisiones, handoffs,
  asignaciones y evidencia permanecen en ArqUX; ninguna decisión vive solo en el chat.
- El **timelog y la evidencia nativa** no cambian: la sala no crea otro registro
  de tiempo ni reemplaza `evidence.list`/`evidence.read`.
- **Sin secretos en el chat ni en la sala**: no se escriben claves, tokens ni
  rutas privadas. El transcript del canal de la herramienta queda en el harness;
  el transcript canónico de la sala vive en ArqUX.

## Enlaces

- [Canon de coordinación](./../especificacion/coordinacion-canon.md) · [English canon](../../en/especificacion/coordinacion-canon.md)
- [Coordinación en el portal y retención de sesiones](./coordinacion-ui.md) · [Coordination in the portal](../../en/explicacion/coordinacion-ui.md)
- [Worker de ROOM harness-agnóstico](./room-worker.md) · [Harness-agnostic ROOM worker](../../en/explicacion/room-worker.md)
- [Versión en inglés de esta ficha](../../en/explicacion/coordinacion-esencial.md) · [Índice de documentación](../README.md) · [Documentation index](../../en/README.md)

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.2 · Coordinación esencial · verificado 2026-12-24 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
