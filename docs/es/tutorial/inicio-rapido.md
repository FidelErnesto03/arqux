---
doc_type: tutorial
status: informative
version: 1.0.0
verified: 2026-12-12
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Tutorial · Informativo · ArqUX 1.0.0</sub></p>
<!-- /DOC-BRAND -->

# Inicio rápido — tu primer workspace gobernado en ~10 minutos

Construirás un workspace ArqUX desde cero: instalarás el paquete, inicializarás la gobernanza, registrarás un proyecto con su primer ciclo y blueprint, y conectarás un agente real por MCP. Al final, el agente responde preguntas que solo puede saber leyendo el brain del proyecto.

## Lo que necesitas

- Python 3.10+ y ~10 minutos.
- Un cliente MCP (Claude Desktop en el ejemplo; cualquier cliente stdio sirve).
- Linux o macOS — los comandos se verificaron en Linux (ArqUX 1.0.0 desde el código fuente; PyPI puede servir aún 0.9.x).

## Paso 1 — Instala ArqUX

```bash
git clone https://github.com/FidelErnesto03/arqux.git
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ./arqux
arqux --version   # 1.0.0
```

Verás una versión `1.0.0` en la última línea.

## Paso 2 — Define tu identidad e inicializa el workspace

```bash
export ARQUX_AGENT_ID=alfred
export ARQUX_AGENT_ROLE=governor
mkdir mi-espacio && cd mi-espacio
arqux init
```

Verás:

```text
OUT-MIN workspace=./.arqux governor=Alfred workspace.init ok
```

`arqux init` exige `ARQUX_AGENT_ID`; sin identidad se detiene con `NO_IDENTITY`.
Si falta el rol, el primer actor se promueve a gobernador. `arqux project init`
exige `ARQUX_AGENT_ROLE=governor`; con el rol por defecto (`executor`) responde
`PERMISSION_DENIED`.

Acabas de crear `AGENTS.md` y `.arqux/`:

```text
mi-espacio/
├── AGENTS.md
└── .arqux/
    ├── meta-brain.cortex   # memoria del workspace + registro de proyectos
    ├── identities/         # 7 contratos de rol
    └── skills/
```

El registro de proyectos vive en `meta-brain.cortex` (`$10 REGISTRY`); no se
crea `projects.cortex`.

> La identidad del *agente* la define su lectura de `AGENTS.md`; `ARQUX_AGENT_ID` identifica al operador que ejecuta las operaciones gobernadas.

## Paso 3 — Registra un proyecto

```bash
mkdir mi-proyecto && cd mi-proyecto
arqux project init name=mi-proyecto
```

El proyecto queda registrado como `DOM:mi-proyecto` en
`../.arqux/meta-brain.cortex` y crea `.arqux/brain.cortex` — la memoria
gobernada del proyecto.

## Paso 4 — Crea el primer ciclo y su manifiesto

```bash
arqux cycle create name=CICLO-01
```

Verás:

```text
OUT-WORK cycle_id=CYCLE-01 status=draft ... cycle.create ok id=CYCLE-01 status=draft
```

El ciclo nace en `draft`: el manifiesto plantilla exige contenido real antes de alojar blueprints. Usa el `cycle_id` que devolvió el comando anterior, no el nombre. Rellénalo con una llamada:

```bash
arqux call cycle.synthesize cycle_id=CYCLE-01 content='$1:{Proposito: validar el flujo gobernado de punta a punta.} $2:{Dentro: primer ciclo y blueprint de prueba. Fuera: trabajo real.} $3:{Objetivo: un blueprint creado bajo gobierno.} $4:{Regla: escrituras solo via handlers.} $5:{Puntos de control: crear ciclo, crear blueprint. Fechas: hoy.} $6:{Indice de blueprints del ciclo.} $7:{Estado: prueba. Metricas: blueprints creados.} $8:{Regla: mutaciones solo por handlers. Regla: cierre con evidencia.} $9:{Calidad: salidas reales verificadas.}'
```

Verás:

