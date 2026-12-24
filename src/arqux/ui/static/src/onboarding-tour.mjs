import {mindmapSVG, KIND_COL} from "./v5/mindmap-canvas.mjs";

const app = document.getElementById("app");

const I18N = {
  es: {
    loading: "Cargando guía de ArqUX…",
    error: "No se pudo cargar la guía del portal.",
    unauthorized: "Abre el portal local desde ArqUX y vuelve a esta página. El acceso se autoriza con la sesión local del portal.",
    retry: "Reintentar",
    title: "Primeros pasos con ArqUX",
    subtitle: "Guía persistente, tour guiado y contrato neutral de conexión.",
    guide: "Tu guía EMPIEZA-AQUI",
    provenance: "Procedencia",
    sha: "sha256",
    sanitized: "contenido saneado como texto",
    tour: "Tour guiado",
    tourTitle: "Tour: el modelo mental de ArqUX",
    tourHint: "Cinco pasos para entender el portal. Recorre con Anterior / Siguiente.",
    step: "Paso",
    prev: "Anterior",
    next: "Siguiente",
    finish: "Terminar",
    openPortal: "Abrir el portal",
    modelTitle: "El modelo mental",
    modelBody: "Un proyecto contiene ciclos; un ciclo contiene blueprints (planes); un blueprint contiene pasos internos del plan (§14); las tareas gobernadas del ciclo (T-…) viven en el ciclo. La evidencia se conecta solo al objeto que la fuente identifica.",
    step1Title: "Qué es el espacio de trabajo",
    step1Body: "Cada proyecto es un espacio de trabajo con su gobierno: ciclos, blueprints (BLP), tareas y evidencia. El portal observa ese gobierno y te permite recorrerlo.",
    step3Title: "Qué ves aquí",
    step3Body: "Cada entidad muestra su estado con icono + texto (nunca solo color) y la frescura de la lectura vive en un único indicador.",
    step4Title: "Solo lectura",
    step4Body: "El portal consulta y muestra; no modifica el gobierno. Las acciones de escritura se hacen desde ArqUX con autorización.",
    step5Title: "Dónde pedir ayuda",
    step5Body: "Abre Ayuda (?) en el portal para atajos y navegación. Esta guía y el tour están siempre disponibles.",
    kProyecto: "Proyecto",
    kCiclo: "Ciclo",
    kBlp: "Blueprint",
    kTarea: "Tarea",
    kEvidencia: "Evidencia",
    demoProject: "mi-proyecto",
    sWorkspace: "espacio de trabajo",
    sCycle: "periodo de trabajo",
    sPlan: "plan con tareas",
    sTask: "paso del plan",
    sEv: "prueba de cierre",
    sProjLabel: "espacio de trabajo",
    stateOk: "Vivo",
    stateWarn: "En curso",
    stateBad: "Bloqueado",
    evidence: "Evidencia del paso de conexión",
    noEvidence: "El paso MCP aún no registra evidencia.",
    connect: "Conexión neutral",
    verify: "Verificación ArqUX",
    video: "Video introductorio",
    back: "Volver a la guía de instalación",
    nextAction: "Siguiente acción",
    missingGuide: "Todavía no hay EMPIEZA-AQUI.md en este workspace. Ejecuta arqux quickstart para sembrarla.",
    modelA11y: "Vista de texto accesible — modelo mental"
  },
  en: {
    loading: "Loading your ArqUX guide…",
    error: "The portal guide could not be loaded.",
    unauthorized: "Open the local portal from ArqUX and then return to this page. Access is authorized by the local portal session.",
    retry: "Retry",
    title: "ArqUX getting started",
    subtitle: "Persistent guide, guided tour and neutral connection contract.",
    guide: "Your START-HERE guide",
    provenance: "Provenance",
    sha: "sha256",
    sanitized: "content sanitized as text",
    tour: "Guided tour",
    tourTitle: "Tour: the ArqUX mental model",
    tourHint: "Five steps to understand the portal. Walk through with Previous / Next.",
    step: "Step",
    prev: "Previous",
    next: "Next",
    finish: "Finish",
    openPortal: "Open the portal",
    modelTitle: "The mental model",
    modelBody: "A project contains cycles; a cycle contains blueprints (plans); a blueprint contains internal plan steps (§14); governed cycle tasks (T-…) live in the cycle. Evidence links only to the object the source identifies.",
    step1Title: "What the workspace is",
    step1Body: "Each project is a workspace with its own governance: cycles, blueprints (BLP), tasks and evidence. The portal observes that governance and lets you explore it.",
    step3Title: "What you see here",
    step3Body: "Every entity shows its state with icon + text (never color alone) and reading freshness lives in a single indicator.",
    step4Title: "Read only",
    step4Body: "The portal queries and displays; it does not modify governance. Write actions happen from ArqUX with authorization.",
    step5Title: "Where to ask for help",
    step5Body: "Open Help (?) in the portal for shortcuts and navigation. This guide and the tour are always available.",
    kProyecto: "Project",
    kCiclo: "Cycle",
    kBlp: "Blueprint",
    kTarea: "Task",
    kEvidencia: "Evidence",
    demoProject: "my-project",
    sWorkspace: "workspace",
    sCycle: "work period",
    sPlan: "plan with tasks",
    sTask: "plan step",
    sEv: "closing proof",
    sProjLabel: "workspace",
    stateOk: "Live",
    stateWarn: "In progress",
    stateBad: "Blocked",
    evidence: "Connection-step evidence",
    noEvidence: "The MCP step has no recorded evidence yet.",
    connect: "Neutral connection",
    verify: "ArqUX verification",
    video: "Intro video",
    back: "Back to the installation guide",
    nextAction: "Next action",
    missingGuide: "EMPIEZA-AQUI.md is not present in this workspace yet. Run arqux quickstart to seed it.",
    modelA11y: "Accessible text view — mental model"
  }
};

