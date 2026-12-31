# Plantilla de Tarea Ad-Hoc (TASK_TEMPLATE.md)

Plantilla canónica para crear una **tarea ad-hoc** gobernada fuera de un
Blueprint mediante `task.create`. Se consulta con `template.get(kind='task')`
(alias: `task`, `tarea`, `ad hoc`); no hace falta leer el filesystem.

> Para tareas **dentro de un Blueprint** usa su sección §14
> (`blueprint.task` / `- [ ] **T-N.x:** ...`). Este molde no reemplaza §14:
> describe una tarea T-NNN suelta en un ciclo.

## Campos de `task.create`

| Campo | Tipo | Requerido | Descripción |
|---|---|---|---|
| `obj` | string | sí | Objetivo concreto y verificable de la tarea. |
| `pre` | string[] | no | Precondiciones verificables antes de empezar. |
| `proc` | string[] | no | Pasos del procedimiento, en orden. |
| `ac` | string[] | no | Criterios de aceptación comprobables. |
| `blk` | string[] | no | Bloqueos o riesgos conocidos. |
| `assignee` | string | no | Identidad ejecutora; vacío deja la tarea en draft. |
| `complexity` | enum | no | `simple` \| `standard` \| `complex` (default `standard`). |
| `priority` | enum | no | `low` \| `medium` \| `high` (default `medium`). |
| `cycle` | string | no | Ciclo destino (p. ej. `CYCLE-01`); si se omite, el ciclo abierto. |

Los IDs de tarea son `T-NNN` (p. ej. `T-001`) y reinician por ciclo.

## Estructura mínima aceptada

```text
obj: "Objetivo verificable de la tarea"
pre: ["Precondición 1", "Precondición 2"]
proc: ["Paso 1", "Paso 2", "Paso 3"]
ac: ["Criterio de aceptación 1", "Criterio de aceptación 2"]
blk: ["Bloqueo o riesgo conocido"]
assignee: "jarvis"
complexity: "standard"
priority: "medium"
cycle: "CYCLE-01"
```

Equivalente como invocación de handler:

```text
task.create(obj="Objetivo verificable de la tarea",
            pre=["Precondición 1"],
            proc=["Paso 1", "Paso 2"],
            ac=["Criterio 1"],
            assignee="jarvis",
            complexity="standard",
            priority="medium",
            cycle="CYCLE-01")
```

`task.create` también acepta un string CORTEX `content` con las mismas claves
(`obj`, `pre[]`, `proc[]`, `ac[]`, `blk[]`, `assignee`, `complexity`, `priority`,
`cycle`): los valores del `content` ganan sobre los parámetros directos.

## Flujo gobernado

1. `template.get(kind='task')` — lee este molde.
2. `task.create(...)` — crea `T-NNN.cortex` en el ciclo abierto.
3. `task.claim(task_id='T-NNN')` — toma la tarea (si aplica).
4. `task.complete(task_id='T-NNN', evidence='...')` — cierra con evidencia.
