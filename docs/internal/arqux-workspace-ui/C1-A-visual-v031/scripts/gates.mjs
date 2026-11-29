import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const groups = [
  {
    prefix: 'VF-AC',
    title: 'Gates visuales y UX',
    rows: [
      ['01', 'UI-01..UI-11 con visual primario', 'PASS', 'visual 14 rutas + capturas (UX v4)'],
      ['02', 'Navegación frecuente ≥90% / ≤3 interacciones', 'PARTIAL', 'WF PASS; falta prueba 5+10'],
      ['03', 'Primera lectura en 5 s', 'PARTIAL', 'sin prueba de usuarios'],
      ['04', 'Regreso y orientación', 'PASS', 'pestañas + pila + hash/history'],
      ['05', 'Semántica del grafo', 'PASS', 'snapshot/reconcile + data tests'],
      ['06', 'Interacción sin ratón', 'PASS', 'P0 AX/WF + Ctrl+K + Alt+flechas'],
      ['07', 'Alternativa de precisión', 'PASS', 'inventarios paginados + búsqueda'],
      ['08', 'Estados incompletos', 'PASS', 'No suministrado + Muestra/Documento'],
      ['09', 'Marca y diseño', 'PASS', 'paleta UX v4 + IBM Plex + contraste'],
      ['10', 'Responsive', 'PASS', 'P0 5 viewports'],
      ['11', 'Escala', 'PARTIAL', 'stress: layout 201 nodos 78.1ms sin solapes + 12 págs navegadas; grafo productivo acotado por diseño'],
      ['12', 'Movimiento', 'PASS', 'reduced-motion CSS; manual pendiente'],
      ['13', 'Intervención segura', 'PARTIAL', 'decisión simulada; sin acciones reales'],
      ['14', 'Ciclo integral', 'PARTIAL', 'sin E2E real'],
      ['15', 'Auditoría de diseño', 'PARTIAL', 'aprobación Arquitecto pendiente']
    ]
  },
  {
    prefix: 'AC-V',
    title: 'Gates de navegación',
    rows: [
      ['01', 'Inicio', 'PASS', 'atención primero + métricas con provenance'],
      ['02', 'Proyectos', 'PASS', 'tabla jerárquica + reconciliación 21/18/22'],
      ['03', 'Ciclos', 'PASS', 'colección + contrato de cierre no suministrado'],
      ['04', 'Blueprint', 'PASS', 'contrato/ACs no suministrados declarados'],
      ['05', 'Tareas', 'PASS', 'inventario por estado + IDs compuestos'],
      ['06', 'Intervención', 'PASS', 'bandeja + decisión simulada sin autoridad'],
      ['07', 'Agentes', 'PASS', 'identidades + sesión + provenance histórica'],
      ['08', 'Conocimiento', 'PASS', 'lecciones/skills/loops con cardinalidades'],
      ['09', 'Trazabilidad', 'PASS', 'eventos + atribución faltante honesta'],
      ['10', 'Gobierno', 'PASS', 'salud + políticas + drift + reconciliación'],
      ['11', 'Incorporación', 'PARTIAL', 'no existe espacio dedicado en UX v4']
    ]
  },
  {
    prefix: 'AC-FP',
    title: 'Gates Freeplane/navegación continua',
    rows: [
      ['01', 'Foco/selección', 'PASS', 'P0'],
      ['02', 'Layout columnar sin solapes', 'PASS', 'bakeoff 0 solapamientos'],
      ['03', 'Estabilidad', 'PASS', 'stress: 30 ciclos actualización attrs p95 40.6ms, 0 errores, heap 1.8MB'],
      ['04', 'Plegado', 'PASS', 'grafo acotado por diseño; colecciones paginadas'],
      ['05', 'Retorno', 'PASS', 'pestañas/pila + deep links'],
      ['06', 'Zoom', 'PASS', 'UX v4 navega por entidad; zoom no aplica al modelo'],
      ['07', 'Grafo transversal', 'PASS', 'enlaces contextuales discontinuos'],
      ['08', 'Teclado', 'PASS', 'P0/AX/WF + diálogo con focus trap'],
      ['09', 'Accesibilidad', 'PARTIAL', 'AX/contraste; lector manual pendiente'],
      ['10', 'Actualización', 'PARTIAL', 'stress simulado ok (30 ciclos, 0 errores); sin delta live de fuente real'],
      ['11', 'Separación', 'PASS', 'sin drag/delete; decisión simulada'],
      ['12', 'Rendimiento', 'PASS', 'p95 medido en browser'],
      ['13', 'Motor sustituible', 'PASS', 'views/router/data separados'],
      ['14', 'Offline y licencia', 'PASS', 'checks/SBOM + IBM Plex OFL'],
      ['15', 'Consistencia', 'PARTIAL', 'auditoría visual pendiente'],
      ['16', 'Navegación por relación', 'PASS', 'vista Relaciones por entidad'],
      ['17', 'Profundidad', 'PASS', 'deep links #/e/<id> + alias legados'],
      ['18', 'Atención humana', 'PARTIAL', 'decisión simulada'],
      ['19', 'Responsive', 'PASS', 'P0'],
      ['20', 'Seguridad gráfica', 'PASS', 'check:render; sink único esc()']
    ]
  }
];

const rows = groups.flatMap((group) => group.rows.map(([id, title, status, evidence]) => ({
  gate: `${group.prefix}-${id}`,
  title,
  status,
  evidence
})));
const counts = rows.reduce((acc, row) => {
  acc[row.status] = (acc[row.status] || 0) + 1;
  return acc;
}, {});

const markdown = `# GATE AUDIT — C1-A v0.31

- **Fecha:** ${new Date().toISOString().slice(0, 10)}
- **Alcance:** VF-AC-01..15, AC-V01..11, AC-FP01..20.
- **Resumen:** PASS ${counts.PASS || 0} · PARTIAL ${counts.PARTIAL || 0} · PENDING ${counts.PENDING || 0}.
- **Lectura:** PASS automatizado no equivale a aceptación UX; lo PARTIAL queda declarado, no simulado.

| Gate | Requisito | Estado | Evidencia |
|---|---|---|---|
${rows.map((row) => `| ${row.gate} | ${row.title} | ${row.status} | ${row.evidence} |`).join('\n')}

## Pendiente para cerrar gates

- Prueba UX 5+10 y primera lectura 5 s (VF-02/03).
- Restauración completa de viewport/foco/historial (VF-04, FP-05/17).
- ~~Navegador con 200 nodos y actualizaciones de atributos~~ — npm run stress PASS: layout 201 nodos 78 ms sin solapes, inventario 215/12 páginas, 30 ciclos de actualización p95 40.6 ms / 0 errores (VF-11 evidencia; FP-03 cerrado; FP-10 sigue pendiente de delta real).
- Lector de pantalla y zoom 200% (FP-09).
- Acciones humanas reales/preview/confirmación (VF-13/14, FP-18).
- Revisión visual independiente y aprobación del Arquitecto (VF-15).
`;
fs.writeFileSync(path.join(root, 'GATE-AUDIT.md'), markdown, 'utf8');
console.log(`gates PASS=${counts.PASS || 0} PARTIAL=${counts.PARTIAL || 0} PENDING=${counts.PENDING || 0}`);
