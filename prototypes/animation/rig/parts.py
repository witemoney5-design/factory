"""Part detection and segmentation for the layered rig (CPU only).

Models (all permissive, all CPU):
- character matte: anime-seg ISNet (skytnt/anime-seg, Apache-2.0) via dghs-imgutils (MIT)
- head, face and eye boxes: deepghs YOLO detectors via dghs-imgutils (MIT)
- part masks: Segment Anything ViT-B (facebook/sam-vit-base, Apache-2.0) via transformers, prompted with
  boxes and points derived from the detectors; colour rules refine skin / hair / lantern glow.
Every mask can be overridden by a hand-drawn polygon file (<work>/overrides.json), the manual fallback.
"""
import json, colorsys
from pathlib import Path
import numpy as np
import cv2
from PIL import Image

_sam = None


def sam():
    global _sam
    if _sam is None:
        import torch
        from transformers import SamModel, SamProcessor
        torch.set_num_threads(4)
        _sam = (SamModel.from_pretrained("facebook/sam-vit-base").eval(), SamProcessor.from_pretrained("facebook/sam-vit-base"))
    return _sam


class Segmenter:
    """SAM image embedding computed once, then any number of box/point prompts."""

    def __init__(self, img):
        import torch
        self.img = img.convert("RGB"); m, p = sam()
        self.inputs = p(self.img, return_tensors="pt")
        with torch.inference_mode():
            self.emb = m.get_image_embeddings(self.inputs["pixel_values"])

    def mask(self, box=None, pos=(), neg=(), pick="largest"):
        import torch
        m, p = sam()
        kw = {}
        if box is not None: kw["input_boxes"] = [[[float(v) for v in box]]]
        pts = [list(map(float, q)) for q in list(pos) + list(neg)]
        if pts:
            kw["input_points"] = [[pts]]; kw["input_labels"] = [[[1] * len(pos) + [0] * len(neg)]]
        inp = p(self.img, return_tensors="pt", **kw)
        inp.pop("pixel_values", None)
        with torch.inference_mode():
            out = m(image_embeddings=self.emb, multimask_output=True, **{k: v for k, v in inp.items() if k.startswith("input_")})
        masks = p.image_processor.post_process_masks(out.pred_masks, inp["original_sizes"], inp["reshaped_input_sizes"])[0][0].numpy()
        scores = out.iou_scores[0, 0].numpy()
        if pick == "best": return masks[int(scores.argmax())], float(scores.max())
        i = int(np.argmax([mm.sum() * (s > 0.7) for mm, s in zip(masks, scores)]))
        return masks[i], float(scores[i])


def matte(img):
    from imgutils.segment import segment_rgba_with_isnetis
    mask, _ = segment_rgba_with_isnetis(img.convert("RGB"))
    return np.clip(np.asarray(mask, dtype=np.float32), 0, 1)


def detect(img):
    from imgutils.detect import detect_heads, detect_faces, detect_eyes
    im = img.convert("RGB")
    (hx0, hy0, hx1, hy1), _, _ = max(detect_heads(im), key=lambda h: h[2])
    faces = detect_faces(im)
    face = max(faces, key=lambda f: f[2])[0] if faces else (hx0 + (hx1 - hx0) * .15, hy0 + (hy1 - hy0) * .3, hx1 - (hx1 - hx0) * .15, hy1)
    # eyes are found on an upscaled head crop (as in studio/identity.py)
    s = 512 / (hx1 - hx0); crop = im.crop((hx0, hy0, hx1, hy1)).resize((512, int((hy1 - hy0) * s)))
    eyes = [((x0 / s + hx0, y0 / s + hy0, x1 / s + hx0, y1 / s + hy0), float(sc)) for (x0, y0, x1, y1), _, sc in detect_eyes(crop) if sc > 0.3]
    return {"head": [int(v) for v in (hx0, hy0, hx1, hy1)], "face": [int(v) for v in face],
            "eyes": [[int(v) for v in b] + [round(sc, 2)] for b, sc in sorted(eyes, key=lambda e: -e[1])]}


def hsv(a):
    """a: float RGB 0..1 (H,W,3) -> h (deg), s, v"""
    c = cv2.cvtColor((a * 255).astype(np.uint8), cv2.COLOR_RGB2HSV_FULL).astype(np.float32)
    return c[..., 0] * 360 / 256, c[..., 1] / 255, c[..., 2] / 255


