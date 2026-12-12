"""Cut Lotus out of a white-background pose (anime segmentation, CPU) and locate her lantern and head.
Usage: python cutout.py in.png out.png  -> prints JSON meta (normalised to the cropped image)."""
import json, sys
import numpy as np
from PIL import Image
from imgutils.segment import segment_rgba_with_isnetis
from imgutils.detect import detect_heads

src, dst = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB")
_, rgba = segment_rgba_with_isnetis(im)
a = np.asarray(rgba.convert("RGBA")).copy()
rgb = np.asarray(im).astype(np.int16)
border = np.concatenate([rgb[:4].reshape(-1, 3), rgb[-4:].reshape(-1, 3), rgb[:, :4].reshape(-1, 3), rgb[:, -4:].reshape(-1, 3)])
if border.mean() > 235:
    # white-background pose: anything clearly not white belongs to her (keeps the lantern glow the segmenter drops)
    from PIL import ImageFilter
    nonwhite = Image.fromarray(((255 - rgb.min(-1)) > 28).astype(np.uint8) * 255).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(5))
    a[..., 3] = np.maximum(a[..., 3], np.asarray(nonwhite.filter(ImageFilter.GaussianBlur(1))))
    a[..., :3] = rgb.astype(np.uint8)
    rgba = Image.fromarray(a, "RGBA")
ys, xs = np.where(a[..., 3] > 128)
x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
crop = rgba.crop((x0, y0, x1, y1)); crop.save(dst)
c = np.asarray(crop.convert("RGBA")).astype(np.float32) / 255
v = c[..., :3].max(-1); s = (v - c[..., :3].min(-1)) / np.maximum(v, 1e-6)
glow = (v > 0.85) & (s > 0.3) & (c[..., 3] > 0.5)
glow[: int(glow.shape[0] * 0.35)] = False  # lantern is held below the shoulders
lantern = None
if glow.sum() > 200:
    gy, gx = np.where(glow); lantern = [round(float(gx.mean()) / c.shape[1], 3), round(float(gy.mean()) / c.shape[0], 3)]
heads = detect_heads(crop.convert("RGB"))
head = None
if heads:
    (hx0, hy0, hx1, hy1), _, _ = max(heads, key=lambda h: h[2])
    head = [round(hx0 / c.shape[1], 3), round(hy0 / c.shape[0], 3), round((hx1 - hx0) / c.shape[1], 3), round((hy1 - hy0) / c.shape[0], 3)]
print(json.dumps({"w": int(x1 - x0), "h": int(y1 - y0), "lantern": lantern, "head": head, "touches_bottom": bool(y1 >= im.height - 2)}))
