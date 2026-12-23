# Stand-in villa (ground floor) for the unit page and the 360 tour. Needs `python library.py` once first. Headless:
#   blender -b --factory-startup -P villa.py -- <pano|still> <name[,name]> <out dir> [width] [samples]
# Plan in metres: x 0..18 west to east, y 0..10 front (sea, south) to back. Matches js/plans.js.
import bpy, sys, os, ast, math, random
import numpy as np
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
argv = sys.argv[sys.argv.index("--") + 1:]
MODE, NAMES, OUT = argv[0], argv[1].split(","), argv[2]
WIDTH = int(argv[3]) if len(argv) > 3 else 1280
SPP = int(argv[4]) if len(argv) > 4 else 64
random.seed(3); rng = np.random.default_rng(3)

PANOS = {"entry": (11.6, 7.0, 1.6), "living": (10.6, 2.3, 1.6), "terrace": (11.2, -2.9, 1.6), "kitchen": (13.3, 5.4, 1.6), "bedroom": (4.6, 1.5, 1.6)}
STILLS = {  # position, target, lens, dusk?
    "living": ((13.9, 6.6, 1.45), (8.0, .6, 1.25), 21, True), "bedroom": ((5.7, .55, 1.4), (1.6, 5.0, 1.0), 21, False),
    "terrace": ((16.6, -10.6, 1.6), (8.8, -1.4, 1.5), 22, True), "stair": ((13.2, 4.6, 1.45), (8.4, 9.4, 1.75), 24, False),
    "kitchen": ((9.6, 2.2, 1.45), (16.4, 7.4, 1.25), 22, False), "pool": ((9.4, 1.7, 1.5), (12.4, -9.0, 1.1), 22, False)}
DUSK = MODE == "still" and STILLS[NAMES[0]][3]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene; col = scene.collection

# ------------------------------------------------------------ materials
class Mt:
    def __init__(s, name): s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.t.nodes.clear(); s.p = s.n("ShaderNodeBsdfPrincipled"); s.o = s.n("ShaderNodeOutputMaterial"); s.l(s.p.outputs[0], s.o.inputs[0])
    def n(s, k, **kw):
        nd = s.t.nodes.new(k); [setattr(nd, a, b) for a, b in kw.items()]; return nd
    def l(s, a, b): s.t.links.new(a, b)
    def coord(s, scale=(1, 1, 1), rot=(0, 0, 0)):
        g = s.n("ShaderNodeNewGeometry"); m = s.n("ShaderNodeMapping"); m.inputs["Scale"].default_value = scale; m.inputs["Rotation"].default_value = rot; s.l(g.outputs["Position"], m.inputs[0]); return m.outputs[0]
    def noise(s, sc, det, vec): n = s.n("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = sc; n.inputs["Detail"].default_value = det; s.l(vec, n.inputs["Vector"]); return n.outputs[0]
    def ramp(s, f, st):
        r = s.n("ShaderNodeValToRGB"); e = r.color_ramp.elements
        while len(e) < len(st): e.new(.5)
        for el, (p, c) in zip(e, st): el.position = p; el.color = (*c, 1)
        s.l(f, r.inputs[0]); return r.outputs[0]
    def bump(s, h, st, d=.02): b = s.n("ShaderNodeBump"); b.inputs["Strength"].default_value = st; b.inputs["Distance"].default_value = d; s.l(h, b.inputs["Height"]); s.l(b.outputs[0], s.p.inputs["Normal"])
    def set(s, **k):
        for a, b in k.items(): s.p.inputs[a.replace("_", " ")].default_value = (*b, 1) if isinstance(b, tuple) and len(b) == 3 else b
        return s
def plain(n, c, r=.6, **k): return Mt(n).set(Base_Color=c, Roughness=r, **k).m
def wood(n, a, b, scale=(1, 12, 12), r=.42):
    m = Mt(n); v = m.coord(scale); f = m.noise(1.6, 9, v); m.l(m.ramp(f, [(.3, a), (.7, b)]), m.p.inputs["Base Color"]); m.set(Roughness=r); m.bump(f, .12, .004); return m.m
def fabric(n, c, sc=260, st=.35):
    m = Mt(n); f = m.noise(sc, 3, m.coord()); d = tuple(x * .82 for x in c); m.l(m.ramp(f, [(.3, d), (.7, c)]), m.p.inputs["Base Color"]); m.set(Roughness=.95, Sheen_Weight=.25); m.bump(f, st, .003); return m.m
def tiles(n, a, b, w, h, gap=.004, r=.32, off=0.0):
    m = Mt(n); br = m.n("ShaderNodeTexBrick"); br.offset = off; m.l(m.coord(), br.inputs["Vector"])
    for k, v in (("Scale", 1), ("Brick Width", w), ("Row Height", h), ("Mortar Size", gap), ("Bias", 0)): br.inputs[k].default_value = v
    br.inputs["Color1"].default_value = (*a, 1); br.inputs["Color2"].default_value = (*b, 1); br.inputs["Mortar"].default_value = (*[x * .55 for x in a], 1)
    f = m.noise(1.3, 9, m.coord()); mx = m.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); mx.inputs[0].default_value = .5; m.l(br.outputs[0], mx.inputs[6]); m.l(m.ramp(f, [(.3, (.78, .76, .73)), (.7, (1, 1, 1))]), mx.inputs[7]); m.l(mx.outputs[2], m.p.inputs["Base Color"]); m.set(Roughness=r); return m.m
def emit(n, c, s): return plain(n, c, .5, Emission_Color=c, Emission_Strength=s)
def art(n, seed):
    m = Mt(n); v = m.coord((.9, .9, .9), (0, 0, seed)); w = m.n("ShaderNodeTexWave"); w.inputs["Scale"].default_value = .55; w.inputs["Distortion"].default_value = 7; w.inputs["Detail"].default_value = 2; m.l(v, w.inputs["Vector"])
    m.l(m.ramp(w.outputs[0], [(.0, (.045, .10, .11)), (.28, (.60, .20, .10)), (.52, (.80, .52, .30)), (.74, (.86, .78, .66)), (1, (.16, .30, .30))]), m.p.inputs["Base Color"]); m.set(Roughness=.85); return m.m
def leafm(n, a, b):
    m = Mt(n); oi = m.n("ShaderNodeObjectInfo"); c = m.ramp(oi.outputs["Random"], [(0, a), (1, b)]); m.l(c, m.p.inputs["Base Color"]); m.set(Roughness=.42)
    tr = m.n("ShaderNodeBsdfTranslucent"); m.l(c, tr.inputs[0]); mx = m.n("ShaderNodeMixShader"); mx.inputs[0].default_value = .3; m.l(m.p.outputs[0], mx.inputs[1]); m.l(tr.outputs[0], mx.inputs[2]); m.l(mx.outputs[0], m.o.inputs[0]); return m.m
def glass():
    m = Mt("glass"); t = m.n("ShaderNodeBsdfTransparent"); t.inputs[0].default_value = (.93, .97, .96, 1); g = m.n("ShaderNodeBsdfGlossy"); g.inputs["Roughness"].default_value = .01; lw = m.n("ShaderNodeLayerWeight"); f = m.n("ShaderNodeMath", operation="POWER"); f.inputs[1].default_value = 4; m.l(lw.outputs["Facing"], f.inputs[0]); f2 = m.n("ShaderNodeMath", operation="MULTIPLY_ADD"); f2.inputs[1].default_value = .6; f2.inputs[2].default_value = .035; m.l(f.outputs[0], f2.inputs[0]); mx = m.n("ShaderNodeMixShader"); m.l(f2.outputs[0], mx.inputs[0]); m.l(t.outputs[0], mx.inputs[1]); m.l(g.outputs[0], mx.inputs[2]); m.l(mx.outputs[0], m.o.inputs[0]); return m.m