def skin_mask(a):
    h, s, v = hsv(a)
    return (((h < 45) | (h > 330)) & (s > 0.04) & (s < 0.55) & (v > 0.42))


def largest_cc(m):
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
    if n <= 1: return m.astype(bool)
    return lab == (1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])))


def fill_holes(m):
    m = m.astype(np.uint8); ff = m.copy(); h, w = m.shape
    msk = np.zeros((h + 2, w + 2), np.uint8); cv2.floodFill(ff, msk, (0, 0), 1)
    return (m | (1 - ff)).astype(bool)


def mouth_locate(a, face, skin, hair=None):
    """Mouth centre: the darkest compact horizontal stroke in the lower-middle face, away from the hair.
    Searched in 60-84% of the face box height (below that is the chin line) and the middle 44% of its width; returns (cx, cy, half_width)."""
    x0, y0, x1, y1 = face; fw, fh = x1 - x0, y1 - y0; fcx = (x0 + x1) / 2
    ya, yb = int(y0 + 0.60 * fh), int(y0 + 0.84 * fh); xa, xb = int(fcx - 0.22 * fw), int(fcx + 0.22 * fw)
    sub = a[ya:yb, xa:xb]; v = sub.max(-1)
    ok = fill_holes(skin)[ya:yb, xa:xb]
    if hair is not None: ok &= ~(cv2.dilate(hair.astype(np.uint8), np.ones((21, 21), np.uint8)).astype(bool)[ya:yb, xa:xb])
    if ok.sum() < 50: return fcx, y0 + 0.75 * fh, fw * 0.1
    med = np.median(v[ok])
    dark = (v < med - 0.18) & ok
    ys, xs = np.nonzero(dark)
    if len(xs) < 5: return fcx, y0 + 0.75 * fh, fw * 0.1
    rows = np.bincount(ys, minlength=sub.shape[0]).astype(float); rows = np.convolve(rows, np.ones(5), "same")
    r = int(rows.argmax()); sel = np.abs(ys - r) < 6
    cx = xa + np.median(xs[sel]); cy = ya + r
    hw = max(fw * 0.07, (np.percentile(xs[sel], 95) - np.percentile(xs[sel], 5)) / 2)
    return float(cx), float(cy), float(hw)


def poly_mask(shape, polys):
    m = np.zeros(shape, np.uint8)
    for p in polys: cv2.fillPoly(m, [np.array(p, np.int32)], 1)
    return m.astype(bool)


