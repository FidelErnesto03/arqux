---
doc_type: canon
status: normative
version: 1.4.0
verified: 2026-12-29
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Canon · Normativo · ArqUX 1.4.0</sub></p>
<!-- /DOC-BRAND -->

# Línea de producción de blueprints — canon del ensamblaje gobernado

**Estado:** canon vigente · primera edición, destilada de SERVER-CORE CYCLE-05
(11 blueprints; 10 ejecutados extremo a extremo por la línea completa).
**Carpeta:** `docs/es/especificacion/` — responde *"¿cómo ejecuta un ensamblaje
de agentes un blueprint completo sin que ninguna parte pueda mentir sola?"*.
La coordinación base en `coordinacion-canon.md`; el aprendizaje que alimenta
este canon en `aprendizaje.md`; los workers de sala en `../explicacion/room-worker.md`.

---

## §0 Procedencia — de dónde viene este canon

Este canon no prescribe una teoría: **codifica una dinámica ya ejecutada y
medida**. Toda regla descansa sobre evidencia del ciclo origen; las correcciones
adoptadas al cerrar el ciclo se marcan `[derivada]` — son norma nueva, no
práctica observada.

Evidencia base (SERVER-CORE CYCLE-05, sesión SES023):

| Dimensión | Medida |
|---|---|
| Blueprints por la línea completa | 10 (BLP-001, BLP-003…BLP-011) + 1 roadmap documental (BLP-002) |
| Commits en `main` | `128569d … e403e00` — uno por blueprint, cada uno tras sello CA |
| Ventana de ejecución | ~3 h 10 min del primer al último commit de la cadena |
| Volumen | +9 130 / −307 líneas en 31 archivos |
| Batería por sello | 152 → 171/171 unittest + 14/14 browser smoke |
| Revisión | 27 veredictos firmados (9 blueprint × 3 lentes); ~70 ítems de rework |
| Gobernanza | ~500 eventos PULSE; 9 asignaciones + 9 ejecuciones cerradas limpias |
| Cierre de ciclo | `would_close=true` sin warnings; sello `37cc24a` |

> **Nota de conteo honesta:** 10 blueprints publicados, pero 9 ASN/RUN y 27
> veredictos — **BLP-001 corrió antes de que existieran la maquinaria de sala y
> el protocolo de triple lente** (blueprint bootstrap del ciclo); la línea
> formal cubre BLP-003…BLP-011. BLP-002 fue roadmap documental sin slice de
> código.

La lección madre del ciclo quedó elevada a axioma de identidad
(`AXM:service_complete_not_cableable`, en alfred y jarvis, con
`evidence_ref` a la lección origen): *un servicio de dominio completado no es un
contrato cableable* — los read contracts faltantes se declaran como
entregables explícitos del blueprint, no se descubren en ejecución.

## §1 Anatomía de la línea de producción

**Norma:** todo blueprint ejecutado por el ensamblaje recorre la línea
completa. Ninguna etapa es opcional; el orden no se altera; cada etapa produce
un artefacto verificable que consume la siguiente. Las compuertas **§2a**
citadas abajo son una convención del formato de blueprint: decisiones de
autoridad marcadas en su sección 2 que detienen la línea hasta que el
Arquitecto resuelve.

```puml
@startuml activity
' @name: linea_produccion_s1_pipeline
' @description: Etapas de la linea de produccion de un blueprint
' @category: process
' @tags: blueprint,assembly,governance
' @version: 1.0.1

|Gobernador|
start
:lectura y mapeo del blueprint;
:crear asignacion ASN;
|Brazo|
:aceptar asignacion (ASN open);
|Gobernador|
:crear y activar RUN con lease;
|Brazo|
:implementa el slice;
note right: informe con tests, desviaciones, residuos
|Gobernador|
:verify-before-done;
note right: bateria re-corrida, diff verificado, frescura chequeada
|Brazo|
:firma de tareas con evidencia;
|Gobernador|
:corpus CONTEXT.md;
fork
  :Heimdall: amenazas y compuerta CA;
fork again
  :Hypatia: coherencia y fidelidad;
fork again
  :Seshat: consilio del artefacto;
end fork
:registro de veredictos;
:adjudicacion: lista unica de rework;
|Brazo|
:aplica rework;
|Gobernador|
:re-verifica diff y bateria;
:fold-in del blueprint;
:sello CA citando evento PULSE del veredicto;
:complete, commit, push;
:cierre de maquinaria;
stop
@enduml
```

