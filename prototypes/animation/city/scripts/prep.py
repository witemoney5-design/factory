"""Prepare a generated plate for the T-064 compositor (CPU).

  python prep.py <plate.png> <outdir> [--size 1350x2363] [--no-lights]

Writes to <outdir>:
  color.png      Real-ESRGAN animevideov3 upscale (T-060's rig/upscale.py, BSD-3) to the overscan size
  disp.npy       relative disparity 0..1 (1 = nearest) from Depth-Anything-V2-Small (Apache-2.0), float16
  disp.png       preview of the disparity
  lights.json    detected light sources (bright warm blobs): position, area, kind guess, order by depth
  lights.png     overlay for review (numbers = source index)
The light list is a proposal: shot code may override kinds, reach and order after a person looks at lights.png.
"""
import argparse, json, sys, time
from pathlib import Path
import numpy as np
import cv2
from PIL import Image

sys.path.insert(0, "/home/user/factory")
ap = argparse.ArgumentParser()
ap.add_argument("plate"); ap.add_argument("out"); ap.add_argument("--size", default="")
ap.add_argument("--no-lights", action="store_true"); ap.add_argument("--vmin", type=float, default=0.82)
a = ap.parse_args()
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
src = Image.open(a.plate).convert("RGB")
if a.size: W, H = map(int, a.size.split("x"))
else: W = 1350; H = int(round(W * src.height / src.width))
times = {}

t = time.time()
import torch
torch.set_num_threads(3)
from prototypes.animation.rig.upscale import upscale_to
col = upscale_to(src, (W, H), kind="animevideov3")
col.save(out / "color.png")
times["upscale_s"] = round(time.time() - t, 1)

t = time.time()
from transformers import pipeline
de = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device="cpu")
pred = de(src)["predicted_depth"]
d = pred.squeeze().float().numpy()
d = cv2.resize(d, (W, H), interpolation=cv2.INTER_CUBIC)
lo, hi = np.percentile(d, 1), np.percentile(d, 99.5)
d = np.clip((d - lo) / (hi - lo + 1e-6), 0, 1)
np.save(out / "disp.npy", d.astype(np.float16))
Image.fromarray((d * 255).astype(np.uint8)).save(out / "disp.png")
times["depth_s"] = round(time.time() - t, 1)

if not a.no_lights:
    rgb = np.asarray(col).astype(np.float32) / 255
    hsv = cv2.cvtColor((rgb * 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
    h, s, v = hsv[..., 0] * 2, hsv[..., 1] / 255, hsv[..., 2] / 255
    warm = ((h < 60) | (h > 330)) & (s > 0.18) & (v > a.vmin)
    warm = cv2.morphologyEx(warm.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, stats, cents = cv2.connectedComponentsWithStats(warm, 8)
    srcs = []
    for i in range(1, n):
        x, y, w, hh, area = stats[i]
        if area < 40: continue
        fill = area / float(w * hh)
        kind = "window" if (fill > 0.55 and max(w, hh) / max(1, min(w, hh)) > 1.25) else "lamp"
        cx, cy = cents[i]
        srcs.append({"x": round(float(cx), 1), "y": round(float(cy), 1), "area": int(area), "bbox": [int(x), int(y), int(w), int(hh)],
                     "kind": kind, "disp": round(float(d[int(cy), int(cx)]), 3)})
    srcs.sort(key=lambda s: s["disp"])  # far first: the order lamps die in the lights-out beat
    for k, s_ in enumerate(srcs): s_["i"] = k
    (out / "lights.json").write_text(json.dumps({"size": [W, H], "sources": srcs}, indent=1))
    ov = (rgb * 255).astype(np.uint8).copy()
    for s_ in srcs:
        x, y, w, hh = s_["bbox"]
        c = (255, 60, 60) if s_["kind"] == "lamp" else (60, 200, 255)
        cv2.rectangle(ov, (x, y), (x + w, y + hh), c, 2)
        cv2.putText(ov, str(s_["i"]), (x, max(12, y - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, c, 2)
    Image.fromarray(ov).resize((W // 2, H // 2)).save(out / "lights.png")
    times["lights"] = len(srcs)
(out / "prep.json").write_text(json.dumps({"plate": a.plate, "size": [W, H], **times}, indent=1))
print(json.dumps(times))