def water(n, c, sc, st, emi=0):
    m = Mt(n); m.set(Base_Color=c, Roughness=.04, IOR=1.33); f = m.noise(sc, 3, m.coord()); m.bump(f, st, .05)
    if emi: m.set(Emission_Color=c, Emission_Strength=emi)
    return m.m
D = 1 if DUSK else 0; W = (1, .70, .42) if D else (1, .82, .62); ART = os.path.join(kit.LIB, "art"); P_ = kit.pbr; LIN, BOU = "rough_linen", "curly_teddy_natural"
X = dict(plaster=P_("plaster", "beige_wall_001", 2.6, "world", .30, 1.66, (1, .985, .955), .35, .006, (.55, 1), .07), white=P_("white", "white_stucco", 2.4, "world", 1, 1.03, (1, .985, .955), .3, .006, (.5, 1), .08), stonewall=P_("stonewall", "white_sandstone_blocks_02", 2.3, "world", .75, 1.12, None, 1, .03, (.5, 1), .1),
    floor=P_("floor", "marble_01", 3.3, "world", .55, 1.12, None, .15, .003, (.10, .62), .08), deck=P_("deck", "marble_01", 3.3, "world", .5, 1.14, None, .4, .006, (.45, 1), .16), stone=P_("stone", "marble_01", 7.5, "world", .35, 1.25, None, .05, .002, (.08, .5), .06),
    ceil=kit.boards(P_("ceil", "oak_veneer_01", 1.7, "world", .62, 1.42, None, .15, .002, (.45, .8), .05), 5.2, .15, .003, .13), oak=P_("oak", "oak_veneer_01", 1.5, "object", .62, 1.05, None, .15, .002, (.35, .75), .05), oakv=P_("oakv", "oak_veneer_01", 1.5, "world", .62, 1.05, None, .15, .002, (.35, .75), .05), walnut=P_("walnut", "walnut_veneer", 1.2, "object", .8, .62, None, .15, .002, (.3, .7), .05), teak=P_("teak", "teak_veneer", 1.1, "object", .62, .78, None, .2, .002, (.45, .9), .15),
    sofa=kit.cloth("sofa", BOU, .30, (1, .955, .88), .55, .86, 0, .9, .012), cush=kit.cloth("cush", LIN, .32, (.125, .19, .275), 0, 1.0), cush2=kit.cloth("cush2", LIN, .32, (.98, .93, .84), 0, 1.0), cush3=kit.cloth("cush3", LIN, .32, (.80, .61, .47), 0, 1.0), linen=kit.cloth("linen", LIN, .45, (1, .985, .95), 0, 1.22, 0, .3), throw=kit.cloth("throw", BOU, .25, (.13, .19, .27), 0, .95, 0, 1, .01), rug=kit.cloth("rug", BOU, .42, (.90, .84, .74), .35, .86, 0, 1, .02), curtain=kit.cloth("curtain", LIN, .5, (1, .975, .92), 0, 1.2, .4, .3), canvas=kit.cloth("canvas", LIN, .5, (1, .97, .90), 0, 1.15, .3),
    black=plain("black", (.018, .018, .02), .22), steel=plain("steel", (.62, .60, .57), .28, Metallic=1.0), bronze=plain("bronze", (.075, .055, .04), .42, Metallic=.75), pot=P_("pot", "white_stucco", .8, "object", .4, .82, (.92, .84, .74), .7, .01, (.6, 1), .25), glass=kit.glass("glass", (.955, .98, .97), .045), water=kit.clear_water(), pool=kit.basin("pool", (.20, .56, .58), .45 * D),
    art1=kit.painting("art1", os.path.join(ART, "art1.jpg")), art2=kit.painting("art2", os.path.join(ART, "art2.jpg")), led=emit("led", W, 3 + 5 * D), lamp=emit("lamp", (1, .78, .52), 4 + 4 * D), shade=emit("shade", (1, .80, .56), 1.6 + 1.6 * D), candle=emit("candle", (1, .5, .18), 9), soil=P_("soil", "coast_sand_01", 3.5, "world", .6, .95, None, .8, .05), sand=P_("sand", "aerial_sand", 7, "world", .5, 1.55, (1, .955, .87), .7, .1), roof=P_("roof", "white_stucco", 2.4, "world", 1, 1.0, (1, .985, .955), .3), ceramic=plain("ceramic", (.78, .74, .67), .28), book=plain("book", (.10, .15, .22), .7), book2=plain("book2", (.62, .50, .40), .7), pebble=P_("pebble", "aerial_sand", 1.5, "world", .3, 1.3, None, 1, .04))
MAT = X; from kit import node, mixc, ramp, noise, vec, tex
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "masterplan.py"), encoding="utf8").read()  # same sea and noise as the aerial views
exec(compile(ast.Module([n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name in ("sea_mat", "_hash", "vnoise", "fbm")], []), "shared", "exec"))

# ------------------------------------------------------------ geometry
def add(me, mat=None, loc=(0, 0, 0), rot=0, name="o"):
    o = bpy.data.objects.new(name, me); col.objects.link(o); o.location = loc; o.rotation_euler = (0, 0, rot) if isinstance(rot, (int, float)) else rot
    if mat: me.materials.clear(); me.materials.append(X[mat])
    return o
def hexa(p, mat, bev=0, soft=0, loc=(0, 0, 0), rot=0):
    me = bpy.data.meshes.new("b"); me.from_pydata(p, [], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]); o = add(me, mat, loc, rot)
    if bev: b = o.modifiers.new("b", "BEVEL"); b.width = bev; b.segments = 5 if bev > .02 else 2; me.polygons.foreach_set("use_smooth", [True] * 6); b.harden_normals = bev < .02
    if soft: s = o.modifiers.new("s", "SUBSURF"); s.levels = s.render_levels = 2
    return o
def box(x0, y0, z0, x1, y1, z1, mat, bev=0): return hexa([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], mat, bev)
def cb(c, s, mat, bev=.01, rot=0, soft=0): a, b, h = s[0] / 2, s[1] / 2, s[2] / 2; return hexa([(-a, -b, -h), (a, -b, -h), (a, b, -h), (-a, b, -h), (-a, -b, h), (a, -b, h), (a, b, h), (-a, b, h)], mat, bev, soft, c, rot)
def cushion(c, s, mat, rot=0, fold=.010):  # fold >= .02: a filled scatter cushion with a seam; less: a firm seat pad
    if fold < .02: return kit.crumple(cb(c, s, mat, min(s) * .30, rot, 1), fold, .16) if fold else cb(c, s, mat, min(s) * .30, rot, 1)
    n = 44; g = np.sin(np.linspace(-1, 1, n) * math.pi / 2); U, V = np.meshgrid(g, g); w, d, h = s; k = abs(hash((round(c[0], 2), round(c[1], 2), round(c[2], 2)))) % 97
    X_ = U * w / 2 * (1.04 - .09 * (1 - V ** 2) * np.abs(U)); Z_ = V * h / 2 * (1.04 - .09 * (1 - U ** 2) * np.abs(V)) - .012 * (1 - U ** 2); body = np.maximum(0, (1 - U ** 2) * (1 - V ** 2)) ** .42; full = 1 + .22 * np.maximum(0, -V)   # filling sinks to the bottom
    edge = 1 - body; a = np.arctan2(V, U); pleat = .0035 * edge * body * 4 * np.sin(a * 17 + 4 * fbm(U * 2 + k, V * 2, k)); q = []
    for sg in (-1, 1): Y_ = sg * (d * .60 * body * full + pleat + fold * .5 * body * fbm(U * 1.7 + k, V * 1.7 + sg * 3, k + 2)); q.append(np.stack([X_, Y_, Z_], -1).reshape(-1, 3))
    f = [(j_ * n + i_, j_ * n + i_ + 1, (j_ + 1) * n + i_ + 1, (j_ + 1) * n + i_) for j_ in range(n - 1) for i_ in range(n - 1)]; me = bpy.data.meshes.new("pillow"); me.from_pydata(np.concatenate(q).tolist(), [], f + [tuple(n * n + v for v in reversed(t)) for t in f]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); o = add(me, mat, c); o.rotation_euler = rot if isinstance(rot, (tuple, list)) else (0, 0, rot); return o
