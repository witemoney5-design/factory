"""Debug preview of a performance track: a 2D face diagram muxed with the narration.

    python3 -m prototypes.animation.lipsync.preview track.json --out track-preview.mp4 [--frames-at 9.4,12.2]

Shows the mouth shape (drawing + letter), eyes (blink, gaze), brows, head yaw/pitch/roll (face offset and
bars), breath, expression, gesture, emphasis flash, the current word and the loudness envelope with a playhead.
It is a checking tool, not the rig: the face is a diagram.
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import audio

W, H = 540, 960
BG, FG, DIM, ACC, WARN = (18, 20, 24), (235, 235, 230), (110, 115, 120), (95, 227, 143), (255, 180, 90)


def _font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def held(keys, t, field="v", default=None):
    cur = default
    for k in keys:
        if k["t"] <= t + 1e-9:
            cur = k
        else:
            break
    return cur


def interp(keys, t, field, ease=True):
    if not keys:
        return 0.0
    if t <= keys[0]["t"]:
        return keys[0][field]
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t <= b["t"]:
            u = (t - a["t"]) / max(1e-6, b["t"] - a["t"])
            if ease:
                u = u * u * (3 - 2 * u)
            return a[field] + (b[field] - a[field]) * u
    return keys[-1][field]


def eye_open(blinks, t):
    for b in blinks:
        if b["t"] <= t <= b["t"] + b["dur"]:
            u = (t - b["t"]) / b["dur"]
            return abs(2 * u - 1) ** 0.7  # fast close, open again
    return 1.0


def breath_level(breath, t):
    k = held(breath, t)
    if not k:
        return 0.0
    u = min(1.0, (t - k["t"]) / max(1e-3, k.get("dur", 1.0)))
    if k["phase"] == "in":
        return k.get("amt", 0.5) * u
    if k["phase"] == "out":
        return k.get("amt", 0.5) * (1 - u)
    return 0.15 * (1 + math.sin(2 * math.pi * (t - k["t"]) / 3.5)) / 2


def draw_mouth(d, cx, cy, shape, amt, s=1.0):
    """Rhubarb shapes as simple drawings (lips outline + inner dark)."""
    w, lip, dark, teeth = 70 * s, (210, 120, 120), (40, 10, 15), (240, 240, 240)
    if shape in ("X",):
        d.line([(cx - w * 0.45, cy), (cx + w * 0.45, cy)], fill=lip, width=5)
    elif shape == "A":
        d.line([(cx - w * 0.5, cy), (cx + w * 0.5, cy)], fill=lip, width=9)
        d.line([(cx - w * 0.5, cy - 4), (cx + w * 0.5, cy - 4)], fill=(150, 80, 80), width=2)
    elif shape == "B":
        d.rounded_rectangle([cx - w * 0.5, cy - 9, cx + w * 0.5, cy + 9], 8, fill=dark, outline=lip, width=4)
        d.rectangle([cx - w * 0.4, cy - 5, cx + w * 0.4, cy + 5], fill=teeth)
    elif shape == "C":
        h = 16 + 10 * amt
        d.ellipse([cx - w * 0.5, cy - h, cx + w * 0.5, cy + h], fill=dark, outline=lip, width=4)
        d.rectangle([cx - w * 0.3, cy - h + 3, cx + w * 0.3, cy - h + 9], fill=teeth)
    elif shape == "D":
        h = 26 + 14 * amt
        d.ellipse([cx - w * 0.55, cy - h, cx + w * 0.55, cy + h], fill=dark, outline=lip, width=4)
        d.rectangle([cx - w * 0.3, cy - h + 4, cx + w * 0.3, cy - h + 11], fill=teeth)
        d.ellipse([cx - w * 0.25, cy + h * 0.3, cx + w * 0.25, cy + h * 0.85], fill=(170, 60, 70))
    elif shape == "E":
        h = 18 + 6 * amt
        d.ellipse([cx - w * 0.33, cy - h, cx + w * 0.33, cy + h], fill=dark, outline=lip, width=5)
    elif shape == "F":
        d.ellipse([cx - w * 0.18, cy - 13, cx + w * 0.18, cy + 13], fill=dark, outline=lip, width=7)
    elif shape == "G":
        d.rounded_rectangle([cx - w * 0.45, cy - 8, cx + w * 0.45, cy + 10], 6, fill=dark, outline=lip, width=4)
        d.rectangle([cx - w * 0.35, cy - 8, cx + w * 0.35, cy + 3], fill=teeth)
        d.line([(cx - w * 0.4, cy + 6), (cx + w * 0.4, cy + 6)], fill=lip, width=6)
    elif shape == "H":
        h = 18 + 8 * amt
        d.ellipse([cx - w * 0.45, cy - h, cx + w * 0.45, cy + h], fill=dark, outline=lip, width=4)
        d.ellipse([cx - w * 0.18, cy - h + 4, cx + w * 0.18, cy - h + 16], fill=(200, 90, 100))


def bar(d, x, y, w, label, v, lim, f):
    d.text((x, y - 2), label, font=f, fill=DIM)
    x0 = x + 60
    d.rectangle([x0, y + 4, x0 + w, y + 14], outline=DIM)
    mid = x0 + w / 2
    pos = mid + (w / 2) * max(-1, min(1, v / lim))
    d.rectangle([min(mid, pos), y + 5, max(mid, pos), y + 13], fill=ACC)
    d.line([(mid, y + 2), (mid, y + 16)], fill=FG)
    d.text((x0 + w + 8, y - 2), f"{v:+.1f}", font=f, fill=FG)


def render_frame(tr, t, env_img, f_big, f_mid, f_small):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    yaw, pitch, roll = interp(tr["head"], t, "yaw"), interp(tr["head"], t, "pitch"), interp(tr["head"], t, "roll")
    br = breath_level(tr["breath"], t)
    # face diagram on its own layer, rotated by roll
    face = Image.new("RGBA", (420, 480), (0, 0, 0, 0))
    fd = ImageDraw.Draw(face)
    fd.ellipse([40, 30, 380, 450], fill=(236, 214, 196), outline=(90, 70, 60), width=4)
    gx, gy = interp(tr["gaze"], t, "x", ease=False), interp(tr["gaze"], t, "y", ease=False)
    eo = eye_open(tr["blinks"], t)
    bk = held(tr["brows"], t) or {"v": "neutral", "amt": 0}
    bamt = interp(tr["brows"], t, "amt")
    for i, ex in enumerate((140, 280)):
        ey = 200
        h = 26 * eo
        if h < 3:
            fd.line([(ex - 34, ey), (ex + 34, ey)], fill=(40, 40, 40), width=5)
        else:
            fd.ellipse([ex - 34, ey - h, ex + 34, ey + h], fill=(250, 250, 250), outline=(40, 40, 40), width=3)
            px, py = ex + gx * 20, ey - gy * 14
            r = min(15, h)
            fd.ellipse([px - r, py - r, px + r, py + r], fill=(50, 150, 90))
            fd.ellipse([px - 6, py - 6, px + 6, py + 6], fill=(10, 10, 10))
        # brows: raise lifts, furrow lowers and angles inner ends down, raise_one lifts the right brow only
        lift = 0.0
        inner = 0.0
        if bk["v"] == "raise" or (bk["v"] == "raise_one" and i == 1):
            lift = 22 * bamt
        elif bk["v"] == "furrow":
            lift, inner = -8 * bamt, 16 * bamt
        by = ey - 46 - lift
        x_in, x_out = (ex + 36, ex - 36) if i == 0 else (ex - 36, ex + 36)
        fd.line([(x_out, by), (x_in, by + inner)], fill=(30, 30, 30), width=8)
    vk = held(tr["visemes"], t) or {"v": "X", "amt": 0}
    draw_mouth(fd, 210, 345, vk["v"], vk.get("amt", 0.5))
    face = face.rotate(-roll * 2.0, resample=Image.BICUBIC, center=(210, 240))
    ox, oy = int(60 + yaw * 4), int(150 + pitch * 4 - br * 6)
    im.paste(face, (ox, oy), face)
    # torso line for breathing
    d.arc([90, 640 - br * 14, 450, 760], 200, 340, fill=DIM, width=4)
    # labels
    d.text((24, 20), f"t {t:6.2f}s", font=f_mid, fill=FG)
    d.text((W - 120, 14), vk["v"], font=f_big, fill=ACC)
    ex_k = held(tr["expression"], t)
    gs = [g for g in tr["gesture"] if g["t"] <= t <= g["t"] + g["dur"] and not g.get("base")]
    d.text((24, 60), f"expr {ex_k['v']} ({ex_k.get('mood', '')})" if ex_k else "", font=f_small, fill=FG)
    d.text((24, 84), f"brow {bk['v']} {bamt:.2f}", font=f_small, fill=FG)
    d.text((24, 108), "gesture " + (f"{gs[-1]['v']} / {gs[-1].get('label', '')}" if gs else "hold"), font=f_small, fill=WARN if gs else DIM)
    if any(abs(t - e["t"]) < 0.12 for e in tr["emphasis"]):
        d.ellipse([W - 150, 100, W - 130, 120], fill=WARN)
        d.text((W - 125, 98), "emph", font=f_small, fill=WARN)
    w = [x for x in tr["words"] if x["t0"] <= t <= x["t1"]]
    d.text((W // 2, 800), w[0]["w"] if w else "", font=f_mid, fill=FG, anchor="mm")
    by = 690
    bar(d, 24, by, 300, "yaw", yaw, 12, f_small)
    bar(d, 24, by + 24, 300, "pitch", pitch, 8, f_small)
    bar(d, 24, by + 48, 300, "roll", roll, 6, f_small)
    d.text((24, by + 74), f"breath {held(tr['breath'], t)['phase'] if held(tr['breath'], t) else '-'} {br:.2f}   eyes {eo:.2f}   gaze {gx:+.2f},{gy:+.2f}", font=f_small, fill=DIM)
    # envelope strip
    im.paste(env_img, (0, 840))
    x = int(t / tr["duration_s"] * W)
    d.line([(x, 840), (x, 840 + env_img.height)], fill=WARN, width=2)
    return im


def env_strip(wav, dur, tr):
    x, rate = audio.read_wav(wav)
    env = audio.envelope(x, rate)
    img = Image.new("RGB", (W, 120), (28, 30, 36))
    d = ImageDraw.Draw(img)
    e = np.clip((env - env.max() + 50) / 50, 0, 1)
    for px in range(W):
        k = int(px / W * len(e))
        v = e[min(k, len(e) - 1)]
        d.line([(px, 60 - v * 50), (px, 60 + v * 50)], fill=(80, 90, 110))
    for k in tr["visemes"]:  # closed shapes marked
        if k["v"] == "A":
            px = int(k["t"] / dur * W)
            d.line([(px, 0), (px, 8)], fill=(210, 120, 120), width=2)
    return img


def render(track_path, out, fps=None):
    tr = json.loads(Path(track_path).read_text())
    fps = fps or tr["fps"]
    dur = tr["duration_s"]
    f_big, f_mid, f_small = _font(64), _font(30), _font(18)
    strip = env_strip(tr["audio"], dur, tr)
    n = int(math.ceil(dur * fps))
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
                          "-i", "-", "-i", tr["audio"], "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
                          "-preset", "veryfast", "-c:a", "aac", "-b:a", "128k", "-shortest", str(out)], stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(render_frame(tr, i / fps, strip, f_big, f_mid, f_small).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg failed")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("track")
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames-at", help="comma-separated times: also write PNGs of those frames next to --out")
    a = ap.parse_args(argv)
    render(a.track, a.out)
    if a.frames_at:
        tr = json.loads(Path(a.track).read_text())
        f = (_font(64), _font(30), _font(18))
        strip = env_strip(tr["audio"], tr["duration_s"], tr)
        for t in a.frames_at.split(","):
            fr = round(float(t) * tr["fps"]) / tr["fps"]
            render_frame(tr, fr, strip, *f).save(Path(a.out).with_name(f"frame-{float(t):06.2f}.png"))


if __name__ == "__main__":
    sys.exit(main())
