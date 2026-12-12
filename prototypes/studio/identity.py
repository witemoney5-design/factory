"""Strict character identity verification (CPU, ONNX models via dghs-imgutils, MIT).

One render passes only if EVERY gate that applies to its framing passes. Gates come from the canon
(canon/lotus.json, identity.features). There is no weighted total that can outvote a failed gate:
a perfect face with long hair fails; the right hair with a red coat fails.

Gate kinds
- tags_any / tags_none: WD14 tagger scores, thresholds relative to the approved reference
- colour: measured on the character only (anime segmentation mask), so the background cannot help or hurt
    coat_white   enough near-white pixels (the coat)
    accent_green enough saturated green pixels (trim, streak, lantern)
    coat_neutral the white coat stays white: scene light may tint it a little, not recolour it
- ccip_head: CCIP distance between head crops of the render and the reference (face, hair, eyes)

Usage:  python identity.py canon.json image.png [frame] [lantern 0|1]
        python identity.py --calibrate canon.json   (writes identity-calibration.json)
"""
import json, sys, colorsys
from pathlib import Path
import numpy as np
from PIL import Image
from imgutils.tagging import get_wd14_tags
from imgutils.segment import segment_rgba_with_isnetis
from imgutils.detect import detect_heads
from imgutils.metrics import ccip_difference

HERE = Path(__file__).parent
_cache = {}


def tags(img):
    _, general, _ = get_wd14_tags(img, general_threshold=0.05, character_threshold=0.99)
    return {k.replace("_", " "): float(v) for k, v in general.items()}


def head_crop(img):
    im = Image.open(img).convert("RGB") if not isinstance(img, Image.Image) else img
    heads = detect_heads(im)
    if not heads: return None
    (x0, y0, x1, y1), _, _ = max(heads, key=lambda h: h[2])
    w, h = x1 - x0, y1 - y0
    pad = 0.25
    return im.crop((max(0, int(x0 - w * pad)), max(0, int(y0 - h * pad)), min(im.width, int(x1 + w * pad)), min(im.height, int(y1 + h * pad))))


def hair_mass(img):
    """Dark-pixel share beside the shoulders (0.6-1.6 head heights below the head, 0.55-1.3 head widths
    from the centre). Long hair falling behind the shoulders raises it; her sidelocks do not."""
    im = Image.open(img).convert("RGB")
    heads = detect_heads(im)
    if not heads: return None
    (x0, y0, x1, y1), _, _ = max(heads, key=lambda h: h[2]); w, h = x1 - x0, y1 - y0
    ya, yb = int(y1 + 0.6 * h), int(y1 + 1.6 * h)
    if yb > im.height: return None  # band not in frame (close-up): gate cannot apply
    _, rgba = segment_rgba_with_isnetis(im)
    a = np.asarray(rgba.convert("RGBA")).astype(np.float32) / 255
    m = a[..., 3] > 0.5; v = a[..., :3].max(-1)
    xs = np.abs(np.arange(im.width) - (x0 + x1) / 2)[None, :]
    side = np.zeros_like(m); side[ya:yb] = True
    side &= (xs > 0.55 * w) & (xs < 1.3 * w)
    return round(float(((v < 0.28) & m & side).sum() / max(1, (m & side).sum())), 4)


