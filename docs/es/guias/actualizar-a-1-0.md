---
doc_type: guide
status: normative
version: 1.0.0.post2
verified: 2026-12-14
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

# Actualizar un workspace de 0.9.0 a 1.0.0

ArqUX 1.0.0 endurece la lectura de archivos `.cortex`: cada archivo declara su dialecto en la primera línea (`$0:format`). Los workspaces creados por 0.9.0 contienen archivos escritos **antes** de esa regla, así que tras `pip install -U arqux` las lecturas responden con un error **accionable** — nunca una traza:

```text
OUT-ERROR code=PARSE_ERROR kind=format_old \
  remediation=archivo en formato anterior (sin $0:format). \
  Previsualice la migración: arqux cortex-migrate <ruta> — \
  aplique con: arqux cortex-migrate <ruta> --apply \
  G010_FORMAT_REQUIRED @ 0:0 — Missing $0:format declaration
```

El error nombra el archivo y el comando correcto. La corrección es una **migración de formato única** que reescribe la cabecera y el sello — no toca tu contenido (entradas, ciclos, tareas, evidencias e identidades sobreviven byte a byte).

> Algunos archivos ya vendrán migrados: 0.9.0 sembraba ciertos `.cortex` desde plantillas que ya llevaban `$0:format`. Esos leen directamente; la migración los marca `unchanged`.

## Antes de empezar

```bash
arqux backup --path /ruta/al/workspace   # copia .tar.gz con sha256 de .arqux/
pip install -U arqux                      # 0.9.0 → 1.0.0
```

## Paso 1 — Vista previa (no escribe nada)

```bash
arqux cortex-migrate /ruta/al/workspace
```

Devuelve un informe por archivo (`migrated`, `unchanged`, `unreadable`, `unparseable`) más un resumen `N file(s), M failure(s)`. Revisa el plan antes de aplicar.

## Paso 2 — Aplicar

```bash
arqux cortex-migrate /ruta/al/workspace --apply
```

Cada escritura es atómica y conserva un `.bak` verificable junto al archivo. Si alguna fila falla, el lote **continúa con el resto** y termina con `exit != 0` — nunca reporta éxito global con fallos ocultos.

## Paso 3 — Verificar

```bash
arqux status --path /ruta/al/workspace
arqux doctor --path /ruta/al/workspace
```

Ciclos, tareas, evidencias e identidades deben leer con los valores sembrados en 0.9.0.

## Paso 4 — Idempotencia garantizada

Vuelve a pasar la migración las veces que quieras:

```bash
arqux cortex-migrate /ruta/al/workspace --apply   # segunda pasada: todo `unchanged`
```

La segunda pasada no modifica ni un byte: la comparación es sobre el contenido canónico, no sobre el texto re-serializado (este fue el bug del doble escape en cadenas multilínea).

## Si una fila falla

| Estado | Significado | Qué hacer |
|---|---|---|
| `unreadable` | El archivo no se pudo leer (IO/encoding) | Revisar permisos; restaurar desde `.bak` o backup |
| `unparseable` | No es CORTEX válido en ninguna versión | Revisar el archivo a mano; restaurar backup |
| `error` | Fallo interno reportado con `message` | Reintentar; si persiste, restaurar backup |

Restaurar un archivo concreto desde su `.bak`:

```bash
arqux call cortex.restore_backup path=<archivo>.bak dry_run=true   # vista previa
arqux call cortex.restore_backup path=<archivo>.bak dry_run=false  # aplica
```

Restaurar todo el `.arqux/` desde el backup del paso 0:

```bash
arqux restore --from <backup>.tar.gz --path /ruta/al/workspace
```

## Lo que NO hay que hacer

- **No re-selles masivamente** (`cortex-seal`) para un fallo de formato: el sello no es el dialecto; `cortex-migrate` reescribe formato *y* sello juntos.
- **No edites los `.cortex` a mano** para añadir cabeceras: el writer canónico calcula estructura y sello; una edición manual deja el archivo inconsistente y peor diagnosticado.
- **No borres los `.bak`** hasta haber verificado la relectura (paso 3).

## Workspaces multi-proyecto

`cortex-migrate` acepta el **root del workspace** y recorre todos los `.arqux/` de los proyectos registrados. Una sola pasada cubre el árbol completo; el informe lista cada archivo con su ruta para que sepas qué proyecto migró.

## Ver también

- [Errores](../referencia/errores.md) — catálogo con `G010_FORMAT_REQUIRED`, `PARSE_ERROR`, `MIGRATION_REQUIRED`
- [Referencia CLI](../referencia/cli.md) — `cortex-migrate`, `doctor`, `backup`, `restore`
- [Despliegue](despliegue.md) — hardening posterior al upgrade

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.0.0 · verificado 2026-12-14 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->
