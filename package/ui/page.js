"use strict";
const $ = (id) => document.getElementById(id);
const N = 1024; // icons are composed at this size, then scaled down
const ICON_SIZES = [16, 24, 256]; // the same as in links.py

/* ---- overlay library: everything is drawn, no third-party artwork ---- */
// Glyphs use a -100..100 box. "s" is the stroke width, 0 means filled.
const GLYPHS = {
  arrow: ["Another host", [["M-78 78L78-78M-39-78H78V39", 54]]],
  globe: ["Internet", [["M-95 0a95 95 0 1 0 190 0a95 95 0 1 0-190 0M-40 0a40 95 0 1 0 80 0a40 95 0 1 0-80 0M-95 0H95", 24]]],
  house: ["Home network", [["M-98-2L0-90L98-2M-62-14V82H62V-14", 36]]],
  cloud: ["Cloud", [["M-60 62H62a42 42 0 0 0 8-83a64 64 0 0 0-122-16a50 50 0 0 0-8 99Z", 0]]],
  lock: ["VPN or sign-in", [["M-72-8H72V88H-72Z", 0], ["M-42-8V-42a42 42 0 0 1 84 0V-8", 28]]],
  box: ["Container", [["M0-95L85-48V48L0 95L-85 48V-48ZM-85-48L0 0L85-48M0 0V95", 26]]],
};
const OVERLAYS = Object.keys(GLYPHS);
const COLORS = ["#2b2f36", "#ffffff", "#057feb", "#1a7f5a", "#e57000", "#c5303a", "#7a4fc9"];
const BACKGROUNDS = { none: "No background", square: "Rounded square", circle: "Circle" };
const images = {}; // uploaded logos by name, as canvases

function glyph(g, name, x, y, k, color) {
  g.save(); g.translate(x, y); g.scale(k, k);
  g.fillStyle = g.strokeStyle = color; g.lineCap = g.lineJoin = "round";
  for (const [d, s] of GLYPHS[name][1]) {
    const p = new Path2D(d);
    if (s) { g.lineWidth = s; g.stroke(p); } else { g.lineWidth = 12; g.fill(p); g.stroke(p); }
  }
  g.restore();
}

function badge(name, color) {
  const c = canvas(64); c.style.width = c.style.height = "32px";
  const g = c.getContext("2d"); g.fillStyle = color; g.beginPath(); g.arc(32, 32, 30, 0, 7); g.fill();
  if (isLight(color)) { g.strokeStyle = "#a9b4bf"; g.lineWidth = 2; g.stroke(); }
  glyph(g, name, 32, 32, .16, isLight(color) ? "#2b2f36" : "#fff"); return c;
}

function canvas(w, h = w) { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; }
function layer() { const c = canvas(N); return [c, c.getContext("2d")]; }

const isLight = (hex) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  return r * .299 + g * .587 + b * .114 > 170;
};

