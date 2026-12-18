"""Drawn mouth shapes for Lotus, painted into THA3's hi-res canvas before the head-rotation warp.

Why: THA3's mouth vowels (aaa/iii/uuu/eee/ooo) do not open Lotus's mouth. Measured: mean abs change in
the mouth box 0.01-0.28 (of 255) at full strength, also with a bolder mouth line and a larger face
(mouth_probe.py). Her mouth is a faint, broken 64x4 px line (16x1 px at THA3's 512 scale). The same
pipeline opens the mouth on the author's sample image (sanity_check.py), so the limit is the art.

So the mouth is drawn: one parametric shape per Rhubarb viseme, in her line weight and colours, placed
on the measured mouth line, and then carried by THA3's own warp (it moves with head yaw/pitch/roll).
Coordinates are portrait.png pixels (the hi canvas is the portrait at native scale, see prep_input.py).
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

CENTER = (485.0, 478.5)   # measured mouth line (darkest pixel per column): x 453-517, y 477.5 left, 479.5 right
TILT = 2.0 / 64           # right end 2 px lower
SKIN = (226, 203, 196)    # skin just above the mouth (mean of row y 468, x 470-500)
HALF = 32.0               # half width of her mouth line
LINE = (70, 56, 54)       # darkest mouth-line pixel (73, 60, 57), slightly darker for the open outline
INSIDE = (92, 38, 46)
TEETH = (246, 240, 238)
TONGUE = (196, 104, 110)
# viseme -> (width, open height, roundness 0..1, teeth 0..1, tongue 0..1) at full openness, portrait px
SHAPES = {
    "X": None, "A": None,                     # rest / M B P: her own closed mouth, untouched
    "B": (46, 5, 0.1, 0.7, 0.0),              # slightly open, teeth
    "C": (50, 11, 0.25, 0.35, 0.3),           # EH, AE
    "D": (54, 19, 0.35, 0.25, 0.5),           # AA
    "E": (36, 15, 0.75, 0.0, 0.3),            # AO, ER: rounded
    "F": (20, 10, 1.0, 0.0, 0.0),             # UW, OO, W: puckered
    "G": (44, 4.5, 0.1, 0.8, 0.0),            # F, V: upper teeth on lower lip
    "H": (46, 11, 0.3, 0.3, 0.9),             # L: tongue up
}
SS = 4  # supersampling


def shape(v, amt=None):
    s = SHAPES.get(v)
    if s is None: return None
    w, h, rnd, teeth, tongue = s
    k = 1.0 if amt is None else min(1.0, 0.45 + 0.9 * amt)   # 'amt' scales the opening (TRACK.md / lipsync README)
    return (w * (0.85 + 0.15 * k), max(4.0, h * k), rnd, teeth, tongue)


def draw(v, amt=None):
    """Return (RGBA uint8 patch, x0, y0) in portrait px, or None for closed shapes."""
    sp = shape(v, amt)
    if sp is None: return None
    w, h, rnd, teeth, tongue = sp
    pw, ph = 96, 64
    cx, cy = pw / 2, 22  # upper lip sits on the original line; the jaw drops below it
    im = Image.new("RGBA", (pw * SS, ph * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    # erase her line outside a narrower shape so no stray mouth corners remain: fill with the skin
    # 7 px above (same shading), through a soft mask
    er = Image.new("L", (pw * SS, ph * SS), 0); de = ImageDraw.Draw(er)
    if w / 2 < HALF + 2:
        for sgn in (-1, 1):
            xa, xb = cx + sgn * (w / 2 - 2), cx + sgn * (HALF + 4)
            de.line([(xa * SS, (cy + (xa - cx) * TILT) * SS), (xb * SS, (cy + (xb - cx) * TILT) * SS)], fill=255, width=int(7 * SS))
    n = 24
    t = np.linspace(-1, 1, n)
    # upper lip: her smile curve (corners slightly up), flattened when rounded
    up_y = cy - 1.0 * (1 - rnd) * (t ** 2) - rnd * 1.2 * (1 - t ** 2) + t * w / 2 * TILT
    # lower lip: a dip; rounded shapes become an ellipse
    ell = np.sqrt(np.clip(1 - t ** 2, 0, 1))
    par = 1 - t ** 2
    lo_y = cy + h * (rnd * ell + (1 - rnd) * par ** 0.8) + t * w / 2 * TILT
    xs = cx + t * w / 2
    upper = [(x * SS, y * SS) for x, y in zip(xs, up_y)]
    lower = [(x * SS, y * SS) for x, y in zip(xs[::-1], lo_y[::-1])]
    poly = upper + lower
    d.polygon(poly, fill=INSIDE + (255,))
    # teeth: band under the upper lip, clipped to the mouth
    mask = Image.new("L", im.size, 0); ImageDraw.Draw(mask).polygon(poly, fill=255)
    det = Image.new("RGBA", im.size, (0, 0, 0, 0)); dd = ImageDraw.Draw(det)
    if teeth > 0:
        th = max(2.0, h * 0.32 * teeth + 1.5)
        dd.polygon([(x * SS, (y - 0.5) * SS) for x, y in zip(xs * 0.92 + cx * 0.08, up_y)] +
                   [(x * SS, (y + th) * SS) for x, y in zip((xs * 0.92 + cx * 0.08)[::-1], up_y[::-1])], fill=TEETH + (255,))
    if tongue > 0 and h > 8:
        tw, tt = w * 0.32, h * 0.38 * tongue
        dd.ellipse([(cx - tw) * SS, (cy + h - tt * 1.3) * SS, (cx + tw) * SS, (cy + h + tt) * SS], fill=TONGUE + (255,))
    im.paste(det, (0, 0), Image.composite(det, Image.new("RGBA", im.size), mask).split()[3])
    # outline: her line weight is ~3 px at native scale, thinner on the lower lip
    d.line(upper, fill=LINE + (255,), width=int(2.6 * SS), joint="curve")
    d.line(lower, fill=LINE + (190,), width=int(1.6 * SS), joint="curve")
    im = im.resize((pw, ph), Image.LANCZOS)
    x0, y0 = int(round(CENTER[0] - cx)), int(round(CENTER[1] - cy))
    er = er.resize((pw, ph), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.8))
    skin = _portrait().crop((x0, y0 - 7, x0 + pw, y0 - 7 + ph)).convert("RGBA")
    skin.putalpha(er)
    skin.alpha_composite(im)
    return np.asarray(skin), x0, y0


_P = None
def _portrait():
    global _P
    if _P is None: _P = Image.open("/home/user/studio/characters/lotus/portrait.png").convert("RGB")
    return _P


if __name__ == "__main__":
    import sys
    src = Image.open("/home/user/studio/characters/lotus/portrait.png").convert("RGBA")
    tiles = []
    for v in "XABCDEFGH":
        im = src.copy(); r = draw(v, 0.6)
        if r is not None:
            p, x0, y0 = r; im.alpha_composite(Image.fromarray(p), (x0, y0))
        tiles.append(im.crop((415, 428, 555, 538)).resize((280, 220), Image.LANCZOS))
    S = Image.new("RGB", (280 * 9, 240), (30, 30, 30)); dr = ImageDraw.Draw(S)
    for i, t in enumerate(tiles): S.paste(t.convert("RGB"), (i * 280, 20)); dr.text((i * 280 + 4, 4), "XABCDEFGH"[i], fill=(255, 255, 0))
    S.save(sys.argv[1] if len(sys.argv) > 1 else "mouths.png")
