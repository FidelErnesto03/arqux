# BAKEOFF — layout del grafo relacional (UX v4)

- **Fecha:** 2026-11-28
- **Método:** graphLayout() en Node sobre el snapshot real; pitch de fila 77 px, tolerancia <60 px = solapamiento.

| Entidad | Nodos | Bordes | Tiempo | Solapamientos |
|---|---:|---:|---:|---:|
| workspace | undefined | undefined | 3.329 ms | 0 |
| ARQUX | undefined | undefined | 3.784 ms | 0 |
| BLPs 215 | undefined | undefined | 3.774 ms | 0 |
| tareas 84 | undefined | undefined | 2.844 ms | 0 |
| eventos 665 | undefined | undefined | 3.125 ms | 0 |
| lecciones 220 | undefined | undefined | 3.083 ms | 0 |
| conocimiento | undefined | undefined | 1.701 ms | 0 |

El grafo de relaciones es acotado por diseño (máx. 8 contenedores + 12 vínculos visibles, con conteo del total oculto). Para volumen completo existe la colección paginada en Resumen.
