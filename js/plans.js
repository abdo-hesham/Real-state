// Floor plans drawn from the same measurements as render/villa.py (metres, sea at the bottom).
const S = 20, X = (x) => +(x * S).toFixed(1), Y = (y) => +((10.3 - y) * S).toFixed(1);
const wall = (...r) => r.map(([a, b, c, d]) => `<path class="w" d="M${X(a)} ${Y(b)}H${X(c)}V${Y(d)}H${X(a)}Z"/>`).join("");
const rect = (cls, a, b, c, d, r = 0) => `<rect class="${cls}" x="${X(Math.min(a, c))}" y="${Y(Math.max(b, d))}" width="${X(Math.abs(c - a))}" height="${X(Math.abs(d - b))}" rx="${r}"/>`;
const round = (cls, x, y, r) => `<circle class="${cls}" cx="${X(x)}" cy="${Y(y)}" r="${X(r)}"/>`;
const text = (x, y, t) => `<text x="${X(x)}" y="${Y(y)}">${t}</text>`;
const bed = (x, y, w = 2, l = 2.1) => rect("f", x - w / 2, y - l, x + w / 2, y, 4) + rect("p", x - w / 2 + .12, y - .5, x - .08, y - .08, 3) + rect("p", x + .08, y - .5, x + w / 2 - .12, y - .08, 3) + rect("f", x - w / 2 - .75, y - .5, x - w / 2 - .15, y, 2) + rect("f", x + w / 2 + .15, y - .5, x + w / 2 + .75, y, 2);
const chair = (x, y, s = .5) => rect("p", x - s / 2, y - s / 2, x + s / 2, y + s / 2, 3);
const bath = (x, y) => rect("f", x, y, x + 1.8, y + .55, 2) + round("p", x + .5, y + .28, .17) + round("p", x + 1.3, y + .28, .17);

const outdoors = (w = 0) => rect("deck", -1.6, -11.2, 19.6 + w, 0) + rect("pool", 6.4, -10.9, 15.6, -4.9) + rect("cover", -1.2, -4, 19.2 + w, 0)
  + [[17, -6.4], [18.3, -6.4], [3, -7], [4.6, -7]].map(([x, y]) => rect("p", x - .36, y - 1, x + .36, y + 1, 3)).join("") + rect("f", 2.1, -2.6, 4.3, -1.6, 2) + chair(8.4, -1.7, .8) + chair(10.1, -1.6, .8)
  + text(11, -7.6, "Pool") + text(13.6, -2.2, "Covered terrace");
const shell = (w = 0) => rect("in", 0, 0, 18 + w, 10) + wall([-.3, 10.3, 18.3 + w, 10], [-.3, 10.3, 0, 4.5], [-.3, .9, 0, 0], [6.2, 10, 6.44, 6.3], [6.2, 5.2, 6.44, 0], [0, 5.4, 4.7, 5.2], [5.7, 5.4, 6.2, 5.2])
  + `<path class="g" d="M${X(-.15)} ${Y(4.5)}V${Y(.9)}M0 ${Y(.03)}H${X(1.55)}M${X(4.7)} ${Y(.03)}H${X(8)}M${X(16.4)} ${Y(.03)}H${X(18)}"/>`;
const primary = bed(2.7, 5.05) + wall([2.9, 10, 3.05, 6.8]) + bath(.4, 9.35) + rect("f", .3, 5.7, 2.4, 7, 4) + rect("f", 3.3, 9.4, 6, 9.95, 2) + text(3.1, 1.5, "Primary bedroom") + text(1.45, 8, "Bath") + text(4.45, 8.2, "Dressing");
const great = `<path class="f" d="M${X(7.1)} ${Y(6)}H${X(11.5)}V${Y(4.95)}H${X(8.2)}V${Y(2.7)}H${X(7.1)}Z"/>` + round("p", 9.75, 3.75, .7) + round("p", 10.75, 3.15, .42) + chair(12.2, 3, .75) + chair(11.4, 1.55, .75)
  + rect("f", 15.12, 1.55, 16.28, 4.45, 3) + [2.05, 3, 3.95].map((y) => chair(14.8, y) + chair(16.6, y)).join("") + rect("f", 14.02, 6.55, 17.38, 7.8, 2) + [14.7, 15.7, 16.7].map((x) => round("p", x, 6.2, .19)).join("") + rect("f", 13.5, 9.35, 18, 10, 1)
  + text(9.9, 7.1, "Great room") + text(15.7, 8.35, "Kitchen") + text(15.7, .75, "Dining");
