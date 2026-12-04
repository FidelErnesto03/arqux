# Validación humana — Agentes (BLP-001, CYCLE-20)

> Estado: **pendiente de persona**. Este kit no declara cerrada la ergonomía de Agentes; entrega pasos y plantilla para la sesión humana.

## Entorno

- Workbench real en `127.0.0.1:43100` con datos del workspace.
- Navegador Firefox o Chrome actuales; NVDA (Windows) o VoiceOver (macOS).
- Zoom 200%, tema claro y oscuro, viewports 1440×900, 1024×768 y 390×844.

## Guion

1. Abrir **Agentes**. Verificar que las cuatro métricas se entienden y que “Tiempo productivo = —” se lee como no disponible, no como cero.
2. Revisar la tabla de identidades: nombre, rol, estado y procedencia; abrir `alfred` y comprobar que aparece el panel de identidad con fuente `identity.get`.
3. Navegar la tabla y el detalle solo con teclado; foco visible y retorno a la lista.
4. Revisar el panel de sesiones: conteo, cerradas/abiertas, tiempo cerrado y la nota de que no es productivo.
5. Abrir una sesión visible y comprobar su ficha; simular un fallo de lectura y verificar que la lista no se borra.
6. Repetir con lector de pantalla, zoom 200% y móvil 390×844.

## Plantilla

```text
Fecha:
Persona / rol:
Entorno (SO, navegador, lector, zoom):
1. Métricas: PASS/FAIL + nota
2. Identidades y detalle identity.get: PASS/FAIL + nota
3. Teclado y foco: PASS/FAIL + nota
4. Sesiones y tiempo no productivo: PASS/FAIL + nota
5. Ficha de sesión y fallo: PASS/FAIL + nota
6. Lector, zoom y móvil: PASS/FAIL + nota
Hallazgos (severidad, descripción):
Veredicto: Agentes [pendiente|PASS|FAIL]
```

La autoevaluación del agente no sustituye esta sesión.
