<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="./docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<!-- /DOC-BRAND -->

<div align="center">

# ⬡ ArqUX

**Coordina personas y agentes de IA alrededor de políticas y conocimiento compartidos.**

[![Version](https://img.shields.io/badge/version-1.0.0-167A55?style=flat-square&labelColor=050807)](CHANGELOG.md)
[![Licencia](https://img.shields.io/badge/licencia-Apache--2.0-2EC98D?style=flat-square&labelColor=050807)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-8FE3C0?style=flat-square&labelColor=050807)](https://www.python.org/)
[![Coverage](https://img.shields.io/badge/coverage-74%25-orange)](https://github.com/FidelErnesto03/arqux/actions/workflows/ci.yml)
[![Agents](https://img.shields.io/badge/agents-7-red)](https://github.com/FidelErnesto03/arqux)
[![Tests](https://img.shields.io/badge/tests-3742-8FE3C0?style=flat-square&labelColor=050807)](.github/workflows/ci.yml)
[![CI](https://github.com/FidelErnesto03/arqux/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/FidelErnesto03/arqux/actions/workflows/ci.yml)
[![Portal](https://img.shields.io/badge/portal-local%20solo%20lectura-2E9C8B?style=flat-square&labelColor=050807)](#portal-local)
[![Handlers](https://img.shields.io/badge/MCP%20Handlers-139-167A55?style=flat-square&labelColor=050807)](HANDLERS.md)

[Empezar](#quick-start) · [Portal](#portal-local) · [Arquitectura](#arquitectura) · [Documentación](#documentación)

</div>

---

> **Estado 1.0.0 (local).** Este repositorio ejecuta la 1.0.0. Si PyPI todavía
> publica la línea 0.9.x, instala desde el repositorio.

## El problema

Los agentes olvidan, improvisan y nadie puede probar qué sabían cuando actuaron.
La memoria agéntica habitual es estadística: recall probabilístico, sin
integridad y sin rastro. ArqUX mueve la gobernanza a la capa de almacenamiento y
proceso — no al prompt.

## En 30 segundos

ArqUX se coloca **debajo** de tu stack de agentes y convierte el trabajo en
estado gobernado: ciclos, blueprints, tareas y criterios; memoria CORTEX;
evidencia consultable; identidades con límites. Todo en archivos, todo
verificable. El modelo razona; ArqUX gobierna.

```bash
arqux init          # workspace gobernado
arqux ui            # portal local de solo lectura
```

| MCP | Identidades | Portal | Suite |
|:--:|:--:|:--:|:--:|
| **132** handlers | **7** contratos | **37** lecturas | **3742** tests |

## Elige tu entrada

| Si quieres… | Ve a |
|---|---|
| **Usarlo ya** | [Quick start](#quick-start) · [`docs/es/tutorial/inicio-rapido.md`](docs/es/tutorial/inicio-rapido.md) |
| **Ver el estado real** | [Portal local](#portal-local) · `arqux ui` · `arqux://portal` |
| **Entender el diseño** | [Arquitectura](#arquitectura) · [`ARCHITECTURE.md`](ARCHITECTURE.md) |
| **Integrar un agente** | [MCP](#mcp) · [`HANDLERS.md`](HANDLERS.md) |
| **Auditar** | [Calidad y seguridad](#calidad-y-seguridad) · [`EVIDENCE.md`](EVIDENCE.md) · [`THREAT_MODEL.md`](THREAT_MODEL.md) |

## Qué es y qué no es

| ArqUX **es** | ArqUX **no es** |
|---|---|
| La capa de gobernanza que hace gobernable tu stack | Una plataforma más que reemplaza tu stack |
| Memoria determinista en `.cortex` validados por CODEC-CORTEX | Un caché de prompts ni un personality pack |
| Ciclo completo: workspace → proyecto → ciclo → blueprint → tarea → AC | No reemplaza al modelo: conserva estado y evidencia |
| Evidencia sellada, consultable y exportable | Un servicio en la nube ni telemetría por defecto |
| Un portal local de solo lectura sobre el mismo registro de handlers que el MCP | Una skin de interfaz |

## Arquitectura

```mermaid
flowchart LR
  H["Humano / agente"] --> T["CLI · MCP · Portal"]
  T --> G["Handlers + permisos"]
  G --> C["CODEC-CORTEX"]
  C --> W[(".arqux del workspace")]
  C --> E["Evidencia · journal · firmas"]
```

Tres ideas sostienen el diseño:

1. **El archivo es el protocolo.** `AGENTS.md` + `.arqux/` son el contrato; no
   hay estado oculto en una sesión de chat.
2. **El trabajo se piensa antes de ejecutarse.** Ciclo → manifiesto → blueprint
   → tarea → criterio verificable.
3. **La lectura no muta.** CLI y MCP operan sobre el mismo registro con
   permisos; el portal agrega una frontera de solo lectura.

| Pieza | Frontera |
|---|---|
| **ArqUX Framework** | Gobernanza, handlers, ciclo de vida e identidad |
| **CODEC-CORTEX** | Formato y motor de memoria; no certifica la gobernanza |
| **Portal local** | Lectura humana del estado; no muta |

<details>
<summary><b>Workspace y proyecto: dos niveles, no uno</b></summary>

```text
workspace/                     ← contenedor gobernado
├── .arqux/
│   ├── meta-brain.cortex      memoria del workspace
│   ├── projects.cortex        registro de proyectos
│   ├── identities/            contratos de rol
│   └── skills/                capacidades reutilizables
└── mi-proyecto/               ← proyecto gobernado
    └── .arqux/
        ├── brain.cortex       memoria del proyecto
        ├── cycles/<CICLO>/    manifiesto · blueprints · tareas
        ├── timelog/           actividad por sesión
        └── issues/            incidencias trazables
```

El workspace nunca es un proyecto: aloja gobernanza de workspace y proyectos.
Cada proyecto tiene su cerebro, su ciclo activo y su evidencia.

</details>

## Capacidades

| Área | Qué obtienes |
|---|---|
| **Trabajo gobernado** | Ciclos con manifiesto, blueprints de 18 secciones, tareas, AC y compuertas |
| **Memoria** | `.cortex` con sigilos y secciones; HCORTEX para lectura humana; validación, GC y backups |
| **Evidencia** | PULSE consultable, bundles exportables y firmas Ed25519 |
| **Identidad** | 7 contratos con axiomas y límites; roles GOVERNOR · EXECUTOR · AUDITOR |
| **Sesiones y tiempo** | Contexto, checkpoints, cierre con resumen y timelog nativo |
| **Aprendizaje** | SES → LNG → KNW: experiencia, lección y conocimiento consolidado |
| **Autonomía** | Loops, watchdog de stalls, skills con procedencia e issues |
| **Multi-harness** | `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.opencode/` con detección de drift |
| **Portal local** | Workbench V6: proyectos, ciclos, blueprints, tareas, evidencia, búsqueda y gráficos ampliables |

## Portal local

La vista humana del mismo estado que leen los agentes: **37 handlers de lectura**,
sin mutaciones, en loopback y con token de workspace. Los gráficos de negocio
son SVG con **D3 modular** vendorizado (ISC); el grafo relacional y el ciclotrack
siguen custom. Fuera de este repositorio, el portal necesita `ARQUX_UI_STATIC`
apuntando al frontend compilado.

<p align="center">
  <img alt="Workbench V6 — Inicio" src="docs/assets/portal/workbench-1440.png" width="900">
</p>

| Entrada | Cómo |
|---|---|
| **Enlace inamovible** | `arqux://portal` — resuelve el puerto vivo y abre el navegador |
| **Comando** | `arqux ui` · `arqux ui --print-only` · `arqux ui --stop` |
| **Atajos** | `arqux ui --install` genera `Portal ArqUX.html` y el atajo del SO |
| **Descubrimiento** | `cat .arqux/serve.url` · `cat .arqux/serve.lock` |

```bash
arqux ui                 # abre (o inicia persistente si no hay portal)
arqux ui --install       # registra arqux://portal y genera atajos
arqux ui --print-only    # imprime la URL sin abrir
```

El portal se levanta con el primer stdio del workspace, **sobrevive** si queda
otro cliente activo y se apaga 15 s después del último.

<details>
<summary><b>Ciclo de vida y variables (detalle)</b></summary>

```mermaid
sequenceDiagram
  participant A as stdio 1
  participant B as stdio 2
  participant P as Portal detached
  A->>P: heartbeat + arranque
  B->>P: heartbeat (reutiliza)
  A->>P: termina stdio 1
  Note over P: sigue vivo: queda stdio 2
  B->>P: termina stdio 2
  Note over P: 15 s sin clientes → se apaga
```

- Primer stdio del workspace: levanta el portal **detached y supervisado**.
- Heartbeat cada **2 s**; un cliente es stale a los **10 s**.
- Sin clientes vivos: se apaga tras **15 s** y libera `serve.lock`.
- Un único listener por workspace; token en `serve.token` (0600) y log en
  `serve-ui.log` (0600, sin secretos).

| Variable | Default | Uso |
|---|---|---|
| `ARQUX_UI_AUTOSTART` | `1` | `0` desactiva el autostart desde stdio |
| `ARQUX_UI_PORT` | `43100` | Puerto preferido; si está ocupado, efímero |
| `ARQUX_UI_CLIENT_GRACE` | `15` | Segundos sin clientes antes de apagar |
| `ARQUX_UI_STATIC` | — | Ruta al frontend compilado |
| `ARQUX_UI_LAUNCHER` | — | Ejecutable usado por `arqux://portal` |

</details>

## Quick start

### 1. Instala

Requisitos: **Python 3.10+**; Linux verificado, macOS y Windows soportados por
diseño (sin runner en CI).

```bash
uv tool install --force --reinstall --refresh /ruta/a/ARQUX
# o
python -m venv .venv && source .venv/bin/activate
pip install /ruta/a/ARQUX
arqux --version   # 1.0.0
```

Extensiones opcionales: `arqux[comms]` y `arqux[voice]` (voz requiere
`faster_whisper`; sus tests se omiten si no está).

### 2. Inicializa el workspace

```bash
mkdir mi-workspace && cd mi-workspace
arqux init
```

Crea `AGENTS.md` y `.arqux/` con meta-brain, identidades, skills y plantillas.

```bash
cat AGENTS.md   # contrato que el agente debe leer primero
```

### 3. Registra un proyecto

```bash
mkdir mi-proyecto && cd mi-proyecto
arqux project init name=mi-proyecto
```

Crea `.arqux/brain.cortex` y la estructura de ciclos del proyecto.

### 4. Abre el primer ciclo y su blueprint

```bash
arqux cycle create name=CICLO-01
```

El ciclo nace en `draft`: sintetiza su manifiesto antes de crear el blueprint.

<details>
<summary>Manifiesto mínimo (<code>cycle.synthesize</code>)</summary>

```bash
arqux call cycle.synthesize cycle_id=CICLO-01 content='$1:{Propósito: validar el flujo gobernado.} $2:{Dentro: primer ciclo y blueprint. Fuera: trabajo real.} $3:{Objetivo: un blueprint bajo gobierno.} $4:{Regla: escrituras solo por handlers.} $5:{Puntos de control: ciclo y blueprint.} $6:{Índice de blueprints del ciclo.} $7:{Estado: prueba.} $8:{Regla: cierre con evidencia.} $9:{Calidad: salidas verificadas.}'
```

</details>

```bash
arqux call blueprint.create obj="Primer blueprint gobernado"
```

### 5. Conecta el agente y abre el portal

```json
{
  "mcpServers": {
    "arqux": {
      "command": "arqux",
      "args": ["serve"],
      "cwd": "/ruta/a/mi-workspace",
      "env": {
        "ARQUX_UI_STATIC": "/ruta/al/frontend/dist"
      }
    }
  }
}
```

Al iniciar el stdio, el portal queda disponible si el frontend es accesible.
Ábrelo con `arqux ui` o con `arqux://portal`.

## MCP

`arqux serve` expone el registro de handlers por stdio. Cualquier cliente MCP sirve; también
puedes ejecutar handlers sin MCP:

```bash
arqux call blueprint.list path=.
arqux call evidence.read event_id=<ID> path=.
```

La superficie completa —123 handlers, firmas y permisos— está en
[`HANDLERS.md`](HANDLERS.md) y [`docs/es/referencia/handler-guides.md`](docs/es/referencia/handler-guides.md).

## CLI

| Grupo | Comandos |
|---|---|
| Bootstrap y estado | `init` · `status` · `project` · `cycle` · `context` · `lessons` |
| Lectura y auditoría | `evidence` · `task` · `issue` · `corpus` · `call` · `handlers` |
| Escritura gobernada | `blueprint` · `migrate` · `cortex-migrate` · `skill` |
| Autonomía | `loop` · `loop-watch` · `protocol` |
| Sesiones y runtime | `serve` · `serve-ui` · `ui` · `session-bridge` · `comms-serve` · `voice-serve` |
| Diagnóstico | `doctor` · `validate` · `cortex-verify` · `drift-check` · `render-diagram` |
| Entrega y política | `backup` · `restore` · `policy` · `push-delta` · `pull-policy` · `review` |

Referencia exacta: [`docs/es/referencia/cli.md`](docs/es/referencia/cli.md).

## Memoria CORTEX

Sigilos (`FCS`, `OBJ`, `BLP`, `WRK`, `LNG`, `KNW`, `DEC`, `SES`, …) y secciones
con nivel de supervivencia. CODEC-CORTEX (`>=1.0,<1.1`) aplica parser estricto,
escritura atómica y verificación posterior: si el artefacto queda malformado, la
escritura revierte. HCORTEX ofrece la lectura humana del mismo contenido.

```bash
arqux validate .arqux/brain.cortex
arqux cortex-verify .arqux/brain.cortex
arqux backup && arqux restore <backup.tar.gz>
```

Especificación normativa: [`docs/es/especificacion/`](docs/es/especificacion/).

## Identidades y permisos

| Rol | Responsabilidad |
|---|---|
| **GOVERNOR** | Decide y aprueba; no ejecuta a ciegas |
| **EXECUTOR** | Ejecuta dentro del contrato y registra evidencia |
| **AUDITOR** | Dictamina; no muta |

Siete contratos empaquetados: `alfred`, `auditor`, `executor`, `governor`,
`heimdall`, `jarvis`, `seshat`. El motor de permisos clasifica mutaciones, exige
HMAC cuando corresponde y aplica los modos estrictos. Ver
[`PERMISSIONS.md`](PERMISSIONS.md) y [`THREAT_MODEL.md`](THREAT_MODEL.md).

## Aprendizaje

```text
SES  sesión / evidencia observada
 ↓
LNG  lección operativa (causa · lección · prevención)
 ↓
KNW  conocimiento consolidado
```

```bash
arqux lessons --project     # lecciones del proyecto
arqux lessons --workspace   # lecciones elevadas al meta-brain
arqux elevate <lesson_id>   # revisar/elevar una lección
```

## Documentación

| Audiencia | Entrada |
|---|---|
| Evaluar el producto | [`docs/es/README.md`](docs/es/README.md) — índice canónico |
| Aprender haciendo | [`docs/es/tutorial/inicio-rapido.md`](docs/es/tutorial/inicio-rapido.md) |
| Leer en inglés | [`docs/en/README.md`](docs/en/README.md) — espejo EN |
| CLI, config, errores, formatos | [`docs/es/referencia/`](docs/es/referencia/) |
| Especificación CORTEX | [`docs/es/especificacion/`](docs/es/especificacion/) |
| Arquitectura y porqués | [`ARCHITECTURE.md`](ARCHITECTURE.md) · [`docs/es/explicacion/`](docs/es/explicacion/) |
| Evidencia y cumplimiento | [`EVIDENCE.md`](EVIDENCE.md) · [`docs/es/guias/evidencia-y-cumplimiento.md`](docs/es/guias/evidencia-y-cumplimiento.md) |
| Superficie MCP | [`HANDLERS.md`](HANDLERS.md) |

## Calidad y seguridad

| Calidad | Seguridad |
|---|---|
| **3372 tests Python + 63 JS** (2 omitidos: voz sin `faster_whisper`) | Loopback, token 0600 y cookie `SameSite=Strict` |
| CI en Python **3.10–3.12** con `pytest`, cobertura mínima **65 %** y `ruff` | Allowlist disjunta de handlers mutantes |
| E2E del portal: navegación, búsqueda, atención, móvil, teclado, evidencia y zoom | Rutas ancladas al workspace y CSP estricto |
| Validaciones de gobernanza en CI: init, conteo, hashes y permisos | Sin tráfico externo ni telemetría por defecto |

Reportes de vulnerabilidades: [`SECURITY.md`](SECURITY.md).

## Licencia y contribución

**Apache-2.0** — [`LICENSE`](LICENSE) · [`CONTRIBUTING.md`](CONTRIBUTING.md) ·
[`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) · [`CHANGELOG.md`](CHANGELOG.md).

---

<div align="center">

**⬡ ArqUX** — Audit. Replay. Query.

```text
El archivo es el protocolo.
La Q es el journal.
Tus datos quedan en tu terreno.
```

</div>

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0 · <a href="./docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
