# Stand-in 360 views of the shared places: beach club, beach suites, arrival pavilion, hotel. Needs `python library.py` once first. Headless:
#   blender -b --factory-startup -P places.py -- pano <view[,view]> <out dir> [width] [samples]     (views of one place per run)
# Local metres, sea to the south (-y), floors at z = 0. Materials, furniture and plants come from villa.py, so the places match the villas.
import bpy, sys, os, ast, math, random, re
import numpy as np
from mathutils import Vector, Matrix
from mathutils.geometry import tessellate_polygon
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import kit
from kit import node, mixc, ramp, noise, vec, tex
argv = sys.argv[sys.argv.index("--") + 1:]
NAMES, OUT = argv[1].split(","), argv[2]
WIDTH = int(argv[3]) if len(argv) > 3 else 1600
SPP = int(argv[4]) if len(argv) > 4 else 32
random.seed(5); rng = np.random.default_rng(5)
PLACE = NAMES[0].split("-")[0]; PI = math.pi

VIEWS = {  # x, y, exposure. Same numbers as "tours" in data/project.json.
    "club-deck": (-2.6, -22.4, .0), "club-bar": (-3.4, -10.2, .75), "suites-room": (4.0, 1.2, 1.05), "suites-terrace": (4.9, -2.5, .15),
    "arrival-lobby": (6.4, .6, .55), "arrival-court": (6.4, 14.6, .1), "hotel-lobby": (.7, 3.4, .95), "hotel-pool": (-1.0, -7.4, .1)}
SUNSET = PLACE == "club"; D = .5 if SUNSET else 0; W = (1, .74, .48) if SUNSET else (1, .82, .62)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene; col = scene.collection

# ------------------------------------------------------------ borrowed from villa.py and masterplan.py
def borrow(file, keep):
    src = ast.parse(open(os.path.join(HERE, file), encoding="utf8").read()); exec(compile(ast.Module([n for n in src.body if keep(n)], []), file, "exec"), globals())
SETS = {"ART", "P_", "X", "MAT", "PROPS", "CH", "PM", "PALMS", "TREES"}
borrow("masterplan.py", lambda n: isinstance(n, ast.FunctionDef) and n.name in ("sea_mat", "_hash", "vnoise", "fbm", "sstep"))
def wanted(n):
    if isinstance(n, (ast.FunctionDef, ast.ClassDef)): return n.name not in ("ground", "wally", "slab", "pendant")
    return isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in SETS or isinstance(t, ast.Tuple) and t.elts[0].id == "LIN" for t in n.targets)
borrow("villa.py", wanted)
SHR = kit.load("searsia_lucida", "searsia_lucida_a_LOD1", "searsia_lucida_c_LOD1", "searsia_lucida_d_LOD1", "searsia_lucida_e_LOD1"); DID = kit.load("didelta_spinosa", "didelta_spinosa_medium_LOD1", "didelta_spinosa_small_LOD1"); FLO = kit.load("periwinkle_plant", "periwinkle_plant_01_LOD1", "periwinkle_plant_02_LOD1"); RK = kit.load("namaqualand_boulder_02", "namaqualand_boulder_02_LOD2")
BO = SHR[1].copy(); BO.data = SHR[1].data.copy(); BO.name = "bougainvillea"
for o_ in DID: kit.regrade(o_, .5, .62, .55)
for o_ in TREES + SHR: kit.regrade(o_, .505 if o_ in TREES else .52, .95 if o_ in TREES else .80, .95 if o_ in TREES else .68)
for i, m in enumerate(BO.data.materials):
    if m and "leaves" in m.name: BO.data.materials[i] = kit.leaf_mat("bracts", (.42, .030, .13), (.55, .07, .22), .4)
glib = bpy.data.collections.new("glib"); R2 = np.random.default_rng(11)
X.update(decking=kit.boards(P_("decking", "teak_veneer", 1.4, "world", .72, .84, (1, .88, .72), .3, .003, (.55, .95), .16), 2.6, .14, .006, .20), slat=P_("slat", "oak_veneer_01", 1.5, "world", .62, 1.15, None, .15, .002, (.45, .8), .06), paver=P_("paver", "concrete_pavers_02", 1.9, "world", .35, 1.25, (1, .97, .92), .6, .01, (.6, 1), .14),
    rattan=plain("rattan", (.42, .27, .14), .7), brass=plain("brass", (.62, .45, .27), .3, Metallic=1.0), paint=plain("paint", (.80, .79, .75), .25, Coat_Weight=.6), rubber=plain("rubber", (.025, .025, .027), .8), tan=plain("tan", (.36, .22, .13), .5), dark=plain("dark", (.05, .055, .06), .5),
    amber=plain("amber", (.42, .17, .04), .06, Coat_Weight=1.0), green=plain("green", (.05, .13, .07), .06, Coat_Weight=1.0), clear=plain("clear", (.62, .70, .70), .05, Coat_Weight=1.0), wool=kit.cloth("wool", BOU, .35, (.86, .78, .66), .4, .8, 0, 1, .02), towel=kit.cloth("towel", BOU, .12, (1, .99, .96), 0, 1.05, 0, .6, .006))

# ------------------------------------------------------------ more geometry
def raw(v, f, mat, smooth=False, name="r"):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in v], [], f); me.polygons.foreach_set("use_smooth", [smooth] * len(f)); return add(me, mat)
def strip(A, B, mat, smooth=True, closed=False):
    """Quads between two point rows of equal length."""
    n = len(A); return raw(list(A) + list(B), [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n if closed else n - 1)], mat, smooth)
def arc(cx, cy, r0, r1, z0, z1, a0, a1, mat, flute=None, faces="tbio"):
    """Ring sector. `flute` = (depth, count) makes a fluted outer face."""
    full = abs(a1 - a0) > 6.28; n = max(8, int(abs(a1 - a0) / math.radians(1.5))) if not flute else flute[1] * 8; A = np.linspace(a0, a1, n + 1)
    q = r1 + flute[0] * np.abs(np.sin((A - a0) / (a1 - a0) * PI * flute[1])) if flute else np.full(n + 1, r1); P = lambda r, z: [(cx + k * math.cos(a), cy + k * math.sin(a), z) for k, a in zip(np.broadcast_to(r, n + 1), A)]
    if "o" in faces: strip(P(q, z0), P(q, z1), mat)
    if "i" in faces and r0: strip(P(r0, z1), P(r0, z0), mat)
    if "t" in faces: strip(P(q, z1), P(r0, z1), mat, False)
    if "b" in faces: strip(P(r0, z0), P(q, z0), mat, False)
    if not full: [raw([P(r0, z0)[i], P(q, z0)[i], P(q, z1)[i], P(r0, z1)[i]], [(0, 1, 2, 3)], mat) for i in (0, -1)]
def oval(cx, cy, rx, ry=None, n=120, a0=0): return [(cx + rx * math.cos(a), cy + (ry or rx) * math.sin(a)) for a in np.linspace(0, 2 * PI, n, endpoint=False) + a0]
def rect(x0, y0, x1, y1): return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
def plate(outer, holes, z, mat, down=False):
    """Flat polygon with holes."""
    L = [[Vector((x, y, 0)) for x, y in p] for p in [outer] + holes]; v = [(*p, z) for r in [outer] + holes for p in r]; f = []
    for t in tessellate_polygon(L):
        a, b, c = (v[i] for i in t); s = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(s) > 1e-9: f.append(tuple(t) if (s > 0) != down else tuple(t)[::-1])
    return raw(v, f, mat)
def grow(p, d):
    """Outline moved outward by d (counter-clockwise points)."""
    n = len(p); out = []
    for i in range(n):
        a, b, c = np.array(p[i - 1]), np.array(p[i]), np.array(p[(i + 1) % n]); u = (b - a) / np.linalg.norm(b - a); w = (c - b) / np.linalg.norm(c - b); m = np.array([u[1] + w[1], -u[0] - w[0]]); m /= np.linalg.norm(m); out.append(tuple(b + m * d / max(.3, m @ np.array([u[1], -u[0]]))))
    return out
def skirt(p, z0, z1, mat, smooth=True): return strip([(*q, z0) for q in p], [(*q, z1) for q in p], mat, smooth, True)
def pool(p, zt=0, depth=1.35, cope=.32, smooth=True, mat="stone"):
    """Tiled basin, water 7 cm below the rim, stone coping. Leave a hole of the same outline in the deck."""
    skirt(p, zt - depth, zt, "pool", smooth); plate(p, [], zt - depth, "pool"); plate(p, [], zt - .075, "water"); o = grow(p, cope); i = grow(p, -.02)
    plate(o, [i], zt + .02, mat); skirt(o, zt - .02, zt + .02, mat, smooth); skirt(i, zt - .05, zt + .02, mat, smooth)
def at(x, y, r=0, z=0): M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(r, 4, "Z"); return lambda a, b, c: tuple(M @ Vector((a, b, c)))
def moved(fn, x=0, y=0, z=0, r=0):
    """Build at the origin, then move everything the call created."""
    old = set(col.objects); fn(); M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(r, 4, "Z")
    for o in set(col.objects) - old: o.matrix_basis = M @ o.matrix_basis
