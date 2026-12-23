# Stand-in masterplan for Azha Ras El Hekma: white sand, turquoise bay, low white villas. Headless:
#   blender -b --factory-startup -P masterplan.py -- <still|mask|flight> <view[,view] | flight[,flight]> <out dir> [width] [samples]
# Needs the scanned assets: run `python library.py` once first.
import bpy, sys, math, random, os
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import node, mixc, ramp, noise, vec, tex, plain, pbr

argv = sys.argv[sys.argv.index("--") + 1:]
MODE, NAME, OUT = argv[0], argv[1], argv[2]
WIDTH = int(argv[3]) if len(argv) > 3 else 1280
SPP = int(argv[4]) if len(argv) > 4 else 48
rng = np.random.default_rng(7); random.seed(7)

# ---------------------------------------------------------------- cameras
VIEWS = {  # name: (position, target, focal length mm)
    "m1": ((74, -352, 112), (58, 40, 6), 28), "m2": ((455, -120, 122), (20, 40, 8), 28),
    "m3": ((-200, 330, 128), (90, -20, 4), 28), "m4": ((-380, -235, 118), (40, 45, 8), 28),
    "v1": ((55, -168, 78), (52, 50, 10), 30), "v2": ((-165, -95, 72), (0, 62, 12), 30), "v3": ((222, -112, 66), (108, 76, 14), 30),
    "a1": ((60, 88, 58), (114, 205, 40), 30), "a2": ((132, -196, 17), (222, -74, 8), 28), "a3": ((-338, -128, 52), (-214, 12, 14), 28)}
MULTI = NAME.split(",")  # several views in one run share the scene build
DAY = {"v1", "v2", "v3", "a1", "a2", "a3"}
FLIGHTS = {"m1-m2": ("m1", "m2"), "m2-m3": ("m2", "m3"), "m3-m4": ("m3", "m4"), "m4-m1": ("m4", "m1"), "v1-v2": ("v1", "v2"), "v2-v3": ("v2", "v3"), "v3-v1": ("v3", "v1")}
FLIGHT_FRAMES = 22
IS_DAY = MULTI[0].split("-")[0] in DAY

# ---------------------------------------------------------------- terrain functions
def _hash(ix, iy, s):
    n = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + s * 144269504) & 0x7FFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0x7FFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0
def vnoise(x, y, s=0):
    ix, iy = np.floor(x), np.floor(y); fx, fy = x - ix, y - iy; fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b, c, d = _hash(ix, iy, s), _hash(ix + 1, iy, s), _hash(ix, iy + 1, s), _hash(ix + 1, iy + 1, s); return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy
def fbm(x, y, s=0, o=5):
    t, a, f = 0, .5, 1.0
    for i in range(o): t = t + a * (vnoise(x * f, y * f, s + i) - .5); a *= .5; f *= 2.03
    return t
