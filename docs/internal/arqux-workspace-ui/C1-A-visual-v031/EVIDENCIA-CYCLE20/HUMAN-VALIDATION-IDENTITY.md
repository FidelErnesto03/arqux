# Validación humana — Identidad (BLP-002, CYCLE-20)

> Estado: **pendiente de persona**. No declara cerrada la ergonomía del detalle de identidad.

## Guion

1. Abrir Agentes → identidad `alfred`. Verificar que el Resumen muestra rol, estado, fuente, bytes, líneas, entradas y el resumen del contrato (AXM/LIM/LNG/KNW) con procedencia.
2. Abrir Contenido: comprobar índice, zoom, Actualizar y barra sticky; el contenido debe leerse sin errores.
3. Abrir Relaciones: verificar “Sesiones atribuidas” (solo sesiones con agent exacto) y “Contrato”; si no hay sesiones, debe verse el aviso honesto.
4. Repetir solo con teclado; foco visible y retorno a la lista.
5. Repetir con lector de pantalla, zoom 200%, tema oscuro y 390×844.

## Plantilla

```text
Fecha:
Persona / rol:
Entorno (SO, navegador, lector, zoom):
1. Resumen: PASS/FAIL + nota
2. Contenido y lector: PASS/FAIL + nota
3. Relaciones y vacío honesto: PASS/FAIL + nota
4. Teclado y foco: PASS/FAIL + nota
5. Lector, zoom y móvil: PASS/FAIL + nota
Hallazgos (severidad, descripción):
Veredicto: Identidad [pendiente|PASS|FAIL]
```