def wires(lines, mat, r=.006, closed=False):
    c = bpy.data.curves.new("w", "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = 1
    for p in lines:
        s = c.splines.new("POLY"); s.points.add(len(p) - 1); s.points.foreach_set("co", np.array([(*q, 1) for q in p], float).ravel()); s.use_cyclic_u = closed; s.use_smooth = True
    o = bpy.data.objects.new("w", c); col.objects.link(o); c.materials.append(X[mat]); return o
def lantern_big(x, y, z, r, h, top, e=30, mat="rattan"):
    """Woven pendant lamp: open basket of thin canes round a warm bulb."""
    q = np.linspace(0, 1, 15); pr = [(r * (.22 + .78 * math.sin(PI * (.10 + .78 * t)) ** .8), z + h * t) for t in q]; n = 44
    wires([[(x + k * math.cos(a), y + k * math.sin(a), s) for k, s in pr] for a in np.linspace(0, 2 * PI, n, endpoint=False)], mat, .0045 + r * .004); wires([[(x + k * math.cos(a), y + k * math.sin(a), s) for a in np.linspace(0, 2 * PI, 40, endpoint=False)] for k, s in pr], mat, .004 + r * .005, True)
    lathe((x, y, z + h * .45), [(.01, 0), (.05, .03), (.06, .08), (.02, .15)], "lamp", 20); cyl((x, y, z + h), .005, max(.02, top - z - h), "bronze", 8); cyl((x, y, top - .02), .06, .02, "bronze", 24); light("POINT", (x, y, z + h * .5), e * (1 + D), size=.07)
def lantern(x, y, z=0, h=None):
    h = h or .32 + .16 * random.random(); [cb((x + a, y + b, z + h / 2), (.014, .014, h), "bronze", 0) for a in (-.09, .09) for b in (-.09, .09)]; cb((x, y, z + h), (.21, .21, .02), "bronze", 0); cb((x, y, z + .01), (.21, .21, .02), "bronze", 0); cyl((x, y, z + .02), .035, .13, "candle", 12)
def drapes(x0, y0, x1, y1, z0, z1, mat="curtain", amp=.05, freq=44):
    L_ = math.hypot(x1 - x0, y1 - y0); n = max(24, int(L_ * 70)); ux, uy = (x1 - x0) / L_, (y1 - y0) / L_; w = [amp * math.sin(i * L_ / n * freq) + amp * .3 * math.sin(i * .9) for i in range(n + 1)]
    strip(*[[(x0 + ux * L_ * i / n - uy * w[i], y0 + uy * L_ * i / n + ux * w[i], z) for i in range(n + 1)] for z in (z0, z1)], mat)
def sofa(x, y, r=0, w=2.5, mat="sofa", pil=("cush", "cush2", "cush3"), base="walnut"):   # faces its own -y
    P = at(x, y, r); n = max(1, round((w - .4) / 1.0)); iw = (w - .44) / n; cb(P(0, 0, .22), (w, 1.0, .24), mat, .06, r); cb(P(0, 0, .05), (w - .22, .8, .1), base, .01, r)
    for i in range(n): a = -w / 2 + .22 + iw * (i + .5); cushion(P(a, -.08, .43), (iw - .01, .84, .22), mat, r); cushion(P(a, .34, .69), (iw - .02, .27, .48), mat, (-.15, 0, r))
    for s_ in (-1, 1): cb(P(s_ * (w / 2 - .11), 0, .40), (.21, .98, .40), mat, .07, r)
    for i, m in enumerate(pil): a = (-w / 2 + .5, w / 2 - .5, -w / 2 + .92, w / 2 - .95)[i % 4]; cushion(P(a, .14, .75), (.48, .16, .46), m, (-.34, 0, r + (.16, -.2, -.1, .12)[i % 4]), .02)
def tub_chair(x, y, r, mat="cush2"):   # low round lounge chair, faces its own -y
    P = at(x, y, r); n = 33; A = np.linspace(math.radians(-22), math.radians(202), n); v = []
    for a in A: top = .58 + .16 * math.sin(max(0, min(PI, a))); v += [(rd * math.cos(a), rd * math.sin(a) * .98, z) for rd, z in ((.33, .20), (.42, .20), (.44, top), (.35, top))]
    f = [(i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j) for i in range(n - 1) for j in range(4)] + [(3, 2, 1, 0), tuple(range((n - 1) * 4, n * 4))]; o = raw(v, f, mat, True); o.location = (x, y, 0); o.rotation_euler = (0, 0, r); b = o.modifiers.new("b", "BEVEL"); b.width = .035; b.segments = 4; b.angle_limit = .6
    cb(P(0, 0, .25), (.66, .66, .10), mat, .04, r); cushion(P(0, -.03, .38), (.66, .68, .18), mat, r, .006); [cyl(P(a, c, 0), .018, .22, "walnut", 10) for a in (-.26, .26) for c in (-.24, .24)]
def side_table(x, y, r=.24, h=.46, mat="stone"): lathe((x, y, 0), [(r * .6, 0), (r * .5, h * .3), (r * .62, h * .8), (r, h - .03), (r, h)], mat, 48)
def dine(x, y, n=4, r=.52, set_=True, base="bronze", top="stone"):
    lathe((x, y, 0), [(.27, 0), (.27, .02), (.045, .05), (.035, .68), (.12, .71), (r, .715), (r, .745)], base, 48); cyl((x, y, .745), r, .02, top, 64)
    for i in range(n):
        a = 2 * PI * i / n + .5; chair(x + (r + .20) * math.cos(a), y + (r + .20) * math.sin(a), a + PI / 2 - PI)
        if set_: c, s_ = math.cos(a), math.sin(a); lathe((x + c * r * .60, y + s_ * r * .60, .766), [(.09, 0), (.12, .006), (.13, .016), (.126, .018), (.09, .010)], "ceramic", 32); lathe((x + c * r * .5 - s_ * .2, y + s_ * r * .5 + c * .2, .766), [(.030, 0), (.004, .006), (.004, .08), (.034, .11), (.036, .16), (.030, .21)], "glass", 20)
    prop("ceramic_vase_04", "ceramic_vase_04", (x, y, .766), 0, .8); prop("searsia_lucida", "searsia_lucida_f_LOD0", (x, y, .90), random.random() * 6, .5)
def stool(x, y, r=0):
    P = at(x, y, r); cyl(P(0, 0, .70), .19, .025, "walnut", 32); lathe(P(0, 0, .725), [(.17, 0), (.195, .015), (.195, .05), (.16, .07)], "tan", 32); [wires([[P(a * .75, b * .75, .70), P(a * 1.15, b * 1.15, 0)]], "bronze", .010) for a in (-.17, .17) for b in (-.17, .17)]; wires([[P(.19 * math.cos(t), .19 * math.sin(t), .26) for t in np.linspace(0, 2 * PI, 24, endpoint=False)]], "bronze", .008, True); wires([[P(.20 * math.cos(t), .20 * math.sin(t), .95 + .03 * math.sin(t)) for t in np.linspace(.35, PI - .35, 16)]], "walnut", .018); [wires([[P(.17 * math.cos(t), .17 * math.sin(t), .74), P(.20 * math.cos(t), .20 * math.sin(t), .95)]], "bronze", .008) for t in (.6, PI - .6)]
def bottle(x, y, z, mat, h=.30): k = .036 + .008 * random.random(); lathe((x, y, z), [(k, 0), (k, h * .58), (k * .75, h * .68), (.013, h * .76), (.013, h * .97), (.016, h * .97), (.016, h)], mat, 18)
def planter(x, y, r=.5, h=.6, mat="pot", what=None, sc=1.0, z=0):
    lathe((x, y, z), [(r * .72, 0), (r * .94, h * .3), (r, h * .75), (r * .97, h), (r * .86, h), (r * .84, h * .86)], mat, 56); cyl((x, y, z + h * .8), r * .84, .02, "soil", 32)
    if what == "ficus": k = random.choice("acd"); [prop("pachira_aquatica_01", f"pachira_aquatica_01_{q}_{k}", (x, y, z + h * .8), random.random() * 6, sc) for q in ("bark", "leaves")]
    elif what: o = what.copy(); col.objects.link(o); o.location = (x, y, z + h * .8 - .03); o.rotation_euler = (0, 0, random.random() * 6); o.scale = (sc,) * 3
def grown(src, x, y, z=0, sc=1.0, r=None): o = src.copy(); col.objects.link(o); o.location = (x, y, z); o.rotation_euler = (0, 0, random.random() * 6 if r is None else r); o.scale = (sc,) * 3; return o
def bed_of(poly_xy, z, st=.55, big=.35):
    """Fill a planting bed: shrubs, flowers, a few bougainvillea."""
    P = np.array(poly_xy); x0, y0 = P.min(0); x1, y1 = P.max(0); n = len(P)
    for x in np.arange(x0, x1, st):
        for y in np.arange(y0, y1, st):
            q = np.array([x, y]) + rng.uniform(-.4, .4, 2) * st; e = np.roll(P, -1, 0) - P; d = q - P
            if (e[:, 0] * d[:, 1] - e[:, 1] * d[:, 0] < 0).any(): continue
            k = random.random(); grown(random.choice(FLO) if k < .45 else random.choice(DID) if k < .72 else BO if k > .93 else random.choice(SHR), *q, z, random.uniform(.55, 1.0) * (1 if k < .72 else big + .15))
def deckchairs(x, y, um=True): lounger(x - .55, y); lounger(x + .55, y); cyl((x, y + .1, 0), .17, .32, "stone", 32); cb((x - .55, y - .55, .38), (.42, .6, .05), "towel", .02); parasol(x, y + 1.15) if um else None
def mark(x, y, z, size, mat="brass", r=0, depth=.02):
    """The three Madaar waves as raised metal, facing its own -y."""
    d = re.findall(r'<path d="([^"]+)"', open(os.path.join(HERE, "..", "assets", "mark.svg"), encoding="utf8").read()); c = bpy.data.curves.new("mark", "CURVE"); c.dimensions = "2D"; c.fill_mode = "BOTH"; c.extrude = depth; c.bevel_depth = .003
    for p in d:
        n = [float(q) for q in re.findall(r"-?\d+\.\d+", re.sub(r"L([\d.]+) ([\d.]+)", r"C\1 \2 \1 \2 \1 \2", p))]; pt = [(n[i], n[i + 1]) for i in range(0, len(n), 2)]; k = [pt[0]] + [pt[i] for i in range(3, len(pt), 3)]; m = len(k) - 1; s = c.splines.new("BEZIER"); s.bezier_points.add(m - 1); s.use_cyclic_u = True; f = lambda q: ((q[0] / 97 - .5) * size, (.5 - q[1] / 65) * size * .67, 0)
        for i in range(m): b = s.bezier_points[i]; b.co = f(pt[3 * i]); b.handle_right = f(pt[3 * i + 1]); b.handle_left = f(pt[3 * i - 1] if i else pt[3 * m - 1])
    o = bpy.data.objects.new("mark", c); col.objects.link(o); o.location = (x, y, z); o.rotation_euler = (PI / 2, 0, r); c.materials.append(X[mat])
def facade(x0, x1, yf, dep, z0, floors, fh=3.3, bay=5.2, dx=0, dy=1.4):
    """Stepped terraces like the aerial views: slabs, fins, glass fronts, curtains, balustrades."""
    for k in range(floors):
        a0, a1, y, z = x0 + dx * k, x1 - dx * k, yf + dy * k, z0 + fh * k; n = max(1, round((a1 - a0) / bay)); w = (a1 - a0) / n; g = y + 2.5; h = fh - .3
        box(a0 - .15, y - .1, z - .3, a1 + .15, y + dep, z, "white", .012); box(a0, g + 4, z, a1, g + 4.15, z + h, "plaster"); box(a0, g - .015, z + .05, a1, g + .005, z + h, "glass"); box(a0, y, z + .06, a1, y + .015, z + 1.02, "glass"); box(a0, y - .02, z + 1.02, a1, y + .035, z + 1.06, "bronze"); box(a0, g - .05, z + h - .08, a1, g + .05, z + h, "bronze"); box(a0, g - .05, z, a1, g + .05, z + .05, "bronze")
        for j in range(n + 1): u = a0 + w * j; box(u - .13, y + .06, z, u + .13, g + 4.1, z + h, "stonewall" if j % 4 == 2 else "white")
        for j in range(n):
            u = a0 + w * j; [box(u + w * q - .03, g - .05, z, u + w * q + .03, g + .05, z + h, "bronze") for q in (.27, .5, .73)]; s_ = random.uniform(.5, 1.3); drapes(u + .15, g + .2, u + .15 + s_, g + .2, z + .02, z + h, amp=.04, freq=36); drapes(u + w - .15 - s_, g + .2, u + w - .15, g + .2, z + .02, z + h, amp=.04, freq=36)
            cb((u + w / 2, g + 2.6, z + .3), (1.9, 2.0, .55), "linen", .05); cb((u + w / 2, g + 3.9, z + .7), (2.6, .08, 1.3), "walnut", .01); cb((u + w * .3, y + 1.3, z + .24), (.8, .8, .42), "cush2", .06, random.uniform(-.3, .3)); cb((u + w * .3 + 1.5, y + 1.3, z + .24), (.8, .8, .42), "cush2", .06, random.uniform(-.3, .3)); cyl((u + w * .3 + .75, y + 1.2, z), .22, .42, "stone", 24)
            if D or random.random() < .5: cyl((u + w / 2, g + 1.8, z + h - .03), .16, .03, "lamp", 16)
    k = floors; box(x0 + dx * (k - 1) - .3, yf + dy * (k - 1) - .3, z0 + fh * k - .3, x1 - dx * (k - 1) + .3, yf + dy * (k - 1) + dep, z0 + fh * k + .1, "white", .012)
def mini(x, y, r, two):
    """A villa seen from far away: white slabs, dark glass, timber."""
    z = float(ground(x, y)) + .3; P = at(x, y, r, z); B = lambda a, b, c, d, e, f, m: cb(P((a + d) / 2, (b + e) / 2, (c + f) / 2), (d - a, e - b, f - c), m, 0, r)
    B(-10, -9, -4, 10, 7, 0, "white"); B(-9, 0, 0, 9, 7, 3.3, "plaster"); B(-7.6, -.1, .1, 5.6, 0, 2.9, "dark"); [B(q, -.2, 0, q + .3, .1, 3.3, "oak") for q in (-8.6, -3.9, 5.8)]; B(-9.8, -4, 3.3, 9.8, 7.4, 3.7, "white"); [B(q, -3.8, 0, q + .25, -3.55, 3.3, "white") for q in (-4, 1, 6)]; B(-4, -8.6, .01, 7, -4.8, .04, "poolfar")
    if two: B(-6, .8, 3.7, 4, 6.8, 6.7, "white"); B(-5.4, .7, 3.9, 3.4, .82, 6.3, "dark"); B(-6.6, -1.2, 6.7, 4.6, 7, 7.0, "white")
X["poolfar"] = plain("poolfar", (.10, .42, .47), .06)
def buggy(x, y, r):   # six-seat electric buggy, nose along its own -y
    P = at(x, y, r); H_ = lambda p, m, b=0: hexa(p, m, b, 0, (x, y, 0), r); q = lambda x0, y0, z0, x1, y1, z1, m, b=.02: H_([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], m, b)
    q(-.62, -1.35, .24, .62, 1.75, .34, "dark"); H_([(-.60, -1.78, .30), (.60, -1.78, .30), (.64, -.92, .30), (-.64, -.92, .30), (-.52, -1.70, .66), (.52, -1.70, .66), (.60, -.92, .98), (-.60, -.92, .98)], "paint", .07); q(-.64, 1.05, .32, .64, 1.82, .74, "paint", .07); [q(sx * .64 - .03, -.75, .30, sx * .64 + .03, 1.2, .46, "paint", .02) for sx in (-1, 1)]
    q(-.60, -1.84, .26, .60, -1.74, .36, "rubber", .03)
    for yb in (-.22, .62, 1.40): q(-.56, yb - .24, .34, .56, yb + .22, .58, "paint", .03); cb(P(0, yb, .64), (1.14, .50, .13), "tan", .05, r); cb(P(0, yb + .27, .92), (1.12, .10, .46), "tan", .045, (-.14, 0, r)) if False else hexa([(-.56, yb + .20, .68), (.56, yb + .20, .68), (.56, yb + .30, .68), (-.56, yb + .30, .68), (-.55, yb + .28, 1.12), (.55, yb + .28, 1.12), (.55, yb + .36, 1.12), (-.55, yb + .36, 1.12)], "tan", .035, 0, (x, y, 0), r)
    for sx in (-.57, .57): wires([[P(sx, -1.02, .92), P(sx * .97, -.72, 1.94)], [P(sx, 1.72, .72), P(sx * .97, 1.62, 1.94)], [P(sx, .34, .4), P(sx * .97, .34, 1.94)]], "bronze", .020)
    H_([(-.55, -1.01, 1.0), (.55, -1.01, 1.0), (.55, -1.0, 1.0), (-.55, -1.0, 1.0), (-.55, -.74, 1.88), (.55, -.74, 1.88), (.55, -.73, 1.88), (-.55, -.73, 1.88)], "glass"); q(-.68, -1.0, 1.94, .68, 1.86, 2.01, "paint", .03); wires([[P(-.28 + .15 * math.cos(t), -.62 + .06 * math.sin(t), .98 + .14 * math.sin(t)) for t in np.linspace(0, 2 * PI, 24, endpoint=False)]], "rubber", .013, True)
    for sx in (-1, 1):
        for yw in (-1.22, 1.22): w = lathe((0, 0, 0), [(.10, 0), (.21, 0), (.245, .03), (.245, .15), (.21, .18), (.10, .18)], "rubber", 40); w.matrix_basis = Matrix.Translation(P(sx * .60 - .09, yw, .245)) @ Matrix.Rotation(r, 4, "Z") @ Matrix.Rotation(PI / 2, 4, "Y"); w = lathe((0, 0, 0), [(.02, -.015), (.13, -.010), (.155, .012), (.155, .168), (.13, .190), (.02, .195)], "steel", 28); w.matrix_basis = Matrix.Translation(P(sx * .60 - .085, yw, .245)) @ Matrix.Rotation(r, 4, "Z") @ Matrix.Rotation(PI / 2, 4, "Y")
        cb(P(sx * .42, -1.735, .53), (.24, .07, .11), "clear", .03, r)
def suitcase(x, y, r, s=1.0, mat="tan"): P = at(x, y, r); cb(P(0, 0, .36 * s), (.44 * s, .25 * s, .60 * s), mat, .05, r); [cb(P(q * s, 0, .36 * s), (.012, .256 * s, .604 * s), "bronze", .004, r) for q in (-.12, .12)]; wires([[P(-.09 * s, .06, .66 * s), P(-.09 * s, .06, .98 * s), P(.09 * s, .06, .98 * s), P(.09 * s, .06, .66 * s)]], "bronze", .009); [cyl(P(a * s, b * s, 0), .03, .06, "rubber", 12) for a in (-.17, .17) for b in (-.08, .08)]
def spots(pts, z, e=30): [(cyl((x, y, z - .014), .045, .014, "lamp", 20), light("SPOT", (x, y, z - .05), e * (1 + D), size=.04, spot_size=1.8, spot_blend=.9)) for x, y in pts]

# ------------------------------------------------------------ land and sea
def land(sea, shore0, front, dig, lvl=-.5, back=20, step=0):
    """Beach at `shore0`, a planted slope up to y = `front`, then level ground. `dig`: rectangles kept clear under the building. `step`: drop just past the front edge."""
    global SEA, shore, ground
    SEA = sea; shore = lambda x: shore0 - 14 * np.exp(-((np.asarray(x, float) - 40) / 90.0) ** 2) + 9 * np.sin(np.asarray(x, float) / 60.0); full = max(20, front - shore0 - 30)
    def ground(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float); d = y - shore(x); s = np.clip((d - 34) / full, 0, 1); top = lvl - (sea + 2.6); off = np.clip((np.min([np.maximum(np.maximum(a - x, x - c), np.maximum(b - y, y - e)) for a, b, c, e in dig], 0) - 1.5) / 9, 0, 1)
        z = sea + 2.6 * np.clip(d / 34, -.5, 1) + top * s * s * (3 - 2 * s) + (1.3 * fbm(x / 13, y / 13, 4) * np.clip(d / 30, 0, 1) + .5 * fbm(x / 9, y / 9, 6)) * off + np.maximum(0, y - back) * .07 - step * off * np.clip((front + 8 - y) / 8, 0, 1) * np.clip((d - 34) / 20, 0, 1); return np.where(off <= 0, lvl, z)
    fine = lambda a, b, n: np.linspace(a, b, n); gx = np.unique(np.concatenate([fine(-620, -70, 70), fine(-70, 80, 230), fine(80, 640, 70)])); gy = np.unique(np.concatenate([fine(shore0 - 60, front - 45, max(40, int((front - shore0) / 2))), fine(front - 45, 45, 150), fine(45, 420, 40)])); U, V = np.meshgrid(gx, gy); Z = ground(U, V)
    for a, b, c, e in dig: Z[(U > a) & (U < c) & (V > b) & (V < e)] = -4.0
    n = len(gx); me = bpy.data.meshes.new("g"); me.from_pydata(np.stack([U, V, Z], -1).reshape(-1, 3).tolist(), [], [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(gy) - 1) for i in range(n - 1)]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); add(me, "sand")
    sx = np.unique(np.concatenate([-np.geomspace(300, 16000, 24), fine(-300, 340, 260), np.geomspace(340, 16000, 24)])); sy = np.unique(np.concatenate([-np.geomspace(240 - shore0, 16000, 30), fine(shore0 - 240, shore0 + 30, 170)])); U, V = np.meshgrid(sx, sy); n = len(sx); dd = (V - shore(U)).ravel(); wv = dd + 5 * fbm(U / 28, V / 28, 51).ravel()
    me = bpy.data.meshes.new("sea"); me.from_pydata(np.stack([U, V, 0 * U + SEA], -1).reshape(-1, 3).tolist(), [], [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(sy) - 1) for i in range(n - 1)])
    for nm, val in (("depth", np.clip(-dd / 260, 0, 1)), ("foam", np.clip(.95 * np.exp(-((wv + 1) / 1.2) ** 2) + .6 * np.exp(-((wv + 8) / 1.0) ** 2) + .25 * np.exp(-((wv + 21) / 1.4) ** 2), 0, 1))): me.attributes.new(nm, "FLOAT", "POINT").data.foreach_set("value", val.astype(np.float32))
    me.materials.append(sea_mat()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); add(me)
