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

<!-- mcp-name: io.github.fidelernesto03/arqux -->

**Gobierno de proyectos con agentes de IA.**

Tus agentes cambian. Tus proyectos evolucionan. Tu criterio permanece.

ArqUX es un framework de código abierto para gobernar tus proyectos con agentes de IA. Delega con límites, conserva las decisiones y revisa las pruebas.

[![Version](https://img.shields.io/badge/version-1.4.0-167A55?style=flat-square&labelColor=050807)](https://github.com/FidelErnesto03/arqux/blob/master/CHANGELOG.md)
[![UI](https://img.shields.io/badge/UI-v0.10.0-2E9C8B?style=flat-square&labelColor=050807)](https://github.com/FidelErnesto03/arqux/blob/master/src/arqux/ui/static/UI-VERSION.json)
[![Licencia](https://img.shields.io/badge/licencia-Apache--2.0-2EC98D?style=flat-square&labelColor=050807)](https://github.com/FidelErnesto03/arqux/blob/master/LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-8FE3C0?style=flat-square&labelColor=050807)](https://www.python.org/)
[![Coverage](https://img.shields.io/badge/coverage-74%25-orange)](https://github.com/FidelErnesto03/arqux/actions/workflows/ci.yml)
[![Agents](https://img.shields.io/badge/agents-7-red)](https://github.com/FidelErnesto03/arqux)
[![CI](https://github.com/FidelErnesto03/arqux/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/FidelErnesto03/arqux/actions/workflows/ci.yml)
[![Portal](https://img.shields.io/badge/portal-local%20consulta-2E9C8B?style=flat-square&labelColor=050807)](#portal-local)
[![Handlers](https://img.shields.io/badge/MCP%20Handlers-181-167A55?style=flat-square&labelColor=050807)](https://github.com/FidelErnesto03/arqux/blob/master/HANDLERS.md)

[Web](https://arqux.ai/) · [Empezar](#quick-start) · [Portal](#portal-local) · [Arquitectura](#arquitectura) · [Documentación](#documentación)

</div>

---

> ArqUX es un framework de código abierto para quienes gestionan proyectos de
> software con agentes de IA — las decisiones, el historial de tareas y la
> evidencia quedan en tu workspace local. Incluye CLI y servidor MCP, con el
> núcleo funcionando igual en Linux, macOS y Windows.

```bash
pip install arqux
arqux --version            # → arqux 1.4.0
```

**Evalúalo:** [ejecuta una prueba de relevo](examples/handoff-evaluation/README.md#español)
con la CLI y un proyecto temporal, sin cuentas ni modelos de pago. El
[caso ilustrativo de pedidos](https://arqux.ai/es/caso/) explica la decisión
que se conserva entre sesiones. Para citar resultados, usa el
[registro del proyecto](CITATION.cff) y el tag o commit evaluado.
**Actualizas desde 0.9.x:** [guía de actualización](./docs/es/guias/actualizar-a-1-0.md).
**Actualizas desde 1.0.0:** `pip install -U arqux`.

**Alcance:** el portal funciona en loopback y prioriza la consulta y revisión.
Algunas operaciones administrativas tienen rutas gobernadas según el build.
La edición Personal está diseñada para un operador.

## El problema

Los agentes olvidan, improvisan y nadie puede probar qué sabían cuando actuaron.
La memoria agéntica habitual es estadística: recall probabilístico, sin
integridad y sin rastro. ArqUX mueve la gobernanza a la capa de almacenamiento y
proceso — no al prompt.

Una decisión de hoy puede condicionar varias entregas; si su motivo no queda
junto al trabajo, cada relevo vuelve a depender de ti.

## En 30 segundos

**ArqUX es un framework de código abierto para gobernar tus proyectos con agentes de IA.** Se coloca **debajo** de tu stack y convierte el trabajo en estado gobernado: ciclos, blueprints, tareas y criterios; memoria CORTEX; evidencia consultable; identidades con límites.

Delega con límites, conserva las decisiones y revisa las pruebas. Todo en archivos, todo verificable. El modelo razona; ArqUX gobierna.

```bash
export ARQUX_AGENT_ID=alfred
export ARQUX_AGENT_ROLE=governor
arqux init          # workspace gobernado
arqux ui            # portal local incluido (UI v0.10.0)
```

En Windows PowerShell: `$env:ARQUX_AGENT_ID="alfred"; $env:ARQUX_AGENT_ROLE="governor"`.

Las operaciones gobernadas requieren un actor con nombre. `arqux init` exige
`ARQUX_AGENT_ID`; sin rol, el primer actor se promueve a gobernador. `arqux
project init` exige `ARQUX_AGENT_ROLE=governor`; con el rol por defecto
(`executor`) responde `PERMISSION_DENIED`.

| MCP | Identidades | Portal | Suite |
|:--:|:--:|:--:|:--:|
| **181** handlers | **7** contratos | **60** lecturas | **3552** tests |

## Elige tu entrada

| Si quieres… | Ve a |
|---|---|
| **Usarlo ya** | [Quick start](#quick-start) · [`docs/es/tutorial/inicio-rapido.md`](https://github.com/FidelErnesto03/arqux/blob/master/docs/es/tutorial/inicio-rapido.md) |
| **Ver el producto** | [arqux.ai](https://arqux.ai/) · [Caso práctico](https://arqux.ai/walkthrough/) · [Documentación web](https://arqux.ai/reference/) |
| **Ver el estado real** | [Portal local](#portal-local) · `arqux ui` · `arqux://portal` |
| **Entender el diseño** | [Arquitectura](#arquitectura) · [`ARCHITECTURE.md`](https://github.com/FidelErnesto03/arqux/blob/master/ARCHITECTURE.md) |
| **Integrar un agente** | [MCP](#mcp) · [`HANDLERS.md`](https://github.com/FidelErnesto03/arqux/blob/master/HANDLERS.md) |
| **Auditar** | [Calidad y seguridad](#calidad-y-seguridad) · [`EVIDENCE.md`](https://github.com/FidelErnesto03/arqux/blob/master/EVIDENCE.md) · [`THREAT_MODEL.md`](https://github.com/FidelErnesto03/arqux/blob/master/THREAT_MODEL.md) |

## Qué es y qué no es

| ArqUX **es** | ArqUX **no es** |
|---|---|
| Un framework de código abierto para gobernar proyectos con agentes de IA | Una plataforma más que reemplaza tu stack |
| Memoria determinista en `.cortex` validados por CODEC-CORTEX | Un caché de prompts ni un personality pack |
| Ciclo completo: workspace → proyecto → ciclo → blueprint → tarea → AC | No reemplaza al modelo: conserva estado y evidencia |
| Evidencia sellada, consultable y exportable | Un servicio en la nube ni telemetría por defecto |
| Un portal local de consulta y revisión sobre el mismo registro de handlers que el MCP | Una skin de interfaz |

**Edición personal.** Un operador, varios agentes, un espacio local. Puedes seguir usando Git, tus pruebas y tu gestor de tareas. ArqUX gobierna el trabajo que pasa por su protocolo; no aísla el sistema operativo ni impide ediciones directas. La gestión centralizada y la colaboración multiusuario quedan fuera de esta edición. Para consultas breves o instrucciones que rara vez cambian, las funciones de tu asistente pueden bastar.

**Evidencia y cierre.** Una tarea marcada como terminada puede dejar la prueba pendiente; el cierre del plan revisa las constancias. La evidencia registra quién hizo la prueba, cuándo, con qué resultado y dónde está el original; la procedencia ayuda a revisar, pero el juicio final es tuyo.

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
3. **Lectura y escritura están separadas.** CLI y MCP operan sobre el mismo registro con
   permisos; el portal prioriza la consulta y la revisión.

| Pieza | Frontera |
|---|---|
| **ArqUX Framework** | Gobernanza, handlers, ciclo de vida e identidad |
| **CODEC-CORTEX** | Formato y motor de memoria; no certifica la gobernanza |
| **[Mesa de criterio](docs/es/guias/mesa-de-criterio.md)** | Contrasta lineamientos con tus agentes, revisa su procedencia y evalúa el resultado de cada cambio |
| **Portal local** | Consulta y revisión humana del estado; las escrituras pasan por el protocolo |

<details>
<summary><b>Workspace y proyecto: dos niveles, no uno</b></summary>

```text
workspace/                     ← contenedor gobernado
├── .arqux/
│   ├── meta-brain.cortex      memoria del workspace + registro de proyectos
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
Cada proyecto tiene su cerebro, su ciclo activo, sus objetivos, riesgos, decisiones y su evidencia.

</details>

## Capacidades

| Área | Qué obtienes |
|---|---|
| **Trabajo gobernado** | Ciclos con manifiesto, blueprints de 18 secciones, tareas, AC y compuertas |
| **Protocolo** | Estado, bloqueos y siguiente paso legal; un plan en borrador no se puede tomar y el rechazo dice qué falta |
| **Memoria** | `.cortex` con sigilos y secciones; decisiones y sus motivos; HCORTEX para lectura humana; validación, GC y backups |
| **Evidencia** | PULSE consultable, bundles exportables y firmas Ed25519 |
| **Identidad** | 7 contratos con axiomas y límites; roles GOVERNOR · EXECUTOR · AUDITOR |
| **Sesiones y tiempo** | Contexto, checkpoints, relevo, cierre con resumen y timelog; con varias sesiones abiertas hay que indicar cuál retomar |
| **Aprendizaje** | SES → LNG → KNW; lección local y conocimiento compartido, con excepciones que quedan en el proyecto |
| **Autonomía** | Loops, watchdog de stalls, skills con procedencia e issues |
| **Multi-harness** | Instrucciones para Codex, Claude Code, Gemini CLI y OpenCode; `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.opencode/` con detección de drift |
| **Portal local** | Workbench UI v0.10.0 incluida: proyectos, ciclos, blueprints, tareas, evidencia, búsqueda y gráficos ampliables |

## Portal local

La vista humana del mismo estado que leen los agentes: **57 superficies de lectura**,
en loopback y con token de workspace. La interfaz prioriza la consulta y la
revisión; el servidor conserva rutas de escritura gobernadas para credenciales,
políticas, identidades y CORTEX, no todas expuestas en cada build. Los gráficos de negocio
son SVG con **D3 modular** vendorizado (ISC); el grafo relacional y el ciclotrack
siguen custom. La **UI v0.10.0** se incluye en el paquete; `ARQUX_UI_STATIC` queda solo como override para un build propio.

<p align="center">
  <img alt="Workbench UI v0.10.0 — Inicio" src="https://raw.githubusercontent.com/FidelErnesto03/arqux/master/docs/assets/portal/workbench-1440.png" width="900">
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

### Organización directa de widgets por layout

En el Workbench, **Personalizar → En la página** activa la edición directa del layout activo. Cada sección y grupo anidado expone un asa de 44px; se puede arrastrar con ratón o táctil (Pointer Events) o mover con teclado (`Enter`/`Espacio`, flechas y `Escape`) dentro del mismo grupo. La edición es un borrador: **Guardar** persiste en `prefs.workbench.groups` vía `portal-state` con ETag, **Cancelar** descarta y **Restaurar vista** vuelve al orden por defecto. El orden se guarda por layout (`layoutName`, por ejemplo `home-overview`), los IDs posicionales heredados se migran a IDs estables y ningún refresco en vivo reconstruye el layout mientras hay una edición abierta.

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
| `ARQUX_UI_STATIC` | — | Override opcional del frontend; por defecto se sirve la UI v0.10.0 incluida |
| `ARQUX_UI_LAUNCHER` | — | Ejecutable usado por `arqux://portal` |

</details>

## Quick start

### 1. Instala

Requisitos: **Python 3.10+**; Linux (suite completa en CI), Windows y macOS
(smoke de CI con `arqux init` + tests de portabilidad). Empieza en una carpeta
vacía.

**Linux / macOS** (bash/zsh):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install arqux
arqux --version
```

**Windows** (PowerShell):

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install arqux
arqux --version
```

En `cmd.exe` la activación es `.venv\Scripts\activate.bat`. Para trabajar
sobre el código fuente: clona el repositorio y ejecuta `python -m pip install ./arqux`
(o `python -m pip install -e ".[dev]"`) dentro de la copia.

Extensiones opcionales: `arqux[comms]` (multiplataforma, soportada) y
`arqux[voice]` (**prototipo no terminado**: no es una capacidad soportada;
requiere Linux con PipeWire y modelos locales, sus tests se omiten si no está).

### 2. Define tu identidad

**Linux / macOS** (bash/zsh):

```bash
export ARQUX_AGENT_ID=alfred
export ARQUX_AGENT_ROLE=governor
```

**Windows** (PowerShell):

```powershell
$env:ARQUX_AGENT_ID="alfred"
$env:ARQUX_AGENT_ROLE="governor"
```

Las operaciones gobernadas requieren un actor con nombre. `arqux init` exige
`ARQUX_AGENT_ID`; sin rol, el primer actor se promueve a gobernador.
`arqux project init` exige `ARQUX_AGENT_ROLE=governor`; con el rol por defecto
(`executor`) responde `PERMISSION_DENIED`.

### 3. Inicializa el espacio de trabajo

```bash
mkdir arqux-workspace && cd arqux-workspace
arqux init
```

Crea `AGENTS.md` y `.arqux/` con meta-brain, identidades, skills y plantillas.

```bash
cat AGENTS.md   # contrato que el agente debe leer primero
```

### 4. Registra un proyecto

```bash
mkdir mi-proyecto && cd mi-proyecto
arqux project init name=mi-proyecto
```

Crea `.arqux/brain.cortex` y la estructura de ciclos del proyecto.

### 5. Abre el primer ciclo y su blueprint

```bash
arqux cycle create name=CICLO-01
```

Dale al ciclo un nombre que reconozcas. ArqUX devuelve su identificador en
`cycle_id`; usa ese valor, no el nombre, en el comando siguiente.

El ciclo nace en `draft`: sintetiza su manifiesto antes de crear el blueprint.

<details>
<summary>Manifiesto mínimo (<code>cycle.synthesize</code>)</summary>

```bash
arqux call cycle.synthesize cycle_id="<cycle_id-de-la-salida>" content='$1:{Propósito: validar el flujo gobernado.} $2:{Dentro: primer ciclo y blueprint. Fuera: trabajo real.} $3:{Objetivo: un blueprint bajo gobierno.} $4:{Regla: escrituras solo por handlers.} $5:{Puntos de control: ciclo y blueprint.} $6:{Índice de blueprints del ciclo.} $7:{Estado: prueba.} $8:{Regla: cierre con evidencia.} $9:{Calidad: salidas verificadas.}'
```

</details>

```bash
arqux call blueprint.create obj="Primer blueprint gobernado"
```

### 6. Conecta el agente y abre el portal

```json
{
  "mcpServers": {
    "arqux": {
      "command": "/ruta/absoluta/.venv/bin/arqux",
      "args": ["serve"],
      "cwd": "/ruta/a/arqux-workspace",
      "env": {
        "ARQUX_AGENT_ID": "alfred",
        "ARQUX_AGENT_ROLE": "governor"
      }
    }
  }
}
```

El cliente debe arrancar `arqux serve` con `cwd` en el workspace y las variables
de identidad y rol en `env`; el binario debe ser una ruta absoluta. En Windows el
comando es `.venv\Scripts\arqux.exe` (y `cwd` una ruta absoluta de Windows). El
portal se sirve desde la UI v0.10.0 incluida; `ARQUX_UI_STATIC` solo hace falta si
usas otro build. Ábrelo con `arqux ui` o con `arqux://portal`.

### 7. Mantén ArqUX al día

```bash
arqux update --check          # ¿hay versión nueva? (consulta PyPI)
arqux update                  # actualiza en una orden (sha256 verificado)
arqux update --install-cron   # comprobación diaria en tu crontab
```

`arqux update` descarga el wheel exacto de la última versión publicada en PyPI,
verifica su sha256 y lo instala con el mismo instalador que gestiona tu copia
(`uv tool` o `pip`). Con la comprobación diaria programada (o tras un
`arqux update --check`), `arqux status` muestra
`Actualización disponible: arqux X (instalada Y) — ejecuta: arqux update`.
Si vienes de una versión anterior a 1.2.2 (la que incorpora `arqux update`), la
actualización puntual es `uv tool upgrade arqux` o `pip install -U arqux`.

## MCP

`arqux serve` expone el registro de handlers por stdio. Cualquier cliente MCP sirve; también
puedes ejecutar handlers sin MCP:

```bash
arqux call blueprint.list path=.
arqux call evidence.read event_id=<ID> path=.
```

La superficie completa —181 handlers, firmas y permisos— está en
[`HANDLERS.md`](https://github.com/FidelErnesto03/arqux/blob/master/HANDLERS.md) y [`docs/es/referencia/handler-guides.md`](https://github.com/FidelErnesto03/arqux/blob/master/docs/es/referencia/handler-guides.md).

## CLI

| Grupo | Comandos |
|---|---|
| Bootstrap y estado | `init` · `status` · `project` · `cycle` · `context` · `lessons` |
| Lectura y auditoría | `evidence` · `task` · `template` · `issue` · `corpus` · `call` · `handlers` |
| Escritura gobernada | `blueprint` · `migrate` · `cortex-migrate` · `skill` |
| Autonomía | `loop` · `loop-watch` · `protocol` |
| Sesiones y runtime | `serve` · `serve-ui` · `ui` · `session-bridge` · `comms-serve` · `voice-serve` (prototipo no terminado) |
| Diagnóstico | `doctor` · `validate` · `cortex-verify` · `drift-check` · `render-diagram` · `update` |
| Entrega y política | `backup` · `restore` · `policy` · `push-delta` · `pull-policy` · `review` |

Referencia exacta: [`docs/es/referencia/cli.md`](https://github.com/FidelErnesto03/arqux/blob/master/docs/es/referencia/cli.md).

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

Especificación normativa: [`docs/es/especificacion/`](https://github.com/FidelErnesto03/arqux/tree/master/docs/es/especificacion/).

## Identidades y permisos

| Rol | Responsabilidad |
|---|---|
| **GOVERNOR** | Decide y aprueba; no ejecuta a ciegas |
| **EXECUTOR** | Ejecuta dentro del contrato y registra evidencia |
| **AUDITOR** | Dictamina; no muta |

Siete contratos empaquetados: `alfred`, `auditor`, `executor`, `governor`,
`heimdall`, `jarvis`, `seshat`. El motor de permisos clasifica mutaciones, exige
HMAC cuando corresponde y aplica los modos estrictos. Ver
[`PERMISSIONS.md`](https://github.com/FidelErnesto03/arqux/blob/master/PERMISSIONS.md) y [`THREAT_MODEL.md`](https://github.com/FidelErnesto03/arqux/blob/master/THREAT_MODEL.md).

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
arqux elevate --source .arqux/brain.cortex --target .arqux/learn-policies.cortex \
  --type KNW --lesson-id "<candidate-id>" --line contextual   # dry-run: no escribe
# obtén <candidate-id> de `cortex.learn`; añade --apply para aplicar
```

## Extensión VS Code

[`extensions/cortex-viewer/`](https://github.com/FidelErnesto03/arqux/tree/master/extensions/cortex-viewer/) incluye
**ArqUX CORTEX Viewer** — preview HCORTEX en vivo, validación en tiempo real,
edición bidireccional segura y un servidor LSP propio (`cortex-ls`). Empaqueta
con `npx vsce package` e instala el `.vsix` con
`code --install-extension`. Requiere `codec-cortex >= 1.0.1` resoluble por la
cadena Rust → Go → Python → Node.

## Documentación

| Audiencia | Entrada |
|---|---|
| Ver el producto en la web | [arqux.ai](https://arqux.ai/) · [Mapa](https://arqux.ai/es/) · [Caso práctico](https://arqux.ai/walkthrough/) · [Referencia](https://arqux.ai/reference/) |
| Evaluar el producto | [`docs/es/README.md`](https://github.com/FidelErnesto03/arqux/blob/master/docs/es/README.md) — índice canónico |
| Aprender haciendo | [`docs/es/tutorial/inicio-rapido.md`](https://github.com/FidelErnesto03/arqux/blob/master/docs/es/tutorial/inicio-rapido.md) |
| Leer en inglés | [`docs/en/README.md`](https://github.com/FidelErnesto03/arqux/blob/master/docs/en/README.md) — espejo EN |
| CLI, config, errores, formatos | [`docs/es/referencia/`](https://github.com/FidelErnesto03/arqux/tree/master/docs/es/referencia/) |
| Especificación CORTEX | [`docs/es/especificacion/`](https://github.com/FidelErnesto03/arqux/tree/master/docs/es/especificacion/) |
| Arquitectura y porqués | [`ARCHITECTURE.md`](https://github.com/FidelErnesto03/arqux/blob/master/ARCHITECTURE.md) · [`docs/es/explicacion/`](https://github.com/FidelErnesto03/arqux/tree/master/docs/es/explicacion/) |
| Evidencia y cumplimiento | [`EVIDENCE.md`](https://github.com/FidelErnesto03/arqux/blob/master/EVIDENCE.md) · [`docs/es/guias/evidencia-y-cumplimiento.md`](https://github.com/FidelErnesto03/arqux/blob/master/docs/es/guias/evidencia-y-cumplimiento.md) |
| Superficie MCP | [`HANDLERS.md`](https://github.com/FidelErnesto03/arqux/blob/master/HANDLERS.md) |

## Calidad y seguridad

| Calidad | Seguridad |
|---|---|
| **3881 tests Python** (suite completa en CI Linux; smoke de portabilidad + `arqux init` en Windows y macOS) + **86 JS** en el portal — [notas 1.1.0](https://github.com/FidelErnesto03/arqux/blob/master/RELEASE-NOTES-1.1.0.md) | Loopback, token 0600 y cookie `SameSite=Strict` |
| CI en Python **3.10–3.12** con `pytest`, cobertura mínima **65 %** (actual **74 %**) y `ruff` | Allowlist disjunta de handlers mutantes |
| E2E del portal (CI interno): navegación, búsqueda, atención, móvil, teclado, evidencia y zoom | Rutas ancladas al workspace y CSP estricto |
| Validaciones de gobernanza en CI: init, conteo, hashes y permisos | Sin tráfico externo ni telemetría por defecto |

Reportes de vulnerabilidades: [`SECURITY.md`](https://github.com/FidelErnesto03/arqux/blob/master/SECURITY.md).

## Licencia y contribución

**Apache-2.0** — [`LICENSE`](https://github.com/FidelErnesto03/arqux/blob/master/LICENSE) · [`CONTRIBUTING.md`](https://github.com/FidelErnesto03/arqux/blob/master/CONTRIBUTING.md) ·
[`CODE_OF_CONDUCT.md`](https://github.com/FidelErnesto03/arqux/blob/master/CODE_OF_CONDUCT.md) · [`CHANGELOG.md`](https://github.com/FidelErnesto03/arqux/blob/master/CHANGELOG.md).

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
<p align="center"><sub>ArqUX 1.4.0 · <a href="./docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
