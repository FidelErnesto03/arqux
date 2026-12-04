# Contrato curado de identidad (BLP-003, CYCLE-20)

> Lectura viva del portal real en `127.0.0.1:43100`, 2026-12-04. Solo lectura.

## Endpoint

`GET /api/identity_contract?agent_id=alfred` — acepta **solo** `agent_id`; rechaza `path`. Resuelve con `identity.get` y renderiza HCORTEX internamente. G-12 sigue denegando `identities/` a `cortex.read`/`cortex.render` genéricos.

Respuesta observada:

- `sections`: 4
- `entries`: 13
- `omissions`: 2
- `glossary`: ARQX, IDN, AXM, LIM, DESC
- `content` (CORTEX) y `hcortex` presentes.

## Contrato real de alfred

| Sección | Entradas |
|---|---|
| §1 IDENTITY | ARQX 1 + IDN 1 |
| §2 AXIOMS | AXM 7 |
| §3 LIMITS | LIM 3 |
| §4 DESCRIPTION | DESC 1 |
| **Total** | **13** |

Peso declarado: AXM riesgo H / capa Prefrontal; LIM riesgo M / Prefrontal; ARQX, IDN y DESC riesgo B / Semantic.

## Omisiones HCORTEX

| Sección | Sigilo | Entrada | P-level | Motivo |
|---|---|---|---|---|
| §1 | ARQX | artifact | P5 | excluded by profile WORK |
| §4 | DESC | persona | P4 | excluded by profile WORK |

## Vista

- **Curado:** encabezado, mapa de peso por sigilo/riesgo/capa/estado, tarjetas de sección y 13 fichas de entrada con atributos y procedencia.
- **HCORTEX:** representación legible con panel de omisiones.
- **CORTEX:** texto crudo.
- Filtros: sigilo (AXM → 7), riesgo, capa, estado y texto (`standby_first` → 1).
- Administración: fuera de alcance, declarada en la vista.

## Verificación

- `pytest tests/test_c1b_serve_ui.py`: **36 passed**.
- `npm test`: **131/131**.
- `a11y`: PASS; `a11y:contrast`: 33 pares, 0 fallos.
- Navegador: 13 fichas, 2 omisiones, HCORTEX/CORTEX, filtros y Actualizar (`identity_contract`, botón restaurado) sin errores de consola.

## Capturas

- `IDENTITY-CONTRATO-CURADO-1440.png`
- `IDENTITY-CONTRATO-HCORTEX-1440.png`
- `IDENTITY-CONTRATO-FILTROS-1440.png`
- `IDENTITY-CONTRATO-390.png`

## Ajuste posterior: pestaña Contenido retirada

- La identidad ya no muestra la pestaña **Contenido**; CORTEX vive dentro de **Contrato → CORTEX**.
- Resumen y Relaciones enlazan a **Contrato**, no a una vista de contenido separada.
- Navegador: pestañas **Resumen | Contrato | Relaciones**, 13 fichas y modo CORTEX intactos; sin errores.
- `npm test`: 131/131.