def sstep(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
bay = lambda x: sstep(-250, -150, x) * (1 - sstep(400, 520, x))            # where the shore is sand
def coast(x, y):
    """Signed distance-ish to the shoreline. Positive = land."""
    wob = 34 * fbm(x / 130, y / 130, 3); rock = 14 * fbm(x / 26, y / 26, 6) * (1 - bay(x))
    south = y - (-232 + 92 * np.exp(-((x - 130) / 185.0) ** 2) + 10 * np.sin(x / 95.0) - 70 * np.exp(-((x + 300) / 90.0) ** 2) - 95 * np.exp(-((x - 585) / 110.0) ** 2)) + wob * (1 - .75 * bay(x)) + rock
    west = x - (-540 + 60 * np.sin(y / 150.0 + 1)) + 80 * fbm(x / 160, y / 160, 9) + rock
    return np.minimum(south, west)
LX0, LX1 = -128, 142                                                      # swimmable lagoon between the villas and the beach
def lagoon(x, y):
    """Metres inside the lagoon edge (positive = water)."""
    xc = np.clip(x, LX0, LX1); yc = -66 + 11 * np.sin(xc / 36.0); w = 8.5 + 4.5 * np.sin(xc / 21.0 + 1.3); return w - np.hypot(x - xc, (y - yc) * 1.0)
def rowphase(x, y):
    r = np.clip((y + 10) / 42.0, 0, 3); return (y - 9 * np.sin(x / 85.0 + r * .5) + 27) / 42.0
def height(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float); d = coast(x, y); b = bay(x)
    beach = 2.7 * sstep(0, 42, d) + (1.6 + 2.2 * fbm(x / 24, y / 24, 12)) * sstep(34, 80, d)
    cliff = 6.5 * sstep(0, 13, d) * (1 + .9 * fbm(x / 17, y / 17, 14)) + 4.0 * sstep(13, 90, d) + 9 * fbm(x / 60, y / 60, 5) * sstep(8, 80, d)
    base = beach * b + cliff * (1 - b) + 26 * sstep(70, 460, d) + 20 * fbm(x / 260, y / 260, 5) * sstep(90, 400, d) + 1.6 * fbm(x / 22, y / 22, 8) * sstep(60, 140, d)
    t = rowphase(x, y); k = np.floor(t); terr = 9.6 + 4.7 * (np.clip(k + sstep(.60, .80, t - k), -.35, 3.2))
    terr = np.where(y > 142, terr + 6.5 * sstep(146, 192, y), terr)                                         # up to the hotel terrace
    m = np.exp(-(np.maximum(0, np.abs(x - 52) - 226) / 46.0) ** 2) * sstep(-46, -24, y) * (1 - sstep(236, 300, y)); h = base * (1 - m) + terr * m
    L = lagoon(x, y); flat = sstep(-22, -5, L); h = h * (1 - flat) + 4.3 * flat; h = np.where(L > 0, 4.3 - np.minimum(1.5, L * .5), h)
    return np.where(d < 0, np.maximum(-14, d * .10), h)

# ---------------------------------------------------------------- scene + materials
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene; col = scene.collection; lib = bpy.data.collections.new("lib")
LIT = 0.0 if IS_DAY else 1.0; WARM = (1.0, .60, .30)
def windows(name, lit=.35):
    """Far windows: every pane is its own mesh island, so each gets one state: dark glass, half-drawn curtain, or a warm room."""
    m, t, p, o = kit.fresh(name); r = node(t, "ShaderNodeNewGeometry").outputs["Random Per Island"]; wn = node(t, "ShaderNodeTexWhiteNoise", noise_dimensions="1D"); t.links.new(r, wn.inputs["W"]); two = node(t, "ShaderNodeSeparateColor"); t.links.new(wn.outputs["Color"], two.inputs[0])
    t.links.new(mixc(t, (.022, .032, .038), (.30, .27, .23), ramp(t, r, (.62, 0), (.66, .30), (1, .55))), p.inputs["Base Color"]); p.inputs["Roughness"].default_value = .06; p.inputs["Specular IOR Level"].default_value = .9; p.inputs["Emission Color"].default_value = (1, .60, .30, 1)
    mr = node(t, "ShaderNodeMapRange"); mr.inputs[1].default_value = 1 - lit; mr.inputs[4].default_value = .42 * LIT; t.links.new(two.outputs[1], mr.inputs[0]); t.links.new(mr.outputs[0], p.inputs["Emission Strength"]); return m
MAT = {
    "stucco": pbr("stucco", "white_stucco", 3, val=1.06, tint=(1, .985, .955), dirt=.10, bump=.25), "cream": pbr("cream", "beige_wall_001", 3, val=1.25, sat=.75, dirt=.12, bump=.25),
    "stone": pbr("stone", "white_sandstone_blocks_02", 2.6, val=1.08, dirt=.18, bump=.8, depth=.03), "paver": pbr("paver", "marble_01", 3.2, val=1.12, sat=.55, dirt=.15), "road": pbr("road", "concrete_pavers_02", 3.4, space="world", val=1.35, sat=.45, dirt=.25),
    "teak": pbr("teak", "teak_veneer", 1.6, val=.85, sat=.8, dirt=.2), "deck": pbr("deck", "teak_veneer", 2.4, val=.95, sat=.6, dirt=.25), "oak": pbr("oak", "oak_veneer_01", 2, val=.9), "gravel": pbr("gravel", "aerial_sand", 4, val=1.25, sat=.35, dirt=.15),
    "asphalt": pbr("asphalt", "asphalt_07", 6, space="world", val=1.1, sat=.4, dirt=.3), "white": plain("white", (.80, .78, .74), .6), "fabric": plain("fabric", (.74, .69, .60), .9), "blue": plain("blue", (.06, .11, .185), .9), "bronze": plain("bronze", (.05, .038, .028), .45, .6),
    "grey": plain("grey", (.42, .42, .41), .5, .3), "solar": plain("solar", (.012, .018, .035), .12), "window": windows("window"), "winbig": windows("winbig", .4), "glass": kit.glass("glass", refl=.07), "balus": kit.glass("balus", (.95, .98, .97), .05),
    "room": plain("room", (.62, .55, .46), .8, emi=.35 * LIT, ec=WARM), "roomlit": plain("roomlit", (.9, .85, .78), .8, emi=.25 + 7 * LIT, ec=(1, .72, .46)), "curtain": plain("curtain", (.78, .74, .67), .9), "pool": kit.water("pool", (.055, .40, .46), 1, .2, .02 + .25 * LIT), "lagoonw": kit.water("lagoonw", (.045, .36, .41), .5, .3),
    "straw": pbr("straw", "oak_veneer_01", .8, val=.9, sat=.65, dirt=.3), "lamp": plain("lamp", (1, .85, .6), .5, emi=.2 + 26 * LIT, ec=WARM)}

def ground_mat():
    m, t, p, o = kit.fresh("ground"); w = lambda s, r=0: vec(t, s, "world", r); patch = ramp(t, noise(t, w(1), .045, 3), (.42, 0), (.58, 1)); a = node(t, "ShaderNodeSeparateColor"); t.links.new(node(t, "ShaderNodeAttribute", attribute_name="zone").outputs["Color"], a.inputs[0]); wet = node(t, "ShaderNodeAttribute", attribute_name="wet").outputs["Fac"]
    def edge(ch, sc, lo, hi):   # noisy border between two grounds
        ad = node(t, "ShaderNodeMath", operation="MULTIPLY_ADD"); ad.inputs[1].default_value = .7; t.links.new(noise(t, w(1), sc, 6, .65), ad.inputs[0]); t.links.new(a.outputs[ch], ad.inputs[2]); return ramp(t, ad.outputs[0], (lo + .35, 0), (hi + .35, 1))
    sand = kit.grade(t, mixc(t, mixc(t, tex(t, "aerial_sand", "diff", w(11, .5)), tex(t, "aerial_sand", "diff", w(17, 2.1)), patch), tex(t, "aerial_beach_01", "diff", w(37, 1.2)), .6), .62, 1.72, (1, .955, .87)); sand = mixc(t, sand, ramp(t, noise(t, w(1), .035, 6), (.35, .84), (.65, 1.04)), 1.0, "MULTIPLY")
    dry = kit.grade(t, mixc(t, tex(t, "coast_sand_01", "diff", w(8)), tex(t, "aerial_sand", "diff", w(23)), ramp(t, noise(t, w(1), .06, 5), (.38, 0), (.62, 1))), .62, 1.32, (1, .92, .80)); dry = mixc(t, dry, ramp(t, noise(t, w(1), .011, 7, .6), (.32, .74), (.68, 1.06)), 1.0, "MULTIPLY")
    rock = kit.grade(t, mixc(t, tex(t, "rocky_terrain", "diff", w(19)), tex(t, "aerial_rocks_02", "diff", w(34)), ramp(t, noise(t, w(1), .05, 4), (.4, 0), (.6, 1))), .30, 1.75, (1, .92, .80))
    lawn = kit.grade(t, tex(t, "leafy_grass", "diff", w(5)), .9, .62, (.72, 1, .50)); lawn = mixc(t, lawn, ramp(t, noise(t, w(1), .12, 5), (.3, .75), (.7, 1.15)), 1.0, "MULTIPLY")
    c = mixc(t, dry, rock, edge(1, .16, .42, .58)); c = mixc(t, c, sand, edge(0, .11, .40, .62)); c = mixc(t, c, lawn, edge(2, .5, .46, .54)); c = mixc(t, c, (.60, .55, .48), wet, "MULTIPLY"); t.links.new(c, p.inputs["Base Color"])
    rr = node(t, "ShaderNodeMapRange"); rr.inputs[3].default_value = .95; rr.inputs[4].default_value = .25; t.links.new(wet, rr.inputs[0]); t.links.new(rr.outputs[0], p.inputs["Roughness"]); p.inputs["Specular IOR Level"].default_value = .3
    hb = node(t, "ShaderNodeMix", data_type="FLOAT"); t.links.new(a.outputs[1], hb.inputs[0]); t.links.new(mixc(t, tex(t, "aerial_sand", "disp", w(11, .5), True), tex(t, "aerial_sand", "disp", w(17, 2.1), True), patch), hb.inputs[2]); t.links.new(tex(t, "rocky_terrain", "disp", w(19), True), hb.inputs[3]); b = node(t, "ShaderNodeBump"); b.inputs["Strength"].default_value = .8; b.inputs["Distance"].default_value = .45; t.links.new(hb.outputs[0], b.inputs["Height"]); t.links.new(b.outputs[0], p.inputs["Normal"]); return m

def sea_mat():
    m, t, p, o = kit.fresh("sea"); w = vec(t, 1, "world"); dep = node(t, "ShaderNodeAttribute", attribute_name="depth").outputs["Fac"]; foam = node(t, "ShaderNodeAttribute", attribute_name="foam").outputs["Fac"]
    ad = node(t, "ShaderNodeMath", operation="MULTIPLY_ADD"); ad.inputs[1].default_value = .16; t.links.new(noise(t, w, .018, 6, .6), ad.inputs[0]); t.links.new(dep, ad.inputs[2])
    c = ramp(t, ad.outputs[0], (.08, (.40, .52, .46)), (.13, (.15, .43, .41)), (.24, (.045, .31, .33)), (.42, (.012, .165, .225)), (.72, (.005, .062, .125)), (1, (.004, .040, .088)))
    ws = node(t, "ShaderNodeMath", operation="MULTIPLY"); t.links.new(ramp(t, noise(t, w, .022, 8, .62), (.55, 0), (.62, 1)), ws.inputs[0]); t.links.new(ramp(t, dep, (.12, 0), (.22, .75), (.6, .5), (.9, 0)), ws.inputs[1]); c = mixc(t, c, (.006, .070, .085), ws.outputs[0])   # seagrass beds
    t.links.new(c, p.inputs["Base Color"]); p.inputs["IOR"].default_value = 1.33; vd = node(t, "ShaderNodeCameraData").outputs["View Distance"]; rr = node(t, "ShaderNodeMapRange"); rr.inputs[1].default_value = 100; rr.inputs[2].default_value = 2500; rr.inputs[3].default_value = .06; rr.inputs[4].default_value = .30; t.links.new(vd, rr.inputs[0]); t.links.new(rr.outputs[0], p.inputs["Roughness"])
    s = node(t, "ShaderNodeMath", operation="ADD"); mp = node(t, "ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, .35); mp.inputs["Scale"].default_value = (.45, 1, 1); t.links.new(w, mp.inputs[0]); m1 = node(t, "ShaderNodeMath", operation="MULTIPLY"); m1.inputs[1].default_value = 2.2; t.links.new(noise(t, mp.outputs[0], .13, 3), m1.inputs[0]); t.links.new(m1.outputs[0], s.inputs[0]); t.links.new(noise(t, mp.outputs[0], .75, 5, .62), s.inputs[1])
    b = node(t, "ShaderNodeBump"); b.inputs["Strength"].default_value = .5; b.inputs["Distance"].default_value = .5; t.links.new(s.outputs[0], b.inputs["Height"]); t.links.new(b.outputs[0], p.inputs["Normal"])
    mu = node(t, "ShaderNodeMath", operation="MULTIPLY"); t.links.new(foam, mu.inputs[0]); t.links.new(ramp(t, noise(t, w, .30, 9, .68), (.42, 0), (.60, 1)), mu.inputs[1]); fm = node(t, "ShaderNodeBsdfDiffuse"); fm.inputs[0].default_value = (.86, .88, .87, 1)
    mx = node(t, "ShaderNodeMixShader"); t.links.new(mu.outputs[0], mx.inputs[0]); t.links.new(p.outputs[0], mx.inputs[1]); t.links.new(fm.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], o.inputs[0]); return m

# ---------------------------------------------------------------- mesh helpers
def add(name, me, idx=0): o = bpy.data.objects.new(name, me); col.objects.link(o); o.pass_index = idx; return o
def grid_mesh(name, xs, ys, zf, keep=None):
    X, Y = np.meshgrid(xs, ys); Z = zf(X, Y); nx, ny = len(xs), len(ys); co = np.stack([X, Y, Z], -1).reshape(-1, 3); i = (np.arange(ny - 1)[:, None] * nx + np.arange(nx - 1)[None]).ravel()
    if keep is not None: K = keep(X, Y).ravel(); i = i[K[i] | K[i + 1] | K[i + nx] | K[i + nx + 1]]
    f = np.stack([i, i + 1, i + 1 + nx, i + nx], -1); me = bpy.data.meshes.new(name); me.vertices.add(len(co)); me.vertices.foreach_set("co", co.astype(np.float32).ravel()); me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.ravel().astype(np.int32)); me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(len(f)) * 4)
    me.update(calc_edges=True); me.polygons.foreach_set("use_smooth", np.ones(len(f), bool)); return me, X.ravel(), Y.ravel()
