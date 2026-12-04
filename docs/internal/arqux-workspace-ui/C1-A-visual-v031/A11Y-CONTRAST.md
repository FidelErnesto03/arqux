# A11Y CONTRAST — C1-A v0.31

- **Fecha:** 2026-12-04
- **Método:** WCAG 2.x contrast ratio sobre los tokens de la paleta normativa (prototipo UX v4, `styles/app.css`); 4.5:1 para texto normal (1.4.3).
- **Resultado:** PASS.

| Tema | Par | Ratio | Mínimo | Estado |
|---|---|---:|---:|---|
| light | ink/bg (#152a32 / #f6f7f4) | 13.86 | 4.5 | PASS |
| light | ink/panel (#152a32 / #ffffff) | 14.9 | 4.5 | PASS |
| light | muted/panel (#5f6b71 / #ffffff) | 5.49 | 4.5 | PASS |
| light | muted/bg (#5f6b71 / #f6f7f4) | 5.1 | 4.5 | PASS |
| light | green/panel (#167a55 / #ffffff) | 5.32 | 4.5 | PASS |
| light | green/mint (nav activo) (#167a55 / #e5f2eb) | 4.62 | 4.5 | PASS |
| light | amber/warn (#98600d / #fff4de) | 4.79 | 4.5 | PASS |
| light | amber/panel (#98600d / #ffffff) | 5.23 | 4.5 | PASS |
| light | red/bad (#a83c42 / #fae9e9) | 5.28 | 4.5 | PASS |
| light | red/panel (#a83c42 / #ffffff) | 6.19 | 4.5 | PASS |
| light | white/primary (#ffffff / #167a55) | 5.32 | 4.5 | PASS |
| light | muted/rail (#5f6b71 / #f0f3ef) | 4.9 | 4.5 | PASS |
| light | amber/rail (count) (#98600d / #f0f3ef) | 4.68 | 4.5 | PASS |
| light | muted/soft (#5f6b71 / #eef2ee) | 4.85 | 4.5 | PASS |
| light | green/soft (hover) (#167a55 / #eef2ee) | 4.7 | 4.5 | PASS |
| light | root node text (#ffffff / #183d35) | 11.95 | 4.5 | PASS |
| light | root node small (#aadcc6 / #183d35) | 7.83 | 4.5 | PASS |
| light | eyebrow amber/card (#98600d / #ffffff) | 5.23 | 4.5 | PASS |
| dark | ink/bg (#f0f3f0 / #101f2c) | 14.97 | 4.5 | PASS |
| dark | ink/panel (#f0f3f0 / #192b38) | 13.01 | 4.5 | PASS |
| dark | muted/panel (#aebdc4 / #192b38) | 7.53 | 4.5 | PASS |
| dark | muted/bg (#aebdc4 / #101f2c) | 8.67 | 4.5 | PASS |
| dark | green/panel (#61d9a9 / #192b38) | 8.31 | 4.5 | PASS |
| dark | green/mint (nav activo) (#61d9a9 / #21463d) | 5.98 | 4.5 | PASS |
| dark | amber/warn (#ffbf70 / #493b26) | 6.68 | 4.5 | PASS |
| dark | amber/panel (#ffbf70 / #192b38) | 8.96 | 4.5 | PASS |
| dark | red/bad (#ff9ca0 / #462f39) | 6.09 | 4.5 | PASS |
| dark | red/panel (#ff9ca0 / #192b38) | 7.28 | 4.5 | PASS |
| dark | white/primary (#ffffff / #167a55) | 5.32 | 4.5 | PASS |
| dark | muted/rail (#aebdc4 / #142530) | 8.13 | 4.5 | PASS |
| dark | muted/soft (#aebdc4 / #223744) | 6.41 | 4.5 | PASS |
| dark | root node text (#ffffff / #183d35) | 11.95 | 4.5 | PASS |
| dark | eyebrow amber/panel (#ffbf70 / #192b38) | 8.96 | 4.5 | PASS |

## Lectura

Los ratios se calculan sobre los tokens de `styles/app.css`. Un cambio de paleta requiere volver a ejecutar `npm run a11y:contrast`. La verificación con lector de pantalla y zoom 200% sigue siendo manual.
