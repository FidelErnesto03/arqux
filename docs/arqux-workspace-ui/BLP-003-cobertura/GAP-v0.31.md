# GAP — Prototipo C1-A vs v0.31

- **Fecha:** 2026-11-28
- **Alcance:** `docs/arqux-workspace-ui/C1-A-prototipo/` contra `docs/ArqUX_Workspace_UI_Diseno_v0.31_Especificacion_Maestra.md`.
- **Veredicto:** el prototipo es un **esqueleto técnico de seguridad/a11y**, no un prototipo C1-A conforme a v0.31. **No debe aprobarse como C1-A.**

## Brecha principal

| Requisito v0.31 | Prototipo actual | Brecha | Severidad |
|---|---|---|---|
| §4: 7 espacios de primer nivel (Inicio, Proyectos, Mi intervención, Agentes, Conocimiento, Trazabilidad, Gobierno) | 5 tabs (Workspace, Ciclo/BLP, Decisiones, Evidencia, Loops) | Faltan 2 espacios y los 11 módulos UI-01..UI-11 | **Crítica** |
| §4.1: espacio visual continuo, foco/selección/contexto separados, inspector | Un grafo simple + detalle textual | No hay shell continuo, inspector 360 px, breadcrumb ni separación foco/selección/contexto | **Crítica** |
| §4.3: zoom semántico Z0-Z3 con histéresis | Sin zoom semántico | Solo layout fijo de 7 nodos | **Crítica** |
| §4: perspectivas mapa mental, ciclo/flujo, grafo dirigido, timeline, indicadores, esquema textual | Un grafo + lista | Faltan flujo, timeline, indicadores y esquema textual sincronizado | **Crítica** |
| §5/§8.10: UI-01..UI-11 con visuales obligatorios | 5 vistas parciales | Faltan Inicio/KPI, Proyectos, Agentes, Conocimiento, Trazabilidad, Gobierno, Incorporación; las existentes no siguen el wireframe | **Crítica** |
| §8.7: shell 64/224/360, rail, búsqueda global, estado de conexión | Header + tabs | Sin rail, búsqueda, breadcrumb, inspector ni shell responsive | **Alta** |
| §8.11/§8.20: fixture Demo UX / `fixture-visual-03` (W-DEMO, P-ALFA, P-BETA, BLP-001, T-001/T-002, AC-01, EV-001, ISS-001, SES-001, L-001) | Fixture mínimo de 7 nodos (2 ciclos, 3 BLPs) | No es el fixture normativo; faltan proyectos A/B, tareas, criterios, issue, sesión, lección, política | **Crítica** |
| §8.11/§12.2: recorrido WF-01..WF-10 completo con simulación señalizada | WF-01..WF-10 inventados (no los de §5.13) | No se recorre el modelo normativo; no hay capturas ni simulación por pantalla | **Crítica** |
| §8.15: Freeplane FP-01..07: mapa bilateral, plegado, estabilidad espacial, teclado de primera clase | Grafo unilateral simple, sin plegado ni estabilidad | No hay mapa mental bilateral, plegado incremental ni anclas | **Alta** |
| §8.8/§8.16: gramática de nodos/aristas, medidas, tokens, temas claro/oscuro | SVG/Canvas básico, tokens propios | Sin gramática completa, tokens de marca, IBM Plex, temas, capturas 1440/1024/390 | **Alta** |
| §8.14/§13.3: VF-AC-01..15 y AC-FP01..20 | Tests de seguridad/a11y y smoke | No hay pruebas de navegación, foco, plegado, zoom, UX, responsive ni capturas | **Crítica** |
| §8.19: bake-off 20/60/200 nodos, p95, plegado, anclas, 5+30 repeticiones, capturas | Microbenchmark de 7 nodos | No es un bake-off válido; FPS y p95 no medidos | **Alta** |
| §8.13/§12.2: catálogo de componentes, matriz rutas/acciones, manual, matriz de conformidad | README y evidencias parciales | Faltan catálogo, matriz y manual | **Media** |

## Lo que sí cumple

- Offline real, sin `fetch`/XHR/WebSocket/CDN en runtime.
- Datos sintéticos, sin secretos ni paths reales.
- Cero mutaciones, sin dispatcher/MCP/HMAC/C1-B.
- Sin `localStorage`/`sessionStorage`/cookies/IndexedDB/service worker/telemetría.
- CSP estricta, sin `unsafe-*`, `nosniff`, `no-referrer`, `no-store`.
- Lista/tabla alternativa y teclado básico en el grafo.
- Demo loopback efímero, sin `owner.lock`.
- Tests 20/20, checks y smoke PASS.
- `SECURITY-A11Y-REVIEW.md` de Heimdall.

## Causa raíz

El alcance de BLP-003 se definió como “prototipo visual offline” genérico, no como los entregables C1-A de v0.31 §12.2: shell + 7 perspectivas + 11 módulos + fixture `fixture-visual-03` + WF-01..WF-10 + zoom semántico + inspector + capturas + gates VF/AC-FP. Se citó la spec, pero no se convirtió en ACs/tareas verificables. Es un defecto de definición del BLP, no solo de implementación.

## Opciones

| Opción | Efecto | Coste |
|---|---|---|
| **A. Reabrir BLP-003** | Reescribir §6/§12/§14 al alcance C1-A real; invalidar tareas/ACs actuales | Alto; mezcla base técnica con rediseño visual |
| **B. Cerrar BLP-003 como base técnica y abrir BLP-004** | BLP-003 queda como “esqueleto de seguridad/a11y, no C1-A”; BLP-004 cubre shell + 7 perspectivas + 11 módulos + fixture visual-03 + gates | Medio; preserva lo hecho y separa responsabilidades |
| **C. No cerrar BLP-003** | Queda `in_progress`/`blocked` hasta decisión | Bajo; no hay entrega C1-A |

## Recomendación

**Opción B.** Conservar BLP-003 como base técnica verificada y abrir **BLP-004 — C1-A Visual Prototype v0.31** con el alcance completo de §12.2, fixture `fixture-visual-03`, WF-01..WF-10, shell/inspector, zoom semántico, mapa bilateral, plegado, timeline, 11 módulos, capturas y gates VF-AC/AC-FP. No aprobar BLP-003 como C1-A.