class Build:
    def __init__(s): s.v, s.f, s.m, s.mats, s.fn = [], [], [], [], None
    def mi(s, n):
        if n not in s.mats: s.mats.append(n)
        return s.mats.index(n)
    def poly(s, pts, mat): b = len(s.v); s.v += [tuple(p) for p in pts]; s.f.append(tuple(range(b, b + len(pts)))); s.m.append(s.mi(mat))
    def hexa(s, p, mat):
        b = len(s.v); s.v += [s.fn(q) if s.fn else tuple(q) for q in p]
        for q in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)): s.f.append(tuple(b + i for i in q)); s.m.append(s.mi(mat))
    def box(s, x0, y0, z0, x1, y1, z1, mat): s.hexa([(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], mat)
    def ring(s, cx, cy, z0, z1, r0, r1, mat, n=56, rx=1.0):   # flat ring; r0 = 0 gives a disc
        A = np.linspace(0, 2 * math.pi, n, endpoint=False); P = lambda r, a, z: (cx + rx * r * math.cos(a), cy + r * math.sin(a), z)
        for i in range(n):
            a, b = A[i], A[(i + 1) % n]; s.poly([P(r1, a, z0), P(r1, b, z0), P(r1, b, z1), P(r1, a, z1)], mat)
            if r0: s.poly([P(r0, a, z1), P(r1, a, z1), P(r1, b, z1), P(r0, b, z1)], mat); s.poly([P(r0, b, z0), P(r1, b, z0), P(r1, a, z0), P(r0, a, z0)], mat); s.poly([P(r0, b, z0), P(r0, a, z0), P(r0, a, z1), P(r0, b, z1)], mat)
        if not r0: s.poly([P(r1, a, z1) for a in A], mat)
    def parasol(s, x, y, z, r=1.55, mat="fabric"):
        n = 8; A = np.linspace(0, 2 * math.pi, n, endpoint=False) + .39
        for i in range(n): a, b = A[i], A[(i + 1) % n]; s.poly([(x + r * math.cos(a), y + r * math.sin(a), z + 2.25), (x + r * math.cos(b), y + r * math.sin(b), z + 2.25), (x, y, z + 2.85)], mat)
        s.box(x - .035, y - .035, z, x + .035, y + .035, z + 2.8, "teak")
    def lounger(s, x, y, z, d=1): s.box(x - .34, y - .95, z + .22, x + .34, y + .95, z + .32, "teak"); s.box(x - .32, y - .93, z + .32, x + .32, y + .35 * d, z + .43, "fabric"); s.hexa([(x - .32, y + .3, z + .34), (x + .32, y + .3, z + .34), (x + .32, y + .95, z + .72), (x - .32, y + .95, z + .72), (x - .32, y + .3, z + .45), (x + .32, y + .3, z + .45), (x + .32, y + .92, z + .83), (x - .32, y + .92, z + .83)], "fabric")
    def mesh(s, name):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); [me.materials.append(MAT[m]) for m in s.mats]; me.polygons.foreach_set("material_index", s.m); me.update(); return me

# ---------------------------------------------------------------- villas
def glazed(b, x0, x1, y, z0, z1, depth, bay=1.5, room=True):
    """Glass front with bronze frames and a simple furnished room behind it."""
    n = max(1, round((x1 - x0) / bay)); b.box(x0, y - .02, z0 + .05, x1, y + .01, z1, "glass")
    for i in range(n + 1): x = x0 + (x1 - x0) * i / n; b.box(x - .035, y - .06, z0, x + .035, y + .05, z1, "bronze")
    b.box(x0, y - .06, z1 - .07, x1, y + .05, z1, "bronze"); b.box(x0, y - .06, z0, x1, y + .05, z0 + .05, "bronze")
    if room:
        b.box(x0, y + depth, z0, x1, y + depth + .1, z1 + .2, "room"); b.box(x0, y + .1, z0 - .02, x1, y + depth, z0 + .02, "oak"); b.box(x0, y + .1, z1 + .1, x1, y + depth, z1 + .14, "roomlit"); w = x1 - x0
        for q in (x0 + .08, x1 - .08 - w * .13): b.box(q, y + .22, z0, q + w * .13, y + .30, z1, "curtain")
        b.box(x0 + w * .25, y + 1.2, z0, x0 + w * .62, y + 2.1, z0 + .75, "fabric"); b.box(x0 + w * .34, y + depth - .06, z0 + 1.1, x0 + w * .56, y + depth, z0 + 2.2, "blue")