PROPS = {}
def prop(asset, obj_, loc, rot=0, scale=1):
    """Place one scanned object; repeated ones share their mesh."""
    if (asset, obj_) not in PROPS: PROPS[asset, obj_] = kit.load(asset, obj_)[0]
    o = PROPS[asset, obj_].copy(); col.objects.link(o); o.location = loc; o.rotation_euler = (0, 0, rot); o.scale = (scale,) * 3; return o
def picture(x0, y0, z0, x1, y1, z1, mat, frame="oakv", t=.035):
    """Framed canvas on a wall that faces +x (x0 == x1), -x, or -y (y0 == y1)."""
    q = [(x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1)]; me = bpy.data.meshes.new("pic"); me.from_pydata(q, [], [(0, 1, 2, 3)]); uv = me.uv_layers.new(); [setattr(uv.data[i], "uv", u) for i, u in enumerate(((0, 0), (1, 0), (1, 1), (0, 1)))]; add(me, mat)
    if x0 == x1: a, b = sorted((y0, y1)); [box(x0 - .02, *r[:2], x0 + .02, *r[2:], frame, .004) for r in ((a - t, z0 - t, b + t, z0), (a - t, z1, b + t, z1 + t), (a - t, z0, a, z1), (b, z0, b + t, z1))]
    else: a, b = sorted((x0, x1)); [box(r[0], y0 - .02, r[1], r[2], y0 + .02, r[3], frame, .004) for r in ((a - t, z0 - t, b + t, z0), (a - t, z1, b + t, z1 + t), (a - t, z0, a, z1), (b, z0, b + t, z1))]
def drape(cx, cy, z, w, l, drop, mat, amp=.018, seed=1, hang_front=True):
    """Bedding: a sheet over a box edge with soft irregular folds. Head end (+y) stays flat."""
    n, m = 130, 130; u = np.linspace(-w / 2 - drop, w / 2 + drop, n); v = np.linspace(-l / 2 - (drop if hang_front else 0), l / 2, m); U, V = np.meshgrid(u, v); e = .05
    ox = np.maximum(0, np.abs(U) - w / 2); oy = np.maximum(0, -V - l / 2); Xs = np.sign(U) * np.minimum(np.abs(U), w / 2 + e * (1 - np.exp(-ox / e))); Ys = np.maximum(V, -l / 2 - e * (1 - np.exp(-oy / e))); Z = z - np.maximum(0, np.maximum(ox, oy) - e * .4)
    f = fbm(U * 2.1 + seed, V * 3.3, seed, 5) + .5 * np.abs(fbm(U * 5 + V * 2, V * 4 - U * 3, seed + 9, 4)); side = np.minimum(1, np.maximum(ox, oy) / .12); wave_ = .011 * np.sin((V * 13 if True else V) + 3 * fbm(U, V, seed + 3)) * (ox > 0) + .011 * np.sin(U * 12 + 2) * (oy > 0)
    Xs = Xs + np.sign(U) * wave_ * side * (ox > 0); Ys = Ys - wave_ * side * (oy > 0); Z = Z + amp * 2.2 * f * (1 - side) + .004 * np.sin(U * 9) * (1 - side)
    me = bpy.data.meshes.new("drape"); me.from_pydata(np.stack([Xs, Ys, Z], -1).reshape(-1, 3).tolist(), [], [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(m - 1) for i in range(n - 1)]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); o = add(me, mat, (cx, cy, 0)); q = o.modifiers.new("t", "SOLIDIFY"); q.thickness = .02; return o
def lathe(c, prof, mat, n=36, rot=0, sx=1):
    v = [(r * math.cos(a) * sx, r * math.sin(a), z) for r, z in prof for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]; f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(prof) - 1) for j in range(n)] + [tuple(range(n))[::-1], tuple(range((len(prof) - 1) * n, len(prof) * n))]
    me = bpy.data.meshes.new("l"); me.from_pydata(v, [], f); me.polygons.foreach_set("use_smooth", [True] * (len(f) - 2) + [False] * 2); return add(me, mat, c, rot)
def cyl(c, r, h, mat, n=32): return lathe(c, [(r, 0), (r, h)], mat, n)
def light(kind, loc, e, color=W, size=.1, rot=(0, 0, 0), **k):
    l = bpy.data.lights.new("l", kind); l.energy = e; l.color = color
    if kind == "AREA": l.size = size
    elif kind != "SUN": l.shadow_soft_size = size
    for a, b in k.items(): setattr(l, a, b)
    o = bpy.data.objects.new("l", l); col.objects.link(o); o.location = loc; o.rotation_euler = rot; o.visible_camera = False; return o
rz = lambda y: 3.45 + (7.8 - y) * .10            # underside of the pitched roof
def wally(x, y0, y1, t, mat="plaster", z0=0): return hexa([(x, y0, z0), (x + t, y0, z0), (x + t, y1, z0), (x, y1, z0), (x, y0, rz(y0)), (x + t, y0, rz(y0)), (x + t, y1, rz(y1)), (x, y1, rz(y1))], mat)

