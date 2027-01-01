---
doc_type: canon
status: normative
version: 1.4.0
verified: 2026-12-23
standard: "IDENTITY-CORTEX 1.0"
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

# Canon — IDENTITY-CORTEX 1.0 (`identities/*.cortex`)

**Estado:** canon normativo (ALFRED · CYCLE-24 · BLP-015 · 2026-12-23).
**Estándar:** `IDENTITY-CORTEX 1.0` — la visión de ArqUX de identidad
agéntica, implementada sobre el códec CORTEX 1.0 y alineada al eje de
permanencia de `SKILL-CORTEX 1.1` (GRADIENT-9) y del brain.
**Alcance:** `<workspace>/.arqux/identities/*.cortex` (y capa de proyecto
si existe), identidades nativas en `src/arqux/identities/*.cortex`.
**Autoridad:** este corpus ES es normativo; `docs/en/especificacion/identidad-canon.md`
es su espejo (no normativo).

---

## 1. Definición y nivel

Una **identidad** es el contrato conductual de un agente: quién es, para qué
sirve, cómo decide, qué no cruza, en qué es competente, cómo aprende y qué
perfil operativo personalizable ofrece. Es un artefacto CORTEX de **nivel 1**.

**Identidad vs perfil** (BLP-010, 2026-12-25): el canon distingue dos clases
de artefacto, ambas con el mismo layout IDENTITY-CORTEX:

- **`usage:"profile"`** — contrato de **rol**: qué significa ocuparlo (axiomas,
  límites y capacidades base del rol). Es plantilla conductual, **no una
  persona**: no se conmuta como actor principal ni lleva `default_agent`.
  Los perfiles nativos son `governor`, `executor` y `auditor` — este último
  es además el fallback sellado para transportes sin persona declarada.
- **`usage:"identity"`** — **persona** que instancia un perfil: nombre propio,
  carácter, `PRF` propio y canon especializado que **extiende** el perfil
  (nunca lo contradice). Declara el enlace explícito en `IDN` con
  `profile:"<rol>"`. Ejemplos: `alfred` instancia `governor`, `jarvis`
  instancia `executor`, `heimdall`/`seshat`/`hypatia` instancian `auditor`
  más su canon de escritura acotado.

La cadena queda: persona → perfil (canon del rol) → rol ACL de permisos → allowlist por canon.
Los permisos combinan el **rol base** (GOVERNOR/EXECUTOR/AUDITOR) con la **allowlist por identidad** (`IDENTITY_AUDITOR_ALLOW`), que concede exactamente las mutaciones declaradas por el contrato `.cortex` (cada entrada justificable por una sección AXM/KNW; p. ej. el ciclo de vida de sus propias asignaciones `work_kind=read`); el perfil `auditor` genérico permanece sellado. La identidad efectiva de una operación es la identidad activa de la sesión (`session.context.set`/`identity.switch`, `ctx.effective_agent`), con el actor del transporte como fallback; el campo `profile` es el eslabón declarativo entre contrato y rol.

Una identidad **NO es**:

- un registro de incidentes ni un archivo de conversaciones;
- documentación de implementación;
- un skill (el skill enseña un procedimiento; la identidad define al agente);
- estado vivo (`FCS`, `LNG` runtime, `WRK` están prohibidos por E023).

**Regla de oro:** la identidad es **contrato, no almacén**. Lo permanente
(quién es, para qué sirve, cómo decide, qué no cruza) queda arriba en el
layout; lo evolutivo (capacidades, aprendizaje, personalización) queda en
capas inferiores y solo evoluciona por canales gobernados.

---

## 2. Layout canónico — IDENTITY-CORTEX (8 secciones)

Toda identidad conforme tiene un sobre `$0` autosuficiente y exactamente
las siguientes secciones, en este orden, con el título tal cual:

| Sección | Título | Contenido MUST/SHOULD | Sigilos | Permanencia |
|---|---|---|---|---|
| `$0` | GLOSARIO | `$0:format{cortex:1.0, encoding:UTF-8}` + contratos de todos los sigilos usados | `*_contract` | sobre |
| `$1` | `IDENTITY` | `ARQX:artifact{level:1, usage:"identity|profile"}` + descriptor `IDN` | ARQX, IDN | contrato |
| `$2` | `PURPOSE` | misión, alcance, especialización y límites de dominio | DESC, IDN | contrato |
| `$3` | `AXIOMS` | principios conductuales no negociables | AXM | contrato |
| `$4` | `LIMITS` | límites duros con `scope`, `severity`, `status` | LIM | contrato |
| `$5` | `CAPABILITIES` | dominios de especialización/experticia | KNW | operativo |
| `$6` | `LEARNING` | política de aprendizaje y elevación supervisada | SKL | evolutivo |
| `$7` | `PERSONALIZATION` | perfil personalizable y eficiencia por rol | PRF | evolutivo |
| `$8` | `VALIDATION` | criterios de conformidad y verificación | SKL | contrato |

