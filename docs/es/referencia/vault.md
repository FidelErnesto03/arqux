---
doc_type: reference
status: normative
version: 1.4.0
verified: 2026-12-10
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Referencia · Normativo · ArqUX 1.4.0</sub></p>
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

Crea o reutiliza la clave maestra `~/.config/arqux/vault.key` (32 bytes, 0600,
`O_CREAT|O_EXCL|O_NOFOLLOW`), crea el vault y el índice vacíos (`schema_version=3`),
una política deny-all si falta y registra la integridad. Re-ejecutar sobre un
vault con entradas se rechaza salvo `--reinit-empty` confirmado en TTY. Si existe
`vault.enc` sin clave maestra, la inicialización **falla cerrado** con
`VAULT_KEY_MISSING` y nunca regenera la clave. El portal ofrece el mismo
onboarding desde la UI humana same-site (`POST /api/vault_init` con confirmación);
la clave nunca cruza HTTP. `arqux vault verify` debe devolver `ok`, `entries=0` y
`key_mode=0600`.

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

`--only`/`--keys`, `--bind` o `--binding` seleccionan credenciales. El ejecutor
inyecta **todos** los campos según `kind` y `env_map`, valida nombres de variable
contra la denylist (`VAULT_ENV_FORBIDDEN`), colisiones (`VAULT_ENV_COLLISION`) y
autoriza por política/grant **antes de descifrar**. Las shells y binarios no
autorizados se rechazan. `get --reveal [--field F]` es humano-solo y exige TTY.

### Bindings y ergonomía agéntica

Un binding declara qué credenciales y variables necesita una ejecución; nunca
contiene valores ni identidad:

```bash
# Kind-driven: inyecta los campos con su env_map efectivo
arqux vault exec --bind JIRA -- python deploy.py

# Alias explícito por campo (repetible)
arqux vault exec --bind JIRA:username=JU,password=JP -- python deploy.py

# Perfil persistido (bindings.cortex, sigilo BND) creado por CLI TTY o portal
arqux vault binding add JIRA_DEPLOY --credential TEST_JIRA=username:JU,password:JP
arqux vault exec --binding JIRA_DEPLOY -- python deploy.py

# Plan sin descifrar ni ejecutar (decisión, regla/grant y nombres de variable)
arqux vault exec --binding JIRA_DEPLOY --explain -- python deploy.py
```

`secret.use_plan({credential|binding, command})` devuelve el mismo plan por MCP
(solo lectura, metadata-only, fuera de `READ_ALLOWLIST`); `secret.exec_env`
añade `ready_invocation` a la línea de binding. La capability de ejecución no se
persiste en historial, logs ni PULSE. `secret.kinds` / `GET /api/secret_kinds`
publican el catálogo de tipos (campos, secreto/multilínea y `env_map` defaults).

### Identidad del canal de ejecución

`vault exec` exige un actor verificado. Si el cliente MCP lanza la terminal
fuera del proceso del servidor, esa terminal no hereda `ARQUX_AGENT_ID` ni
`ARQUX_EXECUTION_KEY`. El agente debe pedir el binding al handler read-only:

```text
secret.exec_env({path:"EXPERTA"})
```

Devuelve `agent`, `project`, `scope`, `session`, `execution`, `shell` y
`ready_invocation`; nunca devuelve valores ni ejecuta comandos. Luego, en la
terminal (o copiando `ready_invocation` sin guardarlo en historial):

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
`realpath`, cuota diaria, vigencia efectiva (`expires_at`), `reveal` humano-solo,
kill switch (`disable`) y auditoría PULSE por nombre de clave. Se evalúan
**todas** las reglas aplicables: una regla con binario no permitido no corta la
evaluación antes de probar otras reglas o el grant. `--explain` y `secret.policy`
incluyen el grant usado (`grant_id`).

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