| # | Etapa | Actor | Entrada | Salida verificable |
|---|---|---|---|---|
| 1 | Lectura y mapeo | Gobernador | blueprint (lint) | mapa shorthand→real de contratos; compuertas §2a detectadas |
| 2 | Maquinaria | Gobernador + Brazo | scope del blueprint | ASN `open`; RUN activo con lease |
| 3 | Ejecución | Brazo | brief + checkout real | slice + batería + informe contractual |
| 4 | Verify-before-done | Gobernador | informe del brazo | batería re-corrida físicamente + diff contrastado |
| 5 | Firma de tareas | Brazo | §14 del blueprint | cada tarea `completed` con evidencia |
| 6 | Corpus | Gobernador | diff + informe | `CONTEXT.md` del ciclo de revisión |
| 7 | Triple lente | 3 revisores | corpus + brief por lente | 3 veredictos firmados |
| 8 | Registro | Gobernador | veredictos | eventos PULSE bajo la identidad de cada lente |
| 9 | Adjudicación | Gobernador | veredictos | lista única consolidada de rework |
| 10 | Rework | Brazo | lista adjudicada | diff de rework + batería intacta |
| 11 | Fold-in | Gobernador | lista de fold-in (Seshat) | secciones del blueprint al estado observado |
| 12 | Sello CA | Gobernador | veredicto del lente de seguridad | CA `verified` con evidencia |
| 13 | Publicación | Gobernador | sello | `blueprint.complete` → commit → push |
| 14 | Cierre de maquinaria | Brazo + Gobernador | push confirmado | ASN `done`; RUN `closed` |

### Reglas duras de la línea

- **L-01 Separación de poderes.** Quien implementa no publica; quien publica no
  implementa; quien juzga no toca código. Los roles los ocupan **principales
  distintos** — agentes o ejecuciones separadas: reutilizar o conmutar una
  misma identidad entre roles dentro de un blueprint **anula el sello** (la
  separación por etiqueta de rol sin separación de principal es
  auto-autorización). Sin excepciones.
- **L-02 Verify-before-done.** Ninguna tarea se firma contra el informe del
  brazo: se firma contra la batería re-corrida por el gobernador sobre el
  checkout real, incluyendo **chequeo de frescura del artefacto de prueba**
  `[derivada]` (§7.1).
- **L-03 Compuerta CA.** Solo el veredicto del lente de seguridad sella los
  criterios de aceptación. Los demás lentes informan; no sellan.
- **L-04 Rework único.** Todas las notas de todos los lentes se consolidan en
  una sola lista adjudicada. Jamás se devuelve rework por goteo.
- **L-05 Fold-in obligatorio.** El blueprint termina describiendo lo
  construido (observado), no lo propuesto. Toda desviación queda escrita en el
  contrato.
- **L-06 Commit post-sello.** `blueprint.complete` solo después del sello CA;
  commit inmediato tras complete; push tras commit. La cadena
  veredicto→sello→complete→commit→push no se rompe ni se reordena. El sello CA
  **cita el evento PULSE del veredicto del lente de seguridad**: el registro
  del veredicto precede al sello (§4) — un sello sin evento de veredicto
  previo no es sello.
- **L-07 Un commit por blueprint.** El working tree del brazo se publica como
  unidad; ningún commit mezcla dos blueprints.

## §2 Roles y sus canones

**Detección de límites:** los "no hace" de cada rol se instrumentan por
atribución — el diff del working tree se contrasta en verify-before-done, el
commit lo firma la identidad gobernante y cada veredicto queda registrado en
PULSE bajo la identidad del lente que lo emitió.

### §2.1 Gobernador

La identidad gobernante de la sesión (p. ej. alfred).