def clear_of(P, rects): P = np.asarray(P); k = np.ones(len(P), bool); [k.__iand__(~((P[:, 0] > a) & (P[:, 0] < c) & (P[:, 1] > b) & (P[:, 1] < e))) for a, b, c, e in rects]; return P[k]
def slope(rects, x0, x1, y0, y1, st=2.1, tree=8.0, palm=14.0, keep=.7, view=()):
    """Planting between the building and the beach, and round the back. `view`: rectangles without trees, to keep the sea in sight."""
    P = clear_of(area(x0, x1, y0, y1, st, keep), rects); put("low", SHR + DID[:1], P, .55, 1.2); put("boug", [BO], P[::15] + .4, .8, 1.4); put("rock", RK, P[4::53] + .5, .3, .8, .2, .1); high = list(rects) + list(view); put("tree", TREES, clear_of(area(x0, x1, y0, y1, tree, .7), high), .8, 1.35); put("palms", PALMS, clear_of(area(x0, x1, y0, y1, palm, .75), high), .85, 1.15, .03)
def beach(x0=-90, x1=120, rows=(13, 20)):
    hx = np.concatenate([np.arange(x0 + 3 * j, x1, 7.0) for j in range(len(rows))]); hy = np.concatenate([shore(np.arange(x0 + 3 * j, x1, 7.0)) + q for j, q in enumerate(rows)]); n = 10; A = np.linspace(0, 6.283, n, endpoint=False); um = bpy.data.meshes.new("um")
    um.from_pydata([(0, 0, 2.75)] + [(1.6 * math.cos(a), 1.6 * math.sin(a), 2.15) for a in A] + [(sx * .04, sy * .04, z) for z in (0, 2.6) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] + [(sx + a, b, .32) for sx in (-1, .35) for a, b in ((0, -1), (.65, -1), (.65, 1), (0, 1))], [], [(0, i + 1, (i + 1) % n + 1) for i in range(n)] + [(11, 12, 16, 15), (12, 13, 17, 16), (13, 14, 18, 17), (14, 11, 15, 18), (19, 20, 21, 22), (23, 24, 25, 26)]); um.materials.append(X["canvas"]); put("umbrella", [bpy.data.objects.new("um", um)], np.stack([hx, hy], -1), .95, 1.05, 0, 0)

