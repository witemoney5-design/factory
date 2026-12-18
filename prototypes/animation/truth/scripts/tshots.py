"""T-069 shots for "The Christmas Truce, 1914". Recreation shots are SDXL plates (AI recreations) animated with the
City compositor: depth parallax camera, candle/lantern light with flicker, mist, snow, breath vapour.
The archival shot shows the real 1916 frontispiece photograph unaltered (resized only) with a gentle push-in."""
import math

import cv2
import numpy as np
from PIL import Image

import tfx
from tfx import C, CANDLE, COLD, DAWN, fx

W, H = fx.W, fx.H


class Archival:
    """Bruce Bairnsfather, St. Yvon, Christmas Day 1914 (frontispiece of Bullets & Billets, 1916; Project Gutenberg
    eBook 11232). The photograph is only resized (Lanczos), never enhanced or generated; push-in 1.00 -> 1.07
    anchored on his face, so the photograph stays above the captions."""
    dur = 3.4
    SRC = tfx.fx.ROOT / "archival" / "img13.jpg"

    def __init__(self):
        ph = Image.open(self.SRC).convert("RGB")
        w = 640; h = int(ph.height * w / ph.width)
        ph = np.asarray(ph.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255
        r = np.random.default_rng(3)
        paper = cv2.GaussianBlur(r.standard_normal((H, W)).astype(np.float32), (0, 0), 2) * 0.012 + 0.075
        bg = np.dstack([paper * 1.05, paper * 0.98, paper * 0.88])
        x0, y0 = (W - w) // 2, 100
        bg[y0 - 6:y0 + h + 6, x0 - 6:x0 + w + 6] = (0.82, 0.79, 0.72)  # print border
        bg[y0:y0 + h, x0:x0 + w] = ph
        self.base = bg; self.focus = (W / 2, y0 + h * 0.3)  # drift toward his face
        self.mask = np.zeros((H, W), np.float32); self.mask[y0 - 6:y0 + h + 6, x0 - 6:x0 + w + 6] = 1
        self.snow = tfx.Snow(n=90, seed=5, fall=35, wind=6, near=0)  # falls BEHIND the print only (never on the photograph)

    def frame(self, t):
        u = fx.ease(t / self.dur)
        s = 1.0 + 0.07 * u
        ax, ay = self.focus  # scale about his face: that point stays fixed on screen
        M = np.float32([[s, 0, ax - s * ax], [0, s, ay - s * ay]])
        img = cv2.warpAffine(self.base, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        m = cv2.warpAffine(self.mask, M, (W, H), flags=cv2.INTER_LINEAR)[..., None]
        img = img + (1 - m) * self.snow.draw(t, lum=0.10, tint=(0.9, 0.88, 0.85))
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        vig = 1 - 0.35 * (((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2) * 2
        return (np.clip(img * vig[..., None], 0, 1) * 255).astype(np.uint8)


class EndCard:
    """Dark end card (text is burned in by edit.py): slow falling snow on deep night blue."""
    dur = 2.5

    def __init__(self):
        self.snow = tfx.Snow(n=120, seed=9, fall=40, wind=8, near=4)

    def frame(self, t):
        lin = np.ones((H, W, 3), np.float32) * np.array([0.016, 0.02, 0.03], np.float32) + self.snow.draw(t, lum=0.07)  # night blue, not black
        return fx.grade(lin, t, vignette=0.3, lift=(0, 0, 0), grain=0.006, fade=min(1.0, t / 0.4))


class Recreation(C.PlateShot):
    """Base for the AI-recreation plates: City light model + mist + ash replaced by snow + optional breath."""
    snow_lum = 0.22; dust_n = 0; breaths = ()
    def __init__(self):
        super().__init__()
        self.snow = tfx.Snow(n=200, seed=sum(map(ord, self.plate)) % 97, fall=60, wind=14) if self.snow_lum else None
    def plate_fx(self, t, lin, f):
        for (x, y, ph) in self.breaths:
            lin = tfx.breath(lin, t, x, y, phase=ph)
        return lin
    def screen_fx(self, t, scr, cam):
        return scr + self.snow.draw(t, lum=self.snow_lum) if self.snow is not None else scr


class ParapetTight(Recreation):
    """Hook: across the wire, candles come alight one by one along the German parapet (far to near)."""
    plate = "parapet"; dur = 2.7; mist = 0.25; ambient = 0.35
    def sources(self): return C.auto_sources(self.plate, min_area=50, power=1.2)
    def setup(self):
        xs = np.array([s["x"] for s in self.src]); ys = np.array([s["y"] for s in self.src])
        order = np.argsort(ys)  # far (higher on the plate) first
        self.on = np.zeros(len(self.src)); self.on[order] = 0.2 + 1.6 * np.arange(len(order)) / max(1, len(order) - 1)
    def intens(self, t):
        base = super().intens(t)
        return [b * fx.smoothstep(o, o + 0.35, t) for b, o in zip(base, self.on)]
    def amb(self, t): return 0.35 + 0.65 * fx.smoothstep(0.2, 2.2, t)
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(760 + 30 * u, 1600 - 20 * u, 1.25 + 0.08 * u, tz=0.08 * u, px=40 - 80 * u, fx=760, fy=1650)


class ParapetWide(Recreation):
    """Setting: the whole line, candles and little trees on the parapet; tilt down from the frosty sky."""
    plate = "parapet"; dur = 4.1; mist = 0.3; ambient = 1.0
    def sources(self): return C.auto_sources(self.plate, min_area=50, power=1.2)
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(675, 1150 + 330 * u, 0.86, tz=0.05 * u, px=60 - 120 * u, fx=675, fy=1700)


class Candle(Recreation):
    """One candle on a frozen sandbag; snow falls through its light; slow push in."""
    plate = "candle"; dur = 2.4; mist = 0.12; ambient = 0.6; flick = 0.18; snow_lum = 0.3
    def sources(self): return tfx.candle_sources([(716, 1430)], r=420, power=1.4) + tfx.candle_sources([(687, 412), (749, 40), (814, 253)], r=160, power=0.8)
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(716, 1560 - 40 * u, 1.05 + 0.1 * u, tz=0.1 * u, px=-30 * u, fx=716, fy=1450)


class Climb(Recreation):
    """Christmas morning: a soldier wades out along the flooded trench toward no-man's-land; breath in the cold."""
    plate = "climb"; dur = 4.1; mist = 0.45; ambient = 1.0; snow_lum = 0.28
    breaths = ((694, 1300, 0.0),)
    def sources(self): return []
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(690, 1500 - 60 * u, 0.9 + 0.12 * u, tz=0.12 * u, px=70 - 140 * u, fx=690, fy=1450)


class Front(Recreation):
    """'In other places, the fighting went on': another sector at night; fires breathe, shell flashes light the smoke
    from below (synced with the distant gun sounds in edit.py), a flare drifts down; slow push."""
    plate = "front"; dur = 5.3; mist = 0.35; ambient = 0.55; flick = 0.3; snow_lum = 0.0; dust_n = 90
    FLASHES = ((0.2, 380, 2000, 1.0), (1.5, 1150, 1900, 0.7), (2.6, 700, 2050, 1.2), (3.9, 200, 1950, 0.8), (4.6, 1000, 2100, 0.6))
    def sources(self): return C.auto_sources(self.plate, min_area=200, power=1.1)
    def amb(self, t):
        return 0.55 + sum(0.6 * g * math.exp(-max(0.0, t - t0) / 0.18) * (t >= t0) for t0, x, y, g in self.FLASHES)
    def plate_fx(self, t, lin, f):
        for t0, x, y, g in self.FLASHES:
            if t >= t0:
                k = math.exp(-(t - t0) / 0.22) * g
                lin = lin * (1 + 1.2 * k * fx.radial(lin.shape[0], lin.shape[1], x, y, 600)[..., None])  # the flash lights the smoke
                lin = fx.bloom(lin, x, y, 700, CANDLE, 0.12 * k)
                lin = fx.bloom(lin, x, y, 40, (1.0, 0.9, 0.7), 0.8 * k)
        fy = 600 + 260 * t / self.dur; fxp = 980 - 40 * t / self.dur  # flare drifting down
        lin = fx.bloom(lin, fxp, fy, 9, (1.0, 0.95, 0.8), 1.2 * (0.85 + 0.15 * math.sin(t * 23)))
        return fx.bloom(lin, fxp, fy, 380, (1.0, 0.85, 0.6), 0.05)
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(675, 1400 + 60 * u, 0.86 + 0.06 * u, tz=0.1 * u, px=60 - 120 * u, fx=675, fy=1900)


class ParapetDawn(Recreation):
    """'Nothing like it, on that scale, was recorded again': the same parapet at dawn, candles burnt out, empty."""
    plate = "parapet"; dur = 5.3; mist = 0.5; ambient = 1.0; snow_lum = 0.2
    def sources(self): return C.auto_sources(self.plate, min_area=50, power=1.0)
    def intens(self, t): return [0.0 for _ in self.src]
    def amb(self, t): return 0.75
    def plate_fx(self, t, lin, f):
        g = lin.mean(-1, keepdims=True)
        lin = (0.35 * lin + 0.65 * g) * np.array(DAWN, np.float32) * 1.9  # pale, desaturated dawn
        h = lin.shape[0]; yy = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        sky = np.clip(0.62 - yy, 0, 1) ** 1.2 * np.array([0.55, 0.30, 0.30], np.float32)
        return lin + sky * (0.7 + 0.3 * t / self.dur)
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(700, 1520 - 40 * u, 0.95 + 0.07 * u, tz=0.1 * u, px=-60 + 120 * u, fx=700, fy=1650)


def _track_offsets(shot_id, chunk_ids):
    """(offset in shot, track path) for narration chunks that play during a shot (times from edit.py's timeline)."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("truth_edit", Path(__file__).with_name("edit.py"))
    edit = importlib.util.module_from_spec(spec); spec.loader.exec_module(edit)  # not the City edit.py on sys.path
    st, _ = edit.starts(); ch = {c["id"]: c for c in edit.narration()}
    return [(ch[i]["at"] - st[shot_id], str(edit.LINES / f"{i}.track.json")) for i in chunk_ids]


class LotusShot(C.CharShot):
    """Lotus generated with her canon reference (IP-Adapter), rigged (inpainted mouth shapes, blinks, head, breath,
    hair, lantern swing), placed in front of a recreation plate that replaces her generated backdrop (shallow depth
    of field: the plate is blurred), lit by her green lantern and the scene's light; snow in front of her."""
    dust_n = 0; mist = 0.15; ambient = 0.6; backdrop = None; dof = 5.0; snow_lum = 0.26
    def sources(self): return []
    def more(self):
        bp = fx.load_plate(self.backdrop)
        bg = cv2.GaussianBlur(bp["lin"], (0, 0), self.dof)
        self.bg = self.backdrop_grade(bg)
        self.bg_disp = cv2.GaussianBlur(bp["disp"], (0, 0), 6).astype(np.float32) * 0.6
        self.snow = tfx.Snow(n=160, seed=21, fall=55, wind=12)
    def backdrop_grade(self, lin): return lin
    def screen_fx(self, t, scr, cam): return scr + self.snow.draw(t, lum=self.snow_lum)


class LotusTrench(LotusShot):
    """(a) A British trench at night: Lotus listens to the singing from the German lines, lantern held low."""
    plate = "lotus-trench"; char = "lotus-trench"; backdrop = "parapet"; dur = 4.0
    tracks = None
    def __init__(self):
        self.tracks = _track_offsets("S03", ["n03", "n04"])
        super().__init__()
    def backdrop_grade(self, lin): return lin * 0.55 * np.array([0.8, 0.85, 1.0], np.float32)
    def plate_fx(self, t, lin, f):
        lin = lin * np.array([0.34, 0.37, 0.5], np.float32)  # night on her too
        sw = math.sin(t * 1.9) * 25
        lin = fx.lantern_light(lin, 905 + sw, 2030, 600, C.GREEN, 0.45 + 0.08 * fx.noise1(t, 3, 4), floor=0.002)
        return fx.lantern_light(lin, 150, 700, 800, CANDLE, 0.3, floor=0.0)  # warm rim from the candle-lit side
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(660, 1220 - 30 * u, 0.93 + 0.05 * u, tz=0.05 * u, px=-50 * u, fx=660, fy=900)


def dawn_grade(lin, t=0.0, dur=1.0):
    g = lin.mean(-1, keepdims=True)
    lin = (0.35 * lin + 0.65 * g) * np.array(DAWN, np.float32) * 1.9
    yy = np.linspace(0, 1, lin.shape[0], dtype=np.float32)[:, None, None]
    return lin + np.clip(0.62 - yy, 0, 1) ** 1.2 * np.array([0.55, 0.30, 0.30], np.float32) * (0.7 + 0.3 * t / dur)


class LotusDawn(LotusShot):
    """(b) The end: Lotus alone in no-man's-land at dawn (the parapet behind her, candles burnt out); she says
    Bairnsfather's line; her lantern dims as the day comes."""
    plate = "lotus-dawn"; char = "lotus-dawn"; backdrop = "parapet"; dur = 5.7; snow_lum = 0.22; mist = 0.3
    GLASS = (760, 1720)  # lantern glass centre in the plate (measured)
    def __init__(self):
        self.tracks = _track_offsets("S13", ["n16"])
        super().__init__()
    def backdrop_grade(self, lin): return dawn_grade(lin, 1.0, 1.0) * 0.8
    def dim(self, t): return 1.0 - 0.82 * fx.smoothstep(0.8, self.dur - 0.6, t)
    def char_fx(self, t, rgb, a):
        if not hasattr(self, "_glass"):  # flat-topped ellipse over the glass and the coat it lights
            h, w = rgb.shape[:2]; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            e = ((xx - self.GLASS[0]) / 330) ** 2 + ((yy - self.GLASS[1]) / 380) ** 2
            self._glass = np.clip(1.6 * np.exp(-e / 2) - 0.3, 0, 1)[..., None].astype(np.float32)
        k = self.dim(t) * (0.93 + 0.07 * fx.noise1(t, 4, 6))
        return rgb * (1 - self._glass * (1 - k)), a
    def plate_fx(self, t, lin, f):
        lin = lin * np.array([0.95, 0.88, 0.9], np.float32)
        return fx.lantern_light(lin, *self.GLASS, 700, C.GREEN, 0.45 * self.dim(t) ** 2, floor=0.0)
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(680, 1240, 0.93 - 0.025 * u, tz=-0.03 * u, px=40 * u, fx=680, fy=900)  # slow pull back: she is left alone


class Ball(Recreation):
    """'Some letters even describe a football match': a round leather football in the frost (v2: the v1 plate drew an
    oval American football; ball_check.py measured this one round, minor/major 0.97); rack focus from soft to sharp."""
    plate = "ball3"; dur = 3.5; mist = 0.25; ambient = 1.0; snow_lum = 0.25
    def sources(self): return []
    def screen_fx(self, t, scr, cam):
        sig = 8.0 * (1 - fx.smoothstep(0.2, 2.0, t))
        if sig > 0.3: scr = cv2.GaussianBlur(scr, (0, 0), sig)
        return super().screen_fx(t, scr, cam)
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(660, 1300, 0.95 + 0.08 * u, tz=0.08 * u, px=50 - 100 * u, fx=650, fy=1340)


class Meet(Recreation):
    """'they shook hands': a British soldier (khaki) and a German (field grey) shake hands between the wire; push in
    toward the handshake; breath in the cold. v2 plate meet4g: t-meet4 with field_grey.py (v1 meet2 drew a fedora)."""
    plate = "meet4g"; dur = 3.3; mist = 0.35; ambient = 1.0; snow_lum = 0.24
    breaths = ((636, 517, 0.0, (30, -40)), (812, 527, 1.4, (-30, -40)))
    def sources(self): return []
    def plate_fx(self, t, lin, f):
        for (x, y, ph, dr) in self.breaths:
            lin = tfx.breath(lin, t, x, y, phase=ph, drift=dr)
        return lin
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(700 + 30 * u, 1100 - 60 * u, 0.95 + 0.17 * u, tz=0.1 * u, px=60 - 120 * u, fx=738, fy=985)


class Group(Meet):
    """'swapped buttons, posed for photographs': the same two men, full figure, side by side; slow lateral move."""
    dur = 3.0; mist = 0.3; breaths = ((636, 517, 0.9, (30, -40)),)
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(640 + 50 * u, 1250, 0.88 + 0.04 * u, tz=0.05 * u, px=50 - 100 * u, fx=700, fy=1200)


class MeetWide(Meet):
    """'Historians still debate...': far off in drifting fog, a German in field grey and round cap walks toward two
    figures (v2 plate crowd3; the plate's giant tree is framed out above)."""
    plate = "crowd3"; dur = 4.4; mist = 0.6; snow_lum = 0.26; breaths = ()
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(640 - 40 * u, 1640, 1.35, tz=-0.04 * u, px=-90 + 180 * u, fx=640, fy=1750)
    def plate_fx(self, t, lin, f):
        lin = super().plate_fx(t, lin, f)
        g = lin.mean(-1, keepdims=True)
        return 0.6 * lin + 0.4 * g


class Hands(Meet):
    """Under the first quote: close on a handshake over the frozen ground, a brass cuff button, barbed wire in front;
    very slow push (v2 plate hands4)."""
    plate = "hands4"; dur = 3.8; mist = 0.2; breaths = ()
    def cam(self, t):
        u = fx.ease(t / self.dur)
        return fx.Cam(690 + 10 * u, 1330 - 30 * u, 0.84 + 0.06 * u, tz=0.08 * u, px=-30 + 60 * u, fx=738, fy=1336)  # wide enough for the cuff button


SHOTS = {"archival": Archival, "endcard": EndCard, "parapet-tight": ParapetTight, "parapet-wide": ParapetWide,
         "candle": Candle, "climb": Climb, "front": Front, "dawn": ParapetDawn, "lotus-trench": LotusTrench, "lotus-dawn": LotusDawn, "ball": Ball, "meet": Meet, "meet-wide": MeetWide, "hands": Hands, "group": Group}
