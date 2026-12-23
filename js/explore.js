// Aerial explorer: still views, camera flights between them, clickable villas, filters and the welcome tour.
import { $, $$, esc, store, bus, calm, STATUS, type, area, fmtArea, matches, filtering } from "./data.js";
import { icon, logo, actions, badge, facts, priceLine, modal, closeModal } from "./ui.js";
import { plan } from "./plans.js";

const W = 2560, H = 1440, small = () => innerWidth * devicePixelRatio < 1500 && innerHeight * devicePixelRatio < 1000;
const img = (v) => `assets/views/${v}${small() ? "-md" : ""}.jpg`;
let view = "m1", show = false, busy = false, tour = null, root = null, pan = { x: 0, y: 0 };
const sceneOf = (v) => Object.entries(store.project.scenes).find(([, s]) => s.views.includes(v));

/* ---------- availability controls, shared with the list page ---------- */
export function filterPanel() {
  const opt = (k, v, t) => `<label><input type="radio" name="${k}" value="${v}" ${store.filter[k] === v ? "checked" : ""}><span>${t}</span></label>`;
  const rows = [...new Set([...store.units.values()].map((u) => u.row))].sort();
  return `<fieldset><legend>Status</legend>${opt("status", "", "All")}${Object.entries(STATUS).map(([k, t]) => opt("status", k, t)).join("")}</fieldset>
    <fieldset><legend>Type</legend>${opt("type", "", "All")}${Object.entries(store.project.types).map(([k, t]) => opt("type", k, `${esc(t.name)}, ${t.beds} bed`)).join("")}</fieldset>
    <fieldset><legend>Terrace, from the sea</legend>${opt("row", "", "All")}${rows.map((r) => opt("row", r, r)).join("")}</fieldset>`;
}
export const setFilter = (el) => { store.filter[el.name] = el.value; };

/* ---------- drawing ---------- */
function overlay() {
  const m = store.masks[view], svg = $(".outlines", root); if (!m) { svg.innerHTML = ""; return; }
  const near = sceneOf(view)[0] === "villas";
  svg.innerHTML = Object.entries(m.units).map(([id, g]) => {
    const u = store.units.get(+id); if (!u) return "";
    return `<path d="${g.d}" class="${u.status}${matches(u) ? "" : " dim"}" data-unit="${id}" ${near || show ? `tabindex="0" role="button" aria-label="Residence ${id}, ${STATUS[u.status]}, ${type(u).beds} bedrooms"` : ""}/>`;
  }).join("");
  $(".stage", root).classList.toggle("show", show || filtering()); $(".stage", root).classList.toggle("near", near);
  $(".pins", root).innerHTML = near ? "" : Object.entries(store.project.places).map(([k, p]) => {
    const c = m.places[p.id || k]; return c ? `<button class="pin" data-place="${k}" style="left:${c[0] / W * 100}%;top:${c[1] / H * 100}%"><span>${p.tour ? icon("cube") : ""}${esc(p.name)}</span></button>` : "";
  }).join("");
  const n = [...store.units.values()].filter(matches), free = n.filter((u) => u.status === "available").length;
  $(".count", root).innerHTML = `<b>${free}</b> available of ${n.length} <a href="#/availability">See list</a>${store.stale ? ` <i>Live data offline, showing the last known status</i>` : ""}`;
}
function chrome() {
  const [key, s] = sceneOf(view), i = s.views.indexOf(view);
  $(".where b", root).textContent = key === "masterplan" ? s.label : `${s.label} ${i + 1}`;
  $(".dots", root).innerHTML = s.views.map((_, j) => `<i class="${j === i ? "on" : ""}"></i>`).join("");
  $(".stage > img", root).alt = key === "masterplan" ? "Aerial view of the whole site at sunset" : "Aerial view of the villas";
}
function fit() {  // the image always covers the screen; what overflows can be dragged into view
  const s = $(".stage", root); if (!s) return;
  const vw = root.clientWidth, vh = root.clientHeight, k = Math.max(vw / W, vh / H), w = W * k, h = H * k, mx = (w - vw) / 2, my = (h - vh) / 2;
  pan.x = Math.max(-mx, Math.min(mx, pan.x)); pan.y = Math.max(-my, Math.min(my, pan.y));
  Object.assign(s.style, { width: `${w}px`, height: `${h}px`, transform: `translate(${(vw - w) / 2 + pan.x}px, ${(vh - h) / 2 + pan.y}px)` });
  root.classList.toggle("pans", mx > 60);
}