# ------------------------------------------------------------ beach club: a round house open to a deck with two pools, at sunset
def club():
    land(-4.6, -84, -44, [(-35, -42.5, 23, 19)], -.6, 24); E = oval(-6, -21, 28.3, 21); P1, P2 = oval(-15.5, -25, 10, 7), oval(9, -28, 6.6, 5)
    plate(E, [P1, P2], 0, "decking"); skirt(E, -3.4, 0, "stonewall"); pool(P1); pool(P2, depth=1.1); arc(-6, -21, 0, 28.2, -.1, -.02, 0, .001, "white") if False else None
    [box(-4.5 - i * .15, -42.6 - i * .42, -3, 1.5 + i * .15, -41.4 - i * .42, -.17 * (i + 1), "stone", .01) for i in range(9)]
    for a in np.linspace(3.42, 5.98, 12):
        x, y = -6 + 24.6 * math.cos(a), -21 + 18.0 * math.sin(a)
        if abs(x + 1.5) > 3.2: deckchairs(x, y)
    # house: open ground floor round a planted court, glazed upper floor
    arc(0, 0, 6, 17.3, -.6, .03, 0, 2 * PI, "floor"); arc(0, 0, 17.3, 17.45, -.6, .034, 0, 2 * PI, "bronze"); arc(0, 0, 5.75, 6.05, -.6, .42, 0, 2 * PI, "white"); plate(oval(0, 0, 5.8), [], .28, "soil")
    grown(TREES[0], -.4, .3, .25, 1.05); bed_of(oval(0, 0, 5.4, n=24), .28, .8, .4); arc(0, 0, 5.4, 17.5, 3.66, 4.05, 0, 2 * PI, "white"); arc(0, 0, 5.6, 17.3, 3.60, 3.66, 0, 2 * PI, "ceil", faces="b"); arc(0, 0, 5.62, 5.68, 3.52, 3.56, 0, 2 * PI, "led"); arc(0, 0, 17.2, 17.26, 3.55, 3.58, 0, 2 * PI, "led")
    for a in np.linspace(0, 2 * PI, 22, endpoint=False) + .02:
        c, s_ = math.cos(a), math.sin(a); cyl((16.2 * c, 16.2 * s_, 0), .15, 3.4, "white", 32); cb((11.6 * c, 11.6 * s_, 3.49), (11.4, .13, .24), "oak", .01, a); cyl((6.35 * c, 6.35 * s_, 0), .05, 3.4, "bronze", 16); cyl((14.2 * c, 14.2 * s_, 4.05), .11, 3.6, "white", 24)
    a0, a1 = math.radians(18), math.radians(146); arc(0, 0, 13.4, 13.7, 0, 3.6, a0, a1, "stonewall"); [arc(0, 0, 13.38, 13.40, .5, 3.1, math.radians(q), math.radians(q + 5), "oakv", faces="i") for q in range(24, 142, 14)]
    arc(0, 0, 11.4, 11.42, 4.1, 7.5, 0, 2 * PI, "glass", faces="o"); arc(0, 0, 7.4, 7.6, 4.05, 7.6, 0, 2 * PI, "plaster"); arc(0, 0, 5.4, 15.4, 7.55, 7.95, 0, 2 * PI, "white"); arc(0, 0, 8, 11.2, 7.46, 7.5, 0, 2 * PI, "led", faces="b"); arc(0, 0, 15.0, 15.02, 4.05, 5.05, 0, 2 * PI, "glass", faces="o"); arc(0, 0, 14.98, 15.05, 5.05, 5.09, 0, 2 * PI, "bronze"); [box(-.03, -.05, 4.05, .03, .05, 7.55, "bronze") and None for _ in ()]
    for a in np.linspace(0, 2 * PI, 48, endpoint=False): cb((11.41 * math.cos(a), 11.41 * math.sin(a), 5.8), (.06, .06, 3.5), "bronze", 0, a)
    # bar
    b0, b1 = math.radians(162), math.radians(234); arc(0, 0, 8.7, 9.24, 0, 1.06, b0, b1, "slat", (.045, 118)); arc(0, 0, 8.55, 9.55, 1.06, 1.12, b0 - .01, b1 + .01, "stone"); arc(0, 0, 9.44, 9.47, 1.03, 1.055, b0, b1, "led"); arc(0, 0, 9.2, 9.5, .16, .19, b0, b1, "brass"); arc(0, 0, 6.5, 6.95, 0, .92, b0, b1, "slat"); arc(0, 0, 6.45, 7.0, .92, .96, b0, b1, "stone")
    for z in (1.42, 1.86, 2.30): arc(0, 0, 6.55, 6.88, z, z + .03, b0 + .03, b1 - .03, "walnut"); arc(0, 0, 6.86, 6.875, z - .012, z, b0 + .03, b1 - .03, "led")
    for a in np.linspace(b0 + .03, b1 - .03, 7): [wires([[(r_ * math.cos(a), r_ * math.sin(a), .96), (r_ * math.cos(a), r_ * math.sin(a), 3.4)]], "bronze", .012) for r_ in (6.56, 6.87)]
    for z in (.96, 1.45, 1.89, 2.33):
        for a in np.arange(b0 + .06, b1 - .05, .021):
            if random.random() < .84: k = random.random(); bottle(6.72 * math.cos(a), 6.72 * math.sin(a), z, "amber" if k < .4 else "green" if k < .6 else "clear" if k < .85 else "ceramic", random.uniform(.24, .33))
    for a in np.linspace(b0 + .08, b1 - .08, 10): stool(10.0 * math.cos(a), 10.0 * math.sin(a), a - PI / 2)
    for a in np.linspace(b0 + .11, b1 - .11, 6): lantern_big(9.05 * math.cos(a), 9.05 * math.sin(a), 2.05, .27, .42, 3.6, 16)
    for a in np.arange(b0 + .1, b1, .19): lathe((9.1 * math.cos(a), 9.1 * math.sin(a), 1.12), [(.030, 0), (.004, .006), (.004, .08), (.034, .11), (.036, .16), (.030, .21)], "glass", 20)
    prop("wooden_bowl_01", "wooden_bowl_01", (8.95 * math.cos(b1 - .2), 8.95 * math.sin(b1 - .2), 1.12), .4)
    # lounge and tables
    cyl((3.8, -10.4, .03), 2.8, .016, "wool", 96); moved(lambda: (sofa(0, 0, 0, 3.0), sofa(-2.35, -2.0, -PI / 2 + PI, 2.0, "wool", ("cush3", "cush2")), tub_chair(1.95, -2.0, PI + 1.2 - PI / 2 + PI, "cush"), blob((0, -1.85, .04), .72, .33, "walnut", 1), blob((.75, -2.4, .04), .40, .42, "stone", 5), prop("ceramic_vase_02", "ceramic_vase_02", (-.12, -1.78, .37)), cb((-.45, -2.0, .385), (.3, .22, .03), "book", .003, .4)), 4.0, -8.6, .03, .12)
    for a, r_ in ((-14, 11.2), (6, 11.4), (-29, 13.2), (-3, 14.4)): a = math.radians(a); moved(lambda: dine(0, 0), r_ * math.cos(a), r_ * math.sin(a), .03)
    for a, r_ in ((-14, 11.2), (6, 11.4), (-29, 13.2)): a = math.radians(a); lantern_big(r_ * math.cos(a), r_ * math.sin(a), 2.1, .36, .5, 3.6, 20)
    lantern_big(4.0, -10.4, 2.15, .55, .7, 3.6, 30); planter(9.4, -8.0, .40, .62, "pot", "ficus", 1.3, .03); planter(-11.4, -9.4, .42, .66, "pot", "ficus", 1.4, .03); planter(12.4, 3.6, .4, .6, "pot", "ficus", 1.2, .03)
    spots([(r_ * math.cos(math.radians(a)), r_ * math.sin(math.radians(a))) for a, r_ in ((-60, 8), (-75, 14.5), (-100, 9), (-110, 14.5), (-130, 13), (-45, 14.5), (-20, 9), (-160, 13), (60, 11), (90, 11), (120, 11))], 3.6)
    # deck: daybeds, lanterns, palms
    for x, y, r in ((-8.2, -15.2, .25), (15.2, -17.2, -.5)):
        P = at(x, y, r); cb(P(0, 0, .20), (2.1, 2.1, .18), "teak", .02, r); cushion(P(0, 0, .37), (2.0, 2.0, .20), "linen", r, .006); [cushion(P(a, .78, .64), (.62, .2, .5), m, (-.3, 0, r), .02) for a, m in ((-.62, "cush2"), (0, "cush3"), (.62, "cush"))]; [cb(P(a, b, 1.15), (.07, .07, 2.3), "teak", .006, r) for a in (-1.05, 1.05) for b in (-1.05, 1.05)]; [cb(P(0, b, 2.32), (2.2, .07, .07), "teak", .006, r) for b in (-1.05, 1.05)]; [cb(P(a, 0, 2.32), (.07, 2.2, .07), "teak", .006, r) for a in (-1.05, 1.05)]; cb(P(0, 0, 2.375), (2.24, 2.24, .02), "canvas", .004, r); [drapes(*P(a - .22, 1.05, 0)[:2], *P(a + .22, 1.05, 0)[:2], .1, 2.3, amp=.04, freq=40) for a in (-.8, .8)]
    for x, y in ((-5.4, -20.8), (-5.0, -20.4), (1.6, -26.4), (2.3, -31.0), (-4.6, -28.6), (1.6, -18.2), (-9.6, -17.0), (12.6, -21.6), (-3.2, -17.6)): lantern(x, y)
    for x, y, s_ in ((-19.5, -13.6, 1.0), (17.6, -23.0, .95), (-28.4, -20.0, 1.05), (3.1, -36.2, .8), (-10.4, -36.6, .9)): arc(x, y, 0, .95, 0, .44, 0, 2 * PI, "white", faces="to"); plate(oval(x, y, .85, n=40), [], .445, "soil"); grown(PALMS[int(abs(x)) % 3], x, y, .4, s_); bed_of(oval(x, y, .75, n=16), .44, .42, .2)
    lounger(3.0, -20.4); lounger(4.2, -20.4); cyl((3.6, -20.2, 0), .17, .32, "stone", 32); cb((4.2, -20.95, .38), (.42, .6, .05), "towel", .02); parasol(3.6, -19.2)
    dine(-15.6, -15.4, 4); dine(9.4, -17.6, 4); parasol(9.4, -17.0) if False else None; [sofa(*q) for q in ()]
    G = [(-36, -44, 24, 20)]; slope(G, -130, 130, -30, 70, 2.1, 7.5, 13); slope([(-60, -90, 60, -47)], -130, 130, -52, -44, 2.4, 50, 17, .4); beach()
    for x, y, r, t in ((-52, 48, .1, 1), (-16, 52, 0, 0), (22, 50, -.1, 1), (58, 46, -.15, 0), (-34, 88, .1, 0), (4, 92, 0, 1), (42, 88, -.1, 1), (-78, 40, .2, 0), (90, 40, -.2, 1)): mini(x, y, r, t)

