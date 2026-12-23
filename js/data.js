// Project settings, live unit data and small shared helpers.
export const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
export const $ = (s, root = document) => root.querySelector(s);
export const $$ = (s, root = document) => [...root.querySelectorAll(s)];
export const calm = matchMedia("(prefers-reduced-motion: reduce)");
export const STATUS = { available: "Available", reserved: "Reserved", sold: "Sold" };

export const store = { project: null, masks: null, units: new Map(), updated: null, stale: false, filter: { status: "", type: "", row: "" } };
export const bus = new EventTarget();

const get = async (url) => { const r = await fetch(url, { cache: "no-store" }); if (!r.ok) throw new Error(`${url}: ${r.status}`); return r; };

// A published Google Sheet (File > Share > Publish to web > CSV) with columns id, status, price works as the live source.
export function parseCsv(text) {
  const rows = []; let row = [], cell = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) { if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') quoted = false; else cell += c; }
    else if (c === '"') quoted = true;
    else if (c === ",") { row.push(cell); cell = ""; }
    else if (c === "\n") { row.push(cell); rows.push(row); row = []; cell = ""; }
    else if (c !== "\r") cell += c;
  }
  if (cell || row.length) { row.push(cell); rows.push(row); }
  const head = (rows.shift() || []).map((h) => h.trim().toLowerCase());
  return rows.filter((r) => r.some((c) => c.trim())).map((r) => Object.fromEntries(head.map((h, i) => [h, (r[i] ?? "").trim()])));
}

function merge(list) {
  let changed = false;
  for (const raw of list) {
    const id = Number(raw.id); if (!Number.isInteger(id)) continue;
    const old = store.units.get(id) || {}, next = { ...old, id };
    for (const k of ["row", "type"]) if (raw[k]) next[k] = raw[k];
    const status = String(raw.status || "").toLowerCase(); if (STATUS[status]) next.status = status;
    if ("price" in raw) next.price = raw.price === null || raw.price === "" ? null : Number(String(raw.price).replace(/[^\d.]/g, "")) || null;
    if (!next.status || !store.project.types[next.type]) continue;   // unknown unit or type: ignore the row
    if (JSON.stringify(old) !== JSON.stringify(next)) { store.units.set(id, next); changed = true; }
  }
  return changed;
}

async function refresh() {
  const src = store.project.availability.source;
  const was = store.stale;
  try {
    const text = await (await get(src)).text();
    const changed = merge(text.trimStart().startsWith("{") ? JSON.parse(text).units : parseCsv(text));
    store.updated = new Date(); store.stale = false;
    if (changed || was) bus.dispatchEvent(new Event("units"));
  } catch { store.stale = true; if (!was) bus.dispatchEvent(new Event("units")); }
}

export async function load() {
  const [project, base, masks] = await Promise.all(["data/project.json", "data/units.json", "data/masks.json"].map((u) => get(u).then((r) => r.json())));
  store.project = project; store.masks = masks; merge(base.units);
  await refresh();
  setInterval(() => { if (!document.hidden) refresh(); }, Math.max(5, project.availability.refreshSeconds) * 1000);
}

export const type = (u) => store.project.types[u.type];
export const area = (u) => type(u).floors.reduce((s, f) => s + f.area, 0);
export const fmtArea = (m2) => store.project.areaUnit === "ft2" ? `${Math.round(m2 * 10.7639).toLocaleString("en")} sq ft` : `${m2} m²`;
export const fmtPrice = (u) => store.project.showPrices && u.price && u.status !== "sold" ? new Intl.NumberFormat("en", { style: "currency", currency: store.project.currency, maximumFractionDigits: 0 }).format(u.price) : "";
export const matches = (u) => Object.entries(store.filter).every(([k, v]) => !v || u[k] === v);
export const filtering = () => Object.values(store.filter).some(Boolean);