const steps = (x0, x1, y0, y1, n) => `<path class="g" d="${Array.from({ length: n + 1 }, (_, i) => `M${X(x0 + (x1 - x0) * i / n)} ${Y(y0)}V${Y(y1)}`).join("")}M${X(x0)} ${Y(y0)}H${X(x1)}M${X(x0)} ${Y(y1)}H${X(x1)}"/>`;

const PLANS = {
  ground: () => outdoors() + shell() + wall([18, 10, 18.3, 5], [18, 1, 18.3, 0]) + `<path class="g" d="M${X(18.15)} ${Y(5)}V${Y(1)}"/>` + primary + great + steps(6.75, 11, 8.42, 9.75, 15),
  single: () => outdoors(4.6) + shell(4.6) + wall([18, 10, 18.24, 6.4], [18, 5.4, 18.24, 0], [18.24, 5.4, 19.2, 5.2], [20.2, 5.4, 22.6, 5.2], [22.6, 10, 22.9, 0]) + primary + great + bed(20.5, 5.1, 1.8) + bath(20.5, 9.35) + rect("f", 21.4, 6, 22.5, 8, 4) + rect("f", 18.4, 9.35, 20.2, 9.95, 2) + text(20.4, 1.6, "Bedroom 2") + text(19.8, 7.6, "Bath"),
  upper: () => rect("cover", -1.2, -4, 19.2, 10.4) + rect("deck", 1.4, -2.2, 16.6, 0) + rect("in", 1.4, 0, 16.6, 10) + wall([1.1, 10.3, 16.9, 10], [1.1, 10, 1.4, 0], [16.6, 10, 16.9, 0], [7.4, 7.6, 7.6, 0], [10.4, 7.6, 10.6, 0], [1.4, 5.5, 5.6, 5.3], [6.6, 5.5, 7.4, 5.3], [10.6, 5.5, 11.4, 5.3], [12.4, 5.5, 16.6, 5.3])
    + `<path class="g" d="M${X(1.4)} ${Y(.03)}H${X(16.6)}"/>` + bed(4.4, 5.2) + bed(13.6, 5.2) + bath(1.7, 9.35) + bath(14.4, 9.35) + rect("f", 1.7, 5.8, 2.8, 7.6, 4) + rect("f", 15.2, 5.8, 16.3, 7.6, 4) + steps(6.75, 11, 8.42, 9.75, 15) + chair(9, 1.6, .75) + rect("f", 8, 4, 10, 4.5, 2)
    + text(4.4, 1.5, "Bedroom 2") + text(13.6, 1.5, "Bedroom 3") + text(4.6, 7.4, "Bath") + text(13, 7.4, "Bath") + text(9, 3, "Study") + text(9, -1.3, "Balcony"),
};
export function plan(id, { labels = true, extra = "", title = "Floor plan" } = {}) {
  const wide = id === "single" ? 5 : 0, h = id === "upper" ? 300 : 440;
  return `<svg class="plan${labels ? "" : " bare"}" viewBox="-40 -12 ${440 + wide * S} ${h}" role="img" aria-label="${title}">${PLANS[id]()}${extra}</svg>`;
}
// A clickable area on the plan. Box in metres: west, south, east, north.
export const planSpot = (key, [a, b, c, d]) => `<rect class="spot" data-shot="${key}" x="${X(a)}" y="${Y(d)}" width="${X(c - a)}" height="${X(d - b)}" rx="4"/>`;
export const planPoint = (x, y) => [X(x), Y(y)];