# ------------------------------------------------------------ beach suite: one bedroom, terrace and a long shared-edge pool
def suites():
    X["wallw"] = X["plaster"]; land(-11, -128, -12, [(-19, -9.6, 27, 12)], -.6, 16, 2.6); H = 3.05
    box(-18, -4.9, -.4, 26.5, 0, -.01, "deck"); box(-18, 0, -.4, 26.5, 9, 0, "floor"); PL = rect(-17, -8.2, 25.5, -5.2); plate(rect(-18, -9.3, 26.5, -4.9), [PL], -.01, "deck"); pool(PL, 0, 1.25, .28, False); skirt(rect(-18, -9.3, 26.5, 9), -6, -.01, "white", False)
    # the room
    for x in (-.25, 8.4): box(x, -2.9, 0, x + .25, 9, H, "white" if x < 0 else "stonewall", .008);
    box(0, 0, 0, .02, 9, H, "plaster"); box(8.38, 0, 0, 8.4, 9, H, "plaster"); box(0, 8.8, 0, 8.4, 9, H, "plaster"); box(1.7, 5.0, 0, 6.7, 5.2, H, "plaster"); box(-.25, -3.0, H, 8.65, 9, H + .28, "white")
    [cyl((0, 0, 0), .085, 11.7, "oak", 20).__setattr__("matrix_basis", Matrix.Translation((x, 8.8, H - .06)) @ Matrix.Rotation(PI / 2, 4, "X")) for x in np.arange(.35, 8.3, .7)]
    for a, b in ((0, 2.1), (6.3, 8.4)): box(a, .02, .05, b, .04, H - .05, "glass"); [box(q - .035, -.03, 0, q + .035, .09, H, "bronze") for q in (a + .035, b - .035)]; box(a, -.03, 0, b, .09, .05, "bronze")
    box(2.1, .10, .05, 4.0 - 1.2, .12, H - .05, "glass"); box(0, -.03, H - .08, 8.4, .09, H, "bronze"); drapes(.12, .32, 1.0, .32, .02, H - .12); drapes(7.4, .32, 8.28, .32, .02, H - .12)
    # bed with a light canopy
    cb((4.2, 2.9, .012), (4.6, 3.3, .024), "wool", .008); box(2.0, 4.86, 0, 6.4, 5.0, 1.25, "oakv", .01); [box(2.0 + i * .11, 4.835, .02, 2.035 + i * .11, 4.865, 1.23, "oakv") for i in range(40)]; cb((4.2, 3.78, .16), (2.12, 2.12, .20), "oak", .02); cb((4.2, 3.78, .40), (1.98, 2.02, .30), "linen", .07); drape(4.2, 3.55, .575, 2.02, 1.6, .34, "linen", .022, 2); drape(4.2, 3.0, .615, 2.06, .56, .30, "throw", .015, 7, False)
    for x in (3.7, 4.7): cushion((x, 4.60, .78), (.78, .20, .50), "linen", (-.35, 0, 0), .035); cushion((x + .02, 4.40, .73), (.66, .18, .42), "cush3" if x < 4 else "cush2", (-.45, 0, .05), .03)
    cushion((4.2, 4.2, .70), (.62, .15, .32), "cush", (-.5, 0, 0), .02); [cb((x, y, 1.22), (.06, .06, 2.44), "oak", .006) for x in (3.08, 5.32) for y in (2.66, 4.78)]; [cb((4.2, y, 2.44), (2.3, .06, .06), "oak", .006) for y in (2.66, 4.78)]; [cb((x, 3.72, 2.44), (.06, 2.18, .06), "oak", .006) for x in (3.08, 5.32)]
    [drapes(x, 4.32, x, 4.76, .03, 2.42, amp=.035, freq=52) for x in (3.08, 5.32)]; [drapes(x, 2.68, x, 2.92, .03, 2.42, amp=.035, freq=60) for x in (3.08, 5.32)]
    for x in (2.45, 5.95): cb((x, 4.58, .26), (.56, .42, .38), "oak", .015); lantern_big(x, 4.56, 1.15, .15, .24, H, 5); cb((x - .1, 4.5, .47), (.2, .14, .022), "book2", .002, .3)
    cushion((4.2, 2.35, .42), (1.7, .46, .12), "sofa", 0, .006); [cb((x, 2.35, .18), (.05, .40, .36), "oak", .01) for x in (3.5, 4.9)]
    # stone bath by the window
    lathe((1.25, 2.15, 0), [(.50, 0), (.56, .04), (.66, .30), (.74, .60), (.735, .615), (.70, .60), (.62, .30), (.50, .14), (.02, .13)], "stone", 72, .0, 1.0).scale = (.78, 1.25, 1); wires([[(.42, 2.15, 0), (.42, 2.15, .92), (.52, 2.15, .98), (.72, 2.15, .94), (.74, 2.15, .86)]], "brass", .016); cyl((1.25, 2.15, .47), .56, .004, "water", 48).scale = (.80, 1.28, 1); cyl((2.15, 1.35, 0), .17, .44, "teak", 32); cb((2.15, 1.35, .47), (.26, .22, .07), "towel", .025, .4); lathe((2.10, 1.42, .505), [(.03, 0), (.03, .10), (.01, .11), (.01, .14)], "amber", 16)
    picture(.03, 3.45, 1.25, .03, 4.65, 2.45, "art2"); planter(.55, 4.6, .26, .42, "pot", "ficus", 1.0)
    # reading corner
    sofa(7.55, 2.2, -PI / 2, 2.1, "sofa", ("cush", "cush3")); side_table(7.0, 3.7); prop("ceramic_vase_01", "ceramic_vase_01", (7.0, 3.7, .46), 0, .8); tub_chair(6.35, .95, PI - .7, "cush2"); blob((6.35, 2.25, 0), .40, .36, "walnut", 3); cb((6.3, 2.3, .375), (.28, .21, .03), "book", .003, .5); picture(8.37, 2.9, 1.3, 8.37, 1.5, 2.4, "art1")
    # vanity behind the headboard, seen past its ends
    box(.6, 8.35, .72, 7.8, 8.8, .84, "oakv", .008); box(.6, 8.3, .84, 7.8, 8.8, .87, "stone"); [lathe((x, 8.5, .87), [(.12, 0), (.20, .07), (.21, .12), (.19, .12), (.10, .02)], "ceramic", 40) for x in (1.3, 7.1)]; [cb((x, 8.785, 1.65), (.8, .02, 1.05), "steel", .02) for x in (1.3, 7.1)]; box(.6, 8.76, 1.05, 7.8, 8.78, 1.07, "led")
    spots([(1.2, 1.2), (7.2, 1.2), (1.0, 6.8), (7.4, 6.8), (4.2, 1.4)], H - .02, 22); light("AREA", (4.2, 3, H - .12), 95, (1, .93, .85), 2.6); light("AREA", (4.2, 7, H - .12), 55, (1, .93, .85), 2.0)
    # terrace
    lounger(1.3, -3.3); lounger(2.5, -3.3); cyl((1.9, -2.9, 0), .17, .32, "stone", 32); cb((2.5, -3.85, .38), (.42, .6, .05), "towel", .02)
    P = at(7.1, -1.55); cb(P(0, 0, .18), (1.9, 1.5, .16), "teak", .02); cushion(P(0, 0, .35), (1.84, 1.44, .20), "linen", 0, .006); [cushion(P(a, .52, .62), (.58, .2, .46), m, (-.3, 0, 0), .02) for a, m in ((-.58, "cush3"), (0, "cush2"), (.58, "cush"))]; lantern(5.7, -.7); lantern(6.0, -4.5); lantern(.5, -4.55); planter(2.2, -.75, .26, .42, "pot", SHR[1], .5); planter(8.0, -3.6, .34, .5, "pot", SHR[0], .55); planter(.35, -.8, .3, .5, "pot", SHR[2], .5)
    # floors above and suites next door, then the other suite buildings
    facade(-17.6, 26.0, -1.6, 9, H + .3, 2, 3.3, 5.45, 1.4, 1.4)
    for x0, x1 in ((-17.6, -.25), (8.65, 26.0)):
        facade(x0, x1, -2.9, 9, 0, 1, H + .3, 5.8, 0, 0); [(lounger(x, -3.9), lounger(x + 1.1, -3.9)) for x in np.arange(x0 + 2, x1 - 2, 5.8)]
    for x in np.arange(-15, 26, 5.8): box(x - .7, -9.25, -.01, x + 2.2, -8.75, .3, "white", .01) if False else None
    moved(lambda: facade(-14, 14, -5, 10, 0, 3, 3.3, 5.4, 1.4, 1.4), -48, -12, -3.2, .10); moved(lambda: facade(-14, 14, -5, 10, 0, 3, 3.3, 5.4, 1.4, 1.4), 58, 10, 1.6, -.10)
    cx, cy, z = 26, -44, float(ground(26, -44)) + 1.2   # the shared round pool below
    def round_pool(): R_, i_ = oval(0, 0, 14), oval(0, 0, 7); plate(oval(0, 0, 19), [R_], 0, "deck"); skirt(oval(0, 0, 19), -5, 0, "white"); skirt(R_, -1.3, 0, "pool"); plate(R_, [], -1.3, "pool"); plate(R_, [i_], -.075, "water"); arc(0, 0, 0, 7, -1.3, .25, 0, 2 * PI, "white", faces="to"); arc(0, 0, 2.2, 6.4, 3.2, 3.5, 0, 2 * PI, "white"); [cyl((5 * math.cos(a), 5 * math.sin(a), .2), .11, 3.0, "white", 20) for a in np.linspace(0, 2 * PI, 8, endpoint=False)]; [deckchairs(16.4 * math.cos(a), 16.4 * math.sin(a)) for a in np.linspace(3.4, 6.0, 7)]
    moved(round_pool, cx, cy, z)
    G = [(-19.5, -10.4, 28, 12), (5, -64, 46, -24), (-66, -22, -30, 2), (40, 0, 76, 20)]; bed_of(rect(-18, -11.4, 26.5, -9.6), -.62, .7, .4); slope(G, -120, 120, -92, -10, 2.0, 7.0, 13, view=[(-22, -70, 30, 0)]); slope(G, -120, 120, 12, 60, 2.6, 7.5, 15); beach()

