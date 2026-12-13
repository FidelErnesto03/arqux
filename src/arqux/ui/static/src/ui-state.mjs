/* Volatile UI session state — C1-A has NO persistence.
 * prefs lives in memory and is serialised into the URL for deep-linking;
 * it never touches Web Storage APIs (check:storage enforces it).
 */
export const UI = {
  tabs: [{ id: 1, stack: [{ id: 'w', view: 'overview', scroll: 0 }], pos: 0 }],
  active: 1,
  nextTab: 2,
  preview: null,
  searchIdx: 0,
  searchItems: [],
  dialogType: '',
  returnFocus: null,
  toastTimer: 0,
  prefs: { favorites: [], recent: [], dark: false },
  demoStatus: {},
  drafts: {},
  reasons: {},
  suppressSync: false
};

export function tab() {
  return UI.tabs.find((entry) => entry.id === UI.active);
}

export function state() {
  return tab().stack[tab().pos];
}

export function current() {
  return state().id;
}