/* ---------- moving between views ---------- */
const flights = new Map();
const loadFlight = (id) => { if (!flights.has(id)) flights.set(id, fetch(`assets/flights/${id}.mp4`).then((r) => { if (!r.ok) throw 0; return r.blob(); }).then((b) => URL.createObjectURL(b)).catch(() => null)); return flights.get(id); };
const loadImage = (src) => { const i = new Image(); i.src = src; return i.decode().catch(() => {}); };
function preload() {
  const v = sceneOf(view)[1].views, i = v.indexOf(view);
  for (const j of [(i + 1) % v.length, (i + v.length - 1) % v.length]) { loadImage(img(v[j])); if (!calm.matches) loadFlight(`${view}-${v[j]}`); }
}
async function go(next, push = true) {
  if (busy || next === view || !root) return;
  const here = root, from = view, stage = $(".stage", here), still = $(".stage > img", here), vid = $("video", here);
  const same = sceneOf(from) === sceneOf(next) || sceneOf(from)[0] === sceneOf(next)[0];
  busy = true; here.classList.add("moving"); hideTip();
  const ready = loadImage(img(next)); view = next;
  const url = same && !calm.matches ? await Promise.race([loadFlight(`${from}-${next}`), new Promise((r) => setTimeout(r, 900, null))]) : null;
  if (here !== root) { busy = false; return; }
  if (url) {
    vid.src = url;
    try { await vid.play(); vid.classList.add("on"); await new Promise((r) => { vid.onended = r; setTimeout(r, 2200); }); } catch { /* falls through to the still */ }
    await ready; still.src = img(next); await still.decode().catch(() => {});
    vid.classList.remove("on");
  } else {
    stage.classList.add(same ? "fade" : "flash"); await Promise.all([ready, new Promise((r) => setTimeout(r, calm.matches ? 0 : 420))]);
    still.src = img(next); await still.decode().catch(() => {}); stage.classList.remove("fade", "flash");
  }
  busy = false; if (here !== root) return;
  here.classList.remove("moving"); chrome(); overlay(); preload();
  if (push) history.replaceState(null, "", hash());
}
const hash = () => { const [k, s] = sceneOf(view), i = s.views.indexOf(view); return `#/${k === "masterplan" ? "" : k}${i ? `${k === "masterplan" ? "view" : ""}/${i + 1}` : ""}`; };
export const step = (d) => { const v = sceneOf(view)[1].views; return go(v[(v.indexOf(view) + d + v.length) % v.length]); };

/* ---------- cards ---------- */
export function unitCard(id) {
  const u = store.units.get(+id); if (!u) return; hideTip();
  const t = type(u);
  modal(`<div class="top">${badge(u.status)}</div><div class="thumb">${plan(t.floors[0].id, { labels: false, title: `Plan of Residence ${id}` })}</div>
    <h2>Residence ${id}</h2><p>${esc(t.name)} · ${facts(u)}</p><p class="price">${esc(priceLine(u))}</p>
    <a class="pill blue full" href="#/residence/${id}">Explore residence ${icon("next")}</a>`, "unit", `Residence ${id}`);
}
function openPlace(k) {  // a place with a 360 tour opens it at once, others show a card
  const p = store.project.places[k]; hideTip();
  if (p.tour) { store.from = hash(); location.hash = `#/places/${k}`; return; }
  modal(`<img src="${esc(p.image)}" alt="" width="640" height="360"><div class="pad"><h2>${esc(p.name)}</h2><p>${esc(p.text)}</p>${p.to ? `<a class="pill blue full" href="${esc(p.to)}">${esc(p.action)}</a>` : ""}</div>`, "place", p.name);
}
let tip;
const hideTip = () => { tip?.remove(); tip = null; };
function showTip(e, id) {
  const u = store.units.get(+id); if (!tip) { tip = document.createElement("div"); tip.className = "tip"; root.append(tip); }
  if (tip.dataset.id !== id) { tip.dataset.id = id; tip.innerHTML = `<b>Residence ${id}</b>${badge(u.status)}<span>${facts(u)}</span>`; }
  tip.style.transform = `translate(${Math.min(root.clientWidth - 230, e.clientX + 16)}px, ${Math.max(70, e.clientY - 84)}px)`;
}

/* ---------- welcome tour ---------- */
function stopTour() { if (!tour) return; clearTimeout(tour.t); tour = null; $(".guide", root)?.remove(); root?.classList.remove("touring"); }
async function tourStep(i) {
  const list = store.project.welcome; if (i >= list.length) { stopTour(); return; }
  clearTimeout(tour.t); tour.i = i; await go(list[i].view); if (!tour || tour.i !== i) return;
  let g = $(".guide", root); if (!g) { g = document.createElement("div"); g.className = "guide"; g.setAttribute("aria-live", "polite"); root.append(g); }
  g.innerHTML = `<h2>${esc(list[i].title)}</h2><p>${esc(list[i].text)}</p><div><button class="link" data-do="tour-stop">End tour</button><span>${i + 1} of ${list.length}</span><button class="pill light" data-do="tour-next">${i + 1 < list.length ? "Next" : "Choose a villa"}</button></div>`;
  if (i + 1 < list.length) tour.t = setTimeout(() => tour && tourStep(i + 1), 6500);
}

