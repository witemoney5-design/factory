"""T-069 compositor setup: reuses the T-064 City compositor (prototypes/animation/city/scripts/cityfx.py, shots.py)
with this production's runtime root, and adds snow, breath vapour, candle sources and the "AI recreation" label.
Import this module before anything from the City scripts."""
import math
import sys
from pathlib import Path

import cv2
import numpy as np

CITY = Path(__file__).resolve().parents[2] / "city" / "scripts"
sys.path.insert(0, str(CITY))
import cityfx as fx  # noqa: E402

fx.ROOT = Path("/home/user/anim/truth")
fx.LAY = fx.ROOT / "layers"
import shots as C  # noqa: E402  (City shot classes: PlateShot, CharShot, auto_sources, colours)

C.CH = fx.ROOT / "chars"
W, H, FPS = fx.W, fx.H, fx.FPS
CANDLE = (1.0, 0.72, 0.38)
DAWN = (1.0, 0.82, 0.74)
COLD = (0.70, 0.80, 1.0)


class Snow:
    """Falling snow in screen space: far flakes small and slow, near flakes large, soft and fast (3 depth bands)."""
    def __init__(self, n=220, seed=4, fall=70.0, wind=18.0, near=26):
        r = np.random.default_rng(seed)
        self.p = np.c_[r.random(n) * W, r.random(n) * H, 0.25 + r.random(n) * 0.75].astype(np.float32)
        self.ph = r.random(n) * 6.28
        self.q = np.c_[r.random(near) * W, r.random(near) * H, 1.5 + r.random(near) * 1.5].astype(np.float32)
        self.fall, self.wind = fall, wind

    def draw(self, t, lum=0.25, tint=COLD):
        ov = np.zeros((H, W), np.float32)
        for (x0, y0, z), ph in zip(self.p, self.ph):
            x = (x0 + t * self.wind * z + 22 * z * math.sin(t * 0.8 + ph)) % W
            y = (y0 + t * self.fall * z) % H
            cv2.circle(ov, (int(x * 4), int(y * 4)), int((0.8 + 2.2 * z) * 4), lum * (0.4 + 0.6 * z), -1, cv2.LINE_AA, 2)
        ov = cv2.GaussianBlur(ov, (0, 0), 0.9)
        nv = np.zeros((H, W), np.float32)
        for k, (x0, y0, z) in enumerate(self.q):
            x = (x0 + t * (self.wind * 2.5) * z + 40 * math.sin(t * 0.7 + k)) % (W + 200) - 100
            y = (y0 + t * self.fall * 1.6 * z) % (H + 200) - 100
            cv2.circle(nv, (int(x * 4), int(y * 4)), int((5 + 4 * z) * 4), lum * 0.85, -1, cv2.LINE_AA, 2)
        ov = ov + cv2.GaussianBlur(nv, (0, 0), 2.5)
        return ov[..., None] * np.array(tint, np.float32)


def breath(lin, t, x, y, period=3.4, phase=0.0, size=60, gain=0.05, drift=(30, -40)):
    """A puff of breath vapour from (x, y) in plate pixels: grows, drifts and fades once per period."""
    u = ((t + phase) % period) / period
    if u > 0.55: return lin
    a = math.sin(math.pi * u / 0.55)
    cx, cy = x + drift[0] * u * 2, y + drift[1] * u * 2
    r = size * (0.5 + 1.2 * u)
    g = fx.radial(lin.shape[0], lin.shape[1], cx, cy, r)
    noise = fx.mist_layer(t, (lin.shape[0], lin.shape[1]), speed=(25, -30), scale=1.0, seed=int(x) % 17)
    m = (g * (0.5 + 0.8 * noise) * a * gain)[..., None]
    return lin * (1 - m) + m * 0.55


def candle_sources(pts, r=140, power=1.0):
    """Manual candle emitters (plate px) for the City light model."""
    return [{"x": x, "y": y, "r": r, "ry_down": r * 1.6, "ry_up": r * 0.8, "power": power, "core": 10, "kind": "lamp", "seed": k}
            for k, (x, y) in enumerate(pts)]
