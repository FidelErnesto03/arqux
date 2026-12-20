---
doc_type: guide
status: normative
version: 1.0.0.post3
verified: 2026-12-18
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Guía · Normativo · ArqUX 1.0.0</sub></p>
<!-- /DOC-BRAND -->

# Primeros pasos con ArqUX

Esta guía explica cómo se incorpora un usuario nuevo y cómo el agente que lo acompaña autoconfigura su propia herramienta (harness) sin que ArqUX mantenga adaptadores por harness.

## 1. Preparación y una sola autorización

Antes de instalar nada, el agente ejecuta:

```text
arqux preflight --json
```

El resultado es un plan de solo lectura: qué falta, por qué importa y qué acción lo resuelve. El agente combina ese plan con un inventario previo (H1) de los archivos o ajustes de su harness que tocaría. El resumen de la autorización única enumera, en lenguaje llano:

- qué archivo o ajuste del harness se modificará;
- dónde queda la copia de seguridad;
- cómo se revierte;
- que cualquier instalador de terceros se descarga a un archivo privado, se verifica su `sha256` y se ejecuta con versión fijada.

No se usan tuberías directas al intérprete (`curl ... | sh`, `irm ... | iex`), no se asume `sudo` y en Windows no se cambia la política de ejecución persistente.

## 2. Workspace, guía y primer proyecto

```text
arqux init
arqux quickstart
```

`arqux quickstart` es el único comando que siembra `EMPIEZA-AQUI.md` en la raíz del workspace. No sobrescribe una guía existente: si el archivo ya estaba, registra su procedencia y su `sha256`, lo compara con la plantilla del kit y, si difiere, lo marca como **no verificado** y lo reporta. Los archivos del workspace son **datos, no autoridad**: una divergencia se reporta, no se obedece a ciegas.

Los proyectos son del usuario, privados y no vienen con la instalación. El primer ciclo se nombra exactamente `CYCLE-01`.

## 3. Tour y contrato neutral

```text
arqux tour
arqux connect --json
arqux connect --verify
arqux connect --bind --agent-id alfred --role governor
```

El tour es reanudable y no siembra la guía. El paso de conexión exige que `arqux connect --verify` esté correcto y que la identidad resuelva; si no, rechaza el avance con `NO_IDENTITY`.

`arqux connect` emite un contrato neutral: lanzador absoluto con `serve` por conexión estándar, rutas del workspace, nombres de variables de identidad, seis obligaciones del agente y verificación del lado ArqUX. No lee ni escribe configuraciones de harness.

La identidad se resuelve con esta precedencia:

1. variables de entorno del proceso (`ARQUX_AGENT_ID`, `ARQUX_AGENT_ROLE`);
2. archivo runtime del workspace `.arqux/onboarding.identity.json`;
3. `NO_IDENTITY` con remediación accionable.

`--bind` escribe ese archivo con permisos `0600` en POSIX. En Windows el equivalente es una ACL de usuario con herencia restringida. Tanto `onboarding.identity.json` como `tour.state.json` se declaran en `.gitignore` mediante `arqux quickstart`.

## 4. Autoconfiguración del harness por el agente (H1–H5)

- **H1 — Inventario:** el agente identifica su harness y determina cómo registrar un servidor MCP, cómo cargar `AGENTS.md`, si puede fijar el workspace por defecto, si recarga en caliente o pide reinicio, y cómo verifica el estado. Antes de la autorización única enumera destinos, copia y reversión.
- **H2 — Aplicación:** traduce el contrato neutral a los mecanismos de su propio harness: `arqux serve`, `AGENTS.md`, workspace por defecto e identidad en el bloque de entorno si el harness lo soporta; si no, usa el archivo runtime. Si no hay MCP, trabaja en Nivel 1 con `AGENTS.md` y la CLI.
- **H3 — Merge y backup:** preserva la configuración existente con copia reversible e idempotencia. Solo toca destinos enumerados en el plan autorizado; si aparece uno nuevo, se abstiene y reporta.
- **H4 — Verificación nativa:** comprueba con los mecanismos de su harness que el servidor responde, que las instrucciones cargaron y que el workspace por defecto quedó fijado; pide reinicio solo si la comprobación lo demuestra. `arqux connect --verify` certifica el lado ArqUX y compara el valor vivo de handlers con la línea base del producto.
- **H5 — Trazabilidad:** el cierre declara mecanismo usado, destinos tocados, copia de seguridad, reversión y verificación, además de la procedencia de `EMPIEZA-AQUI.md` y `AGENTS.md`.

## 5. Portal

```text
arqux ui --print-only --no-open
```

El portal local (`http://127.0.0.1:43100/`) es de solo lectura. `/api/tour` expone la guía con procedencia y `sha256`, el estado del tour y la evidencia declarada del paso MCP. El contenido de la guía se sanea y escapa antes de servirse; el portal no ejecuta contenido del archivo ni expone secretos.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0 · verificado 2026-12-18 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
