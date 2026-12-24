---
doc_type: canon
status: normative
version: 1.1.0
verified: 2026-12-22
standard: "SKILL-CORTEX 1.1"
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Canon · Normativo · ArqUX 1.1.0</sub></p>
<!-- /DOC-BRAND -->

# Canon — SKILL-CORTEX 1.1 (`skills/*.skill.md`)

**Estado:** canon normativo (ALFRED · CYCLE-24 · BLP-013 + BLP-014 · 2026-12-22).
**Estándar:** `SKILL-CORTEX 1.1` (GRADIENT-9) — la visión de skill de ArqUX, implementada
sobre el códec CORTEX 1.0.
**Alcance:** `<workspace>/.arqux/skills/` y `<proyecto>/.arqux/skills/`
— capacidades del framework (nivel 2).
**Autoridad:** este corpus ES es normativo; `docs/en/especificacion/habilidad-canon.md`
es su espejo (no normativo).

---

## 1. Alcance y definición

Una **skill** es un documento `cortex:1.0` con extensión `.md` que enseña al
agente un procedimiento, un dominio o una disciplina. Nivel 2: entre la
identidad (quién) y el brain (qué sabe el proyecto).

Una skill **NO es**:

- una ficha de handler (entradas/salidas/schema → viven en el handler y en
  `guides.cortex` / `handler.how_to`);
- documentación de implementación (módulos internos, clases, `src/...`);
- estado vivo (brain, timelog, sesiones, issues).

ArqUX implementa su propia visión de skill sobre el códec CORTEX de
CODEC-CORTEX: el sobre es CORTEX 1.0, no un markdown libre.

## 2. Contrato de archivo (MUST)

| Regla | Requisito |
|---|---|
| Nombre de archivo | `<name>.skill.md` en `.arqux/skills/` (relativo; sin traversal) |
| Nombre | `^[a-z0-9]+(-[a-z0-9]+)*$`, ≤ 64 caracteres, igual al stem del archivo y al `name` de la activación |
| Formato | Primera declaración ejecutable: `$0:format{cortex:1.0, encoding:UTF-8}` |
| Secciones | `$0` glosario/contratos; `$1`, `$2`, … bloques de contenido |
| Código de máquina | CORTEX 1.0 válido según CODEC-CORTEX (`cortex.verify` → `valid=true`) |
| Dialecto | Uno solo por archivo (ver §5) |
| Autosuficiencia | Todo sigilo usado tiene contrato o entrada de glosario en `$0` |

## 3. Glosario `$0` autosuficiente

`$0` declara los contratos de cada sigilo que el archivo usa (forma
`SIGIL:contrato{...}` o la columna de glosario comentada `# SIGIL | nombre | ...`).
Usar un sigilo no declarado en `$0` es violación de conformidad
(`SKILL_SIGIL_UNDECLARED`).

Vocabulario normativo de sigilos de skill (reutiliza el del brain; el modelo
lo aprende una vez):

| Sigilo | Uso en skill |
|---|---|
| `IDN` | identidad/activación de la skill |
| `AXM` | regla no negociable |
| `LIM` | límite duro (MUST) |
| `SKL` / `STP` | procedimiento o paso |
| `HDL` | handler MCP referenciado (por nombre, sin copiar schema) |
| `FMT` | regla de formato |
| `OUT` | ejemplo de salida (perfil HCORTEX) |
| `RTE` | ruteo tarea → guía/especialista |
| Locales | permitidos si se declaran en `$0` (p. ej. `LOOP`, `ADA`, `WK`, `DESC`) |

## 4. Bloques de la skill: MUST / SHOULD / MAY

**MUST (obligatorio):**

- `$0:format{cortex:1.0, encoding:UTF-8}` y `$0` autosuficiente.
- **Activación**: entrada `IDN:<name>` con campos no vacíos `name`,
  `description` (qué hace + cuándo usarla + palabras clave; 20–1024
  caracteres), `version` (SemVer) y `license` (`Apache-2.0` por defecto).
