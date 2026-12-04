# Agentes — matriz indicador → handler → fuente (BLP-001, CYCLE-20)

> Evidencia de composición del layout `agents`. Fecha: 2026-12-04. Lectura viva del servidor real en `127.0.0.1:43100`.

| Indicador | Handler / fuente | Ámbito | Estado actual | Cambio aplicado | Evidencia |
|---|---|---|---|---|---|
| Identidades workspace | snapshot (`workspace.status`) | Workspace | 14 identidades | Se conserva; procedencia visible en la tabla | Navegador Agentes |
| Agentes reportados ARQUX | `indicators.project` | ARQUX | Valor reportado por el proyecto | Se conserva con ámbito explícito | Navegador Agentes |
| Sesiones incluidas | `timelog.summary` por proyecto (agregado y union de intervalos) | Workspace | **123** sesiones (103 cerradas · 20 abiertas) | Antes `—`; ahora derivado de `sessionStats` | Navegador + `timelog.summary` |
| Tiempo productivo | `timelog.summary` (`closed_seconds`) | Workspace | **—** (no productivo) | Nota: “Tiempo cerrado registrado: 1087 h 30 m · no productivo” | Navegador Agentes |
| Detalle de identidad | `identity.get` | Identidad `alfred` | `source=workspace`, 4.935 bytes, contenido CORTEX | Antes detalle genérico; ahora lectura por handler con reintento | Navegador + `/api/identity_get?agent_id=alfred` (200) |
| Ficha de sesión | `session.status` + `timelog.query` | SES030 (ARQUX) | `state=open`, 4 bloques | Verificado por contrato; conserva la lista ante fallo | `/api/session_status` y `/api/timelog_query` con `path=ARQUX/.arqux` (200) |

## Notas de honestidad

- “Sesiones incluidas” cuenta filas devueltas por `timelog.summary` en los proyectos consultados; si una lectura falla se muestra el número de fallidas en la nota.
- “Tiempo productivo” permanece no disponible: una ventana abierta no es tiempo productivo y no se suma.
- La tabla de identidades proviene del snapshot; el detalle se consulta por `identity.get` bajo demanda.
- La ficha de sesión se probó con `SES030` en ARQUX; `session.status` devuelve `state=open` y `timelog.query` devuelve 4 bloques.

## Comandos de verificación

```bash
TOKEN=$(cat /home/vatrox/workspace/.arqux/serve.token)
curl -s -H "X-Arqux-Token: $TOKEN" "http://127.0.0.1:43100/api/identity_get?agent_id=alfred"
curl -s -H "X-Arqux-Token: $TOKEN" "http://127.0.0.1:43100/api/session_status?session_ref=SES030&path=ARQUX%2F.arqux"
curl -s -H "X-Arqux-Token: $TOKEN" "http://127.0.0.1:43100/api/timelog_query?session_ref=SES030&path=ARQUX%2F.arqux"
```