# ------------------------------------------------------------ arrival pavilion: open hall under a round skylight, buggies at the back
def arrival():
    land(-24, -285, -16, [(-26, -14, 26, 34)], -.5, 40, 5.5); O = oval(0, -1, 5.3); RO = oval(0, -1, 4.3); H = 4.2
    plate(rect(-24, -12.6, 24, 11), [RO], 0, "floor"); plate(rect(-40, 11, 40, 36), [oval(0, 23.5, 5.2)], -.03, "paver"); skirt(rect(-24, -12.6, 24, 11), -5, 0, "white", False)
    plate(rect(-22, -10, 22, 10), [O], H, "ceil", True); skirt(rect(-22, -10, 22, 10), H, H + .5, "white", False); plate(rect(-22, -10, 22, 10), [O], H + .5, "white"); arc(0, -1, 5.2, 5.5, H - .02, H + 1.3, 0, 2 * PI, "white"); arc(0, -1, 5.52, 5.60, H - .03, H - .01, 0, 2 * PI, "led", faces="tb")
    for x in np.linspace(-20.5, 20.5, 9):
        for y in (-9, 9): cb((x, y, H / 2), (.34, .34, H), "white", .012); cb((x, y, .06), (.42, .42, .12), "stone", .01)
        if abs(x) > 6: cb((x, 0, H - .13), (.16, 19.6, .26), "oak", .01)
    [cb((0, y, H - .13), (43.6, .16, .26), "oak", .01) for y in (-9, 9)]
    # reflecting pool and olive tree under the skylight
    pool(RO, .0, .45, .34); arc(0, -1, 0, 1.55, -.45, .34, 0, 2 * PI, "stone", faces="to"); plate(oval(0, -1, 1.42, n=48), [], .345, "soil"); grown(TREES[0], 0, -1, .3, 1.25, 1.0); bed_of(oval(0, -1, 1.25, n=20), .34, .42, .15)
    # reception
    box(-8, 6.3, 0, 8, 6.9, H, "stonewall"); mark(0, 6.28, 2.55, 2.5); box(-8, 6.24, H - .06, 8, 6.28, H - .03, "led"); [light("SPOT", (x, 5.2, H - .1), 60, spot_size=1.1, spot_blend=1.0, rot=(.55, 0, 0)) for x in (-5, -1.6, 1.6, 5)]
    x_ = np.linspace(-3.4, 3.4, 1100); f_ = [(x, 4.05 - .05 * abs(math.sin(x * PI / .115)), 0) for x in x_]; strip(f_, [(a, b, 1.02) for a, b, _ in f_], "slat"); box(-3.4, 4.05, 0, 3.4, 4.75, 1.02, "slat"); box(-3.55, 3.86, 1.02, 3.55, 4.85, 1.10, "stone", .008); box(-3.45, 3.93, .985, 3.45, 3.95, 1.015, "led")
    prop("ceramic_vase_02", "ceramic_vase_02", (-2.7, 4.3, 1.10), 0, 1.3); prop("searsia_lucida", "searsia_lucida_f_LOD0", (-2.7, 4.3, 1.36), .4, 1.0); prop("wooden_bowl_01", "wooden_bowl_01", (1.9, 4.25, 1.10), .4); [cb((x, 4.45, 1.32), (.50, .03, .32), "dark", .01, .0) for x in (-1.0, .9)]; [cyl((x, 4.5, 1.1), .06, .05, "bronze", 20) for x in (-1.0, .9)]; lathe((2.9, 4.4, 1.10), [(.07, 0), (.08, .03), (.02, .06), (.02, .22)], "brass", 32); lathe((2.9, 4.4, 1.32), [(.16, 0), (.12, .2), (.115, .2), (.155, 0)], "shade", 40); light("POINT", (2.9, 4.4, 1.4), 6, size=.06)
    suitcase(4.3, 3.5, .3); suitcase(4.85, 3.75, -.2, .8, "dark"); suitcase(4.75, 3.2, .7, .7, "cush")
    # two lounges
    def lounge(k):
        cb((0, 0, .012), (6.0, 5.2, .024), "wool", .008); sofa(0, 1.75, 0, 3.0); sofa(0, -1.75, PI, 3.0, "sofa", ("cush3", "cush", "cush2")); tub_chair(2.45 * k, .62, -PI / 2 * k + .15, "cush2"); tub_chair(2.45 * k, -.62, -PI / 2 * k - .15, "cush2"); blob((-.35, .0, .02), .82, .34, "walnut", 1); blob((.72, -.28, .02), .45, .43, "stone", 5); prop("ceramic_vase_01", "ceramic_vase_01", (-.2, .1, .36), 0, .8); cb((-.7, -.1, .375), (.32, .24, .03), "book", .003, .3); prop("wooden_bowl_01", "wooden_bowl_01", (.72, -.28, .45), 0, .8); side_table(-1.95, 1.8); side_table(1.95, 1.8); lathe((-1.95, 1.8, .46), [(.085, 0), (.105, .05), (.095, .2), (.03, .27)], "pot", 40); lathe((-1.95, 1.8, .73), [(.19, 0), (.155, .24), (.15, .24), (.185, 0)], "shade", 40); light("POINT", (-1.95, 1.8, .85), 6, size=.08)
    moved(lambda: lounge(-1), 13.2, -1.2, 0, 0); moved(lambda: lounge(1), -13.2, -1.2, 0, 0)
    for x in (-13.2, 13.2): [lantern_big(x + a, -1.2 + b, 2.35 + c, .42, .56, H, 22) for a, b, c in ((-1.0, .5, 0), (.2, -.6, .35), (1.2, .4, .15))]
    for x in (-21.4, 21.4): [drapes(x, y, x, y + 1.3, .03, H - .28, amp=.07, freq=30) for y in (-8.6, -.65, 7.2)]
    for x, y in ((9.2, 5.2), (-9.2, 5.2), (18.6, 5.8), (-18.6, 5.8), (7.6, -7.4), (-7.6, -7.4)): planter(x, y, .42, .66, "pot", "ficus", 1.5)
    for x in (-5.7, 5.7): lantern(x, -4.6); lantern(x * 1.06, -4.2)
    box(-24, -12.5, .05, 24, -12.485, 1.05, "glass"); box(-24, -12.53, 1.05, 24, -12.46, 1.09, "bronze"); spots([(x, y) for x in (-18, -8.5, 8.5, 18) for y in (-5.5, 4.5)] + [(-6.5, 8), (6.5, 8), (0, 8)], H, 26); light("AREA", (13, 0, H - .1), 50, (1, .93, .85), 4); light("AREA", (-13, 0, H - .1), 50, (1, .93, .85), 4); light("AREA", (0, 5.2, H - .1), 40, (1, .93, .85), 3)
    # arrival court
    C = oval(0, 23.5, 5.2); skirt(C, -.03, .32, "stone"); plate(C, [oval(0, 23.5, 4.95)], .32, "stone"); plate(oval(0, 23.5, 4.96), [], .24, "soil"); bed_of(oval(0, 23.5, 4.6, n=28), .24, .62, .35); [grown(PALMS[i], 2.2 * math.cos(a), 23.5 + 2.2 * math.sin(a), .1, s_) for i, a, s_ in ((0, .4, 1.0), (1, 2.6, 1.05), (2, 4.6, .95))]
    buggy(9.4, 17.0, -PI / 2 - .10); buggy(13.8, 17.2, -PI / 2 - .04); buggy(-8.6, 18.0, PI / 2 + .25)
    for x0, x1 in ((-40, -15), (15, 40)): box(x0, 35.7, -1, x1, 36, 1.5, "white", .01)
    for s_ in (-1, 1): bed_of(rect(*sorted((s_ * 25.5, s_ * 39.5))[:1], 11.8, sorted((s_ * 25.5, s_ * 39.5))[1], 14.6), -.05, .8, .4) if False else None; [lantern(s_ * x, 10.6, 0, .5) for x in (10.6, 15.6)]
    for x in np.arange(-38, 39, 7.6): cyl((x, 34.9, -.03), .06, .62, "bronze", 16); cyl((x, 34.9, .55), .062, .05, "lamp", 16)
    mark(0, 6.93, 2.5, 2.4, r=PI); [planter(x, 7.9, .42, .66, "pot", "ficus", 1.4) for x in (-6.4, -2.6, 2.6, 6.4)]; [light("SPOT", (x, 8.4, H - .1), 50, spot_size=1.1, spot_blend=1.0, rot=(-.55, 0, 0)) for x in (-5, -1.6, 1.6, 5)]
    suitcase(5.0, 12.2, .2); suitcase(4.45, 12.35, -.3, .8, "dark")
    G = [(-26, -15, 26, 36), (-41, 10, 41, 37), (-300, 37, 300, 46)]; bed_of(rect(-24, -15.4, 24, -13), -.5, .75, .45); slope(G, -150, 150, -200, -12, 3.0, 9, 13, .6, [(-46, -120, 60, 0)]); slope(G, -130, 130, -12, 80, 2.8, 8, 14, .6); beach(-150, 170); homes(-34)
