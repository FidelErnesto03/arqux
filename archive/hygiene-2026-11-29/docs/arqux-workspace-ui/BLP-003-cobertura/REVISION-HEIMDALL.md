# BLP-003 — Revisión de Seguridad y A11y (Loop Alfred ↔ Heimdall)

- **Fecha:** 2026-11-28
- **Revisor:** Heimdall
- **Ejecutor:** Alfred
- **BLP:** BLP-003 (CYCLE-18) — C1-A Prototipo visual offline
- **SHA base:** `e11675dfe749c55c93a16261726982b2a3aecbe2` (BLP-003 en working tree)
- **Refs:** v0.31, ADR-002 Portal Único Multi-Harness, ADR-003, ADR-005, THREAT-MODEL-STRIDE-local, DECISION-HMAC-OPCION-A, BLP-002.
- **Veredicto final:** **Aprobado para `ready`.** Sin hallazgos bloqueantes; observaciones menores incorporadas.

## Ronda 1 — hallazgos y disposición

| ID | Severidad | Hallazgo | Disposición |
|---|---|---|---|
| H-01 | Alta | Contradicción semántica de “evidence”: las reglas prohibían escribir “evidence” mientras el prototipo debía producir `EVIDENCIA-C1A.md`. | Se distinguió **evidence gobernada** (human_decision.record/journal/handler) de **evidencia del prototipo** (`docs/arqux-workspace-ui/C1-A-prototipo/`). Regla 5, AC-03, R-11 y §16 actualizados |
| M-01 | Media | “CSP enforce” no distinguía loopback (headers) de `file://` (meta CSP con límites). | Regla 7 y AC-06 ajustados; R-14 alineado |
| M-02 | Media | Checklist a11y incompleto: faltaban contraste, zoom/reflow y reduced motion. | Regla 8, AC-07, §13 y T-2.8 ampliados |
| M-03 | Media | Red de build limitada a dependencias, pero `npm audit`/SBOM también requieren red. | Regla 1, AC-01 y §13 aclarados como red de build permitida |
| M-04 | Media | Scan de persistencia sin comando ni prohibición de `sessionStorage`/cookies. | `npm run check:storage`; AC-12, regla 10, R-13 y §16 actualizados |
| M-05 | Media | Telemetría de motores candidatos no prohibida explícitamente. | Regla 9, AC-05, §13 y R-18 actualizados |
| M-06 | Media | Contrato de `npm run demo` no precisaba bind loopback/efímero. | §10 y regla 6 precisados |
| L-01 | Baja | Umbrales de bake-off sin baseline/navegador/hardware. | AC-05 y T-3.1 con baseline WF-03 |
| L-02 | Baja | `ss` sin fallback. | §13 con `ss`/`lsof`/`netstat` |
| L-03 | Baja | Objetivo sin mención de revisión Heimdall. | §2 actualizado |

## Ronda 2 — hallazgos y disposición

| ID | Severidad | Hallazgo | Disposición |
|---|---|---|---|
| H-02 | Alta | “Sin backend” era ambiguo frente al servidor estático de demo. | §2, §5, §6, §7 y §16 distinguen **backend de aplicación** (prohibido) de **servidor estático de demo loopback efímero** (permitido) |
| M-07 | Media | AC-13 (RendererAdapter sustituible) sin tarea de verificación. | T-3.9 agregada: test de swap sin tocar view models/DTOs |
| M-08 | Media | A11y sin ratios ni criterios concretos de zoom/reflow. | AC-07 y §13: contraste 4.5:1/3:1, zoom 200%, reflow 320 CSS px |
| M-09 | Media | `SECURITY-A11Y-REVIEW.md` sin responsable de registro. | §10 y §17: Alfred registra la revisión de Heimdall |
| L-04 | Baja | R-02 decía “sin backend/dispatcher”. | R-02: “sin backend de aplicación/dispatcher” |
| L-05 | Baja | AC-06 no citaba ADR-005. | AC-06 y regla 7 citan ADR-005 |

## Ronda 3 — verificación final

| Control | Resultado |
|---|---|
| Secciones §1-§18 | Presentes y completas |
| ACs | 14/14 definidos y verificables |
| Tareas | 25, con T-3.9 de swap |
| Riesgos | 17, con R-18 de telemetría |
| Placeholders de template | 0 |
| AC/tareas fuera de sección | 0 |
| Diagramas §5/§8/§9 | **PASS 3/3**, D1-D5 en `true` |
| Quality gates §18 | 7/7 en ✅ |
| `has_learning_recorded` | ✅ con lecciones aplicadas de BLP-002; lecciones de ejecución se registran al cierre |

## Condiciones de ejecución

- Sin mutaciones, sin dispatcher real, sin handlers HMAC-required, sin auth C1-B.
- Sin datos productivos, secretos, paths reales ni escritura en `.arqux/`.
- Demo solo `file://` o `127.0.0.1` efímero; no es el portal ArqUX, no toca `owner.lock`.
- Gates HRV-01..04 de BLP-002 permanecen activos para C1-B/C3.
- Cualquier desvío activa la Regla de Bloqueo (§16): DETENER_E_INFORMAR.

## Veredicto

**BLP-003 queda idóneo para `ready`.** La revisión de seguridad/a11y no encontró hallazgos bloqueantes tras las rondas 1 y 2. La ejecución puede comenzar cuando el Arquitecto lo autorice.
