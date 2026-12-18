"""Prototype B scene layers, cut from the base frame after the face rig is built (prototypes/animation/rig/build.py).

  python3 -m prototypes.animation.protoB.layers <rigdir> --orig <base-with-arm.png>

<rigdir> is the rig built from the arm-free base (the acting forearm and hand inpainted away), so plate, body and
head never contain the arm. This script adds, in rig pixels (1080x1920):
  chair.png        the chair, a layer between the room plate and Lotus, with her contact shadow on it
  table.png        table top + lantern + the closed book block, in front of her; contact shadows baked in
                   (her body on the table edge, book and lantern on the table)
  arm.png          the acting forearm + hand, cut from the original base (upscaled exactly like the rig)
  arm_shadow.png   its blurred silhouette (drawn offset under the arm, on the table and the book)
  cover.png        the book's cover, rectified from the base; inside.png / pages.png: drawn (the book's inside
                   is never in the base); soft.png: soft rectangle for the cover's cast shadow
and rewrites w2 (lantern light + flicker centred on the table lantern, rain inside the window) and w3.b (upper-arm
weight that follows the elbow). Regions come from <rigdir>/annot.json (polygons measured by eye; Assumption).
"""
import argparse, json, math, sys
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]


def poly_mask(shape, polys, feather=0.0):
    m = Image.new("L", (shape[1], shape[0]), 0); d = ImageDraw.Draw(m)
    for p in polys: d.polygon([tuple(map(float, q)) for q in p], fill=255)
    a = np.asarray(m).astype(np.float32) / 255
    return cv2.GaussianBlur(a, (0, 0), feather) if feather > 0 else a


def rgba(rgb, a):
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)]), "RGBA")


def pad_tex(im, pad=3):
    """Transparent border so clamp-to-edge sampling outside the quad is empty and the edges are antialiased."""
    w, h = im.size; out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0)); out.paste(im, (pad, pad)); return out


def handwriting(d, x0, y0, x1, y1, rng, ink, lines=11, lh=None, width=2):
    lh = lh or (y1 - y0) / (lines + 1)
    for i in range(lines):
        y = y0 + lh * (i + 1); x = x0 + rng.uniform(0, 12); xe = x1 - rng.uniform(0, (x1 - x0) * (0.45 if i == lines - 1 else 0.12))
        while x < xe:
            wl = rng.uniform(18, 60) * (x1 - x0) / 400; pts = []
            n = max(4, int(wl / 3))
            for k in range(n):  # a cursive word: a run of small loops on the baseline
                xx = x + wl * k / (n - 1); ph = k * rng.uniform(1.6, 2.4)
                pts.append((xx + math.cos(ph) * 1.8, y - abs(math.sin(ph)) * lh * rng.uniform(0.18, 0.38)))
            d.line(pts, fill=ink, width=width, joint="curve")
            x += wl + rng.uniform(6, 12) * (x1 - x0) / 400


def pages_tex(w, h, light, hinge, seed=7):
    """The first page (under the cover). `light` (h x w, 0..1) is the base frame's illumination across the book."""
    rng = np.random.default_rng(seed); yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    paper = np.array([232, 220, 192], np.float32)
    g = xx / w if hinge == "left" else 1 - xx / w   # 0 at the gutter
    gutter = 0.55 + 0.45 * np.clip(g / 0.18, 0, 1) ** 0.6
    noise = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 2.5) * 4
    edge = np.clip(np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)) / 6, 0, 1) * 0.12 + 0.88
    rgb = paper[None, None, :] * (gutter * edge)[..., None] + noise[..., None]
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    mx = w * 0.12; handwriting(d, (mx * 1.3 if hinge == "left" else mx), h * 0.08, (w - mx if hinge == "left" else w - mx * 1.3), h * 0.9, rng,
                                ink=(52, 40, 46), lines=13, width=max(1, int(w / 260)))
    a = np.asarray(im).astype(np.float32) * light[..., None]
    return pad_tex(rgba(a, np.ones((h, w))))


def inside_tex(w, h, light, seed=3):
    """Inside of the cover: dark board edge around a muted green endpaper (Lotus's accent), lit like the book."""
    rng = np.random.default_rng(seed); yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    b = max(4, int(w * 0.05))
    inner = (xx > b) & (xx < w - b) & (yy > b) & (yy < h - b)
    marble = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), w / 30)
    marble = (marble - marble.min()) / (np.ptp(marble) + 1e-6)
    end = np.array([70, 96, 80], np.float32)[None, None] * (0.8 + 0.4 * marble[..., None])
    board = np.array([70, 44, 36], np.float32)
    rgb = np.where(inner[..., None], end, board[None, None])
    flip_light = light[:, ::-1]
    return pad_tex(rgba(rgb * flip_light[..., None], np.ones((h, w))))