def villa(two, var):
    b = Build(); A, Bm = (("stucco", "stone"), ("stucco", "cream"), ("cream", "stone"))[var]; H = 3.55
    b.box(-9, -1.2, -5, 9, 7, 0, "stone"); b.box(-10.5, -12, -5, 10.5, -11.75, 0, "stone"); b.box(-10.5, -12, -5, -10.25, -1, 0, "stone"); b.box(10.25, -12, -5, 10.5, -1, 0, "stone")
    for x0, y0, x1, y1 in ((-10.5, -7.6, 10.5, -.6), (-10.5, -12, -3.5, -7.6), (8.5, -12, 10.5, -7.6), (-3.5, -12, 8.5, -11.4)): b.box(x0, y0, -.3, x1, y1, 0, "paver")
    b.box(-3.5, -11.4, -.6, 8.5, -7.6, -.09, "pool"); [b.box(*q, "stucco") for q in ((-3.75, -11.65, 0, 8.75, -11.4, .045), (-3.75, -7.6, 0, 8.75, -7.35, .045), (-3.75, -11.4, 0, -3.5, -7.6, .045), (8.5, -11.4, 0, 8.75, -7.6, .045))]
    b.box(-9, -1.2, 0, -8.7, 7, H, A); b.box(8.7, -2.6, 0, 9, 7, H, Bm); b.box(-9, 6.7, 0, 9, 7, H, A); b.box(-4.1, -1.2, 0, -3.8, 5, H, A); b.box(5.9, -2.6, 0, 6.2, 5, H, Bm); b.box(6.2, -2.6, 0, 8.7, -2.3, H, Bm)   # walls
    b.box(-8.7, -1.2, 0, -8.0, -.9, H, A); b.box(-4.9, -1.2, 0, -4.1, -.9, H, A); b.box(-8.0, -1.2, 2.75, -4.9, -.9, H, A); glazed(b, -8.0, -4.9, -1.0, .0, 2.75, 3.6); glazed(b, -3.8, 5.9, -.6, 0, 3.0, 5.2); b.box(-3.8, -.75, 3.0, 5.9, -.45, H, A)
    b.box(-9.6, -4.5, H, 9.6, 7.3, H + .32, "stucco"); [b.box(x - .13, -4.3, 0, x + .13, -4.04, H, Bm if x > 5 else "stucco") for x in (-3.95, 1.0, 6.05)]           # roof slab on thin columns
    for x0, y0, x1, y1 in ((-9.6, -4.5, 9.6, -4.3), (-9.6, 7.1, 9.6, 7.3), (-9.6, -4.5, -9.4, 7.3), (9.4, -4.5, 9.6, 7.3)): b.box(x0, y0, H + .32, x1, y1, H + .62, "stucco")
    b.box(-9.4, -4.3, H + .32, 9.4, 7.1, H + .36, "gravel")
    px = (-10.2, -4.6) if var != 1 else (6.4, 10.4)                                                                                     # timber pergola over outdoor dining
    for x in px: [b.box(x - .07, y - .07, 0, x + .07, y + .07, 2.75, "teak") for y in (-7.3, -4.7)]; b.box(x - .07, -7.6, 2.75, x + .07, -4.5, 2.95, "teak")
    [b.box(px[0] - .2, y, 2.95, px[1] + .2, y + .055, 3.07, "teak") for y in np.arange(-7.55, -4.5, .26)]; c = sum(px) / 2; b.box(c - 1.1, -6.5, .68, c + 1.1, -5.6, .74, "teak"); [b.box(c + a - .22, q, .0, c + a + .22, q + .44, .82, "fabric") for a in (-.7, 0, .7) for q in (-7.05, -5.5)]
    for x in (-9.2, -8.1, -5.9, -4.8): b.lounger(x, -9.7, 0)
    b.parasol(-7.0, -9.4, 0); b.box(-1.8, -3.4, 0, .6, -2.5, .42, "fabric"); b.box(-1.8, -2.62, .42, .6, -2.4, .8, "fabric"); b.box(1.8, -3.6, 0, 2.6, -2.8, .7, "fabric"); b.box(3.2, -3.6, 0, 4.0, -2.8, .7, "fabric"); b.box(.9, -3.4, 0, 1.6, -2.7, .32, "teak")
    if two:
        z = H + .36; x0, x1 = ((-8.2, 3.6), (-3.4, 8.4), (-6.6, 6.2))[var]; T = z + 3.05
        b.box(x0, -.6, z, x0 + .28, 6.9, T, A); b.box(x1 - .28, -.6, z, x1, 6.9, T, A); b.box(x0, 6.6, z, x1, 6.9, T, A); mid = (x0 + x1) / 2; b.box(mid - .15, -.6, z, mid + .15, 5, T, A); b.box(x0, -.4, z + 2.6, x1, -.1, T, A)
        glazed(b, x0 + .28, mid - .15, -.3, z, z + 2.6, 4.2); glazed(b, mid + .15, x1 - .28, -.3, z, z + 2.6, 4.2); b.box(x0 - .5, -2.6, T, x1 + .5, 7.2, T + .28, "stucco"); b.box(x0 - .2, -2.3, T + .28, x1 + .2, 6.9, T + .32, "gravel"); [b.box(*q, T + .28, *r, T + .5, "stucco") for q, r in (((x0 - .5, -2.6), (x1 + .5, -2.42)), ((x0 - .5, 7.02), (x1 + .5, 7.2)))] if False else None
        b.box(x0, -4.2, z, x1, -4.16, z + 1.0, "balus"); b.box(x0, -4.22, z + 1.0, x1, -4.14, z + 1.04, "bronze"); [b.box(q, -2.55, z, q + .05, -2.45, T, "teak") for q in np.arange(mid + .4, x1, .16)]                       # slatted screen
        b.box(x0 + 1, -3.4, z, x0 + 1.8, -2.6, z + .7, "fabric"); b.box(x0 + 2.4, -3.4, z, x0 + 3.2, -2.6, z + .7, "fabric"); top, a0 = T + .32, x0 + 1.2
    else: top, a0 = H + .36, 2.6 - var * 2
    b.box(a0, 4.6, top, a0 + 1.1, 5.4, top + .9, "grey"); b.box(a0 + 1.5, 4.6, top, a0 + 2.6, 5.4, top + .9, "grey")
    for i in range(3): x = a0 - .4 + i * 1.25; b.hexa([(x, 1.2, top + .12), (x + 1.15, 1.2, top + .12), (x + 1.15, 3.1, top + .62), (x, 3.1, top + .62), (x, 1.2, top + .16), (x + 1.15, 1.2, top + .16), (x + 1.15, 3.1, top + .66), (x, 3.1, top + .66)], "solar")
    b.box(1.8, 6.98, 0, 3.0, 7.04, 2.5, "oak"); [b.box(x, 6.98, 1.0, x + 1.4, 7.03, 2.4, "window") for x in (-7.5, -4.8, 5.4)]; b.box(.8, 7, 2.75, 4.0, 8.6, 2.95, "stucco")                                  # entry side
    if two: [b.box(x, 6.88, H + 1.4, x + 1.5, 6.93, H + 2.8, "window") for x in np.linspace(x0 + 1, x1 - 2.5, 3)]
    for s_ in (-1, 1): x = 13.2 * s_; b.box(x - .13, -12.4, -4, x + .13, 9.6, 1.15, "stucco")                                               # garden walls
    b.box(-13.2, -12.5, -5, -10.5, -12.25, .5, "stucco"); b.box(10.5, -12.5, -5, 13.2, -12.25, .5, "stucco"); [b.box(x - .05, -12.1, 0, x + .05, -12.0, .45, "lamp") for x in (-9.9, 9.9)]
    return b.mesh(f"villa{two}{var}")
ROWS = [(-10, 11, -150, 34.5), (32, 13, -178, 34.5), (74, 13, -160, 35.0), (116, 11, -140, 35.5)]
VILLAS, no = [], 0; meshes = {(t, k): villa(t, k) for t in (False, True) for k in range(3)}
for r, (y0, n, x0, dx) in enumerate(ROWS):
    for i in range(n):
        x = x0 + i * dx + rng.uniform(-4.5, 4.5) * .7; y = y0 + 9 * math.sin(x / 85.0 + r * .5) + rng.uniform(-5, 5) * .45
        if 172 < x and r == 0: continue
        no += 1; two = (no * 7) % 5 in (0, 2); o = add(f"unit_{no:02d}", meshes[two, (no * 5 + r) % 3], no); rot = math.radians(6) * math.sin(x / 85.0 + r * .5 + 1.5) + rng.uniform(-.04, .04); z = float(height(x, y - 2)) + .35
        o.location = (x, y, z); o.rotation_euler = (0, 0, rot); VILLAS.append((no, x, y, two, rot, z))