def kit_plane(x0, y0, x1, y1, z): me = bpy.data.meshes.new("p"); me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)]); return me
# shell
box(-.3, 0, -.3, 18.3, 10.3, 0, "floor"); box(-1.6, -4.3, -.32, 19.6, 0, -.02, "deck"); box(-1.6, -11.2, -.32, 6.4, -4.3, -.02, "deck"); box(15.6, -11.2, -.32, 19.6, -4.3, -.02, "deck")
box(6.4, -4.9, -.32, 15.6, -4.3, -.02, "deck"); box(6.4, -10.9, -1.6, 15.6, -4.9, -1.45, "pool"); box(6.4, -10.9, -1.45, 6.42, -4.9, -.05, "pool"); box(15.58, -10.9, -1.45, 15.6, -4.9, -.05, "pool"); box(6.4, -4.92, -1.45, 15.6, -4.9, -.05, "pool"); box(6.4, -11.2, -1.45, 15.6, -10.9, -.085, "pool"); add(kit_plane(6.4, -11.19, 15.6, -4.9, -.075), "water"); box(-1.6, -11.2, -9, 19.6, -4.95, -1.62, "white"); box(-1.6, -11.25, -3, 6.4, -4.95, -.33, "white"); box(15.6, -11.25, -3, 19.6, -4.95, -.33, "white"); box(-1.6, -4.95, -9, 19.6, 10.3, -.33, "white"); box(6.4, -11.32, -3, 15.6, -11.2, -.12, "white")
wally(-.3, 0, .9, .3); wally(-.3, 4.5, 10.3, .3); hexa([(-.3, .9, 0), (0, .9, 0), (0, 4.5, 0), (-.3, 4.5, 0), (-.3, .9, .35), (0, .9, .35), (0, 4.5, .35), (-.3, 4.5, .35)], "plaster"); hexa([(-.3, .9, 2.9), (0, .9, 2.9), (0, 4.5, 2.9), (-.3, 4.5, 2.9), (-.3, .9, rz(.9)), (0, .9, rz(.9)), (0, 4.5, rz(4.5)), (-.3, 4.5, rz(4.5))], "plaster")
box(-.18, .9, .35, -.16, 4.5, 2.9, "glass"); [box(-.22, y - .03, .35, -.10, y + .03, 2.9, "oakv") for y in (.93, 2.1, 3.3, 4.47)]
wally(18, 0, 1.0, .3); wally(18, 5.0, 10.3, .3); box(18.12, 1, 0, 18.14, 5, 3.0, "glass"); hexa([(18, 1, 3.0), (18.3, 1, 3.0), (18.3, 5, 3.0), (18, 5, 3.0), (18, 1, rz(1)), (18.3, 1, rz(1)), (18.3, 5, rz(5)), (18, 5, rz(5))], "plaster"); [box(18.08, y - .03, 0, 18.2, y + .03, 3.0, "oakv") for y in (1.03, 3, 4.97)]
box(-.3, 10, 0, 6.2, 10.3, 3.6, "plaster"); box(6.2, 10, 0, 11.7, 10.3, 6.8, "plaster"); box(11.7, 10, 2.6, 13.1, 10.3, 3.6, "plaster"); box(13.1, 10, 0, 18.3, 10.3, 3.6, "plaster")
box(11.72, 10.08, 0, 13.08, 10.16, 2.58, "oakv", .01); box(12.86, 10.0, .85, 12.9, 10.06, 1.75, "bronze", .01)      # entry door
wally(6.2, 0, 5.2, .24); wally(6.2, 6.3, 7.8, .24); hexa([(6.2, 5.2, 2.5), (6.44, 5.2, 2.5), (6.44, 6.3, 2.5), (6.2, 6.3, 2.5), (6.2, 5.2, rz(5.2)), (6.44, 5.2, rz(5.2)), (6.44, 6.3, rz(6.3)), (6.2, 6.3, rz(6.3))], "plaster"); box(6.2, 7.8, 0, 6.44, 10, 6.8, "plaster")
box(0, 5.2, 0, 4.7, 5.4, 3.75, "plaster"); box(5.7, 5.2, 0, 6.2, 5.4, 3.75, "plaster"); box(4.7, 5.2, 2.5, 5.7, 5.4, 3.75, "plaster"); box(4.7, 5.28, 0, 5.7, 5.32, 2.5, "oakv")
def slab(x0, x1, y0, y1):
    hexa([(x0, y0, rz(y0)), (x1, y0, rz(y0)), (x1, y1, rz(y1)), (x0, y1, rz(y1)), (x0, y0, rz(y0) + .1), (x1, y0, rz(y0) + .1), (x1, y1, rz(y1) + .1), (x0, y1, rz(y1) + .1)], "ceil")
    hexa([(x0 - .1, y0 - .1, rz(y0) + .1), (x1 + .1, y0 - .1, rz(y0) + .1), (x1 + .1, y1, rz(y1) + .1), (x0 - .1, y1, rz(y1) + .1), (x0 - .1, y0 - .1, rz(y0) + .34), (x1 + .1, y0 - .1, rz(y0) + .34), (x1 + .1, y1, rz(y1) + .34), (x0 - .1, y1, rz(y1) + .34)], "roof")
slab(-1.2, 19.2, -4.0, 7.8); slab(-1.2, 6.3, 7.8, 10.4); slab(11.4, 19.2, 7.8, 10.4)
box(6.44, 7.62, 3.46, 11.4, 7.8, 6.8, "plaster"); box(11.4, 7.62, 3.4, 11.6, 10, 6.8, "plaster"); [box(x, 7.6, 6.75, x + .12, 10.1, 6.95, "oak") for x in np.linspace(6.6, 11.3, 6)]   # stair light-well, open to the sky
for x in (.1, 6.32, 12.2, 17.9):  # timber structure
    hexa([(x - .11, -4, rz(-4) - .30), (x + .11, -4, rz(-4) - .30), (x + .11, 7.6, rz(7.6) - .30), (x - .11, 7.6, rz(7.6) - .30), (x - .11, -4, rz(-4)), (x + .11, -4, rz(-4)), (x + .11, 7.6, rz(7.6)), (x - .11, 7.6, rz(7.6))], "oak"); box(x - .15, -3.82, -.02, x + .15, -3.52, rz(-3.6) - .3, "white", .012)
box(0, -.06, rz(0) - .34, 18, .16, rz(0) - .02, "oak")
for a, b in ((0, 1.55), (4.7, 6.2), (6.44, 8.0), (16.4, 18)): box(a, .02, .04, b, .04, rz(0) - .36, "glass"); [box(x - .035, -.02, 0, x + .035, .08, rz(0) - .34, "bronze") for x in (a + .035, b - .035)]; box(a, -.02, 0, b, .08, .05, "bronze")
for i in range(9): box(15.2 + i * .13 - 14.2 + 16.0, .3, 0, 15.2 + i * .13 - 14.2 + 16.05, .42, rz(.4) - .1, "oakv")
box(.02, 5.12, 3.5, 6.1, 5.18, 3.54, "led"); box(6.46, .1, 3.52, 6.5, 7.6, 3.56, "led")

# stair: floating oak treads rising west along the back wall
for i in range(15):
    x = 11.0 - i * .285; z = .19 + i * .205; box(x - .34, 8.42, z - .07, x, 9.75, z, "oak", .008); box(x - .30, 8.5, z - .078, x - .27, 9.7, z - .071, "led")
hexa([(10.95, 8.5, .02), (10.95, 8.58, .02), (6.75, 8.58, 3.02), (6.75, 8.5, 3.02), (10.95, 8.5, .20), (10.95, 8.58, .20), (6.75, 8.58, 3.2), (6.75, 8.5, 3.2)], "bronze")
hexa([(11.0, 8.40, 1.05), (11.0, 8.44, 1.05), (6.7, 8.44, 4.13), (6.7, 8.40, 4.13), (11.0, 8.40, 1.12), (11.0, 8.44, 1.12), (6.7, 8.44, 4.2), (6.7, 8.40, 4.2)], "oak"); [box(10.98 - i * .57, 8.41, .1 + i * .41, 10.995 - i * .57, 8.43, 1.09 + i * .41, "bronze") for i in range(8)]
picture(9.35, 9.96, 1.45, 10.85, 9.96, 3.03, "art2")