Reglas de forma:

1. `$0` es la primera sección; la línea `$0:format{cortex:1.0, encoding:UTF-8}`
   es la primera entrada (después de `$0`).
2. NO existen las variantes A/B ni secciones alternativas (`EXPERTISE`,
   `DESCRIPTION` como secciones independientes): `KNW` vive en `$5` y la
   descripción/misión en `$2`; el estilo vive en `PRF` (`$7`).
3. Cada sección tiene **al menos una entrada real**. No existe "no aplica",
   hueco o placeholder en una identidad conforme.
4. El título de sección se escribe exactamente como en la tabla (sin prefijos
   `§N:`, sin numeración extra).

---

## 3. Contratos de campos

### 3.1 `$0` — glosario autosuficiente

- Declara `$0:format` y un contrato por cada sigilo usado en el cuerpo
  (`ARQX`, `IDN`, `AXM`, `LIM`, `DESC`, `KNW`, `SKL`, `PRF`).
- La convención de nombres es `_contract` (prohibidos nombres cortos
  divergentes como los históricos de `alfred`).
- La identidad se copia aislada y debe resolver sus sigilos con su propio
  `$0`.
- Comentarios de glosario permitidos; `# status:` declara valores válidos si
  se usan.

### 3.2 `$1 IDENTITY`

Primera entrada: `ARQX:artifact{level:1, name:"<agent>", usage:"identity|profile", kind:"native|project|imported"}`.
Luego `IDN:<agent>` con:

- `name` (texto), `role` (texto), `group` (texto, **obligatorio**),
  `purpose` (texto), `master:"el Arquitecto"`, `version` (semver),
  `status` (`current|blocked|deprecated|planned`);
- `profile:"<rol>"` **obligatorio en `usage:"identity"`**: el perfil de rol
  que la persona instancia (`governor`, `executor`, `auditor`). No aplica a
  artefactos `usage:"profile"` — un perfil no instancia otro perfil;
- `default_agent:"true|false"` opcional;
- `edit:false` obligatorio en identidades read-only (p. ej. Heimdall).

`IDN` no embebe estilo ni perfil operativo: eso vive en `$7 PRF:profile`.

### 3.3 `$2 PURPOSE`, `$3 AXIOMS`, `$4 LIMITS`

- `$2`: una o más entradas `DESC` con misión/alcance/especialización; al menos
  `DESC:purpose`; `name`, `body`, `status`.
- `$3`: todas las entradas `AXM` del agente; `name`, `body`, `status`;
  incluye siempre la axioma `architect_first` (el usuario es "el Arquitecto")
  y las conductas propias del rol.
- `$4`: todos los `LIM` del agente; `name`, `limit`, `scope`, `severity`,
  `status`. Los límites del canon de Heimdall (`canon_writes_only_v2`,
  `no_plan_mutation`) y `edit:false` son invariantes.

### 3.4 `$5 CAPABILITIES`

- Entradas `KNW:*` con `name`, `topic`, `content`, `status`.
- `content` es la **fuente única** de la capacidad; el campo histórico
  `dominio` queda prohibido (duplicaba `content`).
- `KNW` aquí es contrato de capacidades, no conocimiento runtime; no se eleva
  automáticamente.

### 3.5 `$6 LEARNING`

- Entrada `SKL:learning_policy` (o `SKL:*` equivalente) que declara:
  - qué lecciones registra el agente (`identity.record` → brain `$8` LNG);
  - clasificación conductual/contextual/procedimental;
  - cuándo propone elevar (`identity.elevate` → `AXM`/`LIM`);
  - que la elevación exige **aprobación humana** del Arquitecto y nunca es
    automática;
  - que `KNW` de identidad no se eleva automáticamente.
- La identidad no guarda lecciones ni históricos.

### 3.6 `$7 PERSONALIZATION`

- Entrada `PRF:profile` con: `name`, `tone`, `language`, `verbosity`,
  `autonomy`, `output_profile`, `escalation`, `skills`, `context_budget`,
  `status`.
