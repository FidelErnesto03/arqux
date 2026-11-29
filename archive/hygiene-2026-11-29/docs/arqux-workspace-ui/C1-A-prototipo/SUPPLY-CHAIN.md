# Supply chain — C1-A

- **Dependencias runtime:** 0.
- **Dependencias build/test:** 0 (solo Node stdlib).
- **Lockfile:** `package-lock.json` generado con `npm install --package-lock-only --ignore-scripts`.
- **Auditoría:** `npm install` reportó `audited 1 package`, `found 0 vulnerabilities`.
- **SBOM:** `SBOM.json` (CycloneDX, `components: []`, `dependencies: []`).
- **Licencia:** MIT.
- **CDN runtime:** prohibido; assets propios.
- **Telemetría:** prohibida en el prototipo y en los candidatos de motor.
- **Motores:** SVG y Canvas propios; no se incorpora un motor de terceros en C1-A.
- **Red:** build-time solo para dependencias/auditoría; runtime/demo sin red.

## Límites

- `npm audit` con 0 dependencias no aporta superficie de CVE de terceros.
- Si C1-B incorpora un motor de terceros, se repite SBOM/CVE/licencia y se actualiza este documento.