# living
cb((9.5, 4.0, .012), (5.4, 4.3, .024), "rug", .008)
def sofa_run(x0, y0, x1, y1): cb(((x0 + x1) / 2, (y0 + y1) / 2, .21), (x1 - x0, y1 - y0, .26), "sofa", .07); cb(((x0 + x1) / 2, (y0 + y1) / 2, .04), (x1 - x0 - .2, y1 - y0 - .2, .08), "walnut", .01)
sofa_run(7.1, 4.95, 11.5, 6.0); sofa_run(7.1, 2.7, 8.2, 4.95)
for i in range(3): cushion((8.75 + i * 1.1, 5.40, .44), (1.08, 1.02, .24), "sofa"); cushion((8.75 + i * 1.1, 5.86, .72), (1.06, .30, .52), "sofa", (-.14, 0, 0))
cushion((7.66, 5.40, .44), (1.06, 1.02, .24), "sofa"); cushion((7.72, 3.85, .44), (1.02, 2.15, .24), "sofa"); cushion((7.24, 3.95, .72), (.30, 2.0, .52), "sofa", (0, .14, 0)); cushion((7.62, 5.86, .72), (1.0, .30, .52), "sofa", (-.14, 0, 0))
for x, y, m, r in ((8.0, 5.60, "cush", .3), (8.45, 5.55, "cush2", -.1), (9.7, 5.62, "cush3", -.2), (10.9, 5.6, "cush", -.25), (7.52, 3.2, "cush2", 1.4), (7.5, 4.2, "cush", 1.7), (7.55, 3.65, "cush3", 1.5)): cushion((x, y, .77), (.50, .17, .48), m, (-.32 if y > 5 else 0, 0 if y > 5 else .0, r), .02)
drape(11.15, 5.35, .60, .42, .9, .20, "throw", .02, 5)
def blob(c, r, h, mat, seed):  # low round-edged table
    n = 72; q = np.random.default_rng(seed).uniform(0, 6.28, 3); rad = [r * (1 + .09 * math.sin(2 * a + q[0]) + .05 * math.sin(3 * a + q[1])) for a in np.linspace(0, 6.283, n, endpoint=False)]
    pr = [(.70, 0), (.74, h * .4), (.86, h * .78), (.985, h * .83), (1.0, h * .88), (1.0, h * .96), (.985, h)]; v = [(rad[j] * k * math.cos(j * 6.283 / n), rad[j] * k * math.sin(j * 6.283 / n) * .78, z) for k, z in pr for j in range(n)]; L_ = len(pr) - 1
    f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(L_) for j in range(n)] + [tuple(range(L_ * n, (L_ + 1) * n))]; me = bpy.data.meshes.new("t"); me.from_pydata(v, [], f); me.polygons.foreach_set("use_smooth", [True] * (L_ * n) + [False]); add(me, mat, c, .5)
blob((9.75, 3.75, .02), .80, .34, "walnut", 1); blob((10.72, 3.05, .02), .46, .44, "stone", 5)
cb((9.52, 3.86, .375), (.34, .25, .03), "book", .003, .3); cb((9.53, 3.86, .405), (.29, .21, .028), "book2", .003, .15); prop("ceramic_vase_02", "ceramic_vase_02", (9.98, 3.62, .36), .6); prop("wooden_bowl_01", "wooden_bowl_01", (10.72, 3.05, .46), 0, .95)
def armchair(x, y, r, out=False):
    if not out: return prop("modern_arm_chair_01", "modern_arm_chair_01", (x, y, 0), r + CH)
    M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(r, 4, "Z"); P = lambda a, b, c: tuple(M @ Vector((a, b, c))); fr = "teak"
    for sx in (-.38, .38):
        cb(P(sx, -.33, .30), (.045, .05, .60), fr, .012, r); cb(P(sx, .36, .36), (.045, .05, .72), fr, .012, r); cb(P(sx, .02, .60), (.065, .80, .035), fr, .015, r)
    [cb(P(0, q, .29), (.74, .06, .03), fr, .008, r) for q in (-.30, -.1, .1, .30)]; [cb(P(q, .38, .56), (.04, .02, .44), fr, .006, (-.2, 0, r)) for q in (-.25, -.08, .08, .25)]; cushion(P(0, -.02, .40), (.68, .68, .17), "cush2", r); cushion(P(0, .30, .70), (.66, .18, .48), "cush2", (-.22, 0, r))
CH = 0.0
armchair(12.25, 3.1, -1.75); armchair(11.5, 1.45, -2.6)
picture(6.47, 2.55, 1.25, 6.47, 4.85, 2.75, "art1"); 
prop("ceramic_vase_01", "ceramic_vase_01", (6.95, 1.75, .48), 1); cyl((6.95, 1.75, 0), .23, .48, "stone")
def branches(x, y, z, s_=.9, r=0): return prop("searsia_lucida", "searsia_lucida_f_LOD0", (x, y, z), r, s_)

# dining + kitchen
cb((15.7, 3.0, .73), (1.15, 2.9, .06), "walnut", .02); [cb((15.7, y, .36), (.62, .12, .70), "walnut", .03) for y in (2.0, 4.0)]
def chair(x, y, r):  # barrel chair on slim legs
    M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(r, 4, "Z"); P = lambda a, b, c: tuple(M @ Vector((a, b, c))); [cyl(P(a, b, 0), .014, .43, "walnut", 10) for a in (-.19, .19) for b in (-.18, .18)]; n = 25; A = np.linspace(math.radians(-14), math.radians(194), n); v = []
    for a in A:
        k = math.sin(max(0, min(math.pi, a))); top = .66 + .13 * k
        for rad, z in ((.235, .40), (.285, .40), (.30, top), (.255, top)): v.append((rad * math.cos(a) * 1.02, rad * math.sin(a), z))
    f = [(i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j) for i in range(n - 1) for j in range(4)] + [(3, 2, 1, 0), tuple(range((n - 1) * 4, n * 4))]; me = bpy.data.meshes.new("ch"); me.from_pydata(v, [], f); me.polygons.foreach_set("use_smooth", [True] * len(f)); o = add(me, "sofa" if y > 0 else "cush2", (x, y, 0), r); q = o.modifiers.new("b", "BEVEL"); q.width = .02; q.segments = 3; q.angle_limit = .6; cushion(P(0, .0, .45), (.47, .46, .10), "sofa" if y > 0 else "cush2", r, .004)
for y in (2.05, 3.0, 3.95): chair(14.85, y, 1.571); chair(16.55, y, -1.571)
for y in (2.05, 3.0, 3.95): [(lathe((x, y, .76), [(.09, 0), (.125, .006), (.14, .018), (.136, .02), (.09, .010)], "ceramic", 40), lathe((x + (.17 if x < 15.7 else -.17), y + .13, .76), [(.030, 0), (.004, .006), (.004, .08), (.034, .11), (.036, .16), (.030, .21)], "glass", 24)) for x in (15.40, 16.0)]
prop("ceramic_vase_04", "ceramic_vase_04", (15.7, 2.55, .76)); prop("wooden_bowl_01", "wooden_bowl_01", (15.7, 3.45, .76), 1)
def pendant(x, y, z, r):  # spun plaster dome on a thin cable
    lathe((x, y, z), [(.03, r * .62), (r * .30, r * .60), (r * .62, r * .48), (r * .88, r * .24), (r, 0), (r * .975, 0), (r * .86, r * .22), (r * .60, r * .45), (r * .28, r * .565), (.02, r * .58)], "white", 56); cyl((x, y, z + r * .6), .004, rz(y) - z - r * .6, "bronze", 8); cyl((x, y, rz(y) - .03), .05, .03, "bronze", 24); lathe((x, y, z + r * .22), [(.01, 0), (.045, .03), (.045, .06), (.01, .10)], "lamp", 20); light("POINT", (x, y, z + r * .1), 16 + 22 * D, size=.06)