- **Hace:** lectura y mapeo del blueprint, detección de compuertas §2a,
  despacho del brazo, verify-before-done, construcción del corpus, registro de
  veredictos, adjudicación, fold-in, sello CA, complete, commit, push, cierres
  de maquinaria, informes de estado al Arquitecto.
- **No hace:** implementar el slice del blueprint. En CYCLE-05 el gobernador
  tocó el working tree solo para verificación física — cero implementación.
- **Autoridad:** adjudica desviaciones shorthand→real, decide qué notas de
  lente entran a rework (toda MED+ entra; LOW/INFO por criterio documentado),
  escala compuertas al Arquitecto.

### §2.2 Brazo (ejecutor)

La identidad ejecutora (p. ej. jarvis), encarnada en un subagente persistente
que dura el ciclo — la persistencia da velocidad y contexto acumulado.

- **Hace:** implementar el slice, correr la batería, aplicar rework, firmar sus
  tareas.
- **No hace:** commitear, pushear, sellar CA, completar blueprints.
- **Contrato de informe** (obligatorio en cada entrega): conteo de la batería
  y cómo se corrió; archivos tocados; **desviaciones shorthand→real
  declaradas**; **residuos declarados**; cobertura por criterio de aceptación.

### §2.3 Lentes (revisores)

Cada lente revisa el mismo corpus con un brief propio y firma su veredicto
**bajo su propia identidad y canon** — la opinión tiene procedencia auditable.

| Lente | Canon | Forma del veredicto |
|---|---|---|
| Heimdall | Amenaza primero: exfiltración de datos, authz por request, input no confiable, compuerta de criterios | `SHIP` / `SHIP-WITH-NOTES` / `NO-SHIP` + veredicto por CA (`PASS`/`FAIL`) |
| Hypatia | Fidelidad: ¿el render es proyección fiel del contrato? ¿el documento dice lo que el código hace? | `COHERENT` / `COHERENT-WITH-NOTES` / `INCOHERENT` + notas numeradas |
| Seshat | Consilio del artefacto: género documental, deriva propuesta→observada, lista de fold-in | `CLEAN` / `CLEAN-WITH-NOTES` / `DIRTY` + lista explícita de fold-in |

Los veredictos se registran en PULSE bajo la identidad del lente y el ancla de
tarea del ciclo — nunca bajo la identidad del gobernador. La convergencia de
lentes independientes sobre el mismo defecto (observada al menos tres veces en
el ciclo origen) es señal de revisión real, no ruido.

### §2.4 Maquinaria de sala

Extensión opcional y probada sobre la sesión simple
(`coordinacion-esencial.md`): el gobernador crea la `ASN`
(`assignment.create {session_ref, title, objective, owner_agent}`); la
identidad del brazo la acepta (`assignment.accept` → `open`). El `RUN` es la
unidad de ejecución con lease: `run.create {session_ref, identity_id,
assignment_id}` exige la ASN ya `open`; `run.activate` ata el lease y
`run.heartbeat` lo renueva durante las etapas largas (la revisión triple
excede el lease típico). Cierre: `assignment.complete {evidence}` por el
brazo tras el push; `run.close` por el gobernador después.

### §2.5 Arquitecto

- **Compuertas de autoridad:** cualquier decisión marcada §2a en el blueprint
  (p. ej. ¿esta superficie es customer-facing?) detiene la línea hasta su
  decisión registrada. La línea elige preguntar antes que adivinar.
- **Elevaciones de aprendizaje:** LNG→KNW/AXM solo con aprobación explícita.
- Adjudicación de última instancia sobre lo que el gobernador no resuelve.

## §3 Gramática de honestidad — especificación

**Norma:** la superficie entregada nunca afirma más de lo que el contrato
sostiene. El dialecto emergió durante el ciclo por micro-decisiones
consistentes; aquí se codifica como contrato.

### Léxico