def segment(img, work):
    """Returns (info dict, masks dict of bool arrays at image resolution). Writes debug PNGs to work/masks/."""
    work = Path(work); (work / "masks").mkdir(parents=True, exist_ok=True)
    a = np.asarray(img.convert("RGB")).astype(np.float32) / 255; H, W = a.shape[:2]
    det = detect(img); hx0, hy0, hx1, hy1 = det["head"]; fx0, fy0, fx1, fy1 = det["face"]
    mt = matte(img); char = mt > 0.5
    seg = Segmenter(img)
    skin = skin_mask(a)
    # head = hair + face, from the head box; negative points on the collar/coat below the chin
    chin_y = fy1
    head, sc_head = seg.mask(box=det["head"], pos=[((fx0 + fx1) / 2, (fy0 + fy1) / 2), ((hx0 + hx1) / 2, hy0 + 0.15 * (hy1 - hy0))],
                             neg=[((fx0 + fx1) / 2, min(H - 1, chin_y + 0.35 * (fy1 - fy0)))])
    head &= char | (cv2.dilate(char.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0)
    # hair tips the head prompt missed: dark or streak-coloured pixels next to the head, above the chest
    h_, s_, v_ = hsv(a)
    hairish = ((v_ < 0.3) | ((h_ > 140) & (h_ < 200) & (s_ > 0.3))) & char
    near = cv2.dilate(head.astype(np.uint8), np.ones((61, 61), np.uint8)).astype(bool)
    extra = hairish & near; extra[int(fy1 + 0.35 * (fy1 - fy0)):] = False
    head |= cv2.morphologyEx(extra.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)).astype(bool)
    # face skin: colour rule inside the head, closed over eyes and mouth, limited to the face box widened;
    # large dark areas (bangs over the face) stay hair; thin dark strokes (lashes, mouth) stay face
    fbox = np.zeros_like(char); fbox[max(0, fy0 - 10):fy1 + 6, max(0, fx0 - 20):fx1 + 20] = True
    face = fill_holes(cv2.morphologyEx((skin & head & fbox).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8)).astype(bool)) & head
    bangs = cv2.morphologyEx(((v_ < 0.3) & head).astype(np.uint8), cv2.MORPH_OPEN, np.ones((13, 13), np.uint8)).astype(bool)
    eyes_keep = np.zeros_like(char)
    for e in det["eyes"]: eyes_keep[e[1] - 4:e[3] + 4, e[0] - 4:e[2] + 4] = True
    face = largest_cc(face & ~(bangs & ~eyes_keep))
    hair = head & ~face
    # lantern: SAM on the brightest green-lit blob in the lower half (her lantern glows green)
    glow = (v_ > 0.6) & (h_ > 70) & (h_ < 190) & (s_ > 0.12)
    glow[: int(H * 0.45)] = False
    lantern = np.zeros_like(char)
    if glow.sum() > 200:
        g = largest_cc(glow); gy, gx = np.nonzero(g); lp = (float(np.median(gx)), float(np.median(gy)))
        bb = [gx.min(), gy.min(), gx.max(), gy.max()]; pad = 0.35 * max(bb[2] - bb[0], bb[3] - bb[1])
        lantern, _ = seg.mask(box=[bb[0] - pad, bb[1] - pad, bb[2] + pad, min(H - 1, bb[3] + pad)], pos=[lp], pick="best")
        lantern &= ~head
        det["lantern"] = [int(lp[0]), int(lp[1])]
    # neck: skin below the chin, inside the character, not face
    neck = skin & char & ~head; neck[: fy1 - 4] = False; neck[int(fy1 + 0.5 * (fy1 - fy0)):] = False
    nx = np.zeros_like(neck); nx[:, max(0, fx0 - 10):fx1 + 10] = True; neck &= nx
    body = char & ~head
    torso = body & ~lantern
    masks = {"char": char, "head": head, "face": face, "hair": hair, "neck": neck, "body": body, "torso": torso, "lantern": lantern}
    ov = work / "overrides.json"  # manual polygon fallback: {"head": {"add": [[[x,y],...]], "sub": [...]}}
    if ov.exists():
        for k, d in json.loads(ov.read_text()).items():
            if k in masks:
                masks[k] = (masks[k] | poly_mask((H, W), d.get("add", []))) & ~poly_mask((H, W), d.get("sub", []))
    mcx, mcy, mhw = mouth_locate(a, det["face"], skin & head, masks["hair"])
    det["mouth"] = [round(mcx), round(mcy), round(mhw)]
    if ov.exists() and "mouth_point" in json.loads(ov.read_text()):  # manual fallback for the mouth: [cx, cy, half_width]
        det["mouth"] = json.loads(ov.read_text())["mouth_point"]; det["mouth_manual"] = True
    det["sam_head_iou"] = round(sc_head, 3)
    for k, m in masks.items(): Image.fromarray((m * 255).astype(np.uint8)).save(work / "masks" / f"{k}.png")
    Image.fromarray((mt * 255).astype(np.uint8)).save(work / "masks" / "matte.png")
    return det, masks, mt


def overlay(img, masks, path, det=None):
    """Debug view: each mask tinted in its own colour, boxes drawn."""
    cols = {"hair": (0, 255, 120), "face": (255, 180, 0), "neck": (255, 0, 200), "torso": (0, 120, 255), "lantern": (255, 255, 0)}
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    for k, c in cols.items():
        if k in masks: m = masks[k][..., None]; a = np.where(m, a * 0.5 + np.array(c) * 0.5, a)
    o = a.astype(np.uint8).copy()
    if det:
        for b in [det["head"], det["face"]] + [e[:4] for e in det["eyes"]]: cv2.rectangle(o, tuple(b[:2]), tuple(b[2:4]), (255, 255, 255), 2)
        if "mouth" in det: cx, cy, hw = det["mouth"]; cv2.line(o, (cx - hw, cy), (cx + hw, cy), (255, 0, 0), 2)
    Image.fromarray(o).save(path)
