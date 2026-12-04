# Kit de validación humana — G-05 / G-06

> BLP-009 · 2026-12-04. Este kit **no declara cerradas** G-05 (lector de pantalla) ni G-06 (primera vista humana). Entrega el protocolo, las tareas y la plantilla de evidencia para que el Arquitecto o una persona designada las valide.

## 1. Alcance

| Brecha | Qué se valida | Qué no se valida aquí |
|---|---|---|
| G-05 | Lector de pantalla, contraste AA, zoom 200%, `prefers-reduced-motion`, foco y anuncios accesibles | Corrección automática de hallazgos |
| G-06 | Primera vista útil en 1440×900, 1024×768 y 390×844; prioridad visible sin scroll | Rediseño de la vista |

## 2. Entorno

- Workbench servido por `arqux serve-ui` en `127.0.0.1:43100` (o el puerto indicado por `.arqux/serve.url`).
- Navegador: Firefox o Chrome actuales + lector de pantalla NVDA (Windows) o VoiceOver (macOS).
- Zoom del navegador al 200%; tema claro y oscuro.
- Datos reales del workspace; no usar fixtures salvo que se indique.

## 3. Guion G-05 — accesibilidad (30 min)

1. Abrir Inicio con lector activo: verificar que se anuncia el título, el skip-link y la región `aria-live`.
2. Navegar con Tab por sidebar, pestañas, breadcrumb, contenido e inspector; comprobar que el foco visible no se pierde.
3. Abrir una entidad con Enter; cambiar de vista Resumen/Relaciones/Fuente con teclado; volver con la pila de la pestaña.
4. Abrir Ctrl+K, escribir una consulta, recorrer resultados con flechas y abrir con Enter.
5. Activar un filtro de colección y comprobar que el foco vuelve al campo y conserva el cursor.
6. Repetir con zoom 200%, tema oscuro y `prefers-reduced-motion` activo.
7. Verificar contraste de textos, estados y foco con la herramienta del navegador.

**Evidencia:** navegador y versión, lector y versión, sistema, capturas por paso, resultado por paso (PASS/FAIL), hallazgos y severidad.

## 4. Guion G-06 — primera vista (20 min)

1. Abrir Inicio a 1440×900 sin scroll: identificar el primer caso accionable, su proyecto y su causa disponible.
2. Repetir a 1024×768 y a 390×844 (móvil).
3. Si no hay casos confirmados, comprobar que se muestra el texto honesto de ausencia y no un cero inventado.
4. Medir: ¿se entiende la prioridad en 5 segundos? ¿cuántos clics hasta abrir el caso? (objetivo ≤ 3).
5. Repetir en tema claro y oscuro.

**Evidencia:** resolución, tema, captura del primer viewport, respuesta de la persona, clics hasta el caso, observaciones.

## 5. Plantilla de resultado

```text
Fecha:
Persona / rol:
Entorno (SO, navegador, lector, zoom):
G-05:
  Paso 1..7: PASS/FAIL + nota
  Hallazgos (severidad, descripción, captura):
G-06:
  Resolución/tema: PASS/FAIL + nota
  Tiempo de comprensión:   Clics hasta el caso:
  Hallazgos:
Veredicto: G-05 [pendiente|PASS|FAIL] · G-06 [pendiente|PASS|FAIL]
```

## 6. Regla de cierre

G-05/G-06 pasan a `cerrado` solo con esta plantilla completada y firmada por la persona que validó. La autoevaluación del agente no sustituye la sesión humana.
