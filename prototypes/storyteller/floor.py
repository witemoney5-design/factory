"""Floor-aware staging for Lotus (T-048): where should a standing figure's feet go on a background plate?

Usage (loads two ML models, so on the shared studio machine ALWAYS run it under the heavy lock):
    cd /home/user/studio && . .venv/bin/activate
    flock /home/user/studio/heavy.lock python /home/user/factory/prototypes/storyteller/floor.py <plates...> --out floor.json
    # --maps DIR caches depth/segmentation per plate (.npz); --no-models re-runs only the heuristics from that cache
    # (no model is loaded, no lock needed); --overlay DIR [--cutout lotus.png] writes eval overlays.

Output: {plate id (file stem): {...}}; coordinates are fractions of the plate (0..1, y down):
    floor_y      feet line: where a standing figure's soles go (None when there is no usable floor)
    x_range      [x0, x1] feet x-centres on that line with open floor under the feet and nothing nearer over the legs
    fig_h        scale hint: height of a person standing on that line, fraction of plate height
    horizon_y    estimated horizon (eye level)
    confidence   0..1; the renderer patch trusts >= 0.6 (and 0.3 <= fig_h <= 0.95)
    reason       "ok" or why confidence is low;  lines: other usable feet lines (nearest first)
    key          sha1[:16] of the plate file (the build ignores entries computed for another image)
    model_ms / heur_ms   time per plate in the model stage / heuristic stage (Measured on this machine)

Method (CPU only, ~3.5 s per plate on 3 threads):
  1. Depth Anything V2 Small (Apache-2.0, 99 MB) -> relative inverse depth (disparity).
  2. UperNet ConvNeXt-Tiny ADE20K (MIT, 241 MB) -> per-pixel classes; "floor-like" = floor, rug, road, path, grass...
  3. Floor = floor-like AND depth says "horizontal surface receding upward" AND part of a component that runs into the
     bottom edge of the plate (a counter/bench/bed top the segmenter mislabels has its front face below it, so it never
     does). Floor-like pixels clearly nearer than the fitted floor plane at the same row are dropped as raised tops.
  4. Horizon: on a level floor disparity is linear in image row and ~0 at the horizon (robust row-median fit); a strong
     vanishing point of the plate's oblique line segments (OpenCV LSD + RANSAC) replaces it when the two agree.
  5. Scale (horizon rule, Assumption): eye-level camera at about the figure's height, so her head sits on the horizon:
     fig_h = feet_y - horizon_y.
  6. Feet lines, bottom-up from y = 0.90 (feet stay visible under the renderer's camera zoom): x-centres whose foot
     strip is floor and whose lower-body box holds nothing nearer than the feet and no table/chair class. The nearest
     line with room for one figure width wins.
  7. Confidence from floor area, fit quality, room and agreement with the vanishing point, minus penalties for sky,
     close-up framing (detail/upper by plate id), implausible horizon, a tiny figure, or a floor that floats mid-frame.
"""
import argparse, hashlib, json, os, sys, time
from pathlib import Path

import numpy as np
from PIL import Image

DEPTH_REPO = "depth-anything/Depth-Anything-V2-Small-hf"   # Apache-2.0 (HF model card, Verified 2026-12-17)
SEG_REPO = "openmmlab/upernet-convnext-tiny"               # MIT (HF model card, Verified 2026-12-17); trained on ADE20K,
                                                          # whose images carry their own research terms (see floor-eval/results.md)
MW, MH = 416, 608                                         # working map size (half of 832x1216)

# ADE20K class ids (0-based, from the model's id2label)
FLOORISH = {3: "floor", 6: "road", 9: "grass", 11: "sidewalk", 13: "earth", 28: "rug", 29: "field", 46: "sand",
            52: "path", 54: "runway", 91: "dirt track", 94: "land", 101: "stage"}
