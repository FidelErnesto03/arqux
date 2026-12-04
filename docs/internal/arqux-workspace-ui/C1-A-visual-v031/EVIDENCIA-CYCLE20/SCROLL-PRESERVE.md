# Scroll del lector durante el refresco automático

> Corrección transversal, 2026-12-04. Síntoma: al refrescar la lectura viva mientras se observa un BLP, `#content` volvía al inicio.

## Causa

- `render(true)` solo restauraba `cur().scroll`, pero ese valor se guardaba al navegar, no al leer.
- El refresco de proyecto ejecuta renders intermedios (`render()` sin restore) que reconstruyen `#inner` y dejan `#content` en 0.
- El cuerpo del BLP se carga asíncronamente: al restaurar, el DOM todavía era corto y `scrollTop` se recortaba a 0.

## Corrección

- En `render`, si la entidad y la vista son las mismas, se captura el scroll vivo y se conserva en `cur().scroll`.
- El objetivo es `max(scroll vivo, cur().scroll)`; así los renders intermedios y la carga asíncrona reintentan la posición.
- Al navegar a otra entidad el estado nuevo abre en 0; al volver, se restaura el scroll guardado.

## Verificación en navegador

- BLP-002: desplazar a 700 px → Actualizar → permanece en 700 px.
- Navegar a Agentes: abre en 0 px.
- Volver atrás: restaura 700 px.
- Sin errores de consola; 128 tests UI.
