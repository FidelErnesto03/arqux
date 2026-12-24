# Auditoría de refresco y frescura — portal ArqUX v5

**Tarea:** BLP-026 · T-1.4 · **Dimensión:** estabilidad de refresco + modelo de frescura
**Origen:** reporte directo del Arquitecto — *«el refrescamiento genera saltos, impide un trabajo fluido y genera advertencias incómodas de refrescamiento o falta de él»*.

Cada hallazgo cita evidencia `archivo:línea` y mapea a un principio nombrado (§7.1).

---

## Mecanismo raíz del salto

Cada `render()` reconstruye la vista completa sustituyendo el subárbol del contenido:

- `app.mjs:350` — `$('inner').innerHTML = (connection==='error' ? source-warning : connection==='loading' ? source-warning : '') + page()`.
  Reemplazo ciego del `inner`: **no hay diff ni patching**. Al recrear el DOM se pierden
  posición de scroll, foco, estado de `<details>` abiertos, selección de texto y cualquier
  expansión manual no persistida en `UI`/`S`. → **salto**.

Frecuencia de ese reemplazo:

- `app.mjs:2216` — `setInterval(()=>{ if(ready && soft && !busy()) renderSoft() }, 500)` → re-render cada 500 ms.
- `app.mjs:2124` — `setInterval(checkRevision, 8000)` → sondeo de revisión cada 8 s.
- `app.mjs:2034` — `autoTimer = setInterval(()=>…refreshLive(true), autoMs)` → recarga viva según `#autoref` (15 s / 30 s / 1 min / 5 min).

Resultado: la vista se reconstruye de raíz a un ritmo alto; cada reconstrucción resetea scroll/foco → **«saltos» que impiden leer o actuar de forma fluida**.

## Salto por banner transitorio

- `app.mjs:350` — el bloque `<div class="source-warning">…</div>` se **inyecta delante** de `page()` solo en `connection==='loading'` o `'error'` y desaparece en `'live'`.
  Como es un elemento de ancho completo en flujo normal, su aparición/desaparición **desplaza verticalmente todo el contenido** → segundo tipo de salto (layout shift).

## Inventario de avisos de frescura (dispersos — no hay modelo único)

| Superficie | Qué muestra | Evidencia |
|---|---|---|
| `source-warning` (banner sobre contenido) | «Consultando fuente viva…» / «…no es una lectura actual» | `app.mjs:350` |
| `sourceBadge` (`.snapshot` en topbar) | `Conectando…` / estado | `index.html`, `app.mjs:1933` |
| `freshness()` | `Vivo · hace N min` / `Sin token · lectura congelada` / `Lectura no disponible` | `app.mjs:155` |
| `sourceMode()` | `Lectura viva` / `Última lectura válida (no actual)` / `Snapshot congelado` | `app.mjs:149` |
| `readbar`/`livectl` | `Local`/`Stale`/`Reading`/`DEMO` + `↻` + `#autoref` | `app.mjs:1933-1941`, `index.html` |
| `scopeStatus()` por proyecto | `Detalle leído…` / `Consultando…` / `Detalle no disponible…` / `Detalle anterior; revalidación requerida` / `pendiente de carga` + `↻`/`Cargar/Reintentar` | `app.mjs:1707` |
| `notice()` por vista (loading/error/empty) | avisos `Lectura no disponible`, `Reintentar` sueltos | `app.mjs:354,391,572,…` |
| `toast` | aviso puntual | `index.html` |

**≥6 superficies distintas** comunican frescura/fallo, con vocabulario y color propios. El usuario recibe señales parciales, redundantes y a veces contradictorias («Lectura viva» + «Se conserva la última fuente válida» en estados mixtos).

## Hallazgos (severidad / principio)

| # | Severidad | Hallazgo | Principio |
|---|---|---|---|
| R-01 | **Alta** | Re-render ciego del `inner` pierde scroll/foco/estado expandido → salto por actualización | Continuidad / control del usuario (Nielsen #3); carga cognitiva |
| R-02 | **Alta** | `source-warning` entra/sale y desplaza el contenido (layout shift) | Estabilidad visual; Gestalt (región común), CLS |
| R-03 | **Alta** | ≥6 superficies de frescura sin modelo unificado → ruido y contradicción | Consistencia (Nielsen #4); señal vs ruido |
| R-04 | Media | Re-render cada 500 ms (`renderSoft`) aun sin cambios perceptibles | Eficiencia; coste de interrupción |
| R-05 | Media | Avisos de «falta de refresco» compiten con el contenido que sí es válido | Jerarquía de atención; visibilidad del estado (Nielsen #1) |
| R-06 | Media | `Reintentar`/`Cargar` repetidos por vista, cada uno con su wording | Consistencia de acciones; affordance |

## Implicación para la spec (T-3.5 / CA-12)

La spec DEBE declarar un **contrato de refresco estable**:

1. **Actualización diferencial o anclada** — nunca reemplazo ciego del `inner`; preservar `scrollTop`, foco y estado expandido.
2. **Un único indicador de frescura** — punto en la topbar/encabezado que sustituye a los banners dispersos; estados `vivo` / `obsoleto` / `error` con calma (sin parpadeo), detalle bajo demanda.
3. **Transiciones sin desplazamiento** — loading/error se comunican en el indicador o en un contenedor de altura reservada, sin insertar/quitar bloques que empujen el contenido.
4. **Respeto al usuario** — el refresco automático nunca roba el foco ni mueve lo que se está leyendo/escribiendo.

El prototipo (T-4.1) demuestra el comportamiento con datos sintéticos.
