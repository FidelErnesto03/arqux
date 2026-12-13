/* Icon set ported from ArqUX_UX_Prototype_v4 (normative UX base). */
import { escapeText } from './security/sanitize.mjs';

const paths = {
  home: 'M3 10l9-7 9 7v10H3z M9 20v-7h6v7',
  projects: 'M3 7h7l2 3h9v10H3z M3 7V4h7l2 3',
  brain: 'M12 3v18 M12 5C7 0 3 5 5 9c-5 4-1 10 3 9 0 3 4 4 4 1 M12 5c5-5 9 0 7 4 5 4 1 10-3 9 0 3-4 4-4 1',
  shield: 'M12 3l8 3v6c0 5-8 9-8 9s-8-4-8-9V6z M8 12l3 3 5-6',
  user: 'M12 12a4 4 0 100-8 4 4 0 000 8z M4 21v-2a8 8 0 0116 0v2',
  users: 'M9 11a4 4 0 100-8 4 4 0 000 8z M2 21v-2a7 7 0 0114 0v2 M17 4a4 4 0 010 7 M18 14a5 5 0 014 5v2',
  inbox: 'M4 4h16l2 12v4H2v-4z M2 15h6l2 3h4l2-3h6',
  clock: 'M12 22a10 10 0 100-20 10 10 0 000 20z M12 6v6l4 2',
  cycle: 'M20 9a8 8 0 00-14-4L3 8 M3 3v5h5 M4 15a8 8 0 0014 4l3-3 M21 21v-5h-5',
  check: 'M4 12l5 5L20 6',
  task: 'M5 3h14v18H5z M8 8l1 1 3-3 M8 13l1 1 3-3 M14 8h2 M14 13h2',
  file: 'M6 3h8l4 4v14H6z M14 3v5h5 M9 12h6 M9 16h6',
  branch: 'M5 3v14a3 3 0 003 3h10 M5 8h7a4 4 0 004-4 M16 2v4 M18 18v4',
  target: 'M12 22a10 10 0 100-20 10 10 0 000 20z M12 17a5 5 0 100-10 5 5 0 000 10z M12 12h.01',
  alert: 'M12 3L2 21h20z M12 9v5 M12 17h.01',
  search: 'M10 18a8 8 0 100-16 8 8 0 000 16z M16 16l5 5',
  sun: 'M12 17a5 5 0 100-10 5 5 0 000 10z M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l2 2 M17 17l2-2 M5 19l2-2 M17 7l2-2',
  moon: 'M20 15A9 9 0 019 4 9 9 0 1020 15z',
  help: 'M12 22a10 10 0 100-20 10 10 0 000 20z M9 8a3 3 0 016 1c0 2-3 2-3 5 M12 17h.01',
  chev: 'M9 5l7 7-7 7',
  back: 'M19 12H5 M5 12l6-6 M5 12l6 6',
  plus: 'M12 5v14 M5 12h14',
  minus: 'M5 12h14',
  fit: 'M3 9V3h6 M15 3h6v6 M21 15v6h-6 M9 21H3v-6',
  network: 'M12 4v5 M12 15v5 M5 12h4 M15 12h4 M12 15a3 3 0 100-6 3 3 0 000 6z M12 4a2 2 0 100-4 2 2 0 000 4z M12 24a2 2 0 100-4 2 2 0 000 4z M3 14a2 2 0 100-4 2 2 0 000 4z M21 14a2 2 0 100-4 2 2 0 000 4z',
  list: 'M8 5h13 M8 12h13 M8 19h13 M3 5h.01 M3 12h.01 M3 19h.01',
  close: 'M6 6l12 12 M18 6L6 18',
  arrow: 'M5 12h14 M13 6l6 6-6 6',
  layers: 'M12 3l10 5-10 5L2 8z M2 12l10 5 10-5 M2 16l10 5 10-5',
  lock: 'M5 11h14v10H5z M8 11V7a4 4 0 018 0v4',
  chart: 'M3 3v18h18 M7 17v-5 M12 17V8 M17 17V5',
  link: 'M10 14l4-4 M8 16l-1 1a4 4 0 01-6-6l5-5a4 4 0 016 0 M16 8l1-1a4 4 0 016 6l-5 5a4 4 0 01-6 0',
  gear: 'M12 15a3 3 0 100-6 3 3 0 000 6z M19.4 15a1.7 1.7 0 00.3 1.9l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.9-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.2a1.7 1.7 0 00-1-1.5 1.7 1.7 0 00-1.9.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.9 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.2a1.7 1.7 0 001.5-1 1.7 1.7 0 00-.3-1.9l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.9.3h0a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.2a1.7 1.7 0 001 1.5h0a1.7 1.7 0 001.9-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.9v0a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.2a1.7 1.7 0 00-1.5 1z'
};

export function icon(name) {
  return `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[name] || paths.file}"/></svg>`;
}

export function iconLabel(name) {
  return `<svg class="ico" role="img" aria-label="${escapeText(name)}" viewBox="0 0 24 24"><path d="${paths[name] || paths.file}"/></svg>`;
}

export const ICON_NAMES = Object.keys(paths);
