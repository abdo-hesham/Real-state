// Villa page (one screen: a photo of the chosen room and a side panel) and the availability list.
import { $, $$, esc, store, bus, type, area, fmtArea, fmtPrice, matches } from "./data.js";
import { icon, logo, footer, actions, badge, facts, priceLine, modal, closeModal } from "./ui.js";
import { filterPanel, setFilter } from "./explore.js";
import { plan, planSpot } from "./plans.js";
let cleanup = () => {};
export const unmount = () => { cleanup(); cleanup = () => {}; };

const TABS = { plan: "Plan", finishes: "Finishes", details: "Details", location: "Location" };
const keep = { shot: "", tab: "plan" };   // stays the same while you step from villa to villa, so they are easy to compare

// Part of the masterplan picture around this villa, with the villa filled in.
function locator(id) {
  const seen = store.project.scenes.masterplan.views.filter((v) => store.masks[v]?.units[id]);
  const size = (v) => { const n = store.masks[v].units[id].d.match(/-?\d+(\.\d+)?/g).map(Number), x = n.filter((_, i) => !(i % 2)), y = n.filter((_, i) => i % 2); return { v, x: (Math.min(...x) + Math.max(...x)) / 2, y: (Math.min(...y) + Math.max(...y)) / 2, a: (Math.max(...x) - Math.min(...x)) * (Math.max(...y) - Math.min(...y)) }; };
  const b = seen.map(size).sort((p, q) => q.a - p.a)[0]; if (!b) return "";
  const w = 1280, h = 860, x = Math.max(0, Math.min(2560 - w, b.x - w / 2)), y = Math.max(0, Math.min(1440 - h, b.y - h / 2));
  return `<svg class="locator" viewBox="${x} ${y} ${w} ${h}" role="img" aria-label="Where Residence ${id} is on the site"><image href="assets/views/${b.v}-md.jpg" width="2560" height="1440" preserveAspectRatio="none"/><path d="${store.masks[b.v].units[id].d}"/><circle cx="${b.x}" cy="${b.y}" r="64"/></svg>`;
}

