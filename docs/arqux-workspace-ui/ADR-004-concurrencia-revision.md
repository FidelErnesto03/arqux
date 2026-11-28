# ADR-004 — Concurrencia, Revisión y Coherencia Multiagente

- **Estado:** Propuesto (C0, BLP-002)
- **Revisión:** 2026-11-27 — Heimdall HMV-01..09; ver `BLP-002-cobertura/REVISION-HEIMDALL.md`.
- **Fecha:** 2026-11-27
- **SHA base:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Referencias normativas:** v0.31 §9.6, §9.8, §10.2, §13 AC-07/AC-08; ADR-002 §8.1, §8.2, §7.2; BLP-001 DECISIONES C0 #4,#5,#6; Heimdall H-04,H-05.

## Contexto
Múltiples procesos MCP pueden operar concurrentemente sobre el mismo workspace. La UI introduce un propietario HTTP único, pero no elimina concurrencia entre agentes. BLP-001 y v0.31 exigen control optimista y no-retry en resultado desconocido.

## Decisión
1. **Modelo:** concurrencia de agentes sí; concurrencia de usuarios humanos no (usuario humano único). La UI no introduce multiusuario.
2. **Revisión optimista:** toda mutación gobernada expuesta en UI incluye `expected_revision/hash` cuando el handler/fuente lo soporte. Si no hay precondición confiable, la capability permanece bloqueada.
3. **Conflictos:** mismatch de revisión o transición inválida => 409/INVALID_STATE equivalente; UI muestra conflicto, relectura y opción de rehacer con datos actuales. Nunca sobrescritura silenciosa.
4. **No-retry desconocido:** ante timeout/error de resultado desconocido, no reintentar automáticamente. Reconciliar por lectura canónica, evidencia, revisión e idempotency key si existe.
5. **Serialización UI = optimización local, no frontera de seguridad:** el dispatcher puede serializar mutantes para reducir carreras dentro del portal, pero la autoridad de concurrencia son los locks/transacciones/precondiciones del núcleo. Sin auditoría del núcleo, las capabilities mutantes permanecen bloqueadas aunque la UI serialice. No compartir estado mutable global de identidad/ctx; paralelizar lecturas solo con prueba de consistencia.
6. **Locks:** lifecycle locks (ADR-002 control/owner) **no sustituyen** locks de escritura del núcleo. Auditoría de locking/transacciones/journal del core requerida antes de mutaciones C3.
7. **Invalidación cross-MCP:** cambios confirmados desde cualquier MCP participante invalidan snapshots UI. `changes` por revisión/cursor; brecha de cursor => reconstruir snapshot. No asumir que PULSE cubre toda mutación.
8. **Traspaso propietario:** mutaciones deshabilitadas en `RECOVERING`; nueva generación; sesiones revocadas; reautenticación; no replay de POST.

## Alternativas consideradas
- **Mutex solo UI:** rechazado; no protege contra MCP concurrentes.
- **Last-write-wins:** rechazado; riesgo de pérdida de actualización.
- **Reintento automático:** rechazado para mutaciones con resultado desconocido.

## Consecuencias
- Positivas: integridad ante multiagente, UX honesta en conflictos.
- Negativas: algunas capabilities quedan bloqueadas hasta que el core exponga revisiones/idempotencia.

## Riesgos residuales
- Core sin garantías de transacción multiarchivo/multiproceso (R-2).
- Handlers sin expected_revision nativo.

## Verificación
- AC-07, AC-08, AC-SINGLE-16, AC-SINGLE-18.
- Pruebas de carrera en C1-B/C3.

## Condiciones de reapertura
- Cambio en modelo de journal/transacciones de ArqUX.
