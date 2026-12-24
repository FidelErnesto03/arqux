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
    step: "Paso",
    evidence: "Evidencia del paso de conexión",
    noEvidence: "El paso MCP aún no registra evidencia.",
    connect: "Conexión neutral",
    verify: "Verificación ArqUX",
    video: "Video introductorio",
    back: "Volver a la guía de instalación",
    next: "Siguiente acción",
    missingGuide: "Todavía no hay EMPIEZA-AQUI.md en este workspace. Ejecuta arqux quickstart para sembrarla."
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
    step: "Step",
    evidence: "Connection-step evidence",
    noEvidence: "The MCP step has no recorded evidence yet.",
    connect: "Neutral connection",
    verify: "ArqUX verification",
    video: "Intro video",
    back: "Back to the installation guide",
    next: "Next action",
    missingGuide: "EMPIEZA-AQUI.md is not present in this workspace yet. Run arqux quickstart to seed it."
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

let token = null;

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
    badges.appendChild(el("span", guide.sanitized ? t.sanitized : "", "ob-badge ok"));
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
    const next = card(t.next);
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