def cover_tex(w, h, leather, light, seed=5):
    """Blank leather cover (no title: 'no name on the cover'), colour sampled from the tome painted in the base, an
    inked outline and a blind-tooled border so it reads as the same drawing style."""
    rng = np.random.default_rng(seed); yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 1.2)
    n2 = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), w / 14)
    rgb = np.asarray(leather, np.float32)[None, None] * (1 + 0.05 * n1[..., None] + 0.10 * n2[..., None] / (np.abs(n2).max() + 1e-6))
    e = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))
    rgb *= (0.82 + 0.18 * np.clip(e / (w * 0.06), 0, 1))[..., None]          # worn, darker edges
    b = w * 0.085
    tool = (np.abs(e - b) < max(1.0, w / 260))                                  # tooled border line
    rgb = np.where(tool[..., None], rgb * 0.62, rgb)
    rgb = np.where((np.abs(e - b - 2.5) < 0.9)[..., None], rgb * 1.18, rgb)    # its highlight
    rgb = np.where((e < max(1.5, w / 200))[..., None], np.array([34, 20, 18], np.float32)[None, None], rgb)  # ink outline
    return pad_tex(rgba(rgb * light[..., None], np.ones((h, w))))


def book_block(img_rgb, a, H, W):
    """Draw the closed book's visible sides into the table layer: page block on the near side (cream, ruled with
    page lines, cover boards as dark lines above and below) and its contact shadow on the table."""
    q = np.asarray(a["book"], np.float32); t = a.get("book_thick_px", 16)
    out = img_rgb.copy()
    # soft contact shadow, offset away from the lantern
    off = a.get("book_shadow_off", [-6, 5])
    sh = poly_mask((H, W), [[(x + off[0], y + off[1] + t) for x, y in q]], 5.0)
    out *= (1 - a.get("book_shadow_k", 0.55) * sh)[..., None]
    nl, nr = q[3], q[2]
    face = [tuple(nl), tuple(nr), (nr[0], nr[1] + t), (nl[0], nl[1] + t)]
    m = poly_mask((H, W), [face], 0.6)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    fy = np.clip((yy - nl[1]) / t, 0, 1)
    paper = np.array(a.get("page_edge_rgb", [168, 150, 120]), np.float32)
    lines = 0.9 + 0.1 * np.sin(fy * t * 2.2)
    col = paper[None, None] * lines[..., None]
    board = np.array([40, 24, 22], np.float32)
    col = np.where(((fy < 0.16) | (fy > 0.86))[..., None], board[None, None], col)
    out = out * (1 - m[..., None]) + col * m[..., None]
    return out, m


def soft_tex(n=256, inner=0.1, blur=0.07):
    a = np.zeros((n, n), np.float32); i0 = int(n * inner); a[i0:n - i0, i0:n - i0] = 1
    a = cv2.GaussianBlur(a, (0, 0), n * blur)
    return rgba(np.zeros((n, n, 3)), a / a.max())


