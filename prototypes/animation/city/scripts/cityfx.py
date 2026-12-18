"""T-064 compositor: 2.5D parallax camera, animated light sources, moving lantern light, mist, dust,
character rigs (viseme mouths, blinks, head/breath/hair/lantern deformation), grade. CPU, numpy + OpenCV.

Everything works in linear light in plate space (the upscaled plate's pixel grid), then each layer is
warped to the 1080x1920 screen by the camera with its own disparity, so near things move more than far
things (parallax) and front layers occlude back layers.
"""
import json, math
from pathlib import Path
import numpy as np
import cv2
from PIL import Image

W, H, FPS = 1080, 1920, 30
ROOT = Path("/home/user/anim/city")
LAY = ROOT / "layers"


# ------------------------------------------------------------------ basics
def to_lin(u8):
    x = u8.astype(np.float32) / 255.0
    return x * x  # gamma 2.0 approximation: cheap and invertible with sqrt


def to_srgb8(lin):
    return (np.sqrt(np.clip(lin, 0, 1)) * 255 + 0.5).astype(np.uint8)


def ease(x):
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a + 1e-9), 0, 1); return t * t * (3 - 2 * t)


def keys(kf, t):
    """kf: [(t, value_or_tuple), ...] eased interpolation."""
    if t <= kf[0][0]: return kf[0][1]
    for (t0, v0), (t1, v1) in zip(kf, kf[1:]):
        if t <= t1:
            u = ease((t - t0) / max(1e-6, t1 - t0))
            if isinstance(v0, (tuple, list)): return tuple(a + (b - a) * u for a, b in zip(v0, v1))
            return v0 + (v1 - v0) * u
    return kf[-1][1]


def noise1(t, seed=0, freq=1.0):
    """smooth 1D value noise in [-1, 1]"""
    x = t * freq + seed * 17.13
    i = math.floor(x); f = x - i
    def h(n): return (math.sin(n * 127.1 + seed * 311.7) * 43758.5453) % 1.0 * 2 - 1
    u = f * f * (3 - 2 * f)
    return h(i) * (1 - u) + h(i + 1) * u


def load_plate(name):
    d = LAY / name
    col = np.asarray(Image.open(d / "color.png").convert("RGB"))
    disp = np.load(d / "disp.npy").astype(np.float32)
    return {"name": name, "lin": to_lin(col), "disp": disp, "h": col.shape[0], "w": col.shape[1]}


# ------------------------------------------------------------------ camera
class Cam:
    """Camera over a plate. cx, cy: plate point at screen centre; s: plate->screen scale;
    tz: dolly (positive = forward, scales disparity-weighted around the focus); px, py: truck/pedestal in
    screen pixels at disparity 1 (near) -- far things move less; roll in degrees."""
    def __init__(self, cx, cy, s, tz=0.0, px=0.0, py=0.0, roll=0.0, fx=None, fy=None):
        self.cx, self.cy, self.s, self.tz, self.px, self.py, self.roll = cx, cy, s, tz, px, py, roll
        self.fx, self.fy = (cx if fx is None else fx), (cy if fy is None else fy)


_grid = None
def screen_grid():
    global _grid
    if _grid is None:
        _grid = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    return _grid