| Marca | Semántica | Uso obligado |
|---|---|---|
| `pendiente` | capability o contrato aún no entregado | label honesto — nunca error, nunca affordance |
| `service-only` | servicio de dominio existe pero sin read contract cableado | la vista/listado declara el estado |
| `entregado · sink sintético` | entrega local sin sink real configurado | toda mención de `delivered` en render |
| `Certificación: no` | los estándares son referencia de práctica, no certificación | permanente, **fuera de toda rama de estado** — se renderiza incluso en error/vacío/denegado |
| `sin cabeza válida` | cadena local sin head verificable | estado honesto, no error |
| `ref-<sha256[:16]>` | referencia opaca a evidencia | jamás path/URL crudo en render |
| `UNVERIFIABLE` | no verificable con lo disponible → fail-closed | nunca como error, nunca como éxito |
| `verificación inválida` + `pill bad` | mismatch de integridad (hash/firma) | rojo — divergencia deliberada respecto a `warn`: el mismatch de integridad es señal roja |

### Reglas de estado

- **E-1 Estados tipados obligatorios:** loading / empty / error / denied /
  session-expired, más los estados de dominio del blueprint.
- **E-2 Capability-off:** negación tipada (p. ej. `CAPABILITY_DENIED`) o
  `pendiente`, según lo declare el contrato del blueprint; la vista siempre
  lleva rama defensiva de pendiente.
- **E-3 Cero affordances falsas:** mutación no cableada ⇒ POST→404; ningún
  formulario, botón o enlace que prometa una acción inexistente.
- **E-4 Lo no verificable se dice:** `certification=false` explícito y
  permanente; publish time honesto (no `verified_at` inventado); un estado que
  el dominio no puede probar se hace estructuralmente irrenderizable (p. ej.
  `verified` degrade a `unverifiable` en el servicio, no solo en la vista).
- **E-5 Paridad de render:** las vistas admin comparten helpers/tablas con las
  vistas de miembro — el mismo dato se muestra igual en ambas superficies
  (paridad byte-idéntica probada en el ciclo origen).
- **E-6 Propagación `[derivada]`:** las marcas de honestidad sobreviven a toda
  proyección del mismo dato — render, exportación, feed, payload de API. Un
  estado sintético o pendiente que se serializa sin su marca es afirmar de
  más: el consumidor de la exportación leería lo que la vista jamás diría.

## §4 Protocolo de revisión — corpus y veredictos

**Norma:** la revisión corre sobre un corpus explícito, no sobre el repo
entero ni sobre la memoria del brazo.

### Contrato del corpus (`CONTEXT.md` vivo, re-escrito por blueprint)

1. Repo + commit base + cómo obtener el diff exacto.
2. Batería declarada: conteo y **cómo correrla** (entorno, contenedor,
   servicio, patrón de archivos).
3. Slice entregado, archivo por archivo, con rangos de línea.
4. Hard rules del blueprint — las reglas literales del contrato.
5. Contexto de decisión (compuertas §2a resueltas, semántica de datos).
6. Desviaciones declaradas por el brazo.
7. Residuos declarados.

### Forma del veredicto

Cada lente devuelve: (a) veredicto global; (b) veredicto por criterio de
aceptación cuando aplique; (c) hallazgos numerados con severidad
(`BLOCKER/HIGH/MED/LOW/INFO`) y `archivo:línea`; (d) para Seshat, la lista de
fold-in. El gobernador registra los tres veredictos en PULSE.

### Regla de frescura `[derivada]`

El corpus declara el conteo de la batería y su origen; el gobernador lo
contrasta contra su propia corrida antes de firmar. La discrepancia 139≠171
del ciclo origen (imagen de test stale) es el precedente: una salida verde
sobre un artefacto viejo no es verificación — es decoración.

## §5 Adjudicación y fold-in

**Adjudicación:** el gobernador resuelve toda divergencia y toda nota de lente
con rationale explícito.

- **Shorthand→real** (el blueprint nombra algo que el checkout real nombra
  distinto): siempre declarada en el informe del brazo, siempre reflejada en
  el fold-in. Ejemplos del ciclo: `time`→`created_at`,
  `get_conformance`→`list_instance_conformance`.
- **Divergencia justificada** (`pill bad` vs `warn`; `CAPABILITY_DENIED` vs
  `pendiente`): se acepta con razón documentada; la razón queda en el
  blueprint.
