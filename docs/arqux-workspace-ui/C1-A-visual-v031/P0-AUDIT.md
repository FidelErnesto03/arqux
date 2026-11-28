# P0 AUDIT — C1-A v0.31

- **Fecha:** 2026-11-28
- **Método:** Chrome headless + CDP; demo loopback efímero; contraste WCAG aparte.

## Contraste

Ver `A11Y-CONTRAST.md`: **PASS** 15/15 pares (4.5:1 normal).

## Responsive

| Viewport | Ruta | innerWidth | scrollWidth | Estado |
|---|---:|---:|---:|---|
| 1440px | inicio | 1440 | 1440 | PASS |
| 1440px | proyectos | 1440 | 1440 | PASS |
| 1440px | intervencion | 1440 | 1440 | PASS |
| 1440px | agentes | 1440 | 1440 | PASS |
| 1440px | conocimiento | 1440 | 1440 | PASS |
| 1440px | trazabilidad | 1440 | 1440 | PASS |
| 1440px | gobierno | 1440 | 1440 | PASS |
| 1440px | proyecto | 1440 | 1440 | PASS |
| 1440px | ciclo | 1440 | 1440 | PASS |
| 1440px | blp | 1440 | 1440 | PASS |
| 1440px | tarea | 1440 | 1440 | PASS |
| 1440px | mapa | 1440 | 1440 | PASS |
| 1024px | inicio | 1024 | 1024 | PASS |
| 1024px | proyectos | 1024 | 1024 | PASS |
| 1024px | intervencion | 1024 | 1024 | PASS |
| 1024px | agentes | 1024 | 1024 | PASS |
| 1024px | conocimiento | 1024 | 1024 | PASS |
| 1024px | trazabilidad | 1024 | 1024 | PASS |
| 1024px | gobierno | 1024 | 1024 | PASS |
| 1024px | proyecto | 1024 | 1024 | PASS |
| 1024px | ciclo | 1024 | 1024 | PASS |
| 1024px | blp | 1024 | 1024 | PASS |
| 1024px | tarea | 1024 | 1024 | PASS |
| 1024px | mapa | 1024 | 1024 | PASS |
| 768px | inicio | 768 | 768 | PASS |
| 768px | proyectos | 768 | 768 | PASS |
| 768px | intervencion | 768 | 768 | PASS |
| 768px | agentes | 768 | 768 | PASS |
| 768px | conocimiento | 768 | 768 | PASS |
| 768px | trazabilidad | 768 | 768 | PASS |
| 768px | gobierno | 768 | 768 | PASS |
| 768px | proyecto | 768 | 768 | PASS |
| 768px | ciclo | 768 | 768 | PASS |
| 768px | blp | 768 | 768 | PASS |
| 768px | tarea | 768 | 768 | PASS |
| 768px | mapa | 768 | 768 | PASS |
| 390px | inicio | 390 | 390 | PASS |
| 390px | proyectos | 390 | 390 | PASS |
| 390px | intervencion | 390 | 390 | PASS |
| 390px | agentes | 390 | 390 | PASS |
| 390px | conocimiento | 390 | 390 | PASS |
| 390px | trazabilidad | 390 | 390 | PASS |
| 390px | gobierno | 390 | 390 | PASS |
| 390px | proyecto | 390 | 390 | PASS |
| 390px | ciclo | 390 | 390 | PASS |
| 390px | blp | 390 | 390 | PASS |
| 390px | tarea | 390 | 390 | PASS |
| 390px | mapa | 390 | 390 | PASS |
| 320px | inicio | 320 | 320 | PASS |
| 320px | proyectos | 320 | 320 | PASS |
| 320px | intervencion | 320 | 320 | PASS |
| 320px | agentes | 320 | 320 | PASS |
| 320px | conocimiento | 320 | 320 | PASS |
| 320px | trazabilidad | 320 | 320 | PASS |
| 320px | gobierno | 320 | 320 | PASS |
| 320px | proyecto | 320 | 320 | PASS |
| 320px | ciclo | 320 | 320 | PASS |
| 320px | blp | 320 | 320 | PASS |
| 320px | tarea | 320 | 320 | PASS |
| 320px | mapa | 320 | 320 | PASS |

**Fallos:** 0.

## WF-01..WF-10

| ID | Ruta | Esperado | Actual | Estado |
|---|---|---|---|---|
| WF-01 | #/inicio | Tu espacio de trabajo | Tu espacio de trabajo | PASS |
| WF-02 | #/e/allProjects | Proyectos | Proyectos | PASS |
| WF-03 | #/e/arq | ARQUX | ARQUX | PASS |
| WF-04 | #/ciclo/CYCLE-18 | CYCLE-18 | CYCLE-18 | PASS |
| WF-05 | #/blp/BLP-004 | BLP-004 | BLP-004 | PASS |
| WF-06 | #/tarea/CYCLE-02/T-002 | T-002 | CYCLE-02 / T-002 | PASS |
| WF-07 | #/e/attentionRoot | Mi intervención | Mi intervención | PASS |
| WF-08 | #/e/knowledge | Conocimiento | Conocimiento | PASS |
| WF-09 | #/e/trace | Trazabilidad | Trazabilidad | PASS |
| WF-10 | #/e/gov | Gobierno | Gobierno | PASS |

