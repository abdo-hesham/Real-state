"""Download the CC0 Poly Haven assets the scenes use into render/library. Usage: python library.py
Checks every file against the MD5 the Poly Haven API gives; files already complete are skipped."""
import hashlib, json, os, sys, urllib.request as u
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); LIB = os.path.join(HERE, "library")
MODELS = """island_tree_01 island_tree_02 tree_small_02 searsia_lucida searsia_burchellii didelta_spinosa periwinkle_plant flower_gazania grass_medium_01 grass_bermuda_01 pachira_aquatica_01 potted_plant_04
modern_coffee_table_01 modern_arm_chair_01 modern_wooden_cabinet ceramic_vase_01 ceramic_vase_02 ceramic_vase_04 wooden_bowl_01 wicker_basket_01 modern_ceiling_lamp_01 namaqualand_boulder_02 sand_rocks_small_01 coast_land_rocks_04""".split()
TEXTURES = """white_stucco beige_wall_001 painted_plaster_wall white_sandstone_blocks_02 aerial_beach_01 aerial_sand sand_03 aerial_rocks_02 rocky_terrain coast_sand_01 oak_veneer_01 oak_veneer_03 walnut_veneer teak_veneer marble_01
rough_linen wool_boucle curly_teddy_natural stone_pavers concrete_pavers_02 leafy_grass asphalt_07""".split()
HDRIS = "qwantani_sunset_puresky qwantani_dusk_2_puresky qwantani_afternoon_puresky kloofendal_48d_partly_cloudy_puresky".split()

def get(url): return u.urlopen(u.Request(url, headers={"User-Agent": "asset-library/1.0"}), timeout=120).read()
def md5(p): return hashlib.md5(open(p, "rb").read()).hexdigest()
def jobs(kind, name):
    f = json.loads(get(f"https://api.polyhaven.com/files/{name}"))
    if kind == "hdris": x = f["hdri"]["4k"]["hdr"]; return [(x, f"{name}.hdr")]
    if kind == "textures": return [(f[c]["2k"]["jpg"], f"{name}/{n}.jpg") for c, n in (("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough"), ("Displacement", "disp")) if c in f]
    x = f["blend"]["2k"]["blend"]; out = [(x, f"{name}/{name}.blend")]
    for rel, i in x["include"].items():
        if ".." in rel or os.path.isabs(rel): raise ValueError(rel)
        out.append((i, f"{name}/{rel}"))
    return out
def fetch(j):
    kind, x, rel = j; p = os.path.join(LIB, kind, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not (os.path.exists(p) and md5(p) == x["md5"]):
        for t in range(3):
            d = get(x["url"])
            if hashlib.md5(d).hexdigest() == x["md5"]: open(p, "wb").write(d); break
        else: return f"BAD {rel}"
    return x["size"]
if __name__ == "__main__":
    A = [("models", n) for n in MODELS] + [("textures", n) for n in TEXTURES] + [("hdris", n) for n in HDRIS]
    with ThreadPoolExecutor(8) as ex:
        J = [(k, x, r) for (k, _), js in zip(A, ex.map(lambda a: jobs(*a), A)) for x, r in js]; R = list(ex.map(fetch, J))
    bad = [r for r in R if isinstance(r, str)]; print(len(J), "files", round(sum(r for r in R if not isinstance(r, str)) / 1e6), "MB", bad or "all verified"); sys.exit(bool(bad))