/* ---------- mount ---------- */
export function mount(el, scene, n) {
  const views = store.project.scenes[scene].views, target = views[Math.min(views.length, Math.max(1, n || 1)) - 1];
  document.body.dataset.page = "explore"; closeModal();
  document.title = `${store.project.name} | ${store.project.scenes[scene].label}`;
  $("#bar").innerHTML = `<div class="left">${scene === "villas" ? `<a class="ico" href="#/" aria-label="Back to masterplan">${icon("back")}</a>` : ""}<nav class="pill glass" aria-label="Main">${logo()}<a href="#/availability">Availability</a><a href="#/${scene === "villas" ? "villas" : ""}" aria-current="page">${esc(store.project.scenes[scene].label)}</a></nav></div>
    <div class="right"><label class="switch"><span>Availability</span><input type="checkbox" role="switch" ${show ? "checked" : ""}><i></i></label>${actions()}</div>`;
  $("#bar .switch input").addEventListener("change", (e) => { show = e.target.checked; root.classList.toggle("counting", show); overlay(); });
  if (root && root.isConnected) { go(target, false); return; }   // already here: fly or flash instead of rebuilding
  view = target; busy = false; pan = { x: 0, y: 0 };
  el.innerHTML = `<section class="explore${show ? " counting" : ""}"><h1 class="sr">${esc(store.project.name)}: ${esc(store.project.tagline)}</h1>
    <div class="stage"><img src="${img(view)}" alt="" width="${W}" height="${H}" fetchpriority="high" draggable="false"><video muted playsinline preload="auto" tabindex="-1" aria-hidden="true"></video><svg class="outlines" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none"></svg><div class="pins"></div></div>
    <div class="shade" aria-hidden="true"></div>${store.project.preview ? `<p class="sample">${esc(store.project.preview)}</p>` : ""}
    <details class="filter"><summary>${icon("filter")}<span>Filter</span></summary><form>${filterPanel()}<button type="reset" class="link">Clear filters</button></form></details>
    <p class="count" aria-live="polite"></p>
    <button class="pill glassy welcome" data-do="tour">${icon("play")}Welcome tour</button>
    <div class="where"><button class="ico" data-do="prev" aria-label="Previous view">${icon("back")}</button><div class="pill glassy"><b></b><span class="dots" aria-hidden="true"></span></div><button class="ico" data-do="next" aria-label="Next view">${icon("next")}</button></div>
  </section>`;
  root = $(".explore", el); fit(); chrome(); overlay(); preload();
  const panel = $(".filter form", root);
  panel.addEventListener("change", (e) => { setFilter(e.target); root.classList.add("counting"); overlay(); });
  panel.addEventListener("reset", () => { store.filter = { status: "", type: "", row: "" }; panel.innerHTML = filterPanel() + `<button type="reset" class="link">Clear filters</button>`; root.classList.toggle("counting", show); overlay(); });
  root.addEventListener("click", (e) => {
    if (drag?.moved) return;
    const act = e.target.closest("[data-do]")?.dataset.do;
    if (act === "tour") { tour = { i: 0 }; root.classList.add("touring"); return tourStep(0); }
    if (act === "tour-next") return tourStep(tour.i + 1);
    if (act === "tour-stop") return stopTour();
    if (act === "prev" || act === "next") { stopTour(); return step(act === "next" ? 1 : -1); }
    const u = e.target.closest("[data-unit]"), p = e.target.closest("[data-place]");
    if (!e.target.closest(".filter")) $(".filter", root).open = false;
    if (u && (show || filtering() || $(".stage", root).classList.contains("near"))) { stopTour(); unitCard(u.dataset.unit); }
    else if (u) openPlace("villas"); else if (p) { stopTour(); openPlace(p.dataset.place); }
  });
  root.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target.dataset?.unit) { e.preventDefault(); unitCard(e.target.dataset.unit); } });
  let drag = null; const stage = $(".stage", root);
  stage.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, y: e.clientY, px: pan.x, py: pan.y, moved: false }; });
  root.addEventListener("pointermove", (e) => {
    if (drag && e.buttons) { const dx = e.clientX - drag.x, dy = e.clientY - drag.y; if (Math.hypot(dx, dy) > 6) drag.moved = true; if (drag.moved) { pan = { x: drag.px + dx, y: drag.py + dy }; fit(); hideTip(); } return; }
    if (e.pointerType === "mouse") { const id = e.target.dataset?.unit; id && (show || filtering() || stage.classList.contains("near")) ? showTip(e, id) : hideTip(); }
  });
  root.addEventListener("pointerleave", hideTip);
}
export function unmount() { stopTour(); hideTip(); root = null; }
addEventListener("resize", () => root && fit());
addEventListener("keydown", (e) => { if (root && !$("dialog[open]") && !e.target.closest("input:not([role=switch]), textarea, select")) { if (e.key === "ArrowRight") step(1); if (e.key === "ArrowLeft") step(-1); } });
bus.addEventListener("units", () => root && !busy && overlay());
