// 360° walkthrough of a villa or a shared place. Each room is one equirectangular photo or render; the image centre faces the sea (plan south).
import { $, $$, esc, store, calm, type } from "./data.js";
import { icon, share, fullscreen } from "./ui.js";
import { plan, planPoint, sitePlan, sitePoint } from "./plans.js";

const VS = "attribute vec2 p;varying vec2 v;void main(){v=p;gl_Position=vec4(p,0.,1.);}";
const FS = `precision highp float;varying vec2 v;uniform sampler2D a,b;uniform float mixv,yaw,pitch,fa,fb,asp;const float PI=3.14159265;
vec3 look(sampler2D t,float f){vec3 d=normalize(vec3(v.x*asp*f,v.y*f,1.));float c=cos(pitch),s=sin(pitch);d=vec3(d.x,d.y*c+d.z*s,d.z*c-d.y*s);
c=cos(yaw);s=sin(yaw);d=vec3(d.x*c+d.z*s,d.y,d.z*c-d.x*s);return texture2D(t,vec2(atan(d.x,d.z)/(2.*PI)+.5,.5-asin(clamp(d.y,-1.,1.))/PI)).rgb;}
void main(){vec3 x=look(a,fa);gl_FragColor=vec4(mixv>0.?mix(x,look(b,fb),mixv):x,1.);}`;
const rad = Math.PI / 180, EYE = 1.6;
let live = null;

/** What the viewer needs to know about a villa: number, or a shared place: key in project.json `places`. */
function subject(id) {
  const T = store.project.tour, place = store.project.places[id];
  if (place?.tour) return { ...place.tour, name: place.name, back: store.from || "#/", backText: "Back to the masterplan", file: (k) => `${id}-${k}`, point: sitePoint(id), draw: (extra) => sitePlan(id, extra), note: `<b>${esc(place.name)}</b><span>${esc(place.text)}</span>` };
  const u = store.units.get(id); if (!u) return null;
  return { ...T, name: `Residence ${id}`, back: `#/residence/${id}`, backText: "Back to the residence", file: (k) => k, point: planPoint, draw: (extra) => plan("ground", { labels: false, extra }), note: type(u).floors[0].id === "ground" ? "" : esc(T.note) };
}

