"""Build a layered 2D animation rig from one painted frame.

  python -m prototypes.animation.rig.build <base.png> --out <rigdir> [--stage prep|variants|assemble|all]
                                            [--budget-min 22] [--lock /home/user/studio/heavy.lock]

Stages (each resumable; heavy model work always runs under the lock, at most --budget-min per hold):
  prep      detect head/face/eyes/mouth, segment parts (anime-seg + SAM), ground window/candles (Qwen3-VL),
            write the inpainting jobs                                     -> <rigdir>/work/
  variants  masked SDXL inpainting of mouth shapes, eye states, expressions; identity gates per candidate
  assemble  choose the best candidate per part (identity + measured openness/closure), upscale with
            Real-ESRGAN anime, cut layers (plate, body, head), paint weight maps, write sprites + rig.json
The rig player (Remotion, prototypes/animation/remotion) reads rig.json and a performance track.
"""
import argparse, json, os, re, shutil, subprocess, sys, time
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]  # factory/
PY = "/home/user/studio/.venv/bin/python"
LOCK = "/home/user/studio/heavy.lock"

QUALITY = "masterpiece, high score, great score, absurdres"
WHO = "1girl, solo, black hair, hair over one eye, green streaked hair, green eyes"
NEG = "lowres, bad anatomy, worst quality, low quality, blurry, 1boy, multiple girls, red eyes, blue eyes, aqua eyes, both eyes visible, extra mouth, extra eyes"

# Rhubarb mouth shapes as anime tags. Assumption: tag choice tuned by looking at the results.
VISEMES = {
    "A": ("closed mouth, pressed lips", "open mouth, teeth, smile", 0.6),
    "B": ("parted lips, clenched teeth, teeth", "closed mouth, tongue", 0.7),
    "C": ("open mouth", "closed mouth, tongue", 0.72),
    "D": ("open mouth, wide open mouth, upper teeth only", "closed mouth", 0.78),
    "E": (":o, open mouth, round mouth", "closed mouth, teeth, smile", 0.75),
    "F": ("pout, :o, small mouth, puckered lips", "open mouth, teeth, smile", 0.72),
    "G": ("upper teeth only, lip biting, parted lips", "open mouth, tongue", 0.72),
    "H": ("open mouth, tongue, tongue touching teeth", "closed mouth", 0.75),
}
MOUTH_REST = {"knowing": ("smirk, closed mouth, smug", "open mouth, teeth", 0.62),
              "ominous": ("closed mouth, serious, frown, worried", "smile, open mouth", 0.62)}
EYES = {"half": ("half-closed eyes, green eyes", "closed eyes, wide-eyed", 0.72, "eye"),
        "closed": ("closed eyes, eyelashes", "open eyes, green eyes, iris, pupils", 0.85, "eye"),
        "knowing": ("half-closed eyes, smug, green eyes", "closed eyes, wide-eyed", 0.68, "eyebrow"),
        "ominous": ("serious, narrowed eyes, furrowed brow, worried, green eyes", "closed eyes, smile", 0.68, "eyebrow")}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def ellipse(shape, cx, cy, rx, ry):
    m = Image.new("L", (shape[1], shape[0]), 0)
    ImageDraw.Draw(m).ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=255)
    return np.asarray(m) > 127


def save_mask(m, p):
    Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8) if m.dtype != np.uint8 else m).save(p)


def soft_from_hard(hard, feather=3.0, erode=2):
    """Paste-back weight: 1 deep inside, feathered at the edge, exactly 0 outside the repaint region."""
    h = cv2.erode(hard.astype(np.uint8), np.ones((2 * erode + 1, 2 * erode + 1), np.uint8))
    s = cv2.GaussianBlur(h.astype(np.float32), (0, 0), feather)
    s[~hard] = 0
    return (np.clip(s, 0, 1) * 255).astype(np.uint8)


def square_crop(cx, cy, side, W, H):
    side = int(min(side, W, H)); x0 = int(np.clip(cx - side / 2, 0, W - side)); y0 = int(np.clip(cy - side / 2, 0, H - side))
    return [x0, y0, side]


