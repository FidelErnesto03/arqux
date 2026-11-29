import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const pkg = JSON.parse(fs.readFileSync(path.join(root, 'package.json'), 'utf8'));

const sbom = {
  bomFormat: 'CycloneDX',
  specVersion: '1.5',
  version: 1,
  metadata: {
    timestamp: new Date().toISOString(),
    component: {
      type: 'application',
      name: pkg.name,
      version: pkg.version,
      licenses: [{ license: { id: 'MIT' } }]
    }
  },
  components: [],
  dependencies: []
};

fs.writeFileSync(path.join(root, 'SBOM.json'), JSON.stringify(sbom, null, 2), 'utf8');
console.log(`sbom ok components=0 dependencies=0 license=MIT`);