export function mount(el, id, room) {
  const T = subject(id); if (!T) { location.hash = typeof id === "number" ? "#/availability" : "#/"; return; }
  if (T.rooms[room]) T.start = room;   // opened from one room of the villa page
  const rooms = T.rooms, dots = Object.values(rooms).map((r) => { const [x, y] = T.point(...r.pos); return `<circle class="dot" cx="${x}" cy="${y}" r="5"/>`; }).join("");
  document.body.dataset.page = "tour"; document.title = `${T.name} tour | ${store.project.name}`; $("#bar").innerHTML = "";
  el.innerHTML = `<section class="tour" aria-label="360 degree tour: ${esc(T.name)}"><h1 class="sr">${esc(T.name)}: 360 degree tour</h1><canvas tabindex="0" role="application" aria-label="Drag or use the arrow keys to look around"></canvas><div class="spots"></div>
    <div class="veil"><span>Loading…</span></div><a class="ico close" href="${T.back}" aria-label="Close tour">${icon("close")}</a>
    <div class="tools"><button class="ico" data-t="in" aria-label="Zoom in">${icon("plus")}</button><button class="ico" data-t="out" aria-label="Zoom out">${icon("minus")}</button><button class="ico" data-t="share" aria-label="Share">${icon("share")}</button>${document.fullscreenEnabled ? `<button class="ico" data-t="full" aria-label="Full screen">${icon("full")}</button>` : ""}</div>
    <nav class="rooms" aria-label="Rooms">${Object.entries(rooms).map(([k, r]) => `<button data-room="${k}">${esc(r.name)}</button>`).join("")}</nav>
    <div class="map" aria-hidden="true">${T.draw(`<g class="you"><path/><circle r="9"/></g>${dots}`)}</div>
    ${T.note ? `<p class="tour-note">${T.note}</p>` : ""}</section>`;
  const root = $(".tour", el), cv = $("canvas", el), veil = $(".veil", el), spots = $(".spots", el), gl = cv.getContext("webgl", { antialias: false, powerPreference: "high-performance" });
  if (!gl) { veil.innerHTML = `<span>This browser can't show the 360° tour. <a href="${T.back}">${T.backText}</a></span>`; return; }
  const pr = gl.createProgram(); for (const [k, s] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]]) { const sh = gl.createShader(k); gl.shaderSource(sh, s); gl.compileShader(sh); gl.attachShader(pr, sh); }
  gl.linkProgram(pr); gl.useProgram(pr); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.bindAttribLocation(pr, 0, "p"); gl.vertexAttribPointer(gl.getAttribLocation(pr, "p"), 2, gl.FLOAT, false, 0, 0);
  const U = Object.fromEntries(["a", "b", "mixv", "yaw", "pitch", "fa", "fb", "asp"].map((n) => [n, gl.getUniformLocation(pr, n)])); gl.uniform1i(U.b, 1);
  const big = gl.getParameter(gl.MAX_TEXTURE_SIZE) >= 4096 && innerWidth * devicePixelRatio > 1100, tex = new Map();
  const load = (k) => {
    if (!tex.has(k)) tex.set(k, (async () => {
      const im = new Image(); im.src = `assets/panos/${T.file(k)}${big ? "" : "-sm"}.jpg`; await im.decode();
      const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, im);
      for (const [a, b] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, a, b); return t;
    })().catch((e) => { tex.delete(k); throw e; })); return tex.get(k);
  };
  const s = { room: null, yaw: rooms[T.start].yaw * rad, pitch: -.04, fov: 1, vy: 0, vp: 0, mix: 0, za: 1, zb: 1, raf: 0, dead: false, moving: false };
  const base = () => Math.tan((innerWidth < innerHeight ? 44 : 34) * rad), bind = (n, t) => { gl.activeTexture(gl.TEXTURE0 + n); gl.bindTexture(gl.TEXTURE_2D, t); };
  const target = (k) => { const [x, y] = rooms[s.room].pos, [a, b] = rooms[s.room].links[k], dx = a - x, dy = b - y; return { yaw: Math.atan2(-dx, -dy), pitch: Math.atan2(-EYE * .62, Math.hypot(dx, dy)) }; };
  function draw() {
    s.raf = 0; if (s.dead) return;
    const d = Math.min(devicePixelRatio, 2), w = Math.round(cv.clientWidth * d), h = Math.round(cv.clientHeight * d); if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; } gl.viewport(0, 0, w, h);
    if (Math.abs(s.vy) + Math.abs(s.vp) > 1e-5) { s.yaw += s.vy; s.pitch += s.vp; s.vy *= .93; s.vp *= .93; tick(); }
    s.pitch = Math.max(-1.35, Math.min(1.35, s.pitch)); const f = base() * s.fov, asp = w / h;
    gl.uniform1f(U.mixv, s.mix); gl.uniform1f(U.yaw, s.yaw); gl.uniform1f(U.pitch, s.pitch); gl.uniform1f(U.fa, f * s.za); gl.uniform1f(U.fb, f * s.zb); gl.uniform1f(U.asp, asp); gl.drawArrays(gl.TRIANGLES, 0, 3);
    for (const b of spots.children) {  // project each link back to the screen
      const t = target(b.dataset.room), y = t.yaw - s.yaw, X = Math.sin(y) * Math.cos(t.pitch), Y0 = Math.sin(t.pitch), Z0 = Math.cos(y) * Math.cos(t.pitch), c = Math.cos(s.pitch), n = Math.sin(s.pitch), Y = Y0 * c - Z0 * n, Z = Z0 * c + Y0 * n;
      const vis = Z > .12 && !s.moving; b.style.visibility = vis ? "" : "hidden"; if (vis) b.style.transform = `translate(${(X / Z / (f * asp) + 1) * cv.clientWidth / 2}px, ${(1 - Y / Z / f) * cv.clientHeight / 2}px)`;
    }
    const [px, py] = T.point(...rooms[s.room].pos), A = s.yaw + Math.PI / 2, q = .55; $(".you", root).setAttribute("transform", `translate(${px} ${py})`); $(".you path", root).setAttribute("d", `M0 0L${62 * Math.cos(A - q)} ${62 * Math.sin(A - q)}A62 62 0 0 1 ${62 * Math.cos(A + q)} ${62 * Math.sin(A + q)}Z`);
  }
  const tick = () => { if (!s.raf && !s.dead && s.room) s.raf = requestAnimationFrame(draw); };
  const settle = (k) => {
    s.room = k; spots.innerHTML = Object.keys(rooms[k].links).map((l) => `<button data-room="${l}" aria-label="Go to ${esc(rooms[l].name)}"><i></i><span><img src="assets/panos/${T.file(l)}-thumb.jpg" alt="" width="150" height="84">${esc(rooms[l].name)}</span></button>`).join("");
    $$(".rooms button", root).forEach((b) => b.toggleAttribute("aria-current", b.dataset.room === k)); $(`.rooms [data-room=${k}]`, root).scrollIntoView({ block: "nearest", inline: "center" }); tick(); Object.keys(rooms[k].links).forEach((l) => load(l).catch(() => {}));
  };
  async function enter(k) {
    if (s.moving) { s.next = k; return; } if (k === s.room) return; const slow = setTimeout(() => veil.classList.add("on"), s.room ? 250 : 0); s.moving = true; let t;
    try { t = await load(k); } catch { clearTimeout(slow); s.moving = false; s.next = null; if (s.dead) return; if (s.room) { veil.classList.remove("on"); return; } veil.innerHTML = `<span>The tour images didn't load. <button class="link" data-retry>Try again</button></span>`; return; }
    clearTimeout(slow); if (s.dead) return; veil.classList.remove("on");
    if (s.room && !calm.matches) {
      bind(1, t); const t0 = performance.now(); await new Promise((done) => { const run = (n) => { const q = Math.min(1, (n - t0) / 750), e = q < .5 ? 2 * q * q : 1 - 2 * (1 - q) * (1 - q); s.mix = e; s.za = 1 - .38 * e; s.zb = 1.18 - .18 * e; tick(); q < 1 && !s.dead ? requestAnimationFrame(run) : done(); }; requestAnimationFrame(run); });
    }
    if (s.dead) return; bind(0, t); s.mix = 0; s.za = s.zb = 1; s.moving = false; settle(k); const n = s.next; s.next = null; if (n) enter(n);  // a room chosen while this one was loading
  }
  const zoom = (k) => { s.fov = Math.max(.45, Math.min(1.35, s.fov * k)); tick(); };
  root.addEventListener("click", (e) => { const r = e.target.closest("[data-room]"), t = e.target.closest("[data-t]")?.dataset.t; if (r) enter(r.dataset.room); if (e.target.closest("[data-retry]")) { veil.innerHTML = "<span>Loading…</span>"; enter(T.start); } if (t === "in") zoom(.85); if (t === "out") zoom(1.18); if (t === "share") share(); if (t === "full") fullscreen(); });
  const pts = new Map(); let pinch = 0;
  cv.addEventListener("pointerdown", (e) => { cv.setPointerCapture(e.pointerId); pts.set(e.pointerId, [e.clientX, e.clientY]); s.vy = s.vp = 0; root.classList.add("held"); });
  cv.addEventListener("pointermove", (e) => {
    const o = pts.get(e.pointerId); if (!o) return; const k = 2 * base() * s.fov / cv.clientHeight, dx = e.clientX - o[0], dy = e.clientY - o[1]; pts.set(e.pointerId, [e.clientX, e.clientY]);
    if (pts.size === 2) { const [a, b] = [...pts.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) zoom(pinch / d); pinch = d; return; }
    s.vy = -dx * k; s.vp = dy * k; s.yaw += s.vy; s.pitch += s.vp; const vy = s.vy, vp = s.vp; s.vy = s.vp = 0; s.fling = [vy, vp, performance.now()]; tick();
  });
  const up = (e) => { pts.delete(e.pointerId); pinch = 0; root.classList.remove("held"); if (s.fling && performance.now() - s.fling[2] < 60 && !calm.matches) { [s.vy, s.vp] = s.fling; } s.fling = null; tick(); };
  cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up); cv.addEventListener("wheel", (e) => { e.preventDefault(); zoom(e.deltaY > 0 ? 1.07 : .935); }, { passive: false });
  const key = (e) => { const m = { ArrowLeft: [-.09, 0], ArrowRight: [.09, 0], ArrowUp: [0, .07], ArrowDown: [0, -.07] }[e.key]; if (m && !e.target.closest(".rooms")) { e.preventDefault(); s.yaw += m[0]; s.pitch += m[1]; tick(); } if (e.key === "+" || e.key === "=") zoom(.9); if (e.key === "-") zoom(1.1); if (e.key === "Escape" && !document.fullscreenElement) location.hash = T.back; };
  addEventListener("keydown", key); addEventListener("resize", tick); veil.classList.add("on"); enter(T.start);
  live = () => { s.dead = true; cancelAnimationFrame(s.raf); removeEventListener("keydown", key); removeEventListener("resize", tick); gl.getExtension("WEBGL_lose_context")?.loseContext(); };
}
export function unmount() { live?.(); live = null; }