def homes(y0, x0=-120, x1=121):
    for j, y in enumerate((y0 - 14, y0 - 56, y0 - 98, y0 - 140)):
        for i, x in enumerate(np.arange(x0 + 11 * (j % 2), x1, 34.5)): mini(float(x), y + 5 * math.sin(x / 40 + j), .08 * math.sin(x / 50), (i * 7 + j) % 5 in (0, 2))

# ------------------------------------------------------------ hotel: double-height lobby and the long pool terrace
def hotel():
    land(-30, -330, -28, [(-64, -26, 64, 18)], -.5, 24, 6.5); H = 6.5; PL = rect(-38, -17.2, 38, -10.2)
    box(-62, -3.2, -.4, 62, 0, -.004, "deck") if False else None; plate(rect(-62, -24.4, 62, 0), [PL], 0, "deck"); pool(PL, 0, 1.3, .34, False); skirt(rect(-62, -24.4, 62, 16), -6, 0, "white", False); box(-15, 0, -.4, 15, 14, .0, "floor")
    # lobby shell
    box(-15.3, 0, 0, -15, 14, H, "plaster"); box(15, 0, 0, 15.3, 14, H, "plaster"); box(-15.3, 13.7, 0, 15.3, 14, H, "plaster"); box(-15.3, -3.4, H, 15.3, 14, H + .4, "white"); box(-6.4, 13.2, 0, 6.4, 13.7, H, "stonewall"); mark(0, 13.18, 3.5, 3.4); box(-6.4, 13.12, .02, 6.4, 13.16, .05, "led")
    for y in np.arange(.5, 13.6, .34):   # ceiling of oak fins whose lower edge moves like the waves of the logo
        xs = np.linspace(-14.95, 14.95, 90); zb = 5.35 + .34 * np.sin(xs * .42 + y * .33) + .16 * np.sin(xs * .9 - y * .5); a = [(x, y, z) for x, z in zip(xs, zb)]; b = [(x, y, H - .02) for x in xs]; o = strip(a, b, "slat"); q = o.modifiers.new("t", "SOLIDIFY"); q.thickness = .045
    for x in (-14.6, -10.1, -5.0, 5.0, 10.1, 14.6): cyl((x, .55, 0), .26, H, "white", 48); cyl((x, -3.0, 0), .20, H, "white", 40)
    for a, b in ((-15, -5.0), (5.0, 15)): box(a, .02, .05, b, .045, H, "glass"); [box(q - .035, -.03, 0, q + .035, .10, H, "bronze") for q in np.linspace(a + .04, b - .04, 6)]; box(a, -.03, 3.1, b, .10, 3.16, "bronze"); box(a, -.03, 0, b, .10, .05, "bronze")
    box(-5.0, .02, 3.16, 5.0, .045, H, "glass"); box(-5, -.03, 3.1, 5, .10, 3.16, "bronze"); [box(q - .035, -.03, 3.1, q + .035, .10, H, "bronze") for q in (-3, -1, 1, 3)]; [drapes(a, .5, b, .5, .03, 5.0, amp=.08, freq=26) for a, b in ((-14.2, -12.6), (12.6, 14.2))]
    # reception
    x_ = np.linspace(-3.6, 3.6, 1100); f_ = [(x, 10.95 - .05 * abs(math.sin(x * PI / .12)), 0) for x in x_]; strip(f_, [(a, b, 1.02) for a, b, _ in f_], "slat"); box(-3.6, 10.95, 0, 3.6, 11.7, 1.02, "slat"); box(-3.75, 10.76, 1.02, 3.75, 11.8, 1.10, "stone", .008); box(-3.65, 10.83, .985, 3.65, 10.85, 1.015, "led"); [cb((x, 11.4, 1.32), (.5, .03, .32), "dark", .01) for x in (-1.2, 1.2)]; prop("ceramic_vase_02", "ceramic_vase_02", (3.0, 11.2, 1.10), 0, 1.4); prop("searsia_lucida", "searsia_lucida_f_LOD0", (3.0, 11.2, 1.38), .4, 1.1); prop("wooden_bowl_01", "wooden_bowl_01", (-2.8, 11.2, 1.10), .4)
    # seating
    def group(k, m="sofa"):
        cb((0, 0, .012), (6.2, 5.0, .024), "wool", .008); sofa(0, 1.7, 0, 3.1, m); sofa(-2.35 * k, -.4, PI / 2 * k, 2.2, m, ("cush3", "cush2")); tub_chair(1.9 * k, -.95, PI - .9 * k * -1 + (PI if False else 0), "cush"); tub_chair(.5 * k, -1.65, PI + .1, "cush"); blob((-.2 * k, .05, .02), .85, .34, "walnut", 1); blob((.85 * k, .2, .02), .46, .44, "stone", 5); prop("ceramic_vase_02", "ceramic_vase_02", (0, .1, .36), .6); cb((-.5 * k, -.1, .375), (.34, .25, .03), "book", .003, .3); cb((-.49 * k, -.1, .405), (.29, .21, .028), "book2", .003, .15); prop("wooden_bowl_01", "wooden_bowl_01", (.85 * k, .2, .46), 0, .9)
        side_table(1.95 * k, 1.8, .26, .5); lathe((1.95 * k, 1.8, .5), [(.10, 0), (.125, .06), (.11, .24), (.03, .32)], "pot", 48); lathe((1.95 * k, 1.8, .82), [(.23, 0), (.19, .28), (.185, .28), (.225, 0)], "shade", 48); light("POINT", (1.95 * k, 1.8, .96), 9, size=.08)
    moved(lambda: group(1), -6.0, 4.4); moved(lambda: group(-1), 7.0, 4.4); cb((10.6, 10.7, .012), (5.0, 4.0, .024), "wool", .008); [tub_chair(10.6 + 1.35 * math.cos(a), 10.7 + 1.25 * math.sin(a), a + PI / 2 + PI, "wool") for a in (.6, 2.4, 3.9, 5.5)]; blob((10.6, 10.7, .02), .6, .38, "stone", 3)
    # long table with branches, bookcase wall
    lathe((0, 7.6, 0), [(.50, 0), (.42, .2), (.38, .5), (.62, .72), (1.05, .74), (1.05, .79)], "stone", 72); prop("ceramic_vase_01", "ceramic_vase_01", (0, 7.6, .79), 0, 1.7); [prop("searsia_lucida", "searsia_lucida_f_LOD0", (0, 7.6, 1.2), a, 1.5) for a in (0, 2.1, 4.2)]; [cb((.55, 7.3 + .0 * i, .81 + .032 * i), (.34 - .03 * i, .25 - .02 * i, .03), ("book", "book2", "book")[i], .003, .3 + .1 * i) for i in range(3)]
    box(-14.98, 8.6, 0, -14.94, 13.0, 3.6, "oakv")
    for z in (.02, .55, 1.08, 1.61, 2.14, 2.67, 3.2): box(-14.94, 8.6, z, -14.5, 13.0, z + .035, "oakv"); box(-14.93, 8.65, z - .012, -14.91, 12.95, z, "led") if z > .5 else None
    [box(-14.94, y - .018, 0, -14.5, y + .018, 3.235, "oakv") for y in np.linspace(8.618, 12.98, 5)]
    for z in (.055, .585, 1.115, 1.645, 2.175, 2.705):
        for y0 in np.linspace(8.62, 12.98, 5)[:4]:
            y = y0 + .08; k = random.random()
            if k < .3: prop(*random.choice((("ceramic_vase_01",) * 2, ("ceramic_vase_02",) * 2, ("ceramic_vase_04",) * 2)), (-14.72, y0 + .5, z), random.random() * 6, .8); continue
            while y < y0 + random.uniform(.55, .95): w = random.uniform(.022, .05); h = random.uniform(.24, .36); cb((-14.74, y, z + h / 2), (.2, w, h), random.choice(("book", "book2", "cush2", "tan", "linen", "cush3")), .002); y += w + .003
    picture(14.98, 7.4, 1.5, 14.98, 9.6, 3.7, "art1") if False else picture(14.97, 9.7, 1.3, 14.97, 11.9, 3.1, "art1"); [planter(x, y, .5, .8, "pot", "ficus", 1.9) for x, y in ((-12.9, 1.5), (13.4, 1.6), (-4.9, 9.6), (5.2, 9.8), (13.6, 12.6))]
    for i, (x, y, z, r_) in enumerate(((-1.5, 5.6, 3.5, .52), (.1, 6.3, 3.0, .62), (1.6, 5.5, 3.7, .5), (.4, 4.4, 4.0, .42), (-.9, 7.2, 4.0, .44))): lantern_big(x, y, z, r_, r_ * 1.25, 6.3, 34)
    spots([(x, y) for x in (-11.5, -6, 6, 11.5) for y in (2.5, 6.5, 10.5)] + [(-2, 9.6), (2, 9.6)], 5.45, 60); light("AREA", (0, 6, 5.2), 220, (1, .93, .85), 7); light("AREA", (-9, 6, 5.2), 120, (1, .93, .85), 5); light("AREA", (9, 6, 5.2), 120, (1, .93, .85), 5)
    # wings and floors above
    facade(-62, -15.3, -3.2, 14, 0, 2, 3.25, 5.2, 0, 0); facade(15.3, 62, -3.2, 14, 0, 2, 3.25, 5.2, 0, 0); facade(-60, 60, -2.0, 13, 6.9, 3, 3.3, 5.45, 3.4, 1.4)
    # terrace
    for x in np.arange(-34, 35, 5.4): deckchairs(float(x), -19.6)
    for x in (-30, -21, -11.5, 11.5, 21, 30): box(x - .8, -8.3, 0, x + .8, -6.7, .46, "white", .015); plate(rect(x - .72, -8.22, x + .72, -6.78), [], .465, "soil"); grown(PALMS[int(abs(x)) % 3], x, -7.5, .4, .95); bed_of(rect(x - .62, -8.12, x + .62, -6.88), .46, .4, .2)
    for x in (-52, -44, 44, 52): grown(PALMS[int(abs(x)) % 3], x, -14, 0, 1.0); arc(x, -14, 0, 1.1, 0, .4, 0, 2 * PI, "white", faces="to"); plate(oval(x, -14, 1.0, n=40), [], .405, "soil"); bed_of(oval(x, -14, .9, n=16), .4, .45, .2)
    for x in (-6.4, 5.2): sofa(x, -1.7, 0, 2.3, "cush2", ("cush", "cush3")); blob((x, -3.15, 0), .5, .34, "walnut", 2); tub_chair(x - .95, -4.35, PI - .3, "cush2"); tub_chair(x + .95, -4.35, PI + .3, "cush2")
    for x in (-2.6, 2.0, -14.5, 14.5): lantern(x, -9.4); lantern(x + .35, -9.3)
    deckchairs(-5.6, -8.4); deckchairs(4.6, -8.4)
    box(-62, -24.3, .05, 62, -24.285, 1.05, "glass"); box(-62, -24.33, 1.05, 62, -24.26, 1.09, "bronze"); G = [(-63, -25, 63, 20)]; bed_of(rect(-34, -27.2, 34, -25), -.5, .8, .5); slope(G, -170, 170, -235, -25, 3.1, 9, 13, .6, [(-70, -150, 80, 0)]); slope(G, -150, 150, 20, 70, 3.2, 9, 16, .6); beach(-160, 180); homes(-44, -150, 151)