// Small site plans for the shared places, same measurements as render/places.py. Box: west, north edge, width, depth in metres.
const SITES = {
  club: { box: [-35, 19, 58, 62], draw: ({ o, ring }) => o("deck", -6, -21, 28.3, 21) + o("pool", -15.5, -25, 10, 7) + o("pool", 9, -28, 6.6, 5) + o("in", 0, 0, 17.4) + ring("g", 9, 162, 234) + ring("g", 13.5, 18, 146) + o("deck", 0, 0, 5.8) },
  suites: { box: [-5, 10, 18.5, 20.5], draw: ({ r }) => r("deck", -5, -9.3, 13.5, 0) + r("pool", -5, -8.2, 13.5, -5.2) + r("in", 0, 0, 8.4, 9) + r("w", -.3, -2.9, 0, 9) + r("w", 8.4, -2.9, 8.7, 9) + r("w", 0, 8.8, 8.4, 9.1) + r("w", 1.7, 5, 6.7, 5.25) + r("f", 3.1, 2.7, 5.3, 4.85) + r("f", 7, 1.1, 8, 3.3) + r("p", 6.1, -2.3, 8.1, -.8) + r("p", .9, -4.3, 1.7, -2.3) + r("p", 2.1, -4.3, 2.9, -2.3) },
  arrival: { box: [-25, 32, 50, 46], draw: ({ o, r }) => r("cover", -25, 11, 25, 32) + r("deck", -24, -12.6, 24, 11) + r("in", -22, -10, 22, 10) + o("pool", 0, -1, 4.3) + o("deck", 0, -1, 1.6) + r("w", -8, 6.3, 8, 6.9) + r("f", -3.5, 3.9, 3.5, 4.8) + r("f", 11.6, -2.9, 14.8, .5) + r("f", -14.8, -2.9, -11.6, .5) + o("deck", 0, 23.5, 5.2) },
  hotel: { box: [-24, 15, 48, 40], draw: ({ r }) => r("deck", -24, -24.4, 24, 0) + r("pool", -24, -17.2, 24, -10.2) + r("cover", -24, -3.2, 24, 14) + r("in", -15, 0, 15, 13.7) + r("w", -15.3, 0, -15, 14) + r("w", 15, 0, 15.3, 14) + r("w", -15.3, 13.7, 15.3, 14) + r("f", -3.7, 10.8, 3.7, 11.7) + r("f", -8.6, 2.4, -3.6, 6.4) + r("f", 4.6, 2.4, 9.6, 6.4) },
};
const siteScale = (k) => 440 / Math.max(SITES[k].box[2], SITES[k].box[3]);
export const sitePoint = (k) => { const s = SITES[k] && siteScale(k); return (x, y) => s ? [+((x - SITES[k].box[0]) * s).toFixed(1), +((SITES[k].box[1] - y) * s).toFixed(1)] : [0, 0]; };
export function sitePlan(k, extra = "") {
  if (!SITES[k]) return "";
  const { box, draw } = SITES[k], s = siteScale(k), P = sitePoint(k), w = box[2] * s, h = box[3] * s;
  const o = (c, x, y, a, b = a) => { const [u, v] = P(x, y); return `<ellipse class="${c}" cx="${u}" cy="${v}" rx="${a * s}" ry="${b * s}"/>`; };
  const r = (c, x0, y0, x1, y1) => { const [u, v] = P(x0, y1); return `<rect class="${c}" x="${u}" y="${v}" width="${(x1 - x0) * s}" height="${(y1 - y0) * s}"/>`; };
  const ring = (c, q, a, b) => { const e = (d) => P(q * Math.cos(d * Math.PI / 180), q * Math.sin(d * Math.PI / 180)).join(" "); return `<path class="${c}" stroke-width="7" d="M${e(b)}A${q * s} ${q * s} 0 ${b - a > 180 ? 1 : 0} 1 ${e(a)}"/>`; };
  return `<svg class="plan bare" viewBox="0 0 ${w.toFixed(0)} ${h.toFixed(0)}" role="img" aria-label="Site plan">${draw({ o, r, ring })}${extra}</svg>`;
}