function labels(lang) {
  return I18N[lang] || I18N.es;
}

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = String(text);
  if (className) node.className = className;
  return node;
}

function card(title) {
  const section = el("section", null, "ob-card");
  if (title) section.appendChild(el("h2", title));
  return section;
}

/* Modelo sintético del propio portal (proyecto → ciclo → BLP → tarea → evidencia). */
function modelForest(t) {
  const ev = { id: "ev:demo", name: t.kEvidencia, kind: "evidencia", klabel: t.kEvidencia, slabel: t.sEv, kids: [], total: 0, go: null };
  const task = { id: "task:demo", name: "T-1.1", kind: "tarea", klabel: t.kTarea, slabel: t.sTask, kids: [ev], total: 1, go: null };
  const blp = { id: "blp:demo", name: "BLP-001", kind: "blp", klabel: t.kBlp, slabel: t.sPlan, kids: [task], total: 1, go: null };
  const cyc = { id: "cycle:demo", name: "CICLO-01", kind: "ciclo", klabel: t.kCiclo, slabel: t.sCycle, kids: [blp], total: 1, go: null };
  return [{ id: "proj:demo", name: t.demoProject, kind: "proyecto", klabel: t.kProyecto, slabel: t.sProjLabel, kids: [cyc], total: 1, go: null, root: true }];
}

function modelBlock(t) {
  const wrap = el("div", null, "mind-wrap");
  const scroll = el("div", null, "mind-scroll");
  scroll.innerHTML = mindmapSVG(modelForest(t), { label: t.modelTitle, preset: "all", mind: "tour" });
  wrap.appendChild(scroll);
  const legend = el("div", null, "mlegend");
  for (const [k, label] of [["proyecto", t.kProyecto], ["ciclo", t.kCiclo], ["blp", t.kBlp], ["tarea", t.kTarea], ["evidencia", t.kEvidencia]]) {
    const s = el("span");
    const i = document.createElement("i");
    i.style.background = KIND_COL[k];
    s.appendChild(i);
    s.appendChild(document.createTextNode(label));
    legend.appendChild(s);
  }
  wrap.appendChild(legend);
  const det = el("details", null, "mind-fallback");
  det.appendChild(el("summary", t.modelA11y));
  const ul = el("ul", null, "mind-tree");
  ul.innerHTML = `<li>${t.demoProject} (${t.kProyecto})<ul><li>CICLO-01 (${t.kCiclo})<ul><li>BLP-001 (${t.kBlp})<ul><li>T-1.1 (${t.kTarea})<ul><li>${t.kEvidencia}</li></ul></li></ul></li></ul></li></ul></li>`;
  det.appendChild(ul);
  wrap.appendChild(det);
  return wrap;
}

