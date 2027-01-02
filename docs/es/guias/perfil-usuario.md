---
doc_type: guide
status: normative
version: 1.4.0
verified: 2027-01-01
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Guía · Normativo · ArqUX 1.4.0</sub></p>
<!-- /DOC-BRAND -->

# Perfil de usuario en ArqUX 1.4.0

La persona con la que trabajan los agentes puede tener su propio contrato conductual: `.arqux/users/<usuario>.cortex`, en la raíz del workspace. El artefacto declara `usage:"user-profile"` y un descriptor `USR:<usuario>`; sus pautas `SKL:behavior_<clave>` viven en la sección `$6 LEARNING`, igual que en una identidad. La diferencia es de sujeto **y de forma**: la identidad guía al agente con reglas que lo gobiernan; el perfil **describe a la persona** — quién es, cómo trabaja, qué prefiere y cómo nos comunicamos — en tercera persona declarativa. Las entradas no son reglas para el agente: son conocimiento sobre el usuario del que el agente deriva su conducta — idioma, estilo, protocolos de revisión, límites de datos personales.

**Semántica de las pautas:** cada `SKL:behavior_*` formula un hecho o preferencia **de la persona**, en tercera persona declarativa y en el idioma de los artefactos del agente (inglés por canon): «The user prefers…», «He reviews every change before it is applied», «She communicates in Spanish». No se escriben como instrucciones dirigidas al agente («Respond in Spanish», «Always show the exact change»): el imperativo pertenece a la identidad del agente, no al perfil del usuario. La misma regla aplica a `when` y `exception`: describen la situación o el límite de la preferencia, nunca una orden. Ejemplo válido: `The user prefers concise answers led by the result.` Ejemplo inválido: `Keep answers concise; lead with the result.`

El perfil es **del usuario del sistema operativo**, con clave 1:1 al login del SO. Vive solo en el workspace: nunca en un proyecto ni en paquetes. Las pautas orientan el criterio y admiten excepciones; no son canon, no elevan facultades y no sustituyen las decisiones de impacto. La maquinaria de revisión, sellado y auditoría es la misma que la del [aprendizaje agéntico](aprendizaje-agente.md); este documento cubre solo lo propio del perfil.

## Cómo nace el perfil

`arqux quickstart` ofrece un paso opcional de perfil al inicializar el workspace, después del preflight:

1. Cuatro preguntas curadas — idioma de las respuestas, estilo preferido, protocolo de revisión y consentimiento de datos personales — con opciones cerradas. Nada de texto libre llega al artefacto sin validar.
2. Cada respuesta selecciona una plantilla determinista `SKL:behavior_*` (hasta cuatro, el límite del lote de transición). El lote completo se muestra en terminal y una única confirmación —en el idioma del asistente— equivale a la revisión humana.
3. La confirmación escribe por la misma vía plan/commit sellada que `user_record`: el artefacto se crea de forma perezosa en la primera escritura aprobada. Si se salta el paso —en cualquier pregunta, respondiendo en blanco, cancelando o en modo no interactivo— el init termina igual y el perfil puede completarse después con `user_record`.

El paso nunca bloquea el arranque: cualquier fallo lo reporta y continúa. Sin terminal interactiva (stdin sin TTY) se omite por completo.

## Consultar el perfil

`user_get` devuelve el artefacto del perfil activo. El sujeto se resuelve así:

- `user` explícito, o el usuario del sistema operativo (`getpass.getuser()`) si se omite.
- Normalización: NFKC, minúsculas, y todo carácter fuera de `[a-z0-9_.-]` se convierte en guion; no puede empezar por `_`, `.` ni `-`. Si no queda una clave válida se devuelve `INVALID_USER`. Ejemplo: `José.Pérez` → `jos-.p-rez`.
- La ruta es siempre `<workspace>/.arqux/users/<sujeto>.cortex`; no hay resolución a nivel proyecto.

| Vista | Devuelve |
|---|---|
| `contract` (defecto) | Descriptor `USR` (campos `name`, `os_user`, `display_name`, `role`, `status`), contenido íntegro, tamaño y hasta tres pautas vigentes con índice completo |
| `reflection` | Las mismas vistas de reflexión del aprendizaje agéntico — coincidencias por situación, interpretación, historial, evaluaciones, hipótesis pendientes — con namespace propio `user-pending/` |

`user_get` es de solo lectura: cualquier rol, incluido el auditor, puede consultarlo. Si el artefacto no existe devuelve `NOT_FOUND`; el perfil nace con la primera propuesta aprobada.

## Proponer un cambio

`user_record` usa el mismo vocabulario de transición que `identity_record`:

| Operación | Datos |
|---|---|
| Alta | `action=add`, clave inédita, pauta, `cause` obligatorio y condiciones `when`/`exception` opcionales |
| Corrección | `action=replace`, misma clave, `revision` vigente y formulación completa |
| Retiro | `action=retire`, clave, `revision`, `lesson` anterior exacto y motivo en `cause` |
| Hipótesis | `action=defer`/`discard` sobre `pending` propio del perfil |
| Evaluación | `action=assess` con `outcome` y `revision` vigente |
| Consolidación | `action=consolidate` con `sources` de dos a seis pautas propias |