function compose(l, small) {
  const [c, g] = layer();
  const box = l.overlay === "none" ? N - 32 : 840, m = 16 + box / 2;
  if (l.bg !== "none") {
    g.fillStyle = l.bgColor; g.beginPath();
    if (l.bg === "circle") g.arc(m, m, box / 2, 0, 7); else g.roundRect(16, 16, box, box, box * .22);
    g.fill();
  }
  // the logo goes on its own layer, so that the outline can follow its shape
  const [lc, lg] = layer();
  const size = box * l.scale / 100 * (l.bg === "none" ? 1 : l.bg === "circle" ? .62 : .72) - (l.outline === "none" ? 0 : 48);
  const ink = l.bg === "none" ? l.bgColor : isLight(l.bgColor) ? "#2b2f36" : "#ffffff";
  if (l.kind === "image" && images[l.image]) {
    const im = images[l.image], k = size / Math.max(im.width, im.height);
    lg.drawImage(im, m - im.width * k / 2, m - im.height * k / 2, im.width * k, im.height * k);
  } else {
    const t = (l.title.trim().match(/\b\p{L}|\p{N}/gu) || ["?"]).slice(0, 2).join("").toUpperCase();
    lg.fillStyle = ink; lg.textAlign = "center"; lg.textBaseline = "alphabetic";
    lg.font = `bold ${size * (t.length > 1 ? .62 : .85)}px Verdana, "DejaVu Sans", sans-serif`;
    const b = lg.measureText(t);
    lg.fillText(t, m, m + (b.actualBoundingBoxAscent - b.actualBoundingBoxDescent) / 2);
  }
  if (l.outline !== "none") {
    const [oc, og] = layer();
    for (let a = 0; a < 48; a++) og.drawImage(lc, Math.cos(a * Math.PI / 24) * 24, Math.sin(a * Math.PI / 24) * 24);
    og.globalCompositeOperation = "source-in"; og.fillStyle = l.outline === "light" ? "#fff" : "#1d2126"; og.fillRect(0, 0, N, N);
    g.drawImage(oc, 0, 0);
  }
  g.drawImage(lc, 0, 0);
  if (l.overlay !== "none") {
    const r = 200, o = N - r - 8;
    g.globalCompositeOperation = "destination-out"; g.beginPath(); g.arc(o, o, r + 40, 0, 7); g.fill();
    g.globalCompositeOperation = "source-over"; g.fillStyle = l.ovColor; g.beginPath(); g.arc(o, o, r, 0, 7); g.fill();
    if (!small) glyph(g, l.overlay, o, o, l.overlay === "arrow" ? 1 : 1.08, isLight(l.ovColor) ? "#2b2f36" : "#fff");
  }
  return c;
}

const STYLE = ["kind", "image", "bg", "bgColor", "overlay", "ovColor", "outline", "scale"];
const rasters = new Map();
function raster(l, px, small) {
  const key = JSON.stringify([px, small, l.kind === "letters" && l.title, ...STYLE.map((f) => l[f])]);
  if (rasters.has(key)) return rasters.get(key);
  let src = compose(l, small), n = N;
  while (n / 2 >= px) { // halve step by step, a single big downscale looks jagged
    const h = canvas(n / 2), hg = h.getContext("2d");
    hg.imageSmoothingQuality = "high"; hg.drawImage(src, 0, 0, n / 2, n / 2); src = h; n /= 2;
  }
  const c = canvas(px), g = c.getContext("2d");
  g.imageSmoothingQuality = "high"; g.drawImage(src, 0, 0, px, px);
  if (rasters.size > 400) rasters.clear();
  rasters.set(key, c);
  return c;
}

function icon(l, size) { // on-screen copy, sharp on high-density displays
  const c = canvas(size * 2);
  c.style.width = c.style.height = size + "px";
  c.getContext("2d").drawImage(raster(l, size * 2, size < 32), 0, 0);
  return c;
}

/* ---- backend ---- */
function synoToken() {
  try { return decodeURIComponent(parent.SYNO.SDS.Session.SynoToken || ""); } catch (e) { return ""; }
}
async function api(action, data, keepalive = false) {
  const headers = { "X-Shortcut-Manager": "1" }, token = synoToken();
  if (token) headers["X-SYNO-TOKEN"] = token;
  const response = await fetch("api.cgi?" + action, { method: data ? "POST" : "GET", headers, body: data && JSON.stringify(data), credentials: "same-origin", keepalive });
  const reply = await response.text();
  let json;
  try { json = JSON.parse(reply); } catch (e) { throw new Error(`Unexpected reply from the NAS (HTTP ${response.status}).`); }
  if (!response.ok) throw new Error(json.error || "HTTP " + response.status);
  return json;
}
const pngData = (c) => c.toDataURL("image/png").split(",")[1];

