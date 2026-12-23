# Turns the id renders into clickable outlines: data/masks.json
#   uv run --no-project --with opencv-python-headless python masks.py <mask dir> <out json>
import sys, json, glob, os, cv2, numpy as np
src, out = sys.argv[1], sys.argv[2]; res = {}
for f in sorted(glob.glob(os.path.join(src, "*.png"))):
    im = cv2.imread(f, cv2.IMREAD_UNCHANGED); im = im if im.ndim == 2 else im[..., 0]
    k = 2560 / im.shape[1]; view = {"units": {}, "places": {}}
    for i in np.unique(im):
        i = int(i)
        if not i: continue
        m = (im == i).astype(np.uint8)
        if i >= 200:
            if m.sum() > 1200: ys, xs = np.nonzero(m); view["places"][i] = [round(float(np.median(xs)) * k), round(float(ys.min()) * k)]
            continue
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)); cs = [c for c in cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0] if cv2.contourArea(c) > 90]
        if sum(cv2.contourArea(c) for c in cs) < 260: continue
        big = max(cv2.contourArea(c) for c in cs); cs = [c for c in cs if cv2.contourArea(c) > big * .06]
        d = "".join("M" + "L".join(f"{round(p[0][0] * k)} {round(p[0][1] * k)}" for p in cv2.approxPolyDP(c, 1.6, True)) + "Z" for c in cs)
        x, y, w, h = cv2.boundingRect(np.concatenate(cs)); view["units"][i] = {"d": d, "c": [round((x + w / 2) * k), round(y * k)]}
    if view["units"]:
        P = np.array([u["c"] for u in view["units"].values()]); view["places"]["villas"] = [int(np.median(P[:, 0])), int(np.percentile(P[:, 1], 45))]
    res[os.path.basename(f)[:-4]] = view; print(f[-6:], len(view["units"]), "units", view["places"])
json.dump(res, open(out, "w"), separators=(",", ":"))