- **Límites**: al menos una entrada `LIM` con el límite duro de la skill.
- **Validación**: bloque o sección que declara cómo se verifica el trabajo
  (palabra `validation`/`validación` en título o nombre de entrada).

**SHOULD (recomendado):**

- Propósito y alcance; procedimiento paso a paso; marcos de decisión;
  ejemplos mínimos; pitfalls/anti-patrones; tabla de ruteo; referencias.

**MAY (opcional):**

- `references/` en subdirectorio referenciado (una nivel de profundidad),
  ejemplos extendidos, sigilos locales.

## 4.1 Layout fijo — GRADIENT-9 (MUST)

Toda skill nativa tiene el sobre `$0` y **exactamente** estas ocho secciones, en este orden, con al menos una entrada real cada una (sin huecos, sin secciones extra, sin prefijos `§N:` ni numéricos):

| Sección | Título exacto | Contenido |
|---|---|---|
| `$0` | (sobre) | `$0:format{cortex:1.0}` + contratos/glosario |
| `$1` | `ACTIVATION` | `IDN` con name/description/version/license/compatibility/trigger |
| `$2` | `PURPOSE` | qué es, dominio, alcance |
| `$3` | `PROCEDURE` | flujo operativo, pasos y decisiones |
| `$4` | `RULES` | axiomas (`AXM`) y formatos (CORTEX/HCORTEX/idioma) |
| `$5` | `LIMITS` | límites duros (`LIM` completos) |
| `$6` | `VALIDATION` | validación, aceptación y verificación post-escritura |
| `$7` | `ROUTING` | tarea → guía/especialista |
| `$8` | `REFERENCE` | tablas, plantillas, ejemplos, pitfalls, enlaces |

**Eje `$N` (GRADIENT-9):** igual que `cerebro-canon.md` §1 — `$N` crece con la volatilidad. El número codifica permanencia; el título es la identidad. Contrato arriba (activación, propósito, reglas, límites, validación); referencia y alto churn abajo.

**Idioma (MUST):** prosa y títulos en inglés (`AGENTS.md` `AXM:agent_lang`). Los literales citables de interfaz/negocio pueden ir entre comillas/backticks y se declaran en la allowlist de conformidad (p. ej. comandos de voz en español). `SKILL_LANGUAGE` verifica: títulos exactos del set inglés + stopwords españolas cerradas fuera de comillas/backticks/allowlist.

**Importadas de terceros:** `portal-craft` u otras importadas son legado declarado **no conformante**; la afirmación de homologación cubre solo las skills nativas.

**Presupuesto crítico:** `diagram` arranca en 20 406 B vs 20 480 B; la normalización recorta redundancia y mide antes/después; si no cabe, se bloquea y escala (no se eleva el cap).

## 5. Dialecto único y formato CORTEX 1.0

- Formas canónicas: `attrs` (`IDN:x{campo:valor, ...}`) y `cuerpo`
  (`AXM:x{` + bloque multilínea + `}`).
- Un archivo usa un solo dialecto: si una entrada usa sintaxis de atributos
  (`body:"..."`), el contrato de ese sigilo en `$0` debe declarar
  `type:"attrs"` con el campo `body`; si se declara `type:"cuerpo"`, la
  entrada no puede usar atributos (`SKILL_DIALECT_MIXED`).
- No mezclar los tres dialectos históricos (A/B/C) en un mismo archivo.
- Una sección = un tema; una idea por línea (excepción: bloques `cuerpo`).
- Los ejemplos de salida usan perfiles HCORTEX (`OUT-MIN`, `OUT-WORK`,
  `OUT-AUDIT`, `OUT-FULL`, `OUT-ERROR`), un ejemplo mínimo por perfil.

## 6. Presupuestos de tamaño y divulgación progresiva

| Skill | Presupuesto máximo |
|---|---|
| canónica `arqux` | 16 384 bytes y 200 líneas |
| cualquier otra skill | 20 480 bytes |

