# Auditoría de skills — 2026-12-04

> Verificación con `cortex.verify` sobre las 8 skills activas de `.arqux/skills/`.

## Matriz

| Skill | Resultado | Defecto principal |
|---|---|---|
| `cortex` | **VÁLIDA** | 11 secciones, 42 entradas; 3 avisos I002 por valores de ejemplo. |
| `cortex-migrate` | INVÁLIDA | Falta `$0:format`; al normalizarla, 3 `STP` (estado vivo) en Nivel 1. |
| `arqux-issues` | INVÁLIDA | Falta `$0:format`; documento Markdown con `##`, `IDN` en `$0` y sigilos vivos `FCS/LNG`. |
| `blueprint-synthesize` | INVÁLIDA | Falta `$0:format`; frontmatter YAML + Markdown `## §N`; no usa secciones CORTEX `$N:`. |
| `comms` | INVÁLIDA | Falta `$0:format`; Markdown sin secciones CORTEX y `IDN` en `$0`. |
| `diagram` | INVÁLIDA | Falta `$0:format`; documento Markdown puro, sin sigilos ni secciones CORTEX (392 líneas). |
| `learning` | INVÁLIDA | Falta `$0:format`; `IDN` en `$0` y sigilos vivos `STP/LNG`; headings Markdown. |
| `protocol` | INVÁLIDA | Falta `$0:format`; headings Markdown y sigilos vivos `FCS/LNG/STP`. |

## Lectura

- Solo `cortex` cumple el contrato CORTEX de skill Nivel 1.
- `cortex-migrate` es casi CORTEX: se puede normalizar mecánicamente (formato, declaraciones y `STP` → `SKL`).
- Las otras seis son **documentos Markdown nativos** guardados como `.skill.md`: usan `##`, prosa y, en algunos casos, entradas CORTEX en `$0`. No se pueden verificar en HCORTEX sin una conversión estructural.
- Una conversión correcta debe preservar contenido: headings `##` → secciones `$N:`, bloques de prosa → entradas `DESC`/`SKL` de cuerpo, bloques CORTEX existentes normalizados, frontmatter mapeado a `IDN`, sin inventar semántica.

## Recomendación

1. Normalizar ya `cortex-migrate` (bajo riesgo, casi canónica).
2. Abrir una tarea/BLP de conversión para las seis Markdown nativas, con reglas de preservación y verificación HCORTEX por skill.
3. No declarar “verificada” una skill Markdown solo porque el editor la muestre: `cortex.verify` debe pasar.

## Actualización 2026-12-04

- `cortex-migrate`: normalizada vía `skill.edit` → `$0:format`, declaraciones cuerpo, `STP` → `SKL`. `cortex.verify` **valid=true**, 5 secciones, 9 entradas; HCORTEX oficial OK.
- Se abrió la tarea de conversión para las seis Markdown nativas: `arqux-issues`, `blueprint-synthesize`, `comms`, `diagram`, `learning`, `protocol`.
- Regla de conversión: preservar contenido; headings a secciones, prosa a cuerpo, frontmatter a IDN, sigilos vivos a no vivos; verificar cada una con HCORTEX.

## Ejecución T-016 — 2026-12-04

| Skill | verify | secciones | entradas | HCORTEX |
|---|---|---|---|---|
| arqux-issues | valid=true | 6 | 7 | OK |
| blueprint-synthesize | valid=true | 9 | 9 | OK |
| comms | valid=true | 8 | 8 | OK |
| cortex-migrate | valid=true | 5 | 9 | OK |
| cortex | valid=true | 11 | 42 | OK |
| diagram | valid=true | 12 | 12 | OK |
| learning | valid=true | 6 | 9 | OK |
| protocol | valid=true | 9 | 12 | OK |

- Conversión aplicada con `skill.edit`; originales preservados en `/tmp/original-<skill>.skill.md`.
- `$0:format`, declaraciones de sigilo, secciones enteras, prosa como `DESC`/cuerpo y sigilos vivos renombrados a `SKL`; `LIM` conserva `limit/scope/status`.
- HCORTEX oficial: **8/8 OK** con `cortex.read mode=hcortex`.
- Quedan avisos I002 de valores de ejemplo en algunas skills; no invalidan.
- **8/8 skills verificables.** No quedan skills Markdown sin CORTEX.