`secret.list` (v3), `secret.verify` y `secret.kinds` están en `READ_ALLOWLIST`:
la gestión de proyecto los consume por el bridge del portal con `schema_version`
actual, paginación, conteos y sin valores. Si el vault no está inicializado, la
pestaña **Credenciales** muestra onboarding accionable (`POST /api/vault_init`,
humano same-site con confirmación) y reintento; nunca queda bloqueada sin "+ Nueva".
La UI elige tipo desde `secret.kinds`, arma el formulario dinámico por campos
(secretos y multilínea), edita `env_map` y muestra `kind`/campos/variables sin
valores; la edición hace merge sin degradar el tipo y `clear_fields` limpia solo
campos opcionales. `POST /api/secret_set`, `POST /api/secret_remove` y
`POST /api/secret_bindings` son escrituras humanas same-origin con token; el
valor viaja solo en el body, nunca se devuelve, no se registra ni queda en estado
de la UI. Es la superficie del Arquitecto, no un canal de agente: la política y
`vault exec` siguen igual. Las escrituras del portal no piden TTY porque el
navegador es la interfaz humana local; el riesgo residual sigue siendo el mismo
usuario del SO. El portal lee metadatos con contexto auditor; los agentes MCP
siguen necesitando una regla `read_metadata` para listar o planificar.

## Límites

La clave maestra y el mismo usuario del SO son la frontera. Un proceso del
usuario puede leer la clave; la política es cooperativa. No hay aislamiento
por usuario/contenedor en este alcance. La rotación es local: no revoca el
secreto en el sistema externo.

## Credenciales tipadas (v3)

Cada credencial declara su forma y guarda todos sus campos cifrados en la misma entrada:

| `kind` | Campos |
|---|---|
| `token` | `token` |
| `user_password` | `username`, `password` |
| `client_secret` | `client_id`, `client_secret` |
| `private_key` | `private_key` (multilínea), `passphrase?` |
| `certificate` | `certificate` (multilínea), `private_key?` (multilínea), `chain?` (multilínea), `passphrase?` |
| `connection_string` | `dsn` |

Los tipos declaran por campo `secret` y `multilínea` (LF canónico, tolera CRLF).
`register_kind(kind_id, fields=[...], env_map_default=...)` extiende el catálogo y
la UI lo consume dinámicamente (`secret.kinds`). Los campos multilínea preservan LF.
El índice (`vault.index`, `schema_version=3`) expone `kind`, **nombres** de campos y
`env_map` (solo nombres de variables); nunca valores. `secret.list` mantiene lectura
v1/v2 (`compatible_schema_versions=[1,2,3]`).

`env_map` y los bindings validan nombres (`^[A-Z_][A-Z0-9_]*$`) y rechazan la
denylist: `ARQUX_*` (identidad/seguridad), `DYLD_*`, `PATH`, `LD_PRELOAD`,
`LD_LIBRARY_PATH`, `PYTHONPATH`, `NODE_OPTIONS`, `HOME`, `SHELL`, `BASH_ENV`,
`ENV`, `CDPATH` (`VAULT_ENV_FORBIDDEN`), además de colisiones
(`VAULT_ENV_COLLISION`). El tipo de una credencial existente es inmutable
(`VAULT_KIND_IMMUTABLE`); rotar solo reemplaza campos secretos y preserva los
demás. `import` de dotenv plano solo crea `token` (no infiere bundles).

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

Un grant del Arquitecto autoriza el uso de una credencial del proyecto y prevalece sobre la allowlist de agente/clave/cuota. Está ligado a proyecto+credencial+agente+ejecución+propósito+TTL y, opcionalmente, a un binario específico o a `"*"` (uso abierto); queda auditado sin valores. Un grant `until=session_end` vive hasta que cierre la sesión abierta referenciada: la sesión puede ser del proyecto del vault o de un subproyecto asociado (las credenciales del padre cubren sus subproyectos); la resolución automática falla cerrada si hay varias sesiones abiertas. El alcance de ejecución también acepta contextos de subproyectos registrados. Usa `--until session_end --session SESnnn --session-project <proyecto>` para fijar ambos.

```bash
arqux vault grant add JIRA --agent alfred --purpose "cargar horas" --ttl-minutes 60
arqux vault grant add CONQUISTADORES_WS --agent Alfred --purpose "API HTTP" --binary "*"
arqux vault grant list
arqux vault grant revoke GRT-...
```

