import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { snapshot } from '../src/snapshot.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const text = `# DERIVA — Casos visibles

- **Snapshot:** ${snapshot.generated_at}

| ID | Tipo | Detalle | Tratamiento UI |
|---|---|---|---|
${snapshot.drift.map((item) => `| ${item.id} | ${item.kind} | ${item.detail} | Mostrar contradicción, fuente y completitud; no ocultar |`).join('\n')}

## Reglas

- Un cero no reemplaza un desconocido.
- Un conteo de issues no equivale a intervención humana.
- Una sesión abierta no tiene total productivo; elapsed es ventana.
- Un ID de tarea se muestra compuesto: proyecto/ciclo/tarea.
- Un actor anonymous se muestra como “no registrado”.
`;
fs.writeFileSync(path.join(root, 'DERIVA.md'), text, 'utf8');
console.log('deriva ok');
