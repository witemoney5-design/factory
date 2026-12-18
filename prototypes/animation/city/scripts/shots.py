"""T-064 shots. Each shot class has .dur (s) and .frame(t) -> uint8 HxWx3. See ../shotlist.json for the plan."""
import json, math
from pathlib import Path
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
            v = fx.lamp_flicker(t, k, 0.1 if s["kind"] == "lamp" else 0.03)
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
        cam = fx.Cam(675 + 6 * fx.noise1(t, 1, 0.3), 1180 - 4 * t, s, tz=0.03 * t, px=30 * fx.noise1(t, 2, 0.4))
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




# ------------------------------------------------------------------ generic plate shot
def auto_sources(name, min_area=60, scale=1.0, power=1.0):
    L = json.loads((fx.LAY / name / "lights.json").read_text())["sources"]
    out = []
    for s in L:
        if s["area"] < min_area: continue
        a = math.sqrt(s["area"])
        lamp = s["kind"] == "lamp"
        out.append({"x": s["x"], "y": s["y"], "r": (3.2 if lamp else 1.2) * a * scale, "ry_down": (6 if lamp else 3) * a * scale,
                    "core": 0.6 * a, "power": power, "kind": s["kind"], "seed": s["i"]})
    return out


class PlateShot:
    """A plate with flickering lights, drifting fog, ash/dust and a camera move with depth parallax."""
    plate = None; dur = 3.0; mist = 0.3; dust_n = 120; ambient = 0.5; exposure = 1.0; flick = 0.1
    def __init__(self):
        self.pl = fx.load_plate(self.plate)
        self.disp = cv2.GaussianBlur(self.pl["disp"], (0, 0), 2)
        self.src = self.sources()
        self.lights = fx.Lights(self.pl, self.src, ambient=self.ambient, dark_gain=0.05)
        self.dust = fx.Dust(n=self.dust_n, seed=hash(self.plate) % 1000, fall=9, wind=4) if self.dust_n else None
        self.setup()

    def setup(self): pass
    def sources(self): return auto_sources(self.plate)
    def cam(self, t): raise NotImplementedError
    def intens(self, t): return [fx.lamp_flicker(t, s.get("seed", k), self.flick if s["kind"] == "lamp" else 0.02) for k, s in enumerate(self.src)]
    def amb(self, t): return 1.0
    def plate_fx(self, t, lin, field): return lin
    def screen_fx(self, t, scr, cam): return scr
    def fade(self, t): return 1.0

    def frame(self, t):
        pl = self.pl
        I = self.intens(t)
        f = self.lights.field(I, self.amb(t))
        lin = self.lights.apply(pl["lin"], I, self.amb(t), field=f)
        lin = self.plate_fx(t, lin, f)
        if self.mist:
            m = fx.mist_layer(t, (pl["h"], pl["w"]), speed=(20, -3), scale=1.6, seed=3)
            fog = m * (1 - self.disp) ** 1.3 * self.mist
            lin = lin * (1 - 0.3 * fog[..., None]) + fog[..., None] * (np.array(AMBER, np.float32) * 0.2 * f[..., None] + 0.004)
        cam = self.cam(t)
        scr = fx.warp(lin, cam, disp=self.disp)
        if self.dust is not None:
            fs = cv2.resize(f, (pl["w"] // 8, pl["h"] // 8))
            def lf(x, y):
                px, py = cam.cx + (x - W / 2) / cam.s, cam.cy + (y - H / 2) / cam.s
                return 0.25 * float(fs[int(np.clip(py / 8, 0, fs.shape[0] - 1)), int(np.clip(px / 8, 0, fs.shape[1] - 1))]) ** 2
            scr = scr + self.dust.draw(t, lf) * np.array(AMBER, np.float32)
        scr = self.screen_fx(t, scr, cam)
        return fx.grade(scr, t, exposure=self.exposure, fade=self.fade(t))


class Door(PlateShot):
    """Travel in: the old door in the city wall glows green at its edges, light spills across the cobbles,
    then fades. Slow push toward the door."""
    plate = "door"; dur = 2.6; mist = 0.35
    DOOR = (100, 1340, 235, 2100)
    def setup(self):
        x0, y0, x1, y1 = self.DOOR
        m = np.zeros((self.pl["h"], self.pl["w"]), np.float32)
        cv2.line(m, (x1 - 4, y0 + 90), (x1 - 4, y1 - 10), 1.0, 5)   # the opening seam
        cv2.line(m, (x0 + 10, y1 - 6), (x1, y1 - 6), 0.7, 4)          # light under the door
        cv2.ellipse(m, ((x0 + x1) // 2, y0 + 70), ((x1 - x0) // 2 - 6, 64), 0, 180, 360, 0.5, 4)
        self.edge = cv2.GaussianBlur(m, (0, 0), 5) + 0.5 * cv2.GaussianBlur(m, (0, 0), 25)
    def cam(self, t):
        u = t / self.dur
        return fx.Cam(560 - 60 * u, 1380 + 40 * u, 0.86 + 0.05 * u, tz=0.12 * u, px=60 - 120 * u, fx=170, fy=1720)
    def plate_fx(self, t, lin, f):
        g = fx.ease(t / 0.9) * (1 - fx.ease((t - 1.8) / 0.8))
        pulse = 1 + 0.15 * math.sin(t * 9)
        lin = lin + self.edge[..., None] * np.array(GREEN, np.float32) * 0.55 * g * pulse
        lin = fx.lantern_light(lin, 330, 2150, 300 + 160 * fx.ease(t / 1.2), GREEN, 0.9 * g, floor=0.03)
        return lin


class Skyline(PlateShot):
    """Rise over the rooftops: thousands of amber lamps under a black sky; pedestal up with parallax."""
    plate = "skyline"; dur = 4.2; mist = 0.45; dust_n = 80; flick = 0.08
    def sources(self): return auto_sources(self.plate, min_area=20, scale=1.3)
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(675, 1480 - 600 * u, 1.1, tz=0.06 * u, py=-140 * u, fx=675, fy=1100)


class Chain(PlateShot):
    """Insert: chains of small lamps across the alley; a cat asleep at a lamp post. Slow push, lamps sway."""
    plate = "chain"; dur = 2.4; mist = 0.3; flick = 0.09
    def cam(self, t):
        u = t / self.dur
        return fx.Cam(700, 1250 - 50 * u, 0.88, tz=0.12 * u, px=80 - 160 * u, fx=900, fy=1500)


class Gallery(PlateShot):
    """The Hall of Pictures: the sunrise painting in the gilded frame, the dust sheet on the floor, chandeliers
    flickering, a pale moth drifting toward the lamp. Parallax glide right-to-left."""
    plate = "gallery"; dur = 3.0; mist = 0.12; dust_n = 160; ambient = 0.6
    FRAME = [(292, 712), (668, 728), (660, 952), (300, 934)]  # inner picture corners (plate px)
    def setup(self):
        p = np.asarray(Image.open(fx.LAY / "painting" / "color.png").convert("RGB"))
        ph, pw = p.shape[:2]
        crop = p[int(ph * 0.25): int(ph * 0.25) + int(pw * 0.6)]
        srcq = np.float32([[0, 0], [crop.shape[1], 0], [crop.shape[1], crop.shape[0]], [0, crop.shape[0]]])
        dstq = np.float32([[x + 10, y + 10] for x, y in [self.FRAME[0]]] + [[self.FRAME[1][0] - 10, self.FRAME[1][1] + 10], [self.FRAME[2][0] - 10, self.FRAME[2][1] - 10], [self.FRAME[3][0] + 10, self.FRAME[3][1] - 10]])
        M = cv2.getPerspectiveTransform(srcq, dstq)
        warped = cv2.warpPerspective(fx.to_lin(crop), M, (self.pl["w"], self.pl["h"]))
        mask = cv2.warpPerspective(np.ones(crop.shape[:2], np.float32), M, (self.pl["w"], self.pl["h"]))
        mask = cv2.GaussianBlur(mask, (0, 0), 1.5)[..., None]
        # the painting is old: darker, varnish-yellowed, lit by the room (keep 55 % of the room's shading)
        shade = cv2.GaussianBlur(self.pl["lin"].mean(-1), (0, 0), 25)[..., None]
        old = warped * np.array([0.7, 0.58, 0.38], np.float32) * (0.15 + 0.9 * shade)
        self.pl["lin"] = self.pl["lin"] * (1 - mask) + old * mask
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(720 - 80 * u, 1250, 0.86, tz=0.08 * u, px=150 - 300 * u, fx=500, fy=900)
    def screen_fx(self, t, scr, cam):
        # moth: drifts toward the right chandelier, wings beating
        x = 300 + 380 * t / self.dur + 30 * math.sin(t * 2.3); y = 1300 - 260 * t / self.dur + 25 * math.sin(t * 3.1)
        flap = abs(math.sin(t * 22))
        ov = np.zeros((H, W), np.float32)
        for sgn in (-1, 1):
            cv2.ellipse(ov, (int(x * 4 + sgn * 26 * flap), int(y * 4)), (int(34 * flap + 6), 22), sgn * 25, 0, 360, 1.0, -1, cv2.LINE_AA, 2)
        ov = cv2.GaussianBlur(ov, (0, 0), 1.0)
        return scr * (1 - 0.8 * ov[..., None]) + ov[..., None] * np.array([0.5, 0.45, 0.38], np.float32)


class PaintingTilt(PlateShot):
    """Insert: tilt up the painting -- the towers of Morrow, then the golden sunrise above them. Lamp light
    glints across the old varnish as the lamp moves; craquelure is part of the paint."""
    plate = "painting"; dur = 3.0; mist = 0.0; dust_n = 70; ambient = 1.0
    def sources(self): return []
    def setup(self):
        lin = self.pl["lin"]
        rng = np.random.default_rng(2)
        h, w = lin.shape[:2]
        crack = np.zeros((h, w), np.float32)
        for _ in range(900):  # craquelure: short random polyline cracks
            x, y = rng.random() * w, rng.random() * h
            for _ in range(6):
                a = rng.random() * 6.283; L = 10 + rng.random() * 30
                x2, y2 = x + math.cos(a) * L, y + math.sin(a) * L
                cv2.line(crack, (int(x), int(y)), (int(x2), int(y2)), 1.0, 1, cv2.LINE_AA); x, y = x2, y2
        crack = cv2.GaussianBlur(crack, (0, 0), 0.7)
        self.pl["lin"] = lin * np.array([0.92, 0.82, 0.62], np.float32) * (1 - 0.55 * crack[..., None])
        self.disp = np.full_like(self.disp, 0.5)
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(675, 1700 - 900 * u, 1.0, tz=0.0, fx=675, fy=1200)
    def plate_fx(self, t, lin, f):
        lin = lin * 0.55
        return fx.lantern_light(lin, 500 + 300 * t / self.dur, 1700 - 800 * t / self.dur, 520, AMBER, 0.9, floor=0.0)


class Cobbles(PlateShot):
    """At the edge of her lantern's pool, gold light breathes up between the cobblestones. City dark."""
    plate = "cobbles"; dur = 3.2; mist = 0.06; dust_n = 60; ambient = 1.0
    def sources(self): return []
    def setup(self):
        g = self.pl["lin"].mean(-1)
        bh = cv2.morphologyEx((np.sqrt(g) * 255).astype(np.uint8), cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
        cr = np.clip((bh.astype(np.float32) - 30) / 40, 0, 1) * (g < np.percentile(g, 40))
        yy = np.mgrid[0:cr.shape[0], 0:cr.shape[1]][0]
        cr *= np.clip((yy - 1450) / 400, 0, 1)
        self.crack = cr; self.crackglow = cv2.GaussianBlur(cr, (0, 0), 12)
    def cam(self, t):
        u = t / self.dur
        return fx.Cam(675, 1500 + 40 * u, 0.86, tz=0.1 * u, px=100 - 200 * u, fx=675, fy=1900)
    def plate_fx(self, t, lin, f):
        lin = lin * 0.07 * np.array([0.6, 0.75, 1.0], np.float32)
        lin = fx.lantern_light(lin, 420, 2250, 450, GREEN, 2.0, floor=0.03)
        rise = fx.ease(t / 2.2)
        beat = 0.75 + 0.25 * math.sin(t * 2 * math.pi / 1.6) ** 2
        glow = (self.crack * 1.2 + self.crackglow * 2.0) * rise * beat
        return lin + glow[..., None] * np.array(GOLD, np.float32) * 1.1


class Reveal(PlateShot):
    """Reveal: high over the dark city; thin lines of gold glow beneath every street like veins, pulsing.
    One tiny green point in the middle: Lotus. Camera rises (pulls back) with parallax."""
    plate = "skyline"; dur = 4.0; mist = 0.12; dust_n = 50
    def sources(self): return []
    def setup(self):
        lin = self.pl["lin"]
        hsv = cv2.cvtColor((np.sqrt(lin) * 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
        v = hsv[..., 2].astype(np.uint8)
        th = cv2.morphologyEx(v, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))).astype(np.float32)
        warm = np.clip((th - 25) / 50, 0, 1) * (hsv[..., 0] < 35)
        self.veins = cv2.GaussianBlur(warm, (0, 0), 1.5) + 0.5 * cv2.GaussianBlur(warm, (0, 0), 8)
        self.dark = lin * 0.05 * np.array([0.55, 0.7, 1.0], np.float32)
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(675, 1180 - 80 * u, 0.95 - 0.09 * u, tz=-0.06 * u, py=-60 * u, fx=675, fy=1180)
    def plate_fx(self, t, lin, f):
        beat = 0.6 + 0.4 * (0.5 + 0.5 * math.sin(t * 2 * math.pi / 2.0 - 1.5)) ** 2
        rise = fx.ease(t / 1.5)
        out = self.dark + self.veins[..., None] * np.array(GOLD, np.float32) * 0.7 * beat * rise
        return fx.bloom(out, 675, 1180, 9, GREEN, 0.9)
    def fade(self, t): return 1.0 - fx.ease((t - self.dur + 0.6) / 0.6)


class Black(Cobbles):
    """Black. Only the voice: "We buried it." A last green ember (her lantern) swinging in the dark; under the
    voice, the first hair-thin gold seams breathe up through the unseen cobbles (v2: v1 was a dead black hold
    that the slideshow QC rightly flagged)."""
    dur = 2.4; mist = 0.0; dust_n = 30; ambient = 0.05
    def amb(self, t): return 0.3  # only lights the ash: the plate itself is zeroed in plate_fx
    def cam(self, t):
        return fx.Cam(675, 1560 + 20 * t / self.dur, 0.9, tz=0.03 * t / self.dur, fx=675, fy=1900)
    def plate_fx(self, t, lin, f):
        lin = lin * 0.0
        sw = math.sin(t * 2.0)
        ex, ey = 675 + 70 * sw, 1250 - 8 * abs(sw)  # plate coords of the ember (her lantern, swinging)
        lin = fx.bloom(lin, ex, ey, 22, GREEN, 0.06 * (0.8 + 0.2 * math.sin(t * 3)))
        lin = fx.bloom(lin, ex, ey, 160, GREEN, 0.006)
        rise = fx.ease(max(0.0, (t - 0.2) / 1.2))
        beat = 0.25 + 0.75 * math.sin(t * 2 * math.pi / 1.6) ** 4  # a heartbeat from under the street
        glow = (self.crack * 0.9 + self.crackglow * 1.2) * rise * beat
        return lin + glow[..., None] * np.array(GOLD, np.float32) * 0.9


# ------------------------------------------------------------------ characters in scene
CH = fx.ROOT / "chars"
VIS = {"A": "mouth_closed", "B": "mouth_small", "G": "mouth_small", "H": "mouth_small", "C": "mouth_open", "D": "mouth_open",
       "E": "mouth_round", "F": "mouth_round", "X": None}


class CharShot(PlateShot):
    """A character generated into the scene, split into a background layer and a rigged character layer.
    Both are lit by the scene's own lights (flicker) and the lantern; the camera moves with parallax, the
    character's mouth follows the performance track (visemes), blinks, head and breathing come from it too."""
    char = None; tracks = None; char_disp = None; mist = 0.15; dust_n = 90
    def setup(self):
        d = CH / self.char
        meta = json.loads((d / "meta.json").read_text())
        col = np.asarray(Image.open(d / "color.png").convert("RGB"))
        matte = np.asarray(Image.open(d / "matte.png"))
        self.bg = fx.to_lin(np.asarray(Image.open(d / "bg.png").convert("RGB")))
        M = {k: v.astype(np.float32) for k, v in np.load(d / "masks.npz").items()}
        var = {}
        for k in ("mouth_closed", "mouth_small", "mouth_open", "mouth_round", "eyes_closed"):
            p = d / f"var_{k}.png"
            if p.exists(): var[k] = np.asarray(Image.open(p).convert("RGB"))
        self.rig = fx.Rig(np.dstack([col, matte]), var, M, meta["neck"], meta["waist_y"], meta.get("lantern_pivot"))
        if self.char_disp is None:
            m = matte > 128
            self.char_disp = float(np.median(self.disp[m])) if m.any() else 0.7
        self.bg_disp = np.where(matte > 128, np.minimum(self.disp, self.char_disp * 0.8), self.disp).astype(np.float32)
        self.bg_disp = cv2.GaussianBlur(self.bg_disp, (0, 0), 8)
        self.trks = [(t0, json.loads(Path(p).read_text())) for t0, p in (self.tracks or [])]
        self.more()

    def more(self): pass
    def pose(self, t):
        """rig parameters at shot time t"""
        act = [(t0, tr) for t0, tr in self.trks if 0 <= t - t0 <= tr["duration_s"]]
        if act:
            t0, tr = act[0]; v, b, (yaw, pitch, roll) = fx.track_state(tr, t - t0)
        else:
            v, b, (yaw, pitch, roll) = None, 0.0, (0, 0, 0)
        if not act:  # idle blinks while listening
            u = (t % 3.1) / 0.14; b = max(0.0, 1 - abs(u - 0.5) * 2) if u < 1 else 0.0
        mouth = VIS.get(v) if v else None
        return dict(mouth=mouth, blink=b, roll=roll * 1.4 + 1.2 * fx.noise1(t, 7, 0.35), nod=pitch * 2.2 + 2.0 * fx.noise1(t, 8, 0.3), yaw=yaw * 2.5,
                    breath=3.0 * math.sin(t * 2 * math.pi / 3.6))
    def char_fx(self, t, rgb, a): return rgb, a
    def char_cam(self, t): return self.cam(t)

    def frame(self, t):
        pl = self.pl
        I = self.intens(t); amb = self.amb(t)
        f = self.lights.field(I, amb)
        bg = self.lights.apply(self.bg, I, amb, field=f)
        bg = self.plate_fx(t, bg, f)
        rgb, a = self.rig.frame(**self.pose(t))
        rgb = self.lights.apply(rgb, I, amb, field=f)
        rgb = self.plate_fx(t, rgb, f)
        rgb, a = self.char_fx(t, rgb, a)
        if self.mist:
            m = fx.mist_layer(t, (pl["h"], pl["w"]), speed=(20, -3), scale=1.6, seed=3)
            fog = m * (1 - self.bg_disp) ** 1.3 * self.mist
            bg = bg * (1 - 0.3 * fog[..., None]) + fog[..., None] * (np.array(AMBER, np.float32) * 0.2 * f[..., None] + 0.004)
        cam = self.cam(t)
        scr = fx.warp(bg, cam, disp=self.bg_disp)
        cc = self.char_cam(t)
        crgb = fx.warp(rgb, cc, const_disp=self.char_disp)
        ca = fx.warp(a, cc, const_disp=self.char_disp, border=cv2.BORDER_CONSTANT)
        scr = fx.over(scr, crgb, ca)
        if self.dust is not None:
            fs = cv2.resize(f, (pl["w"] // 8, pl["h"] // 8))
            def lf(x, y):
                px, py = cam.cx + (x - W / 2) / cam.s, cam.cy + (y - H / 2) / cam.s
                return 0.25 * float(fs[int(np.clip(py / 8, 0, fs.shape[0] - 1)), int(np.clip(px / 8, 0, fs.shape[1] - 1))]) ** 2
            scr = scr + self.dust.draw(t, lf) * np.array(AMBER, np.float32)
        scr = self.screen_fx(t, scr, cam)
        return fx.grade(scr, t, exposure=self.exposure, fade=self.fade(t))


class Corner(PlateShot):
    """Fair clue, never mentioned: in the painting's corner, a small sun with its one eye shut.
    Static hold (tiny drift); a glint of lamp light crosses the varnish; dust in the light."""
    plate = "painting-eye" if (fx.LAY / "painting-eye" / "color.png").exists() else "painting"; dur = 1.2; mist = 0.0; dust_n = 40; ambient = 1.0
    def sources(self): return []
    def cam(self, t):
        return fx.Cam(1180 + 6 * t, 230 + 4 * t, 2.6, tz=0.0)
    def plate_fx(self, t, lin, f):
        lin = lin * 0.5 * np.array([0.95, 0.85, 0.65], np.float32)
        return fx.lantern_light(lin, 1050 + 200 * t, 200, 160, AMBER, 1.0, floor=0.0)


class LotusWalk(CharShot):
    """Lotus walks through the lamp-lit dark, lantern in hand. Legs are out of frame (no walk cycle on CPU):
    the walk is carried by a tracking camera (background parallax), a two-step body bob and roll, the lantern
    swinging on its handle with its green light moving across the surroundings, hair and coat lagging."""
    plate = "lotus-walk"; char = "lotus-walk"; dur = 3.0; mist = 0.25; dust_n = 110; flick = 0.07; exposure = 0.8
    STEP = 0.5
    def cam(self, t):
        return fx.Cam(675 + 10 * t, 1150, 0.88, tz=0.015 * t, px=-130 * t, fx=675, fy=1100)
    def char_cam(self, t):  # she walks with the camera: the truck moves the street, not her
        c = self.cam(t); c.px = 0.0; return c
    def pose(self, t):
        p = super().pose(t)
        ph = t / self.STEP * math.pi
        c = self.cam(t)
        p.update(bob=(0.0, -7 * abs(math.sin(ph)) + 3),
                 roll=p["roll"] + 0.9 * math.sin(ph), lantern=7 * math.sin(ph * 0.5 + 0.6),
                 hair=(3 * math.sin(ph + 0.8), 2.0), coat=6 * math.sin(ph + 1.2), mouth=None)
        return p
    def plate_fx(self, t, lin, f):
        ph = t / self.STEP * math.pi
        sw = math.radians(7 * math.sin(ph * 0.5 + 0.6))
        lx, ly = 1076 + 330 * math.sin(-sw), 1960 + 330 * (1 - math.cos(sw))  # lantern body hangs ~330 px below the pivot
        return fx.lantern_light(lin, lx, ly, 520, GREEN, 0.35, floor=0.01)


LINES = "/home/user/anim/city/audio/lines"


class OrielLadder(CharShot):
    """Oriel at his lamp post, ladder behind him, speaks to the stranger; when Lotus answers off screen her
    green lantern light rises on him from below-left."""
    plate = "oriel-ladder"; char = "oriel-ladder"; dur = 5.4; mist = 0.2; flick = 0.07
    tracks = [(0.2, LINES + "/others/o03-ladder.perf.json")]
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(675, 1230 - 110 * u, 0.9 + 0.04 * u, tz=0.04 * u, py=-40 * u, fx=650, fy=800)
    def plate_fx(self, t, lin, f):
        g = fx.ease((t - 3.7) / 0.8)
        return fx.lantern_light(lin, 150, 2300, 700, GREEN, 0.5 * g, floor=0.004) if g > 0 else lin


class OrielStreet(CharShot):
    """Oriel: 'There's only night.' He listens to 'And in the morning?' and answers 'The what?' with an
    honest head tilt. Slow push."""
    plate = "oriel-street"; char = "oriel-street"; dur = 5.1; mist = 0.12; flick = 0.07
    tracks = [(0.1, LINES + "/others/o05-onlynight.track.json"), (3.3, LINES + "/others/o07-thewhat.track.json")]
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(675, 1100, 0.9 + 0.08 * u, tz=0.05 * u, px=20 * u, fx=675, fy=800)
    def pose(self, t):
        p = super().pose(t)
        p["roll"] += 6.0 * fx.ease((t - 3.0) / 0.5)
        return p
    def plate_fx(self, t, lin, f):
        return fx.lantern_light(lin, 200, 2200, 650, GREEN, 0.3, floor=0.003)


class OrielGallery(CharShot):
    """Oriel looks up at the sun for the first time: 'What's that bright thing, up in the sky?'"""
    plate = "oriel-gallery"; char = "oriel-gallery"; dur = 3.2; mist = 0.05; dust_n = 140; flick = 0.06
    tracks = [(0.25, LINES + "/others/o09-bright.perf.json")]
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(675, 1150, 0.9 + 0.06 * u, tz=0.04 * u, fx=675, fy=700)
    def plate_fx(self, t, lin, f):
        return fx.lantern_light(lin, 900 + 60 * math.sin(t * 1.3), 300, 700, GOLD, 0.25 + 0.05 * fx.noise1(t, 3, 4), floor=0.002)


class LotusClose(CharShot):
    """'That's the sun. What happened to yours?' Lotus in 3/4 profile, the painting's gold on her face."""
    plate = "lotus-close"; char = "lotus-close"; dur = 3.8; mist = 0.05; dust_n = 120; flick = 0.05
    tracks = [(0.35, LINES + "/l10-sun/track.json")]
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(675, 1050, 0.9 + 0.05 * u, tz=0.03 * u, px=-25 * u, fx=675, fy=700)
    def more(self):
        # v2: the generated backdrop (pale crystal shards) read as an abstract studio; sink it into the dark gallery
        self.bg = self.bg * 0.28 * np.array([0.8, 0.85, 1.0], np.float32)
    def plate_fx(self, t, lin, f):
        return fx.lantern_light(lin, 1250, 500, 700, GOLD, 0.3 + 0.06 * fx.noise1(t, 5, 3), floor=0.002)


class LotusDark(LotusClose):
    """The gallery lamp has died: only her green lantern, from below, lights her. She breathes and blinks."""
    dur = 1.6; tracks = []; dust_n = 40
    def cam(self, t):
        # v2: a slow drift-and-push after the shock (parallax between her and the gallery) instead of a locked frame
        u = fx.ease(t / self.dur)
        return fx.Cam(675 + 30 * u, 1050 - 20 * u, 0.95 + 0.06 * u, tz=0.08 * u, px=-80 * u, fx=675, fy=700)
    def intens(self, t): return [0.0 for _ in self.src]
    mist = 0.0
    def amb(self, t): return 0.015
    def plate_fx(self, t, lin, f):
        # v2: the lantern hangs from her hand and still swings after the shock, so its light moves across her face
        sw = math.sin(t * 2.4 + 0.6) * math.exp(-0.25 * t)
        return fx.lantern_light(lin, 760 + 150 * sw, 1700 - 20 * abs(sw), 620, GREEN, 7.5 + 2.0 * fx.noise1(t, 9, 5), floor=0.002)


SHOTS = {"street-pov": StreetPOV, "lights-out": LightsOut, "door": Door, "skyline": Skyline, "chain": Chain,
         "gallery": Gallery, "painting": PaintingTilt, "cobbles": Cobbles, "reveal": Reveal, "black": Black, "corner": Corner, "lotus-walk": LotusWalk, "oriel-ladder": OrielLadder, "oriel-street": OrielStreet,
         "oriel-gallery": OrielGallery, "lotus-close": LotusClose, "lotus-dark": LotusDark}