A diferencia de la identidad, **`cause` es obligatorio siempre** y el sujeto viaja en `user` mientras `agent_id` identifica al agente que propone. `changes` admite hasta tres operaciones adicionales disjuntas en una sola revisión. La vista previa (`review` ausente o falso) nunca es permiso: la conformidad humana llega por el canal de revisión configurado, igual que en el aprendizaje agéntico.

```json
{
  "user": "vatrox",
  "agent_id": "alfred",
  "action": "add",
  "name": "response_style",
  "lesson": "The user prefers concise answers led by the result.",
  "cause": "quickstart onboarding",
  "when": "Any substantive reply",
  "exception": "When the user explicitly asks for detail",
  "review": true
}
```

Los límites de formato son los del contrato: clave con inicial minúscula y hasta 47 caracteres `[a-z0-9_]`; una línea por campo; 320 caracteres para la pauta, 180 para el motivo, 160 por condición; el contrato completo cabe en 12 288 bytes y 200 líneas. No se elimina contenido para hacer espacio.

## Separación, integridad y anti-bypass

- **Namespaces propios**: las hipótesis viven en `.arqux/user-pending/` y los recibos en `.arqux/user-audit/` — nunca en `behavior-pending/`/`behavior-audit/`, sin colisión con la identidad.
- **Anti-bypass**: la guarda de escritura protege las líneas `SKL:behavior_` dentro de `users/*.cortex` en **todas** las vías gobernadas — `cortex.entry.add/update/delete/move`, `cortex.write`, migraciones y restauraciones — y solo `user_record` puede modificarlas, dentro de una transición aprobada. Un intento directo devuelve `AtomicWriteError` con `non_bypassable`.
- **Permisos**: `user_record` es una operación mutante — exige rol con escritura y firma HMAC; el auditor nominal queda denegado. `user_get` permanece de solo lectura.
- **Descriptor estricto**: la entrada `USR` exige `name` igual a `os_user`, `status:"current"` y los cinco campos del contrato; el validador rechaza cualquier otra forma con `INVALID_USER_PROFILE`.

## Privacidad y exclusiones

El perfil contiene preferencias de una persona concreta: su tratamiento sigue la misma disciplina que el aprendizaje agéntico.

- **`arqux backup` excluye** `.arqux/users/`, `.arqux/user-pending/` y `.arqux/user-audit/` del archivo de respaldo del workspace — el perfil no viaja en backups.
- **Integridad**: `users/` y los namespaces `user-*` están fuera de `_TRACKED_TOP`, por lo que `governance.integrity.check` no los registra ni los reporta como deriva.
- **UI y doctor**: `serve_ui` excluye los directorios del digest de estado; `doctor` los reconoce como directorios legítimos del workspace y sugiere `.arqux/user-pending/` en `.gitignore` junto a `behavior-pending/`.
- **PII opt-in**: el descriptor nace con `display_name` y `role` vacíos. El paso de onboarding solo pregunta consentimiento de datos personales (sí/no) — nunca nombres, correos ni documentos. Las pautas no deben contener secretos, credenciales ni transcripciones, igual que las de identidad.
- Los archivos de `user-pending/` son JSON locales sin cifrar, sujetos a los permisos del sistema operativo — misma advertencia que `behavior-pending/`.

## Diagnóstico y recuperación

| Resultado | Conducta |
|---|---|
| `INVALID_USER` | La clave `user` no normaliza a `[A-Za-z0-9_.-]`; corregir el parámetro |
| `NOT_FOUND` | El perfil aún no existe; nace con la primera propuesta aprobada |
| `USER_NOT_LOCAL` / `INVALID_USER_PROFILE` / `INVALID_INTEGRITY` | El artefacto no es un perfil local válido o su sello no verifica; no regenerar sellos para ocultar corrupción |
| `IDENTITY_MISMATCH` / `STALE_REVIEW` | Confirmar identidad proponente y ejecución; releer antes de nueva revisión |
| `REVIEW_DECLINED` / `HUMAN_REVIEW_UNAVAILABLE` | Sin cambio; revisar el canal de conformidad, nunca registrar por otro mecanismo |
| `AtomicWriteError` (`non_bypassable`) | Una escritura gobernada intentó tocar `SKL:behavior_` fuera de transición aprobada; usar `user_record` |
| `WRITE_VERIFY_FAILED` / `RECOVERY_REQUIRED` | Inspeccionar evidencia y copia anterior; en el segundo caso detener cambios hasta reconciliar |

Cada revisión aceptada deja un recibo en `.arqux/user-audit/<evento>.json` con estados `approved`, `applied`, `rolled_back` — igual que el canal de identidad.

Para el detalle completo del ciclo propuesta→revisión→consolidación→evaluación (formulario MCP, canal de escritorio, límites de capacidad, hipótesis con plazo), ver la [guía de aprendizaje agéntico](aprendizaje-agente.md): el perfil del usuario comparte esa maquinaria y sus límites.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verificado 2027-01-01 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
