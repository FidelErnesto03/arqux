---
doc_type: reference
status: normative
version: 1.0.0.post2
verified: 2026-12-10
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Referencia · Normativo · ArqUX 1.0.0</sub></p>
<!-- /DOC-BRAND -->

# Vault de credenciales por proyecto

Caja de seguridad cifrada para las credenciales de un proyecto. El valor vive
solo en `<proyecto>/.arqux/vault/vault.enc`; el índice (`vault.index`) y los
handlers MCP exponen metadatos, nunca valores.

## Inicialización

```bash
cd <proyecto>
arqux vault init
```

Crea o reutiliza la clave maestra `~/.config/arqux/vault.key` (32 bytes, 0600),
crea el vault y el índice vacíos, una política deny-all y registra la integridad
de la política y del uso. Re-ejecutar sobre un vault con entradas se rechaza
salvo `--reinit-empty` confirmado en TTY. `arqux vault verify` debe devolver
`ok`, `entries=0` y `key_mode=0600`.

## Alta y uso

```bash
# Alta individual (TTY; el valor no viaja por argv)
arqux vault set JENKINS_PASS --note "deploy tst"

# Importación estricta de un archivo KEY=VALUE
arqux vault import .config/credentials

# Uso por un agente: el valor se inyecta en el entorno del subproceso
arqux vault exec --only JENKINS_ -- jenkins-cli build ARTVERT/job

# Entrega humano->agente: solicitud de un solo uso
arqux vault request JIRA_TOKEN --reason "consulta LAB-311"
arqux vault fulfill VRQ-...
```

`--only`/`--keys` son obligatorios. Las shells y binarios no autorizados se
rechazan. `get --reveal` es humano-solo y exige TTY.

### Identidad del canal de ejecución

`vault exec` exige un actor verificado. Si el cliente MCP lanza la terminal
fuera del proceso del servidor, esa terminal no hereda `ARQUX_AGENT_ID` ni
`ARQUX_EXECUTION_KEY`. El agente debe pedir el binding al handler read-only:

```text
secret.exec_env({path:"EXPERTA"})
```

Devuelve `agent`, `project`, `scope`, `session`, `execution` y una línea
`shell`; nunca devuelve valores ni ejecuta comandos. Luego, en la terminal:

```bash
export ARQUX_AGENT_ID=... ARQUX_EXECUTION_KEY=exec-...
arqux vault exec --path . --only JENKINS_ -- jenkins-cli build ARTVERT/job
```

En Windows PowerShell el binding se aplica con
`$env:ARQUX_AGENT_ID="..."; $env:ARQUX_EXECUTION_KEY="exec-..."`; el campo
`shell` que devuelve `secret.exec_env` ya viene en la sintaxis del OS activo.

El handler exige que el contexto `exec-<clave>-<digest>.cortex` exista y que
agente y proyecto coincidan; si no, falla con `VAULT_IDENTITY_REQUIRED` o
`VAULT_IDENTITY_MISMATCH`. La política sigue decidiendo claves, binarios y
cuota. No se debe reutilizar el binding de otra sesión o proyecto.

## Política

`.arqux/vault-policy.cortex` es deny-by-default:

```cortex
POL:agente{name:"agente", agent:"jarvis", project:"EXPERTA",
  allow:"exec,request", keys:"JENKINS_*,GITLAB_*",
  binaries:"/usr/bin/jenkins-cli,/usr/bin/python3",
  max_per_day:"20", expires_at:"2027-01-31", status:"current"}
```

Controles: claves/prefijos por agente y proyecto, binarios absolutos con
`realpath`, cuota diaria, vigencia, `reveal` humano-solo, kill switch
(`disable`) y auditoría PULSE por nombre de clave.

El nombre del agente se compara sin distinguir mayúsculas (`Alfred` coincide
con `agent:"alfred"`); el proyecto se compara exacto. Una regla solo de
metadatos no autoriza `exec`: `policy check` cuenta reglas activas, no permisos.

Alta o reemplazo de una regla (solo TTY del Arquitecto; valida binarios reales
y refresca la integridad):

```bash
arqux vault policy add --path . --name agente --agent alfred \
  --allow exec,request --keys 'JENKINS_*,GITLAB_*' \
  --binaries /usr/bin/curl --max-per-day 20 --expires-at 2027-01-31
```

### Diagnóstico de política

