# T-007 — Refinamiento del Resumen de identidad

> Ajuste visual posterior a T-006. Solo Resumen; Contrato y Relaciones intactos.

## Cambios

1. **Ficha de identidad compacta**
   - Se reemplazaron 13 filas verticales por una tarjeta con encabezado (agente, estado, rol, fuente) y una grilla de 9 facts.
   - Altura medida: **238 px** (antes ocupaba varias pantallas).
   - Archivo con ruta abreviada y `title` completo.

2. **Indicadores primero**
   - Orden del Resumen: **Participación → Identidad → Mapa de peso**.
   - La primera lectura muestra sesiones, proyectos, abiertas y última actividad.

3. **Mapa de peso al final**
   - Queda como último bloque, inmediatamente antes de abrir el Contrato/detalle.

4. **Tipografía de indicadores**
   - Métricas del Resumen: `22 px` (antes 29).
   - Centro de donuts: `20 px` (antes 26).
   - Leyendas y títulos de donut reducidos; gráficos a `size:220`.
   - Última actividad formateada `04/12/2026` en Resumen y `dd/mm/aaaa hh:mm UTC` en tablas.

## Verificación

- Orden DOM: `Participación`, `alfred`, `Mapa de peso`.
- Ficha: 238 px, 9 facts, conteos 13 entradas / 4 secciones.
- `npm test`: **135/135**.
- `a11y`: PASS; `a11y:contrast`: **33/33**.
- Navegador 1440/390 sin errores.
- Capturas: `T007-RESUMEN-1440.png`, `T007-IDENTITY-CARD.png`, `T007-RESUMEN-390.png`.