if SUNSET: X["pool"] = kit.basin("pool", (.14, .42, .46), .08)
globals()[PLACE]()

# ------------------------------------------------------------ sky
if SUNSET: az, el, e_, c_, an = math.radians(236), math.radians(13), 7.5, (1, .60, .32), .018; kit.sky("qwantani_sunset_puresky", az, float(os.environ.get("SKY", 1)), None, 1, clip=6)
else: az, el, e_, c_, an = math.radians(222), math.radians(40), 6.0, (1, .93, .83), .01; kit.sky("kloofendal_48d_partly_cloudy_puresky", az, 1.5, clip=3.0)
light("SUN", (0, 0, 60), e_, c_, rot=Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))).to_track_quat("Z", "Y").to_euler(), angle=an)
kit.haze((.72, .64, .62) if SUNSET else (.62, .74, .86), .5 if SUNSET else .9, 220, 9000, .9, .8)

# ------------------------------------------------------------ render
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); col.objects.link(cam); scene.camera = cam; cam.data.clip_end = 20000; cam.data.clip_start = .05; cam.data.type = "PANO"; cam.rotation_euler = (PI / 2, 0, PI)   # image centre looks due south, at the sea
for holder in (cam.data, getattr(cam.data, "cycles", None)):
    if holder is not None and hasattr(holder, "panorama_type"): holder.panorama_type = "EQUIRECTANGULAR"
r, cy = kit.cycles(WIDTH, WIDTH // 2, SPP, 8, .015); cy.diffuse_bounces = 5; cy.sample_clamp_indirect = 3; cy.transparent_max_bounces = 12
for nm in NAMES:
    x, y, ex = VIEWS[nm]; cam.location = (x, y, 1.6); scene.view_settings.exposure = ex; r.filepath = os.path.join(OUT, nm + ".jpg"); bpy.ops.render.render(write_still=True)
print("DONE", NAMES, len(col.objects), "objects")
