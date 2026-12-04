# Identidad — resumen, contenido y relaciones (BLP-002, CYCLE-20)

> Evidencia de la ficha de identidad. Fecha: 2026-12-04. Lectura viva del servidor real en `127.0.0.1:43100`.

## Resumen enriquecido

| Campo | Fuente | Valor observado (alfred) |
|---|---|---|
| Agente | identity.get | alfred |
| Rol | snapshot | activa |
| Estado | snapshot | vigente |
| Fuente | identity.get | workspace |
| Archivo | identity.get | `.arqux/identities/alfred.cortex` |
| Bytes | identity.get | 4.935 |
| Líneas | identity.get content | 66 |
| Entradas | identity.get content | contadas por sigilo |
| Secciones | identity.get content | 0 (contrato plano) |
| AXM / LIM / LNG / KNW | identity.get content | 8 / 4 / 0 / 0 |

## Contenido

- Se obtiene por `identity.get` (no `cortex.render`; ver hotfix T-004).
- Se renderiza con `mdReaderSection`: índice/TOC, zoom, Actualizar y barra sticky.
- El contenido es escapado; no se inyecta HTML.

## Relaciones

- **Sesiones atribuidas:** solo `S.sessions` cuyo `agent` coincide exactamente con la identidad. Para alfred: `SES022` (activo persistido, nota ARQUX · CYCLE-16 · BLP-027). Sin coincidencia: aviso honesto, no lista vacía inventada.
- **Contrato:** entradas y sigilos contados desde el CORTEX de `identity.get`; si no hay secciones se declara “contrato plano”, no se inventan secciones.
- No se infieren proyectos, permisos ni vínculos por nombre.

## Capturas

- `IDENTITY-RESUMEN-1440.png`
- `IDENTITY-CONTENIDO-1440.png`
- `IDENTITY-RELACIONES-1440.png`
- `IDENTITY-390.png`