/* ---- data: "links" is the draft, "applied" is what the desktop shows ---- */
const FIELDS = ["title", "url", "who", ...STYLE];
const base = { title: "", url: "", who: "all", kind: "letters", image: "", bg: "square", bgColor: "#057feb", overlay: "arrow", ovColor: "#e57000", outline: "none", scale: 100 };
const make = (o) => ({ ...base, ...o, id: Array.from(crypto.getRandomValues(new Uint8Array(8)), (b) => (b % 36).toString(36)).join("") });
let links = [], applied = [], selected, busy = true, failure = "", uploadError = "";

// The draft is saved on the NAS shortly after every edit, one request at a time.
let saved = "", saveTimer, saving = Promise.resolve();
function scheduleSave() {
  if (JSON.stringify(links) === saved) return;
  clearTimeout(saveTimer);
  saveTimer = setTimeout(save, 600);
}
function save() {
  clearTimeout(saveTimer);
  saving = saving.then(async () => {
    const text = JSON.stringify(links);
    if (text === saved) return;
    try { await api("draft", { links }); saved = text; failure = ""; } catch (e) { failure = "Not saved: " + e.message; }
    drawStatus();
  });
  return saving;
}
addEventListener("pagehide", () => { if (!busy && JSON.stringify(links) !== saved) api("draft", { links }, true).catch(() => {}); });

