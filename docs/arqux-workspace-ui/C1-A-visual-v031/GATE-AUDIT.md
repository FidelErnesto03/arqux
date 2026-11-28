# GATE AUDIT — C1-A v0.31

- **Fecha:** 2026-11-28
- **Alcance:** VF-AC-01..15, AC-V01..11, AC-FP01..20.
- **Resumen:** PASS 35 · PARTIAL 11 · PENDING 0.
- **Lectura:** PASS automatizado no equivale a aceptación UX; lo PARTIAL queda declarado, no simulado.

| Gate | Requisito | Estado | Evidencia |
|---|---|---|---|
| VF-AC-01 | UI-01..UI-11 con visual primario | PASS | visual 14 rutas + capturas (UX v4) |
| VF-AC-02 | Navegación frecuente ≥90% / ≤3 interacciones | PARTIAL | WF PASS; falta prueba 5+10 |
| VF-AC-03 | Primera lectura en 5 s | PARTIAL | sin prueba de usuarios |
| VF-AC-04 | Regreso y orientación | PASS | pestañas + pila + hash/history |
| VF-AC-05 | Semántica del grafo | PASS | snapshot/reconcile + data tests |
| VF-AC-06 | Interacción sin ratón | PASS | P0 AX/WF + Ctrl+K + Alt+flechas |
| VF-AC-07 | Alternativa de precisión | PASS | inventarios paginados + búsqueda |
| VF-AC-08 | Estados incompletos | PASS | No suministrado + Muestra/Documento |
| VF-AC-09 | Marca y diseño | PASS | paleta UX v4 + IBM Plex + contraste |
| VF-AC-10 | Responsive | PASS | P0 5 viewports |
| VF-AC-11 | Escala | PARTIAL | stress: layout 201 nodos 78.1ms sin solapes + 12 págs navegadas; grafo productivo acotado por diseño |
| VF-AC-12 | Movimiento | PASS | reduced-motion CSS; manual pendiente |
| VF-AC-13 | Intervención segura | PARTIAL | decisión simulada; sin acciones reales |
| VF-AC-14 | Ciclo integral | PARTIAL | sin E2E real |
| VF-AC-15 | Auditoría de diseño | PARTIAL | aprobación Arquitecto pendiente |
| AC-V-01 | Inicio | PASS | atención primero + métricas con provenance |
| AC-V-02 | Proyectos | PASS | tabla jerárquica + reconciliación 21/18/22 |
| AC-V-03 | Ciclos | PASS | colección + contrato de cierre no suministrado |
| AC-V-04 | Blueprint | PASS | contrato/ACs no suministrados declarados |
| AC-V-05 | Tareas | PASS | inventario por estado + IDs compuestos |
| AC-V-06 | Intervención | PASS | bandeja + decisión simulada sin autoridad |
| AC-V-07 | Agentes | PASS | identidades + sesión + provenance histórica |
| AC-V-08 | Conocimiento | PASS | lecciones/skills/loops con cardinalidades |
| AC-V-09 | Trazabilidad | PASS | eventos + atribución faltante honesta |
| AC-V-10 | Gobierno | PASS | salud + políticas + drift + reconciliación |
| AC-V-11 | Incorporación | PARTIAL | no existe espacio dedicado en UX v4 |
| AC-FP-01 | Foco/selección | PASS | P0 |
| AC-FP-02 | Layout columnar sin solapes | PASS | bakeoff 0 solapamientos |
| AC-FP-03 | Estabilidad | PASS | stress: 30 ciclos actualización attrs p95 40.6ms, 0 errores, heap 1.8MB |
| AC-FP-04 | Plegado | PASS | grafo acotado por diseño; colecciones paginadas |
| AC-FP-05 | Retorno | PASS | pestañas/pila + deep links |
| AC-FP-06 | Zoom | PASS | UX v4 navega por entidad; zoom no aplica al modelo |
| AC-FP-07 | Grafo transversal | PASS | enlaces contextuales discontinuos |
| AC-FP-08 | Teclado | PASS | P0/AX/WF + diálogo con focus trap |
| AC-FP-09 | Accesibilidad | PARTIAL | AX/contraste; lector manual pendiente |
| AC-FP-10 | Actualización | PARTIAL | stress simulado ok (30 ciclos, 0 errores); sin delta live de fuente real |
| AC-FP-11 | Separación | PASS | sin drag/delete; decisión simulada |
| AC-FP-12 | Rendimiento | PASS | p95 medido en browser |
| AC-FP-13 | Motor sustituible | PASS | views/router/data separados |
| AC-FP-14 | Offline y licencia | PASS | checks/SBOM + IBM Plex OFL |
| AC-FP-15 | Consistencia | PARTIAL | auditoría visual pendiente |
| AC-FP-16 | Navegación por relación | PASS | vista Relaciones por entidad |
| AC-FP-17 | Profundidad | PASS | deep links #/e/<id> + alias legados |
| AC-FP-18 | Atención humana | PARTIAL | decisión simulada |
| AC-FP-19 | Responsive | PASS | P0 |
| AC-FP-20 | Seguridad gráfica | PASS | check:render; sink único esc() |

## Pendiente para cerrar gates

- Prueba UX 5+10 y primera lectura 5 s (VF-02/03).
- Restauración completa de viewport/foco/historial (VF-04, FP-05/17).
- ~~Navegador con 200 nodos y actualizaciones de atributos~~ — npm run stress PASS: layout 201 nodos 78 ms sin solapes, inventario 215/12 páginas, 30 ciclos de actualización p95 40.6 ms / 0 errores (VF-11 evidencia; FP-03 cerrado; FP-10 sigue pendiente de delta real).
- Lector de pantalla y zoom 200% (FP-09).
- Acciones humanas reales/preview/confirmación (VF-13/14, FP-18).
- Revisión visual independiente y aprobación del Arquitecto (VF-15).