**Fallos:** 0.

## Interacción

- Muestras: 4.7 · 4.7 · 4.7 · 4.7 · 4.7 · 4.7 · 4.7 · 4.7 · 15.5 ms.
- p95 render: **15.5 ms** (umbral 100 ms).
- Estado: PASS.

## Accesibilidad estructural

- Nodos interactivos AX: 40.
- Botones/enlaces sin nombre accesible: 0.
- Detalle AX: [].
- Botones DOM: [{"id":"","label":"","text":"ArqUXWorkspace","hidden":false},{"id":"searchButton","label":"","text":"Buscar todoCtrl K","hidden":false},{"id":"","label":"","text":"Inicio","hidden":false},{"id":"","label":"","text":"Mi intervención1","hidden":false},{"id":"","label":"","text":"Proyectos","hidden":false},{"id":"","label":"","text":"AARQUX","hidden":false},{"id":"","label":"","text":"MManhattan","hidden":false},{"id":"","label":"","text":"CCODEC-CORTEX","hidden":false},{"id":"","label":"","text":"Agentes","hidden":false},{"id":"","label":"","text":"Conocimiento","hidden":false},{"id":"","label":"","text":"Trazabilidad","hidden":false},{"id":"","label":"","text":"Gobierno","hidden":false},{"id":"","label":"Menú","text":"☰","hidden":false},{"id":"back","label":"Atrás","text":"←","hidden":false},{"id":"forward","label":"Adelante","text":"→","hidden":false},{"id":"","label":"","text":"Workspace","hidden":false},{"id":"","label":"Buscar","text":"⌕","hidden":false},{"id":"theme","label":"Cambiar tema","text":"◐","hidden":false},{"id":"","label":"Ayuda","text":"?","hidden":false},{"id":"","label":"","text":"Workspace local","hidden":false},{"id":"","label":"Nueva pestaña","text":"+","hidden":false},{"id":"","label":"","text":"Explorar relaciones","hidden":false},{"id":"","label":"","text":"Ver proyectos","hidden":false},{"id":"","label":"","text":"21Proyectos listados18 en meta-brain · 22 raíces↗","hidden":false},{"id":"","label":"","text":"1Bloqueo conocidoARQUX · HUMAN desconocido↗","hidden":false},{"id":"","label":"","text":"7 / 9Controles pass2 warn · 0 fail↗","hidden":false},{"id":"","label":"","text":"7Identidades vigentesWorkspace · no equivale a agentes↗","hidden":false},{"id":"","label":"","text":"Abrir bandeja","hidden":false},{"id":"","label":"","text":"Inspeccionar bloqueo","hidden":false},{"id":"","label":"","text":"Inspeccionar","hidden":false},{"id":"","label":"","text":"Ver inventario completo","hidden":false},{"id":"","label":"","text":"ARQUXProyecto gobernado reportado","hidden":false},{"id":"","label":"","text":"Manhattan3 subproyectos","hidden":false},{"id":"","label":"","text":"↳BEX.arqux/ propio","hidden":false},{"id":"","label":"","text":"↳DEX.arqux/ propio","hidden":false},{"id":"","label":"","text":"↳NEX.arqux/ propio","hidden":false},{"id":"","label":"","text":"CODEC-CORTEXProyecto gobernado reportado","hidden":false},{"id":"","label":"","text":"Abrir ARQUX","hidden":false},{"id":"","label":"","text":"17 / 18Ciclos cerrados1 abierto↗","hidden":false},{"id":"","label":"","text":"215BlueprintsDesglose parcial↗","hidden":false},{"id":"","label":"","text":"71 / 84Tareas done9 open · 4 draft↗","hidden":false},{"id":"","label":"","text":"665EventosSin detalle individual↗","hidden":false},{"id":"","label":"","text":"Inspeccionar distribución","hidden":false},{"id":"","label":"","text":"Explorar tareas","hidden":false},{"id":"","label":"","text":"CYCLE-18open · foco actual","hidden":false},{"id":"","label":"","text":"BLP-004draft · 0/30 tareas · C1-A Visual Prototype v0.31","hidden":false},{"id":"","label":"","text":"Inspeccionar","hidden":false},{"id":"","label":"","text":"Lecciones de ARQUX220 lecciones contextuales","hidden":false},{"id":"","label":"","text":"Skills de ARQUX7 skills","hidden":false},{"id":"","label":"","text":"higiene_memoriadone · cooldown:24h","hidden":false},{"id":"","label":"","text":"SES024open · total no disponible","hidden":false},{"id":"","label":"Cerrar","text":"×","hidden":false}].
- Role button DOM: [].
- AX sin nombre (DOM): [].
- Estado: PASS.

## Pendiente manual

- Lector de pantalla real.
- Zoom 200% y reflow 320 (capturas + inspección visual).
- FPS de pan/zoom con hardware real.
- Prueba UX 5+10.
- Auditoría de gates VF/AC-V/AC-FP (ver `GATE-AUDIT.md`).