const find = (list, id) => list.find((l) => l.id === id);
function state(l) {
  if (l.removed) return "Removed";
  const a = find(applied, l.id);
  return !a ? "New" : FIELDS.every((f) => a[f] === l[f]) ? "" : "Edited";
}
function urlError(u) {
  if (!u) return "Enter an address.";
  if (/[\s"'<>\\]/.test(u)) return "The address must not contain spaces or quotes.";
  try { return /^https?:\/\//i.test(u) && new URL(u) ? "" : "The address must start with http:// or https://"; }
  catch (e) { return "The address must start with http:// or https://"; }
}
const problem = (l) => !l.removed && (!l.title.trim() || urlError(l.url));

function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k.includes("-") ? e.setAttribute(k, v) : (e[k] = v);
  e.append(...kids); return e;
}

function drawList() {
  $("list").replaceChildren(...links.map((l) => {
    const tag = state(l) || (l.who === "admins" ? "Admins" : "");
    const b = el("button", { onclick: () => { selected = l.id; drawList(); drawEditor(); $("list").querySelector("[aria-current=true]").focus(); }, className: l.removed ? "gone" : "", "aria-current": l.id === selected },
      icon(l, 40), el("span", {}, el("b", {}, l.title || "Untitled"), el("small", {}, l.url || "No address")), tag ? el("i", {}, tag) : "");
    return el("li", {}, b);
  }));
  drawStatus();
  scheduleSave();
}
function drawStatus() {
  const n = links.filter(state).length, bad = links.find(problem);
  $("status").textContent = failure || (bad ? `Complete “${bad.title || "Untitled"}” before applying.` : n ? `${n} ${n === 1 ? "change" : "changes"} not applied. Applying reloads DSM and closes this window.` : "All changes are on the desktop.");
  $("status").className = failure ? "bad" : "";
  $("apply").disabled = busy || !n || !!bad; $("discard").disabled = busy || !n; $("new").disabled = busy;
}

function drawEditor() {
  const l = find(links, selected), E = $("editor");
  if (!l) return E.replaceChildren(el("p", { className: "empty" }, links.length ? "Select a link to edit it." : "No links yet. Add the first one."));
  if (l.removed) return E.replaceChildren(el("div", { className: "empty" }, el("p", {}, `“${l.title}” will be removed when you apply changes.`),
    el("button", { className: "btn", onclick: () => { delete l.removed; drawList(); drawEditor(); } }, "Keep it")));
  const panes = [el("div"), el("div")];
  const refresh = () => { panes.forEach((p) => p.replaceChildren(icon(l, 72), icon(l, 48), icon(l, 24))); drawList(); };
  const set = (o) => { // redraw the form, but keep the scroll position and keyboard focus
    const top = E.scrollTop, label = document.activeElement?.getAttribute("aria-label");
    Object.assign(l, o); drawEditor(); E.scrollTop = top;
    if (label) E.querySelector(`[aria-label="${CSS.escape(label)}"]`)?.focus({ preventScroll: true });
  };
  const row = (label, ...kids) => el("div", { className: "row top" }, el("span", { className: "label" }, label), el("div", {}, ...kids));
  const pick = (text, on, change, node) => el("button", { className: "opt" + (node ? "" : " text"), title: text, "aria-label": text, "aria-pressed": on, onclick: () => set(change) }, node || text);
  const colors = (key, label) => el("div", { className: "opts colors" }, ...COLORS.map((c) => {
    const fill = canvas(1), g = fill.getContext("2d"); // drawn, because dark mode packages recolour CSS colours
    g.fillStyle = c; g.fillRect(0, 0, 1, 1);
    return el("button", { className: "sw", title: c, "aria-label": `${label} ${c}`, "aria-pressed": l[key] === c, onclick: () => set({ [key]: c }) }, fill);
  }), el("input", { type: "color", value: l[key], title: "Custom colour", "aria-label": `${label}: custom`, oninput: (e) => { l[key] = e.target.value; refresh(); }, onchange: () => set({}) }));
  const sample = (o) => icon({ ...l, ...o }, 36);

  const hint = el("p", { className: "hint" });
  const check = () => { const e = l.url ? urlError(l.url) : ""; hint.textContent = e || "Include the port if the service uses one."; hint.className = "hint" + (e ? " bad" : ""); open.disabled = !!urlError(l.url); };
  const open = el("button", { className: "btn", onclick: () => window.open(l.url, "_blank", "noopener") }, "Test");
  const url = el("input", { type: "url", value: l.url, placeholder: "https://service.example.net:8443", "aria-label": "Address", oninput: () => { l.url = url.value.trim(); check(); refresh(); } });
  const title = el("input", { type: "text", id: "title", value: l.title, maxLength: 40, "aria-label": "Name", oninput: () => { l.title = title.value = title.value.replace(/[<>]/g, ""); refresh(); } });
  const who = el("select", { "aria-label": "Visible to", onchange: () => { l.who = who.value; refresh(); } }, el("option", { value: "all" }, "All DSM users"), el("option", { value: "admins" }, "Administrators only"));
  who.value = l.who;

  const drop = el("div", { className: "drop" }, el("button", { className: "btn", onclick: () => $("file").click() }, l.image ? "Replace image" : "Choose image"), "  or drop PNG, SVG, JPEG, WebP", uploadError ? el("p", { className: "hint bad", role: "alert" }, uploadError) : "");
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); upload(e.dataTransfer.files[0]); };
  const scale = el("input", { type: "range", min: 50, max: 100, step: 5, value: l.scale, "aria-label": "Size", oninput: () => { l.scale = +scale.value; refresh(); } });

  E.replaceChildren(
    el("div", { className: "preview", "aria-label": "Preview on dark and light wallpaper" }, ...panes),
    row("Name", title),
    row("Address", el("div", { className: "opts" , style: "flex-wrap:nowrap" }, url, open), hint),
    row("Visible to", who),
    el("hr"),
    row("Icon", el("div", { className: "opts" }, pick("Image", l.kind === "image", { kind: "image" }), pick("Letters", l.kind === "letters", { kind: "letters", bg: l.kind === "image" ? "square" : l.bg })),
      l.kind === "image" ? drop : el("p", { className: "hint" }, "Made from the name.")),
    row("Background", el("div", { className: "opts" }, ...Object.keys(BACKGROUNDS).map((b) => pick(BACKGROUNDS[b], l.bg === b, { bg: b }, sample({ bg: b, overlay: "none" })))),
      l.bg !== "none" || l.kind !== "image" ? colors("bgColor", "Background colour") : ""),
    row("Overlay", el("div", { className: "opts" }, pick("No overlay", l.overlay === "none", { overlay: "none" }, sample({ overlay: "none" })), ...OVERLAYS.map((o) => pick(GLYPHS[o][0], l.overlay === o, { overlay: o }, badge(o, l.ovColor)))),
      l.overlay !== "none" ? colors("ovColor", "Overlay colour") : ""),
    row("Outline", el("div", { className: "opts" }, ...[["none", "None"], ["light", "Light"], ["dark", "Dark"]].map(([k, t]) => pick(t, l.outline === k, { outline: k })))),
    row("Size", scale),
    el("hr"),
    el("div", { className: "opts" }, el("button", { className: "btn", onclick: () => add({ ...structuredClone(l), title: l.title + " copy" }) }, "Duplicate"),
      el("button", { className: "btn", onclick: () => { if (find(applied, l.id)) l.removed = true; else links = links.filter((x) => x !== l); drawList(); drawEditor(); } }, "Remove")));
  check(); refresh();
}