function renderTourCard(section, t, lang, stateRef) {
  section.replaceChildren();
  section.appendChild(el("h2", t.tourTitle));
  section.appendChild(el("p", t.tourHint, "ob-muted"));
  const steps = [
    { title: t.step1Title, body: t.step1Body },
    { title: t.modelTitle, body: t.modelBody, mind: true },
    { title: t.step3Title, body: t.step3Body, states: true },
    { title: t.step4Title, body: t.step4Body },
    { title: t.step5Title, body: t.step5Body }
  ];
  const i = stateRef.step;
  section.appendChild(el("p", `${t.step} ${i + 1}/${steps.length} · ${steps[i].title}`, "ob-step"));
  section.appendChild(el("p", steps[i].body));
  if (steps[i].mind) section.appendChild(modelBlock(t));
  if (steps[i].states) {
    const demo = el("p", null, "ob-badges");
    for (const [cls, glyph, label] of [["ok", "✓", t.stateOk], ["warn", "◐", t.stateWarn], ["bad", "✕", t.stateBad]]) {
      const b = el("span", null, `ob-badge ${cls}`);
      b.textContent = `${glyph} ${label}`;
      demo.appendChild(b);
    }
    section.appendChild(demo);
  }
  const nav = el("div", null, "ob-actions");
  const prev = el("button", t.prev, "ob-button btn-secondary");
  prev.type = "button";
  prev.disabled = i === 0;
  prev.addEventListener("click", () => { if (stateRef.step > 0) { stateRef.step--; renderTourCard(section, t, lang, stateRef); } });
  const next = el("button", i === steps.length - 1 ? t.finish : t.next, "ob-button btn-primary");
  next.type = "button";
  next.addEventListener("click", () => {
    if (stateRef.step >= steps.length - 1) { stateRef.step = 0; renderTourCard(section, t, lang, stateRef); }
    else { stateRef.step++; renderTourCard(section, t, lang, stateRef); }
  });
  nav.appendChild(prev);
  nav.appendChild(next);
  section.appendChild(nav);
  if (i === steps.length - 1) {
    const link = el("a", t.openPortal, "ob-link");
    link.href = "./index.html";
    section.appendChild(link);
  }
}

let token = null;
const tourState = { step: 0 };

async function sessionToken() {
  try {
    const response = await fetch("/api/session", { credentials: "same-origin" });
    if (!response.ok) return null;
    const data = await response.json();
    token = data.token || null;
    return token;
  } catch {
    return null;
  }
}