RAISED = {7: "bed", 15: "table", 24: "shelf", 33: "desk", 45: "counter", 56: "pool table", 64: "coffee table",
          69: "bench", 70: "countertop", 73: "kitchen island", 23: "sofa", 19: "chair", 30: "armchair", 31: "seat",
          110: "stool", 75: "swivel chair", 44: "chest of drawers", 10: "cabinet", 99: "buffet", 77: "bar", 47: "sink",
          71: "stove", 39: "cushion", 57: "pillow", 131: "blanket", 74: "computer", 143: "monitor", 141: "crt screen"}
SKY = 2


# ---------------------------------------------------------------- model stage (heavy: run under the lock)
class Models:
    def __init__(self, threads=3):
        import torch
        from transformers import AutoImageProcessor, AutoModelForDepthEstimation, UperNetForSemanticSegmentation
        torch.set_num_threads(threads)
        self.torch = torch
        t0 = time.time()
        self.dp = AutoImageProcessor.from_pretrained(DEPTH_REPO)
        self.dm = AutoModelForDepthEstimation.from_pretrained(DEPTH_REPO).eval()
        self.sm = UperNetForSemanticSegmentation.from_pretrained(SEG_REPO).eval()
        self.load_s = time.time() - t0

    def maps(self, img: Image.Image):
        torch = self.torch
        F = torch.nn.functional
        img = img.convert("RGB")
        with torch.inference_mode():
            x = self.dp(images=img, return_tensors="pt")
            d = self.dm(**x).predicted_depth[None]                          # relative disparity, larger = nearer
            d = F.interpolate(d, size=(MH, MW), mode="bilinear", align_corners=False)[0, 0].numpy()
            # segmentation at 512 x 736 (aspect kept, multiple of 32), ImageNet normalisation
            a = np.asarray(img.resize((512, 736), Image.BICUBIC), dtype=np.float32) / 255.0
            a = (a - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
            t = torch.from_numpy(a.transpose(2, 0, 1)[None].copy())
            lg = self.sm(pixel_values=t).logits
            lg = F.interpolate(lg, size=(MH, MW), mode="bilinear", align_corners=False)[0]
            pr = lg.softmax(0)
            seg = pr.argmax(0).numpy().astype(np.uint8)
            pfloor = pr[list(FLOORISH)].sum(0).numpy()
        return {"depth": d.astype(np.float32), "seg": seg, "pfloor": pfloor.astype(np.float16)}


def file_key(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        h.update(f.read())
    return h.hexdigest()[:16]


# ---------------------------------------------------------------- vanishing point (OpenCV line segments, no model)
def vanishing_point(path, iters=3000, seed=0):
    """Dominant vanishing point of oblique line segments (RANSAC on LSD segments).
    Returns (x, y, support) in plate fractions; support = share of oblique segment length pointing at it."""
    import cv2
    g = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    H, W = g.shape
    L = cv2.createLineSegmentDetector().detect(g)[0]
    if L is None:
        return None
    L = L[:, 0]
    d = L[:, 2:] - L[:, :2]
    ln = np.hypot(d[:, 0], d[:, 1])
    ang = np.degrees(np.arctan2(d[:, 1], d[:, 0])) % 180
    keep = (ln > 0.04 * W) & (np.abs(ang - 90) > 12) & (np.minimum(ang, 180 - ang) > 8)   # oblique only
    L, ln = L[keep], ln[keep]
    if len(L) < 6:
        return None
    Ls = np.cross(np.c_[L[:, :2], np.ones(len(L))], np.c_[L[:, 2:], np.ones(len(L))])
    mid = (L[:, :2] + L[:, 2:]) / 2
    dirn = (L[:, 2:] - L[:, :2]) / ln[:, None]
    rng = np.random.default_rng(seed)
    best, p = (0.0, None), ln / ln.sum()
    cos_t = np.cos(np.radians(1.5))
    for _ in range(iters):
        i, j = rng.choice(len(L), 2, replace=False, p=p)
        v = np.cross(Ls[i], Ls[j])
        if abs(v[2]) < 1e-9:
            continue
        v = v[:2] / v[2]
        if not (-0.5 * W < v[0] < 1.5 * W and -0.3 * H < v[1] < 1.3 * H):
            continue
        to = v - mid
        to /= np.linalg.norm(to, axis=1, keepdims=True) + 1e-9
        sc = ln[np.abs((to * dirn).sum(1)) > cos_t].sum()
        if sc > best[0]:
            best = (sc, v)
    if best[1] is None:
        return None
    return float(best[1][0] / W), float(best[1][1] / H), float(best[0] / ln.sum())


# ---------------------------------------------------------------- heuristic stage (cheap, numpy only)
def _box(a, x0, x1, y0, y1):
    return a[max(0, y0):max(0, y1), max(0, x0):max(0, x1)]


MAX_FEET_Y = 0.90       # feet stay visible under the renderer's camera zoom (up to 1.22 -> plate rows 0.09..0.91)
MIN_FIG_H = 0.20        # a narrator smaller than this is not stageable: low confidence
FIG_K = 1.0             # Assumption: eye-level camera at about the figure's height (horizon rule)
FIG_ASPECT = 0.32       # figure width / height in px (Lotus full-body cut-outs: 0.37..0.69 incl. lantern/arms; body ~0.3)


def estimate(m, framing=None, dbg=None, vp=None):
    """Pure numpy: maps (+ optional vanishing point) -> floor estimate dict (see module docstring)."""
    from scipy import ndimage as ndi
    D = m["depth"].astype(np.float32)
    seg = m["seg"]
    pf = m["pfloor"].astype(np.float32)
    H, W = D.shape
    lo, hi = np.percentile(D, 1), np.percentile(D, 99.5)
    Dn = np.clip((D - lo) / max(1e-6, hi - lo), 0, 1.2)                # 0 = farthest in plate, 1 = nearest
    sky = float((seg == SKY).mean())

    # 1. floor mask: semantic floor-like AND depth recedes upward (horizontal surface seen from above)
    gy = ndi.uniform_filter(np.gradient(Dn, axis=0) * H, 9)            # d disparity / d (row fraction)
    gx = ndi.uniform_filter(np.gradient(Dn, axis=1) * W, 9)
    horiz = (gy > 0.15) & (np.abs(gx) < 1.5 * gy + 0.3)
    floor = ndi.binary_opening((pf > 0.5) & horiz, iterations=2)
    lab, n = ndi.label(floor)
    if n:
        sizes = ndi.sum(floor, lab, range(1, n + 1))
        floor &= np.isin(lab, 1 + np.flatnonzero(sizes >= 0.004 * H * W))
    frac = float(floor.mean())
    if dbg is not None:
        dbg["floor"] = floor
    out = {"floor_y": None, "x_range": None, "fig_h": None, "horizon_y": None, "confidence": 0.0, "lines": [],
           "floor_frac": round(frac, 4), "sky_frac": round(sky, 3)}
    if frac < 0.01:
        out["reason"] = "no floor-like region" + (" (sky)" if sky > 0.2 else "")
        return out

    # 2. horizon. Ground plane: disparity is linear in image row and ~0 at the horizon (fit on per-row medians).
    #    Biased low when the farthest thing in the plate is near (a room's back wall), so a strong vanishing point of
    #    the plate's oblique lines takes over when the two roughly agree.
    #    The plane is fitted on "grounded" floor components (those that run into the bottom edge of the plate): a
    #    counter or bench top that the segmenter calls floor never does, because its front face is below it.
    ys = np.arange(H) / H
    lab, n = ndi.label(floor)
    grounded = np.zeros_like(floor)
    for i in range(1, n + 1):
        c = lab == i
        cols = np.flatnonzero(c.any(0))
        low = np.array([np.flatnonzero(c[:, x]).max() for x in cols])
        if (low >= H - 4).mean() >= 0.5:
            grounded |= c
    base = grounded if grounded.sum() >= 0.01 * H * W else floor

    def fit(mask):
        rr = [r for r in range(H) if mask[r].sum() >= 6]
        ry, rd = ys[rr], np.array([np.median(Dn[r][mask[r]]) for r in rr])
        a, b = np.polyfit(ry, rd, 1)
        return a, b, float(1 - (rd - (a * ry + b)).var() / max(1e-9, rd.var()))

    a, b, r2 = fit(base)
    # raised surfaces: floor-like pixels clearly nearer than the floor plane at the same row (tables, counters, beds)
    pred = a * ys[:, None] + b
    raised_top = floor & (Dn > pred + 0.05 + 0.15 * np.abs(pred))
    floor = floor & ~raised_top
    if base is grounded:
        # stand only on floor connected to the frame bottom: a floor patch floating mid-frame is too often a counter,
        # bench or bed top the segmenter mislabels (Measured on the eval set: cat-cafe--cowboy, rejected workbench)
        floor &= grounded
    floor = ndi.binary_opening(floor, iterations=1)
    if dbg is not None:
        dbg["floor"], dbg["raised_top"] = floor, raised_top
    out["grounded"] = bool(grounded.sum() >= 0.01 * H * W)
    out["raised_top_frac"] = round(float(raised_top.mean()), 4)
    if floor.mean() < 0.01:
        out["reason"] = "floor-like region is a raised surface"
        out["confidence"] = 0.05
        return out
    a, b, r2 = fit(floor)
    yh_d = float(-b / a) if a > 1e-3 else None
    yh, hsrc = yh_d, "depth"
    vp_ok = vp is not None and vp[2] >= 0.3 and -0.2 < vp[0] < 1.2
    if vp_ok and yh_d is not None and abs(vp[1] - yh_d) < 0.12:
        yh, hsrc = float(vp[1]), "vanishing point"
    out["horizon_y"] = None if yh is None else round(yh, 3)
    out["fit"] = {"slope": round(float(a), 3), "r2": round(r2, 3), "horizon_depth": None if yh_d is None else round(yh_d, 3),
                  "vp": None if vp is None else [round(v, 3) for v in vp], "horizon_from": hsrc}
    if yh is None:
        out["reason"] = "floor-like region does not recede (not a ground plane)"
        out["confidence"] = 0.05
        return out

    # 3. candidate feet lines, from the bottom up: feet strip on floor, nothing nearer than the feet over the lower body
    raised = np.isin(seg, list(RAISED))
    lines = []
    for r in range(int(min(MAX_FEET_Y, 0.995) * H), int(0.25 * H), -3):
        y = r / H
        fh = FIG_K * (y - yh)                                             # figure height, fraction of plate height
        if fh < 0.06 or floor[r].sum() < 4:
            continue
        hw = max(2, int(FIG_ASPECT * fh * H / 2))                        # half figure width in map px
        d0 = float(np.median(Dn[r][floor[r]]))
        b0, b1 = int(r - 0.55 * fh * H), r - 2                          # lower body: feet to hips
        ok = np.zeros(W, bool)
        for x in np.flatnonzero(floor[r])[::2]:
            strip = _box(floor, x - hw // 2, x + hw // 2 + 1, r - 2, r + 3)
            if strip.size == 0 or strip.mean() < 0.7:
                continue
            bx = _box(Dn, x - hw, x + hw + 1, b0, b1)
            if bx.size == 0:
                continue
            if (bx > d0 + 0.06).mean() < 0.08 and _box(raised, x - hw, x + hw + 1, b0, b1).mean() < 0.25:
                ok[x] = True
        if not ok.any():
            continue
        ok = ndi.binary_closing(ok, structure=np.ones(5, bool))
        sl, nl = ndi.label(ok)
        best = max(range(1, nl + 1), key=lambda i: (sl == i).sum())
        xs = np.flatnonzero(sl == best)
        x0, x1 = xs[0] / W, xs[-1] / W
        lines.append({"y": round(y, 3), "x_range": [round(x0, 3), round(x1, 3)], "fig_h": round(fh, 3),
                      "room": round((x1 - x0) / max(1e-3, FIG_ASPECT * fh * H / W), 2)})
    out["lines"] = lines[::4][:10]
    if not lines:
        out["reason"] = "floor seen but no unoccluded standing line"
        out["confidence"] = 0.1
        return out
    # nearest line with room for her (x-range >= one figure width); else the roomiest
    good = [L for L in lines if L["room"] >= 1.0]
    L = good[0] if good else max(lines, key=lambda q: q["room"])
    out.update(floor_y=L["y"], x_range=L["x_range"], fig_h=L["fig_h"])

    # 4. confidence (Assumption: hand-set weights, checked on the eval set in floor-eval/)
    c = 0.3 + 0.25 * min(1, frac / 0.08) + 0.2 * max(0, min(1, (r2 - 0.6) / 0.35)) + 0.15 * min(1, L["room"] / 2)
    notes = []
    if vp_ok and hsrc == "vanishing point":
        c += 0.1
    if not out["grounded"]:
        c -= 0.2; notes.append("floor does not reach the frame bottom")
    if not good:
        c -= 0.3; notes.append("cramped")
    if not (0.15 <= yh <= 0.72):
        c -= 0.4; notes.append("implausible horizon")
    if L["fig_h"] < MIN_FIG_H:
        c -= 0.3; notes.append("figure would be tiny")
    if sky > 0.3:
        c -= 0.3; notes.append("mostly sky")
    if framing in ("detail", "upper"):
        c -= 0.25; notes.append(f"{framing} framing")
    elif framing == "extreme-wide":
        c -= 0.15; notes.append("extreme-wide framing")
    out["confidence"] = round(float(max(0.0, min(1.0, c))), 2)
    out["reason"] = "ok" if c >= 0.6 and not notes else ("; ".join(notes) or "weak floor evidence")
    return out


# ---------------------------------------------------------------- eval overlay
def overlay(plate, r, m, dst, cutout=None):
    """Plate + floor mask (green), feet line and x-range (red), figure-height bar (yellow), horizon (cyan dashes),
    and optionally a Lotus cut-out stood on the line at the estimated scale."""
    from PIL import ImageDraw
    im = Image.open(plate).convert("RGB")
    Wp, Hp = im.size
    dbg = {}
    estimate(m, framing_of(Path(plate).stem), dbg, vp=r.get("fit", {}).get("vp"))
    if "floor" in dbg:
        mask = Image.fromarray((dbg["floor"] * 110).astype(np.uint8)).resize((Wp, Hp))
        im = Image.composite(Image.new("RGB", im.size, (40, 255, 90)), im, mask)
    if "raised_top" in dbg:
        mask = Image.fromarray((dbg["raised_top"] * 120).astype(np.uint8)).resize((Wp, Hp))
        im = Image.composite(Image.new("RGB", im.size, (255, 40, 200)), im, mask)
    d = ImageDraw.Draw(im)
    if r.get("horizon_y") is not None:
        y = r["horizon_y"] * Hp
        for x in range(0, Wp, 24):
            d.line([(x, y), (x + 12, y)], fill=(0, 230, 255), width=3)
    for L in r.get("lines", [])[1:]:
        d.line([(L["x_range"][0] * Wp, L["y"] * Hp), (L["x_range"][1] * Wp, L["y"] * Hp)], fill=(255, 150, 150), width=1)
    if r.get("floor_y") is not None:
        y = r["floor_y"] * Hp
        x0, x1 = r["x_range"][0] * Wp, r["x_range"][1] * Wp
        d.line([(0, y), (Wp, y)], fill=(255, 40, 40), width=2)
        d.line([(x0, y), (x1, y)], fill=(255, 40, 40), width=9)
        xc, fh = (x0 + x1) / 2, r["fig_h"] * Hp
        if cutout:
            c = Image.open(cutout).convert("RGBA")
            ch = max(8, int(fh)); cw = max(4, int(c.width * ch / c.height))
            c = c.resize((cw, ch))
            im.paste(c, (int(xc - cw / 2), int(y - ch)), c)
            d = ImageDraw.Draw(im)
        bx = min(Wp - 14, x1 + 10) if cutout else xc
        d.line([(bx, y), (bx, y - fh)], fill=(255, 230, 0), width=7)
        d.line([(bx - 14, y - fh), (bx + 14, y - fh)], fill=(255, 230, 0), width=4)
    txt = f"{Path(plate).stem}  conf={r['confidence']}  {r.get('reason', '')}"
    d.rectangle([0, 0, Wp, 26], fill=(0, 0, 0))
    d.text((6, 6), txt, fill=(255, 255, 255))
    im.save(dst)


# ---------------------------------------------------------------- CLI
def framing_of(stem):
    return stem.rsplit("--", 1)[-1] if "--" in stem else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("plates", nargs="+")
    ap.add_argument("--out", default="floor.json")
    ap.add_argument("--maps", default=None, help="cache dir for depth/segmentation maps (.npz)")
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--no-models", action="store_true", help="only use cached maps (never load a model)")
    ap.add_argument("--maps-only", action="store_true", help="only compute and cache maps (short locked run)")
    ap.add_argument("--overlay", default=None, help="write eval overlays (PNG) to this dir")
    ap.add_argument("--cutout", default=None, help="optional Lotus full-body cut-out drawn on the feet line in overlays")
    args = ap.parse_args()
    prev = json.load(open(args.out)) if os.path.exists(args.out) else {}
    models, res = None, {}
    for p in args.plates:
        stem = Path(p).stem
        key = file_key(p)
        cache = Path(args.maps) / f"{stem}-{key}.npz" if args.maps else None
        t0 = time.time()
        if cache and cache.exists():
            m = dict(np.load(cache))
            model_ms = int(m.pop("model_ms")) if "model_ms" in m else None
        else:
            if args.no_models:
                print(f"{stem}: no cached maps, skipped", file=sys.stderr); continue
            if models is None:
                models = Models(args.threads)
                print(f"models loaded in {models.load_s:.1f} s", file=sys.stderr)
            t1 = time.time()
            m = models.maps(Image.open(p))
            model_ms = round((time.time() - t1) * 1000)
            if cache:
                cache.parent.mkdir(parents=True, exist_ok=True)
                np.savez_compressed(cache, model_ms=np.array(model_ms), **m)
        if args.maps_only:
            print(f"{stem}: maps {model_ms} ms", file=sys.stderr); continue
        t2 = time.time()
        vp = vanishing_point(p)
        r = estimate(m, framing_of(stem), vp=vp)
        r.update(plate=str(p), key=key, model_ms=model_ms,
                 heur_ms=round((time.time() - t2) * 1000))
        rid = stem if stem not in res else f"{stem}#{key[:6]}"   # same file name from another folder: keep both
        res[rid] = r
        if args.overlay:
            Path(args.overlay).mkdir(parents=True, exist_ok=True)
            overlay(p, r, m, Path(args.overlay) / f"{rid}.png", args.cutout)
        print(f"{stem}: floor_y={r['floor_y']} x={r['x_range']} fig_h={r['fig_h']} conf={r['confidence']} ({r['reason']})", file=sys.stderr)
    import resource
    print(f"peak RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MB", file=sys.stderr)
    prev.update(res)
    with open(args.out, "w") as f:
        json.dump(prev, f, indent=1)


if __name__ == "__main__":
    main()
