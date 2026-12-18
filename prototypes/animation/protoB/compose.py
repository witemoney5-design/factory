"""Prototype B base frame: the approved Prototype A frame (upper body, face, room) is kept pixel-identical above the
chest, and the lower part is repainted as a seated scene (wooden table, chair, her right forearm and hand on the
table, a closed book, the lantern standing on the table) from a drawn layout guide by masked SDXL inpainting.

Why: free txt2img of "sitting at a table" gave an unusable side view with drifted eye colour (measured 2026-12-18,
1 candidate, iris gate failed), and every pass costs ~4 min of CPU. Keeping the head identical also lets the face rig
(mouth shapes, eye states, weight maps) of Prototype A be reused unchanged.

  python3 -m prototypes.animation.protoB.compose guide   <protoA-relit.png> <outdir>
  python3 -m prototypes.animation.protoB.compose inpaint <outdir> [--seeds 21,22] [--strength 0.78]   (under heavy.lock)
  python3 -m prototypes.animation.protoB.compose fix <spec.json> <in.png> <outdir>                    (under heavy.lock)
"""
import argparse, json, sys, time
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter

STUDIO = "/home/user/studio"
KEEP_Y = 800            # base px: everything above stays bit-identical (face, hair, collar, chest)

# layout in base pixels (768x1344). Assumptions, drawn by eye over the Prototype A frame.
TABLE = {"back": 960, "front": 1250, "apron": 1300, "left_back": 40, "left_front": -30}
BOOK = [(235, 990), (405, 990), (418, 1110), (222, 1110)]      # far-left, far-right, near-right, near-left (top face)
BOOK_T = 14                                                      # visible thickness (px) below the near edge
ARM = {"elbow": (165, 975), "wrist": (222, 1095), "hand": [(205, 1080), (262, 1078), (292, 1112), (283, 1150), (232, 1158), (200, 1128)]}
LANTERN = {"src": (335, 990, 645, 1344), "dst_center_x": 640, "dst_base_y": 995, "scale": 0.56}
CHAIR = [[(86, 620), (122, 620), (126, 965), (92, 965)], [(652, 610), (690, 610), (684, 965), (648, 965)], [(70, 606), (130, 600), (130, 632), (72, 640)], [(640, 600), (704, 608), (702, 640), (642, 632)]]

PROMPT = ("masterpiece, high score, great score, absurdres, 1girl, solo, sitting at table, wooden table, hand on table, closed book, "
          "book on table, lantern on table, green glowing lantern, white coat, long sleeves, wooden chair, indoors, night, dark, dim light")
NEG = ("lowres, bad anatomy, bad hands, extra fingers, missing fingers, fused fingers, extra arms, worst quality, low quality, blurry, "
       "1boy, multiple girls, open book, holding book, text, watermark, bright, daylight")


def lantern_mask(w, h):
    """Silhouette of the Prototype A lantern (cap, body and glass) inside its source box, measured by eye."""
    m = Image.new("L", (w, h), 0); d = ImageDraw.Draw(m)
    d.polygon([(0.18 * w, 0.06 * h), (0.82 * w, 0.06 * h), (0.98 * w, 0.30 * h), (0.98 * w, 1.0 * h), (0.02 * w, 1.0 * h), (0.02 * w, 0.30 * h)], fill=255)
    return m.filter(ImageFilter.GaussianBlur(2))


