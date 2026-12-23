# Shared by masterplan.py and villa.py: scanned Poly Haven assets, PBR materials, HDRI sky, palms, haze.
import bpy, os, math
import numpy as np
from mathutils import Vector
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "library")

# ---------------------------------------------------------------- scanned models
def load(asset, *names):
    """Append named mesh objects from a library model, moved to their own origin. Returns the objects, not linked to the scene."""
    p = os.path.join(LIB, "models", asset, asset + ".blend")
    with bpy.data.libraries.load(p, link=False) as (src, dst):
        miss = [n for n in names if n not in src.objects]
        if miss: raise KeyError(f"{asset}: {miss} not in {src.objects}")
        dst.objects = list(names)
    for o in dst.objects:
        o.location = (0, 0, 0); o.modifiers.clear() if False else None
    return list(dst.objects)

def regrade(o, hue=.5, sat=1.0, val=1.0):
    """Shift the leaf colour of a scanned plant (irrigated garden instead of dry veld)."""
    for m in o.data.materials:
        if not m or m.get("graded"): continue
        m["graded"] = 1; t = m.node_tree
        for n in [n for n in t.nodes if n.type in ("BSDF_PRINCIPLED", "BSDF_TRANSLUCENT", "BSDF_DIFFUSE")]:
            i = n.inputs[0]
            if not i.links: continue
            h = node(t, "ShaderNodeHueSaturation"); h.inputs["Hue"].default_value = hue; h.inputs["Saturation"].default_value = sat; h.inputs["Value"].default_value = val; src = i.links[0].from_socket; t.links.new(src, h.inputs["Color"]); t.links.new(h.outputs[0], i)

# ---------------------------------------------------------------- materials
def node(t, kind, **kw):
    n = t.nodes.new(kind)
    for k, v in kw.items(): setattr(n, k, v)
    return n
def image(name, ch, data):
    key = f"{name}_{ch}"; im = bpy.data.images.get(key)
    if not im:
        d = os.path.join(LIB, "textures", name); im = bpy.data.images.load(os.path.join(d, ch + ".jpg")); im.name = key
        if data: im.colorspace_settings.name = "Non-Color"
    return im
def vec(t, size, space="object", rot=0, stretch=(1, 1, 1)):
    src = node(t, "ShaderNodeNewGeometry").outputs["Position"] if space == "world" else node(t, "ShaderNodeTexCoord").outputs["Object"]
    m = node(t, "ShaderNodeMapping"); m.inputs["Scale"].default_value = [s / size for s in stretch]; m.inputs["Rotation"].default_value = rot if isinstance(rot, tuple) else (0, 0, rot); t.links.new(src, m.inputs[0]); return m.outputs[0]
def tex(t, name, ch, v, data=False):
    n = node(t, "ShaderNodeTexImage", projection="BOX", projection_blend=.15, image=image(name, ch, data)); t.links.new(v, n.inputs[0]); return n.outputs[0]
def mixc(t, a, b, f, blend="MIX"):
    m = node(t, "ShaderNodeMix", data_type="RGBA", blend_type=blend)
    for v, i in ((f, 0), (a, 6), (b, 7)):
        if hasattr(v, "links"): t.links.new(v, m.inputs[i])
        else: m.inputs[i].default_value = v if i == 0 else (*v, 1)
    return m.outputs[2]