- Valores MUST de validación:
  - `language` ∈ `es|en` (idioma de interacción; la prosa del contrato es
    inglés);
  - `verbosity` ∈ `brief|normal|detailed`;
  - `autonomy` ∈ `standby|governed|delegated`;
  - `output_profile` ∈ `OUT-MIN|OUT-WORK|OUT-AUDIT|OUT-FULL|OUT-ERROR`.
- **Personalización acotada:** `PRF` es el único bloque personalizable por
  el Arquitecto; `AXM`/`LIM`/`IDN`/`KNW` son núcleo gobernado. La eficiencia
  del rol se hace explícita aquí (idioma, tono, verbosidad, autonomía,
  formato de salida, escalación, skills preferidas, presupuesto de contexto).

### 3.7 `$8 VALIDATION`

- Entrada `SKL:identity_validation` que declara los criterios verificables:
  layout `$0`–`$8`, `$0` autosuficiente, dialecto/`cortex.verify`, idioma,
  presupuesto, prohibiciones, y canales de mutación (`identity.elevate` para
  `AXM`/`LIM`, `identity.edit` para alta/edición y `PRF`).
- La compuerta se ejecuta con `tests/test_identity_cortex_conformance.py`.

---

## 4. Idioma, presupuesto y contenido prohibido

- **Idioma:** prosa y títulos en inglés (`AXM:agent_lang`). Los literales
  citables (p. ej. `"el Arquitecto"`, `"Arquitecto"`, comandos de voz) se
  conservan entre comillas como datos y en la allowlist del test. El idioma de
  interacción se declara en `PRF:language`, no cambiando la prosa del contrato.
- **Presupuesto:** cada identidad ≤ **12 288 bytes** y ≤ **200 líneas**.
  Medir antes/después; si no cabe, recortar prosa redundante; no elevar el
  presupuesto dentro de la BLP.
- **Contenido prohibido:** secretos, tokens, claves privadas, rutas
  personales absolutas (`/home/...`) y datos de sesión. `status` debe ser
  canónico (`current|blocked|deprecated|planned`).

---

## 5. Aprendizaje evolutivo y elevación

1. Cada lección de proyecto se registra en **brain `$8`** vía `identity.record` (LNG):
   `lesson`, `kind`, `cause`, `prevention`, `agent`.
2. La identidad conserva la política y las pautas personales aprobadas en `$6 LEARNING`. Cada entrada `SKL:behavior_<clave>` es revisable, tiene procedencia y no otorga autoridad. La identidad solo propone. El servicio aplica el cambio o conjunto explícito de cambios que el usuario confirmó para esa identidad, incluso en identidades selladas, sin modificar el sello de edición ni el resto del contrato. Ver [aprendizaje personal](../guias/aprendizaje-personal.md).
3. `identity.elevate` convierte una lección aprobada en `AXM` (`$3 AXIOMS`) o
   `LIM` (`$4 LIMITS`); requiere aprobación humana del Arquitecto.
4. `KNW`, `PRF` y el resto del contrato se cambian por la vía gobernada de
   alta/edición (`identity.edit`) con autorización, validación y evidencia;
   nunca por elevación automática.
5. `identity.elevate` debe inyectar `AXM` en `$3 AXIOMS` y `LIM` en `$4 LIMITS`
   (mapeo IDENTITY-CORTEX), no en los índices legacy `$2`/`$3`.

**Flujo conceptual:** `lección (brain $8)` → `identity.record` → `candidate` →
`identity.elevate` (aprobación Arquitecto) → `AXM`/`LIM` en la identidad.

---

## 6. Alta, edición y gobernanza de escritura

- **Lectura:** `identity.get` / `identity.switch` (siempre por handler).
- **Alta/edición:** `identity.edit` (o vía gobernada equivalente aprobada en
  CP-01) con validación IDENTITY-CORTEX + `cortex.verify`, escritura atómica
  con `.bak`, evidencia PULSE y autorización del Arquitecto.
- **Guardas de `identity.edit`:**
  - `AXM`/`LIM` no se editan por esta vía (solo `identity.elevate` con
    aprobación);
  - identidades con `edit:false` rechazan mutaciones;
  - `identity.edit` permite editar `$1`/`$2` (metadatos: `name`, `role`,
    `group`, `purpose`) y `$7` (`PRF:profile`); `AXM`/`LIM`/`KNW` siguen
    gobernados y no se editan por esta vía;
  - **archivado:** retirar una identidad mueve el contrato a
    `.arqux/archive/identities-<fecha>/` con metadatos, hash y evidencia; no
    existe borrado destructivo. Las identidades empaquetadas, `default_agent`
    y `edit:false` no se archivan;
  - el servidor deriva la ruta; el cliente no envía `path` arbitrario.