def colour_stats(img):
    mask, rgba = segment_rgba_with_isnetis(img)
    a = np.asarray(rgba.convert("RGBA")).astype(np.float32) / 255
    m = a[..., 3] > 0.5
    px = a[..., :3][m]
    if len(px) < 500: return {"pixels": int(len(px))}
    hsv = np.array([colorsys.rgb_to_hsv(*p) for p in px[:: max(1, len(px) // 40000)]])
    h, s, v = hsv[:, 0] * 360, hsv[:, 1], hsv[:, 2]
    white = (s < 0.22) & (v > 0.62)
    green = (h >= 95) & (h <= 165) & (s > 0.35) & (v > 0.25)
    bright = v > 0.62
    # hue cast of the bright pixels (vector mean so red 350 and 10 average to 0)
    hb, sb = h[bright], s[bright]
    cast = float(np.degrees(np.arctan2((sb * np.sin(np.radians(hb))).mean(), (sb * np.cos(np.radians(hb))).mean())) % 360) if bright.any() else None
    return {"pixels": int(m.sum()), "coat_white": round(float(white.mean()), 4), "accent_green": round(float(green.mean()), 4),
            "bright_sat": round(float(sb.mean()) if bright.any() else 0, 3), "bright_cast_deg": None if cast is None else round(cast, 1)}


def iris_green(img):
    """Share of green among the coloured pixels inside detected eye boxes (best visible eye).
    None when no eye is found (her right eye is under her hair, small faces may have none)."""
    from imgutils.detect import detect_eyes
    im = Image.open(img).convert("RGB") if isinstance(img, (str, Path)) else img.convert("RGB")
    heads = detect_heads(im)
    if not heads: return None
    (hx0, hy0, hx1, hy1), _, _ = heads[0]
    im = im.crop((hx0, hy0, hx1, hy1)).resize((512, max(1, int(512 * (hy1 - hy0) / max(1, hx1 - hx0)))))  # eyes are too small to find in a full-body frame
    best = None
    for (x0, y0, x1, y1), _, score in detect_eyes(im):
        if score < 0.35: continue
        a = np.asarray(im.crop((x0, y0, x1, y1))).astype(np.float32) / 255
        px = a.reshape(-1, 3)
        hsv = np.array([colorsys.rgb_to_hsv(*q) for q in px])
        col = (hsv[:, 1] > 0.25) & (hsv[:, 2] > 0.2)
        if col.sum() < 12: continue
        h = hsv[col, 0] * 360
        g = float(((h >= 75) & (h <= 175)).mean())
        best = g if best is None else max(best, g)
    return None if best is None else round(best, 3)


def reference_profile(canon):
    key = canon["reference"]
    if key not in _cache:
        ref = str((Path(canon["_dir"]) / canon["reference"]).resolve())
        _cache[key] = {"path": ref, "tags": tags(ref), "head": head_crop(ref), "colour": colour_stats(ref)}
    return _cache[key]


def _ref_head(canon, rel):
    k = "head:" + rel
    if k not in _cache: _cache[k] = head_crop(str((Path(canon["_dir"]) / rel).resolve()))
    return _cache[k]


def load_canon(p):
    c = json.loads(Path(p).read_text()); c["_dir"] = str(Path(p).parent)
    cal = Path(p).parent / "identity-calibration.json"
    c["_cal"] = json.loads(cal.read_text()) if cal.exists() else {}
    return c


def check(canon, img, frame="full", lantern=True):
    """Return {"pass": bool, "gates": {id: {...}}, "failed": [...]}. Every applicable gate must pass."""
    ref = reference_profile(canon)
    t = tags(str(img))
    col = None
    gates, failed = {}, []
    spec = canon["identity"]
    for f in spec["features"]:
        if frame not in f["frames"] or (f.get("when") == "lantern" and not lantern):
            continue
        g = {"ok": True}
        if "tags_any" in f:
            need = f.get("min", 0.35)
            best = max(f["tags_any"], key=lambda k: t.get(k, 0))
            g["any"] = {best: round(t.get(best, 0), 3)}
            if t.get(best, 0) < need: g["ok"] = False; g["why"] = f"none of {f['tags_any']} (best {best} {t.get(best, 0):.2f} < {need})"
        if g["ok"] and "tags_none" in f:
            for k in f["tags_none"]:
                limit = max(0.5, ref["tags"].get(k, 0) + 0.2)  # never stricter than what the reference itself scores
                if t.get(k, 0) >= limit:
                    g["ok"] = False; g["why"] = f"{k} {t[k]:.2f} >= {limit:.2f}"; break
        if g["ok"] and "colour" in f:
            col = col or colour_stats(str(img))
            rule = spec["colour"][f["colour"]]
            if f["colour"] == "coat_neutral":
                g["bright_sat"] = col.get("bright_sat")
                if col.get("bright_sat", 1) > rule["max_sat"]: g["ok"] = False; g["why"] = f"coat tinted by scene (sat {col.get('bright_sat')} > {rule['max_sat']}, cast {col.get('bright_cast_deg')} deg)"
            else:
                v = col.get(f["colour"], 0); g[f["colour"]] = v
                if v < rule["min"]: g["ok"] = False; g["why"] = f"{f['colour']} {v} < {rule['min']}"
        if g["ok"] and f.get("geometry") == "hair_mass":
            hm = hair_mass(str(img)); lim = spec["geometry"]["hair_mass"]["max"]; g["hair_mass"] = hm
            if hm is not None and hm > lim: g["ok"] = False; g["why"] = f"hair too long: mass beside shoulders {hm} > {lim}"
        if g["ok"] and f.get("measure") == "single_person":
            n = sum(1 for _, _, sc in detect_heads(str(img)) if sc >= 0.5); g["heads"] = n
            if n != 1: g["ok"] = False; g["why"] = f"{n} heads found; Lotus appears alone"
        if g["ok"] and f.get("measure") == "iris_green":
            ig = iris_green(str(img)); g["iris_green"] = ig
            lim = spec["colour"]["iris_green"]["min"]
            if ig is not None and ig < lim: g["ok"] = False; g["why"] = f"eye colour drifted: green share in iris {ig} < {lim}"
        if g["ok"] and f.get("ccip_head"):
            hc = head_crop(str(img))
            refs = spec.get("references")
            if refs:  # like with like: close-ups against the approved close-up, full shots against the full reference
                r_ = next(v for v in refs.values() if frame in v["frames"])
                limit = r_["head_max"]; rh = _ref_head(canon, r_["file"])
            else:
                limit = canon["_cal"].get("ccip_head_max", 0.12); rh = ref["head"]
            if hc is None or rh is None:
                g["ok"] = False; g["why"] = "no head found"
            else:
                d = float(ccip_difference(hc, rh)); g["distance"] = round(d, 3)
                if d > limit: g["ok"] = False; g["why"] = f"face/hair distance {d:.3f} > {limit:.3f}"
        gates[f["id"]] = g
        if not g["ok"]: failed.append(f"{f['id']}: {g['why']}")
    full = float(ccip_difference(str(img), ref["path"]))
    if full > spec["ccip_full_max"]: failed.append(f"overall: CCIP {full:.3f} > {spec['ccip_full_max']}")
    return {"pass": not failed, "failed": failed, "overall_ccip": round(full, 3), "gates": gates, "colour": col}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "--calibrate":
        canon = load_canon(a[1]); ref = reference_profile(canon)
        labels = json.loads(Path(a[2]).read_text())  # {"image": true/false} labelled by a person
        rows = []
        for p, same in labels.items():
            hc = head_crop(p)
            d = None if hc is None else round(float(ccip_difference(hc, ref["head"])), 4)
            rows.append({"image": p, "same": same, "head_ccip": d, "full_ccip": round(float(ccip_difference(p, ref["path"])), 4), "colour": colour_stats(p)})
        pos = [r["head_ccip"] for r in rows if r["same"] and r["head_ccip"] is not None]
        neg = [r["head_ccip"] for r in rows if not r["same"] and r["head_ccip"] is not None]
        sep = bool(pos and neg and max(pos) < min(neg))
        # separable: midpoint. Not separable: keep every true Lotus (max positive + 25%) and rely on the
        # other gates (hair length, gender, colours) to reject same-family look-alikes; this is recorded.
        thr = round((max(pos) + min(neg)) / 2, 4) if sep else round(max(pos) * 1.25, 4)
        out = {"ccip_head_max": thr, "separable": bool(pos and neg and max(pos) < min(neg)), "positives_max": max(pos) if pos else None,
               "negatives_min": min(neg) if neg else None, "reference_tags": {k: round(v, 3) for k, v in sorted(ref["tags"].items(), key=lambda x: -x[1])[:40]},
               "reference_colour": ref["colour"], "rows": rows}
        (Path(a[1]).parent / "identity-calibration.json").write_text(json.dumps(out, indent=1))
        print(json.dumps({k: v for k, v in out.items() if k not in ("rows", "reference_tags")}, indent=1))
        for r in rows: print(r["same"], r["head_ccip"], r["full_ccip"], r["colour"].get("coat_white"), r["colour"].get("accent_green"), r["colour"].get("bright_sat"), Path(r["image"]).name)
    else:
        canon = load_canon(a[0])
        r = check(canon, a[1], a[2] if len(a) > 2 else "full", (a[3] != "0") if len(a) > 3 else True)
        print(json.dumps(r, indent=1))