def noise(t, v, scale, detail=4, rough=.5):
    n = node(t, "ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough; t.links.new(v, n.inputs["Vector"]); return n.outputs[0]
def ramp(t, f, *st):
    r = node(t, "ShaderNodeValToRGB"); e = r.color_ramp.elements
    while len(e) < len(st): e.new(.5)
    for el, (p, c) in zip(e, st): el.position = p; el.color = (*((c,) * 3 if isinstance(c, (int, float)) else c), 1)
    t.links.new(f, r.inputs[0]); return r.outputs[0]
def grade(t, c, sat=1, val=1, tint=None):
    h = node(t, "ShaderNodeHueSaturation"); h.inputs["Saturation"].default_value = sat; h.inputs["Value"].default_value = val; t.links.new(c, h.inputs["Color"])
    return mixc(t, h.outputs[0], tint, 1.0, "MULTIPLY") if tint else h.outputs[0]
def fresh(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear()
    p = node(t, "ShaderNodeBsdfPrincipled"); o = node(t, "ShaderNodeOutputMaterial"); t.links.new(p.outputs[0], o.inputs[0]); return m, t, p, o
def plain(name, c, rough=.6, metal=0, emi=0, ec=None):
    m, t, p, o = fresh(name); p.inputs["Base Color"].default_value = (*c, 1); p.inputs["Roughness"].default_value = rough; p.inputs["Metallic"].default_value = metal
    if emi: p.inputs["Emission Color"].default_value = (*(ec or c), 1); p.inputs["Emission Strength"].default_value = emi
    return m
def pbr(name, texture, size=2.0, space="object", sat=1, val=1, tint=None, bump=.4, depth=.01, rough=(0, 1), dirt=.12, rot=0, stretch=(1, 1, 1), sheen=0, spec=.5):
    """Scanned texture, box mapped at `size` metres per repeat, with height bump and a slow brightness variation that hides the repeat."""
    m, t, p, o = fresh(name); v = vec(t, size, space, rot, stretch); g = vec(t, 1, space)
    c = grade(t, tex(t, texture, "diff", v), sat, val, tint)
    if dirt: c = mixc(t, c, ramp(t, noise(t, g, .37, 6, .6), (.3, 1 - dirt), (.7, 1)), 1.0, "MULTIPLY")
    t.links.new(c, p.inputs["Base Color"])
    r = node(t, "ShaderNodeMapRange"); r.inputs[3].default_value, r.inputs[4].default_value = rough; t.links.new(tex(t, texture, "rough", v, True), r.inputs[0]); t.links.new(r.outputs[0], p.inputs["Roughness"])
    if bump: b = node(t, "ShaderNodeBump"); b.inputs["Strength"].default_value = bump; b.inputs["Distance"].default_value = depth; t.links.new(tex(t, texture, "disp", v, True), b.inputs["Height"]); t.links.new(b.outputs[0], p.inputs["Normal"])
    p.inputs["Sheen Weight"].default_value = sheen; p.inputs["Specular IOR Level"].default_value = spec
    return m
def glass(name="glass", tint=(.90, .95, .94), refl=.05):
    """Architectural glass: see-through, reflective at grazing angles, lets light in without caustics."""
    m, t, p, o = fresh(name); t.nodes.remove(p); a = node(t, "ShaderNodeBsdfTransparent"); a.inputs[0].default_value = (*tint, 1); g = node(t, "ShaderNodeBsdfGlossy"); g.inputs["Roughness"].default_value = .008
    f = node(t, "ShaderNodeLayerWeight"); f.inputs[0].default_value = .5; pw = node(t, "ShaderNodeMath", operation="POWER"); pw.inputs[1].default_value = 4; t.links.new(f.outputs["Facing"], pw.inputs[0])   # facing, not Fresnel: Fresnel turns black inside a solid pane
    ad = node(t, "ShaderNodeMath", operation="MULTIPLY_ADD", use_clamp=True); ad.inputs[1].default_value = .75; ad.inputs[2].default_value = refl; t.links.new(pw.outputs[0], ad.inputs[0])
    lp = node(t, "ShaderNodeLightPath"); k = node(t, "ShaderNodeMath", operation="SUBTRACT"); k.inputs[0].default_value = 1; t.links.new(lp.outputs["Is Shadow Ray"], k.inputs[1]); mu = node(t, "ShaderNodeMath", operation="MULTIPLY"); t.links.new(ad.outputs[0], mu.inputs[0]); t.links.new(k.outputs[0], mu.inputs[1])
    mx = node(t, "ShaderNodeMixShader"); t.links.new(mu.outputs[0], mx.inputs[0]); t.links.new(a.outputs[0], mx.inputs[1]); t.links.new(g.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], o.inputs[0]); return m
def water(name, shallow, scale=1.0, bump=.25, emi=0):
    """Pool water seen from above: bright bottom with a soft caustic net under a clear reflective surface."""
    m, t, p, o = fresh(name); g = vec(t, 1, "world"); w = node(t, "ShaderNodeTexVoronoi", feature="SMOOTH_F1"); w.inputs["Scale"].default_value = 1.5 * scale
    d = node(t, "ShaderNodeVectorMath", operation="ADD"); t.links.new(g, d.inputs[0]); n = node(t, "ShaderNodeTexNoise"); n.inputs["Scale"].default_value = .9 * scale; t.links.new(g, n.inputs["Vector"]); t.links.new(n.outputs["Color"], d.inputs[1]); t.links.new(d.outputs[0], w.inputs["Vector"])
    c = mixc(t, shallow, tuple(min(1, x * 1.5 + .06) for x in shallow), ramp(t, w.outputs["Distance"], (.35, 0), (.75, 1))); t.links.new(c, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = .03; p.inputs["IOR"].default_value = 1.33; b = node(t, "ShaderNodeBump"); b.inputs["Strength"].default_value = bump; b.inputs["Distance"].default_value = .05; t.links.new(noise(t, g, 1.6 * scale, 3), b.inputs["Height"]); t.links.new(b.outputs[0], p.inputs["Normal"])
    if emi: t.links.new(c, p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = emi
    return m

def haze(color, strength, near, far, top=.9, power=1.0):
    """Blend every material toward the horizon colour with camera distance."""
    for m in bpy.data.materials:
        if not m.use_nodes or not m.users: continue
        t = m.node_tree; o = next((n for n in t.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
        if not o or not o.inputs[0].links: continue
        s = o.inputs[0].links[0].from_socket; e = node(t, "ShaderNodeEmission"); e.inputs[0].default_value = (*color, 1); e.inputs[1].default_value = strength
        r = node(t, "ShaderNodeMapRange"); r.inputs[1].default_value = near; r.inputs[2].default_value = far; r.inputs[4].default_value = 1; t.links.new(node(t, "ShaderNodeCameraData").outputs["View Distance"], r.inputs[0])
        q = node(t, "ShaderNodeMath", operation="POWER"); q.inputs[1].default_value = power; t.links.new(r.outputs[0], q.inputs[0]); k = node(t, "ShaderNodeMath", operation="MULTIPLY"); k.inputs[1].default_value = top; t.links.new(q.outputs[0], k.inputs[0])
        k2 = node(t, "ShaderNodeMath", operation="MULTIPLY"); t.links.new(k.outputs[0], k2.inputs[0]); t.links.new(node(t, "ShaderNodeLightPath").outputs["Is Camera Ray"], k2.inputs[1])
        mx = node(t, "ShaderNodeMixShader"); t.links.new(k2.outputs[0], mx.inputs[0]); t.links.new(s, mx.inputs[1]); t.links.new(e.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], o.inputs[0])

# ---------------------------------------------------------------- sky
def sky(name, sun_az, strength=1.0, warm=None, sat=1.0, clip=0):
    """HDRI world turned so its sun stands at `sun_az` (radians, 0 = +x). Returns the sun elevation."""
    im = bpy.data.images.load(os.path.join(LIB, "hdris", name + ".hdr")); w, h = im.size; px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px)
    lum = px.reshape(h, w, 4)[:, :, :3].sum(-1); iy, ix = np.unravel_index(np.argmax(lum), lum.shape); el = (iy / h - .5) * math.pi; az0 = math.pi - ix / w * 2 * math.pi   # equirectangular: u = .5 is +x... checked by render
    wd = bpy.data.worlds.new("sky"); bpy.context.scene.world = wd; wd.use_nodes = True; t = wd.node_tree; t.nodes.clear()
    m = node(t, "ShaderNodeMapping"); m.inputs["Rotation"].default_value = (0, 0, az0 - sun_az); t.links.new(node(t, "ShaderNodeTexCoord").outputs["Generated"], m.inputs[0])
    e = node(t, "ShaderNodeTexEnvironment", image=im); t.links.new(m.outputs[0], e.inputs[0]); c = e.outputs[0]
    if clip: mn = node(t, "ShaderNodeVectorMath", operation="MINIMUM"); mn.inputs[1].default_value = (clip,) * 3; t.links.new(c, mn.inputs[0]); c = mn.outputs[0]   # drop the sky's own sun when a lamp replaces it
    c = grade(t, c, sat, 1, warm); b = node(t, "ShaderNodeBackground"); b.inputs[1].default_value = strength; t.links.new(c, b.inputs[0]); t.links.new(b.outputs[0], node(t, "ShaderNodeOutputWorld").inputs[0])
    print("SKY", name, "sun el", round(math.degrees(el), 1), "peak", float(lum.max()), "mean", float(lum.mean())); return el, b

# ---------------------------------------------------------------- date palm (no scanned one exists in the library)
def leaf_mat(name, a, b, back=.35):
    m, t, p, o = fresh(name); oi = node(t, "ShaderNodeObjectInfo"); g = node(t, "ShaderNodeTexCoord").outputs["Object"]
    c = mixc(t, a, b, oi.outputs["Random"]); c = mixc(t, c, ramp(t, noise(t, g, 2.2, 3), (.3, .7), (.7, 1.15)), 1.0, "MULTIPLY"); t.links.new(c, p.inputs["Base Color"]); p.inputs["Roughness"].default_value = .48
    tr = node(t, "ShaderNodeBsdfTranslucent"); t.links.new(c, tr.inputs[0]); mx = node(t, "ShaderNodeMixShader"); mx.inputs[0].default_value = back; t.links.new(p.outputs[0], mx.inputs[1]); t.links.new(tr.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], o.inputs[0]); return m
def palm(seed, H, mats, fronds=38, leaflets=46, L=3.1):
    """mats: green leaf, dry leaf, trunk. Origin at the ground."""
    r = np.random.default_rng(seed); v, f, mi = [], [], []; lean = r.uniform(-.05, .05, 2)
    ctr = lambda z: np.array([lean[0] * z * z / max(H, 1), lean[1] * z * z / max(H, 1), z])
    n, k = 16, max(10, int(H * 9)); rad = lambda q: .19 + .10 * math.exp(-q * 9) + .05 * math.exp(-(1 - q) * 14)
    for i in range(k + 1):                                    # trunk with stepped leaf scars
        for j_ in (0, 1):
            z = H * min(1, (i + .72 * j_) / k); c = ctr(z); q = rad(z / H) * (1.0 if j_ else 1.13) * r.uniform(.97, 1.03)
            v += [(c[0] + q * math.cos(a), c[1] + q * math.sin(a), z - .25) for a in np.linspace(0, 2 * math.pi, n, endpoint=False) + (i % 2) * .2]
    for i in range(2 * (k + 1) - 1): f += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
    mi += [2] * len(f); top = ctr(H) - np.array([0, 0, .2])
    for i in range(fronds):
        age = i / fronds; dry = age > .86; a = i * 2.39996 + r.uniform(-.15, .15); up = 1.35 - 2.0 * age + r.uniform(-.1, .1) if not dry else -1.05 + r.uniform(-.1, .1); ln = L * r.uniform(.85, 1.08) * (.75 + .5 * math.sin(math.pi * min(1, age + .2))) * (.8 if dry else 1)
        el, p = up, top.copy(); dr = np.array([math.cos(a), math.sin(a), 0]); side = np.array([-dr[1], dr[0], 0]); pts = [p.copy()]; ns = 14
        for s in range(ns): d = dr * math.cos(el) + np.array([0, 0, math.sin(el)]); p = p + d * ln / ns; pts.append(p.copy()); el -= (.055 + .05 * s / ns) * (1.1 if not dry else .5) * (1.6 - .4 * abs(up))
        pts = np.array(pts); b0 = len(v)
        for s in range(ns + 1): w_ = .028 * (1 - s / ns) + .004; v += [tuple(pts[s] - side * w_), tuple(pts[s] + side * w_)]
        for s in range(ns): f.append((b0 + 2 * s, b0 + 2 * s + 1, b0 + 2 * s + 3, b0 + 2 * s + 2)); mi.append(1 if dry else 0)
        for q in range(leaflets):
            t = .10 + .90 * q / leaflets; x = t * ns; s = min(ns - 1, int(x)); base = pts[s] + (pts[s + 1] - pts[s]) * (x - s); tan = pts[s + 1] - pts[s]; tan /= np.linalg.norm(tan); nor = np.cross(side, tan); nor = nor if nor[2] > 0 else -nor
            ll = (.62 * math.sin(math.pi * min(1, .12 + t * .86)) ** .7 + .08) * L / 3.1
            for sg in (-1, 1):
                if dry and r.random() < .35: continue
                d = side * sg * .80 + tan * (.55 + .5 * t) + nor * (.42 + r.uniform(-.14, .14)); d /= np.linalg.norm(d); wd = tan * .021; mid = base + d * ll * .55; tip = base + d * ll + np.array([0, 0, -ll * (.22 if not dry else .5)]); b = len(v)
                v += [tuple(base - wd * .5), tuple(base + wd * .5), tuple(mid + wd), tuple(mid - wd), tuple(tip)]; f += [(b, b + 1, b + 2, b + 3), (b + 3, b + 2, b + 4)]; mi += [1 if dry else 0] * 2
    me = bpy.data.meshes.new(f"palm{seed}"); me.from_pydata(v, [], f)
    for m in mats: me.materials.append(m)
    me.polygons.foreach_set("material_index", mi); me.update(); return me

# ---------------------------------------------------------------- scatter
def scatter(name, src, pts, scale, rng, col, lib, tilt=.05, sink=0.0):
    """Instance one object on points with Geometry Nodes, so Cycles keeps a single copy."""
    if not len(pts): return
    if src.name not in lib.objects: lib.objects.link(src)
    pts = np.array(pts, np.float32); pts[:, 2] -= sink; pc = bpy.data.meshes.new(name); pc.vertices.add(len(pts)); pc.vertices.foreach_set("co", pts.ravel())
    pc.attributes.new("s", "FLOAT", "POINT").data.foreach_set("value", np.asarray(scale, np.float32))
    pc.attributes.new("r", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.stack([rng.normal(0, tilt, len(pts)), rng.normal(0, tilt, len(pts)), rng.uniform(0, 6.283, len(pts))], -1).astype(np.float32).ravel())
    o = bpy.data.objects.new(name, pc); col.objects.link(o); ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    for d in ("INPUT", "OUTPUT"): ng.interface.new_socket("Geometry", in_out=d, socket_type="NodeSocketGeometry")
    N, L = ng.nodes.new, ng.links.new; gi, go, io, oi = N("NodeGroupInput"), N("NodeGroupOutput"), N("GeometryNodeInstanceOnPoints"), N("GeometryNodeObjectInfo"); oi.inputs["Object"].default_value = src; oi.inputs["As Instance"].default_value = True
    a1, a2 = N("GeometryNodeInputNamedAttribute"), N("GeometryNodeInputNamedAttribute"); a1.data_type = "FLOAT"; a1.inputs["Name"].default_value = "s"; a2.data_type = "FLOAT_VECTOR"; a2.inputs["Name"].default_value = "r"
    eu = N("FunctionNodeEulerToRotation"); L(gi.outputs[0], io.inputs["Points"]); L(oi.outputs["Geometry"], io.inputs["Instance"]); L(a1.outputs[0], io.inputs["Scale"]); L(a2.outputs[0], eu.inputs[0]); L(eu.outputs[0], io.inputs["Rotation"]); L(io.outputs[0], go.inputs[0])
    o.modifiers.new("scatter", "NODES").node_group = ng; return o

# ---------------------------------------------------------------- renderer
def cycles(width, height, spp, bounces=6, thresh=.02):
    s = bpy.context.scene; r = s.render; r.engine = "CYCLES"; c = s.cycles; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices()
    for d in pr.devices: d.use = d.type == "OPTIX"
    c.device = "GPU"; c.samples = spp; c.use_adaptive_sampling = True; c.adaptive_threshold = thresh; c.max_bounces = bounces; c.diffuse_bounces = min(4, bounces); c.glossy_bounces = 3; c.transmission_bounces = 4; c.transparent_max_bounces = 16; c.sample_clamp_indirect = 4; c.caustics_reflective = c.caustics_refractive = False
    c.use_auto_tile = False                                   # tiles above 2048 px stalled on an 8 GB laptop GPU
    c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"
    try: c.denoising_use_gpu = True
    except Exception: pass
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100; r.use_persistent_data = True; r.image_settings.file_format = "JPEG"; r.image_settings.quality = 94; s.view_settings.view_transform = "AgX"
    for lk in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try: s.view_settings.look = lk; break
        except TypeError: pass
    return r, c

# ---------------------------------------------------------------- close-up helpers (villa)
def boards(m, length, width, gap=.004, tone=.16, off=.37, rot=0, coat=0):
    """Cut a wood or stone material into boards or slabs: dark joints and a slight tone change per piece."""
    t = m.node_tree; p = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED"); src = p.inputs["Base Color"].links[0].from_socket; b = node(t, "ShaderNodeTexBrick", offset=off); t.links.new(vec(t, 1, "world", rot), b.inputs["Vector"])
    for k, v in (("Scale", 1), ("Brick Width", length), ("Row Height", width), ("Mortar Size", gap), ("Mortar Smooth", .2), ("Bias", 0)): b.inputs[k].default_value = v
    b.inputs["Color1"].default_value = (1 - tone,) * 3 + (1,); b.inputs["Color2"].default_value = (1.04,) * 3 + (1,); b.inputs["Mortar"].default_value = (.22, .20, .18, 1); t.links.new(mixc(t, src, b.outputs[0], 1.0, "MULTIPLY"), p.inputs["Base Color"]); p.inputs["Coat Weight"].default_value = coat; return m
def cloth(name, texture, size, tint, sat=0, val=1.1, back=0, bump=.5, depth=.004):
    m = pbr(name, texture, size, sat=sat, val=val, tint=tint, bump=bump, depth=depth, rough=(.8, 1), dirt=.06, sheen=.3, spec=.2)
    if back:
        t = m.node_tree; p = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED"); o = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL"); tr = node(t, "ShaderNodeBsdfTranslucent"); t.links.new(p.inputs["Base Color"].links[0].from_socket, tr.inputs[0]); x = node(t, "ShaderNodeMixShader"); x.inputs[0].default_value = back; t.links.new(p.outputs[0], x.inputs[1]); t.links.new(tr.outputs[0], x.inputs[2]); t.links.new(x.outputs[0], o.inputs[0])
    return m
def clear_water(name="clearwater", tint=(.62, .90, .93), bump=.22):
    """Pool surface at eye level: reflective film over a visible tiled basin."""
    m = glass(name, tint, .03); t = m.node_tree; g = next(n for n in t.nodes if n.type == "BSDF_GLOSSY"); f = next(n for n in t.nodes if n.type == "LAYER_WEIGHT"); w = vec(t, 1, "world", 0, (1, .6, 1)); b = node(t, "ShaderNodeBump"); b.inputs["Strength"].default_value = bump; b.inputs["Distance"].default_value = .06
    a = node(t, "ShaderNodeMath", operation="MULTIPLY_ADD"); a.inputs[1].default_value = .35; t.links.new(noise(t, w, 4.5, 3), a.inputs[0]); t.links.new(noise(t, w, 1.3, 3), a.inputs[2]); t.links.new(a.outputs[0], b.inputs["Height"]); t.links.new(b.outputs[0], g.inputs["Normal"]); t.links.new(b.outputs[0], f.inputs["Normal"]); return m
def basin(name, c, emi=0):
    """Small mosaic tiles with a sunlight net on the bottom."""
    m, t, p, o = fresh(name); b = node(t, "ShaderNodeTexBrick", offset=0); geo = node(t, "ShaderNodeNewGeometry"); P3 = node(t, "ShaderNodeSeparateXYZ"); N3 = node(t, "ShaderNodeSeparateXYZ"); t.links.new(geo.outputs["Position"], P3.inputs[0]); t.links.new(geo.outputs["True Normal"], N3.inputs[0])   # floor: x, y. Walls: x + y, z
    up = node(t, "ShaderNodeMath", operation="ABSOLUTE"); t.links.new(N3.outputs[2], up.inputs[0]); up2 = node(t, "ShaderNodeMath", operation="GREATER_THAN"); up2.inputs[1].default_value = .5; t.links.new(up.outputs[0], up2.inputs[0]); run = node(t, "ShaderNodeMath", operation="ADD"); t.links.new(P3.outputs[0], run.inputs[0]); t.links.new(P3.outputs[1], run.inputs[1])
    wall = node(t, "ShaderNodeCombineXYZ"); t.links.new(run.outputs[0], wall.inputs[0]); t.links.new(P3.outputs[2], wall.inputs[1]); pick = node(t, "ShaderNodeMix", data_type="VECTOR"); t.links.new(up2.outputs[0], pick.inputs["Factor"]); va = [q for q in pick.inputs if q.type == "VECTOR" and q.enabled]; t.links.new(wall.outputs[0], va[0]); t.links.new(geo.outputs["Position"], va[1]); t.links.new(next(q for q in pick.outputs if q.type == "VECTOR" and q.enabled), b.inputs["Vector"])
    for k, v in (("Scale", 1), ("Brick Width", .1), ("Row Height", .1), ("Mortar Size", .004)): b.inputs[k].default_value = v
    b.inputs["Color1"].default_value = (*c, 1); b.inputs["Color2"].default_value = (*[x * .84 for x in c], 1); b.inputs["Mortar"].default_value = (*[min(1, x * 1.25 + .05) for x in c], 1)
    g = vec(t, 1, "world"); d = node(t, "ShaderNodeVectorMath", operation="ADD"); n = node(t, "ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 1.6; t.links.new(g, n.inputs["Vector"]); t.links.new(g, d.inputs[0]); t.links.new(n.outputs["Color"], d.inputs[1]); w = node(t, "ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE"); w.inputs["Scale"].default_value = 2.1; t.links.new(d.outputs[0], w.inputs["Vector"])
    x = mixc(t, b.outputs[0], ramp(t, w.outputs[0], (0, 1.7), (.10, 1.0), (.35, .88)), 1.0, "MULTIPLY"); t.links.new(x, p.inputs["Base Color"]); p.inputs["Roughness"].default_value = .4
    if emi: t.links.new(x, p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = emi
    return m
def painting(name, path):
    m, t, p, o = fresh(name); im = bpy.data.images.load(path); n = node(t, "ShaderNodeTexImage", image=im); t.links.new(node(t, "ShaderNodeTexCoord").outputs["UV"], n.inputs[0]); t.links.new(n.outputs[0], p.inputs["Base Color"]); p.inputs["Roughness"].default_value = .85; return m
def crumple(o, amp, size, seed=0):
    """Fine folds on soft goods so cushions and bedding do not look inflated."""
    x = bpy.data.textures.new("fold", "CLOUDS"); x.noise_scale = size; x.noise_depth = 3; d = o.modifiers.new("fold", "DISPLACE"); d.texture = x; d.strength = amp; d.mid_level = .5; d.texture_coords = "GLOBAL"; return o