- **UI:** la App UI lee identidad/contrato por handlers y refleja
  `PRF`/capacidades/aprendizaje/conformidad; su edición PRF y alta pasan por
  la misma vía gobernada. La edición inline de `AXM`/`LIM` no está permitida.
- **Protección:** toda escritura registra evidencia; sin commit/push sin
  autorización; `governance.integrity.check` debe quedar `in_sync=true`.

---

## 7. Migración y preservación

La normalización de identidades existentes es una operación **sin pérdida**:

1. Copia íntegra de las 7 identidades (paquete + workspace) en
   `.arqux/archive/identity-cortex-<fecha>/` antes de tocar nada, con hashes e
   inventario antes/después.
2. Toda entrada previa se conserva o se mueve/renombra/mergea con disposición
   registrada (`preserved|renamed|merged|removed+reason`); 0 MISSING.
3. El contenido semántico se preserva; la traducción al inglés conserva
   literales citables y se revisa.
4. `src/arqux/identities/*.cortex` y `<workspace>/.arqux/identities/*.cortex`
   quedan idénticos byte a byte (SHA-256 8/8).
5. Las identidades selladas (Heimdall) conservan `edit:false` y su canon,
   `LIM:canon_writes_only_v2`, `LIM:no_plan_mutation`.

---

## 8. Conformidad ejecutable

`tests/test_identity_cortex_conformance.py` es la compuerta máquina del
estándar. Códigos:

| Código | Significado |
|---|---|
| `IDENTITY_STRUCTURE` | falta/desorden/duplicado/título incorrecto/sección extra/sección vacía; `$0` inválido; falta `ARQX`/`IDN`; falta `PRF`/`SKL`/`KNW` esperado; `dominio` presente |
| `IDENTITY_SIGIL_UNDECLARED` | sigilo usado sin contrato/glosario en `$0` |
| `IDENTITY_LANGUAGE` | prosa española fuera de literales citables/allowlist |
| `IDENTITY_BUDGET` | >12 288 bytes o >200 líneas |
| `IDENTITY_CODEC_INVALID` | CODEC-CORTEX o `cortex.verify` de ArqUX inválido |
| `IDENTITY_PROHIBITED` | ruta personal absoluta, clave privada o token literal |

La compuerta corre sobre las 8 identidades empaquetadas y vectores
conformes/no conformes; la suite completa y `tests/test_template_validation.py`
también deben pasar.

---

## 9. Integración y relación con otros niveles

- **Nivel 0 — kernel:** `AGENTS.md` (inmutable), instancia la skill canónica.
- **Nivel 1 — identidad:** este canon; define quién es el agente.
- **Nivel 2 — skills:** `SKILL-CORTEX 1.1` (habilidad-canon.md); define
  procedimientos/dominios.
- **Brain — proyecto:** conocimiento y lecciones (`cerebro-canon.md`); recibe
  `identity.record` y alimenta elevaciones.

La identidad no duplica doctrina de skills ni almacena conocimiento del
proyecto; cada capa tiene un dueño.

---

## 10. Justificación por regla

| Regla | Justificación |
|---|---|
| Layout fijo `$0`–`$8` | homogeneidad estructural y comparabilidad; elimina variantes A/B |
| `$0` autosuficiente | la identidad se copia sola y debe resolver sus sigilos |
| `PRF:profile` en `$7` | separa personalización/eficiencia del núcleo inmutable |
| `KNW` sin `dominio` | elimina duplicación (`dominio == content`) y fuente de drift |
| `SKL:learning_policy` | hace explícito el aprendizaje evolutivo y la aprobación humana |
| Inglés en prosa | `AXM:agent_lang` y interoperabilidad; el idioma de interacción es dato (`PRF`) |
| Presupuesto 12 KiB/200 líneas | identidad cargada en boot; controla contexto y deriva |
| `AXM`/`LIM` solo por `identity.elevate` | aprendizaje conductual trazable y aprobado |
| Paridad paquete/workspace | evita que el runtime ejecute un contrato distinto al empaquetado |
| Copia previa y map sin pérdida | la migración no puede cambiar conducta por accidente |

---

## 11. Referencias

- `docs/es/especificacion/habilidad-canon.md` — SKILL-CORTEX 1.1 (GRADIENT-9)
- `docs/es/especificacion/cerebro-canon.md` — secciones del brain
- `docs/es/especificacion/aprendizaje.md` — router y elevación
- `src/arqux/templates/identity.cortex` — plantilla oficial
- `tests/test_identity_cortex_conformance.py` — compuerta ejecutable

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verificado 2026-12-23 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