pendant(15.7, 3.0, 1.78, .52); [pendant(x, 7.2, 1.98, .19) for x in (14.7, 15.7, 16.7)]
box(14.1, 6.75, 0, 17.3, 7.75, .86, "oakv"); [box(14.1 + i * .05, 6.725, .06, 14.13 + i * .05, 6.76, .86, "oakv", .004) for i in range(64)]; box(14.02, 6.55, .86, 17.38, 7.8, .92, "stone", .006); box(14.02, 6.55, 0, 14.08, 7.8, .86, "stone"); box(17.32, 6.55, 0, 17.38, 7.8, .86, "stone")
box(13.5, 9.35, 0, 18, 10, .88, "oakv"); box(13.5, 9.32, .88, 16.8, 10, .92, "stone"); box(13.5, 9.97, .92, 16.8, 10, 1.55, "stone"); box(13.5, 9.6, 1.55, 16.8, 10, 2.75, "oakv"); box(13.55, 9.62, 1.525, 16.75, 9.66, 1.545, "led"); box(16.8, 9.32, 0, 18, 10, 2.75, "oakv"); box(16.95, 9.30, .75, 17.6, 9.33, 1.35, "black", .005); box(16.95, 9.30, 1.42, 17.6, 9.33, 1.95, "black", .005); box(14.6, 9.4, .921, 15.4, 9.85, .926, "black")
for x in np.arange(13.5, 18, .6): box(x - .003, 9.342, 0, x + .003, 9.352, .88, "black"); box(x - .003, 9.592 if x < 16.8 else 9.312, 1.55, x + .003, 9.602 if x < 16.8 else 9.322, 2.75, "black")
cyl((15.2, 7.45, .92), .014, .36, "steel", 12); box(15.186, 7.25, 1.27, 15.214, 7.46, 1.295, "steel", .006); prop("ceramic_vase_04", "ceramic_vase_04", (14.5, 7.15, .92)); branches(14.5, 7.15, 1.10, .85); prop("wooden_bowl_01", "wooden_bowl_01", (16.75, 7.25, .92), .4); prop("wicker_basket_01", "wicker_basket_01", (13.9, 9.7, .92), .2); [cyl((16.2 + i * .13, 9.72, .92), .045, .16 + .03 * (i % 2), "ceramic", 24) for i in range(3)]
for x in (14.7, 15.7, 16.7): cyl((x, 6.25, .62), .19, .05, "cush2"); [cyl((x + .13 * math.cos(a), 6.25 + .13 * math.sin(a), 0), .013, .62, "walnut", 8) for a in (.8, 2.4, 3.9, 5.5)]; lathe((x, 6.25, .24), [(.17, 0), (.17, .012)], "bronze", 20)

# primary bedroom
cb((3.1, 3.3, .012), (4.3, 3.1, .024), "rug", .008); box(.9, 5.10, 0, 5.3 - .75, 5.19, 1.35, "oakv"); [box(.9 + i * .1, 5.075, 0, .93 + i * .1, 5.10, 1.35, "oakv") for i in range(37)]
cb((2.7, 4.0, .16), (2.12, 2.2, .20), "oak", .02); cb((2.7, 4.0, .40), (1.96, 2.08, .30), "linen", .07); drape(2.7, 3.78, .575, 2.0, 1.66, .34, "linen", .022, 2); drape(2.7, 3.22, .615, 2.04, .56, .30, "throw", .015, 7, False)
for x in (2.2, 3.2): cushion((x, 4.86, .78), (.78, .20, .50), "linen", (-.35, 0, 0), .035); cushion((x + .02, 4.66, .73), (.66, .18, .42), "cush2", (-.45, 0, .05), .03)
cushion((2.7, 4.46, .70), (.60, .15, .32), "cush", (-.5, 0, 0), .02); cushion((2.7, 2.55, .41), (1.7, .46, .12), "sofa", 0, .006); [cb((x, 2.55, .18), (.05, .40, .36), "oak", .01) for x in (2.0, 3.4)]
for x in (1.2, 4.2): cb((x, 4.82, .27), (.58, .44, .40), "oak", .015); cb((x, 4.597, .27), (.54, .004, .003), "black", 0); lathe((x, 4.84, .47), [(.085, 0), (.105, .05), (.095, .20), (.03, .27)], "pot", 48); lathe((x, 4.84, .74), [(.19, 0), (.155, .24), (.150, .24), (.185, 0)], "shade", 48); light("POINT", (x, 4.84, .86), 5 + 12 * D, size=.08)
cb((1.05, 4.70, .485), (.19, .14, .02), "book2", .002, .3); armchair(1.0, 1.75, 2.35); cyl((1.75, 1.15, 0), .20, .42, "stone", 48); [prop("potted_plant_04", "potted_plant_04_" + q, (1.75, 1.15, .42)) for q in ("pot", "plant", "ground", "dirt")]
def curtain(x0, y0, x1, y1, h):
    n = 90; L_ = math.hypot(x1 - x0, y1 - y0); ux, uy = (x1 - x0) / L_, (y1 - y0) / L_; w = [.05 * math.sin(i * L_ / n * 44) + .015 * math.sin(i * .9) for i in range(n + 1)]
    v = [(x0 + ux * L_ * i / n - uy * w[i], y0 + uy * L_ * i / n + ux * w[i], z) for z in (.02, h) for i in range(n + 1)]; me = bpy.data.meshes.new("c"); me.from_pydata(v, [], [(i, i + 1, i + n + 2, i + n + 1) for i in range(n)]); me.polygons.foreach_set("use_smooth", [True] * n); add(me, "curtain")
curtain(.2, .28, 1.3, .28, 3.8); curtain(5.1, .28, 6.05, .28, 3.8); curtain(.14, .3, .14, .85, 3.2); curtain(.14, 4.45, .14, 5.0, 3.2)
picture(6.18, 3.0, 1.2, 6.18, 1.7, 2.57, "art2")

# terrace
armchair(8.4, -1.7, .5, True); armchair(10.1, -1.6, -.45, True); cyl((9.25, -2.0, -.02), .30, .38, "stone")
def lounger(x, y): cb((x, y, .20), (.72, 2.0, .06), "teak", .01); [cb((x + a, y + b, .08), (.06, .06, .18), "teak", .008) for a in (-.3, .3) for b in (-.8, .8)]; cushion((x, y - .3, .30), (.70, 1.35, .13), "cush2"); cushion((x, y + .68, .50), (.70, .78, .13), "cush2", (.62, 0, 0)); cushion((x, y + .82, .70), (.44, .24, .13), "cush", (.62, 0, 0))
def parasol(x, y):
    n = 8; A = np.linspace(0, 6.283, n, endpoint=False) + .39; v = [(0, 0, 2.95)] + [(1.6 * math.cos(a), 1.6 * math.sin(a), 2.38) for a in A] + [(1.6 * math.cos(a), 1.6 * math.sin(a), 2.22) for a in A]; me = bpy.data.meshes.new("ps"); me.from_pydata(v, [], [(0, i + 1, (i + 1) % n + 1) for i in range(n)] + [(i + 1, i + 1 + n, (i + 1) % n + 1 + n, (i + 1) % n + 1) for i in range(n)]); add(me, "canvas", (x, y, 0)); cyl((x, y, 0), .028, 2.95, "teak", 16); cyl((x, y, 0), .30, .07, "stone", 40)
    for a in A: hexa([(.02, -.01, 2.90), (1.56, -.01, 2.36), (1.56, .01, 2.36), (.02, .01, 2.90), (.02, -.01, 2.92), (1.56, -.01, 2.38), (1.56, .01, 2.38), (.02, .01, 2.92)], "teak", 0, 0, (x, y, 0), a)