# ---------------------------------------------------------------- resort buildings
def facade(b, L, D, floors, fh, bay=5.0, shrink=0.0, seg=1):
    """Low white building: deep slabs, recessed glazing, fins, glass balustrades. `b.fn` can bend it."""
    for k in range(floors):
        hl = L / 2 - k * shrink; z = k * fh
        if not b.fn: [b.box(sg * hl - .04, y_, z + .5, sg * hl + .04, y_ + 1.7, z + fh - .55, "window") for sg in (-1, 1) for y_ in (-1.9, 1.1, 4.0)]
        nb = max(1, int(round(2 * hl / bay)))
        for j in range(nb):
            a, c = -hl + 2 * hl * j / nb, -hl + 2 * hl * (j + 1) / nb
            b.box(a, -D / 2 + 2.6, z, c, D / 2, z + fh, "stucco"); b.box(a, -D / 2 - .3, z + fh - .34, c, D / 2 + .3, z + fh, "stucco"); b.box(a + .3, -D / 2 + 2.45, z + .05, c - .3, -D / 2 + 2.62, z + fh - .45, "winbig"); b.box(a - .12, -D / 2 + .1, z, a + .12, -D / 2 + 2.7, z + fh - .3, "stucco" if j % 3 else "stone")
            b.box(a, -D / 2 - .15, z + .02, c, -D / 2 - .11, z + 1.0, "balus"); b.box(a, -D / 2 - .17, z + 1.0, c, -D / 2 - .09, z + 1.05, "bronze"); b.box(a + 1.3, D / 2 - .05, z + .9, c - 1.3, D / 2 + .05, z + fh - .8, "window"); b.box(a + .8, -D / 2 + .8, z, a + 1.6, -D / 2 + 1.6, z + .7, "fabric") if (j * 7 + k * 3) % 4 else None
    hl = L / 2 - (floors - 1) * shrink; z = floors * fh; [b.box(-hl + 2 * hl * j / 24, -D / 2 - .3, z, -hl + 2 * hl * (j + 1) / 24, D / 2 + .3, z + .05, "gravel") for j in range(24)]; return b
def place(b, name, x, y, rot, idx, dz=0): o = add(name, b.mesh(name), idx); o.location = (x, y, float(height(x, y)) + dz); o.rotation_euler = (0, 0, rot); return o
R = 175.0; h = Build(); h.fn = lambda q: ((R - (q[1])) * math.sin(q[0] / R) if False else (R + q[1]) * math.sin(q[0] / R), (R + q[1]) * math.cos(q[0] / R) - R, q[2])   # hotel curves round the bay
facade(h, 132, 17, 5, 3.6, 5.5, 3.2)
for j in range(8): h.box(-40 + j * 9, -5, 18.05, -40 + (j + 1) * 9, 6.5, 21.4, "winbig"); h.box(-42 + j * 9.4, -7.5, 21.4, -42 + (j + 1) * 9.4, 8, 21.75, "stucco")
[h.box(-72 + j * 9, -30, -7, -72 + (j + 1) * 9, 11, -.05, "paver") for j in range(16)]; [h.box(-46 + j * 8, -24, -.05, -46 + (j + 1) * 8, -16, .06, "pool") for j in range(11)]; h.fn = None
for x in np.arange(-52, 58, 6.2): yy = -math.sqrt(1) * 0 + (R - 27.4) * math.cos(x / (R - 27.4)) - R; h.lounger(x - .5, yy, 0); h.lounger(x + .5, yy, 0); h.parasol(x, yy + .5, 0)
place(h, "hotel", 114, 212, 0, 201, .6)
SUITES = []
for k in range(6):  # white suites stepping down the western side
    x, y = -200 - k * 15, 62 - k * 27; s = facade(Build(), 28, 13, 3, 3.3, 4.7, 1.4); s.box(-16, -9, -9, 16, 7.5, 0, "stone"); s.box(-13, -8.6, 0, 9, -7.3, .3, "pool"); place(s, f"suites_{k}", x, y, math.radians(-58), 202, 1.2); SUITES.append((x, y, 19))
