# ADR-005 — Dispatcher Común, Allowlist y Proyección DTO

- **Estado:** Propuesto (C0, BLP-002)
- **Revisión:** 2026-11-27 — Heimdall HMV-01..09; ver `BLP-002-cobertura/REVISION-HEIMDALL.md`.
- **Fecha:** 2026-11-27
- **SHA base:** `e11675dfe749c55c93a16261726982b2a3aecbe2`
- **Referencias normativas:** v0.31 §9.2, §9.5, §9.8, §10.2; ADR-002 §4.1, §8.1; BLP-001 DECISIONES C0 #3,#5,#6,#9,#10; Heimdall H-03,H-06,H-07.

## Contexto
La UI debe exponer capacidades gobernadas sin convertirse en bypass del MCP ni en espejo 1:1 de handlers agénticos. BLP-001 estableció que la superficie humana es supervisión/aprobación/verificación.

## Decisión
1. **Dispatcher común:** HTTP UI y MCP stdio usan el mismo pipeline: validación esquema, identidad/principal, permisos, políticas, integridad, estado/transición, ejecución, auditoría. HTTP no invoca `spec.fn` directamente.
2. **Allowlist de capabilities:** solo capabilities UI explícitamente aprobadas. No existe endpoint genérico para ejecutar handler arbitrario. Cada capability mapea a handler/capability, DTO entrada/salida, permisos, precondiciones, confirmación, auditoría y pruebas.
3. **Contexto no confiable:** el navegador no provee `ctx`, rol, identidad agéntica, secretos ni autoridad. El servidor construye contexto humano validado.
4. **CortexOUT→DTO:** respuestas a UI son DTO estructurados versionados (`api_version`, `revision`, `as_of`, `availability`, `source_refs`, etc.). No parsing ad-hoc de texto CortexOUT en cliente para decisiones de autorización/estado.
5. **Condicionales mutantes:** handlers con flags mutantes (`fix`, `force`, `apply`, `content`, `action!=preview`, `!preview`) se exponen solo en modo preview/read-only por defecto; mutación real requiere capability separada, gate explícito, confirmación y auditoría.
6. **Redacción:** DTO mínimo; IDs opacos; sin paths filesystem, sin secretos/tokens/HMAC, sin contenido sensible no autorizado. Autorización por campo/entidad/arista antes de revelar existencia.
7. **Loops/forms:** definición de loops en UI mediante formularios estructurados allowlisted; sin raw CORTEX libre; preview, confirmación, auditoría, límites.
8. **Deny-by-default (HMV-03):** rutas HTTP, métodos, content-types, tamaños de body y campos DTO se rechazan salvo allowlist explícita. Desconocido => 404/403 sin filtrar detalles. La allowlist es por capability y por campo, no blocklist.
9. **DTO desde datos tipados (HMV-03):** los DTO se construyen desde datos estructurados/tipados del handler, nunca parseando texto CortexOUT libre para decisiones de autorización/estado. Request/response con schema versionado; validación estricta de entrada y salida.
10. **Endurecimiento web (HMV-07):** assets estáticos solo desde bundle allowlisted; prohibido path traversal/symlinks; `X-Content-Type-Options: nosniff`; `Cache-Control: no-store` en respuestas sensibles; CSP `default-src 'self'; frame-ancestors 'none'`; CSRF en mutaciones; `Referrer-Policy: no-referrer`.
11. **Render seguro de contenido (HMV-06):** texto por defecto; sanitización allowlist; sin HTML activo; bloquear `javascript:` y `data:` no aprobados; SVG solo subset seguro o rasterizado; sin `unsafe-eval`; enlaces validados.

## Alternativas consideradas
- **Proxy HTTP genérico a REGISTRY:** rechazado; bypass y superficie excesiva.
- **Parsear CortexOUT en frontend:** rechazado; frágil e inseguro.

## Consecuencias
- Positivas: control de superficie, trazabilidad, menor riesgo de bypass.
- Negativas: más trabajo de proyección/DTO; algunas capacidades quedan diferidas.

## Riesgos residuales
- DTOs incompletos inducen UI ambigua; mitigar con `availability=unknown/partial`.
- Deriva schema/handler; mitigar con tests de contrato generados desde registry.

## Verificación
- AC-06, AC-09, AC-11, AC-13 v0.31.
- Pruebas negativas: handler fuera de allowlist, ruta/método/content-type no allowlisted, ctx injection, spec.fn bypass, path/secret leak, path traversal, headers/cache incorrectos, render de HTML/JS/SVG activo.

## Condiciones de reapertura
- Cambio mayor en modelo CortexOUT o registry de handlers.