- **Notas LOW/INFO:** entran a rework si el costo es cero o mejoran la
  honestidad; si no, se documentan como residuales en §10/§11 del blueprint.

**Fold-in:** tras el rework, las secciones del blueprint se reescriben al
estado observado — §1/§3 si cambió el alcance; §5/§6 con los nombres reales de
los contratos; §8 con las tablas observadas; §9 con el diseño operativo real;
§10/§11 con riesgos y residuales. La lista de fold-in de Seshat es la fuente
autoritativa de qué secciones tocar.

## §6 Maquinaria operativa — esquema probado

Convención de nombres: los handlers se citan en la notación del registro
(`run.create`, `assignment.complete`); la superficie de herramientas MCP los
expone en snake_case (`run_create` ≡ `run.create`).

Por blueprint:

1. `blueprint.claim` — el blueprint pasa de `ready` a `in_progress`; sin este
   paso `blueprint.task` no firma.
2. `assignment.create {session_ref, title, objective, owner_agent}` por el
   gobernador → `assignment.accept` por la identidad del brazo → `open`.
3. `run.create {session_ref, identity_id, assignment_id}` — exige la ASN ya
   `open` → `run.activate` ata el lease.
4. Compuertas §2a resueltas **antes** de reclamar la primera tarea;
   `blueprint.task` a `in_progress`/`completed` (únicos estados válidos);
   `completed` exige evidencia.
5. Lease: `run.heartbeat` renueva en etapas que exceden el TTL — la revisión
   triple lente es la más larga.
6. Cierre: `assignment.complete {evidence}` por el brazo tras el push
   confirmado; `run.close` por el gobernador después.

Reglas de sala observadas: `client_msg_id` en cada mensaje, mentions cuando
corresponda, orden de turno respetado. Preflight obligatorio `[derivada]`
antes del primer uso de un handler no probado: `handler.how_to` (o
`handler.list` para descubrirlo) — nunca asumir la firma.

## §7 Incidentes y auto-reparación — catálogo

**Norma:** todo incidente de proceso termina en (a) corrección aplicada y
(b) convención documentada — nunca en workaround silencioso.

| # | Incidente | Detección | Reparación | Convención vigente |
|---|---|---|---|---|
| 7.1 | Imagen de test stale: la verificación reportó 139 tests de un build viejo; el conteo real era 171 | Discordancia entre el informe del brazo y la corrida del gobernador | Rebuild de imagen + re-verificación | `[derivada]` L-02 incluye chequeo de frescura: contrastar conteo esperado vs observado y edad del artefacto |
| 7.2 | Pool de redes Docker agotado (cada red consumía un /16) | Fallo al levantar compose | Override en `/tmp` con un /24 libre | Los overrides de laboratorio viven en `/tmp`, jamás commiteados |
| 7.3 | Fricción de schema MCP (decenas de `INVALID_ARGS`) | Errores repetidos en enums/params | Corrección en caliente por handler | `[derivada]` Preflight `handler.how_to` antes del primer uso |
| 7.4 | Reglas de sala (client_msg_id, mentions, turno) | Rechazos de protocolo | Ajuste de práctica | §6 recoge la regla probada |
| 7.5 | Frontera del working tree entre blueprints | Riesgo de mezclar dos BLP en un commit | Resolución A/B documentada | L-07: un commit por blueprint |
| 7.6 | Compuerta §2a: customer-facing sí/no | Ambigüedad de alcance | Línea detenida → decisión del Arquitecto (E0117) | Escalar antes que adivinar; la etapa 1 detecta compuertas |
| 7.7 | Learning engine propone elevaciones con placeholders que su propio validador rechaza | Dry-runs `rejected` | Elevación manual gobernada por `identity.elevate` | Las elevaciones llevan `evidence_ref` a la lección madre y aprobación del Arquitecto |

## §8 FODA destilado y matriz de correcciones

Las correcciones de la matriz final son **norma vigente** de este canon; el
FODA es su evidencia, no una sección retrospectiva libre.