def guide(src, outdir):
    outdir = Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    im = Image.open(src).convert("RGB"); W, H = im.size; g = im.copy(); d = ImageDraw.Draw(g)
    a = np.asarray(im).astype(np.float32)
    # her torso continues below the chest: coat colour sampled just above the cut
    # chair (dark wood) behind her, visible beside the torso
    for p in CHAIR: d.polygon(p, fill=(58, 38, 30))
    # her left arm hangs at her side behind the table: the sleeve continues down to the table edge
    d.polygon([(560, KEEP_Y), (676, KEEP_Y), (672, TABLE["back"]), (575, TABLE["back"])], fill=(205, 200, 198))
    # torso between chest and table, coat colour from just above the cut
    coat = tuple(int(c) for c in np.median(a[KEEP_Y - 20:KEEP_Y - 5, 300:500].reshape(-1, 3), 0))
    d.polygon([(250, KEEP_Y), (560, KEEP_Y), (575, TABLE["back"]), (250, TABLE["back"])], fill=coat)
    # table top with a light pool toward the lantern, front edge and apron, dark under the table
    tb, tf, ta = TABLE["back"], TABLE["front"], TABLE["apron"]
    top = [(TABLE["left_back"], tb), (W + 40, tb), (W + 40, tf), (TABLE["left_front"], tf)]
    d.polygon(top, fill=(92, 60, 40))
    d.polygon([(TABLE["left_front"], tf), (W + 40, tf), (W + 40, ta), (TABLE["left_front"], ta)], fill=(52, 33, 24))
    d.rectangle((0, ta, W, H), fill=(22, 17, 18))
    rng = np.random.default_rng(3)
    for i in range(16):  # wood grain
        y = tb + (tf - tb) * (i + 0.5) / 16 + rng.uniform(-3, 3)
        d.line([(TABLE["left_back"], y), (W, y + rng.uniform(-4, 4))], fill=(76, 48, 32), width=2)
    # book: dark leather top, cream page block on the near side and the free (left) side
    d.polygon([BOOK[3], BOOK[2], (BOOK[2][0], BOOK[2][1] + BOOK_T), (BOOK[3][0], BOOK[3][1] + BOOK_T)], fill=(206, 190, 156))
    d.polygon([BOOK[0], BOOK[3], (BOOK[3][0], BOOK[3][1] + BOOK_T), (BOOK[0][0], BOOK[0][1] + BOOK_T)], fill=(190, 174, 140))
    d.polygon(BOOK, fill=(74, 42, 34))
    d.line([BOOK[1], BOOK[2]], fill=(50, 28, 24), width=6)   # spine side
    # lantern: the Prototype A lantern, scaled, standing on the table at the back right
    x0, y0, x1, y1 = LANTERN["src"]; s = LANTERN["scale"]
    lw, lh = int((x1 - x0) * s), int((y1 - y0) * s)
    lan = im.crop((x0, y0, x1, y1)).resize((lw, lh), Image.LANCZOS); lm = lantern_mask(x1 - x0, y1 - y0).resize((lw, lh))
    lx = int(LANTERN["dst_center_x"] - lw / 2); ly = int(LANTERN["dst_base_y"] - lh)
    d.ellipse((lx + 6, ly + lh - 10, lx + lw - 6, ly + lh + 8), fill=(30, 22, 20))      # base shadow
    g.paste(lan, (lx, ly), lm)
    d.rectangle((lx + 4, ly + lh - 8, lx + lw - 4, ly + lh), fill=(28, 30, 30))         # metal foot
    # right forearm (white sleeve) from the elbow onto the table, hand resting at the book's free edge
    ex, ey = ARM["elbow"]; wx, wy = ARM["wrist"]
    v = np.array([wx - ex, wy - ey], float); n = np.array([-v[1], v[0]]) / np.linalg.norm(v)
    sleeve = [tuple(np.array([ex, ey]) + n * 52), tuple(np.array([ex, ey]) - n * 46), tuple(np.array([wx, wy]) - n * 34), tuple(np.array([wx, wy]) + n * 38)]
    d.polygon(sleeve, fill=(214, 208, 204)); d.line([sleeve[2], sleeve[3]], fill=(30, 30, 30), width=5)
    d.polygon(ARM["hand"], fill=(236, 206, 190))
    g = Image.fromarray(np.where((np.arange(H) < KEEP_Y)[:, None, None], a, np.asarray(g).astype(np.float32)).astype(np.uint8))
    g.save(outdir / "guide.png")
    # inpaint mask: everything below the cut plus the chair strips; feathered paste-back (zero above the cut minus chair)
    hard = np.zeros((H, W), np.uint8); hard[KEEP_Y:, :] = 255
    cm = Image.new("L", (W, H), 0); ImageDraw.Draw(cm).polygon(CHAIR[0], fill=255); [ImageDraw.Draw(cm).polygon(p, fill=255) for p in CHAIR[1:]]
    cm = np.asarray(cm.filter(ImageFilter.MaxFilter(9)))
    # chair strips only where the Prototype A frame is background (outside her silhouette: dark room)
    dark = (a.mean(-1) < 70).astype(np.uint8) * 255
    hard = np.maximum(hard, (cm > 0) * dark)
    Image.fromarray(hard).save(outdir / "mask.png")
    h_ = cv2.erode((hard > 0).astype(np.uint8), np.ones((5, 5), np.uint8))
    soft = cv2.GaussianBlur(h_.astype(np.float32), (0, 0), 3); soft[hard == 0] = 0
    Image.fromarray((np.clip(soft, 0, 1) * 255).astype(np.uint8)).save(outdir / "soft.png")
    side = W; job = {"name": "protoB-lower", "group": "scene", "mask": str(outdir / "mask.png"), "soft": str(outdir / "soft.png"),
                     "crop": [0, H - side, side], "prompt": PROMPT, "negative": NEG, "strength": 0.78, "init": str(outdir / "guide.png"), "steps": 30}
    (outdir / "job.json").write_text(json.dumps(job, indent=1))
    # the chair strips lie above the square crop: a second, small job paints them in style
    print(json.dumps({"guide": str(outdir / "guide.png"), "coat": coat, "lantern_box": [lx, ly, lx + lw, ly + lh]}))