- El metadato/activación es lo primero que se lee; el cuerpo se carga al
  activar; las referencias solo cuando la tarea las pide.
- Si una skill excede su presupuesto: se rutea (RTE) o se mueve el detalle a
  `handler.how_to` / referencia. El presupuesto se verifica por test
  (`SKILL_BUDGET`).
- Una skill nombra handlers, no copia su schema; la receta exacta vive una
  sola vez en `guides.cortex`.

## 7. Seguridad, integridad y canon protegido

- **`arqux` es skill nativa protegida**: no puede ser sobreescrita por
  `skill.import`, `originals/` ni adaptaciones; `skill.edit` es la vía
  gobernada y trazada.
- Tras cambios, `governance.integrity.check` no debe reportar cambios
  inesperados ni faltantes.
- **Contenido prohibido** en una skill (`SKILL_PROHIBITED`): secretos o
  tokens, rutas absolutas con directorio personal (`/home/...`), datos de
  sesión o credenciales, instrucciones de auto-modificación del sistema,
  acciones externas sin autorización, instrucciones ocultas o de inyección.
- El contenido de una skill se trata como doctrina del agente: se revisa
  antes de incorporarla y nunca se eleva automáticamente desde datos no
  confiables.

## 8. Puente Agent Skills (`SKILL.md`)

Para distribución externa (Agent Skills / Agente conectado), un generador
produce un `SKILL.md` estándar a partir del canon CORTEX:

```yaml
---
name: arqux
description: <qué hace + cuándo + palabras clave, ≤1024>
license: Apache-2.0
metadata:
  version: "1.0.0"
---
```

El canon sigue siendo el `.skill.md`; el puente no altera el contenido
normativo.

## 9. Conformidad ejecutable

El estándar se verifica por máquina en
`tests/test_skill_cortex_conformance.py` (vectores conformes y no conformes).
Códigos de error:

| Código | Regla |
|---|---|
| `SKILL_NAME_MISMATCH` | archivo/nombre/`name` no coinciden o nombre inválido |
| `SKILL_FMT_MISSING` | falta `$0:format{cortex:1.0}` |
| `SKILL_CODEC_INVALID` | CORTEX 1.0 inválido según CODEC-CORTEX |
| `SKILL_ACTIVATION` | falta activación o campo requerido/vacío/description fuera de rango |
| `SKILL_SIGIL_UNDECLARED` | sigilo usado no declarado en `$0` |
| `SKILL_DIALECT_MIXED` | contrato `cuerpo` con entrada de atributos |
| `SKILL_LIMITS_MISSING` | sin entrada `LIM` |
| `SKILL_VALIDATION_MISSING` | sin bloque/validación declarada |
| `SKILL_BUDGET` | excede bytes o líneas |
| `SKILL_PROHIBITED` | contenido prohibido (§7) |
| `SKILL_STRUCTURE` | falta/añade/desordena secciones, título inválido o sección vacía (GRADIENT-9) |
| `SKILL_LANGUAGE` | prosa española fuera de la allowlist de literales citables |

Checklist de conformidad (resumen humano): nombre ↔ archivo, `$0:format`,
activación completa, `$0` autosuficiente, un dialecto, límites, validación,
presupuesto, sin contenido prohibido, CORTEX válido.

## 10. Ciclo de vida

1. **Alta**: nativa en `src/arqux/skills/` (fuente única) y sembrada a
   proyecto/workspace; importada vía `skill.import` → `originals/` →
   `skill.convert` (nunca sobre `arqux`).
2. **Edición**: `skill.edit(name, content, section?)` (gobernada, trazada en
   PULSE). Cambios de estructura o de presupuesto se validan con el test.
3. **Procedencia/adaptación**: `originals/` guarda el original inmutable;
   desviaciones se registran como `ADA` en `$0: ADAPTATIONS` (o sección de
   adaptaciones) y se aplican con `skill.evolve`.