def plate_coords(cam, disp=None, const_disp=None):
    """Backward map: for each screen pixel, the plate coordinate to sample."""
    u, v = screen_grid()
    cr, sr = math.cos(math.radians(cam.roll)), math.sin(math.radians(cam.roll))
    du, dv = u - W / 2, v - H / 2
    du, dv = cr * du + sr * dv, -sr * du + cr * dv
    xb = cam.cx + du / cam.s
    yb = cam.cy + dv / cam.s
    if disp is None and const_disp is None: return xb, yb
    if const_disp is not None:
        d = np.float32(const_disp)
    else:
        d = cv2.remap(disp, xb, yb, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    k = 1.0 + cam.tz * d
    x = cam.fx + (xb - cam.fx) / k - cam.px * d / cam.s
    y = cam.fy + (yb - cam.fy) / k - cam.py * d / cam.s
    return x, y


def warp(img, cam, disp=None, const_disp=None, border=cv2.BORDER_REFLECT):
    x, y = plate_coords(cam, disp, const_disp)
    return cv2.remap(img, x, y, cv2.INTER_LINEAR, borderMode=border)


# ------------------------------------------------------------------ light
class Lights:
    """Light sources painted into a plate, made controllable.
    lin = dark + (lit - dark) * field, field = ambient_share * I_amb + sum_i share_i * I_i.
    share_i is the normalised influence of source i (anisotropic gaussian: reflections fall below lamps)."""
    def __init__(self, plate, sources, ambient=0.35, dark_gain=0.05, dark_tint=(0.55, 0.7, 1.0), down=4):
        self.h, self.w = plate["h"], plate["w"]
        self.down = down
        hh, ww = self.h // down, self.w // down
        yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32) * down
        gs = []
        for s in sources:
            r = s["r"]; ry_dn = s.get("ry_down", r * 2.2); ry_up = s.get("ry_up", r)
            dy = yy - s["y"]
            sy = np.where(dy > 0, ry_dn, ry_up)
            g = np.exp(-((xx - s["x"]) ** 2) / (2 * r * r) - (dy ** 2) / (2 * sy * sy)) * s.get("power", 1.0)
            if s.get("core"):  # the emitter itself (lamp glass, window pane) belongs to its own source
                c = s["core"]; g = g + 30.0 * np.exp(-((xx - s["x"]) ** 2 + dy ** 2) / (2 * c * c))
            gs.append(g)
        self.sources = sources
        G = np.stack(gs) if gs else np.zeros((0, hh, ww), np.float32)
        tot = G.sum(0) + ambient
        self.share = (G / tot).astype(np.float32)
        self.amb = (ambient / tot).astype(np.float32)
        self.dark_gain, self.dark_tint = dark_gain, np.array(dark_tint, np.float32)

    def field(self, I, I_amb):
        f = self.amb * I_amb
        for k, i in enumerate(I):
            if i != 0: f = f + self.share[k] * i
        return cv2.resize(f, (self.w, self.h), interpolation=cv2.INTER_LINEAR)

    def dark(self, lin):
        return lin * self.dark_gain * self.dark_tint

    def apply(self, lin, I, I_amb, field=None):
        f = self.field(I, I_amb) if field is None else field
        dk = self.dark(lin)
        return dk + (lin - dk) * f[..., None]


def lamp_flicker(t, seed, depth=0.06):
    """gas-lamp flicker: slow breathing plus small fast jitter, occasional dip"""
    v = 1 + depth * (0.6 * noise1(t, seed, 1.3) + 0.4 * noise1(t, seed + 5, 7.0))
    dip = max(0.0, noise1(t, seed + 9, 0.7) - 0.75) * 1.6
    return v - dip * depth * 3


def radial(h, w, x, y, r, down=4):
    hh, ww = h // down, w // down
    yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32) * down
    g = np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * r * r))
    return cv2.resize(g, (w, h), interpolation=cv2.INTER_LINEAR)


def lantern_light(lin, x, y, r, colour, gain, floor=0.03, disp=None, ldisp=None):
    """A moving light on the plate's surfaces: brightens what is there (albedo-ish) plus a tinted floor so
    dark walls show the light; optional depth falloff (surfaces far from the lantern's depth get less)."""
    g = radial(lin.shape[0], lin.shape[1], x, y, r)
    if disp is not None and ldisp is not None:
        g = g * np.exp(-((disp - ldisp) ** 2) / (2 * 0.12 ** 2))
    c = np.array(colour, np.float32)
    return lin + (lin * 1.6 + floor) * c * (gain * g)[..., None]


def bloom(lin, x, y, r, colour, gain):
    g = radial(lin.shape[0], lin.shape[1], x, y, r)
    return lin + np.array(colour, np.float32) * (gain * g)[..., None]