parasol(3.8, -6.6); parasol(17.65, -6.0)
lounger(17.0, -6.4); lounger(18.3, -6.4); lounger(3.0, -7.0); lounger(4.6, -7.0)
cb((3.2, -2.1, .72), (2.2, 1.0, .05), "teak", .01); [cb((x, -2.1, .35), (.08, .8, .70), "teak", .01) for x in (2.3, 4.1)]; [chair(x, y, r) for x in (2.6, 3.8) for y, r in ((-2.95, 3.1416), (-1.25, 0))]
for x, y in ((6.0, -4.5), (6.05, -4.1), (15.9, -4.5), (7.3, -.5), (16.0, -.5)): h = .30 + .12 * random.random(); [cb((x + a, y + b, h / 2 - .02), (.014, .014, h), "bronze", 0) for a in (-.09, .09) for b in (-.09, .09)]; cb((x, y, h - .01), (.21, .21, .02), "bronze", 0); cyl((x, y, 0), .035, .13, "candle", 12)

# downlights
for x, y in [(x, y) for x in (8, 10.6, 13.6, 16.8) for y in (1.2, 4.6)] + [(1.6, 1.6), (4.6, 1.6), (3, 3.6), (12.4, 7.0), (9, -2), (14, -2), (3, -2)]:
    z = rz(y) - .006; cyl((x, y, z - .012), .045, .014, "lamp", 20); light("SPOT", (x, y, z - .05), 28 + 42 * D, size=.04, spot_size=1.75, spot_blend=.9)
light("AREA", (3, 8, 3.3), 30, (1, .93, .85), 2.0); light("AREA", (12, 4.5, 3.3), 45 if D else 130, (1, .93, .85), 4.5); light("AREA", (3, 3, 3.3), 26 if D else 75, (1, .93, .85), 2.6); light("AREA", (9, 8.8, 6.6), 90 if not D else 40, (1, .93, .85), 1.8, scale=(1, 1, 1)) if False else light("AREA", (9, 8.8, 6.6), 70 if not D else 40, (1, .93, .85), 1.8)

# ------------------------------------------------------------ garden, beach and sea
SEA = -7.6; shore = lambda x: -92 - 20 * np.exp(-((np.asarray(x, float) - 40) / 90.0) ** 2) + 9 * np.sin(np.asarray(x, float) / 60.0)
def ground(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float); d = y - shore(x); front = np.clip((-11.3 - y) / 30, 0, 1); dune = SEA + 2.6 * np.clip(d / 34, -.5, 1) + 1.4 * fbm(x / 13, y / 13, 4) * np.clip(d / 30, 0, 1); z = np.where(y > -11.3, -.55, (1 - front) * -1.5 + front * dune); side = np.clip(np.maximum(-1.6 - x, x - 19.6) / 6, 0, 1); return z + .5 * fbm(x / 9, y / 9, 6) * side * (y > -45) + np.maximum(0, y - 14) * .07
gx = np.unique(np.concatenate([np.linspace(-420, -30, 60), np.linspace(-30, 50, 170), np.linspace(50, 460, 60)])); gy = np.unique(np.concatenate([np.linspace(-150, -60, 80), np.linspace(-60, 30, 170), np.linspace(30, 260, 30)])); U_, V_ = np.meshgrid(gx, gy); Z_ = ground(U_, V_); inside_ = (U_ > -1.5) & (U_ < 19.5) & (V_ > -11.2) & (V_ < 10.2); Z_[inside_] = -3.2; nx = len(gx)
me = bpy.data.meshes.new("g"); me.from_pydata(np.stack([U_, V_, Z_], -1).reshape(-1, 3).tolist(), [], [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(len(gy) - 1) for i in range(nx - 1)]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); add(me, "sand")
[box(*q, "white", .02) for q in ((-9.2, -14, -2, -8.95, 14, 1.25), (27.0, -14, -2, 27.25, 14, 1.25), (-9.2, 14, -2, 9.8, 14.25, 1.5), (15.2, 14, -2, 27.25, 14.25, 1.5))]; box(10.6, 10.3, -.6, 14.2, 22, -.03, "deck")
PM = [kit.leaf_mat("palmleaf", (.050, .085, .022), (.095, .125, .038)), kit.leaf_mat("palmdry", (.21, .145, .075), (.30, .21, .11), .2), P_("palmtrunk", "walnut_veneer", .7, val=.62, sat=.4, dirt=.4, bump=1, depth=.03)]
PALMS = [bpy.data.objects.new(f"palm{q}", kit.palm(q, h_, PM, 40, 64)) for q, h_ in ((5, 7.4), (6, 5.6), (7, 9.0))]
TREES = kit.load("island_tree_02", "island_tree_02_LOD1") + kit.load("tree_small_02", "tree_small_02_LOD1"); SHR = kit.load("searsia_lucida", "searsia_lucida_a_LOD1", "searsia_lucida_c_LOD1", "searsia_lucida_d_LOD1", "searsia_lucida_e_LOD1"); DID = kit.load("didelta_spinosa", "didelta_spinosa_medium_LOD1", "didelta_spinosa_small_LOD1"); FLO = kit.load("periwinkle_plant", "periwinkle_plant_01_LOD1", "periwinkle_plant_02_LOD1"); RK = kit.load("namaqualand_boulder_02", "namaqualand_boulder_02_LOD2")
for o_ in DID: kit.regrade(o_, .5, .62, .55)
for o_ in TREES + SHR: kit.regrade(o_, .505 if o_ in TREES else .52, .95 if o_ in TREES else .80, .95 if o_ in TREES else .68)
BO = SHR[1].copy(); BO.data = SHR[1].data.copy(); BO.name = "bougainvillea"
for i, m in enumerate(BO.data.materials):
    if m and "leaves" in m.name: BO.data.materials[i] = kit.leaf_mat("bracts", (.42, .030, .13), (.55, .07, .22), .4)
glib = bpy.data.collections.new("glib"); R2 = np.random.default_rng(11)
def put(name, srcs, P, lo, hi, tilt=.05, sink=.03):
    P = np.asarray(P, float); k = R2.integers(0, len(srcs), len(P)); s_ = R2.uniform(lo, hi, len(P)); Q = np.stack([P[:, 0], P[:, 1], ground(P[:, 0], P[:, 1])], -1)
    for j, src_ in enumerate(srcs): kit.scatter(f"{name}{j}", src_, Q[k == j], s_[k == j], R2, col, glib, tilt, sink)