| Fortalezas | Oportunidades |
|---|---|
| Pipeline reproducible con verificación independiente en cada etapa | Este canon: la ceremonia probada convertida en contrato portable |
| Separación de poderes efectiva (implementador ≠ publicador ≠ juez) | Extracción a skill operativa una vez validado el canon en un ciclo real |
| Gramática de honestidad consistente en 9 superficies | Propagar el léxico §3 a superficies mutantes cuando exista V-02 |
| Revisión que cambia código (~70 ítems, MEDs de seguridad pre-merge) | El corpus `CONTEXT.md` como plantilla institucional (§10.2) |

| Debilidades | Amenazas |
|---|---|
| Verificación casi envenenada por artefacto stale | Deuda mutante: toda escritura futura requiere doble control V-02 |
| Fricción de schema y de protocolo de sala | Divergencia sintético↔real en consumidores que lean el rótulo de más |
| Contexto concentrado en un solo brazo | Fragilidad de laboratorio (Docker local; sin CI probado) |
| Coreografía serial (~40–50 % del tiempo) | Sobre-venta del alcance si se lee el nombre del ciclo sin sus exclusiones |

| Debilidad o amenaza | Corrección adoptada en este canon |
|---|---|
| Artefacto de test stale | Regla de frescura en L-02 y §4 |
| Fricción de schema | Preflight `handler.how_to` (§6, §7.3) |
| Concentración de contexto | Informe contractual §2.2 + corpus §4 — el conocimiento vive en artefactos, no en el agente |
| Coreografía serial | Aceptada como costo del sello; paralelismo solo en lentes y lecturas |
| Deuda mutante | Toda mutación diferida declara su dependencia en el propio blueprint |
| Laboratorio frágil | Falla de infra = limitación de evidencia, nunca falsedad (regla vigente) |
| Cuello de autoridad | Las compuertas §2a se detectan en la etapa 1, no a mitad de línea |
| Elevaciones boilerplate | `identity.elevate` manual con evidencia y aprobación (§7.7) |
| Divergencia sintético↔real | Propagación de marcas a toda proyección del dato (E-6) |
| Sobre-venta del alcance | Exclusiones explícitas en §11 y declaradas en el manifiesto del ciclo — el nombre del ciclo nunca sustituye a sus exclusiones |

## §9 Checklists operativos

### Gobernador — antes de despachar el brazo

- [ ] Blueprint leído completo (lint); compuertas §2a listadas y resueltas o
      escaladas.
- [ ] Mapa shorthand→real construido contra el checkout real (firmas de
      servicios, nombres de campos, capacidades).
- [ ] Read contracts faltantes declarados como entregables §6
      (`service_complete_not_cableable`).
- [ ] `blueprint.claim` hecho; ASN creada y aceptada (`open`); `run.create` +
      `run.activate` con lease activo.

### Gobernador — verify-before-done

- [ ] Diff stat del working tree contrastado con el informe del brazo.
- [ ] Batería re-corrida físicamente **y** conteo contrastado con lo esperado
      (frescura: ¿corre el build vigente?).
- [ ] Desviaciones declaradas entendidas y pre-adjudicadas.
- [ ] Ninguna tarea se firma sin ese contraste.

### Brazo — contrato de informe

- [ ] Conteo de batería y comando exacto usado para correrla.
- [ ] Archivos tocados con rangos.
- [ ] Desviaciones shorthand→real numeradas.
- [ ] Residuos declarados (lo que queda honestamente pendiente).
- [ ] Cobertura por criterio de aceptación.

### Lentes — brief mínimo

- [ ] Ruta del corpus `CONTEXT.md` + comando del diff.
- [ ] Canon propio del lente + formato de veredicto esperado.
- [ ] Hard rules del blueprint citadas literalmente.
- [ ] Restricción: review sobre el corpus; ningún cambio de código.

### Gobernador — cierre

- [ ] Rework consolidado único devuelto al brazo (nunca por goteo).
- [ ] Diff del rework re-verificado; batería sigue en verde.
- [ ] Fold-in aplicado según la lista de Seshat.
- [ ] CA sellados solo con veredicto del lente de seguridad en verde, citando
      su evento PULSE.