def build(rigdir, orig_png):
    rigdir = Path(rigdir); a = json.loads((rigdir / "annot.json").read_text())
    sys.path.insert(0, str(ROOT))
    from prototypes.animation.rig import upscale
    from prototypes.animation.rig.build import to_rig
    base = np.asarray(Image.open(rigdir / "base.png").convert("RGB")).astype(np.float32)   # arm-free, rig res
    H, W = base.shape[:2]
    work = rigdir / "work"
    clean_src = Image.open(work / "base.png").convert("RGB"); bw, bh = clean_src.size
    s = H / bh; ox = (round(bw * s) - W) // 2; geo = {"scale": s, "ox": ox, "W": W, "H": H}
    # original (with arm), upscaled the same way as the rig base so the arm matches its texels
    op = work / "orig_up4.png"
    if not op.exists(): upscale.upscale4(Image.open(orig_png).convert("RGB")).save(op)
    orig = np.asarray(Image.open(op).resize((round(bw * s), round(bh * s)), Image.LANCZOS).crop((ox, 0, ox + W, H))).astype(np.float32)
    matte = np.asarray(Image.open(rigdir / "body.png"))[..., 3].astype(np.float32) / 255
    head_a = np.asarray(Image.open(rigdir / "head.png"))[..., 3].astype(np.float32) / 255
    her = np.maximum(matte, head_a)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # ---------- chair (behind her): its pixels from the base, her soft contact shadow on it
    chair_a = poly_mask((H, W), a["chair"], 1.2) * (1 - (her > 0.5))
    sh = cv2.GaussianBlur((her > 0.5).astype(np.float32), (0, 0), 14)
    chair_rgb = base * (1 - 0.45 * sh[..., None])
    rgba(chair_rgb, chair_a).save(rigdir / "chair.png")
    # ---------- table (in front of her) with lantern and the closed book; contact shadows
    tab_a = poly_mask((H, W), a["table"], 1.0)
    if a.get("lantern_poly"): tab_a = np.maximum(tab_a, poly_mask((H, W), a["lantern_poly"], 1.0))
    t_rgb = base.copy()
    edge_y = np.interp(xx[0], [p[0] for p in a["table_back_edge"]], [p[1] for p in a["table_back_edge"]])
    body_cols = cv2.GaussianBlur((her > 0.5).astype(np.float32)[np.clip(edge_y.astype(int) - 6, 0, H - 1), np.arange(W)][None], (0, 0), 25)[0]
    below = np.clip((yy - edge_y[None]) / a.get("ao_depth_px", 90), 0, 1)
    ao = (1 - below) ** 2 * body_cols[None] * (yy > edge_y[None] - 4)
    t_rgb *= (1 - a.get("ao_k", 0.5) * ao)[..., None]
    for poly, k, sig, off in a.get("contact", []):       # book, lantern: soft dark footprint offset from the light
        m = poly_mask((H, W), [[(x + off[0], y + off[1]) for x, y in poly]], sig)
        t_rgb *= (1 - k * m * (1 - poly_mask((H, W), [poly], 1.0)))[..., None]
    t_rgb, _ = book_block(t_rgb, a, H, W)
    rgba(t_rgb, tab_a).save(rigdir / "table.png")
    if a.get("front_poly"):
        rgba(base, poly_mask((H, W), a["front_poly"], 1.0)).save(rigdir / "front.png")
    # ---------- arm (from the original base) and its shadow
    arm_a = poly_mask((H, W), a["arm_poly"], 1.2)
    rgba(orig, arm_a).save(rigdir / "arm.png")
    rgba(np.zeros((H, W, 3)), cv2.GaussianBlur(arm_a, (0, 0), a.get("arm_shadow_blur", 7))).save(rigdir / "arm_shadow.png")
    # ---------- book textures
    sys.path.insert(0, str(ROOT))
    from prototypes.animation.protoB.scene import homography, UNIT
    q = np.asarray(a["book"], np.float32)
    bwid = np.linalg.norm(q[1] - q[0]); bdep = np.linalg.norm(q[3] - q[0])
    tw = int(a.get("tex_w", 520)); th_ = int(tw * a.get("book_aspect", 1.35))
    dst = np.float32([[0, 0], [tw, 0], [tw, th_], [0, th_]])
    Hm = cv2.getPerspectiveTransform(q, dst)
    under = cv2.warpPerspective(base, Hm, (tw, th_), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    # illumination across the book: the table's own light under the book footprint (low-passed, relative)
    lum = under.mean(-1) / 255
    light = cv2.GaussianBlur(lum, (0, 0), tw / 5); light = light / max(1e-3, np.percentile(light, 98))
    light = np.clip(light, 0.35, 1.0)
    lx0, ly0, lx1, ly1 = a["leather_box"]
    leather = np.median(base[ly0:ly1, lx0:lx1].reshape(-1, 3), 0) * a.get("leather_gain", 1.0)
    cover_tex(tw, th_, leather, light * a.get("cover_exposure", 1.0)).save(rigdir / "cover.png")
    light = light * a.get("page_exposure", 0.8)
    pages_tex(tw, th_, light, a.get("hinge", "right")).save(rigdir / "pages.png")
    inside_tex(tw, th_, light).save(rigdir / "inside.png")
    soft_tex().save(rigdir / "soft.png")
    # ---------- weight maps: lantern light/flicker centred on the table lantern, rain in the window, upper arm
    w2 = np.asarray(Image.open(rigdir / "w2.png")).astype(np.float32) / 255
    lx, ly = a["lantern"]; d2 = ((xx - lx) ** 2 + ((yy - ly) * 0.8) ** 2) / (a.get("lantern_r", 520) ** 2)
    lum_b = 0.3 + 0.7 * base.mean(-1) / 255
    lan = np.clip(1 / (1 + 4 * d2) * lum_b, 0, 1)
    if a.get("lantern_poly"): lan = np.maximum(lan, poly_mask((H, W), a["lantern_poly"], 3.0))
    win = np.zeros((H, W), np.float32)
    for box in a.get("window", []): win[max(0, int(box[1])):int(box[3]), max(0, int(box[0])):int(box[2])] = 1
    win = cv2.GaussianBlur(win * (her < 0.5) * (1 - chair_a), (0, 0), 3)
    w2[..., 0] = win; w2[..., 1] = lan * 0.9; w2[..., 2] = lan
    Image.fromarray((np.clip(w2, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(rigdir / "w2.png")
    w3 = np.asarray(Image.open(rigdir / "w3.png")).astype(np.float32) / 255
    w3[..., 2] = 0                                   # no lantern gesture in B
    if a.get("upper_arm_poly"):                      # only when the elbow slides (scene.py elbow_follow > 0)
        ex, ey = a["elbow"]; sx, sy = a["shoulder"]
        along = np.clip(((xx - sx) * (ex - sx) + (yy - sy) * (ey - sy)) / ((ex - sx) ** 2 + (ey - sy) ** 2), 0, 1)
        w3[..., 2] = np.clip(poly_mask((H, W), a["upper_arm_poly"], 6.0) * along ** 1.5, 0, 1)
    Image.fromarray((np.clip(w3, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(rigdir / "w3.png")
    print(json.dumps({"layers": ["chair", "table", "arm", "arm_shadow", "cover", "pages", "inside", "soft"] + (["front"] if a.get("front_poly") else []),
                      "book_px": [round(float(bwid)), round(float(bdep))]}))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("rigdir"); ap.add_argument("--orig", required=True)
    a = ap.parse_args(); build(a.rigdir, a.orig)


if __name__ == "__main__":
    main()
