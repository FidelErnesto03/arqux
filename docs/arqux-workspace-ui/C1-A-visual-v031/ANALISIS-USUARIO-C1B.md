# Análisis de uso real — ArqUX Workspace UI (C1-B)

> Análisis honesto de qué querría hacer un usuario con esta aplicación, cómo le
> gustaría hacerlo, y qué puede/no puede ofrecer el portal read-only (ADR-002).
> Fecha: 2026-11-28 · Autoría: Alfred · Estado: propuesta para revisión del Arquitecto.

## §0 · Qué es esta aplicación (marco)

Portal embebido `arqux serve-ui`: listener HTTP loopback, token de bootstrap,
66 handlers de solo lectura vía `REGISTRY` (idénticos a stdio). **Nunca muta** —
no es un IDE ni una consola: es un **workbench de diagnóstico y exploración**.

Implicación honesta: el usuario no viene a *hacer* governance; viene a *verla,
entenderla y decidir* — y luego actuar por el canal gobernado (MCP stdio/CLI).

## §1 · Personas reales del workspace

| Persona | Entra a la app buscando | Frase típica |
|---|---|---|
| **Arquitecto** (dueño) | Panorama, qué requiere su aprobación, salud general | "¿qué necesita mi atención hoy?" |
| **Gobernador** | Calidad de BLPs, qué falta para desbloquear, ciclos inconsistentes | "¿por qué está bloqueado esto?" |
| **Ejecutor** | Su trabajo: BLPs asignados, tareas abiertas, qué sigue | "¿qué tengo pendiente y en qué orden?" |
| **Auditor** (Heimdall) | Evidencia, trazas, quién hizo qué, derivas de consistencia | "¿esto es real o inventado?" |
| **Observador** | Reportes, avance por proyecto, comparativas | "¿cómo va todo?" |

## §2 · Superficie real disponible (verificada contra handlers)

| Handler | Sirve | Estado |
|---|---|---|
| `blueprint.read` | Contrato BLP completo + quality gates (`has_acceptance_criteria`, `has_work_procedure`…) | ✅ probado |
| `cortex.render` | HCORTEX markdown de cualquier `.cortex` (identidades, brain, skills) | ✅ probado |
| `issue.list`/`issue.read` | Issues con severidad/status + contenido markdown | ✅ probado |
| `task.read` | Contrato de tarea | ✅ probado |
| `timelog.query`/`summary` | Sesiones, minutos, bloques por sesión | ✅ probado |
| `project.lessons`/`workspace.lessons` | 225 lecciones LNG en ARQUX solamente | ✅ probado |
| `evidence.list`/`evidence.read` | Trazas PULSE | ✅ probado |
| `cortex.corpus.query` | Búsqueda por patrón en el corpus | ✅ disponible |
| `handler.list`/`how_to` | Catálogo de capacidades del sistema | ✅ disponible |
| `skill.list`/`skill.get`, `loop.list`, `identity.get` | Contratos de skills/loops/identidades | ✅ disponible |

**Conclusión clave**: el portal ya expone ~66 handlers ricos, pero V5 consume
solo los ~8 que arma el snapshot. La mayor parte de lo que un usuario querría
leer **ya es accesible sin escribir una línea nueva de backend**.

## §3 · Análisis por módulo

### 3.1 Inicio
- **Quiere**: panorama global honesto (hecho en esta iteración).
- **Faltaría**: "actividad reciente" global — últimas sesiones de timelog por
  proyecto. Factible pero caro (23 llamadas); opción: solo top-N proyectos con
  actividad del día vía `timelog.summary`.

### 3.2 Exploración de proyectos — **la brecha mayor**
- **Hoy**: inventario + métricas por proyecto, pero el detalle (ciclos → BLPs →
  tareas individuales) **solo existe para ARQUX**. Los otros 22 proyectos dicen
  "detalle no incluido".
- **Querría el usuario**: entrar a Conquistadores o Manhattan y navegar sus
  ciclos/BLPs/tareas igual que ARQUX.
- **Factible**: los handlers ya aceptan `path=<proj>/.arqux`. Propuesta:
  `/api/snapshot?scope=<project>` o fetches perezosos por entidad (`drill` bajo
  demanda). Prioridad **P0** — sin esto "Exploración" es un índice, no una
  exploración.