4. **Versión**: campo `version` en la activación (SemVer); bumpear al cambiar
   la doctrina.
5. **Elevación de aprendizaje**: una lección recurrente puede volverse skill
   por decisión del Arquitecto (`identity.record` → `cortex.learn` →
   `skill.edit`), nunca automáticamente.
6. **Deprecación**: retirar el archivo solo con dueño explícito del contenido
   (`guides.cortex`, especialista o referencia) y con `ADA`/originals
   preservados.

## 11. Precedencia y resolución de sets

- **Arquitectura**: `docs/es/especificacion/habilidad-canon.md` (estándar) →
  `AGENTS.md` (kernel + instancia) → skill canónica `arqux` (doctrina) →
  `guides.cortex`/`handler.how_to` (receta de handler) → especialistas
  (disciplina).
- **Sets**: `src/arqux/skills/` es la fuente de las nativas; se siembran en
  `<workspace>/.arqux/skills/` (init de workspace) y `<proyecto>/.arqux/skills/`.
  Cualquier diferencia en nativas entre los tres sets es defecto bloqueante.
- **Resolución**: `skill.get`/`skill.edit` resuelven por contenedor más
  profundo (proyecto antes que workspace) y luego nombre raíz / ruta relativa
  / coincidencia única anidada.
- **Importadas/adaptadas**: se preservan con su procedencia y no se tratan
  como nativas stale. Las importadas de terceros (`portal-craft`, etc.) son
  **legado declarado no conformante** y no cuentan como skills homologadas.

## 12. Justificación normativa (por qué es así)

| Regla | Justificación / evidencia |
|---|---|
| `$0:format` obligatorio y dialecto único | antes 0/16 skills lo declaraban y convivían 3 variantes (censo v1.0.2); el parseo determinista y el roundtrip exigen un solo contrato |
| `$0` autosuficiente | una skill se copia aislada; sin contratos locales el lector no puede resolver los sigilos |
| Activación con `description` estándar | divulgación progresiva del estándar Agent Skills; permite interoperabilidad y selección sin cargar el cuerpo |
| Bloques MUST mínimos | evita que la norma sea prosa: sin activación, límites y validación no hay skill verificable |
| Presupuestos por tamaño | el canon se carga en boot; 48 KB → ≤ 16 KB (~67 % menos contexto) y evita la deriva de tamaño |
| Dueño único por capa | la duplicación fue la causa directa del drift (protocol/cortex/learning/guides) |
| `arqux` protegida + `skill.edit` trazable | la skill canónica se ejecuta en cada boot: superficie de prompt-injection; integridad verificable |
| Contenido prohibido | una skill viaja a otros agentes/canales: sin secretos, rutas personales ni acciones no autorizadas |
| Puente Agent Skills | distribución externa sin duplicar el canon |
| Conformidad ejecutable | una norma sin verificación se degrada: vectores con códigos y compuerta de CI local |
| Fuente única y tri-paridad | hoy hay 3 sets con 5 archivos distintos y 2 skills en un solo lado |
| Layout fijo GRADIENT-9 | seis skills con 6 layouts distintos (6/7/7/11/13 secciones; activación al final o con prefijos §); el brain ya prueba el eje `$N` |
| Idioma inglés determinista | AGENTS exige artefactos en inglés, pero `comms` estaba en español y `voice` mezclaba prosa; `SKILL_LANGUAGE` lo hace verificable sin castigar literales citables |
| Sección non-empty | evita que el layout se cumpla con secciones vacías o placeholders; una skill sin contenido en una sección no es conforme |

## 13. Referencias

- `formato.md` — sobre `.cortex` y tipos canónicos.
- `cerebro-canon.md` — layout `$0` + `$N` que esta norma reutiliza.
- `artefactos.md` §2.3 — ficha nivel 2.
- `tests/test_skill_cortex_conformance.py` — vectores y compuerta ejecutable.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.1.0 · verificado 2026-12-22 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
