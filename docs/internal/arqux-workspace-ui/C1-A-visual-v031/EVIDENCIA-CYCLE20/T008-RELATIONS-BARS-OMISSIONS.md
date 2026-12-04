# T-008 — Árbol homologado, barras de proyectos y omisiones explicadas

> Ajuste posterior a T-007. Solo ficha de identidad.

## 1. Árbol de Relaciones homologado

- Se reemplazó el árbol custom por `renderHierarchy`, el mismo componente de proyectos.
- Estructura: `Inicio → Agentes → alfred → proyectos`, con `role=tree`, toggles accesibles, iconos y enlaces.
- Verificado: 15 `treeitem` (Inicio, Agentes, alfred y 12 proyectos).

## 2. Sesiones por proyecto en barras horizontales

- Donut reemplazado por barras horizontales.
- Top 5 **ordenado por sesiones** + “Otros proyectos” agrupado.
- Observado: ARQUX 29 · Manhattan 20 · EXPERTA 19 · heimdall-arqux-audit 16 · Proyecto_X 8 · Otros 14.
- Cada barra de proyecto enlaza a su ficha; “Otros” no enlaza.

## 3. Omisiones de HCORTEX explicadas

- El panel ahora se llama **“Entradas que HCORTEX no muestra”** y solo aparece en modo HCORTEX.
- Explica: HCORTEX aplica un perfil de lectura (WORK: P0–P2); las entradas fuera del perfil no se renderizan en esa vista, pero **siguen siendo parte del contrato** y están completas en CORTEX y Curado. No son entradas faltantes ni un juicio de valor.
- Aclara que P-level es nivel de perfil, no criticidad.
- Incluye acción **“Ver todas en Curado”**.
- En Curado ya no aparece el panel para evitar confusión.

## Verificación

- `npm test`: **138/138**.
- a11y PASS; contraste **33/33**.
- Navegador 1440/390 sin errores.
- Capturas: `T008-RESUMEN-1440.png`, `T008-RELACIONES-1440.png`, `T008-HCORTEX-1440.png`, `T008-390.png`.