Precedencia: **invariantes > grant > guardarraíles de política > deny**. Un grant con binario específico o vacío no salta la allowlist de `binaries` de la política. **Excepción ratificada por el Arquitecto (2026-12-21):** un grant de uso abierto (`binary:"*"`, creado por el Arquitecto en TTY o desde la UI same-site) autoriza `exec` de cualquier binario real no-shell sin exigir la allowlist de binarios. Siguen invariantes: la prohibición de shells (`sh`, `bash`, `zsh`, `dash`, `ksh`, `fish`, `env`, `xargs`, `find`, `busybox`), `disabled`, vigencia, binding a agente/proyecto/ejecución, TTL/revocación, auditoría/tamper/0600 y `exec requires a binary`. Con un grant abierto, intérpretes como `python3`/`node`/`perl` pueden leer el token inyectado en su entorno: el control efectivo es el alcance del token del proveedor, `disable`/revocación y el TTL. El CLI advierte al crear un grant abierto; la UI exige confirmación explícita (`confirm_open`).

Consumo HTTP con el token en el entorno, sin shell intermedia (curl 8.x con variables):

```bash
arqux vault exec --path <proyecto> --bind CONQUISTADORES_WS -- \
  curl --variable %CONQUISTADORES_WS \
       --expand-header 'Authorization: Bearer {{CONQUISTADORES_WS}}' \
       -s https://api.render.com/v1/owners
```

El shell expande `$VAR` antes de llamar a `arqux` y curl no expande variables de entorno dentro de `-H`; por eso se usa `--variable`/`--expand-header` (comillas simples). Las shells están prohibidas dentro de `vault exec`.

### Autorizaciones en el portal

La pestaña **Autorizaciones** (vista `grants` del proyecto) permite al Arquitecto listar, crear y revocar grants desde la UI same-site sin CLI:

- Lectura: `GET /api/secret_grant_list?path=<proyecto>` → handler `secret.grant.list` (metadatos: credencial, agente, propósito, binario/uso abierto, expiración, `until`, `session_ref`, `session_project`, estado efectivo active/expired/revoked, `has_execution` y `execution_masked`; nunca valores ni el `execution` completo). Exige token de sesión; el portal lee metadatos con contexto auditor (igual que `secret.list`); agentes MCP necesitan rol governor/auditor o regla `read_metadata`. Ante `VAULT_METADATA_DENIED` la UI muestra aviso honesto con Reintentar.
- Alta: `POST /api/secret_grant` (same-site + token) con `{project, credential, agent, purpose, ttl_minutes, execution?, binary?, confirm_open?, until?, session_ref?, session_project?}`. `binary` se normaliza con `strip`; `"*"` exige `confirm_open:true` (si no, 400 y no crea nada). La UI ofrece tres modos: específico, según política (`""`) y uso abierto (`"*"` con advertencia y checkbox de confirmación); TTL por defecto 60; el campo agente sugiere identidades conocidas con `<datalist>` y permite edición libre (match casefold). Con `until:"session_end"` la sesión se resuelve en el proyecto o sus subproyectos (vacío = automática solo si hay una abierta; `session_project` desambigua nombres repetidos).
- Revocación: `POST /api/secret_grant_revoke` (same-site + token) con `{project, grant_id, confirm:true}`; confirmación en dos pasos en la UI; el grant queda `status:"revoked"` y deja de autorizar.
- Nota operativa: si el daemon del portal se lanza sin rol (`ARQUX_AGENT_ROLE` fallback `executor`) y la identidad no es governor/auditor, la lectura de metadatos requerirá una regla `read_metadata`. La UI no edita `vault-policy.cortex`: un binario específico solo autoriza si figura en `binaries` de alguna regla `POL` (la vista avisa preventivamente con `secret.policy.list`).

## Política observable y editable

- `secret.policy.get` / `secret.policy.list`: lectura estructurada con `revision`, sin valores; requieren governor/auditor o `read_metadata`.
- CLI: `arqux vault policy get`, `diff --file`, `edit --file` (TTY, `--expected-revision`).
- Portal: `POST /api/secret_policy_update` con `content`, `expected_revision` y `diff`; valida esquema, escribe atómico y audita `vault_policy_change`. Política inválida, tampereada o con revisión obsoleta falla cerrado.

## Migración

`arqux vault migrate` convierte entradas legacy (`value`) a `kind=token`/`fields.token` y entradas v2 a v3 de forma idempotente, rota `.bak` y deja el índice en `schema_version=3`. El sobre cifrado (`VAULT_VERSION=1`) y su AAD (`project:<nombre>|v:1`) no cambian (compatibilidad hacia atrás); v3 solo agrega versión de entrada/índice, `env_map` en índice, catálogo/validación por tipo y normalización LF.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verificado 2026-12-10 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