### 3.3 Visor de artefactos — **la brecha que el Arquitecto ya señaló**
- **Querría**: leer el artefacto real, no solo su fila:
  - Contrato BLP completo → `blueprint.read` (hcortex).
  - HCORTEX de una identidad (`alfred.cortex`, `heimdall.cortex`) → `cortex.render`.
  - `brain.cortex` del proyecto → `cortex.render`.
  - Contenido de un issue → `issue.read`.
  - Contrato de skill/loop/tarea → `skill.get`/`task.read`.
- **Necesita**: render markdown→HTML del lado cliente (librería pequeña,
  compatible con el gate strict-scripts) o pre-render en portal.
- Prioridad **P0**.

### 3.4 Mi intervención
- **Hecho**: bloqueos expandibles/descartables con diagnóstico read-only.
- **Siguiente nivel honesto**: "¿qué falta para desbloquear?" — `blueprint.read`
  ya expone los quality gates booleanos; mostrarlos como checklist convierte el
  diagnóstico en plan. Escalar sigue siendo externo (correcto: ADR-002).

### 3.5 Incidencias (issues)
- **Hoy**: solo conteos. Existe `issue.list`/`issue.read` → navegador completo
  por severidad/status con lectura del cuerpo. Factible hoy. Prioridad **P1**.

### 3.6 Agentes
- **Querría**: contrato de identidad (HCORTEX), sesiones recientes, tiempo
  registrado por sesión/proyecto ("¿quién trabajó en qué y cuánto?").
  `timelog.query view=session` + `identity.get` + `cortex.render`. P1.

### 3.7 Conocimiento
- **Hoy**: skills/loops como filas.
- **Querría**: leer el contrato de un skill, navegar las **225 lecciones**
  (actualmente solo un número). `project.lessons` + `cortex.corpus.query`. P1.

### 3.8 Trazabilidad
- **Querría**: abrir un evento (`evidence.read`), timelog por sesión, handoffs.
  Secuencia "quién hizo qué cuándo" por artefacto. P2.

### 3.9 Gobierno
- **Querría**: entender qué puede hacer el sistema — `handler.list`/`how_to`
  ya disponibles → navegador de capacidades por categoría (116 handlers en
  tier FULL). `cortex.verify` como diagnóstico por archivo. P2.

### 3.10 Búsqueda
- **Hoy**: búsqueda de entidades por nombre.
- **Querría**: buscar *contenido* (una lección, un BLP por palabra clave) —
  `cortex.corpus.query(pattern)`. P1.

### 3.11 Operaciones de higiene
- Deep-links por hash (ya), exportar vista a CSV/JSON (trivial, client-side),
  copiar registro fuente, impresión. P2.

## §4 · Lo que el portal NO puede dar (honesto)

| Querría el usuario | Por qué no |
|---|---|
| Crear/editar/cerrar ciclos, BLPs, tareas | ADR-002: read-only por diseño y gate |
| Aprobar gates HUMAN, cargar horas, descartar bloqueos real | Mutación → canal gobernado (CLI/agente) |
| Push/tiempo real (websocket) | Arquitectura polling; mitigado con auto-refresh |
| Detalle de los 23 proyectos en un solo snapshot | Costo ~N llamadas; lazy per-scope es la vía |

### Puente elegante para el gap de acción
Cada elemento accionable puede ofrecer **"copiar comando MCP"** — el payload
exacto que un gobernador ejecutaría por stdio (p. ej. `arqux call
blueprint.update ...`). La UI sigue sin mutar, pero convierte "solo puedo mirar"
en "sé exactamente qué ejecutar". Cero riesgo, alto valor.

## §5 · Prioridad propuesta

| Prio | Entrega | Costo |
|---|---|---|
| **P0** | Exploración por proyecto (scope lazy) + Visor de artefactos (BLP/identidad/brain/issue/task → markdown) | Medio — todo read-only ya existe |
| **P1** | Issues browser · Lessons browser · Búsqueda de contenido (corpus) · Sesiones/timelog en Agentes · "Copiar comando MCP" | Bajo-medio |
| **P2** | Handoffs/trazas por artefacto · Navegador de capacidades (handler.list) · Export CSV/JSON · Comparar con distribuciones | Bajo |