p = Build(); p.ring(0, 0, -6, .1, 0, 19, "paver"); p.ring(0, 0, .1, .2, 7, 14, "pool"); p.ring(0, 0, .1, .35, 0, 7, "stucco"); p.ring(0, 0, 3.3, 3.6, 2.2, 6.4, "stucco"); [p.box(5 * math.cos(a) - .12, 5 * math.sin(a) - .12, .3, 5 * math.cos(a) + .12, 5 * math.sin(a) + .12, 3.3, "stucco") for a in np.linspace(0, 6.28, 8, endpoint=False)]; [(p.lounger(16.6 * math.cos(a), 16.6 * math.sin(a), .1), p.parasol(16.6 * math.cos(a + .06), 16.6 * math.sin(a + .06), .1)) for a in np.linspace(3.3, 6.1, 9)]
place(p, "suites_pool", -176, -14, 0, 202, 1.4); SUITES.append((-176, -14, 23))
c = Build(); CX, CY = 224, -62  # round beach club, open in the middle like an orbit
for k in range(2): c.ring(0, 0, k * 4.0, k * 4.0 + 3.6, 6, 13.5 - k * 1.5, "winbig"); c.ring(0, 0, k * 4.0 + 3.6, k * 4.0 + 4.0, 5.4, 17.5 - k * 2.2, "stucco", 72); [c.box((16.2 - k * 2.2) * math.cos(a) - .14, (16.2 - k * 2.2) * math.sin(a) - .14, k * 4, (16.2 - k * 2.2) * math.cos(a) + .14, (16.2 - k * 2.2) * math.sin(a) + .14, k * 4 + 3.7, "stucco") for a in np.linspace(0, 6.283, 22, endpoint=False)]
c.ring(0, 0, 4.0, 5.0, 15.0, 15.06, "balus"); c.ring(0, 0, 8.0, 8.04, 5.6, 15, "gravel"); c.ring(0, 0, -7, 0, 0, 18, "stone"); c.ring(-6, -21, -7, .04, 0, 21, "deck", rx=1.35); c.ring(-15, -23, .04, .16, 0, 8.5, "pool", rx=1.35); c.ring(8, -27, .04, .16, 0, 5.5, "pool", rx=1.2)
for a in np.linspace(3.5, 5.9, 13): x, y = -6 + 25 * math.cos(a), -21 + 18.6 * math.sin(a); c.lounger(x - .5, y, .04); c.lounger(x + .5, y, .04); c.parasol(x, y + .4, .04)
place(c, "club", CX, CY, 0, 203, 1.4)
a = Build(); a.box(-24, -13, -6, 24, 12, 0, "paver"); a.box(-15, -4, 0, 15, 7, 4.2, "winbig"); a.box(-15.2, 6, 0, 15.2, 7.4, 4.2, "stone"); a.box(-22, -10, 4.2, 22, 10, 4.7, "stucco"); a.box(-21.6, -9.6, 4.7, 21.6, 9.6, 4.74, "gravel"); [a.box(x - .16, y - .16, 0, x + .16, y + .16, 4.2, "stucco") for x in np.linspace(-20.5, 20.5, 9) for y in (-9, 9)]; a.ring(0, -1, 4.7, 5.6, 5.2, 5.5, "stucco")
place(a, "arrival", -66, 180, math.radians(4), 204, .8)
s = Build(); shore = lambda bx, off: (lambda ys: ys[np.argmax(coast(np.full(len(ys), float(bx)), ys) > off)])(np.linspace(-320, -40, 600))
for j, off in enumerate((13, 20, 27)):
    for bx in np.arange(-120 + j * 4, 196, 8.6):
        if abs(bx - 48) < 5 or random.random() < .07: continue
        yy = shore(bx, off); z = float(height(bx, yy)) + .03; s.lounger(bx - .62, yy, z); s.lounger(bx + .62, yy, z); s.parasol(bx, yy + .35, z, 1.75, "straw" if (bx // 60) % 2 else "fabric")
jy = shore(48, 4); s.box(46.6, jy - 74, .95, 49.4, jy + 16, 1.12, "deck"); s.box(40, jy - 86, .95, 56, jy - 74, 1.12, "deck"); [s.box(x - .13, q - .13, -4, x + .13, q + .13, 1.9, "teak") for q in np.arange(jy - 84, jy, 5) for x in (46.6, 49.4)]; [s.lounger(x, jy - 80, 1.12) for x in (42, 43.4, 52.6, 54)]; s.parasol(42.7, jy - 79.5, 1.12); s.parasol(53.3, jy - 79.5, 1.12)
add("beach_set", s.mesh("beach_set"))

# ---------------------------------------------------------------- roads and paths
ROADS, RW = [], []
def road(pts, w=5.2, mat="road", kerb=True, lift=.12, lamps=True):
    P = [Vector((*q, 0)) for q in pts]; out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        for t in np.linspace(0, 1, 30, endpoint=False): out.append(.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    b = Build(); prev = None; Z = np.array([max(float(height(q.x, q.y)), float(height(q.x + w * .4, q.y)), float(height(q.x - w * .4, q.y)), float(height(q.x, q.y + w * .4)), float(height(q.x, q.y - w * .4))) for q in out]); Z = np.convolve(np.pad(Z, 4, mode="edge"), np.ones(9) / 9, "valid") + lift
    for i, q in enumerate(out):
        t = (out[min(i + 1, len(out) - 1)] - out[max(i - 1, 0)]).normalized(); nr = Vector((-t.y, t.x, 0)); L, Rr = q + nr * w / 2, q - nr * w / 2; z = Z[i]; cur = [(L.x, L.y, z), (Rr.x, Rr.y, z)] + [((q + nr * e).x, (q + nr * e).y, z + dz) for e, dz in ((w / 2 + .22, .1), (w / 2 + .22, -1.4), (-w / 2 - .22, .1), (-w / 2 - .22, -1.4), (w / 2, .1), (-w / 2, .1))]
        if prev:
            b.poly([prev[1], cur[1], cur[0], prev[0]], mat)
            if kerb: b.poly([prev[6], cur[6], cur[2], prev[2]], "stucco"); b.poly([prev[2], cur[2], cur[3], prev[3]], "stucco"); b.poly([prev[4], cur[4], cur[7], prev[7]], "stucco"); b.poly([prev[5], cur[5], cur[4], prev[4]], "stucco")
        prev = cur
        if lamps and i % 11 == 0: e = q + nr * (w / 2 + .6); b.box(e.x - .06, e.y - .06, z - .5, e.x + .06, e.y + .06, z + .75, "bronze"); b.box(e.x - .09, e.y - .09, z + .75, e.x + .09, e.y + .09, z + .85, "lamp")
    add("road", b.mesh("road")); ROADS.append(np.array([(q.x, q.y) for q in out])); RW.append(w); return out
wave = lambda y0, r, off: [(x, y0 + off + 9 * math.sin(x / 85.0 + r * .5)) for x in range(-195, 300, 45)]
AV = [road(wave(-10, 0, 17.2) + [(300, 2)]), road(wave(32, 1, 17.2) + [(302, 58)], 4.4), road(wave(74, 2, 17.2) + [(308, 112)])]
road([(-195, 94), (-240, 70), (-232, 30), (-195, 8)]); road([(-150, 160), (-198, 140), (-195, 94)]); AV.append(road([(-150, 160), (-70, 156), (20, 163), (110, 170), (220, 164), (302, 120)], 6.4)); road([(300, 2), (322, 58), (308, 112), (302, 120)]); road([(276, 0), (262, -18), (240, -34)]); road([(-150, 160), (-240, 230), (-300, 330), (-330, 520)], 6.4)
road([(302, 120), (420, 210), (470, 360), (480, 506)], 6.4)
road([(-118, -90), (-60, -84), (0, -92), (48, -86), (110, -90), (165, -84), (200, -86)], 2.6, "deck", False, .10); road([(48, -86), (48, -104), (48, jy + 14)], 2.4, "deck", False, .10, False); [road([(x, -22), (x + 2, -34), (x, -48)], 1.8, "paver", False, .08, False) for x in (-131, 150)]

# ---------------------------------------------------------------- land and sea
def dist_villa(X, Y):   # 0 at the plot centre, 1 at its border
    q = np.full(X.shape, 9.0)
    for (_, x, y, _t, rot, z) in VILLAS: q = np.minimum(q, np.maximum(np.abs(X - x) / 13.2, np.abs(Y - y + 1.5) / 11.8))
    return q
fine = lambda a, b, s0, s1, st, co: np.unique(np.concatenate([np.arange(a, s0, co), np.arange(s0, s1, st), np.arange(s1, b + co, co)]))
def height_plots(X, Y):  # level each villa plot
    H = height(X, Y)
    for (_, x, y, _t, rot, z) in VILLAS:
        M = (np.abs(X - x) < 19) & (np.abs(Y - y + 1.5) < 17)
        if M.any(): q = np.maximum((np.abs(X[M] - x) - 13.0) / 3.2, (np.abs(Y[M] - y + 1.5) - 11.2) / 3.0); w_ = 1 - sstep(0, 1, q); H[M] = H[M] * (1 - w_) + (z - .28) * w_
    return H
def terrain(name, xs, ys, plots=False):
    me, X, Y = grid_mesh(name, xs, ys, height_plots if plots else height); d = coast(X, Y); L = lagoon(X, Y); e = 1.5; slope = np.hypot(height(X + e, Y) - height(X - e, Y), height(X, Y + e) - height(X, Y - e)) / (2 * e)
    sand = bay(X) * (1 - sstep(48, 96, d)); sand = np.maximum(sand, sstep(-9, -3, L)); rock = np.maximum((1 - bay(X)) * (1 - sstep(16, 46, d)), .8 * sstep(.45, .8, slope) * (d > 30) * (sand < .4)); lawn = 0 * d
    if plots: q = dist_villa(X, Y); lawn = np.maximum(sstep(1.02, .97, q) * .95 if False else np.where(q < 1.0, .95, 0), .85 * (sstep(-20, -12, L) - sstep(-7, -4, L)) * (Y > -84)); green = sstep(-190, -165, X) * (1 - sstep(285, 310, X)) * sstep(-54, -42, Y) * (1 - sstep(160, 185, Y)); lawn = np.maximum(lawn, green * np.clip(.62 + 1.9 * fbm(X / 19, Y / 19, 91), 0, .92)); lawn = np.maximum(lawn, .8 * np.exp(-((X - 114) / 74.0) ** 4) * sstep(168, 173, Y) * (1 - sstep(184, 188, Y))); sand = np.where(lawn > .3, 0, sand)
    al = me.color_attributes.new("zone", "FLOAT_COLOR", "POINT"); al.data.foreach_set("color", np.stack([sand, rock, lawn, 0 * d + 1], -1).astype(np.float32).ravel()); wet = np.clip(1 - np.abs(d - 0) / 5.0, 0, 1) * (d < 5) + (d < 0); me.attributes.new("wet", "FLOAT", "POINT").data.foreach_set("value", np.clip(wet, 0, 1).astype(np.float32)); me.materials.append(GROUND); return add(name, me)
GROUND = ground_mat(); near_x, near_y = fine(-760, 1000, -270, 350, .9, 4.0), fine(-420, 620, -260, 262, .9, 4.0)
terrain("land", near_x, near_y, True); terrain("far", np.linspace(-1200, 9000, 420), np.concatenate([[620], np.geomspace(640, 9000, 90)])); terrain("east", np.concatenate([[1000], np.geomspace(1010, 9000, 160)]), np.linspace(-700, 640, 170))
sx = np.unique(np.concatenate([-np.geomspace(760, 22000, 24), np.arange(-760, 1000, 2.6), np.geomspace(1000, 22000, 70)])); sy = np.unique(np.concatenate([-np.geomspace(430, 22000, 30), np.arange(-430, 40, 2.2), np.linspace(40, 700, 90), np.geomspace(700, 9000, 14)]))
me, X, Y = grid_mesh("sea", sx, sy, lambda x, y: 0 * x, lambda x, y: coast(x, y) < 14); d = coast(X, Y); wv = d + 5 * fbm(X / 28, Y / 28, 51)
for nm, val in (("depth", np.clip(-d / 260, 0, 1)), ("foam", np.clip(.95 * np.exp(-((wv + 1.0) / 1.2) ** 2) + .6 * np.exp(-((wv + 8) / 1.0) ** 2) + .25 * np.exp(-((wv + 21) / 1.4) ** 2) + (1 - bay(X)) * .7 * np.exp(-((d + 3) / 4.5) ** 2), 0, 1))): me.attributes.new(nm, "FLOAT", "POINT").data.foreach_set("value", val.astype(np.float32))
me.materials.append(sea_mat()); add("sea", me)
lx, ly = np.linspace(LX0 - 18, LX1 + 18, 330), np.linspace(-98, -34, 90); me, X, Y = grid_mesh("lagoon", lx, ly, lambda x, y: 0 * x + 4.12, lambda x, y: lagoon(x, y) > -1.0); me.materials.append(MAT["lagoonw"]); add("lagoon", me)

# ---------------------------------------------------------------- planting (scanned trees and shrubs, modelled date palms)
def clear_of(P, pad, villas=True):
    ok = lagoon(P[:, 0], P[:, 1]) < -1.5 - pad * .5
    if villas:
        for (_, x, y, _t, rot, z) in VILLAS: dx, dy = P[:, 0] - x, P[:, 1] - y; ok &= ~((np.abs(dx) < 10.7 + pad) & (dy > -12.4 - pad) & (dy < 8.8 + pad * .6)) & ~((np.abs(np.abs(dx) - 13.2) < .3) & (dy > -13) & (dy < 10))
    for (x, y, w, h_) in ((114, 202, 74, 30), (-66, 180, 25, 14), (CX - 5, CY - 10, 29, 33)): ok &= ~((np.abs(P[:, 0] - x) < w + pad) & (np.abs(P[:, 1] - y) < h_ + pad))
    for (x, y, r) in SUITES: ok &= np.hypot(P[:, 0] - x, P[:, 1] - y) > r + pad * .5
    for R_, w in zip(ROADS, RW):
        near = np.full(len(P), 1e9)
        for i in range(0, len(R_), 2): near = np.minimum(near, np.hypot(P[:, 0] - R_[i, 0], P[:, 1] - R_[i, 1]))
        ok &= near > w / 2 + .5 + pad * .6
    return ok
def jitter(x0, x1, y0, y1, st): gx, gy = np.meshgrid(np.arange(x0, x1, st), np.arange(y0, y1, st)); P = np.stack([gx.ravel(), gy.ravel()], -1); return P + rng.uniform(-.48, .48, P.shape) * st
def at(P): P = np.asarray(P, float); z = height_plots(P[:, 0].copy(), P[:, 1].copy()); return np.stack([P[:, 0], P[:, 1], z], -1)
def put(name, srcs, P, lo, hi, tilt=.05, sink=.05):
    if not len(P): return
    k = rng.integers(0, len(srcs), len(P)); s_ = rng.uniform(lo, hi, len(P)); Q = at(P)
    for j, src in enumerate(srcs): m = k == j; kit.scatter(f"{name}{j}", src, Q[m], s_[m], rng, col, lib, tilt, sink)
obj = lambda me: bpy.data.objects.new(me.name, me); PM = [kit.leaf_mat("palmleaf", (.050, .085, .022), (.095, .125, .038)), kit.leaf_mat("palmdry", (.21, .145, .075), (.30, .21, .11), .2), pbr("palmtrunk", "walnut_veneer", .7, val=.62, sat=.4, dirt=.4, bump=1, depth=.03)]
PALMS = [obj(kit.palm(s_, H, PM)) for s_, H in ((5, 8.6), (6, 7.0), (7, 10.2), (8, 5.4))]
TREES = kit.load("island_tree_02", "island_tree_02_LOD1") + kit.load("island_tree_01", "island_tree_01_LOD1") + kit.load("tree_small_02", "tree_small_02_LOD1")
SHRUBS = kit.load("searsia_lucida", "searsia_lucida_a_LOD2", "searsia_lucida_c_LOD2", "searsia_lucida_d_LOD2") + kit.load("didelta_spinosa", "didelta_spinosa_medium_LOD2", "didelta_spinosa_large_LOD2"); BUSH = kit.load("searsia_burchellii", "searsia_burchellii_medium_LOD2")
ROCKS = kit.load("namaqualand_boulder_02", "namaqualand_boulder_02_LOD3")
for o_ in SHRUBS[3:]: kit.regrade(o_, .5, .62, .55)
for o_ in TREES + SHRUBS: kit.regrade(o_, .505 if o_ in TREES else .52, .95 if o_ in TREES else .78, .95 if o_ in TREES else .62)
BOUG = SHRUBS[1].copy(); BOUG.data = SHRUBS[1].data.copy(); BOUG.name = "bougainvillea"                              # same scanned shrub, pink bracts
for i, m in enumerate(BOUG.data.materials):
    if m and "leaves" in m.name: BOUG.data.materials[i] = kit.leaf_mat("bracts", (.42, .030, .13), (.55, .07, .22), .4)
# palms: along every road, at the corner of each terrace, round the lagoon and club
pp = []
for av in AV:
    for i in range(6, len(av), 11): q = av[i]; t = (av[min(i + 1, len(av) - 1)] - av[i - 1]).normalized(); sd = 1 if (i // 11) % 2 else -1; pp.append((q.x - t.y * sd * 4.4, q.y + t.x * sd * 4.4))
pp = np.array(pp); pp = pp[clear_of(pp, .1)]; vp = np.array([(x + sx_ * 11.9, y + dy) for (n_, x, y, _t, rot, z) in VILLAS for sx_, dy in (((-1, -10.6), (1, -6.0)) if n_ % 2 else ((1, -10.9), (-1, -4.0)))])
A_ = np.linspace(LX0, LX1, 60); lp = np.concatenate([np.stack([A_ + rng.uniform(-2, 2, 60), -66 + 11 * np.sin(A_ / 36) + sg * (15 + rng.uniform(-2, 6, 60))], -1) for sg in (-1, 1)]); lp = lp[clear_of(lp, .6)]
bp = np.array([(CX + 27 * math.cos(a) * 1.15, CY - 4 + 30 * math.sin(a)) for a in np.linspace(-.7, 3.9, 22)] + [(114 + x, 176 + 3 * math.sin(x)) for x in np.linspace(-68, 68, 26)] + [(-176 + 24 * math.cos(a), -14 + 24 * math.sin(a)) for a in np.linspace(0, 6.2, 16)]); G = jitter(-250, 330, -100, 175, 15); G = G[clear_of(G, 1.4)]
put("palm", PALMS, np.concatenate([pp, vp, lp, bp, G[rng.random(len(G)) < .55]]), .82, 1.12, .035)
ot = np.array([(x + sx_ * 11.6, y + 6.5) for (n_, x, y, _t, rot, z) in VILLAS for sx_ in ((-1, 1) if n_ % 3 else (1,))]); T = jitter(-300, 380, -88, 285, 9.5); T = T[clear_of(T, 2.2) & (coast(T[:, 0], T[:, 1]) > 92)]; put("tree", TREES, np.concatenate([ot, T[rng.random(len(T)) < .8]]), 1.0, 1.75)
S = jitter(-290, 360, -92, 270, 2.3); q = dist_villa(S[:, 0], S[:, 1]); S = S[clear_of(S, .25) & (coast(S[:, 0], S[:, 1]) > 84) & ((q > 1.02) | ((q > .86) & (rng.random(len(S)) < .55)))]; S = S[rng.random(len(S)) < .85]; put("shrub", SHRUBS, S, .55, 1.35, .08); B = S[rng.random(len(S)) < .055]; put("boug", [BOUG], B + .4, .9, 1.7)
bank = jitter(-190, 290, -30, 160, 1.7); ph = rowphase(bank[:, 0], bank[:, 1]) % 1; bank = bank[(ph > .60) & (ph < .84) & clear_of(bank, .1)]; put("bank", SHRUBS[:3] + SHRUBS[3:4], bank, .4, .85, .1)
W = np.concatenate([jitter(-760, 1000, -420, 620, 7.5), jitter(-1200, 2600, 620, 1700, 17)]); d = coast(W[:, 0], W[:, 1]); dens = np.clip(.42 + 1.6 * fbm(W[:, 0] / 55, W[:, 1] / 55, 77), 0, 1); W = W[(d > 24) & ((bay(W[:, 0]) < .3) | (d > 74)) & (rng.random(len(W)) < dens * .75) & ~((np.abs(W[:, 0] - 40) < 300) & (W[:, 1] > -92) & (W[:, 1] < 280))]; W = W[clear_of(W, 1.5, False)]
put("scrub", SHRUBS[2:] + BUSH, W, .5, 1.5, .1); Fp = jitter(-1200, 2600, 285, 1700, 46); Fp = Fp[(coast(Fp[:, 0], Fp[:, 1]) > 60)]; Fp = Fp[clear_of(Fp, 3, False)]; put("wildtree", TREES[:2], Fp[rng.random(len(Fp)) < np.clip(.32 + 2.4 * fbm(Fp[:, 0] / 210, Fp[:, 1] / 210, 33), .04, .95)], .7, 1.7)
K = np.concatenate([jitter(-640, -190, -420, 300, 4.2), jitter(430, 1000, -420, -80, 4.2)]); d = coast(K[:, 0], K[:, 1]); K = K[(d > -9) & (d < 17) & (rng.random(len(K)) < .55) & (bay(K[:, 0]) < .55)]; put("rock", ROCKS, K, .7, 3.4, .35, .3)

# ---------------------------------------------------------------- light
SUN_AZ = math.radians(228) if IS_DAY else math.radians(238)   # over the water, to the south-west
el, bg = kit.sky("kloofendal_48d_partly_cloudy_puresky", SUN_AZ, 1.15, clip=3.0) if IS_DAY else kit.sky("kloofendal_48d_partly_cloudy_puresky", SUN_AZ, .95, (1.0, .87, .78), .95, clip=2.2)
sun = bpy.data.lights.new("sun", "SUN"); so = bpy.data.objects.new("sun", sun); col.objects.link(so)   # the scanned sky's own sun is clipped, so a lamp adds the missing direct light
sun.energy, sun.color, sun.angle = (4.6, (1, .93, .83), .01) if IS_DAY else (6.0, (1, .70, .45), .018); el = math.radians(42 if IS_DAY else 14); so.rotation_euler = Vector((math.cos(SUN_AZ) * math.cos(el), math.sin(SUN_AZ) * math.cos(el), math.sin(el))).to_track_quat("Z", "Y").to_euler()
kit.haze((.56, .66, .78) if IS_DAY else (.70, .655, .66), .62 if IS_DAY else .44, 550, 12000 if IS_DAY else 9000, .9, .8)

# ---------------------------------------------------------------- camera + render
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); col.objects.link(cam); scene.camera = cam; cam.data.clip_end = 60000; cam.data.clip_start = 1; cam.data.sensor_width = 36
def aim(pos, tgt, lens): cam.location = pos; cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y"); cam.data.lens = lens
r, cy = kit.cycles(WIDTH, int(WIDTH * 9 / 16), SPP, 5); scene.view_settings.exposure = float(os.environ.get("EXPO", .1 if IS_DAY else .55))
if MODE == "mask":  # flat colour = object index; feeds the clickable outlines
    m = bpy.data.materials.new("id"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); oi, e, o = t.nodes.new("ShaderNodeObjectInfo"), t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeOutputMaterial"); dv = t.nodes.new("ShaderNodeMath"); dv.operation = "DIVIDE"; dv.inputs[1].default_value = 255
    t.links.new(oi.outputs["Object Index"], dv.inputs[0]); t.links.new(dv.outputs[0], e.inputs[0]); t.links.new(e.outputs[0], o.inputs[0]); bpy.context.view_layer.material_override = m; bg.inputs[1].default_value = 0
    cy.samples = 1; cy.use_denoising = False; cy.pixel_filter_type = "BOX"; cy.filter_width = .01; scene.view_settings.view_transform = "Raw"; scene.view_settings.look = "None"; scene.view_settings.exposure = 0; r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "BW"; r.dither_intensity = 0
if MODE in ("still", "mask"):
    for nm in MULTI: aim(*VIEWS[nm]); r.filepath = os.path.join(OUT, nm + (".png" if MODE == "mask" else ".jpg")); bpy.ops.render.render(write_still=True)
else:
  for nm in MULTI:
    A, B = (VIEWS[k] for k in FLIGHTS[nm]); r.use_motion_blur = True; r.motion_blur_shutter = .75; pa, pb, ta, tb = map(Vector, (A[0], B[0], A[1], B[1])); mid = (ta + tb) / 2
    pol = lambda p_: ((p_ - mid).xy.length, math.atan2(p_.y - mid.y, p_.x - mid.x), p_.z); (ra, aa, za), (rb, ab, zb) = pol(pa), pol(pb); ab = aa + (ab - aa + math.pi) % (2 * math.pi) - math.pi
    for f in range(FLIGHT_FRAMES):  # orbit round the site, never through it
        t = f / (FLIGHT_FRAMES - 1); t = t * t * t * (t * (t * 6 - 15) + 10); a_ = aa + (ab - aa) * t; rr = ra + (rb - ra) * t; ps = Vector((mid.x + rr * math.cos(a_), mid.y + rr * math.sin(a_), za + (zb - za) * t + 26 * math.sin(math.pi * t)))
        q = cam.rotation_quaternion.copy(); aim(ps, ta.lerp(tb, t), A[2] + (B[2] - A[2]) * t)
        if f and q.dot(cam.rotation_quaternion) < 0: cam.rotation_quaternion.negate()
        cam.keyframe_insert("location", frame=f + 1); cam.keyframe_insert("rotation_quaternion", frame=f + 1); cam.data.keyframe_insert("lens", frame=f + 1)
    for f, v in ((1, True), (6, False), (18, True)): so.visible_glossy = v; so.keyframe_insert("visible_glossy", frame=f)   # mid-flight the low sun's glint on the sea smears into a white block
    scene.frame_start, scene.frame_end = 1, FLIGHT_FRAMES; r.filepath = os.path.join(OUT, nm + "_"); bpy.ops.render.render(animation=True)
print("DONE", MODE, NAME, "villas", len(VILLAS), "shrubs", len(S), "scrub", len(W), "trees", len(T), "sun el", round(math.degrees(el), 1))
