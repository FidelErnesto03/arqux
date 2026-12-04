# T-006 — Tips UX de la ficha Contrato

> Implementación ad hoc autorizada por el Arquitecto. La lectura sigue siendo read-only por defecto; el único write es el ajuste confirmado de la idea principal de una entrada de identidad.

## UX-01 — Resumen sin duplicación

- El Contrato ya no repite facts de identidad ni el Mapa de peso.
- El Resumen concentra: agente, rol, estado, fuente, archivo, bytes, líneas, entradas, secciones y sigilos.
- Los conteos del Resumen ahora salen del contrato (`13` entradas, `4` secciones, AXM 7 / LIM 3), no del texto crudo (que contaba glosario y declaraciones).
- El Mapa de peso vive solo en Resumen: sigilo, riesgo declarado, capa y estado.

## UX-02 — Secciones colapsables + lector global

- Curado usa el lector Markdown global: TOC de secciones y entradas, zoom, Actualizar y sticky.
- Cada sección es un acordeón (`aria-expanded`), cerrada por defecto; se abren varias.
- Click en una entrada del TOC abre su sección cerrada y salta a la entrada.
- Actualizar recarga `identity_contract` y conserva secciones abiertas y scroll.

## UX-03 — Ajuste gobernado de la idea principal

- Acción **“Ajustar idea principal”** en entradas AXM/LIM/IDN/DESC.
- Diff Antes/Después, confirmación explícita y guardado por `POST /api/identity_entry_update`.
- El endpoint solo acepta `agent_id`, `sigil`, `name`, `text`, `expected_sha256`, `confirm` y `reason`; rechaza `path`, ARQX y campos no declarados.
- Flujo: hash guard → `cortex.entry.update` → relectura/verificación → `evidence.record` (PULSE). Si falla la verificación o la auditoría, revierte.
- Supuesto de seguridad: solo Arquitecto/rol gobernador; el portal exige token y same-site.
- Se probó en workspace temporal (incluida auditoría real) y el payload UI se verificó con respuesta interceptada, sin mutar la identidad real.

## UX-04 — Relaciones homologadas

- Nuevo `identity_relations` (solo `agent_id`), derivado de `SES:<id>{...}` en el `brain.cortex` de cada proyecto.
- Estructura homologada: **Jerarquía de contención**, **Proyectos con participación**, **Sesiones atribuidas**, **Relaciones verificadas**.
- Solo sesiones con `agent` exacto y proyecto declarado; sin inferencias por nota o nombre.
- Cobertura observada: **106 sesiones**, **12 proyectos**, **18 proyectos escaneados**.
- Aristas `participates_in`, `opened` y `has_contract`, con fuente declarada.

## UX-05 — Indicadores gráficos de participación

- Resumen: 106 sesiones atribuidas, 12 proyectos, 10 sesiones abiertas y última actividad.
- Donut de sesiones por estado y donut de sesiones por proyecto (top 5 + otros).
- “Ventana abierta ≠ tiempo productivo”; fuente y cobertura visibles.

## Verificación

- `npm test`: **135/135**.
- `pytest tests/test_c1b_serve_ui.py`: **39 passed**.
- `a11y`: PASS; `a11y:contrast`: **33/33**.
- Navegador 1440/390 sin errores de consola.
- POST UI interceptado: payload con `agent_id`, `sigil`, `confirm:true`, `expected_sha256` de 64 chars y `text`.
- Capturas: `T006-RESUMEN-1440.png`, `T006-CONTRATO-1440.png`, `T006-RELACIONES-1440.png`, `T006-390.png`.
- Validación humana: pendiente.