# ------------------------------------------------------------------ atmosphere
_noise_tex = {}
def noise_tex(seed=1, size=512):
    if seed not in _noise_tex:
        rng = np.random.default_rng(seed)
        acc = np.zeros((size, size), np.float32)
        for sc, amp in ((64, 1.0), (24, 0.5), (8, 0.25)):
            n = rng.random((size // sc + 1, size // sc + 1)).astype(np.float32)
            n = np.tile(n, (2, 2))[: size // sc + 1, : size // sc + 1]
            acc += amp * cv2.resize(n, (size, size), interpolation=cv2.INTER_CUBIC)
        acc = (acc - acc.min()) / (acc.max() - acc.min())
        _noise_tex[seed] = acc
    return _noise_tex[seed]


def mist_layer(t, shape, speed=(18, -4), scale=2.2, seed=1, phase=0.0):
    speed = (speed[0] * 2.2, speed[1] * 2.2)  # faster drift (v2: the v1 fog was too slow to read as motion)
    """tileable drifting fog density 0..1 in screen space"""
    h, w = shape
    tex = noise_tex(seed)
    n = tex.shape[0]
    sh, sw = int(h / scale / 4), int(w / scale / 4)
    ox, oy = (t * speed[0] + phase) % n, (t * speed[1]) % n
    xs = (np.arange(sw) + ox) % n; ys = (np.arange(sh) + oy) % n
    small = tex[np.ix_(ys.astype(int), xs.astype(int))]
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)


class Dust:
    """drifting ash/dust motes in screen space (3D positions so near motes are bigger and faster)."""
    def __init__(self, n=160, seed=3, fall=12.0, wind=6.0, near=16):
        r = np.random.default_rng(seed)
        self.p = np.c_[r.random(n) * W, r.random(n) * H, 0.2 + r.random(n) * 0.8].astype(np.float32)
        self.ph = r.random(n) * 6.28; self.fall, self.wind = fall, wind
        # a few large out-of-focus ash flakes right in front of the lens: they drift fast and catch the light
        self.q = np.c_[r.random(near) * W, r.random(near) * H, 1.4 + r.random(near) * 1.6].astype(np.float32)
        self.qh = r.random(near) * 6.28

    def draw(self, t, light_fn, gain=1.0):
        ov = np.zeros((H, W, 3), np.float32)
        for (x0, y0, z), ph in zip(self.p, self.ph):
            x = (x0 + t * self.wind * z + 14 * z * math.sin(t * 0.7 + ph)) % W
            y = (y0 + t * self.fall * z) % H
            rad = 1.0 + 2.6 * z
            lum = light_fn(x, y) * (0.35 + 0.65 * z) * gain * (0.7 + 0.3 * math.sin(t * 2 + ph))
            if lum <= 0.003: continue
            cv2.circle(ov, (int(x * 4), int(y * 4)), int(rad * 4), (lum, lum * 0.85, lum * 0.65), -1, cv2.LINE_AA, 2)
        ov = cv2.GaussianBlur(ov, (0, 0), 1.2)
        nv = np.zeros((H, W, 3), np.float32)
        for (x0, y0, z), ph in zip(self.q, self.qh):
            x = (x0 + t * (self.wind * 4 + 25) * z + 40 * z * math.sin(t * 0.9 + ph)) % (W + 200) - 100
            y = (y0 + t * (self.fall * 3 + 30) * z) % (H + 200) - 100
            lum = (0.012 + light_fn(x, y) * 1.5) * gain * (0.75 + 0.25 * math.sin(t * 3 + ph))
            cv2.circle(nv, (int(x * 4), int(y * 4)), int((5 + 6 * z) * 4), (lum, lum * 0.85, lum * 0.65), -1, cv2.LINE_AA, 2)
        return ov + cv2.GaussianBlur(nv, (0, 0), 3.0)


# ------------------------------------------------------------------ character rig
class Rig:
    """A character painted in-scene, cut to its own layer.
    base: RGBA (plate-space, same grid as the plate). variants: {"mouth_A": rgb, ...} full-size RGB.
    masks (float 0..1): mouth, eyes, head, hair, torso, lantern. pivots: neck (x, y), waist y, lantern pivot."""
    def __init__(self, base_rgba, variants, masks, neck, waist_y, lantern_pivot=None, crop=None):
        self.rgb = to_lin(base_rgba[..., :3]); self.a = base_rgba[..., 3].astype(np.float32) / 255
        self.var = {k: to_lin(v) for k, v in variants.items()}
        self.m = masks; self.neck = neck; self.waist = waist_y; self.lp = lantern_pivot
        h, w = self.a.shape
        self.yy, self.xx = np.mgrid[0:h, 0:w].astype(np.float32)

    def frame(self, mouth=None, blink=0.0, roll=0.0, nod=0.0, yaw=0.0, breath=0.0, hair=(0.0, 0.0), lantern=0.0, bob=(0.0, 0.0), coat=0.0):
        rgb = self.rgb
        if mouth == "mouth_small" and "mouth_small" not in self.var and "mouth_open" in self.var:
            m = self.m["mouth"][..., None] * 0.55; rgb = rgb * (1 - m) + self.var["mouth_open"] * m
        elif mouth and mouth in self.var:
            m = self.m["mouth"][..., None]; rgb = rgb * (1 - m) + self.var[mouth] * m
        if blink > 0 and "eyes_closed" in self.var:
            m = (self.m["eyes"] * blink)[..., None]; rgb = rgb * (1 - m) + self.var["eyes_closed"] * m
        xx, yy = self.xx, self.yy
        dx = np.zeros_like(xx); dy = np.zeros_like(yy)
        # head: rotate around the neck, nod (down), yaw (sideways shift), weighted by the soft head mask
        hm = self.m["head"]
        nx, ny = self.neck
        th = math.radians(roll)
        rx = nx + math.cos(th) * (xx - nx) + math.sin(th) * (yy - ny)
        ry = ny - math.sin(th) * (xx - nx) + math.cos(th) * (yy - ny)
        dx += hm * (rx - xx - yaw); dy += hm * (ry - yy - nod)
        # breathing: chest rises (sample from lower), stronger near shoulders, zero at the waist
        if breath and "torso" in self.m:
            k = np.clip((self.waist - yy) / max(1, self.waist - ny), 0, 1)
            dy += self.m["torso"] * breath * k
        # hair sway: sideways, growing with distance below the scalp line
        if "hair" in self.m and (hair[0] or hair[1]):
            dx += self.m["hair"] * (hair[0] + hair[1] * np.sin(yy / 37.0))
        if coat and "coat" in self.m:
            dx += self.m["coat"] * coat * np.clip((yy - self.waist) / 300.0, 0, 1)
        if lantern and self.lp is not None and "lantern" in self.m:
            px, py = self.lp; th = math.radians(lantern)
            lx = px + math.cos(th) * (xx - px) + math.sin(th) * (yy - py)
            ly = py - math.sin(th) * (xx - px) + math.cos(th) * (yy - py)
            lm = self.m["lantern"]; dx += lm * (lx - xx); dy += lm * (ly - yy)
        mx, my = xx + dx - bob[0], yy + dy - bob[1]
        rgb = cv2.remap(rgb, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        a = cv2.remap(self.a, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        return rgb, a


VIS_MAP = {"A": "closed", "X": None, "B": "small", "G": "small", "H": "small", "C": "open", "D": "wide", "E": "round", "F": "round"}


def track_state(track, t):
    """viseme, blink amount (0..1), head (yaw, pitch, roll) at time t from a TRACK.md performance track"""
    if track is None: return None, 0.0, (0, 0, 0)
    v = "X"
    for k in track["visemes"]:
        if k["t"] <= t: v = k["v"]
        else: break
    b = 0.0
    for k in track.get("blinks", []):
        u = (t - k["t"]) / k["dur"]
        if 0 <= u <= 1.6: b = max(b, min(1, u * 2.5) if u < 0.4 else max(0, 1 - (u - 0.4) / 1.2))
    hk = track.get("head", [])
    if hk:
        kf = [(k["t"], (k.get("yaw", 0), k.get("pitch", 0), k.get("roll", 0))) for k in hk]
        hd = keys(kf, t)
    else: hd = (0, 0, 0)
    return v, b, hd


# ------------------------------------------------------------------ grade + output
_vig = None
def grade(lin, t, exposure=1.0, lift=(0.004, 0.005, 0.009), vignette=0.55, grain=0.012, fade=1.0, seed=0):
    global _vig
    if _vig is None:
        u, v = screen_grid()
        r = np.sqrt(((u - W / 2) / (W * 0.62)) ** 2 + ((v - H / 2) / (H * 0.62)) ** 2)
        _vig = np.clip(1 - r ** 2.2, 0, 1).astype(np.float32)
    x = lin * exposure
    x = x / (1 + x * 0.35) * 1.35  # soft shoulder for lamp highlights
    x = x * (1 - vignette + vignette * _vig)[..., None] + np.array(lift, np.float32)
    x = x * fade
    out = np.sqrt(np.clip(x, 0, 1))
    if grain:
        rng = np.random.default_rng(int(t * 1000) + seed)
        g = rng.standard_normal((H // 2, W // 2)).astype(np.float32)
        g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)
        out = out + grain * g[..., None]
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


def over(dst, rgb, a):
    a3 = a[..., None]; return dst * (1 - a3) + rgb * a3