function add(o) { const l = make(o); links.push(l); selected = l.id; drawList(); drawEditor(); $("title").focus(); $("title").select(); }

async function upload(file) {
  const l = find(links, selected);
  if (!file || !l) return;
  uploadError = "";
  try {
    const im = new Image(), address = URL.createObjectURL(file);
    im.src = address;
    try { await im.decode(); } catch (e) { throw new Error("This file is not an image the browser can read."); } finally { URL.revokeObjectURL(address); }
    const logo = trim(im), { image } = await api("image", { data: pngData(logo) });
    images[image] = logo;
    Object.assign(l, { kind: "image", image });
  } catch (e) { uploadError = e.message; }
  drawList(); drawEditor(); uploadError = "";
}
function trim(im) { // cut transparent margins, so that all logos get the same visual size
  const w = im.width || 512, h = im.height || 512, k = 512 / Math.max(w, h);
  const c = canvas(Math.max(1, Math.round(w * k)), Math.max(1, Math.round(h * k)));
  const g = c.getContext("2d"); g.imageSmoothingQuality = "high"; g.drawImage(im, 0, 0, c.width, c.height);
  const d = g.getImageData(0, 0, c.width, c.height).data; let x0 = c.width, y0 = c.height, x1 = -1, y1 = -1;
  for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) if (d[(y * c.width + x) * 4 + 3] > 8) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  if (x1 < 0) return c;
  const t = canvas(x1 - x0 + 1, y1 - y0 + 1); t.getContext("2d").drawImage(c, -x0, -y0); return t;
}

$("file").onchange = (e) => { upload(e.target.files[0]); e.target.value = ""; };
$("new").onclick = () => { const last = links.at(-1); add(last ? { overlay: last.overlay, ovColor: last.ovColor } : {}); };
$("discard").onclick = () => { links = structuredClone(applied); if (!find(links, selected)) selected = links[0]?.id; drawList(); drawEditor(); };
$("apply").onclick = async () => {
  busy = $("body").inert = true; failure = ""; await save(); drawStatus();
  try {
    if (failure) throw new Error(failure);
    $("status").textContent = "Applying, DSM will reload…";
    const icons = {};
    for (const l of links) {
      if (l.removed || !state(l)) continue;
      icons[l.id] = Object.fromEntries(ICON_SIZES.map((s) => [s, pngData(raster(l, s, s < 32))]));
    }
    await api("apply", { links, icons });
    parent.SYNO.SDS.ShortcutManager.applyChanges();
  } catch (e) { busy = $("body").inert = false; failure = e.message; drawStatus(); }
};

async function start() {
  try {
    const data = await api("state");
    links = data.draft; applied = data.applied; saved = JSON.stringify(links); selected = links[0]?.id;
    const names = new Set([...links, ...applied].map((l) => l.image).filter(Boolean));
    await Promise.all([...names].map(async (name) => {
      const im = new Image();
      im.src = "data:image/png;base64," + (await api("image=" + name)).data;
      await im.decode(); images[name] = im;
    }));
    busy = false; drawList(); drawEditor();
  } catch (e) { $("status").textContent = e.message; $("status").className = "bad"; }
}
start();