# ---------------------------------------------------------------- prep
def prep(base_png, work, lock=True):
    sys.path.insert(0, str(ROOT))
    from prototypes.animation.rig import parts
    work.mkdir(parents=True, exist_ok=True); (work / "masks").mkdir(exist_ok=True)
    img = Image.open(base_png).convert("RGB"); img.save(work / "base.png")
    W, H = img.size
    t = time.time()
    det, masks, mt = parts.segment(img, work)
    det["segment_s"] = round(time.time() - t, 1)
    np.savez_compressed(work / "masks.npz", matte=mt, **masks)
    parts.overlay(img, masks, work / "parts-overlay.png", det)
    fx0, fy0, fx1, fy1 = det["face"]; fw, fh = fx1 - fx0, fy1 - fy0
    face_f = parts.fill_holes(masks["face"])
    jobs = []
    # mouth: ellipse around the located mouth, extended downward for open shapes, kept inside the face
    mcx, mcy, mhw = det["mouth"]
    rx = max(mhw * 1.9, fw * 0.16); ry = rx * 0.8
    m_hard = ellipse((H, W), mcx, mcy + ry * 0.2, rx, ry) & cv2.erode(face_f.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
    save_mask(m_hard.astype(np.uint8) * 255, work / "masks" / "job-mouth.png"); save_mask(soft_from_hard(m_hard), work / "masks" / "job-mouth-soft.png")
    mcrop = square_crop(mcx, mcy - fh * 0.15, fw * 1.5, W, H)
    def mj(name, group, tags, neg, strength, seed):
        return {"name": name, "group": group, "mask": str(work / "masks" / "job-mouth.png"), "soft": str(work / "masks" / "job-mouth-soft.png"),
                "crop": mcrop, "prompt": f"{QUALITY}, {WHO}, {tags}, looking at viewer, face focus", "negative": f"{NEG}, {neg}",
                "strength": strength, "seeds": [seed]}
    for k, (tags, neg, st) in VISEMES.items(): jobs.append(mj(f"mouth_{k}", "mouth", tags, neg, st, 1000 + ord(k)))
    for k, (tags, neg, st) in MOUTH_REST.items(): jobs.append(mj(f"rest_{k}", "mouth_rest", tags, neg, st, 2000 + len(k)))
    # eyes: the visible eye (largest detection); expression masks include the brow above it
    if det["eyes"]:
        ex0, ey0, ex1, ey1, _ = det["eyes"][0]; ew, eh = ex1 - ex0, ey1 - ey0; ecx, ecy = (ex0 + ex1) / 2, (ey0 + ey1) / 2
        hair_d = cv2.dilate(masks["hair"].astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
        e_hard = ellipse((H, W), ecx, ecy, ew * 0.72, eh * 0.85)
        b_hard = (e_hard | ellipse((H, W), ecx, ecy - eh * 0.55, ew * 0.8, eh * 1.15))
        # keep the hair that covers the eye untouched (it stays pixel-identical; the iris shows through gaps only)
        e_hard &= ~(hair_d & ~ellipse((H, W), ecx, ecy, ew * 0.5, eh * 0.5))
        b_hard &= ~(hair_d & ~e_hard)
        for nm, m in (("eye", e_hard), ("eyebrow", b_hard)):
            save_mask(m.astype(np.uint8) * 255, work / "masks" / f"job-{nm}.png"); save_mask(soft_from_hard(m), work / "masks" / f"job-{nm}-soft.png")
        ecrop = square_crop(ecx, ecy + eh * 0.3, fw * 1.3, W, H)
        for k, (tags, neg, st, mk) in EYES.items():
            jobs.append({"name": f"eyes_{k}", "group": "eyes", "mask": str(work / "masks" / f"job-{mk}.png"), "soft": str(work / "masks" / f"job-{mk}-soft.png"),
                         "crop": ecrop, "prompt": f"{QUALITY}, {WHO}, {tags}, looking at viewer, face focus", "negative": f"{NEG}, {neg}",
                         "strength": st, "seeds": [3000 + len(k) * 7]})
    jobs += sketch_jobs(jobs, det)
    for j in jobs: j.setdefault("res", 832)
    (work / "jobs.json").write_text(json.dumps(jobs, indent=1))
    (work / "parts.json").write_text(json.dumps(det, indent=1))
    log("prep done", json.dumps(det))
    # environment grounding (window/candles); optional, failures leave rain/candles to colour rules
    env_p = work / "env.json"
    if not env_p.exists():
        cmd = [PY, "-m", "prototypes.animation.rig.env", str(work / "base.png"), str(env_p)]
        if lock: cmd = ["flock", LOCK] + cmd
        subprocess.call(cmd, cwd=str(ROOT))
    if not env_p.exists():  # grounding unavailable: colour rules only (or a hand-made env.json, the manual fallback)
        env_p.write_text(json.dumps({"items": [], "source": "none"}))
    return det


def sketch_jobs(jobs, det):
    """Mouth jobs guided by a rough drawing at the base mouth position (variants.sketch_mouth): free inpainting
    moved the mouth up to ~20 px between shapes (measured on mouth_A, 2026-12-18); a drawn guide pins it."""
    cx, cy, hw = det["mouth"]; out = []
    for j in jobs:
        if j["group"] not in ("mouth", "mouth_rest"): continue
        k = j["name"].split("_", 1)[1]; kind = k if j["group"] == "mouth" else f"rest_{k}"
        out.append(dict(j, name=f"mouthsk_{k}" if j["group"] == "mouth" else f"restsk_{k}", strength=0.55 if j["group"] == "mouth" else 0.5,
                        sketch={"cx": cx, "cy": cy, "hw": hw, "kind": kind}, seeds=[j["seeds"][0] + 50]))
    return out


# ---------------------------------------------------------------- variants
def run_variants(work, budget, lock=True, only=""):
    cmd = [PY, "-m", "prototypes.animation.rig.variants", str(work), "--budget-min", str(budget)] + (["--only", only] if only else [])
    if lock: cmd = ["flock", LOCK] + cmd
    return subprocess.call(cmd, cwd=str(ROOT))


# ---------------------------------------------------------------- measures used to pick candidates
def mouth_open(img, hard):
    """Share of the mouth mask that is mouth interior (dark or red/pink, not skin). Measured per candidate."""
    a = np.asarray(img.convert("RGB")).astype(np.float32) / 255
    c = cv2.cvtColor((a * 255).astype(np.uint8), cv2.COLOR_RGB2HSV_FULL).astype(np.float32)
    h, s, v = c[..., 0] * 360 / 256, c[..., 1] / 255, c[..., 2] / 255
    inner = ((v < 0.35) | ((s > 0.35) & ((h < 20) | (h > 330)) & (v < 0.85))) & hard
    return float(inner.sum() / max(1, hard.sum()))


def teeth(img, hard):
    a = np.asarray(img.convert("RGB")).astype(np.float32) / 255
    v = a.max(-1); s = (a.max(-1) - a.min(-1)) / np.maximum(1e-3, a.max(-1))
    return float(((v > 0.8) & (s < 0.12) & hard).sum() / max(1, hard.sum()))


def eye_open_share(img, box):
    """Visible iris of any colour from yellow to teal in the eye box. Closed eye: near 0."""
    x0, y0, x1, y1 = box[:4]
    a = np.asarray(img.convert("RGB").crop((x0, y0, x1, y1))).astype(np.uint8)
    c = cv2.cvtColor(a, cv2.COLOR_RGB2HSV_FULL).astype(np.float32)
    h, s, v = c[..., 0] * 360 / 256, c[..., 1] / 255, c[..., 2] / 255
    # sclera is not counted: in a dim scene it is no brighter than the skin (measured 2026-12-18)
    return float(((h > 28) & (h < 185) & (s > 0.2) & (v > 0.15)).mean())  # yellow drift reads as hue 30-45 here


def iris_hue(img, box):
    """Mean hue (deg) of the coloured iris pixels in the eye box; None if too few."""
    x0, y0, x1, y1 = box[:4]
    a = np.asarray(img.convert("RGB").crop((x0, y0, x1, y1))).astype(np.uint8)
    c = cv2.cvtColor(a, cv2.COLOR_RGB2HSV_FULL).astype(np.float32)
    h, s, v = c[..., 0] * 360 / 256, c[..., 1] / 255, c[..., 2] / 255
    m = (h > 40) & (h < 190) & (s > 0.25) & (v > 0.2)
    return float(np.median(h[m])) if m.sum() > 15 else None


def iris_share(img, box):
    """Green iris pixels in the eye box: open eye high, closed eye near zero."""
    x0, y0, x1, y1 = box[:4]
    a = np.asarray(img.convert("RGB").crop((x0, y0, x1, y1))).astype(np.uint8)
    c = cv2.cvtColor(a, cv2.COLOR_RGB2HSV_FULL).astype(np.float32)
    h, s, v = c[..., 0] * 360 / 256, c[..., 1] / 255, c[..., 2] / 255
    return float(((h > 75) & (h < 180) & (s > 0.2) & (v > 0.15)).mean())


# ---------------------------------------------------------------- assemble
def to_rig(arr_or_img, geo, resample=Image.LANCZOS):
    """base resolution -> rig resolution (scale to the rig height, centre-crop the width)."""
    im = arr_or_img if isinstance(arr_or_img, Image.Image) else Image.fromarray(arr_or_img)
    s = geo["scale"]; w = round(im.width * s); h = round(im.height * s)
    im = im.resize((w, h), resample)
    return im.crop((geo["ox"], 0, geo["ox"] + geo["W"], geo["H"]))


def choose(work, det):
    vlog = json.loads((work / "variants.json").read_text()) if (work / "variants.json").exists() else {}
    base = Image.open(work / "base.png").convert("RGB")
    jobs = {j["name"]: j for j in json.loads((work / "jobs.json").read_text())}
    mhard = np.asarray(Image.open(work / "masks" / "job-mouth.png")) > 127
    rows, pick = [], {}
    base_open = mouth_open(base, mhard); base_iris = iris_share(base, det["eyes"][0]) if det["eyes"] else None
    for key, r in vlog.items():
        im = Image.open(r["file"]).convert("RGB")
        r = dict(r, key=key)
        if r["group"].startswith("mouth"): r["open"] = round(mouth_open(im, mhard), 4); r["teeth"] = round(teeth(im, mhard), 4)
        if r["group"] == "eyes" and det["eyes"]: r["iris"] = round(iris_share(im, det["eyes"][0]), 4); r["eyeball"] = round(eye_open_share(im, det["eyes"][0]), 4); r["iris_hue"] = iris_hue(im, det["eyes"][0])
        rows.append(r)
    # closed and half-closed eyes hide the iris by design, so the iris-colour gate cannot apply to them;
    # every other gate (face CCIP against the canon close-up included) still must pass
    def closing(r):
        """Closed and half-closed eyes hide the iris: the iris-colour and eye-colour-tag gates cannot apply. The face
        gate is then judged against the base frame (studio/expressions.py rule, <= 0.04), every other gate must pass."""
        if re.fullmatch(r"eyes(sk\d*)?_(half|closed)", r["job"]) is None or not r.get("failed"): return False
        if not all(f.startswith(("iris_colour", "eyes:", "face:")) for f in r["failed"]): return False
        if any(f.startswith("face:") for f in r["failed"]):
            if r.get("face_vs_base") is None:
                sys.path.insert(0, "/home/user/studio"); import identity
                from imgutils.metrics import ccip_difference
                r["face_vs_base"] = round(float(ccip_difference(identity.head_crop(r["file"]), identity.head_crop(str(work / "base.png")))), 3)
            return r["face_vs_base"] <= 0.04
        return True
    for r in rows:
        if closing(r): r["pass_note"] = "iris gate not applicable to a closing eye"
    rev = json.loads((work / "review.json").read_text()) if (work / "review.json").exists() else {}
    for r in rows:
        if r["key"] in rev.get("reject", {}): r["rejected_by_review"] = rev["reject"][r["key"]]
    ok = [r for r in rows if (r.get("pass") is not False or closing(r)) and not r.get("rejected_by_review")]
    # mouth: target openness ordering (Assumption): A ~ rest < G < B < F < H < E < C < D
    target = {"A": 0.0, "G": 0.15, "B": 0.25, "F": 0.3, "H": 0.5, "E": 0.55, "C": 0.6, "D": 1.0}
    for v in target:
        c = [r for r in ok if r["job"] == f"mouthsk_{v}"] or [r for r in ok if r["job"] == f"mouth_{v}"]
        if not c: continue
        if v in ("A",): best = min(c, key=lambda r: r["open"])
        elif v in ("D", "C", "E", "H"): best = max(c, key=lambda r: r["open"])
        else: best = c[0]
        pick[f"mouth_{v}"] = best
    for k in ("rest_knowing", "rest_ominous"):
        c = [r for r in ok if r["job"] == k.replace("rest_", "restsk_")] or [r for r in ok if r["job"] == k]
        if c: pick[k] = min(c, key=lambda r: r["open"])
    for k in ("eyes_half", "eyes_closed", "eyes_knowing", "eyes_ominous"):
        c = [r for r in ok if re.fullmatch(r"eyessk\d*_" + k.split("_")[1], r["job"])] or [r for r in ok if r["job"] == k]
        if k == "eyes_closed" and det["eyes"]:  # a "closed" eye must actually hide the eyeball (measured)
            b_eye = eye_open_share(base, det["eyes"][0])
            c = [r for r in c if r.get("eyeball", 1) < 0.25 * b_eye]
        if not c: continue
        pick[k] = min(c, key=lambda r: r.get("iris", 0)) if k == "eyes_closed" else c[0]
    if "eyes_knowing" not in pick and "eyes_half" in pick: pick["eyes_knowing"] = pick["eyes_half"]
    if "eyes_closed" not in pick and det["eyes"]:
        r = procedural_closed_eye(work, base, det); jobs[r["job"]] = r["jobdef"]; pick["eyes_closed"] = r; rows.append({k: v for k, v in r.items() if k != "jobdef"})
    rep = {"base_open": round(base_open, 4), "base_iris": base_iris, "candidates": rows, "picked": {k: v["key"] for k, v in pick.items()}}
    (work / "choice.json").write_text(json.dumps(rep, indent=1))
    return pick, jobs


def procedural_closed_eye(work, base, det, frac=1.0, name="eyes_closed_proc"):
    """Anime closed eye drawn from the base: the eye opening is filled with the skin tone measured under the eye and
    a lash arc is drawn across it. Used when no inpainted candidate really closes the eye (2026-12-18: the
    inpainted "closed" candidate kept an open, yellow iris)."""
    from PIL import ImageDraw
    a = np.asarray(base).astype(np.float32); H, W = a.shape[:2]
    x0, y0, x1, y1 = det["eyes"][0][:4]; ew, eh = x1 - x0, y1 - y0; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    c = cv2.cvtColor(a.astype(np.uint8), cv2.COLOR_RGB2HSV_FULL).astype(np.float32); h, s_, v = c[..., 0] * 360 / 256, c[..., 1] / 255, c[..., 2] / 255
    el = ellipse((H, W), cx, cy, ew * 0.52, eh * 0.5)
    open_ = ((v > 0.55) & (s_ < 0.3)) | ((h > 70) & (h < 185) & (s_ > 0.15)) | (v < 0.3)
    opening = cv2.morphologyEx((open_ & el).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)) > 0
    opening = cv2.dilate(opening.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) & ellipse((H, W), cx, cy, ew * 0.6, eh * 0.62)
    below = a[int(y1 + 2):int(y1 + 10), int(x0 + ew * 0.2):int(x1 - ew * 0.2)].reshape(-1, 3)
    skin = np.median(below, 0)
    yy = np.mgrid[0:H, 0:W][0].astype(np.float32)
    shade = 1 - 0.12 * np.clip((cy + eh * 0.2 - yy) / eh, 0, 1)  # lid shadow towards the top
    ys, xs = np.nonzero(opening)
    if frac >= 1:
        out = a.copy(); out[opening] = (skin[None, :] * shade[opening][:, None])
        im = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
        lx0, lx1 = xs.min() + 2, xs.max() - 2; ly = cy + eh * 0.12
        pts = [(x, ly + eh * 0.16 * (1 - ((x - (lx0 + lx1) / 2) / ((lx1 - lx0) / 2)) ** 2)) for x in np.linspace(lx0, lx1, 24)]
        d.line(pts, fill=(48, 28, 34), width=3, joint="curve")
        d.line([pts[-1], (pts[-1][0] + ew * 0.08, pts[-1][1] - eh * 0.1)], fill=(48, 28, 34), width=2)  # outer lash flick
    else:  # upper lid lowered to `frac` of the opening: skin above the cut, a thick lash line on it
        cut = ys.min() + frac * (ys.max() - ys.min()); lid = opening & (yy < cut)
        out = a.copy(); out[lid] = skin[None, :] * shade[lid][:, None]
        im = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
        row = np.nonzero(opening[int(cut)])[0]
        if len(row): d.line([(row.min() - 2, cut + 1), ((row.min() + row.max()) / 2, cut - 1), (row.max() + 3, cut - 3)], fill=(40, 24, 30), width=4, joint="curve")
        opening = cv2.dilate(lid.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
    hard = cv2.dilate(opening.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    soft = soft_from_hard(hard, feather=1.5, erode=1)
    res = np.asarray(im).astype(np.float32); sw = soft.astype(np.float32)[..., None] / 255
    full = np.clip(a * (1 - sw) + res * sw + 0.5, 0, 255).astype(np.uint8)
    f = work / "variants" / f"{name}.png"; Image.fromarray(full).save(f)
    save_mask(hard.astype(np.uint8) * 255, work / "masks" / f"job-{name}.png"); save_mask(soft, work / "masks" / f"job-{name}-soft.png")
    jd = {"name": name, "group": "eyes", "mask": str(work / "masks" / f"job-{name}.png"), "soft": str(work / "masks" / f"job-{name}-soft.png")}
    return {"job": name, "group": "eyes", "key": name, "file": str(f), "pass": None, "procedural": True,
            "iris": round(iris_share(Image.fromarray(full), det["eyes"][0]), 4), "jobdef": jd}


def blur(m, s):
    return cv2.GaussianBlur(m.astype(np.float32), (0, 0), s)


def smooth(x0, x1, x):
    u = np.clip((x - x0) / (x1 - x0 + 1e-6), 0, 1); return u * u * (3 - 2 * u)


def assemble(work, out, sheet=True):
    sys.path.insert(0, str(ROOT))
    from prototypes.animation.rig import upscale, parts
    out.mkdir(parents=True, exist_ok=True); (out / "sprites").mkdir(exist_ok=True)
    det = json.loads((work / "parts.json").read_text())
    base = Image.open(work / "base.png").convert("RGB"); bw, bh = base.size
    RW, RH = 1080, 1920
    s = RH / bh; ox = (round(bw * s) - RW) // 2
    geo = {"scale": s, "ox": ox, "W": RW, "H": RH}
    P = lambda x, y: (x * s - ox, y * s)  # base px -> rig px
    t0 = time.time()
    fast = os.environ.get("RIG_FAST_UPSCALE") == "1"  # Lanczos only: for quick player tests, never for delivery
    up4 = (lambda im: im.resize((im.width * 4, im.height * 4), Image.LANCZOS)) if fast else upscale.upscale4
    up_p = work / "base_up4.png"
    if fast: up = up4(base)
    else:
        if not up_p.exists(): upscale.upscale4(base).save(up_p)
        up = Image.open(up_p)
    hi = up.resize((round(bw * s), round(bh * s)), Image.LANCZOS).crop((ox, 0, ox + RW, RH))
    log(f"upscaled base in {time.time() - t0:.0f}s")
    A = np.asarray(hi).astype(np.float32) / 255
    M = dict(np.load(work / "masks.npz"))
    R = lambda m: (np.asarray(to_rig((np.clip(np.asarray(m, np.float32), 0, 1) * 255).astype(np.uint8), geo, Image.BILINEAR)).astype(np.float32) / 255)
    matte = R(M["matte"]); head = R(M["head"]) * np.clip(matte * 1.5, 0, 1); hair = R(M["hair"]); face = R(parts.fill_holes(M["face"]).astype(np.float32))
    char = (matte > 0.5)
    yy, xx = np.mgrid[0:RH, 0:RW].astype(np.float32)
    hx0, hy0 = P(det["head"][0], det["head"][1]); hx1, hy1 = P(det["head"][2], det["head"][3])
    fx0, fy0 = P(det["face"][0], det["face"][1]); fx1, fy1 = P(det["face"][2], det["face"][3])
    fw, fh, hw, hh = fx1 - fx0, fy1 - fy0, hx1 - hx0, hy1 - hy0
    fcx, fcy = (fx0 + fx1) / 2, (fy0 + fy1) / 2
    # ---- layers
    headb = head > 0.5
    body_only = char & ~headb
    # thin hair strands the head mask missed (rim-lit outlines, loose tips) would stay behind on the body layer
    # and double when the head moves: every small piece of "body" that is not part of the torso goes to the head
    n, lab, st, _ = cv2.connectedComponentsWithStats(body_only.astype(np.uint8), 8)
    if n > 2:
        big = st[1:, cv2.CC_STAT_AREA].max()
        small = np.isin(lab, [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] < 0.03 * big])
        near = cv2.dilate(headb.astype(np.uint8), np.ones((61, 61), np.uint8)).astype(bool)
        moved = small & near
        headb |= moved; body_only &= ~moved; head = np.maximum(head, moved * matte)
    # body support: everything at or below the top of the body in each column (so the body continues under hair and chin)
    top = np.full(RW, RH, np.int32)
    cols = np.nonzero(body_only.any(0))[0]
    for x in cols:
        ys = np.nonzero(body_only[:, x])[0]; ys = ys[ys > fcy]
        if len(ys): top[x] = ys.min()
    top = np.asarray(cv2.blur(top.astype(np.float32)[None], (61, 1))[0])
    support = (yy >= top[None, :]) & (cv2.dilate(char.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0)
    support |= body_only
    # under the chin: the neck/collar continues up to the chin line
    neck_zone = (np.abs(xx - fcx) < fw * 0.38) & (yy > fy1 - fh * 0.4) & (yy < fy1 + fh * 0.6) & headb
    support |= neck_zone
    fill_region = support & headb
    img8 = (A * 255).astype(np.uint8)
    body_rgb = cv2.inpaint(img8, cv2.dilate(fill_region.astype(np.uint8), np.ones((5, 5), np.uint8)), 9, cv2.INPAINT_TELEA)
    # under the chin the neck continues upward: extend each column's top body pixel (neck shadow) instead of a
    # Telea smear, which copied the jawline and showed as a torn double edge when the head turned (v1 review)
    xs_n = np.nonzero(np.abs(np.arange(RW) - fcx) < fw * 0.4)[0]
    tops, srcs = [], []
    for x in xs_n:
        col = np.nonzero(body_only[int(fcy):, x])[0]
        y0_ = int(fcy) + col[0] if len(col) else -1
        tops.append(y0_); srcs.append(img8[min(RH - 1, y0_ + 4), x] if y0_ >= 0 else np.zeros(3, np.uint8))
    srcs = np.array(srcs, np.float32)
    # median across neighbouring columns so one bright collar pixel does not become a streak
    srcs = np.stack([np.median(srcs[max(0, i - 12):i + 13], 0) for i in range(len(srcs))])
    for x, y0_, src in zip(xs_n, tops, srcs):
        if y0_ < 0: continue
        m = fill_region[:y0_, x]
        body_rgb[:y0_, x][m] = src.astype(np.uint8)
    nz = np.zeros((RH, RW), bool); nz[:, xs_n] = True; nz &= fill_region
    sm = cv2.GaussianBlur(body_rgb, (0, 0), 12)  # a soft shadowed neck: vertical streaks showed at head turns (v2 review)
    body_rgb = np.where(nz[..., None], sm, body_rgb)
    body_a = np.where(fill_region, 1.0, np.where(body_only, matte, 0))
    body_a = np.maximum(body_a, blur(support & char, 1.0) * (support & char))
    # plate: the room without Lotus (Telea fill at half resolution; only slivers at her silhouette are ever seen)
    small = cv2.resize(img8, (RW // 2, RH // 2), interpolation=cv2.INTER_AREA)
    cm = cv2.resize(cv2.dilate(char.astype(np.uint8), np.ones((21, 21), np.uint8)), (RW // 2, RH // 2), interpolation=cv2.INTER_NEAREST)
    pf = cv2.resize(cv2.inpaint(small, cm, 15, cv2.INPAINT_TELEA), (RW, RH), interpolation=cv2.INTER_CUBIC)
    plate = np.where(cv2.dilate(char.astype(np.uint8), np.ones((21, 21), np.uint8))[..., None] > 0, pf, img8)
    Image.fromarray(plate).save(out / "plate.png")
    Image.fromarray(np.dstack([body_rgb, (np.clip(body_a, 0, 1) * 255).astype(np.uint8)])).save(out / "body.png")
    head_a = np.clip(blur(head, 0.8), 0, 1)
    Image.fromarray(np.dstack([img8, (head_a * 255).astype(np.uint8)])).save(out / "head.png")
    hi.save(out / "base.png")
    # ---- weight maps
    hair_w = hair * smooth(hy0 + 0.2 * hh, hy1 + 0.1 * hh, yy) ** 1.2
    hair_w = np.clip(blur(hair_w, 10) * np.clip(blur(hair > 0.5, 4) * 1.5, 0, 1), 0, 1)
    r2 = ((xx - (hx0 + hx1) / 2) / (hw * 0.55)) ** 2 + ((yy - (hy0 + hy1) / 2) / (hh * 0.6)) ** 2
    zh = np.sqrt(np.clip(1 - r2, 0, 1))
    rf = ((xx - fcx) / (fw * 0.62)) ** 2 + ((yy - fcy - fh * 0.05) / (fh * 0.72)) ** 2
    zf = np.sqrt(np.clip(1 - rf, 0, 1))
    z = np.clip(blur((0.35 * zh + 0.65 * zf) * (head > 0.3), 18), 0, 1)
    shoulder_y = np.percentile(top[cols], 20) if len(cols) else RH * 0.5
    breath = np.clip(blur(support * (0.25 + 0.75 * (1 - smooth(shoulder_y, RH, yy))), 12), 0, 1)
    mcx, mcy = P(det["mouth"][0], det["mouth"][1])
    jaw = smooth(mcy - fh * 0.02, fy1 - fh * 0.02, yy) * (np.abs(xx - mcx) < fw * 0.45)
    jaw = np.clip(blur(jaw * cv2.dilate((face > 0.5).astype(np.uint8), np.ones((9, 9), np.uint8)), 6), 0, 1)
    w1 = np.dstack([hair_w, 0.5 + 0.5 * z, breath, jaw])
    # w2: window/rain, candle light, lantern light, brow
    env = json.loads((work / "env.json").read_text()) if (work / "env.json").exists() else {"items": []}
    win = np.zeros((RH, RW), np.float32); cand = np.zeros((RH, RW), np.float32)
    hsv = cv2.cvtColor(img8, cv2.COLOR_RGB2HSV_FULL).astype(np.float32); Hh, Ss, Vv = hsv[..., 0] * 360 / 256, hsv[..., 1] / 255, hsv[..., 2] / 255
    flames = []
    for it in env.get("items", []):
        x0, y0 = P(it["box"][0], it["box"][1]); x1, y1 = P(it["box"][2], it["box"][3])
        if "window" in it["label"]:
            m = np.zeros((RH, RW), np.float32); m[int(max(0, y0)):int(y1), int(max(0, x0)):int(x1)] = 1
            win = np.maximum(win, m * ~char)
        elif any(k in it["label"] for k in ("candle", "lamp", "light", "flame")):
            flames.append(((x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0)))
    # colour rule for flames the grounding missed: small, very bright, warm blobs in the room
    warm = ((Hh > 15) & (Hh < 65) & (Ss > 0.25) & (Vv > 0.9) & ~char).astype(np.uint8)
    n, lab, st, cen = cv2.connectedComponentsWithStats(warm, 8)
    for i in range(1, n):
        if 15 < st[i, cv2.CC_STAT_AREA] < 4000: flames.append((cen[i][0], cen[i][1], max(st[i, 2], st[i, 3])))
    lum = 0.25 + 0.75 * A.mean(-1)
    for (cx, cy, sz) in flames[:12]:
        d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / (max(60, sz * 6) ** 2)
        cand = np.maximum(cand, 1 / (1 + d2))
    cand = np.clip(cand * lum, 0, 1)
    flame_src = "candles" if flames else "lantern"  # no candle painted: the lantern flame is what flickers
    lan_w = np.zeros((RH, RW), np.float32)
    lp = det.get("lantern")
    lant = R(M["lantern"]) if M["lantern"].any() else np.zeros((RH, RW), np.float32)
    if lp is not None:
        lx, ly = P(*lp)
        d2 = ((xx - lx) ** 2 + (yy - ly) ** 2) / ((RW * 0.35) ** 2)
        lan_w = np.clip(np.maximum(1 / (1 + 3 * d2) * lum * 0.8, lant), 0, 1)
    brow = np.zeros((RH, RW), np.float32); eye_open = np.zeros((RH, RW), np.float32); iris = np.zeros((RH, RW), np.float32)
    sclera = [0.92, 0.92, 0.95]; eye_rect = None
    if det["eyes"]:
        ex0, ey0 = P(det["eyes"][0][0], det["eyes"][0][1]); ex1, ey1 = P(det["eyes"][0][2], det["eyes"][0][3]); ew, eh = ex1 - ex0, ey1 - ey0
        ecx, ecy = (ex0 + ex1) / 2, (ey0 + ey1) / 2; eye_rect = [ex0, ey0, ew, eh]
        brow = blur(ellipse((RH, RW), ecx, ey0 - eh * 0.35, ew * 0.75, eh * 0.55).astype(np.float32), eh * 0.25)
        brow *= 1 - smooth(ey0 - eh * 0.05, ey0 + eh * 0.3, yy)  # the eye itself stays
        box = np.zeros((RH, RW), bool); box[int(ey0):int(ey1), int(ex0):int(ex1)] = True
        el = ellipse((RH, RW), ecx, ecy, ew * 0.5, eh * 0.48) & box
        green = (Hh > 70) & (Hh < 185) & (Ss > 0.18) & (Vv > 0.12)
        bright = (Vv > 0.62) & (Ss < 0.25)
        iris_b = parts.largest_cc(cv2.morphologyEx((green & el).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)).astype(bool)) if (green & el).any() else np.zeros_like(el)
        iris_b = parts.fill_holes(iris_b)
        opening = parts.fill_holes(cv2.morphologyEx(((bright | iris_b) & el).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)).astype(bool))
        opening = cv2.erode(opening.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        sc = A[opening & bright & ~iris_b]
        if len(sc) > 20: sclera = [float(v) for v in np.median(sc, 0)]
        eye_open = blur(opening, 1.0); iris = blur(iris_b, 0.8)
    if not flames: cand = lan_w * 0.9
    w2 = np.dstack([blur(win, 3), cand, lan_w, brow])
    coat = np.clip(blur(support * smooth(shoulder_y + 0.1 * RH, RH, yy) * ~(lant > 0.5), 20), 0, 1)
    gest = np.zeros((RH, RW), np.float32)
    if lp is not None:
        hands = (R(M["char"]) > 0.5) & (R(parts.skin_mask(np.asarray(base).astype(np.float32) / 255).astype(np.float32)) > 0.5) & (yy > fy1 + fh * 0.6)
        g = np.maximum(lant > 0.5, hands)
        gest = np.clip(blur(cv2.dilate(g.astype(np.uint8), np.ones((9, 9), np.uint8)), 14) * 1.3, 0, 1) * (support | (lant > 0.5))
    neckf = np.exp(-(((xx - fcx) / (fw * 0.7)) ** 2 + ((yy - fy1) / (fh * 0.45)) ** 2)) * support
    w3 = np.dstack([coat, eye_open, gest, neckf])
    w4 = np.dstack([iris, np.zeros_like(iris), np.zeros_like(iris), np.ones_like(iris)])
    for nm, w in (("w1", w1), ("w2", w2), ("w3", w3), ("w4", w4)):
        Image.fromarray((np.clip(w, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(out / f"{nm}.png")
    # ---- sprites
    pick, jobs = choose(work, det)
    sprites, mouth, rest, eyes = {}, {}, {}, {}
    for name, r in pick.items():
        j = jobs[r["job"]]
        soft = np.asarray(Image.open(j["soft"])).astype(np.float32) / 255
        ys, xs = np.nonzero(soft > 0)
        m = 20; bx0, by0, bx1, by1 = max(0, xs.min() - m), max(0, ys.min() - m), min(bw, xs.max() + m + 1), min(bh, ys.max() + m + 1)
        # tone match: inpainting can shift the skin tone inside the mask (a visible lighter oval, seen on mouth_C);
        # remove the median offset measured on the mask's outer ring, inside the mask only
        vfull = np.asarray(Image.open(r["file"]).convert("RGB")).astype(np.float32); bfull = np.asarray(base).astype(np.float32)
        ring = (soft > 0.03) & (soft < 0.6)
        off = np.median((bfull - vfull)[ring], axis=0) if ring.sum() > 30 else np.zeros(3)
        vfull = np.clip(vfull + off[None, None, :] * (soft[..., None] > 0), 0, 255)
        sprites_off = [round(float(o), 1) for o in off]
        hue_fix = 0.0
        if r["group"] == "eyes" and det["eyes"] and not r.get("procedural"):
            # inpainting drifts the iris toward yellow (median hue 63-87 deg against 163 on the base, measured
            # 2026-12-18): rotate the iris hue back to the base inside the mask
            bh_ = iris_hue(base, det["eyes"][0]); vh_ = iris_hue(Image.fromarray(vfull.astype(np.uint8)), det["eyes"][0])
            if bh_ is not None and vh_ is not None and abs(bh_ - vh_) > 8:
                hue_fix = bh_ - vh_
                hsv_ = cv2.cvtColor(vfull.astype(np.uint8), cv2.COLOR_RGB2HSV_FULL).astype(np.float32)
                hh_ = hsv_[..., 0] * 360 / 256
                irisy = (hh_ > 35) & (hh_ < 190) & (hsv_[..., 1] > 50) & (soft > 0)
                hsv_[..., 0] = np.where(irisy, ((hh_ + hue_fix) % 360) * 256 / 360, hsv_[..., 0])
                vfull = cv2.cvtColor(np.clip(hsv_, 0, 255).astype(np.uint8), cv2.COLOR_HSV2RGB_FULL).astype(np.float32)
        var = Image.fromarray(vfull.astype(np.uint8)).crop((bx0, by0, bx1, by1))
        u = up4(var)
        # place the crop in rig space: rig = base*s - ox
        rx0, ry0 = bx0 * s - ox, by0 * s
        w_, h_ = round((bx1 - bx0) * s), round((by1 - by0) * s)
        u = np.asarray(u.resize((w_, h_), Image.LANCZOS)).astype(np.float32) / 255
        sm = cv2.resize(soft[by0:by1, bx0:bx1], (w_, h_), interpolation=cv2.INTER_LINEAR)
        # alpha 1 wherever the variant differs; feather outward into the band where variant == base
        a = np.clip(blur((sm > 0.01).astype(np.float32), 2.0) * 1.6, 0, 1) * (cv2.dilate((sm > 0.01).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0)
        # snap to integer rig pixels so sprite texels line up with the layer texels
        ix0, iy0 = int(round(rx0)), int(round(ry0))
        spr = np.dstack([u, a]); fn = f"sprites/{name}.png"
        Image.fromarray((np.clip(spr, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(out / fn)
        sprites[name] = {"file": fn, "rect": [ix0, iy0, w_, h_], "candidate": r["key"], "identity_pass": r.get("pass"), "face_vs_base": r.get("face_vs_base"), "face": r.get("face"), "tone_offset": sprites_off, "iris_hue_fix": round(hue_fix, 1)}
        if name.startswith("mouth_"): mouth[name[6:]] = name
        elif name.startswith("rest_"): rest[name[5:]] = name
        elif name.startswith("eyes_"): eyes[name[5:]] = name
    # shapes without an accepted variant reuse the nearest accepted shape (Assumption: visually closest)
    FALLBACK = {"A": [], "B": ["G", "C"], "C": ["H", "E", "D"], "D": ["C", "E"], "E": ["F", "C"], "F": ["E", "B"], "G": ["B", "A"], "H": ["C", "B"]}
    for v, alts in FALLBACK.items():
        if v not in mouth:
            alt = next((a for a in alts if a in mouth), None)
            mouth[v] = mouth[alt] if alt else None
    mouth["X"] = None
    rest.setdefault("warm", None)
    neck = [fcx, fy1 + fh * 0.12]
    rig = {
        "version": 1, "size": [RW, RH], "source": str(work / "base.png"),
        "layers": {"plate": "plate.png", "body": "body.png", "head": "head.png"},
        "maps": {"w1": "w1.png", "w2": "w2.png", "w3": "w3.png", "w4": "w4.png"},
        "maps_doc": {"w1": "R hair sway, G head depth (0.5 = 0), B breathing, A jaw", "w2": "R window (rain), G candle light, B lantern light, A brow",
                     "w3": "R coat sway, G eye opening, B lantern + hands (gesture), A collar follows head", "w4": "R iris"},
        "sprites": sprites, "mouth": mouth, "mouth_rest": rest, "eyes": eyes,
        "pivots": {"neck": neck, "head_center": [(hx0 + hx1) / 2, (hy0 + hy1) / 2], "head_size": [hw, hh],
                   "lantern": list(P(*lp)) if lp else None, "eye": eye_rect},
        "sclera": sclera,
        "params": {"depth_px": round(fw * 0.42, 1), "head_h": round(hh, 1), "breath_px": round(fh * 0.05, 1), "jaw_px": round(fh * 0.03, 1),
                   "brow_px": round(fh * 0.035, 1), "gaze_px": round((eye_rect[2] if eye_rect else fw * 0.25) * 0.14, 1), "lantern_px": round(fh * 0.08, 1),
                   "hair_idle_px": round(fh * 0.012, 2), "coat_idle_px": round(fh * 0.003, 2), "hair_k": 70, "hair_damp": 5, "coat_k": 40, "coat_damp": 6,
                   "viseme_xfade_frames": 2, "rain": 0.55, "flicker": 0.7, "glow": 1.0, "dust": 1, "dust_n": 90},
    }
    (out / "rig.json").write_text(json.dumps(rig, indent=1))
    if sheet: variant_sheet(out, rig)
    log(f"assembled rig in {time.time() - t0:.0f}s -> {out / 'rig.json'}")
    return rig


def variant_sheet(out, rig):
    """Contact sheet of every sprite composited on the base, cropped to the face."""
    base = Image.open(out / "base.png").convert("RGB")
    hcx, hcy = rig["pivots"]["head_center"]; hw, hh = rig["pivots"]["head_size"]
    box = (int(hcx - hw * 0.35), int(hcy - hh * 0.1), int(hcx + hw * 0.35), int(hcy + hh * 0.45))
    tiles = [("base", base.crop(box))]
    for k, sp in rig["sprites"].items():
        im = base.copy(); s = Image.open(out / sp["file"]).convert("RGBA"); im.paste(s, tuple(sp["rect"][:2]), s); tiles.append((k, im.crop(box)))
    tw = 300; th = int(tw * (box[3] - box[1]) / (box[2] - box[0]))
    cols = 5; rows = (len(tiles) + cols - 1) // cols
    sh = Image.new("RGB", (cols * tw, rows * (th + 24)), (20, 20, 20)); d = ImageDraw.Draw(sh)
    for i, (k, im) in enumerate(tiles):
        x, y = (i % cols) * tw, (i // cols) * (th + 24)
        sh.paste(im.resize((tw, th), Image.LANCZOS), (x, y + 24)); d.text((x + 6, y + 5), k, fill=(255, 255, 255))
    sh.save(out / "variants-sheet.jpg", quality=90)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base"); ap.add_argument("--out", required=True); ap.add_argument("--stage", default="all")
    ap.add_argument("--budget-min", type=float, default=22); ap.add_argument("--no-lock", action="store_true")
    a = ap.parse_args()
    out = Path(a.out); work = out / "work"; lock = not a.no_lock
    if a.stage in ("prep", "all") and not (work / "jobs.json").exists():
        cmd = [PY, "-c", f"import sys; sys.path.insert(0, {str(ROOT)!r}); from prototypes.animation.rig.build import prep; from pathlib import Path; prep({a.base!r}, Path({str(work)!r}), False)"]
        subprocess.check_call((["flock", LOCK] if lock else []) + cmd, cwd=str(ROOT))
    if a.stage in ("variants", "all"):
        while True:  # release the lock between batches so other agents can run
            run_variants(work, a.budget_min, lock)
            vl = json.loads((work / "variants.json").read_text()) if (work / "variants.json").exists() else {}
            need = sum(len(j["seeds"]) for j in json.loads((work / "jobs.json").read_text()))
            if len(vl) >= need: break
            time.sleep(20)
    if a.stage in ("assemble", "all"):
        assemble(work, out)


if __name__ == "__main__":
    main()