Para saber por qué una regla no aplica sin leer el archivo de gobierno:

```text
secret.policy({path:"EXPERTA", agent:"Alfred", action:"exec",
               key:"JENKINS_USER", binary:"/usr/bin/curl"})
```

Devuelve `rules`, `decision`, `matching_rule` y `reasons` por regla (agente,
proyecto, acción, clave o binario), sin valores. También desde CLI:

```bash
arqux vault policy check --path . --explain --agent Alfred \
  --action exec --key JENKINS_USER --binary /usr/bin/curl
```

## Portal

`secret.list` y `secret.verify` están en `READ_ALLOWLIST`: la gestión de
proyecto los consume por el bridge del portal con `schema_version:1`,
paginación, conteos y sin valores. La pestaña **Credenciales** permite alta,
edición y baja humanas mediante `POST` same-origin con el token del portal; el
valor viaja solo en el body, nunca se devuelve, no se registra y no se guarda
en el estado de la UI. Es la superficie del Arquitecto, no un canal de agente:
la política y `vault exec` siguen igual. Las escrituras del portal no piden TTY
porque el navegador es la interfaz humana local; el riesgo residual sigue siendo
el mismo usuario del SO. El portal lee metadatos con contexto auditor; los
agentes MCP siguen necesitando una regla `read_metadata` para listar.

## Límites

La clave maestra y el mismo usuario del SO son la frontera. Un proceso del
usuario puede leer la clave; la política es cooperativa. No hay aislamiento
por usuario/contenedor en este alcance. La rotación es local: no revoca el
secreto en el sistema externo.

## Credenciales tipadas (v2)

Cada credencial declara su forma y guarda todos sus campos cifrados en la misma entrada:

| `kind` | Campos |
|---|---|
| `token` | `token` |
| `user_password` | `username`, `password` |
| `client_secret` | `client_id`, `client_secret` |
| `private_key` | `private_key`, `passphrase?` |
| `connection_string` | `dsn` |

El índice (`vault.index`, `schema_version=2`) expone `kind` y **nombres** de campos; nunca valores. `secret.list` mantiene compatibilidad de lectura con v1 (`compatible_schema_versions=[1,2]`).

```bash
# Campos por stdin JSON (los valores no viajan por argv)
arqux vault set JIRA --kind user_password --stdin-json <<'JSON'
{"username": "alfred", "password": "..."}
JSON

# Mapeo explícito de campos a variables de entorno para exec
arqux vault set JIRA --kind user_password --stdin-json \
  --env-map username=JIRA_USER --env-map password=JIRA_PASS <<'JSON'
{"username": "alfred", "password": "..."}
JSON

arqux vault exec --only JIRA_ -- some-command
```

## Grants explícitos

Un grant del Arquitecto autoriza el uso de una credencial del proyecto y prevalece sobre la allowlist de agente/clave/cuota. Está ligado a proyecto+credencial+agente+ejecución+propósito+TTL y, opcionalmente, a un binario absoluto; queda auditado sin valores.

```bash
arqux vault grant add JIRA --agent alfred --purpose "cargar horas" --ttl-minutes 60
arqux vault grant list
arqux vault grant revoke GRT-...
```

Precedencia: **invariantes > grant > guardarraíles de política > deny**. El grant nunca autoriza shells (`sh`, `bash`, `env`, `xargs`, `find -exec`), no salta la allowlist de binarios, ni reactiva `disabled`, ni extiende `expires_at`, ni evita auditoría/tamper/0600. Desde la app se crea por `POST /api/secret_grant` (humano same-site).

## Política observable y editable

- `secret.policy.get` / `secret.policy.list`: lectura estructurada con `revision`, sin valores; requieren governor/auditor o `read_metadata`.
- CLI: `arqux vault policy get`, `diff --file`, `edit --file` (TTY, `--expected-revision`).
- Portal: `POST /api/secret_policy_update` con `content`, `expected_revision` y `diff`; valida esquema, escribe atómico y audita `vault_policy_change`. Política inválida, tampereada o con revisión obsoleta falla cerrado.

## Migración

`arqux vault migrate` convierte entradas legacy (`value`) a `kind=token`/`fields.token` de forma idempotente, rota `.bak` y deja el índice en `schema_version=2`. La versión del sobre cifrado y su AAD no cambian (compatibilidad BLP-009).

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0 · verificado 2026-12-10 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
