"""T-069 v2: deepen the open mouth shapes of a rig so speech reads at night (S03 lip sync was borderline:
visual_qc mouth excess 0.09-0.10, correlation 0.30). Inside a box around the mouth, the mouth interior (pink:
red minus green > 38, where skin measures about 23) is darkened toward a deep red; teeth (near-white) and skin
are kept.

    python mouth_contrast.py <char_dir> x0 y0 x1 y1 [strength 0..1] [threshold]   (box in rig pixels)
Originals are kept in <char_dir>/v1/.
"""
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np


def run(d, box, k=0.6, thr=38):
    d = Path(d); (d / "v1").mkdir(exist_ok=True)
    x0, y0, x1, y1 = box
    for name in ("var_mouth_open.png", "var_mouth_round.png"):
        src = d / "v1" / name
        if not src.exists(): shutil.copy(d / name, src)
        im = cv2.imread(str(src)).astype(np.float32)
        b, g, r = im[..., 0], im[..., 1], im[..., 2]
        inner = np.clip((r - g - thr) / 15, 0, 1)
        box_m = np.zeros_like(inner); box_m[y0:y1, x0:x1] = 1
        inner = cv2.GaussianBlur(inner * box_m, (0, 0), 0.8)[..., None]
        deep = im * np.array([0.45, 0.38, 0.6], np.float32)   # BGR: darker, redder
        out = im * (1 - k * inner) + deep * (k * inner)
        cv2.imwrite(str(d / name), np.clip(out, 0, 255).astype(np.uint8))
        print(name, int((inner > 0.5).sum()), "px")


if __name__ == "__main__":
    a = sys.argv[1:]
    run(a[0], tuple(int(v) for v in a[1:5]), float(a[5]) if len(a) > 5 else 0.6, float(a[6]) if len(a) > 6 else 38)