def inpaint(outdir, seeds, strength):
    sys.path.insert(0, STUDIO)
    from prototypes.animation.rig.variants import load_pipe, run_job, identity_ok
    outdir = Path(outdir); job = json.loads((outdir / "job.json").read_text()); job["strength"] = strength
    src = Image.open(job["init"]).convert("RGB")
    logp = outdir / "inpaint.json"; log = json.loads(logp.read_text()) if logp.exists() else {}
    pipe = None
    for s in seeds:
        key = f"s{s}-k{int(strength * 100)}"
        if key in log: continue
        if pipe is None: t = time.time(); pipe = load_pipe(); print(f"model loaded in {time.time() - t:.0f}s", flush=True)
        t = time.time()
        # run_job pastes onto `base`; here base = guide (identical to Prototype A above the cut)
        full = run_job(pipe, src, job, s, res=1024); p = outdir / f"lower-{key}.png"; full.save(p)
        gen_s = time.time() - t
        idr = identity_ok(p, outdir / "guide.png")
        log[key] = {"file": str(p), "gen_s": round(gen_s, 1), **idr}; print(json.dumps(log[key]), flush=True)
        logp.write_text(json.dumps(log, indent=1))


def fix(spec_p, src, out):
    """Sequential masked repaints on one frame (seam blend, arm-free clean plate). spec: list of jobs with
    "polys" (union), "minus_discs" [[cx, cy, r]], "dilate", "feather", "crop" [x0, y0, side], prompt, negative, strength, seed.
    Each result passes through the identity gates; the face region is outside every mask (asserted)."""
    sys.path.insert(0, STUDIO)
    from prototypes.animation.rig.variants import load_pipe, run_job, identity_ok
    spec = json.loads(Path(spec_p).read_text()); out = Path(out); out.mkdir(parents=True, exist_ok=True)
    cur = Image.open(src).convert("RGB"); W, H = cur.size; pipe = None
    for j in spec:
        p = out / f"{j['name']}.png"
        if p.exists(): cur = Image.open(p).convert("RGB"); continue
        m = Image.new("L", (W, H), 0); d = ImageDraw.Draw(m)
        for poly in j["polys"]: d.polygon([tuple(q) for q in poly], fill=255)
        hard = np.asarray(m) > 0
        if j.get("dilate"): hard = cv2.dilate(hard.astype(np.uint8), np.ones((2 * j["dilate"] + 1,) * 2, np.uint8)) > 0
        yy, xx = np.mgrid[0:H, 0:W]
        for cx, cy, r in j.get("minus_discs", []): hard &= (xx - cx) ** 2 + (yy - cy) ** 2 > r * r
        assert not hard[:520].any(), "mask reaches the face region"
        Image.fromarray(hard.astype(np.uint8) * 255).save(out / f"{j['name']}-mask.png")
        h_ = cv2.erode(hard.astype(np.uint8), np.ones((3, 3), np.uint8)); soft = cv2.GaussianBlur(h_.astype(np.float32), (0, 0), j.get("feather", 3)); soft[~hard] = 0
        Image.fromarray((np.clip(soft, 0, 1) * 255).astype(np.uint8)).save(out / f"{j['name']}-soft.png")
        job = {"name": j["name"], "mask": str(out / f"{j['name']}-mask.png"), "soft": str(out / f"{j['name']}-soft.png"), "crop": j["crop"],
               "prompt": j["prompt"], "negative": j["negative"], "strength": j["strength"], "steps": j.get("steps", 30)}
        if pipe is None: t = time.time(); pipe = load_pipe(); print(f"model loaded in {time.time() - t:.0f}s", flush=True)
        t = time.time(); cur = run_job(pipe, cur, job, j.get("seed", 31), res=1024); cur.save(p)
        print(json.dumps({"job": j["name"], "gen_s": round(time.time() - t, 1), **identity_ok(p, src)}), flush=True)
    cur.save(out / "final.png")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("stage"); ap.add_argument("a"); ap.add_argument("b", nargs="?"); ap.add_argument("c", nargs="?")
    ap.add_argument("--seeds", default="21,22"); ap.add_argument("--strength", type=float, default=0.78)
    a = ap.parse_args()
    if a.stage == "guide": guide(a.a, a.b)
    elif a.stage == "fix": fix(a.a, a.b, a.c)
    else: inpaint(a.a, [int(x) for x in a.seeds.split(",")], a.strength)


if __name__ == "__main__":
    main()
