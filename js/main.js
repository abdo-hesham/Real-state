// Routes: #/  #/view/2  #/villas  #/villas/2  #/availability  #/residence/27  #/residence/27/tour  #/residence/27/tour/kitchen  #/places/club
import { $, load, calm } from "./data.js";
import { share, fullscreen, bookForm, closeModal } from "./ui.js";
import * as explore from "./explore.js";
import * as residence from "./residence.js";
import * as tour from "./tour.js";

const el = $("#view"); let page = "";
function route() {
  const [a = "", b, c, d] = location.hash.replace(/^#\/?/, "").split("/");
  const next = a === "places" ? "tour" : a === "residence" ? (c === "tour" ? "tour" : "unit") : a === "availability" ? "list" : "explore";
  if (page === "explore" && next !== "explore") explore.unmount();
  if (page === "unit" || page === "list") residence.unmount();
  if (page === "tour") tour.unmount();
  closeModal();
  if (next === "unit") residence.mountUnit(el, Number(b)); else if (next === "tour") tour.mount(el, a === "places" ? b : Number(b), d); else if (next === "list") residence.mountList(el);
  else explore.mount(el, a === "villas" ? "villas" : "masterplan", Number(b));
  if (page && page !== next) el.focus({ preventScroll: true });
  page = next;
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-do]"); if (!b) return;
  if (b.dataset.do === "book" || b.dataset.do === "ask") bookForm(b.dataset.unit || location.hash.match(/residence\/(\d+)/)?.[1]);
  if (b.dataset.do === "share") share(); if (b.dataset.do === "full") fullscreen(); if (b.dataset.do === "print") print();
});
if (new URLSearchParams(location.search).has("kiosk")) {  // sales-gallery touchscreen: return to the masterplan when nobody is using it
  let t; const reset = () => { clearTimeout(t); t = setTimeout(() => { closeModal(); location.hash = "#/"; }, 120000); };
  for (const n of ["pointerdown", "keydown", "wheel"]) addEventListener(n, reset, { passive: true }); reset();
}
// Preloader: real steps (data, then the first picture), at least long enough for the waves to draw, never longer than 9 s.
const cover = $("#load"), wait = (ms) => new Promise((r) => setTimeout(r, ms)), fill = (p) => cover?.style.setProperty("--p", p);
const open = () => { if (!cover || cover.classList.contains("done")) return; cover.classList.add("done"); setTimeout(() => cover.remove(), calm.matches ? 0 : 1200); };
async function firstPicture() {
  const pic = $("#view img[src]"); if (page === "list" || page === "tour" || !pic) return;   // the tour has its own loading screen
  await pic.decode().catch(() => {});
}
requestAnimationFrame(() => fill(.3));
const drawn = wait(calm.matches ? 0 : 1500);
load().then(async () => {
  addEventListener("hashchange", route); route(); fill(.62);
  await Promise.race([firstPicture(), wait(9000)]); fill(1); await drawn; await wait(calm.matches ? 0 : 650); open();
}).catch((e) => { console.error(e); el.innerHTML = `<p class="fatal">The project data didn't load. Check your connection, then <a href="">reload the page</a>.</p>`; open(); });