- [ ] `complete` → commit (convención `CYCLE-NN BLP-NNN:`) → push →
      `assignment.complete` → `run.close`.

## §10 Anexos literales

### §10.1 Cadena veredicto→commit (extracto real del ciclo origen)

| Blueprint | Veredictos (PULSE) | Rework | Commit |
|---|---|---|---|
| BLP-009 audit+SIEM | Heimdall SHIP-WITH-NOTES 7/7 CA (E0405) · Hypatia (E0408) · Seshat (E0411) | 7/7 | `1f8860d` |
| BLP-010 trust/F13 | Heimdall SHIP 7/7 CA (E0450) · Hypatia (E0453) · Seshat (E0456) | 5/5 | `6fddc6f` |
| BLP-011 conformance | Heimdall SHIP-WITH-NOTES 7/7 CA (E0495) · Hypatia (E0498) · Seshat (E0501) | 8/8 | `e403e00` |

Cadena íntegra del ciclo: `128569d` BLP-001 · `ba7bb1c` BLP-003 · `2ea5ff1`
BLP-004 · `9e1b826` BLP-005 · `f3c6a32` BLP-006 · `e8cc6ba` BLP-007 ·
`af7ce1e` BLP-008 · `1f8860d` BLP-009 · `6fddc6f` BLP-010 · `e403e00` BLP-011.

### §10.2 Plantilla del corpus de revisión

```markdown
# BLP-NNN review corpus — <título del slice>

Repo: <ruta absoluta>
Base: <sha> (<contexto>). Diff: <cómo obtenerlo>
Battery: <conteo> (<origen>) — <cómo se corre: entorno, servicio, patrón>

## Slice delivered
- <archivo> <+líneas> (<rangos>): <contrato real entregado>
- …

## Blueprint hard rules (from contract)
- <reglas literales del blueprint>

## Decision context
- <compuertas resueltas, semánticas de datos no evidentes>

## Deviations declared (arm report — for fold-in adjudication)
1. <shorthand → real, con razón>

## Declared residuals
- <lo que queda honestamente pendiente>
```

### §10.3 Entrada PULSE de veredicto — forma literal

Los veredictos de lente se registran con `evidence.record` (`kind=note`,
`task_id` = ancla del ciclo, identidad de sesión = el lente). Forma real del
ciclo origen:

```text
E0450 | task:BLP-010 | lens:heimdall | verdict:SHIP | CA:7/7 PASS
E0498 | task:BLP-011 | lens:hypatia  | verdict:COHERENT-WITH-NOTES
```

Los eventos E-0382/E-0383/E-0384 del PULSE de este proyecto son el precedente
inmediato: tres lentes, tres identidades, un solo ancla (T-001, CYCLE-26).

## §11 Excepciones y límites

- **Alcance probado:** la línea se ejecutó sobre superficies read-only. La
  ruta mutante (escrituras con doble control V-02) es dependencia abierta —
  este canon no cubre ejecución de mutaciones.
- **Laboratorio:** la batería corrió en Docker local; CI no está probado. La
  regla de frescura mitiga, no elimina.
- **Un brazo por ciclo:** la persistencia del ejecutor da velocidad y contexto
  acumulado pero concentra el conocimiento — mitigado por el informe
  contractual y el corpus, no eliminado.
- **Compresión de la línea:** solo con autorización del Arquitecto y **nunca**
  por debajo de verify-before-done + **lente de seguridad** + sello CA +
  fold-in. Menos lentes es una degradación declarada, no una variante libre;
  sin el lente de seguridad la compuerta CA no existe (L-03).
- **El canon no sustituye los criterios de aceptación:** es el proceso que los
  hace verificables; el blueprint sigue siendo el contrato.

## Enlaces

- [Canon de coordinación](./coordinacion-canon.md) · [Coordinación esencial](../explicacion/coordinacion-esencial.md)
- [Motor de aprendizaje](./aprendizaje.md) · [Worker de ROOM](../explicacion/room-worker.md)
- [Canon del cerebro](./cerebro-canon.md) · [English version](../../en/especificacion/linea-produccion-canon.md)
- [Índice de documentación](../README.md)

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verificado 2026-12-29 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
