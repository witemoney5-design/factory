"""T-064 shots. Each shot class has .dur (s) and .frame(t) -> uint8 HxWx3. See ../shotlist.json for the plan."""
import json, math
import numpy as np
import cv2
from PIL import Image
import cityfx as fx
from cityfx import W, H

AMBER = (1.0, 0.62, 0.28)
GREEN = (0.35, 1.0, 0.55)
GOLD = (1.0, 0.78, 0.35)


# ------------------------------------------------------------------ the lamp street
STREET_VP = (606, 1345)
STREET_LAMPS = [  # plate px, reach; far -> near (the order they die in)
    (607, 1343, 70, 14), (590, 1175, 120, 16), (813, 1231, 150, 20), (483, 1100, 200, 22), (362, 779, 300, 38), (880, 555, 360, 45), (1249, 243, 430, 70)]


def street_disp(pl):
    """Analytic corridor disparity (one-point perspective: inverse depth grows linearly with the distance
    from the vanishing point, for both walls and the ground); the sky keeps Depth-Anything's value."""
    h, w = pl["h"], pl["w"]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    vx, vy = STREET_VP
    an = np.maximum(np.abs(xx - vx) / (w - vx), (yy - vy) / (h - vy))
    an = np.clip(an, 0, 1) ** 0.9
    sky = (pl["disp"] < 0.035) & (yy < vy)
    d = np.where(sky, pl["disp"] * 0.5, an)
    return cv2.GaussianBlur(d.astype(np.float32), (0, 0), 3), sky


class Street:
    dur = 4.0
    def __init__(self):
        pl = fx.load_plate("street")
        self.pl = pl
        self.disp, sky = street_disp(pl)
        skym = cv2.GaussianBlur(sky.astype(np.float32), (0, 0), 6)
        pl["lin"] = pl["lin"] * (1 - 0.82 * skym[..., None])  # Morrow has a black sky
        L = json.loads((fx.LAY / "street" / "lights.json").read_text())["sources"]
        src = [{"x": x, "y": y, "r": r, "ry_down": r * 2.6, "power": 1.0, "kind": "lamp", "core": c} for x, y, r, c in STREET_LAMPS]
        rng = np.random.default_rng(4)
        for s in L:
            if s["kind"] == "window" and s["y"] < STREET_VP[1] + 30 and s["area"] > 150:
                src.append({"x": s["x"], "y": s["y"], "r": max(14.0, 0.8 * math.sqrt(s["area"])), "ry_down": 3 * max(14.0, math.sqrt(s["area"])), "power": 1.3, "kind": "window", "core": 0.55 * math.sqrt(s["area"]),
                            "delay": float(rng.random() * 0.35)})
        for s in src:  # each window follows the lamp nearest to it in depth (its stretch of street)
            d = math.hypot(s["x"] - STREET_VP[0], s["y"] - STREET_VP[1])
            s["dist"] = d
        lamp_d = [math.hypot(x - STREET_VP[0], y - STREET_VP[1]) for x, y, _, _ in STREET_LAMPS]
        for s in src:
            s["group"] = int(np.argmin([abs(s["dist"] - ld) for ld in lamp_d])) if s["kind"] == "window" else lamp_d.index(s["dist"]) if s["dist"] in lamp_d else 0
        for k in range(len(STREET_LAMPS)): src[k]["group"] = k
        self.src = src
        self.lights = fx.Lights(pl, src, ambient=0.3, dark_gain=0.05)
        self.dust = fx.Dust(n=140, seed=5, fall=10, wind=-5)

    def intens(self, t, deaths=None):
        """per-source intensity: flicker; lamps in `deaths` (group -> time) sputter and go out"""
        I = []
        for k, s in enumerate(self.src):
            v = fx.lamp_flicker(t, k, 0.05 if s["kind"] == "lamp" else 0.02)
            if deaths is not None:
                td = deaths[s["group"]] + s.get("delay", 0.0)
                u = t - td
                if u > 0:
                    if s["kind"] == "lamp" and u < 0.28:  # sputter: a flare, a dip, a last flicker, gone
                        v *= [1.35, 0.3, 0.8, 0.15, 0.45, 0.0][min(5, int(u / 0.05))]
                    elif s["kind"] == "window" and u < 0.12: v *= 1 - u / 0.12
                    else: v = 0.0
            I.append(v)
        return I

    def compose(self, t, cam, I, I_amb, lantern=None, mist=0.35, dust=1.0, fade=1.0):
        pl = self.pl
        f = self.lights.field(I, I_amb)
        lin = self.lights.apply(pl["lin"], I, I_amb, field=f)
        if lantern is not None:
            x, y, r, col, g = lantern
            lin = fx.lantern_light(lin, x, y, r, col, g, disp=self.disp, ldisp=float(self.disp[int(min(pl['h']-1, y)), int(min(pl['w']-1, x))]))
        # fog in plate space: thicker far away, lit by the lamps (light field) so lamps get halos
        m = fx.mist_layer(t, (pl["h"], pl["w"]), speed=(22, -3), scale=1.6, seed=2)
        fog = m * (1 - self.disp) ** 1.5 * mist
        lin = lin * (1 - 0.35 * fog[..., None]) + fog[..., None] * (np.array(AMBER, np.float32) * 0.22 * f[..., None] + 0.004)
        scr = fx.warp(lin, cam, disp=self.disp)
        if dust:
            fs = cv2.resize(f, (pl["w"] // 8, pl["h"] // 8))
            def lf(x, y):
                px, py = cam.cx + (x - W / 2) / cam.s, cam.cy + (y - H / 2) / cam.s
                return 0.25 * float(fs[int(np.clip(py / 8, 0, fs.shape[0] - 1)), int(np.clip(px / 8, 0, fs.shape[1] - 1))]) ** 2
            scr = scr + self.dust.draw(t, lf, dust) * np.array(AMBER, np.float32)
        return scr


class StreetPOV(Street):
    """Her point of view: the empty lamp street, every shutter closed. Static-hold camera with a slow
    breathing drift; the lamps flicker, fog crawls, ash falls."""
    dur = 3.2
    def frame(self, t):
        s = 0.86
        cam = fx.Cam(675 + 6 * fx.noise1(t, 1, 0.3), 1180 - 4 * t, s, tz=0.012 * t, px=4 * fx.noise1(t, 2, 0.25))
        I = self.intens(t)
        return fx.grade(self.compose(t, cam, I, 1.0), t, exposure=1.05)


class LightsOut(Street):
    """Lights out: lamps die one after another from the far end toward camera, windows follow their stretch
    of street, the fog loses its glow, then only black. Slow push-in (genuine parallax)."""
    dur = 5.0
    DEATHS = [0.55, 0.95, 1.35, 1.8, 2.3, 2.85, 3.45]
    def frame(self, t):
        cam = fx.Cam(675, 1240, 0.86, tz=0.03 * t, fx=STREET_VP[0] * 1.0, fy=STREET_VP[1] * 1.0)
        I = self.intens(t, self.DEATHS)
        lamps = I[: len(STREET_LAMPS)]
        amb = max(0.0, float(np.mean(lamps))) ** 1.5
        lin = self.compose(t, cam, I, amb, dust=1.0)
        fade = 1.0 - fx.ease((t - 3.7) / 1.0) * 1.0
        return fx.grade(lin, t, exposure=1.05, fade=fade)


SHOTS = {"street-pov": StreetPOV, "lights-out": LightsOut}