```text
OUT-WORK cycle_id=CYCLE-01 sections_written=1,2,3,4,5,6,7,8,9 cycle.synthesize ok
```

## Paso 5 — Crea el primer blueprint

```bash
arqux call blueprint.create obj="Primer blueprint de prueba"
```

Verás:

```text
OUT-WORK blueprint_id=BLP-001 cycle=CYCLE-01 status=draft markers=BLP:TITLE,BLP:1,...,BLP:18 blueprint.create ok
```

El blueprint es un documento de decisión de 18 secciones en `.arqux/cycles/CYCLE-01/blueprints/BLP-001.md` — existe antes de ejecutarse nada. Esa es la idea central: la arquitectura se piensa antes de mutarse.

## Paso 6 — Conecta un agente por MCP

`arqux serve` expone los handlers de gobernanza por stdio. Añade el servidor a tu cliente:

**Claude Desktop** — `claude_desktop_config.json`
(macOS: `~/Library/Application Support/Claude/` · Linux: `~/.config/Claude/`)

```json
{
  "mcpServers": {
    "arqux": {
      "command": "/ruta/absoluta/arqux/.venv/bin/arqux",
      "args": ["serve"],
      "cwd": "/ruta/absoluta/mi-espacio",
      "env": {
        "ARQUX_AGENT_ID": "alfred",
        "ARQUX_AGENT_ROLE": "governor"
      }
    }
  }
}
```

Sustituye las rutas por las absolutas de tu instalación y de `mi-espacio`.
La UI v0.7 se incluye en el paquete y el portal se sirve por defecto; añade
`"ARQUX_UI_STATIC": "/ruta/absoluta/a/otro/build"` solo si quieres sustituirla.

**Cualquier cliente stdio** debe arrancar `arqux serve` con `cwd` en
`mi-espacio` y las variables de identidad y rol en `env`. Si lo lanzas a mano
desde `mi-espacio/mi-proyecto`, vuelve primero:

```bash
cd .. && arqux serve
```

## Paso 7 — Verificación gobernada

Reinicia el cliente y pregúntale al agente algo que **solo puede saber por el brain**:

> ¿Qué proyecto hay en este workspace, qué ciclo está abierto y qué blueprint existe?

El agente consulta los handlers (`project.status`, `cycle.current`, `blueprint.list`) y responde: proyecto `mi-proyecto`, ciclo `CYCLE-01`, blueprint `BLP-001` en draft. Esa respuesta es la prueba: contexto real, no adivinanza.

## Funcionó si…

- [ ] `arqux init` creó `AGENTS.md` y `.arqux/` (exit 0)
- [ ] `.arqux/meta-brain.cortex` registra `DOM:mi-proyecto`
- [ ] `arqux project init` creó `.arqux/brain.cortex` en el proyecto
- [ ] `cycle.synthesize` devolvió `sections_written=1..9`
- [ ] `blueprint.create` devolvió `blueprint_id=BLP-001`
- [ ] El cliente MCP lista los tools de `arqux` y el agente responde con datos del brain

## Qué acabas de aprender

- La gobernanza es un directorio: `AGENTS.md` + `.arqux/`, sin servidor ni SDK.
- El trabajo se piensa antes de ejecutarse: ciclo → manifiesto → blueprint.
- El agente no adivina: lee el contrato y consulta handlers MCP.

## A dónde ir ahora

| Si eres… | Sigue con |
|---|---|
| Referencia exacta de comandos | [`../referencia/cli.md`](../referencia/cli.md) |
| Contrato de errores | [`../referencia/errores.md`](../referencia/errores.md) |
| Configuración (env vars, rutas, permisos) | [`../referencia/configuracion.md`](../referencia/configuracion.md) |
| Especificación del formato CORTEX | [`../especificacion/`](../especificacion/) |
| Arquitectura y decisiones | [`ARCHITECTURE.md`](../../../ARCHITECTURE.md) · [`../explicacion/`](../explicacion/) |

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0 · UI v0.7 · verificado 2026-12-12 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
