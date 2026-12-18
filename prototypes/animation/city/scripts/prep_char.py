"""Prepare an in-scene character render for the compositor rig (CPU).

  python prep_char.py <name>        reads /home/user/anim/city/chars/<name>/points.json

points.json (coordinates in the 768-wide source render):
 {"image": "/abs/render.png", "mouth": [x, y, rx, ry], "eyes": [[x, y, rx, ry], ...], "head": [cx, cy, rx, ry],
  "neck": [x, y], "waist_y": y, "lantern": [x0, y0, x1, y1] | null, "lantern_pivot": [x, y] | null,
  "variants": {"mouth_closed": "/abs/png", ..., "eyes_closed": "/abs/png"}}
Writes to the same folder: color.png (plate-res render, upscaled), matte.png (anime-seg ISNet character
matte), bg.png (the plate with the character removed: OpenCV Telea fill at quarter res, used only where
parallax uncovers it), masks.npz (soft mouth/eyes/head/torso/lantern masks), var_<k>.png (upscaled variants).
"""
import os
import json, sys
from pathlib import Path
import numpy as np
import cv2
from PIL import Image

sys.path.insert(0, "/home/user/factory")
d = Path(os.environ.get("CHARS_ROOT", "/home/user/anim/city/chars")) / sys.argv[1]
P = json.loads((d / "points.json").read_text())
src = Image.open(P["image"]).convert("RGB")
W = 1350; H = int(round(W * src.height / src.width)); k = W / src.width

import torch; torch.set_num_threads(3)
from prototypes.animation.rig.upscale import upscale_to
if not (d / "color.png").exists(): upscale_to(src, (W, H), kind="animevideov3").save(d / "color.png")
for name, p in P.get("variants", {}).items():
    out = d / f"var_{name}.png"
    if not Path(p).exists(): print("variant missing (skipped):", name); continue
    if not out.exists(): upscale_to(Image.open(p).convert("RGB"), (W, H), kind="animevideov3").save(out)
col = np.asarray(Image.open(d / "color.png"))

if not (d / "matte.png").exists():
    from imgutils.segment import segment_rgba_with_isnetis
    m, _ = segment_rgba_with_isnetis(src)
    m = cv2.resize(np.asarray(m, np.float32), (W, H), interpolation=cv2.INTER_LINEAR)
    Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)).save(d / "matte.png")
matte = np.asarray(Image.open(d / "matte.png")).astype(np.float32) / 255

if not (d / "bg.png").exists():
    hole = cv2.dilate((matte > 0.2).astype(np.uint8), np.ones((61, 61), np.uint8))
    sm = cv2.resize(col, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    hs = cv2.resize(hole, (W // 4, H // 4), interpolation=cv2.INTER_NEAREST)
    fill = cv2.inpaint(cv2.cvtColor(sm, cv2.COLOR_RGB2BGR), hs, 9, cv2.INPAINT_TELEA)
    fill = cv2.cvtColor(cv2.resize(fill, (W, H), interpolation=cv2.INTER_CUBIC), cv2.COLOR_BGR2RGB)
    hb = cv2.GaussianBlur(hole.astype(np.float32), (0, 0), 6)[..., None]
    Image.fromarray((col * (1 - hb) + fill * hb).astype(np.uint8)).save(d / "bg.png")


def ell(x, y, rx, ry, blur):
    m = np.zeros((H, W), np.float32)
    cv2.ellipse(m, (int(x * k), int(y * k)), (int(rx * k), int(ry * k)), 0, 0, 360, 1.0, -1)
    return cv2.GaussianBlur(m, (0, 0), blur)

masks = {"mouth": ell(*P["mouth"], 6), "eyes": sum(ell(*e, 5) for e in P["eyes"]) if P["eyes"] else np.zeros((H, W), np.float32)}
hx, hy, hrx, hry = P["head"]
masks["head"] = ell(hx, hy, hrx, hry, 25) * np.clip(matte * 1.5, 0, 1)
nx, ny = P["neck"]; wy = P["waist_y"]
torso = np.zeros((H, W), np.float32); torso[int(ny * k): int(wy * k)] = 1
masks["torso"] = cv2.GaussianBlur(torso, (0, 0), 30) * (1 - masks["head"]) * matte
if P.get("lantern"):
    x0, y0, x1, y1 = [int(v * k) for v in P["lantern"]]
    lm = np.zeros((H, W), np.float32); lm[y0:y1, x0:x1] = 1
    masks["lantern"] = cv2.GaussianBlur(lm, (0, 0), 12)
if P.get("hair"):
    masks["hair"] = sum(ell(*e, 20) for e in P["hair"]) * matte
coat = np.zeros((H, W), np.float32); coat[int(wy * k):] = 1
masks["coat"] = cv2.GaussianBlur(coat, (0, 0), 40) * matte
np.savez_compressed(d / "masks.npz", **{a: b.astype(np.float16) for a, b in masks.items()})
meta = {"size": [W, H], "k": k, "neck": [nx * k, ny * k], "waist_y": wy * k,
        "lantern_pivot": [P["lantern_pivot"][0] * k, P["lantern_pivot"][1] * k] if P.get("lantern_pivot") else None}
(d / "meta.json").write_text(json.dumps(meta))
print("prepared", d, list(masks))