def area(x0, x1, y0, y1, st, keep=1.0): gx_, gy_ = np.meshgrid(np.arange(x0, x1, st), np.arange(y0, y1, st)); P = np.stack([gx_.ravel(), gy_.ravel()], -1); P = P + R2.uniform(-.45, .45, P.shape) * st; return P[R2.random(len(P)) < keep]
beds = np.concatenate([area(-8.4, -2.6, -13, 13.4, 1.0, .85), area(20.6, 26.6, -13, 13.4, 1.0, .85), area(-8, 10, 11.6, 13.6, 1.0, .85), area(15, 26.6, 11.6, 13.6, 1.0, .85)]); front = area(-14, 32, -17.5, -12.6, .85, .9); low = area(-60, 80, -46, -17, 1.9, .62); put("bed", SHR + DID, beds, .5, 1.05); put("front", SHR[2:] + DID, front, .5, .85); put("low", SHR + DID[:1], low, .5, 1.1); put("boug", [BO], np.concatenate([beds[::11], front[::13], low[::17]]) + .3, .8, 1.3); put("flower", FLO, np.concatenate([area(-2.5, -1.8, -11, 9, .35, .8), area(19.8, 20.5, -11, 9, .35, .8)]), .7, 1.1)
put("rock", RK, np.concatenate([beds[5::37], low[3::41]]), .3, .8, .2, .1); put("side", TREES, np.concatenate([area(-7.5, -4.6, -9, 13, 5.2), area(22.6, 26, -9, 13, 5.2), area(-60, -10, -40, 40, 7.5, .7), area(29, 80, -40, 40, 7.5, .7), area(-60, 80, 17, 60, 7, .8)]), .85, 1.35)
put("palm", PALMS, [(-3.4, -8.6), (-4.4, -3.4), (21.2, -9.4), (22.6, -4.2), (-5.6, 3.6), (22.0, 6.0), (-2.8, -13.6), (22.0, -14.2), (9.0, 12.8), (16.4, 12.6)] + [(x, y) for x, y in ((-22, -30), (-15, -38), (-30, -44), (34, -26), (41, -36), (30, -44), (52, -30), (-44, -34), (60, -46), (-52, -50), (3.0, -43), (22, -47))], .9, 1.1, .03)
hutx = np.concatenate([np.arange(-70, 100, 7.0), np.arange(-67, 100, 7.0)]); huty = np.concatenate([shore(np.arange(-70, 100, 7.0)) + 13, shore(np.arange(-67, 100, 7.0)) + 20])   # parasols on the sand
um = bpy.data.meshes.new("um"); n_ = 10; A_ = np.linspace(0, 6.283, n_, endpoint=False); um.from_pydata([(0, 0, 2.75)] + [(1.6 * math.cos(a), 1.6 * math.sin(a), 2.15) for a in A_] + [(-.04, -.04, 0), (.04, -.04, 0), (.04, .04, 0), (-.04, .04, 0), (-.04, -.04, 2.6), (.04, -.04, 2.6), (.04, .04, 2.6), (-.04, .04, 2.6)] + [(sx + a, b, .32) for sx in (-1, .35) for a, b in ((0, -1), (.65, -1), (.65, 1), (0, 1))], [], [(0, i + 1, (i + 1) % n_ + 1) for i in range(n_)] + [(11, 12, 16, 15), (12, 13, 17, 16), (13, 14, 18, 17), (14, 11, 15, 18), (19, 20, 21, 22), (23, 24, 25, 26)]); um.materials.append(X["canvas"]); put("umbrella", [bpy.data.objects.new("um", um)], np.stack([hutx, huty], -1), .95, 1.05, 0, 0)
sx_ = np.unique(np.concatenate([-np.geomspace(300, 16000, 24), np.linspace(-300, 340, 260), np.geomspace(340, 16000, 24)])); sy_ = np.unique(np.concatenate([-np.geomspace(330, 16000, 30), np.linspace(-330, -60, 170)])); U_, V_ = np.meshgrid(sx_, sy_); nx = len(sx_); dd = (V_ - shore(U_)).ravel()
me = bpy.data.meshes.new("sea"); me.from_pydata(np.stack([U_, V_, 0 * U_ + SEA], -1).reshape(-1, 3).tolist(), [], [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(len(sy_) - 1) for i in range(nx - 1)]); wv = dd + 5 * fbm(U_ / 28, V_ / 28, 51).ravel()
for nm, val in (("depth", np.clip(-dd / 260, 0, 1)), ("foam", np.clip(.95 * np.exp(-((wv + 1) / 1.2) ** 2) + .6 * np.exp(-((wv + 8) / 1.0) ** 2) + .25 * np.exp(-((wv + 21) / 1.4) ** 2), 0, 1))): me.attributes.new(nm, "FLOAT", "POINT").data.foreach_set("value", val.astype(np.float32))
me.materials.append(sea_mat()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); add(me)
# indoor plants
lathe((7.9, 7.0, 0), [(.20, 0), (.29, .12), (.31, .34), (.26, .46), (.23, .46), (.24, .38)], "pot", 56); prop("pachira_aquatica_01", "pachira_aquatica_01_bark_d", (7.9, 7.0, .36), .4, 1.05); prop("pachira_aquatica_01", "pachira_aquatica_01_leaves_d", (7.9, 7.0, .36), .4, 1.05)
lathe((17.3, .80, 0), [(.18, 0), (.25, .1), (.26, .34), (.22, .42), (.19, .42)], "pot", 56); prop("pachira_aquatica_01", "pachira_aquatica_01_bark_c", (17.3, .80, .34), 2, 1.1); prop("pachira_aquatica_01", "pachira_aquatica_01_leaves_c", (17.3, .80, .34), 2, 1.1); lathe((5.65, 4.65, 0), [(.16, 0), (.22, .1), (.22, .3), (.19, .38), (.16, .38)], "pot", 56); prop("pachira_aquatica_01", "pachira_aquatica_01_bark_a", (5.65, 4.65, .28), 1, 1.0); prop("pachira_aquatica_01", "pachira_aquatica_01_leaves_a", (5.65, 4.65, .28), 1, 1.0)

# ------------------------------------------------------------ sky
az = math.radians(222)
if D: kit.sky("qwantani_dusk_2_puresky", az, .42)
else:
    kit.sky("kloofendal_48d_partly_cloudy_puresky", az, 1.5, clip=3.0); el = math.radians(38); light("SUN", (0, 0, 30), 6.0, (1, .93, .83), rot=Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))).to_track_quat("Z", "Y").to_euler(), angle=.01)
kit.haze((.62, .74, .86) if not D else (.42, .36, .40), .9 if not D else .3, 200, 9000, .9, .8)

# ------------------------------------------------------------ render
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); col.objects.link(cam); scene.camera = cam; cam.data.clip_end = 20000; cam.data.clip_start = .05
r = scene.render; r.engine = "CYCLES"; cy = scene.cycles; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices()
for dv in pr.devices: dv.use = dv.type == "OPTIX"
cy.device = "GPU"; cy.samples = SPP; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .015; cy.max_bounces = 8; cy.diffuse_bounces = 5; cy.glossy_bounces = 3; cy.transmission_bounces = 4; cy.transparent_max_bounces = 8; cy.sample_clamp_indirect = 3; cy.caustics_reflective = cy.caustics_refractive = False
cy.use_auto_tile = False  # tiles above 2048 px stalled on an 8 GB laptop GPU
cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"
try: cy.denoising_use_gpu = True
except Exception: pass
r.use_persistent_data = True; r.resolution_percentage = 100; r.image_settings.file_format = "JPEG"; r.image_settings.quality = 93; scene.view_settings.view_transform = "AgX"
for lk in ("AgX - Medium High Contrast", "Medium High Contrast"):
    try: scene.view_settings.look = lk; break
    except TypeError: pass
for nm in NAMES:
    if MODE == "pano":
        cam.data.type = "PANO"; cam.data.shift_y = 0
        for holder in (cam.data, getattr(cam.data, "cycles", None)):
            if holder is not None and hasattr(holder, "panorama_type"): holder.panorama_type = "EQUIRECTANGULAR"
        cam.location = PANOS[nm]; cam.rotation_euler = (math.pi / 2, 0, math.pi)     # image centre looks due south, at the sea
        r.resolution_x, r.resolution_y = WIDTH, WIDTH // 2; scene.view_settings.exposure = .7 if nm != "terrace" else .1
    else:
        p, t, ln, _ = STILLS[nm]; cam.data.type = "PERSP"; cam.location = p; v_ = Vector(t) - Vector(p); cam.data.shift_y = v_.z / v_.xy.length * ln / 36; v_.z = 0; cam.rotation_euler = v_.to_track_quat("-Z", "Y").to_euler(); cam.data.lens = ln   # level camera + lens shift keeps the walls upright
        r.resolution_x, r.resolution_y = WIDTH, int(WIDTH * 9 / 16); scene.view_settings.exposure = .75 if D else .75 if nm != "pool" else .15
    r.filepath = os.path.join(OUT, nm + ".jpg"); bpy.ops.render.render(write_still=True)
print("DONE", MODE, NAMES)