export function mountUnit(el, id) {
  const u = store.units.get(id), p = store.project;
  if (!u) { document.body.dataset.page = "list"; document.title = `Residence not found | ${p.name}`; $("#bar").innerHTML = `<div class="left">${logo()}</div>`; el.innerHTML = `<section class="wrap empty"><h1>Residence not found</h1><p>There is no residence ${esc(id)}.</p><a class="pill dark" href="#/availability">See all residences</a></section>`; return; }
  const t = type(u), ids = [...store.units.keys()].sort((a, b) => a - b), at = ids.indexOf(id), nb = (d) => ids[(at + d + ids.length) % ids.length];
  const onFloor = (g, f) => g.floors ? g.floors.includes(f) : f !== "upper", shots = p.gallery.filter((g) => t.floors.some((f) => onFloor(g, f.id)));
  const rows = [["Type", t.name], ["Levels", t.floors.length], ["Bedrooms", t.beds], ["Bathrooms", t.baths], ["Total area", fmtArea(area(u))], ["Pool", t.pool], ["Parking", `${t.parking} covered`], ["Terrace", `Row ${u.row} from the sea`]];
  const dl = (list) => `<dl>${list.map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl>`;
  const specs = (open) => p.specs.map((s, i) => `<details ${open ? "open" : `name="specs" ${i ? "" : "open"}`}><summary>${esc(s.name)}${open ? "" : icon("plus")}</summary><ul>${s.items.map(([a, b]) => `<li><b>${esc(a)}</b> ${esc(b)}</li>`).join("")}</ul></details>`).join("");
  const sheets = t.floors.map((f, i) => `<section class="${i ? "leaf" : "first"}"><div class="sheet">${plan(f.id, { title: "" })}</div><div><h2>${esc(f.name)}</h2><p>${fmtArea(f.area)}. ${esc(f.text)}</p></div></section>`);   // brochure pages
  const tel = p.contact.phone.replace(/[^\d+]/g, ""), ask = u.status === "sold" ? "Ask about similar villas" : "Inquire for pricing";
  closeModal(); scrollTo({ top: 0, behavior: "instant" }); document.body.dataset.page = "unit"; document.title = `Residence ${id} | ${p.name}`;
  $("#bar").innerHTML = `<div class="left"><nav class="pill glass" aria-label="Main">${logo()}<a href="#/availability">Availability</a><a href="#/villas">Villas</a></nav>
    <div class="stepper"><a class="ico flat" href="#/residence/${nb(-1)}" aria-label="Previous: Residence ${nb(-1)}">${icon("back")}</a><span>Residence ${id}</span><a class="ico flat" href="#/residence/${nb(1)}" aria-label="Next: Residence ${nb(1)}">${icon("next")}</a></div></div><div class="right">${actions()}</div>`;
  el.innerHTML = `<article class="villa">
    <div class="shots">${shots.map((g) => `<img data-key="${g.src}" data-src="assets/stills/${g.src}.jpg" alt="${esc(g.alt)}" width="2560" height="1440">`).join("")}</div>
    <div class="caption" aria-live="polite"><h2></h2><p></p><a class="pill glassy">${icon("cube")}Look around in 360°</a></div>
    <div class="strip" role="group" aria-label="Rooms">${shots.map((g) => `<button data-shot="${g.src}"><img src="assets/stills/${g.src}-sm.jpg" alt="" width="320" height="180"><span>${esc(g.name)}</span></button>`).join("")}</div>
    <section class="panel" aria-label="Residence ${id}">
      <header><div class="live"></div><h1>Residence ${id}</h1><p>${facts(u)}</p></header>
      <div class="tabs" role="tablist" aria-label="About Residence ${id}">${Object.entries(TABS).map(([k, n]) => `<button role="tab" id="tab-${k}" data-tab="${k}" aria-controls="pane-${k}">${n}</button>`).join("")}</div>
      <div class="panes">
        <div role="tabpanel" id="pane-plan" aria-labelledby="tab-plan" tabindex="0"><div class="sheet"></div><div class="under"><div class="floors" role="group" aria-label="Floor">${t.floors.length > 1 ? t.floors.map((f, i) => `<button class="pill" data-floor="${i}">${esc(f.name)}</button>`).join("") : ""}</div><button class="link" data-large>Enlarge plan</button></div><p class="floor-note"></p></div>
        <div role="tabpanel" id="pane-finishes" aria-labelledby="tab-finishes" tabindex="0">${specs(false)}</div>
        <div role="tabpanel" id="pane-details" aria-labelledby="tab-details" tabindex="0"><p>${esc(t.summary)}</p>${dl(rows)}<button class="pill line" data-do="print">${icon("file")}Save as PDF</button></div>
        <div role="tabpanel" id="pane-location" aria-labelledby="tab-location" tabindex="0">${locator(id)}<p>Residence ${id} is in row ${esc(u.row)}, counted from the sea.</p><a class="pill line" href="#/">${icon("map")}Open the masterplan</a></div>
      </div>
      <div class="act"><button class="pill blue" data-do="ask" data-unit="${id}">${ask}</button>${tel ? `<a class="pill line" href="tel:${esc(tel)}">${icon("phone")}Call</a>` : ""}</div>
    </section>
    <p class="sample">${esc(p.preview)}</p></article>
    <article class="brochure" aria-hidden="true"><div class="front"><img src="assets/stills/living.jpg" alt="" width="2560" height="1440"><h1>Residence ${id}</h1></div>
      ${sheets[0]}<section><h2>Facts and features</h2>${dl([["Residence", id], ...rows])}</section>${sheets.slice(1).join("")}<section class="specs"><h2>Specifications</h2>${specs(true)}</section>${footer()}</article>`;

  const root = $(".villa", el), pics = $$(".shots img", root);
  let floorAt = 0;
  const shot = (key) => {
    const i = Math.max(0, shots.findIndex((g) => g.src === key)), g = shots[i]; keep.shot = g.src;
    const load = (im) => { if (im.dataset.src) { im.src = im.dataset.src; delete im.dataset.src; } };
    load(pics[i]); pics[i].decode().catch(() => {}).then(() => { if (keep.shot !== g.src) return; pics.forEach((x, j) => x.classList.toggle("on", j === i)); load(pics[(i + 1) % pics.length]); });
    $(".caption h2", root).textContent = g.name; $(".caption p", root).textContent = g.text; $(".caption a", root).href = `#/residence/${id}/tour/${g.room}`;
    $$(".strip button", root).forEach((b) => b.toggleAttribute("aria-current", b.dataset.shot === g.src));
    const strip = $(".strip", root), b = $(".strip [aria-current]", root); strip.scrollTo({ left: b.offsetLeft - (strip.clientWidth - b.offsetWidth) / 2, behavior: "smooth" });
    if (!onFloor(g, t.floors[floorAt].id)) floor(t.floors.findIndex((f) => onFloor(g, f.id))); else mark();
  };
  const mark = () => $$(".spot").forEach((r) => r.classList.toggle("on", r.dataset.shot === keep.shot));
  const drawing = (f) => plan(f.id, { title: `${f.name} plan, sea at the bottom`, extra: shots.filter((g) => onFloor(g, f.id)).map((g) => planSpot(g.src, g.spots?.[f.id] || g.spot)).join("") });
  const floor = (i) => {
    floorAt = i; const f = t.floors[i]; $(".sheet", root).innerHTML = `${drawing(f)}<span class="north">Sea${icon("down")}</span>`;
    $(".floor-note", root).textContent = `${fmtArea(f.area)}. ${f.text}`; $$("[data-floor]", root).forEach((b, j) => b.setAttribute("aria-pressed", j === i)); mark();
  };
  const tab = (k, focus) => { keep.tab = k; $$("[role=tab]", root).forEach((b) => { const on = b.dataset.tab === k; b.setAttribute("aria-selected", on); b.tabIndex = on ? 0 : -1; $(`#pane-${b.dataset.tab}`, root).hidden = !on; if (on && focus) b.focus(); }); };
  const step = (d) => { const i = shots.findIndex((g) => g.src === keep.shot); shot(shots[(i + d + shots.length) % shots.length].src); };
  const enlarge = () => { const f = t.floors[floorAt], d = modal(`<h2>${esc(f.name)}</h2><div class="sheet">${drawing(f)}</div>`, "large", `${f.name} plan`); mark(); d.addEventListener("click", (e) => { const s = e.target.closest("[data-shot]"); if (s) { d.close(); shot(s.dataset.shot); } }); };
  root.addEventListener("click", (e) => {
    const b = e.target.closest("[data-shot],[data-floor],[data-tab],[data-large]"); if (!b) return;
    if (b.dataset.shot) shot(b.dataset.shot); else if (b.dataset.floor) floor(+b.dataset.floor); else if (b.dataset.tab) tab(b.dataset.tab); else enlarge();
  });
  let sx = null; const photo = $(".shots", root);   // swipe the photo
  photo.addEventListener("pointerdown", (e) => { sx = e.clientX; }); photo.addEventListener("pointerup", (e) => { if (sx !== null && Math.abs(e.clientX - sx) > 50) step(e.clientX < sx ? 1 : -1); sx = null; });
  const keys = (e) => {
    const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (!d || e.altKey || e.ctrlKey || e.metaKey || $("dialog[open]")) return;
    if (e.target.closest?.("[role=tablist]")) { const k = Object.keys(TABS); tab(k[(k.indexOf(keep.tab) + d + k.length) % k.length], true); } else step(d);
  };
  addEventListener("keydown", keys);
  const live = () => { const n = store.units.get(id); $(".live", root).innerHTML = badge(n.status) + (fmtPrice(n) ? `<b>${esc(priceLine(n))}</b>` : ""); };
  live(); bus.addEventListener("units", live); floor(0); tab(keep.tab); shot(keep.shot);
  cleanup = () => { removeEventListener("keydown", keys); bus.removeEventListener("units", live); };
}