async function fetchTour(lang) {
  const headers = { Accept: "application/json" };
  if (token) headers["X-Arqux-Token"] = token;
  let response = await fetch(`/api/tour?lang=${encodeURIComponent(lang)}`, {
    credentials: "same-origin",
    headers
  });
  if (response.status === 401) {
    await sessionToken();
    if (token) {
      headers["X-Arqux-Token"] = token;
      response = await fetch(`/api/tour?lang=${encodeURIComponent(lang)}`, {
        credentials: "same-origin",
        headers
      });
    }
  }
  if (!response.ok) {
    const error = new Error(`http_${response.status}`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

function renderError(lang, err) {
  const t = labels(lang);
  app.replaceChildren();
  const section = card(t.error);
  section.classList.add("ob-error");
  const message = err && err.status === 401 ? t.unauthorized : `${t.error} (${err && err.message ? err.message : "unknown"})`;
  section.appendChild(el("p", message, "ob-muted"));
  const actions = el("div", null, "ob-actions");
  const retry = el("button", t.retry, "ob-button btn-secondary");
  retry.type = "button";
  retry.addEventListener("click", () => load(lang));
  actions.appendChild(retry);
  section.appendChild(actions);
  app.appendChild(section);
}

function render(data) {
  const lang = data.lang || "es";
  const t = labels(lang);
  app.replaceChildren();

  const header = el("header", null, "ob-header");
  const titles = el("div");
  titles.appendChild(el("h1", t.title, "ob-title"));
  titles.appendChild(el("p", t.subtitle, "ob-subtitle"));
  header.appendChild(titles);

  const langBox = el("div", null, "ob-lang");
  for (const code of ["es", "en"]) {
    const button = el("button", code.toUpperCase(), "ob-button btn-secondary");
    button.type = "button";
    button.setAttribute("aria-pressed", code === lang ? "true" : "false");
    button.addEventListener("click", () => load(code));
    langBox.appendChild(button);
  }
  header.appendChild(langBox);
  app.appendChild(header);

  /* Tour del modelo mental (5 pasos) — usa el propio portal como ejemplo. */
  const tourModel = card(null);
  tourModel.classList.add("ob-tour");
  renderTourCard(tourModel, t, lang, tourState);
  app.appendChild(tourModel);

  const guide = data.guide || {};
  const guideCard = card(t.guide);
  if (guide.body_md) {
    const kv = el("dl", null, "ob-kv");
    const addKv = (key, value) => {
      kv.appendChild(el("dt", key));
      kv.appendChild(el("dd", value || "—", "ob-mono"));
    };
    addKv(t.provenance, guide.provenance);
    addKv(t.sha, guide.sha256 ? String(guide.sha256).slice(0, 16) + "…" : null);
    guideCard.appendChild(kv);
    const badges = el("p");
    if (guide.sanitized) badges.appendChild(el("span", `✓ ${t.sanitized}`, "ob-badge ok"));
    badges.appendChild(el("span", guide.matches_kit_template ? "kit" : "preexisting", "ob-badge"));
    guideCard.appendChild(badges);
    guideCard.appendChild(el("pre", guide.body_md, "ob-pre"));
  } else {
    guideCard.appendChild(el("p", t.missingGuide, "ob-muted"));
  }
  app.appendChild(guideCard);

  const tour = data.tour || {};
  const tourCard = card(t.tour);
  const total = tour.steps_total || 11;
  const index = Math.min(Number(tour.step_index || 0) + 1, total);
  tourCard.appendChild(el("p", `${t.step} ${index}/${total} · ${tour.command || "arqux tour"}`));
  if (tour.mcp_evidence) {
    tourCard.appendChild(el("h3", t.evidence));
    tourCard.appendChild(el("pre", JSON.stringify(tour.mcp_evidence, null, 2), "ob-pre"));
  } else {
    tourCard.appendChild(el("p", t.noEvidence, "ob-muted"));
  }
  app.appendChild(tourCard);

  const connect = data.connect || {};
  const connectCard = card(t.connect);
  connectCard.appendChild(el("pre", `${connect.command || "arqux connect --json"}\n${connect.verify || "arqux connect --verify"}`, "ob-pre"));
  if (connect.next_action) connectCard.appendChild(el("p", connect.next_action, "ob-muted"));
  app.appendChild(connectCard);

  if (data.video && data.video.url) {
    const videoCard = card(t.video);
    const link = el("a", data.video.label || data.video.url, "ob-link ob-video");
    link.href = data.video.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    videoCard.appendChild(link);
    app.appendChild(videoCard);
  }

  if (data.bootstrap && data.bootstrap.url) {
    const backCard = card(t.back);
    const link = el("a", data.bootstrap.label || data.bootstrap.url, "ob-link");
    link.href = data.bootstrap.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    backCard.appendChild(link);
    app.appendChild(backCard);
  }

  if (data.next_action) {
    const next = card(t.nextAction);
    next.appendChild(el("p", data.next_action));
    app.appendChild(next);
  }
}

async function load(lang) {
  app.replaceChildren(el("p", labels(lang).loading, "ob-muted"));
  try {
    if (!token) await sessionToken();
    const data = await fetchTour(lang);
    render(data);
  } catch (err) {
    renderError(lang, err);
  }
}

load("es");