export function mountList(el) {
  const p = store.project; closeModal(); scrollTo({ top: 0, behavior: "instant" }); document.body.dataset.page = "list"; document.title = `Availability | ${p.name}`;
  $("#bar").innerHTML = `<div class="left"><a class="ico flat" href="#/" aria-label="Back to masterplan">${icon("back")}</a>${logo()}<nav aria-label="Main"><a href="#/availability" aria-current="page">${icon("list")}Availability</a><a href="#/">${icon("map")}Masterplan</a></nav></div><div class="right">${actions()}</div>`;
  el.innerHTML = `<section class="wrap list"><header><h1>Availability</h1><p class="sum" aria-live="polite"></p></header><form class="bar-filter">${filterPanel()}</form><ul class="cards"></ul></section>${footer()}`;
  const draw = () => {
    const all = [...store.units.values()].sort((a, b) => a.id - b.id), on = all.filter(matches), n = (s) => all.filter((u) => u.status === s).length;
    $(".sum", el).textContent = `${n("available")} available, ${n("reserved")} reserved, ${n("sold")} sold. ${store.stale ? "Live data offline, showing the last known status." : `Updated ${store.updated.toLocaleTimeString("en", { hour: "2-digit", minute: "2-digit" })}.`}`;
    $(".cards", el).innerHTML = on.map((u) => `<li><a href="#/residence/${u.id}" class="${u.status}">${plan(type(u).floors[0].id, { labels: false, title: "" })}<span class="row"><b>Residence ${u.id}</b>${badge(u.status)}</span><span>${esc(type(u).name)} · Row ${u.row}</span><span>${facts(u)}</span></a></li>`).join("") || `<li class="none">No residence matches these filters.<button class="link" data-clear>Clear filters</button></li>`;
  };
  draw(); bus.addEventListener("units", draw); cleanup = () => bus.removeEventListener("units", draw);
  const form = $(".bar-filter", el); form.addEventListener("change", (e) => { setFilter(e.target); draw(); });
  $(".cards", el).addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) { store.filter = { status: "", type: "", row: "" }; form.innerHTML = filterPanel(); draw(); } });
}
